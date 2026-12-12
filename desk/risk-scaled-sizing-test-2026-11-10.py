"""Test #44 — Risk-scaled sizing on the LIVE #35 vol-scaled hybrid.

PRE-REGISTERED in experiment-register.md (#44 section, 2026-11-10, BEFORE
this run). Buddy's direction as system lead (Ani asked what improvements
can be worked on, 2026-11-10).

RATIONALE: across #23/#25/#41/#42/#43 the one ML capability that works in
this system is RISK prediction (forward-vol IC 0.888, MDD AUC 0.786);
return ranking is noise. The live system's binding constraint is
drawdown. This test gives the risk model the job it can do: SIZING.

ARMS (one change vs #35, fixed in advance):
  A  CONTROL   — test #35 reproduced exactly (engine copied verbatim from
                 vol-scaled-hybrid-test-2026-11-09.py). Must reproduce
                 +644.3% / Sharpe 1.60 / maxDD -28.5%; the #33 plain
                 hybrid must also reproduce +1,017.8% / 1.43 / -36.2%.
                 If either fails: STOP, do not proceed.
  B  TREATMENT — identical to #35 except on risk-on days
                 w' = w * clip(0.60 / predicted_basket_vol20, 0.50, 1.00),
                 predicted_basket_vol20 = equal-weight mean of the basket
                 names' predicted 20-session forward vol from the #25
                 risk models, refit walk-forward exactly as in #42
                 Group 2 (pairs g+20 <= prediction date, RESET_EXT grid,
                 23 features, ridge alpha=1.0, clip [0.05, 2.00]).
                 Freed weight goes to QQQ. Risk-off days unchanged.
  C  SENSITIVITY (readout only, cannot pass) — same as B with
                 w' = w * clip(1 - P_basket, 0.50, 1.00), P_basket the
                 equal-weight mean of name-level P(MDD < -15%) from the
                 same refits.

Prediction timing: the weight for session t is set at its open, so the
prediction is made at the grading-panel index of t-1 (features through
the close of t-1; training pairs with g+20 <= t-1) — #42's discipline
applied at prediction date t-1.

Availability fallback (registered): basket mean over names with a finite
prediction; if fewer than 4 of 8 are finite, factor = 1.00 that day (the
day runs as pure #35). Fallback days are counted and reported.

Refit fidelity gate: refits at the 52 reset dates must reproduce #42's
saved ranker_features_primary.csv risk_pred_vol / risk_p_mdd15 to 1e-6.

PRICE ONLY — no trading costs (Ani's standing direction, 2026-11-09).
Nothing live is touched: no system, paper track, snapshot or dashboard.

Outputs: risk_scaled_sizing_results.json, risk_scaled_sizing_daily.csv.
"""
import json
import os
import sys
from bisect import bisect_right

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

# ============================================================ PART 1 =====
# Hybrid engine — copied verbatim from vol-scaled-hybrid-test-2026-11-09.py
# (which itself reuses test #33's cache and accounting), except: BENCH /
# stats plumbing identical; the amended-gate evaluation is added below.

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
    BENCH[name] = b
print(f"BENCH SPY {BENCH['SPY']['overall']['total']*100:+.1f}% "
      f"Sh {BENCH['SPY']['overall']['sharpe']:.2f} "
      f"DD {BENCH['SPY']['overall']['maxDD']*100:.1f}% | "
      f"QQQ {BENCH['QQQ']['overall']['total']*100:+.1f}% "
      f"Sh {BENCH['QQQ']['overall']['sharpe']:.2f} "
      f"DD {BENCH['QQQ']['overall']['maxDD']*100:.1f}%", flush=True)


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

tvol_through = b_c2c.rolling(VOL_WIN).std(ddof=1) * np.sqrt(252)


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

qdates = list(qqq.index)
qpos = {d: i for i, d in enumerate(qdates)}
tvol_at_open = {}
for d in cal:
    prev = qdates[qpos[d] - 1]
    tvol_at_open[d] = float(tvol_through.loc[prev])
tvol_at_open = pd.Series(tvol_at_open).reindex(cal)


def run_plain(signal):
    """#33's plain hybrid, verbatim accounting (control of the control)."""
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
    """#35's vol-scaled hybrid, verbatim (Arm A control)."""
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


