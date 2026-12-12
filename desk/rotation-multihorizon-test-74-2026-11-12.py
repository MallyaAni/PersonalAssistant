#!/usr/bin/env python3
"""TEST #74 — Literature-standard momentum ruler for rotation
(experiment-register.md, section #74, registered 2026-11-12).

#72's leadership ruler was a single trailing 20-session return —
 squarely in the horizon where the literature documents short-term
REVERSAL, not momentum (Jegadeesh & Titman 1993; Moskowitz &
Grinblatt 1999 measure industry momentum over 3-12 months), a
plausible cause of #72's weak 49.7% leadership persistence.
#74 freezes #72's chassis (same regime gate, risk-off = 100% QQQ,
same three baskets, window 2022-10-03 -> 2026-11-04, costs
7.5 bps x sum|delta|, #58 segment accounting) and changes ONLY the
leadership measure: each basket is scored by the equal-weight
average of its ranks (1 = strongest; tied returns share the
average rank) on trailing 21-, 63- and 126-session equal-weight
returns, all computed at the prior close; the top-scoring
(lowest average rank) basket is held on risk-on days. Score ties
-> Builders (ORDER preference), as in #72.

WARM-UP HANDLING: a horizon contributes to a day's score only if
ALL three baskets have a valid trailing return at that horizon
(ranks are only comparable within a common horizon set); the score
is the equal-weight average rank over the horizons available that
day. If no horizon is available for all three, the day defaults to
Builders (the #72 fallback). The horizons-available distribution
over risk-on decision days is reported in the diagnostics.

CONTROLS (run before the variant is read): (i) #33 verbatim
controls as in #72 (+1,017.8% published / +1,078.9% engine
price-only; +618.17% costed); (ii) this runner with #72's
trailing-20 chooser must reproduce #72 (+706.9% costed /
+1,291.4% price-only); (iii) the runner with its chooser forced to
Builders must be byte-identical to the verbatim costed control.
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

UNIVERSE = list(fe.UNIVERSE)
BASKETS = {
    "Builders": ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"],
    "Chips": ["NVDA", "AMD", "AVGO", "ARM", "TSM", "ASML", "AMAT", "KLAC",
              "LRCX", "ANET", "CRDO"],
    "Memory": ["MU", "SNDK", "WDC", "STX"],
}
ORDER = ["Builders", "Chips", "Memory"]          # tie-break preference order
UNION = BASKETS["Builders"] + BASKETS["Chips"] + BASKETS["Memory"]
assert all(t in UNIVERSE for t in UNION) and len(UNION) == 23

# ================= controls (VERBATIM harness, as #71) =================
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
    with open(os.path.join(FILES, "rotation-multihorizon-test-74-2026-11-12-results.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    print("CONTROL_FAIL — stopping, no variant verdicts.")
    sys.exit(1)

# ================= generalised segment machinery (mirrors #71) =======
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


QCAL = chassis.qqq.index
OVER, INTRA = {}, {}
for a in ["QQQ"] + UNION:
    o, i = leg_returns(fetch_any(a))
    OVER[a], INTRA[a] = o.reindex(QCAL), i.reindex(QCAL)


def applied_weights(assets, target, d):
    valid = {a: target[a] for a in assets
             if target[a] > 0 and pd.notna(INTRA[a].loc[d])}
    tot = sum(valid.values())
    if tot <= 0:
        return {a: (1.0 if a == "QQQ" else 0.0) for a in assets}
    return {a: valid.get(a, 0.0) / tot for a in assets}


def seg_return(assets, weights, seg, d):
    num, den = 0.0, 0.0
    for a in assets:
        if weights[a] > 0 and pd.notna(seg[a].loc[d]):
            num += weights[a] * seg[a].loc[d]; den += weights[a]
    if den <= 0:
        return float(OVER["QQQ"].loc[d] if seg is OVER else INTRA["QQQ"].loc[d])
    return num / den


# ============ basket standalone daily series (the signal) ============
def basket_daily_series(basket):
    assets = ["QQQ"] + list(basket)
    tgt = {a: 0.0 for a in assets}
    for s in basket:
        tgt[s] = 1.0 / len(basket)
    R = {QCAL[0]: np.nan}
    prev = applied_weights(assets, tgt, QCAL[0])
    for d in QCAL[1:]:
        app = applied_weights(assets, tgt, d)
        o = seg_return(assets, prev, OVER, d)
        i = seg_return(assets, app, INTRA, d)
        R[d] = (1.0 + o) * (1.0 + i) - 1.0
        prev = app
    return pd.Series(R).reindex(QCAL)


RARR = {}
for name in ORDER:
    s = basket_daily_series(BASKETS[name])
    RARR[name] = s.values.astype(float)
QPOS = {d: i for i, d in enumerate(QCAL)}


def trailing20(name, p):
    """Trailing 20-session basket return at the prior close of the day
    at QCAL position p; None if insufficient data."""
    if p < 21:
        return None
    w = RARR[name][p - 20:p]
    if np.isnan(w).any():
        return None
    return float(np.prod(1.0 + w) - 1.0)


def leader_at_pos(p):
    best, best_val = None, None
    for name in ORDER:                       # Builders wins ties
        v = trailing20(name, p)
        if v is None:
            continue
        if best_val is None or v > best_val:
            best, best_val = name, v
    return best if best is not None else "Builders"


def genuine(p):
    return all(trailing20(n, p) is not None for n in ORDER)


def leader_for_day(d):
    return leader_at_pos(QPOS[d])


# ============ #74 multi-horizon rank ruler ==========================
HORIZONS = (21, 63, 126)


def trailing_h(name, p, h):
    """Trailing h-session basket return at the prior close of the day
    at QCAL position p; None if insufficient data."""
    if p < h + 1:
        return None
    w = RARR[name][p - h:p]
    if np.isnan(w).any():
        return None
    return float(np.prod(1.0 + w) - 1.0)


def horizons_available(p):
    """Horizons at which ALL three baskets have a valid trailing
    return at position p (ranks are only comparable on a common set)."""
    return [h for h in HORIZONS
            if all(trailing_h(n, p, h) is not None for n in ORDER)]


def scores_at_pos(p):
    """Average-rank score per basket (lower = stronger) over the
    horizons available at p; None if no common horizon is available."""
    hs = horizons_available(p)
    if not hs:
        return None
    rank_sum = {n: 0.0 for n in ORDER}
    for h in hs:
        vals = {n: trailing_h(n, p, h) for n in ORDER}
        for n in ORDER:
            greater = sum(1 for m in ORDER if vals[m] > vals[n])
            equal = sum(1 for m in ORDER if vals[m] == vals[n])
            rank_sum[n] += greater + (equal + 1) / 2.0   # average rank, 1 = best
    return {n: rank_sum[n] / len(hs) for n in ORDER}


def leader74_at_pos(p):
    sc = scores_at_pos(p)
    if sc is None:
        return "Builders"
    best = None
    for name in ORDER:                       # Builders wins score ties
        if best is None or sc[name] < sc[best]:
            best = name
    return best


def genuine74(p):
    return scores_at_pos(p) is not None


def leader74_for_day(d):
    return leader74_at_pos(QPOS[d])


# ================= rotation runner (mirrors #71 run_variant) =========
ASSETS = ["QQQ"] + UNION


def run_rotation(chooser, costed):
    rows = []
    eq = 1.0
    prev = {a: (1.0 if a == "QQQ" else 0.0) for a in ASSETS}
    for d in cal[1:]:
        riskon = bool(sig.loc[d])
        basket = chooser(d) if riskon else None
        tgt = {a: 0.0 for a in ASSETS}
        if riskon:
            for s in BASKETS[basket]:
                tgt[s] = 1.0 / len(BASKETS[basket])
        else:
            tgt["QQQ"] = 1.0
        app = applied_weights(ASSETS, tgt, d)
        over = seg_return(ASSETS, prev, OVER, d)
        intra = seg_return(ASSETS, app, INTRA, d)
        delta = sum(abs(app[a] - prev[a]) for a in ASSETS)
        cost = COST_BPS * delta if costed else 0.0
        r = (1.0 + over) * (1.0 - cost) * (1.0 + intra) - 1.0
        eq *= (1.0 + r)
        rows.append({"date": d, "riskon": riskon, "basket": basket,
                     "ret": r, "equity": eq,
                     "breadth": int(sum(1 for a in ASSETS
                                        if a != "QQQ" and app[a] > 0)),
                     "delta": delta, "cost": cost})
        prev = app
    return pd.DataFrame(rows).set_index("date")


# fidelity: chooser forced to Builders == verbatim costed control
gen_b, _df = run_rotation(lambda d: "Builders", costed=True), None
max_diff = float(np.max(np.abs(gen_b["ret"].values - costed_ctrl["ret"].values)))
assert max_diff < 1e-12, f"rotation runner diverges from verbatim harness: {max_diff}"
print(f"fidelity cross-check: max |dRet| rotation-runner(Builders) vs verbatim #58 = {max_diff:.2e}")

bench = chassis.bench_on(cal)
riskon_days = int(sig.loc[cal[1:]].sum())
CONTROL_COSTED_TOTAL = c2["total"]
SPY_SHARPE = bench["SPY"]["overall"]["sharpe"]
CONTROL_TOTAL_COST = float(costed_ctrl["cost"].sum())
CONTROL_TOTAL_DELTA = float(costed_ctrl["sum_abs_delta"].sum())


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


# ================= #72 reproduction controls =========================
# This runner, with #72's trailing-20 chooser, must reproduce #72
# before the #74 variant is read.
c72_c = run_rotation(leader_for_day, costed=True)
c72_p = run_rotation(leader_for_day, costed=False)
c72_c_tot = float((1.0 + 0) * 0)  # placeholder replaced below
import numpy as _np
c72_c_tot = float(_np.prod(1.0 + c72_c["ret"].values) - 1.0)
c72_p_tot = float(_np.prod(1.0 + c72_p["ret"].values) - 1.0)
REF72_C, REF72_P = 7.068454449907604, 12.913654968999866
rep72 = {"costed_total": c72_c_tot, "priceonly_total": c72_p_tot,
         "reference_costed": REF72_C, "reference_priceonly": REF72_P,
         "reproduces": bool(abs(c72_c_tot - REF72_C) < 0.005
                            and abs(c72_p_tot - REF72_P) < 0.005)}
print("CONTROL #72 reproduction:", rep72)
if not rep72["reproduces"]:
    out = {"status": "CONTROL_FAIL_72", "controls": controls, "rep72": rep72}
    with open(os.path.join(FILES, "rotation-multihorizon-test-74-2026-11-12-results.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    print("CONTROL_FAIL — stopping, no variant verdicts.")
    sys.exit(1)

st72_c = fe.period_stats(pd.Series(c72_c["ret"].values, index=c72_c.index))
st72_p = fe.period_stats(pd.Series(c72_p["ret"].values, index=c72_p.index))
C72_COSTED_TOTAL = st72_c["overall"]["total"]
C72_TOTAL_COST = float(c72_c["cost"].sum())

bench = chassis.bench_on(cal)
SPY_SHARPE = bench["SPY"]["overall"]["sharpe"]


def bars74(st_c, st_p):
    """Registered #74 bars: comparator is #72 (not #33)."""
    subs = sum(1 for g in fe.GATE_PERIODS
               if st_c[g]["total"] > st72_c[g]["total"])
    dd = st_c["overall"]["maxDD"]
    if dd >= -0.40:
        dd_pass, dd_note = True, "within -40% reference"
    else:
        excess_ret = st_c["overall"]["total"] - C72_COSTED_TOTAL
        excess_dd = abs(dd) - 0.40
        dd_pass = bool(excess_ret >= 5.0 * excess_dd)
        dd_note = (f"beyond -40%: excess return over #72 {excess_ret:+.4f} vs "
                   f"5x excess DD {5.0 * excess_dd:.4f}")
    b = {
        "1a_beats_72_costed": bool(st_c["overall"]["total"] > C72_COSTED_TOTAL),
        "1b_beats_72_priceonly": bool(st_p["overall"]["total"] > st72_p["overall"]["total"]),
        "2_beats_QQQ_and_SPY": bool(st_c["overall"]["total"] > bench["QQQ"]["overall"]["total"]
                                    and st_c["overall"]["total"] > bench["SPY"]["overall"]["total"]),
        "3_subperiods_vs_72_ge2": bool(subs >= 2), "subperiods_won_vs_72": subs,
        "4_sharpe_ge_SPY": bool(st_c["overall"]["sharpe"] >= SPY_SHARPE),
        "5_drawdown_rule": dd_pass, "drawdown_note": dd_note,
    }
    b["PASS"] = bool(all([b["1a_beats_72_costed"], b["1b_beats_72_priceonly"],
                          b["2_beats_QQQ_and_SPY"], b["3_subperiods_vs_72_ge2"],
                          b["4_sharpe_ge_SPY"], b["5_drawdown_rule"]]))
    return b


