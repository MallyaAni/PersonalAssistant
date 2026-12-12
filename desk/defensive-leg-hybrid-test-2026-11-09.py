"""Test #36 — Defensive risk-off leg (Ani approved, 2026-11-09).

ONE change vs test #35's vol-scaled hybrid: on RISK-OFF days the account
holds 100% SHY (iShares 1-3yr Treasury) instead of 100% QQQ. Everything
else — frozen regime rule, fixed basket, vol scaling on risk-on days
(w_t = min(1, max(0.25, 0.40 / trailing-20d basket vol)), remainder in QQQ
on risk-on days), accounting convention, data — is #35's, reused from
#33's cache (data/hybrid_ohlc/). NO profit-lock.

SENSITIVITY (pre-registered, not variant shopping): the same engine with
the off-leg as cash at 0% and as SCHD.

PRICE ONLY — no trading costs (Ani's standing direction, 2026-11-09).
Corrected evaluation as in #33/#35. Pre-registration in
defensive-leg-hybrid-test-2026-11-09.md (written before this run).

BOTH controls are re-run here and must reproduce before new numbers are
trusted: plain hybrid (+1,017.8% / Sh 1.43 / DD -36.2%) and #35 vol-scaled
(+644.3% / Sh 1.60 / DD -28.5%).

Outputs: defensive_leg_hybrid_results.json, defensive_leg_hybrid_daily.csv.
"""
import json
import os

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "data", "hybrid_ohlc")

WIN_START, WIN_END = "2022-10-03", "2026-11-06"
BASKET = ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"]

TARGET_VOL = 0.40
FLOOR, CAP = 0.25, 1.00
VOL_WIN = 20

GATE_PERIODS = {
    "G1": ("2022-10-03", "2023-12-29"),
    "G2": ("2024-01-02", "2025-10-24"),
    "G3": ("2025-10-27", "2026-11-06"),
}
TUNE = ("2022-10-03", "2024-12-31")
TEST = ("2025-01-02", "2026-11-06")