def run_scaled_risk(signal, factor):
    """Arms B/C: #35 with the risk-on weight multiplied by `factor`
    (a Series on cal[1:], 1.00 = no additional scaling). The ONLY change
    vs run_scaled is the marked line."""
    rows = []
    a_prev, equity = 0.0, 1.0
    for d in cal[1:]:
        riskon = bool(signal.loc[d])
        tv = tvol_at_open.loc[d]
        w = min(CAP, max(FLOOR, TARGET_VOL / tv)) if riskon else 0.0
        f = float(factor.loc[d])
        a = (w * f) if riskon else 0.0          # <-- the one change
        over = a_prev * b_over.loc[d] + (1.0 - a_prev) * q_over.loc[d]
        intra = a * b_intra.loc[d] + (1.0 - a) * q_intra.loc[d]
        r = (1.0 + over) * (1.0 + intra) - 1.0
        equity *= (1.0 + r)
        rows.append({"date": d, "riskon": riskon,
                     "leg": "VOL" if riskon else "INDEX",
                     "w35": w, "factor": f, "w": a, "a_open": a,
                     "a_prev": a_prev, "trailing_vol": tv,
                     "ret": r, "equity": equity,
                     "basket_c2c": b_c2c.loc[d], "qqq_c2c": q_c2c.loc[d]})
        a_prev = a
    return pd.DataFrame(rows).set_index("date")


def arm_stats(daily):
    r = daily["ret"]
    out = {"overall": stats_from_returns(daily.index, r.values)}
    for g, (a, b) in GATE_PERIODS.items():
        rr = r.loc[a:b]
        out[g] = stats_from_returns(rr.index, rr.values)
    return out


def amended_gate(res):
    """The amended gate (register, 2026-11-09): beat SPY and QQQ overall
    AND in >= 2 of 3 sub-periods, Sharpe >= SPY, maxDD >= -35% absolute."""
    beats = res["overall"]["total"] > BENCH["SPY"]["overall"]["total"] \
        and res["overall"]["total"] > BENCH["QQQ"]["overall"]["total"]
    subs = sum(1 for g in GATE_PERIODS
               if res[g]["total"] > BENCH["SPY"][g]["total"]
               and res[g]["total"] > BENCH["QQQ"][g]["total"])
    sh_ok = res["overall"]["sharpe"] >= BENCH["SPY"]["overall"]["sharpe"]
    dd_ok = res["overall"]["maxDD"] >= -0.35
    return {"beats_both_overall": bool(beats),
            "subperiods_beaten": int(subs),
            "consistency_ok": bool(subs >= 2),
            "sharpe_ok": bool(sh_ok), "drawdown_ok": bool(dd_ok),
            "PASS": bool(beats and subs >= 2 and sh_ok and dd_ok)}


def dd_anatomy(dd, label):
    """Worst peak-to-trough episode of a daily equity frame (from #35)."""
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
    return {"label": label, "peak_date": str(peak_d.date()),
            "trough_date": str(trough_d.date()), "depth": depth,
            "recovery_date": str(rec_d.date()) if rec_d is not None else None,
            "basket_cum_over_episode": float(
                (1.0 + b_c2c.loc[peak_d:trough_d].iloc[1:]).prod() - 1.0),
            "qqq_cum_over_episode": float(
                (1.0 + q_c2c.loc[peak_d:trough_d].iloc[1:]).prod() - 1.0)}


# ---------------------------------------------------------- controls ----
daily_plain = run_plain(signal)
ov_plain = stats_from_returns(daily_plain.index, daily_plain["ret"].values)
print(f"PLAIN hybrid: {ov_plain['total']*100:+.1f}% Sh {ov_plain['sharpe']:.2f} "
      f"DD {ov_plain['maxDD']*100:.1f}% (expect +1017.8% / 1.43 / -36.2%)",
      flush=True)

daily_a = run_scaled(signal)
res_a = arm_stats(daily_a)
ov_a = res_a["overall"]
saved35 = json.load(open(os.path.join(BASE, "vol_scaled_hybrid_results.json")))
s35 = saved35["primary_scaled"]["overall"]
print(f"ARM A (#35): {ov_a['total']*100:+.1f}% Sh {ov_a['sharpe']:.2f} "
      f"DD {ov_a['maxDD']*100:.1f}% (expect +644.3% / 1.60 / -28.5%)",
      flush=True)