# ================= the #74 variant ==================================
rot_c = run_rotation(leader74_for_day, costed=True)
rot_p = run_rotation(leader74_for_day, costed=False)
st_c = fe.period_stats(pd.Series(rot_c["ret"].values, index=rot_c.index))
st_p = fe.period_stats(pd.Series(rot_p["ret"].values, index=rot_p.index))
bars = bars74(st_c, st_p)

ron = rot_c[rot_c["riskon"]]
days_by_basket = {n: int((ron["basket"] == n).sum()) for n in ORDER}
days_by_period = {}
for g, (a, b) in fe.GATE_PERIODS.items():
    sub = ron.loc[a:b]
    days_by_period[g] = {n: int((sub["basket"] == n).sum()) for n in ORDER}
    days_by_period[g]["riskon_total"] = int(len(sub))

choices = list(ron["basket"])
switch_years = {}
switches = 0
for prev_b, cur_b, d in zip(choices[:-1], choices[1:], ron.index[1:]):
    if cur_b != prev_b:
        switches += 1
        switch_years[d.year] = switch_years.get(d.year, 0) + 1
spells = switches + 1 if choices else 0

persist_hits, persist_n = 0, 0
for d in ron.index:
    p = QPOS[d]
    if p + 20 < len(QCAL) and genuine74(p) and genuine74(p + 20):
        persist_n += 1
        persist_hits += int(leader74_at_pos(p) == leader74_at_pos(p + 20))

