#!/usr/bin/env python3
"""TEST #71 — #33 basket expansion (experiment-register.md, section #71,
registered 2026-11-12 at Ani's direction).

Question: does widening the #33 risk-on basket beyond the 8 pure-play
builders improve the system? Everything else frozen exactly as #33:
same regime rules, risk-off = 100% QQQ, equal weight, window
2022-10-03 -> 2026-11-04, costs 7.5 bps x sum|delta| at each open
rebalance (the #58 segment-accounting placement).

Machinery: the final-engine harness (final-engine-backtest-2026-11-12.py)
is imported and its Chassis33 used VERBATIM for the controls (C1 both
windows, C2 costed twin). Variants run on a generalised copy of #58's
run_weights over an arbitrary basket; the generalised runner is first
proven byte-identical (max |dRet| < 1e-12) to the verbatim run_weights
on the control basket before any variant figure is read.

CONTROL GATE: if C1 (either window) or C2 does not reproduce its pinned
reference (+1,017.8% price-only published window; +1,078.9% price-only
engine window; +618.17% costed engine window), the script stops with
CONTROL_FAIL and no variant is evaluated.

Variants:
  CTRL  = the 8 #33 names (IREN/CRWV/NBIS/APLD/CIFR/WULF/CORZ/COHR)
  X32   = all 32 names of the Desk-overlap panel (fe.UNIVERSE)
  X16   = CTRL + 8 nearest-theme AI-infra names chosen BY THEME ONLY
          (decided before any variant was run; see X16_ADD below)

Price sources: data/hybrid_ohlc for QQQ/SPY/CTRL names (#58 cache),
final-engine-audit/engine_ohlc for the other 24 panel names (Phase-1
fetch, same AdjOpen = Open * Adj Close / Close convention).
Listed-history convention (inherited from #58): a name carries target
weight from the basket definition; applied weights renormalise over
names with a valid intraday bar that session, so a not-yet-listed name
simply does not trade until its bars exist.
"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

FILES = os.path.dirname(os.path.abspath(__file__))
COST_BPS = 0.00075
WIN_START, WIN_END = "2022-10-03", "2026-11-04"
FULL_END = "2026-11-06"

spec = importlib.util.spec_from_file_location(
    "fe", os.path.join(FILES, "final-engine-backtest-2026-11-12.py"))
fe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fe)

UNIVERSE = list(fe.UNIVERSE)                     # the 32-name Desk-overlap panel
CTRL = ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"]
# X16 additions — theme criterion (fixed before running): companies whose
# products are direct physical inputs to AI data-centre buildout, nearest
# to the neocloud/builder theme of the control eight:
#   accelerators: NVDA, AMD | HBM/memory: MU | AI-DC networking and
#   interconnect: ANET, AVGO, CRDO | datacentre power: ETN | foundry: TSM
X16_ADD = ["NVDA", "AMD", "MU", "ANET", "AVGO", "CRDO", "ETN", "TSM"]
X16 = CTRL + X16_ADD
assert all(t in UNIVERSE for t in X16), [t for t in X16 if t not in UNIVERSE]
assert len(UNIVERSE) == 32 and len(X16) == 16

# ================= controls (VERBATIM harness) ==========================
chassis = fe.Chassis33()
cal = chassis.make_cal(WIN_END)
sig = chassis.build_signal(cal)
cal_full = chassis.make_cal(FULL_END)
plain_full = chassis.run_plain(chassis.build_signal(cal_full), cal_full)
chk_full = fe.stats_from_returns(plain_full.index, plain_full["ret"].values)
plain_win = chassis.run_plain(sig, cal)
chk_win = fe.stats_from_returns(plain_win.index, plain_win["ret"].values)
qual_none = {d: None for d in cal}
costed_ctrl = chassis.run_weights(sig, cal, qual_none, costed=True)
c2 = fe.stats_from_returns(costed_ctrl.index, costed_ctrl["ret"].values)

controls = {
    "C1_published_window_priceonly": {
        "got": chk_full, "reference": {"total": 10.178, "sharpe": 1.43, "maxDD": -0.362},
        "reproduces": bool(abs(chk_full["total"] - 10.178) < 0.01
                           and abs(chk_full["sharpe"] - 1.43) < 0.01
                           and abs(chk_full["maxDD"] + 0.362) < 0.005)},
    "C1_engine_window_priceonly": {
        "got": chk_win, "reference": {"total": 10.789, "sharpe": 1.46, "maxDD": -0.362},
        "reproduces": bool(abs(chk_win["total"] - 10.789) < 0.015
                           and abs(chk_win["sharpe"] - 1.46) < 0.015
                           and abs(chk_win["maxDD"] + 0.362) < 0.005)},
    "C2_costed_engine_window": {
        "got": c2, "reference": {"total": 6.1817},
        "reproduces": bool(abs(c2["total"] - 6.181715114427421) < 0.005)},
}
controls["ALL_PASS"] = all(v["reproduces"] for v in controls.values()
                           if isinstance(v, dict))
print(json.dumps({"controls": controls}, indent=1, default=str))
if not controls["ALL_PASS"]:
    out = {"status": "CONTROL_FAIL", "controls": controls}
    with open(os.path.join(FILES, "basket-expansion-test-71-2026-11-12-results.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    print("CONTROL_FAIL — stopping, no variant verdicts.")
    sys.exit(1)

# ================= generalised #58 segment machinery ====================
HYB = os.path.join(FILES, "data", "hybrid_ohlc")
ENG = os.path.join(FILES, "final-engine-audit", "engine_ohlc")


def fetch_any(sym):
    for d in (HYB, ENG):
        p = os.path.join(d, f"{sym}.csv")
        if os.path.exists(p):
            df = pd.read_csv(p, index_col=0, parse_dates=True)
            df.index = pd.to_datetime(df.index).tz_localize(None)
            df["AdjOpen"] = df["Open"] * df["Adj Close"] / df["Close"]
            return df
    raise FileNotFoundError(sym)


def leg_returns(df):
    ao, ac = df["AdjOpen"], df["Adj Close"]
    return ao / ac.shift(1) - 1.0, ac / ao - 1.0


ASSETS_ALL = ["QQQ"] + UNIVERSE
QCAL = chassis.qqq.index  # master calendar (raw engine_ohlc files can skip
# sessions the hybrid_ohlc cache carries; reindexing turns a missing bar
# into NaN, i.e. "no valid bar that day" in #58's applied-weight semantics)
OVER, INTRA = {}, {}
for a in ASSETS_ALL:
    o, i = leg_returns(fetch_any(a))
    OVER[a], INTRA[a] = o.reindex(QCAL), i.reindex(QCAL)


def run_variant(basket, costed):
    """#58 run_weights generalised to an arbitrary basket (code mirrored)."""
    assets = ["QQQ"] + list(basket)

    def target_weights(riskon):
        w = {a: 0.0 for a in assets}
        if riskon:
            for s in basket:
                w[s] = 1.0 / len(basket)
        else:
            w["QQQ"] = 1.0
        return w

    def applied_weights(target, d):
        valid = {a: target[a] for a in assets
                 if target[a] > 0 and pd.notna(INTRA[a].loc[d])}
        tot = sum(valid.values())
        if tot <= 0:
            return {a: (1.0 if a == "QQQ" else 0.0) for a in assets}
        return {a: valid.get(a, 0.0) / tot for a in assets}

    def seg_return(weights, seg, d):
        num, den = 0.0, 0.0
        for a in assets:
            if weights[a] > 0 and pd.notna(seg[a].loc[d]):
                num += weights[a] * seg[a].loc[d]; den += weights[a]
        if den <= 0:
            return float(OVER["QQQ"].loc[d] if seg is OVER else INTRA["QQQ"].loc[d])
        return num / den

    rows = []
    eq = 1.0
    prev = {a: (1.0 if a == "QQQ" else 0.0) for a in assets}
    contrib = {a: 0.0 for a in basket}
    for d in cal[1:]:
        riskon = bool(sig.loc[d])
        app = applied_weights(target_weights(riskon), d)
        over = seg_return(prev, OVER, d)
        intra = seg_return(app, INTRA, d)
        delta = sum(abs(app[a] - prev[a]) for a in assets)
        cost = COST_BPS * delta if costed else 0.0
        r = (1.0 + over) * (1.0 - cost) * (1.0 + intra) - 1.0
        eq *= (1.0 + r)
        for a in basket:  # arithmetic attribution (segments, costs excluded)
            if prev[a] > 0 and pd.notna(OVER[a].loc[d]):
                contrib[a] += prev[a] * float(OVER[a].loc[d])
            if app[a] > 0 and pd.notna(INTRA[a].loc[d]):
                contrib[a] += app[a] * float(INTRA[a].loc[d])
        rows.append({"date": d, "riskon": riskon, "ret": r, "equity": eq,
                     "breadth": int(sum(1 for a in basket if app[a] > 0)),
                     "cost": cost})
        prev = app
    return pd.DataFrame(rows).set_index("date"), contrib