plain_ok = abs(ov_plain["total"] - 10.178) < 0.01 \
    and abs(ov_plain["maxDD"] + 0.362) < 0.005
drift = {"total": ov_a["total"] - s35["total"],
         "sharpe": ov_a["sharpe"] - s35["sharpe"],
         "maxDD": ov_a["maxDD"] - s35["maxDD"]}
a_ok = abs(drift["total"]) < 0.005 and abs(drift["maxDD"]) < 0.002 \
    and abs(drift["sharpe"]) < 0.005
print(f"CONTROL plain reproduces #33: {plain_ok}; "
      f"ARM A reproduces #35: {a_ok} (drift total {drift['total']:+.2e}, "
      f"sharpe {drift['sharpe']:+.2e}, maxDD {drift['maxDD']:+.2e})",
      flush=True)
if not (plain_ok and a_ok):
    raise SystemExit("CONTROL MISMATCH — stopping; treatment numbers "
                     "would not be trusted (per the registration).")


# ============================================================ PART 2 =====
# Risk layer — panels from the validated grading harness (exec'd prefix,
# exactly as ranker_build_features.py does), and the risk-feature /
# walk-forward-refit code copied VERBATIM from ranker_build_features.py
# (segments extracted from that file at runtime so the copy cannot drift).
print("building grading panels (harness prefix)...", flush=True)
src = open(os.path.join(BASE, "grading-system-test-2026-11-08.py")).read()
marker = "simulation: 20-session resets"
assert marker in src
prefix = src.split(marker)[0]
ns = {"__name__": "grading_panels"}
exec(compile(prefix, "grading-system-test-2026-11-08.py [panel prefix]",
             "exec"), ns)

panel_cal = ns["cal"]
T = ns["T"]; N = ns["N"]; UNIVERSE = ns["UNIVERSE"]; uix = ns["uix"]
print(f"panels: T={T} N={N} cal {panel_cal[0].date()}..{panel_cal[-1].date()}",
      flush=True)
for s in BASKET:
    assert s in uix, f"basket name {s} not in the grading universe"

rb = open(os.path.join(BASE, "ranker_build_features.py")).read().splitlines()


def _segment(start_marker, end_marker):
    i = next(k for k, ln in enumerate(rb) if start_marker in ln)
    j = next(k for k, ln in enumerate(rb) if end_marker in ln and k > i)
    return "\n".join(rb[i:j])


seg_ns = dict(ns)
seg_ns.update({"np": np, "pd": pd, "json": json, "os": os,
               "G_CTRL": ns["G2"], "C_CTRL": ns["C2"],
               "adj_series": ns["adj"], "prices_series": ns["prices"]})
# segment 1 tail: start_idx / RESETS / WEEKLY / ATR14 / realised_vol_ann
exec(compile(_segment('start_idx = int(cal.get_loc("2022-10-03"))',
                      "# ---------------- 2. tone layer"),
             "ranker_build_features.py [segment 1 tail]", "exec"), seg_ns)
# segment 3: the 23 risk features + forward_risk_labels + risk_refits
exec(compile(_segment("# ---------------- 3. risk layer",
                      'print("refits: primary grid..."'),
             "ranker_build_features.py [segment 3: risk layer]", "exec"),
     seg_ns)

risk_refits = seg_ns["risk_refits"]
forward_risk_labels = seg_ns["forward_risk_labels"]
RISK_X = seg_ns["RISK_X"]
RESET_EXT = seg_ns["RESET_EXT"]
RESETS = seg_ns["RESETS"]
print(f"risk layer built: RISK_X {RISK_X.shape}, grid dates "
      f"{len(RESET_EXT)}, resets {len(RESETS)}", flush=True)

# ------------------------------------------- fidelity gate (vs #42) -----
print("fidelity check: verbatim #42 refits at the 52 reset dates...",
      flush=True)