# warm-up accounting over risk-on decision days
warm = {}
default_days = 0
for d in ron.index:
    hs = horizons_available(QPOS[d])
    warm[len(hs)] = warm.get(len(hs), 0) + 1
    if not hs:
        default_days += 1

diag = {
    "riskon_days": int(len(ron)),
    "riskoff_days": int(len(rot_c) - len(ron)),
    "days_by_basket": days_by_basket,
    "days_by_period": days_by_period,
    "switches_total": int(switches),
    "switches_by_year": {str(k): v for k, v in sorted(switch_years.items())},
    "leadership_spells": int(spells),
    "avg_spell_riskon_days": float(len(ron) / spells) if spells else 0.0,
    "avg_breadth_riskon": float(ron["breadth"].mean()),
    "variant_total_cost": float(rot_c["cost"].sum()),
    "variant_total_delta": float(rot_c["delta"].sum()),
    "control72_total_cost": C72_TOTAL_COST,
    "persistence_20d": {"hits": int(persist_hits), "n": int(persist_n),
                        "fraction": float(persist_hits / persist_n) if persist_n else None},
    "warmup_horizons_available_counts": {str(k): v for k, v in sorted(warm.items())},
    "warmup_default_days": int(default_days),
    "qcal_start": str(QCAL[0].date()),
}