# fidelity cross-check: generalised runner on CTRL == verbatim run_weights
gen_ctrl, _ = run_variant(CTRL, costed=True)
max_diff = float(np.max(np.abs(gen_ctrl["ret"].values - costed_ctrl["ret"].values)))
assert max_diff < 1e-12, f"generalised runner diverges from #58 harness: {max_diff}"
print(f"fidelity cross-check: max |dRet| generalised vs verbatim #58 = {max_diff:.2e}")

bench = chassis.bench_on(cal)
riskon_days = int(sig.loc[cal[1:]].sum())
CONTROL_COSTED_TOTAL = c2["total"]
SPY_SHARPE = bench["SPY"]["overall"]["sharpe"]


def bars_for(st):
    subs = sum(1 for g in fe.GATE_PERIODS
               if st[g]["total"] > bench["SPY"][g]["total"]
               and st[g]["total"] > bench["QQQ"][g]["total"])
    dd = st["overall"]["maxDD"]
    if dd >= -0.40:
        dd_pass, dd_note = True, "within -40% reference"
    else:
        excess_ret = st["overall"]["total"] - CONTROL_COSTED_TOTAL
        excess_dd = abs(dd) - 0.40
        dd_pass = bool(excess_ret >= 5.0 * excess_dd)
        dd_note = (f"beyond -40%: excess return over control {excess_ret:+.4f} vs "
                   f"5x excess DD {5.0 * excess_dd:.4f}")
    return {
        "1_beats_control_costed": bool(st["overall"]["total"] > CONTROL_COSTED_TOTAL),
        "2_beats_QQQ_and_SPY": bool(st["overall"]["total"] > bench["QQQ"]["overall"]["total"]
                                    and st["overall"]["total"] > bench["SPY"]["overall"]["total"]),
        "3_subperiods_ge2": bool(subs >= 2), "subperiods_won": subs,
        "4_sharpe_ge_SPY": bool(st["overall"]["sharpe"] >= SPY_SHARPE),
        "5_drawdown_rule": dd_pass, "drawdown_note": dd_note,
        "PASS": bool(st["overall"]["total"] > CONTROL_COSTED_TOTAL
                     and st["overall"]["total"] > bench["QQQ"]["overall"]["total"]
                     and st["overall"]["total"] > bench["SPY"]["overall"]["total"]
                     and subs >= 2
                     and st["overall"]["sharpe"] >= SPY_SHARPE and dd_pass),
    }