risk_at_resets = risk_refits(RESET_EXT, RESETS)
saved_feat = pd.read_csv(os.path.join(BASE, "ranker_features_primary.csv"))
fid = {}
for col, key in [("risk_pred_vol", "pred_vol"), ("risk_p_mdd15", "p_mdd15")]:
    diffs, nan_mismatch = [], 0
    for _, row in saved_feat.iterrows():
        pi = RESETS.index(int(panel_cal.get_loc(pd.Timestamp(row["date"]))))
        j = uix[row["ticker"]]
        mine, theirs = risk_at_resets[key][pi, j], row[col]
        if np.isfinite(mine) and np.isfinite(theirs):
            diffs.append(abs(mine - theirs))
        elif np.isfinite(mine) != np.isfinite(theirs):
            nan_mismatch += 1
    fid[col] = {"max_abs_diff": float(np.max(diffs)) if diffs else None,
                "n_compared": int(len(diffs)),
                "nan_pattern_mismatches": int(nan_mismatch)}
    print(f"  {col}: max|diff| {fid[col]['max_abs_diff']:.3e} over "
          f"{fid[col]['n_compared']} values, NaN mismatches "
          f"{fid[col]['nan_pattern_mismatches']}", flush=True)
fid_ok = all(v["max_abs_diff"] is not None and v["max_abs_diff"] <= 1e-6
             and v["nan_pattern_mismatches"] == 0 for v in fid.values())
print(f"FIDELITY GATE (tolerance 1e-6): {fid_ok}", flush=True)
if not fid_ok:
    raise SystemExit("FIDELITY GATE FAILED — the refit machinery does not "
                     "reproduce #42's saved predictions; stopping.")

# --------------------------------- daily walk-forward predictions -------
# The weight for hybrid session t is set at its open -> prediction made at
# panel index of t-1. Distinct eligible training sets {g: g+20 <= d} are
# prefixes of the sorted grid, so prediction dates sharing a prefix share
# one fit (identical protocol; an implementation cache, verified below
# against the verbatim function on the reset dates).
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.preprocessing import StandardScaler