results = {"status": "OK", "controls": controls, "control_72_reproduction": rep72,
           "benchmarks": bench,
           "control_72": {"costed": st72_c, "price_only": st72_p},
           "control_33_costed": fe.period_stats(
               pd.Series(costed_ctrl["ret"].values, index=costed_ctrl.index)),
           "variant_74": {"costed": st_c, "price_only": st_p, "bars": bars,
                          "diagnostics": diag}}

print("VARIANT74", json.dumps({
    "costed_total": st_c["overall"]["total"], "costed_sharpe": st_c["overall"]["sharpe"],
    "costed_maxDD": st_c["overall"]["maxDD"], "priceonly_total": st_p["overall"]["total"],
    "priceonly_sharpe": st_p["overall"]["sharpe"], "priceonly_maxDD": st_p["overall"]["maxDD"],
    "G_costed": {g: st_c[g]["total"] for g in fe.GATE_PERIODS},
    "G72_costed": {g: st72_c[g]["total"] for g in fe.GATE_PERIODS},
    "bars": bars, "diag": diag}, indent=1, default=str))

with open(os.path.join(FILES, "rotation-multihorizon-test-74-2026-11-12-results.json"), "w") as f:
    json.dump(results, f, indent=1, default=str)
print("WROTE rotation-multihorizon-test-74-2026-11-12-results.json")
