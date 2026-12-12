"""Test #35 — Vol-scaled hybrid (Ani approved, 2026-11-09).

ONE change vs test #33's PLAIN hybrid (the ablation): on risk-on days the
volatile leg's portfolio weight is scaled by trailing basket volatility:

    w_t = min(1.00, max(0.25, 0.40 / TRAILING_VOL_t))

remainder (1 - w_t) in the index leg (QQQ), NOT cash. Everything else —
regime rule, fixed basket, index leg, accounting convention, data — is
#33's, reused from its cache (data/hybrid_ohlc/). NO profit-lock.

TRAILING_VOL_t: sample std (ddof=1) of the basket's daily close-to-close
returns over sessions t-20..t-1, x sqrt(252). Point-in-time only.

PRICE ONLY — no trading costs (Ani's standing direction, 2026-11-09).
Corrected evaluation as in #33. Pre-registration in
vol-scaled-hybrid-test-2026-11-09.md (written before this run).

The plain hybrid is re-run here as the CONTROL and must reproduce #33's
+1,017.8% / Sh 1.43 / DD -36.2% before scaled numbers are trusted.

Outputs: vol_scaled_hybrid_results.json, vol_scaled_hybrid_daily.csv.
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
ROB_TARGETS = [0.30, 0.50]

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
    """#33's plain hybrid, verbatim accounting (control)."""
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
    """Vol-scaled hybrid. a_t = basket weight set at open t."""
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
           "days_in_episode": int(len(seg))}
    if "w" in dd.columns:
        wseg = dd.loc[peak_d:trough_d]
        wseg = wseg[wseg["riskon"]]
        out["w_at_peak_day"] = float(dd["w"].loc[peak_d]) \
            if peak_d in dd.index else None
        out["trailing_vol_at_peak"] = float(dd["trailing_vol"].loc[peak_d]) \
            if peak_d in dd.index else None
        out["trailing_vol_at_trough"] = float(
            dd["trailing_vol"].loc[trough_d])
        out["w_mean_riskon_in_episode"] = float(wseg["w"].mean()) \
            if len(wseg) else None
        out["w_min_riskon_in_episode"] = float(wseg["w"].min()) \
            if len(wseg) else None
        out["riskon_days_in_episode"] = int(len(wseg))
        # w on the last risk-on day on/before the peak
        pre = dd.loc[:peak_d]
        pre = pre[pre["riskon"]]
        out["w_last_riskon_before_peak"] = float(pre["w"].iloc[-1]) \
            if len(pre) else None
        out["trailing_vol_last_riskon_before_peak"] = float(
            pre["trailing_vol"].iloc[-1]) if len(pre) else None
    return out


def best_month_removed(dd):
    lr = np.log1p(dd["ret"])
    monthly = lr.groupby(dd.index.to_period("M")).sum()
    bm = monthly.idxmax()
    sub = dd[dd.index.to_period("M") != bm]
    return {"month": str(bm), "month_log_contrib": float(monthly.max()),
            "overall_after": gate_check(sub)["overall"],
            "gate_after": gate_check(sub)["gate"]}


# ------------------------------------------------------------- control ----
daily_ctl = run_plain(signal)
res_ctl = gate_check(daily_ctl)
ctl = res_ctl["overall"]
print(f"CONTROL plain hybrid: {ctl['total']*100:+.1f}% Sh {ctl['sharpe']:.2f} "
      f"DD {ctl['maxDD']*100:.1f}% (expect +1017.8% / 1.43 / -36.2%)",
      flush=True)
repro_ok = abs(ctl["total"] - 10.178) < 0.01 and abs(ctl["maxDD"] + 0.362) < 0.005
print(f"CONTROL REPRODUCES #33: {repro_ok}", flush=True)
if not repro_ok:
    raise SystemExit("CONTROL MISMATCH — stopping; scaled numbers not trusted")

diag_ctl = regime_diagnostics(daily_ctl)
anat_ctl = dd_anatomy(daily_ctl.assign(riskon=daily_ctl["leg"] == "VOL"),
                      "plain hybrid (control)")