def risk_refits_daily(grid_dates, predict_dates):
    """risk_refits (verbatim #42 semantics) with fit caching across
    prediction dates that share the same eligible training prefix."""
    out = {"pred_vol": np.full((len(predict_dates), N), np.nan),
           "pred_mdd": np.full((len(predict_dates), N), np.nan),
           "p_mdd15": np.full((len(predict_dates), N), np.nan),
           "n_train": np.zeros(len(predict_dates), dtype=int)}
    lab = {}
    for g in grid_dates:
        if g + 20 > T - 1:
            continue
        fv = np.full(N, np.nan); md = np.full(N, np.nan)
        for j in range(N):
            fv[j], md[j] = forward_risk_labels(g, j)
        lab[g] = (fv, md)
    grid_sorted = sorted(g for g in grid_dates if g in lab)
    groups = {}
    for pi, d in enumerate(predict_dates):
        k = bisect_right(grid_sorted, d - 20)
        groups.setdefault(k, []).append((pi, d))
    for k, items in sorted(groups.items()):
        pairs = grid_sorted[:k]
        if not pairs:
            continue
        Xtr_list, yv, ym = [], [], []
        for g in pairs:
            fv, md = lab[g]
            ok = np.isfinite(fv) & np.isfinite(md)
            if ok.sum() == 0:
                continue
            Xtr_list.append(RISK_X[g][ok])
            yv.append(fv[ok]); ym.append(md[ok])
        if not Xtr_list:
            continue
        Xtr = np.vstack(Xtr_list)
        yv = np.concatenate(yv); ym = np.concatenate(ym)
        for pi, d in items:
            out["n_train"][pi] = len(yv)
        if len(yv) < 30:
            continue
        med = np.nanmedian(Xtr, axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        Xtr_i = np.where(np.isfinite(Xtr), Xtr, med)
        sc = StandardScaler().fit(Xtr_i)
        Xtr_s = sc.transform(Xtr_i)
        m_vol = Ridge(alpha=1.0).fit(Xtr_s, yv)
        m_mdd = Ridge(alpha=1.0).fit(Xtr_s, ym)
        ybin = (ym < -0.15).astype(int)
        m_log = None
        if 0 < ybin.sum() < len(ybin):
            m_log = LogisticRegression(C=1.0, max_iter=1000).fit(Xtr_s, ybin)
        for pi, d in items:
            Xd = RISK_X[d]
            Xd_i = np.where(np.isfinite(Xd), Xd, med)
            Xd_s = sc.transform(Xd_i)
            out["pred_vol"][pi] = np.clip(m_vol.predict(Xd_s), 0.05, 2.00)
            out["pred_mdd"][pi] = m_mdd.predict(Xd_s)
            if m_log is not None:
                out["p_mdd15"][pi] = m_log.predict_proba(Xd_s)[:, 1]
    return out


# cache-equivalence check on the reset dates (must be exact vs verbatim)
risk_daily_at_resets = risk_refits_daily(RESET_EXT, RESETS)
for key in ["pred_vol", "pred_mdd", "p_mdd15"]:
    a = risk_at_resets[key]; b = risk_daily_at_resets[key]
    both = np.isfinite(a) & np.isfinite(b)
    md = float(np.max(np.abs(a[both] - b[both]))) if both.any() else 0.0
    nm = int((np.isfinite(a) != np.isfinite(b)).sum())
    print(f"  cache-equivalence {key}: max|diff| {md:.3e}, "
          f"NaN mismatches {nm}", flush=True)
    assert md <= 1e-9 and nm == 0, f"cache-equivalence FAILED for {key}"
assert (risk_at_resets["n_train"] == risk_daily_at_resets["n_train"]).all()
print("cache-equivalence vs verbatim refits: EXACT", flush=True)

# prediction dates: panel index of (t-1) for every return session t
ret_dates = list(cal[1:])
pred_idx = []
for d in ret_dates:
    p = panel_cal.get_loc(d)
    assert isinstance(p, (int, np.integer)), f"panel date lookup failed {d}"
    pred_idx.append(int(p) - 1)
assert all(pred_idx[i] < pred_idx[i + 1] for i in range(len(pred_idx) - 1))
print(f"daily predictions: {len(pred_idx)} dates, panel idx "
      f"{pred_idx[0]}..{pred_idx[-1]}", flush=True)
risk_daily = risk_refits_daily(RESET_EXT, pred_idx)
print(f"daily refits done: n_train first/last "
      f"{risk_daily['n_train'][0]}/{risk_daily['n_train'][-1]}", flush=True)

basket_j = [uix[s] for s in BASKET]
pred_vol_basket, p_basket = {}, {}
nfin_vol, nfin_p = {}, {}
for row, d in enumerate(ret_dates):
    pv = risk_daily["pred_vol"][row, basket_j]
    pm = risk_daily["p_mdd15"][row, basket_j]
    ok_v = np.isfinite(pv); ok_p = np.isfinite(pm)
    nfin_vol[d] = int(ok_v.sum()); nfin_p[d] = int(ok_p.sum())
    pred_vol_basket[d] = float(np.mean(pv[ok_v])) if ok_v.any() else np.nan
    p_basket[d] = float(np.mean(pm[ok_p])) if ok_p.any() else np.nan

MIN_NAMES = 4     # registered availability fallback
factor_b, factor_c = {}, {}
fb_fallback_days, fc_fallback_days = 0, 0
for d in ret_dates:
    if nfin_vol[d] >= MIN_NAMES and np.isfinite(pred_vol_basket[d]):
        factor_b[d] = float(np.clip(0.60 / pred_vol_basket[d], 0.50, 1.00))
    else:
        factor_b[d] = 1.00
        fb_fallback_days += 1
    if nfin_p[d] >= MIN_NAMES and np.isfinite(p_basket[d]):
        factor_c[d] = float(np.clip(1.00 - p_basket[d], 0.50, 1.00))
    else:
        factor_c[d] = 1.00
        fc_fallback_days += 1
factor_b = pd.Series(factor_b).reindex(cal[1:])
factor_c = pd.Series(factor_c).reindex(cal[1:])
print(f"factors built: B fallback days {fb_fallback_days}, "
      f"C fallback days {fc_fallback_days} (of {len(ret_dates)})",
      flush=True)


# ============================================================ PART 3 =====
# Arms B/C, diagnostics, verdict, outputs.

daily_b = run_scaled_risk(signal, factor_b)
daily_c = run_scaled_risk(signal, factor_c)
res_b = arm_stats(daily_b)
res_c = arm_stats(daily_c)
gate_a, gate_b, gate_c = (amended_gate(res_a), amended_gate(res_b),
                          amended_gate(res_c))

for lbl, res, gt in [("A control (#35)", res_a, gate_a),
                     ("B risk-vol scaled", res_b, gate_b),
                     ("C risk-P(MDD) scaled", res_c, gate_c)]:
    o = res["overall"]
    print(f"{lbl}: {o['total']*100:+.1f}% Sh {o['sharpe']:.2f} "
          f"DD {o['maxDD']*100:.1f}% | G1 {res['G1']['total']*100:+.1f}% "
          f"G2 {res['G2']['total']*100:+.1f}% G3 {res['G3']['total']*100:+.1f}% "
          f"| amended gate PASS={gt['PASS']} "
          f"(subs {gt['subperiods_beaten']}/3)", flush=True)


def binding_stats(daily):
    """How often / how hard the risk scaler binds on risk-on days."""
    on = daily[daily["riskon"]]
    bound = on["factor"] < 1.0 - 1e-12
    g3on = on.loc["2025-10-27":"2026-11-06"]
    g3bound = g3on["factor"] < 1.0 - 1e-12
    return {
        "riskon_days": int(len(on)),
        "share_bound": float(bound.mean()) if len(on) else None,
        "mean_factor_riskon": float(on["factor"].mean()) if len(on) else None,
        "mean_weight_reduction_riskon": float(
            (on["w35"] - on["w"]).mean()) if len(on) else None,
        "mean_rel_reduction_riskon": float(
            ((on["w35"] - on["w"]) / on["w35"]).mean()) if len(on) else None,
        "share_at_factor_floor_0.50": float(
            (on["factor"] <= 0.50 + 1e-12).mean()) if len(on) else None,
        "g3_riskon_days": int(len(g3on)),
        "g3_share_bound": float(g3bound.mean()) if len(g3on) else None,
        "g3_mean_factor_riskon": float(
            g3on["factor"].mean()) if len(g3on) else None,
    }


bind_b = binding_stats(daily_b)
bind_c = binding_stats(daily_c)
print(f"BINDING B: {bind_b['share_bound']*100:.1f}% of "
      f"{bind_b['riskon_days']} risk-on days, mean factor "
      f"{bind_b['mean_factor_riskon']:.3f}, mean w cut "
      f"{bind_b['mean_weight_reduction_riskon']*100:.1f}pp", flush=True)
print(f"BINDING C: {bind_c['share_bound']*100:.1f}% of "
      f"{bind_c['riskon_days']} risk-on days, mean factor "
      f"{bind_c['mean_factor_riskon']:.3f}, mean w cut "
      f"{bind_c['mean_weight_reduction_riskon']*100:.1f}pp", flush=True)

anat_a = dd_anatomy(daily_a, "Arm A — #35 control")
anat_b = dd_anatomy(daily_b, "Arm B — risk-vol scaled")
anat_c = dd_anatomy(daily_c, "Arm C — risk-P(MDD) scaled")
for a in (anat_a, anat_b, anat_c):
    print(f"ANATOMY {a['label']}: {a['peak_date']} -> {a['trough_date']} "
          f"depth {a['depth']*100:.1f}% (basket {a['basket_cum_over_episode']*100:+.1f}%, "
          f"QQQ {a['qqq_cum_over_episode']*100:+.1f}%)", flush=True)

# ------------------------------------------------------------- verdict ----
dd_improve_pp = (res_b["overall"]["maxDD"] - res_a["overall"]["maxDD"]) * 100
ret_retained = res_b["overall"]["total"] / res_a["overall"]["total"]
bar = {
    "dd_improvement_pp": float(dd_improve_pp),
    "dd_leg_pass": bool(dd_improve_pp >= 3.0),
    "return_retained_frac": float(ret_retained),
    "return_leg_pass": bool(ret_retained >= 0.85),
    "amended_gate_pass": bool(gate_b["PASS"]),
}
bar["PASS"] = bool(bar["dd_leg_pass"] and bar["return_leg_pass"]
                   and bar["amended_gate_pass"])
print(f"VERDICT BAR: DD improvement {dd_improve_pp:+.2f}pp "
      f"({'PASS' if bar['dd_leg_pass'] else 'FAIL'}), return retained "
      f"{ret_retained*100:.1f}% ({'PASS' if bar['return_leg_pass'] else 'FAIL'}), "
      f"amended gate {'PASS' if bar['amended_gate_pass'] else 'FAIL'} "
      f"-> ARM B {'PASSES' if bar['PASS'] else 'FAILS'} test #44",
      flush=True)

g3_focus = {
    "benchmarks": {"SPY": BENCH["SPY"]["G3"], "QQQ": BENCH["QQQ"]["G3"]},
    "A": res_a["G3"], "B": res_b["G3"], "C": res_c["G3"],
    "B_minus_A_total_pp": float(
        (res_b["G3"]["total"] - res_a["G3"]["total"]) * 100),
    "C_minus_A_total_pp": float(
        (res_c["G3"]["total"] - res_a["G3"]["total"]) * 100),
    "B_binding_in_G3": {"share_bound": bind_b["g3_share_bound"],
                        "mean_factor": bind_b["g3_mean_factor_riskon"],
                        "riskon_days": bind_b["g3_riskon_days"]},
    "C_binding_in_G3": {"share_bound": bind_c["g3_share_bound"],
                        "mean_factor": bind_c["g3_mean_factor_riskon"],
                        "riskon_days": bind_c["g3_riskon_days"]},
}

results = {
    "test": 44,
    "design": "test #35 + walk-forward predicted-risk scaling of the "
              "risk-on basket weight (Arm B: predicted vol; Arm C: "
              "predicted P(MDD<-15%), readout only)",
    "price_only": True,
    "window": [WIN_START, WIN_END],
    "benchmarks": BENCH,
    "control_reproduction": {
        "plain_hybrid_expected": {"total": 10.178, "sharpe": 1.43,
                                  "maxDD": -0.362},
        "plain_hybrid_got": ov_plain, "plain_reproduces": bool(plain_ok),
        "armA_expected_from_35": s35, "armA_got": ov_a,
        "armA_drift_vs_saved_35": drift, "armA_reproduces": bool(a_ok)},
    "refit_fidelity_vs_42_csv": fid,
    "refit_fidelity_gate_pass": bool(fid_ok),
    "daily_refits": {
        "n_prediction_dates": int(len(pred_idx)),
        "n_train_first": int(risk_daily["n_train"][0]),
        "n_train_last": int(risk_daily["n_train"][-1]),
        "fallback_days_B": int(fb_fallback_days),
        "fallback_days_C": int(fc_fallback_days)},
    "armA_control": {**res_a, "amended_gate": gate_a},
    "armB_treatment": {**res_b, "amended_gate": gate_b},
    "armC_sensitivity": {**res_c, "amended_gate": gate_c},
    "binding_B": bind_b, "binding_C": bind_c,
    "dd_anatomy": {"A": anat_a, "B": anat_b, "C": anat_c},
    "g3_focus": g3_focus,
    "verdict_bar": bar,
    "verdict": "PASS" if bar["PASS"] else "FAIL",
}
with open(os.path.join(BASE, "risk_scaled_sizing_results.json"), "w") as f:
    json.dump(results, f, indent=2, default=str)

out = pd.DataFrame({
    "riskon": signal.reindex(cal[1:]).values,
    "trailing_vol": tvol_at_open.reindex(cal[1:]).values,
    "w_a": daily_a["w"].values,
    "pred_vol_basket": [pred_vol_basket[d] for d in ret_dates],
    "n_pred_vol": [nfin_vol[d] for d in ret_dates],
    "factor_b": factor_b.values,
    "w_b": daily_b["w"].values,
    "p_basket": [p_basket[d] for d in ret_dates],
    "n_pred_p": [nfin_p[d] for d in ret_dates],
    "factor_c": factor_c.values,
    "w_c": daily_c["w"].values,
    "ret_a": daily_a["ret"].values, "equity_a": daily_a["equity"].values,
    "ret_b": daily_b["ret"].values, "equity_b": daily_b["equity"].values,
    "ret_c": daily_c["ret"].values, "equity_c": daily_c["equity"].values,
    "basket_c2c": daily_a["basket_c2c"].values,
    "qqq_c2c": daily_a["qqq_c2c"].values,
}, index=cal[1:])
out.index.name = "date"
out.to_csv(os.path.join(BASE, "risk_scaled_sizing_daily.csv"))
print("WROTE risk_scaled_sizing_results.json + risk_scaled_sizing_daily.csv",
      flush=True)
print(f"TEST #44 VERDICT: {results['verdict']}", flush=True)