results = {"status": "OK", "controls": controls,
           "benchmarks": bench, "riskon_days": riskon_days,
           "universe32": UNIVERSE, "x16_additions": X16_ADD,
           "fidelity_max_diff": max_diff,
           "control_priceonly_engine_window": chk_win,
           "control_priceonly_published_window": chk_full,
           "control_costed": fe.period_stats(
               pd.Series(costed_ctrl["ret"].values, index=costed_ctrl.index)),
           "variants": {}}

for name, basket in [("X16", X16), ("X32", UNIVERSE)]:
    df_c, contrib = run_variant(basket, costed=True)
    df_p, _ = run_variant(basket, costed=False)
    st_c = fe.period_stats(pd.Series(df_c["ret"].values, index=df_c.index))
    st_p = fe.period_stats(pd.Series(df_p["ret"].values, index=df_p.index))
    ron = df_c[df_c["riskon"]]
    worst = min(contrib, key=contrib.get)
    best = max(contrib, key=contrib.get)
    results["variants"][name] = {
        "basket": basket, "costed": st_c, "price_only": st_p,
        "bars": bars_for(st_c),
        "riskon_days": int(df_c["riskon"].sum()),
        "avg_breadth_riskon": float(ron["breadth"].mean()),
        "total_cost_drag": float(df_c["cost"].sum()),
        "worst_contributor": {"ticker": worst, "contribution": contrib[worst]},
        "best_contributor": {"ticker": best, "contribution": contrib[best]},
        "contributions": contrib,
    }
    print(name, json.dumps({"costed_total": st_c["overall"]["total"],
                            "costed_sharpe": st_c["overall"]["sharpe"],
                            "costed_maxDD": st_c["overall"]["maxDD"],
                            "priceonly_total": st_p["overall"]["total"],
                            "bars": results["variants"][name]["bars"],
                            "avg_breadth": results["variants"][name]["avg_breadth_riskon"],
                            "worst": worst}, indent=1, default=str))

# control diagnostics in the same terms
ron_c = gen_ctrl[gen_ctrl["riskon"]]
gen_ctrl_p, _ = run_variant(CTRL, costed=False)
results["control_priceonly_weights_convention"] = fe.period_stats(
    pd.Series(gen_ctrl_p["ret"].values, index=gen_ctrl_p.index))
results["control_diagnostics"] = {
    "riskon_days": int(gen_ctrl["riskon"].sum()),
    "avg_breadth_riskon": float(ron_c["breadth"].mean())}

with open(os.path.join(FILES, "basket-expansion-test-71-2026-11-12-results.json"), "w") as f:
    json.dump(results, f, indent=1, default=str)
print("WROTE basket-expansion-test-71-2026-11-12-results.json")