# ---------------------------------------------------------------- data ----
def fetch(sym):
    df = pd.read_csv(os.path.join(CACHE, f"{sym}.csv"),
                     index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    df["AdjOpen"] = df["Open"] * df["Adj Close"] / df["Close"]
    return df


qqq = fetch("QQQ")
spy = fetch("SPY")
shy = fetch("SHY")
schd = fetch("SCHD")
basket = {s: fetch(s) for s in BASKET}

cal = qqq.loc[WIN_START:WIN_END].index
print(f"window sessions: {len(cal)} ({cal[0].date()} .. {cal[-1].date()})",
      flush=True)

vix_raw = pd.read_csv(os.path.join(BASE, "data", "vix_close.csv"),
                      index_col=0, parse_dates=True)
vix_raw.index = pd.to_datetime(vix_raw.index).tz_localize(None)
vix_full = vix_raw["VIX_close"]

q_adj = qqq["Adj Close"]
q_ema21 = q_adj.ewm(span=21, adjust=False, min_periods=21).mean()


# --------------------------------------------------------------- stats ----
def stats_from_returns(dates, rets):
    rets = np.asarray(rets, dtype=float)
    eq = np.cumprod(1.0 + rets)
    total = float(eq[-1] - 1.0) if len(eq) else 0.0
    sharpe = float(np.mean(rets) / np.std(rets, ddof=1) * np.sqrt(252)) \
        if len(rets) > 2 and np.std(rets, ddof=1) > 0 else 0.0
    curve = np.concatenate([[1.0], eq])
    dd = curve / np.maximum.accumulate(curve) - 1.0
    return {"total": total, "sharpe": sharpe, "maxDD": float(dd.min()),
            "n": int(len(rets))}


def bench_series(sym_df):
    a = sym_df["Adj Close"]
    r = a.loc[cal].pct_change()
    return r.iloc[1:]


BENCH = {}
for name, df in [("SPY", spy), ("QQQ", qqq)]:
    r = bench_series(df)
    b = {"overall": stats_from_returns(r.index, r.values)}
    for g, (a, bnd) in GATE_PERIODS.items():
        b[g] = stats_from_returns(r.loc[a:bnd].index, r.loc[a:bnd].values)
    for nm, (a, bnd) in [("tune", TUNE), ("test", TEST)]:
        b[nm] = stats_from_returns(r.loc[a:bnd].index, r.loc[a:bnd].values)
    BENCH[name] = b
print(f"BENCH SPY {BENCH['SPY']['overall']['total']*100:+.1f}% "
      f"Sh {BENCH['SPY']['overall']['sharpe']:.2f} "
      f"DD {BENCH['SPY']['overall']['maxDD']*100:.1f}% | "
      f"QQQ {BENCH['QQQ']['overall']['total']*100:+.1f}% "
      f"Sh {BENCH['QQQ']['overall']['sharpe']:.2f} "
      f"DD {BENCH['QQQ']['overall']['maxDD']*100:.1f}%", flush=True)


# ------------------------------------------------------- leg returns ------
def leg_day_returns(df):
    ao, ac = df["AdjOpen"], df["Adj Close"]
    return ao / ac.shift(1) - 1.0, ac / ao - 1.0


q_over, q_intra = leg_day_returns(qqq)
s_over, s_intra = leg_day_returns(shy)       # SHY (primary defensive leg)
d_over, d_intra = leg_day_returns(schd)      # SCHD (sensitivity leg)
zero_over = pd.Series(0.0, index=qqq.index)  # cash at 0% (sensitivity)
zero_intra = pd.Series(0.0, index=qqq.index)

b_over_parts, b_intra_parts, b_c2c_parts = [], [], []
for s, df in basket.items():
    o, i = leg_day_returns(df)
    b_over_parts.append(o.rename(s))
    b_intra_parts.append(i.rename(s))
    b_c2c_parts.append(df["Adj Close"].pct_change().rename(s))
B_OVER = pd.concat(b_over_parts, axis=1)
B_INTRA = pd.concat(b_intra_parts, axis=1)
B_C2C = pd.concat(b_c2c_parts, axis=1)
n_valid = B_OVER.notna().sum(axis=1)
b_over = B_OVER.mean(axis=1)
b_intra = B_INTRA.mean(axis=1)
b_c2c = B_C2C.mean(axis=1)
low_members = n_valid < 3
b_over = b_over.where(~low_members, q_over)
b_intra = b_intra.where(~low_members, q_intra)
q_c2c = qqq["Adj Close"].pct_change()
b_c2c = b_c2c.where(~low_members, q_c2c)
shy_c2c = shy["Adj Close"].pct_change()
schd_c2c = schd["Adj Close"].pct_change()

# trailing basket vol THROUGH each date (full history); at open t we read
# the value at t-1 (sessions t-20..t-1). Point-in-time only.
tvol_through = b_c2c.rolling(VOL_WIN).std(ddof=1) * np.sqrt(252)


# ------------------------------------------------------------- signal -----
def build_signal():
    """#33's frozen regime rule: RISK-ON bool per window date."""
    sig = {}
    qdates = qqq.index
    pos = {d: i for i, d in enumerate(qdates)}
    for d in cal:
        i = pos[d]
        if i < 2:
            sig[d] = False
            continue
        d1, d2 = qdates[i - 1], qdates[i - 2]
        gap = qqq["AdjOpen"].loc[d] / q_adj.loc[d1] - 1.0
        v1 = vix_full.loc[:d1].iloc[-1]
        v2 = vix_full.loc[:d2].iloc[-1]
        dvix = v1 / v2 - 1.0
        sig[d] = bool(gap >= 0.0 and v1 < 25.0 and dvix <= 0.10
                      and q_adj.loc[d1] > q_ema21.loc[d1])
    return pd.Series(sig).reindex(cal)


signal = build_signal()

# trailing vol available at each window open (value through t-1)
qdates = list(qqq.index)
qpos = {d: i for i, d in enumerate(qdates)}
tvol_at_open = {}
for d in cal:
    prev = qdates[qpos[d] - 1]
    tvol_at_open[d] = float(tvol_through.loc[prev])
tvol_at_open = pd.Series(tvol_at_open).reindex(cal)


# -------------------------------------------------------------- engines ---
def run_plain(signal):
    """#33's plain hybrid, verbatim accounting (control 1)."""
    rows = []
    prev_leg, equity = "INDEX", 1.0
    for d in cal[1:]:
        leg = "VOL" if signal.loc[d] else "INDEX"
        over = b_over.loc[d] if prev_leg == "VOL" else q_over.loc[d]
        intra = b_intra.loc[d] if leg == "VOL" else q_intra.loc[d]
        r = (1.0 + over) * (1.0 + intra) - 1.0
        equity *= (1.0 + r)
        rows.append({"date": d, "leg": leg, "prev_leg": prev_leg,
                     "switch": leg != prev_leg, "ret": r, "equity": equity,
                     "basket_c2c": b_c2c.loc[d], "qqq_c2c": q_c2c.loc[d]})
        prev_leg = leg
    return pd.DataFrame(rows).set_index("date")


def run_scaled(signal, target=TARGET_VOL, floor=FLOOR):
    """#35's vol-scaled hybrid, verbatim (control 2). a_t = basket weight."""
    rows = []
    a_prev, equity = 0.0, 1.0          # start 100% index at 10-03 close
    for d in cal[1:]:
        riskon = bool(signal.loc[d])
        tv = tvol_at_open.loc[d]
        w = min(CAP, max(floor, target / tv)) if riskon else 0.0
        a = w if riskon else 0.0
        over = a_prev * b_over.loc[d] + (1.0 - a_prev) * q_over.loc[d]
        intra = a * b_intra.loc[d] + (1.0 - a) * q_intra.loc[d]
        r = (1.0 + over) * (1.0 + intra) - 1.0
        equity *= (1.0 + r)
        rows.append({"date": d, "riskon": riskon,
                     "leg": "VOL" if riskon else "INDEX",
                     "w": w, "a_open": a, "a_prev": a_prev,
                     "trailing_vol": tv, "ret": r, "equity": equity,
                     "basket_c2c": b_c2c.loc[d], "qqq_c2c": q_c2c.loc[d]})
        a_prev = a
    return pd.DataFrame(rows).set_index("date")


def run_defensive(signal, def_over, def_intra, off_name):
    """#36 engine: #35 + risk-off days hold the defensive leg (100%).

    Allocation at open t: (a_basket, a_qqq, a_def).
      risk-on : (w_t, 1 - w_t, 0)      — identical to #35
      risk-off: (0, 0, 1)              — 100% defensive leg
    Overnight of day t is earned at the allocation set at open t-1;
    intraday of day t at the allocation set at open t (the #33/#35
    convention, generalised to three holdings). Start (0,0,1) at the
    2022-10-03 close (the risk-off allocation).
    """
    rows = []
    a_prev = (0.0, 0.0, 1.0)
    equity = 1.0
    for d in cal[1:]:
        riskon = bool(signal.loc[d])
        tv = tvol_at_open.loc[d]
        w = min(CAP, max(FLOOR, TARGET_VOL / tv)) if riskon else 0.0
        a = (w, 1.0 - w, 0.0) if riskon else (0.0, 0.0, 1.0)
        over = (a_prev[0] * b_over.loc[d] + a_prev[1] * q_over.loc[d]
                + a_prev[2] * def_over.loc[d])
        intra = (a[0] * b_intra.loc[d] + a[1] * q_intra.loc[d]
                 + a[2] * def_intra.loc[d])
        r = (1.0 + over) * (1.0 + intra) - 1.0
        equity *= (1.0 + r)
        rows.append({"date": d, "riskon": riskon,
                     "leg": "VOL" if riskon else "INDEX",
                     "off_leg": off_name, "w": w,
                     "a_basket": a[0], "a_qqq": a[1], "a_def": a[2],
                     "trailing_vol": tv, "ret": r, "equity": equity,
                     "basket_c2c": b_c2c.loc[d], "qqq_c2c": q_c2c.loc[d],
                     "shy_c2c": shy_c2c.loc[d]})
        a_prev = a
    return pd.DataFrame(rows).set_index("date")


def gate_check(daily):
    r = daily["ret"]
    out = {"overall": stats_from_returns(daily.index, r.values)}
    for g, (a, b) in GATE_PERIODS.items():
        rr = r.loc[a:b]
        out[g] = stats_from_returns(rr.index, rr.values)
    for nm, (a, b) in [("tune", TUNE), ("test", TEST)]:
        rr = r.loc[a:b]
        out[nm] = stats_from_returns(rr.index, rr.values)
    beats = out["overall"]["total"] > BENCH["SPY"]["overall"]["total"] \
        and out["overall"]["total"] > BENCH["QQQ"]["overall"]["total"]
    subs = sum(1 for g in GATE_PERIODS
               if out[g]["total"] > BENCH["SPY"][g]["total"]
               and out[g]["total"] > BENCH["QQQ"][g]["total"])
    dd_ok = out["overall"]["maxDD"] >= BENCH["SPY"]["overall"]["maxDD"] - 0.05
    sh_ok = out["overall"]["sharpe"] >= BENCH["SPY"]["overall"]["sharpe"]
    out["gate"] = {"beats_both_overall": bool(beats),
                   "subperiods_beaten": int(subs),
                   "consistency_ok": bool(subs >= 2),
                   "drawdown_ok": bool(dd_ok), "sharpe_ok": bool(sh_ok),
                   "PASS": bool(beats and subs >= 2 and dd_ok and sh_ok)}
    return out


def regime_diagnostics(dd):
    """Switches / whipsaws / stints / hit rate — frozen-signal diagnostics."""
    leg = dd["leg"]
    sw_mask = leg != leg.shift(1)
    sw_mask.iloc[0] = False
    sw_pos = [dd.index.get_loc(d) for d in dd.index[sw_mask]]
    whips = 0
    for j, p in enumerate(sw_pos):
        for p2 in sw_pos[j + 1:]:
            if p2 - p <= 2:
                whips += 1
                break
    stints, cur, cnt = [], leg.iloc[0], 1
    for x in leg.iloc[1:]:
        if x == cur:
            cnt += 1
        else:
            stints.append(cnt)
            cur, cnt = x, 1
    stints.append(cnt)
    riskon = dd[dd["leg"] == "VOL"]
    return {"days_total": int(len(dd)), "days_vol": int((leg == "VOL").sum()),
            "days_index": int((leg == "INDEX").sum()),
            "switches": int(sw_mask.sum()), "whipsaws_within_2d": int(whips),
            "median_stint_days": float(np.median(stints)),
            "riskon_hit_rate": float(
                (riskon["basket_c2c"] > riskon["qqq_c2c"]).mean()),
            "riskon_mean_excess": float(
                (riskon["basket_c2c"] - riskon["qqq_c2c"]).mean())}


def dd_anatomy(dd, label):
    """Worst peak-to-trough episode of a daily equity frame."""
    eq = pd.Series(dd["equity"].values, index=dd.index)
    eq = pd.concat([pd.Series([1.0], index=[cal[0]]), eq])
    run_max = eq.cummax()
    dd_series = eq / run_max - 1.0
    trough_d = dd_series.idxmin()
    peak_d = eq.loc[:trough_d].idxmax()
    depth = float(dd_series.loc[trough_d])
    after = eq.loc[trough_d:]
    rec = after[after >= eq.loc[peak_d]]
    rec_d = rec.index[0] if len(rec) else None
    seg = dd.loc[peak_d:trough_d]
    out = {"label": label, "peak_date": str(peak_d.date()),
           "trough_date": str(trough_d.date()), "depth": depth,
           "recovery_date": str(rec_d.date()) if rec_d is not None else None,
           "basket_cum_over_episode": float(
               (1.0 + b_c2c.loc[peak_d:trough_d].iloc[1:]).prod() - 1.0),
           "qqq_cum_over_episode": float(
               (1.0 + q_c2c.loc[peak_d:trough_d].iloc[1:]).prod() - 1.0),
           "shy_cum_over_episode": float(
               (1.0 + shy_c2c.loc[peak_d:trough_d].iloc[1:]).prod() - 1.0),
           "days_in_episode": int(len(seg))}
    if "riskon" in dd.columns:
        eseg = dd.loc[peak_d:trough_d]
        out["riskon_days_in_episode"] = int(eseg["riskon"].sum())
        out["riskoff_days_in_episode"] = int((~eseg["riskon"]).sum())
        wseg = eseg[eseg["riskon"]]
        out["w_mean_riskon_in_episode"] = float(wseg["w"].mean()) \
            if len(wseg) else None
        out["trailing_vol_at_peak"] = float(dd["trailing_vol"].loc[peak_d]) \
            if peak_d in dd.index else None
        out["trailing_vol_at_trough"] = float(
            dd["trailing_vol"].loc[trough_d])
    return out


def best_month_removed(dd):
    lr = np.log1p(dd["ret"])
    monthly = lr.groupby(dd.index.to_period("M")).sum()
    bm = monthly.idxmax()
    sub = dd[dd.index.to_period("M") != bm]
    return {"month": str(bm), "month_log_contrib": float(monthly.max()),
            "overall_after": gate_check(sub)["overall"],
            "gate_after": gate_check(sub)["gate"]}


def restricted_path_dd(rets):
    """Max peak-to-trough of a path compounded over the given days only."""
    eq = np.cumprod(1.0 + np.asarray(rets, dtype=float))
    curve = np.concatenate([[1.0], eq])
    dd = curve / np.maximum.accumulate(curve) - 1.0
    return float(dd.min())


def opportunity_cost(daily):
    """Pre-registered opportunity-cost accounting for the SHY off-leg."""
    off = daily[~daily["riskon"]]
    off_dates = off.index
    n_off = int(len(off))
    q_off = q_c2c.loc[off_dates]
    s_off = shy_c2c.loc[off_dates]
    q_comp = float((1.0 + q_off).prod() - 1.0)
    s_comp = float((1.0 + s_off).prod() - 1.0)
    # risk-off stints (consecutive OFF days in the daily frame)
    stints = []
    cur = []
    for d, on in zip(daily.index, daily["riskon"]):
        if not on:
            cur.append(d)
        elif cur:
            stints.append(cur)
            cur = []
    if cur:
        stints.append(cur)
    stint_rows = []
    for st in stints:
        qc = float((1.0 + q_c2c.loc[st]).prod() - 1.0)
        sc = float((1.0 + shy_c2c.loc[st]).prod() - 1.0)
        stint_rows.append({"start": str(st[0].date()),
                           "end": str(st[-1].date()), "days": len(st),
                           "qqq_cum": qc, "shy_cum": sc,
                           "give_up": qc - sc})
    stint_rows.sort(key=lambda x: -x["give_up"])
    lens = [s["days"] for s in stint_rows]
    # Jan-Apr 2025 episode (#35's worst): 2025-01-22 -> 2025-04-08
    ep = daily.loc["2025-01-22":"2025-04-08"]
    out = {
        "n_riskoff_days": n_off,
        "n_riskoff_stints": len(stint_rows),
        "median_riskoff_stint_days": float(np.median(lens)),
        "qqq_compounded_on_riskoff_days": q_comp,
        "shy_compounded_on_riskoff_days": s_comp,
        "total_give_up_pp": (q_comp - s_comp) * 100.0,
        "qqq_maxdd_riskoff_days_only": restricted_path_dd(q_off.values),
        "shy_maxdd_riskoff_days_only": restricted_path_dd(s_off.values),
        "episode_2025_jan_apr": {
            "peak": "2025-01-22", "trough": "2025-04-08",
            "qqq_cum": float((1.0 + q_c2c.loc[
                "2025-01-23":"2025-04-08"]).prod() - 1.0),
            "shy_cum": float((1.0 + shy_c2c.loc[
                "2025-01-23":"2025-04-08"]).prod() - 1.0),
            "riskoff_days_in_episode": int((~ep["riskon"]).sum()),
            "riskon_days_in_episode": int(ep["riskon"].sum())},
        "worst_snapback_stints": stint_rows[:3],
        "n_stints_qqq_up_3pct_or_more": int(
            sum(1 for s in stint_rows if s["qqq_cum"] >= 0.03)),
        "n_stints_where_shy_beat_qqq": int(
            sum(1 for s in stint_rows if s["give_up"] < 0.0)),
    }
    return out


# ------------------------------------------------------------- controls ---
daily_plain = run_plain(signal)
res_plain = gate_check(daily_plain)
p = res_plain["overall"]
print(f"CONTROL 1 plain hybrid: {p['total']*100:+.1f}% Sh {p['sharpe']:.2f} "
      f"DD {p['maxDD']*100:.1f}% (expect +1017.8% / 1.43 / -36.2%)",
      flush=True)
repro_plain = abs(p["total"] - 10.178) < 0.01 \
    and abs(p["maxDD"] + 0.362) < 0.005 and abs(p["sharpe"] - 1.43) < 0.01

daily_35 = run_scaled(signal)
res_35 = gate_check(daily_35)
v = res_35["overall"]
print(f"CONTROL 2 vol-scaled #35: {v['total']*100:+.1f}% Sh {v['sharpe']:.2f} "
      f"DD {v['maxDD']*100:.1f}% (expect +644.3% / 1.60 / -28.5%)",
      flush=True)
repro_35 = abs(v["total"] - 6.443) < 0.01 \
    and abs(v["maxDD"] + 0.285) < 0.005 and abs(v["sharpe"] - 1.60) < 0.01
print(f"CONTROLS REPRODUCE: plain={repro_plain} scaled35={repro_35}",
      flush=True)
if not (repro_plain and repro_35):
    raise SystemExit("CONTROL MISMATCH — stopping; new numbers not trusted")

diag_35 = regime_diagnostics(daily_35)

# ------------------------------------------------------------- primary ----
daily_p = run_defensive(signal, s_over, s_intra, "SHY")
res_p = gate_check(daily_p)
diag_p = regime_diagnostics(daily_p)
w_on = daily_p.loc[daily_p["riskon"], "w"]
sizing = {
    "target_vol": TARGET_VOL, "floor": FLOOR,
    "w_mean_riskon": float(w_on.mean()), "w_median_riskon": float(w_on.median()),
    "w_min_riskon": float(w_on.min()), "w_max_riskon": float(w_on.max()),
    "share_riskon_at_cap": float((w_on >= CAP).mean()),
    "share_riskon_at_floor": float((w_on <= FLOOR).mean()),
    "avg_basket_exposure_all_days": float(daily_p["a_basket"].mean()),
    "avg_def_exposure_all_days": float(daily_p["a_def"].mean()),
}
ov = res_p["overall"]
print(f"PRIMARY #36 (off=SHY): {ov['total']*100:+.1f}% "
      f"Sh {ov['sharpe']:.2f} DD {ov['maxDD']*100:.1f}% "
      f"gate PASS={res_p['gate']['PASS']} (subs {res_p['gate']['subperiods_beaten']}/3)",
      flush=True)
print(f"  diag match #35: switches {diag_p['switches']} vs {diag_35['switches']}, "
      f"whips {diag_p['whipsaws_within_2d']} vs {diag_35['whipsaws_within_2d']}, "
      f"hit {diag_p['riskon_hit_rate']:.3f} vs {diag_35['riskon_hit_rate']:.3f}",
      flush=True)

oc = opportunity_cost(daily_p)
print(f"  OPP-COST: off days {oc['n_riskoff_days']}, QQQ on off days "
      f"{oc['qqq_compounded_on_riskoff_days']*100:+.1f}% vs SHY "
      f"{oc['shy_compounded_on_riskoff_days']*100:+.1f}% "
      f"(give-up {oc['total_give_up_pp']:.1f}pp); off-day-only maxDD "
      f"QQQ {oc['qqq_maxdd_riskoff_days_only']*100:.1f}% vs SHY "
      f"{oc['shy_maxdd_riskoff_days_only']*100:.1f}%", flush=True)

anat_p = dd_anatomy(daily_p, "defensive-leg hybrid (primary, off=SHY)")
anat_35 = dd_anatomy(daily_35, "vol-scaled hybrid (#35 control)")
sens_p = best_month_removed(daily_p)
print(f"  ANATOMY primary worst: {anat_p['peak_date']} -> "
      f"{anat_p['trough_date']} {anat_p['depth']*100:.1f}%", flush=True)

# ----------------------------------------------------------- sensitivity --
sens = {}
for nm, dov, div in [("cash_0pct", zero_over, zero_intra),
                     ("SCHD", d_over, d_intra)]:
    dd = run_defensive(signal, dov, div, nm)
    rr = gate_check(dd)
    sens[nm] = {"overall": rr["overall"], "gate": rr["gate"],
                "G1": rr["G1"], "G2": rr["G2"], "G3": rr["G3"],
                "tune": rr["tune"], "test": rr["test"]}
    print(f"SENS off={nm}: {rr['overall']['total']*100:+.1f}% "
          f"Sh {rr['overall']['sharpe']:.2f} DD {rr['overall']['maxDD']*100:.1f}% "
          f"PASS={rr['gate']['PASS']} (subs {rr['gate']['subperiods_beaten']}/3)",
          flush=True)

tradeoff_35 = {
    "vs35_total_pp": float((ov["total"] - v["total"]) * 100),
    "vs35_maxDD_pp": float((abs(v["maxDD"]) - abs(ov["maxDD"])) * 100),
    "vs35_sharpe": float(ov["sharpe"] - v["sharpe"]),
}
print(f"TRADEOFF vs #35: return {tradeoff_35['vs35_total_pp']:+.1f}pp, "
      f"drawdown removed {tradeoff_35['vs35_maxDD_pp']:+.1f}pp", flush=True)

results = {
    "test": 36,
    "design": "test #35 vol-scaled hybrid, risk-off leg QQQ -> SHY (ONE change)",
    "target_vol": TARGET_VOL, "floor": FLOOR, "cap": CAP,
    "vol_window_sessions": VOL_WIN, "price_only": True,
    "off_leg_primary": "SHY",
    "window": [WIN_START, WIN_END], "benchmarks": BENCH,
    "control_reproduction": {
        "plain33": {"expected_total": 10.178, "got_total": p["total"],
                    "expected_maxDD": -0.362, "got_maxDD": p["maxDD"],
                    "expected_sharpe": 1.43, "got_sharpe": p["sharpe"],
                    "reproduces": bool(repro_plain)},
        "scaled35": {"expected_total": 6.443, "got_total": v["total"],
                     "expected_maxDD": -0.285, "got_maxDD": v["maxDD"],
                     "expected_sharpe": 1.60, "got_sharpe": v["sharpe"],
                     "reproduces": bool(repro_35)},
    },
    "control_plain_hybrid": res_plain, "control_scaled35": res_35,
    "control35_diagnostics": diag_35,
    "primary_shy": res_p, "primary_diagnostics": diag_p,
    "primary_sizing": sizing,
    "opportunity_cost": oc,
    "primary_dd_anatomy": anat_p, "control35_dd_anatomy": anat_35,
    "tradeoff_vs_35": tradeoff_35,
    "sensitivity_best_month_removed": sens_p,
    "sensitivity_off_leg": sens,
    "verdict_depends_on_leg_choice": bool(
        len({res_p["gate"]["PASS"], sens["cash_0pct"]["gate"]["PASS"],
             sens["SCHD"]["gate"]["PASS"]}) > 1),
}
with open(os.path.join(BASE, "defensive_leg_hybrid_results.json"), "w") as f:
    json.dump(results, f, indent=2, default=str)

out = daily_p.copy()
out["control35_ret"] = daily_35["ret"].reindex(out.index)
out["control35_equity"] = daily_35["equity"].reindex(out.index)
out.to_csv(os.path.join(BASE, "defensive_leg_hybrid_daily.csv"))
print("WROTE defensive_leg_hybrid_results.json + defensive_leg_hybrid_daily.csv",
      flush=True)