# ------------------------------------------------------------- primary ----
daily_s = run_scaled(signal)
res_s = gate_check(daily_s)
diag_s = regime_diagnostics(daily_s)
w_on = daily_s.loc[daily_s["riskon"], "w"]
sizing = {
    "target_vol": TARGET_VOL, "floor": FLOOR,
    "w_mean_riskon": float(w_on.mean()), "w_median_riskon": float(w_on.median()),
    "w_min_riskon": float(w_on.min()), "w_max_riskon": float(w_on.max()),
    "share_riskon_at_cap": float((w_on >= CAP).mean()),
    "share_riskon_at_floor": float((w_on <= FLOOR).mean()),
    "avg_basket_exposure_all_days": float(daily_s["a_open"].mean()),
    "mean_abs_daily_weight_change": float(daily_s["a_open"].diff().abs().mean()),
    "n_days_weight_changed": int((daily_s["a_open"].diff().abs() > 1e-12).sum()),
}
sens_s = best_month_removed(daily_s)
anat_s = dd_anatomy(daily_s, "vol-scaled hybrid (primary)")
ov = res_s["overall"]
print(f"PRIMARY scaled (tgt 40%): {ov['total']*100:+.1f}% "
      f"Sh {ov['sharpe']:.2f} DD {ov['maxDD']*100:.1f}% "
      f"gate PASS={res_s['gate']['PASS']} (subs {res_s['gate']['subperiods_beaten']}/3)",
      flush=True)
print(f"  w on risk-on: mean {sizing['w_mean_riskon']:.2f} "
      f"median {sizing['w_median_riskon']:.2f} min {sizing['w_min_riskon']:.2f} "
      f"max {sizing['w_max_riskon']:.2f}; avg exposure "
      f"{sizing['avg_basket_exposure_all_days']:.2f}", flush=True)

# ----------------------------------------------------------- robustness ---
rob = {}
for tgt in ROB_TARGETS:
    dd = run_scaled(signal, target=tgt)
    rr = gate_check(dd)
    won = dd.loc[dd["riskon"], "w"]
    rob[f"target_{int(tgt*100)}pct"] = {
        "target_vol": tgt, "overall": rr["overall"], "gate": rr["gate"],
        "G1": rr["G1"], "G2": rr["G2"], "G3": rr["G3"],
        "w_mean_riskon": float(won.mean())}
    print(f"ROB target {tgt*100:.0f}%: {rr['overall']['total']*100:+.1f}% "
          f"Sh {rr['overall']['sharpe']:.2f} DD {rr['overall']['maxDD']*100:.1f}% "
          f"PASS={rr['gate']['PASS']}", flush=True)
rob_pass = sum(1 for v in rob.values() if v["gate"]["PASS"])

# tradeoff arithmetic vs control
dd_removed = abs(ctl["maxDD"]) - abs(ov["maxDD"])
ret_given = ctl["total"] - ov["total"]
tradeoff = {
    "plain_total": ctl["total"], "scaled_total": ov["total"],
    "plain_maxDD": ctl["maxDD"], "scaled_maxDD": ov["maxDD"],
    "plain_sharpe": ctl["sharpe"], "scaled_sharpe": ov["sharpe"],
    "drawdown_removed_pp": float(dd_removed * 100),
    "return_surrendered_pp": float(ret_given * 100),
    "return_pp_per_dd_pp": float(ret_given / dd_removed)
    if dd_removed > 0 else None,
}

results = {
    "test": 35,
    "design": "test #33 plain hybrid + vol scaling on volatile leg only",
    "target_vol": TARGET_VOL, "floor": FLOOR, "cap": CAP,
    "vol_window_sessions": VOL_WIN, "price_only": True,
    "window": [WIN_START, WIN_END], "benchmarks": BENCH,
    "control_reproduction": {"expected_total": 10.178,
                             "got_total": ctl["total"],
                             "expected_maxDD": -0.362, "got_maxDD": ctl["maxDD"],
                             "expected_sharpe": 1.43, "got_sharpe": ctl["sharpe"],
                             "reproduces": bool(repro_ok)},
    "control_plain_hybrid": res_ctl, "control_diagnostics": diag_ctl,
    "control_dd_anatomy": anat_ctl,
    "primary_scaled": res_s, "primary_diagnostics": diag_s,
    "sizing": sizing, "sensitivity_best_month_removed": sens_s,
    "primary_dd_anatomy": anat_s, "tradeoff_vs_plain": tradeoff,
    "robustness": rob, "robustness_neighbours_pass": int(rob_pass),
    "robustness_bar": "both neighbours (30%, 50%) pass for a robust pass",
}
with open(os.path.join(BASE, "vol_scaled_hybrid_results.json"), "w") as f:
    json.dump(results, f, indent=2, default=str)

out = daily_s.copy()
out["control_ret"] = daily_ctl["ret"].reindex(out.index)
out["control_equity"] = daily_ctl["equity"].reindex(out.index)
out.to_csv(os.path.join(BASE, "vol_scaled_hybrid_daily.csv"))
print("WROTE vol_scaled_hybrid_results.json + vol_scaled_hybrid_daily.csv",
      flush=True)
