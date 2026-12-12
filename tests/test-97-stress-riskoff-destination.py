#!/usr/bin/env python3
"""TEST #97 — Stress-gated risk-off destination: park in the leading
defensive basket instead of QQQ on stress days (experiment-register.md,
section #97, registered 2026-12-10 at Ani's direction on the Dec 9,
2026 voice call: run in parallel with #96).

Question: #94's always-on widening FAILED; #95's stress-gated menu was
INFEASIBLE — all 26 in-window VIX >= 30 days are risk-off days (the
regime gate requires VIX prior close < 25 to be invested), so the gate
could never fire on an invested day. Ani's war-pattern idea — oil up,
out of tech while tech falls — can therefore ONLY be tested by changing
what the system holds on risk-off stress days. On stress days, does
parking in the leading defensive basket instead of QQQ beat parking in
QQQ?

Machinery frozen exactly as #72/#94 (final-engine harness's verbatim
Chassis33): same regime gate, same 20-session ruler, same 3 risk-on
baskets, window 2022-10-03 -> 2026-11-04, costs 7.5 bps x sum|delta|
at each open rebalance (#58 segment accounting); reported costed AND
price-only. ONLY the risk-off destination changes: on stress days
(VIX prior close >= 30, same timing as the regime gate's VIX leg) the
system parks in the leading defensive basket (same 20-session ruler);
all other risk-off days park in QQQ; risk-on days unchanged.

Defensive menu (3 baskets): Energy = XOM, CVX, COP, EOG, SLB;
Cybersecurity = PANW, CRWD, FTNT, NET, ZS; Consumer Staples = KO, PG,
WMT, COST. Tie-break order Energy -> Cybersecurity -> Staples.

Price data: OHLC names load from data/hybrid_ohlc + final-engine-audit/
engine_ohlc as in #72/#94. All other basket names load from aligned
opens (test-93-opens-aligned.csv; test-94-opens-cyber-aligned.csv)
combined with data/prices closes: AdjOpen = aligned Open x (Adj Close
/ Close). Open-validation violation dates collapse the split as in #94.

CONTROL GATE (all must pass before the variant is read):
  (a) verbatim harness reproduces #33: +1,017.8% price-only
      (published window), +1,078.9% price-only (engine window),
      +618.17% costed (engine window);
  (b) this generalised runner, QQQ-always risk-off mode, reproduces #72
      (+706.9% costed / +1,291.4% price-only, 70 switches) against
      #72's saved results JSON; and forced-Builders mode is
      byte-identical (max |dRet| < 1e-12) to the verbatim costed control;
  (c) the AdjOpen construction reproduces engine_ohlc AdjOpen for NVDA
      to the cent (max |d| < $0.02) over the window;
  (d) defensive-basket construction check: each defensive basket's
      standalone return series must match the #94 standalone totals
      (Energy +41.57%, Cybersecurity +217.96%, Staples +83.41%);
  (e) gate-logic unit check: threshold -inf (stress always on) parks
      defensively on every risk-off day with the independently computed
      leader; threshold +inf (stress never on) is byte-identical to the
      QQQ-always control run.

BARS (registration, identical to #94): the arm beats #72 on costed AND
price-only total return AND beats #33 costed; beats QQQ and SPY; beats
#72 in >= 2 of 3 sub-periods (costed); Sharpe >= SPY (guardrail);
drawdown under the relative rule (within -40%, else excess return over
#72 >= 5x excess DD beyond -40%).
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
STRESS_THR = 30.0

spec = importlib.util.spec_from_file_location(
    "fe", os.path.join(FILES, "final-engine-backtest-2026-11-12.py"))
fe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fe)

UNIVERSE = list(fe.UNIVERSE)
GROUPS3 = {
    "Builders": ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"],
    "Chips": ["NVDA", "AMD", "AVGO", "ARM", "TSM", "ASML", "AMAT", "KLAC",
              "LRCX", "ANET", "CRDO"],
    "Memory": ["MU", "SNDK", "WDC", "STX"],
}
DEF_GROUPS = {
    "Energy": ["XOM", "CVX", "COP", "EOG", "SLB"],
    "Cybersecurity": ["PANW", "CRWD", "FTNT", "NET", "ZS"],
    "Staples": ["KO", "PG", "WMT", "COST"],
}
GROUPS6 = dict(GROUPS3)
GROUPS6.update(DEF_GROUPS)
ORDER3 = ["Builders", "Chips", "Memory"]          # #72 tie-break order
ORDER_D = ["Energy", "Cybersecurity", "Staples"]  # defensive tie-break
UNION3 = GROUPS3["Builders"] + GROUPS3["Chips"] + GROUPS3["Memory"]
UNION_D = DEF_GROUPS["Energy"] + DEF_GROUPS["Cybersecurity"] + DEF_GROUPS["Staples"]
UNION97 = UNION3 + UNION_D
# The defensive names are all inside #94's 8-group union; reuse the
# #94 asset universe for leg-return loading so the AdjOpen control and
# standalone checks are directly comparable.
GROUPS8 = dict(GROUPS6)
GROUPS8["Industrials"] = ["CAT", "GE", "ETN"]
GROUPS8["Healthcare"] = ["JNJ", "LLY", "UNH"]
UNION8 = UNION3 + DEF_GROUPS["Energy"] + DEF_GROUPS["Cybersecurity"] + \
    DEF_GROUPS["Staples"] + ["CAT", "GE", "ETN"] + ["JNJ", "LLY", "UNH"]
GROUPS5 = dict(GROUPS3)
GROUPS5["Platforms"] = ["AAPL", "MSFT", "GOOGL", "META"]
GROUPS5["Software"] = ["ORCL", "PLTR", "CDNS", "SNPS"]
UNION5 = UNION3 + GROUPS5["Platforms"] + GROUPS5["Software"]
assert len(UNION97) == 37 and len(set(UNION97)) == 37
assert all(t in set(UNION8) for t in UNION97)
_PRICE_DIR = os.path.join(FILES, "data", "prices")
_AL93 = pd.read_csv(os.path.join(FILES, "test-93-opens-aligned.csv"))
_AL94 = pd.read_csv(os.path.join(FILES, "test-94-opens-cyber-aligned.csv"))
_ALIGNED_TICKERS = set(_AL93["ticker"]) | set(_AL94["ticker"])
_OHLC_TICKERS = {f[:-4] for f in os.listdir(os.path.join(FILES, "data", "hybrid_ohlc"))} | \
    {f[:-4] for f in os.listdir(os.path.join(FILES, "final-engine-audit", "engine_ohlc"))}
for _t in UNION8:
    assert os.path.exists(os.path.join(_PRICE_DIR, f"{_t}.csv")), f"no price file: {_t}"
    assert _t in _OHLC_TICKERS or _t in _ALIGNED_TICKERS, f"no open source: {_t}"

# ================= controls (a): VERBATIM harness, as #71/#72 ========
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

# ================= generalised segment machinery (mirrors #72) =======
HYB = os.path.join(FILES, "data", "hybrid_ohlc")
ENG = os.path.join(FILES, "final-engine-audit", "engine_ohlc")


def _violation_dates():
    """Open-validation violation dates per ticker, from the #93 and #94
    alignment reports. On those dates the aligned open is unreliable and
    the split is collapsed (see fetch_constructed)."""
    out = {}
    for fn in ("test-93-opens-alignment-report.json",
               "test-94-opens-cyber-alignment-report.json"):
        rep = json.load(open(os.path.join(FILES, fn)))
        for t, v in rep.items():
            for d in v.get("fallback_dates_open_out_of_range", []):
                out.setdefault(t, []).append(pd.Timestamp(d))
    return out


VIOLATIONS = _violation_dates()

_ALIGNED = {}
for _df in (_AL93, _AL94):
    for _t, _g in _df.groupby("ticker"):
        _ALIGNED[_t] = _g.set_index(pd.to_datetime(_g["Date"]))["Open"]


def fetch_constructed(sym):
    """Non-OHLC name: archive closes + aligned open, AdjOpen on the
    archive's Close basis (the fetch_any formula with the aligned Open).
    On an open-validation violation date the split is collapsed: AdjOpen
    is set to the prior session's Adj Close, so the overnight leg is 0
    and the intraday leg carries the full close-to-close return."""
    df = pd.read_csv(os.path.join(_PRICE_DIR, f"{sym}.csv"),
                     index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    op = _ALIGNED[sym].reindex(df.index)
    df["AdjOpen"] = op * df["Adj Close"] / df["Close"]
    col = df.columns.get_loc("AdjOpen")
    for d in VIOLATIONS.get(sym, []):
        if d in df.index:
            pos = df.index.get_loc(d)
            if pos > 0:
                df.iloc[pos, col] = df["Adj Close"].iloc[pos - 1]
    return df


def fetch_price(sym):
    for d in (HYB, ENG):
        p = os.path.join(d, f"{sym}.csv")
        if os.path.exists(p):
            df = pd.read_csv(p, index_col=0, parse_dates=True)
            df.index = pd.to_datetime(df.index).tz_localize(None)
            df["AdjOpen"] = df["Open"] * df["Adj Close"] / df["Close"]
            return df
    return fetch_constructed(sym)


def leg_returns(df):
    ao, ac = df["AdjOpen"], df["Adj Close"]
    return ao / ac.shift(1) - 1.0, ac / ao - 1.0


QCAL = chassis.qqq.index
OVER, INTRA = {}, {}
for a in ["QQQ"] + sorted(set(UNION8) | set(UNION5)):
    o, i = leg_returns(fetch_price(a))
    OVER[a], INTRA[a] = o.reindex(QCAL), i.reindex(QCAL)

# control (c): the AdjOpen construction must reproduce engine_ohlc
# AdjOpen for NVDA to the cent over the window.
_nvda_eng = pd.read_csv(os.path.join(ENG, "NVDA.csv"), index_col=0,
                        parse_dates=True)
_nvda_eng.index = pd.to_datetime(_nvda_eng.index).tz_localize(None)
_nvda_eng_ao = (_nvda_eng["Open"] * _nvda_eng["Adj Close"]
                / _nvda_eng["Close"])
_nvda_con_ao = fetch_constructed("NVDA")["AdjOpen"]
_e = (_nvda_con_ao.reindex(_nvda_eng_ao.index).dropna()
      - _nvda_eng_ao).abs()
_e_max = float(_e.max())
controls["E_adjopen_nvda"] = {
    "max_abs_dAdjOpen": _e_max, "days": int(len(_e)),
    "reference": "< $0.02", "reproduces": bool(_e_max < 0.02)}
print(f"control (c): AdjOpen construction vs engine_ohlc, NVDA: "
      f"max |d| = ${_e_max:.4f} over {len(_e)} days")
print(f"QCAL range: {QCAL[0].date()} -> {QCAL[-1].date()} ({len(QCAL)} days); "
      f"window cal: {cal[0].date()} -> {cal[-1].date()} ({len(cal)} days)")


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


# ============ group standalone daily series (the signal) =============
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
_ALL_GROUPS = {}
for _g in (GROUPS3, DEF_GROUPS):
    _ALL_GROUPS.update(_g)
for name in _ALL_GROUPS:
    s = basket_daily_series(_ALL_GROUPS[name])
    RARR[name] = s.values.astype(float)
QPOS = {d: i for i, d in enumerate(QCAL)}


def make_leader(order, fallback):
    def trailing20(name, p):
        if p < 21:
            return None
        w = RARR[name][p - 20:p]
        if np.isnan(w).any():
            return None
        return float(np.prod(1.0 + w) - 1.0)

    def leader_at_pos(p):
        best, best_val = None, None
        for name in order:                   # first in order wins ties
            v = trailing20(name, p)
            if v is None:
                continue
            if best_val is None or v > best_val:
                best, best_val = name, v
        return best if best is not None else fallback

    def genuine(p):
        return all(trailing20(n, p) is not None for n in order)

    def leader_for_day(d):
        return leader_at_pos(QPOS[d])

    return leader_at_pos, genuine, leader_for_day


lead3_at, genuine3, leader3 = make_leader(ORDER3, "Builders")
leadD_at, genuineD, leaderD = make_leader(ORDER_D, None)


def def_leader_independent(p):
    """Independently recomputed defensive leader (control (e)): same
    data, written inline rather than via the chooser closure."""
    best, best_val = None, None
    for name in ORDER_D:
        if p < 21:
            continue
        w = RARR[name][p - 20:p]
        if np.isnan(w).any():
            continue
        v = float(np.prod(1.0 + w) - 1.0)
        if best_val is None or v > best_val:
            best, best_val = name, v
    return best


# ================= stress series (regime-gate VIX timing) ============
def stress_series_for(thr):
    """stress(d) = VIX close as of the PRIOR session >= thr, exactly the
    regime gate's VIX leg timing (build_signal's v1)."""
    vix = chassis.vix_full
    out = {}
    for d in cal:
        i = QPOS[d]
        if i < 1:
            out[d] = False
            continue
        v1 = vix.loc[:QCAL[i - 1]].iloc[-1]
        out[d] = bool(v1 >= thr)
    return pd.Series(out)


STRESS30 = stress_series_for(STRESS_THR)
print(f"stress days (VIX prior close >= {STRESS_THR:g}): "
      f"{int(STRESS30.loc[cal[1:]].sum())} of {len(cal) - 1} run days")

# ================= generalised rotation runner =======================


def run_rotation97(riskon_chooser, stress_series, costed):
    """Risk-on days hold the risk-on leader; risk-off days hold the
    defensive leader if stress, else QQQ. Returns the run DataFrame
    with parking state per day."""
    assets = ["QQQ"] + list(UNION97)
    rows = []
    eq = 1.0
    prev = {a: (1.0 if a == "QQQ" else 0.0) for a in assets}
    for d in cal[1:]:
        riskon = bool(sig.loc[d])
        stress = bool(stress_series.loc[d])
        basket = None
        parking = "QQQ"
        tgt = {a: 0.0 for a in assets}
        if riskon:
            basket = riskon_chooser(d)
            parking = f"RISKON:{basket}"
            for s in GROUPS3[basket]:
                tgt[s] = 1.0 / len(GROUPS3[basket])
        elif stress:
            basket = leaderD(d)
            if basket is None:
                parking = "QQQ"
                tgt["QQQ"] = 1.0
            else:
                parking = f"DEF:{basket}"
                for s in DEF_GROUPS[basket]:
                    tgt[s] = 1.0 / len(DEF_GROUPS[basket])
        else:
            tgt["QQQ"] = 1.0
        app = applied_weights(assets, tgt, d)
        over = seg_return(assets, prev, OVER, d)
        intra = seg_return(assets, app, INTRA, d)
        delta = sum(abs(app[a] - prev[a]) for a in assets)
        cost = COST_BPS * delta if costed else 0.0
        r = (1.0 + over) * (1.0 - cost) * (1.0 + intra) - 1.0
        eq *= (1.0 + r)
        rows.append({"date": d, "riskon": riskon, "stress": stress,
                     "parking": parking, "basket": basket,
                     "ret": r, "equity": eq,
                     "breadth": int(sum(1 for a in assets
                                        if a != "QQQ" and app[a] > 0)),
                     "delta": delta, "cost": cost})
        prev = app
    return pd.DataFrame(rows).set_index("date")


def diagnostics(run_df, order, lead_at, genuine):
    ron = run_df[run_df["riskon"]]
    days_by_basket = {n: int((ron["basket"] == n).sum()) for n in order}
    days_by_period = {}
    for g, (a, b) in fe.GATE_PERIODS.items():
        sub = ron.loc[a:b]
        days_by_period[g] = {n: int((sub["basket"] == n).sum()) for n in order}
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
        if p + 20 < len(QCAL) and genuine(p) and genuine(p + 20):
            persist_n += 1
            persist_hits += int(lead_at(p) == lead_at(p + 20))
    return {
        "riskon_days": int(len(ron)),
        "riskoff_days": int(len(run_df) - len(ron)),
        "days_by_basket": days_by_basket,
        "days_by_period": days_by_period,
        "switches_total": int(switches),
        "switches_by_year": {str(k): v for k, v in sorted(switch_years.items())},
        "leadership_spells": int(spells),
        "avg_spell_riskon_days": float(len(ron) / spells) if spells else 0.0,
        "avg_breadth_riskon": float(ron["breadth"].mean()),
        "total_cost": float(run_df["cost"].sum()),
        "total_delta": float(run_df["delta"].sum()),
        "persistence_20d": {"hits": int(persist_hits), "n": int(persist_n),
                            "fraction": float(persist_hits / persist_n) if persist_n else None},
    }


# ================= control (b): QQQ-always reproduces #72 ============
ref72 = json.load(open(os.path.join(
    FILES, "subsector-rotation-test-72-2026-11-12-results.json")))
ref72_costed = ref72["rotation"]["costed"]["overall"]["total"]
ref72_price = ref72["rotation"]["price_only"]["overall"]["total"]
ref72_diag = ref72["rotation"]["diagnostics"]

STRESS_NEVER = pd.Series({d: False for d in cal})
repro72_c = run_rotation97(leader3, STRESS_NEVER, costed=True)
repro72_p = run_rotation97(leader3, STRESS_NEVER, costed=False)
repro72_diag = diagnostics(repro72_c, ORDER3, lead3_at, genuine3)
controls["R72_costed"] = {
    "got_total": float(fe.stats_from_returns(repro72_c.index, repro72_c["ret"].values)["total"]),
    "reference_total": float(ref72_costed),
    "reproduces": bool(abs(fe.stats_from_returns(repro72_c.index, repro72_c["ret"].values)["total"]
                           - ref72_costed) < 0.01)}
controls["R72_priceonly"] = {
    "got_total": float(fe.stats_from_returns(repro72_p.index, repro72_p["ret"].values)["total"]),
    "reference_total": float(ref72_price),
    "reproduces": bool(abs(fe.stats_from_returns(repro72_p.index, repro72_p["ret"].values)["total"]
                           - ref72_price) < 0.02)}
controls["R72_switches"] = {
    "got": repro72_diag["switches_total"], "reference": ref72_diag["switches_total"],
    "reproduces": bool(repro72_diag["switches_total"] == ref72_diag["switches_total"])}

# forced-Builders fidelity vs the verbatim costed control
gen_b = run_rotation97(lambda d: "Builders", STRESS_NEVER, costed=True)
max_diff = float(np.max(np.abs(gen_b["ret"].values - costed_ctrl["ret"].values)))
controls["FIDELITY_forced_builders_vs_verbatim"] = {
    "max_abs_dret": max_diff, "reproduces": bool(max_diff < 1e-12)}
print(f"fidelity cross-check: max |dRet| generalised(Builders) vs verbatim = {max_diff:.2e}")

# ================= control (d): defensive standalone totals ==========
ref94 = json.load(open(os.path.join(
    FILES, "test-94-expanded-rotation-results.json")))
ref_std = ref94["rotation6"]["standalone_totals"]


def standalone_totals(order):
    """Each group's own continuously-held total return (from its basket
    daily series) — same computation as #94."""
    out = {}
    for n in order:
        r = pd.Series(RARR[n], index=QCAL).dropna()
        out[n] = float(np.prod(1.0 + r.values) - 1.0)
    return out


std_def = standalone_totals(ORDER_D)
controls["D_defensive_standalone"] = {
    "got": std_def,
    "reference": {n: ref_std[n] for n in ORDER_D},
    "max_abs_diff": float(max(abs(std_def[n] - ref_std[n]) for n in ORDER_D)),
    "reproduces": bool(all(abs(std_def[n] - ref_std[n]) < 1e-6 for n in ORDER_D))}
print(f"control (d): defensive standalone totals vs #94: {std_def}")

# ================= control (e): gate-logic unit check ================
STRESS_ALWAYS = pd.Series({d: (i > 0) for i, d in enumerate(cal)})
run_e_always_c = run_rotation97(leader3, STRESS_ALWAYS, costed=True)
run_e_never_c = run_rotation97(leader3, STRESS_NEVER, costed=True)
# (e1) every risk-off day parks defensively with the independently
# computed leader.
_e1_ok = True
for d, row in run_e_always_c.iterrows():
    if not row["riskon"]:
        if not row["parking"].startswith("DEF:"):
            _e1_ok = False
            break
        if row["basket"] != def_leader_independent(QPOS[d]):
            _e1_ok = False
            break
# (e2) never-stress run is byte-identical to the control (b) run.
_e2_diff = float(np.max(np.abs(
    run_e_never_c["ret"].values - repro72_c["ret"].values)))
controls["E_gate_logic"] = {
    "always_stress_parks_defensive_with_independent_leader": bool(_e1_ok),
    "never_stress_vs_qqq_always_max_abs_dret": _e2_diff,
    "reproduces": bool(_e1_ok and _e2_diff < 1e-12)}
print(f"control (e): gate logic — always-stress parks defensive: {_e1_ok}; "
      f"never-stress vs #72 run max |dRet| = {_e2_diff:.2e}")

controls["ALL_PASS"] = all(v["reproduces"] for v in controls.values()
                           if isinstance(v, dict))
print(json.dumps({"controls": controls}, indent=1, default=str))
if not controls["ALL_PASS"]:
    out = {"status": "CONTROL_FAIL", "controls": controls}
    with open(os.path.join(FILES, "test-97-stress-riskoff-destination-results.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    print("CONTROL_FAIL — stopping, no variant verdicts.")
    sys.exit(1)

bench = chassis.bench_on(cal)
riskon_days = int(sig.loc[cal[1:]].sum())
stress_days = int(STRESS30.loc[cal[1:]].sum())
SPY_SHARPE = bench["SPY"]["overall"]["sharpe"]
st72_c = fe.period_stats(pd.Series(repro72_c["ret"].values, index=repro72_c.index))
st72_p = fe.period_stats(pd.Series(repro72_p["ret"].values, index=repro72_p.index))
C33_COSTED_TOTAL = float(fe.period_stats(
    pd.Series(costed_ctrl["ret"].values, index=costed_ctrl.index))["overall"]["total"])


def bars_for(st_c, st_p):
    subs_beat72 = {g: bool(st_c[g]["total"] > st72_c[g]["total"])
                   for g in fe.GATE_PERIODS}
    n_subs = int(sum(subs_beat72.values()))
    dd = st_c["overall"]["maxDD"]
    if dd >= -0.40:
        dd_pass, dd_note = True, "within -40% reference"
    else:
        excess_ret = st_c["overall"]["total"] - st72_c["overall"]["total"]
        excess_dd = abs(dd) - 0.40
        dd_pass = bool(excess_ret >= 5.0 * excess_dd)
        dd_note = (f"beyond -40%: excess return over #72 {excess_ret:+.4f} vs "
                   f"5x excess DD {5.0 * excess_dd:.4f}")
    bars = {
        "1a_beats_72_costed": bool(st_c["overall"]["total"] > st72_c["overall"]["total"]),
        "1a2_beats_33_costed": bool(st_c["overall"]["total"] > C33_COSTED_TOTAL),
        "1b_beats_72_priceonly": bool(st_p["overall"]["total"] > st72_p["overall"]["total"]),
        "2_beats_QQQ_and_SPY": bool(st_c["overall"]["total"] > bench["QQQ"]["overall"]["total"]
                                    and st_c["overall"]["total"] > bench["SPY"]["overall"]["total"]),
        "3_subperiods_vs_72_ge2": bool(n_subs >= 2), "subperiods_beat_72": subs_beat72,
        "subperiods_won_vs_72": n_subs,
        "4_sharpe_ge_SPY": bool(st_c["overall"]["sharpe"] >= SPY_SHARPE),
        "5_drawdown_rule": dd_pass, "drawdown_note": dd_note,
    }
    bars["PASS"] = bool(bars["1a_beats_72_costed"] and bars["1a2_beats_33_costed"]
                        and bars["1b_beats_72_priceonly"]
                        and bars["2_beats_QQQ_and_SPY"] and bars["3_subperiods_vs_72_ge2"]
                        and bars["4_sharpe_ge_SPY"] and bars["5_drawdown_rule"])
    return bars


# ================= the ONE arm: stress-gated defensive parking =======
rot97_c = run_rotation97(leader3, STRESS30, costed=True)
rot97_p = run_rotation97(leader3, STRESS30, costed=False)
st97_c = fe.period_stats(pd.Series(rot97_c["ret"].values, index=rot97_c.index))
st97_p = fe.period_stats(pd.Series(rot97_p["ret"].values, index=rot97_p.index))
bars97 = bars_for(st97_c, st97_p)
diag97 = diagnostics(rot97_c, ORDER3, lead3_at, genuine3)


def parking_diagnostics(run_df):
    def state(p):
        if p.startswith("DEF:"):
            return "DEF"
        if p.startswith("RISKON:"):
            return "RISKON"
        return "QQQ"
    states = [state(p) for p in run_df["parking"]]
    trans = {}
    for a, b in zip(states[:-1], states[1:]):
        if a != b:
            trans[f"{a}->{b}"] = trans.get(f"{a}->{b}", 0) + 1
    stress_rows = run_df[run_df["stress"]]
    days_by_def = {n: int((stress_rows["basket"] == n).sum()) for n in ORDER_D}
    return {
        "stress_days": int(len(stress_rows)),
        "days_by_defensive_basket": days_by_def,
        "days_parked_qqq_riskoff": int(((run_df["riskon"] == False) & (run_df["stress"] == False)).sum()),
        "parking_transitions": trans,
        "entries_into_defensive": int(trans.get("QQQ->DEF", 0) + trans.get("RISKON->DEF", 0)),
        "exits_from_defensive": int(trans.get("DEF->QQQ", 0) + trans.get("DEF->RISKON", 0)),
    }


park97 = parking_diagnostics(rot97_c)

# ================= per-episode breakdown ==============================
feas = json.load(open(os.path.join(FILES, "test-97-feasibility.json")))
episodes = [[pd.Timestamp(x) for x in e] for e in feas["episodes"]]


def _eq_before(run_df, start):
    """Equity at the close before the episode starts (1.0 if the
    episode starts on the first run day)."""
    idx = run_df.index
    pos = idx.get_loc(start)
    if pos == 0:
        return 1.0
    return float(run_df["equity"].iloc[pos - 1])


def _eq_at(run_df, end):
    return float(run_df["equity"].loc[end])


def _basket_series_return(basket, dates):
    """Compounded close-to-close return of holding `basket` over
    `dates` (basket daily series, point-in-time)."""
    vals = [RARR[basket][QPOS[d]] for d in dates]
    return float(np.prod([1.0 + v for v in vals]) - 1.0)


episode_rows = []
for ep in episodes:
    start, end = ep[0], ep[-1]
    # exit day: first run day after the episode ends (captures the
    # switch-back cost and the overnight leg off defensive weights)
    idx = rot97_c.index
    end_pos = idx.get_loc(end)
    exit_day = idx[end_pos + 1] if end_pos + 1 < len(idx) else None
    v_base = _eq_before(rot97_c, start)
    q_base = _eq_before(repro72_c, start)
    v_ep = _eq_at(rot97_c, end) / v_base - 1.0
    q_ep = _eq_at(repro72_c, end) / q_base - 1.0
    if exit_day is not None:
        v_epx = _eq_at(rot97_c, exit_day) / v_base - 1.0
        q_epx = _eq_at(repro72_c, exit_day) / q_base - 1.0
    else:
        v_epx, q_epx = None, None
    held = rot97_c.loc[start:end, "basket"]
    held_days = {n: int((held == n).sum()) for n in ORDER_D}
    # held-basket series return over the episode (basket's own
    # close-to-close, for context; the run's equity return is
    # authoritative and includes segment/cost effects)
    held_series = {}
    for n in ORDER_D:
        n_dates = [d for d in ep if held.loc[d] == n]
        held_series[n] = (_basket_series_return(n, n_dates)
                          if n_dates else None)
    episode_rows.append({
        "start": str(start.date()), "end": str(end.date()),
        "days": len(ep),
        "variant_episode_return": v_ep,
        "qqq_episode_return": q_ep,
        "gap_pp": float((v_ep - q_ep) * 100.0),
        "variant_episode_plus_exit_day_return": v_epx,
        "qqq_episode_plus_exit_day_return": q_epx,
        "gap_plus_exit_day_pp": (float((v_epx - q_epx) * 100.0)
                                 if v_epx is not None else None),
        "exit_day": str(exit_day.date()) if exit_day is not None else None,
        "held_basket_days": held_days,
        "held_basket_series_return": held_series,
    })

# ================= stress-day attribution =============================
sidx = rot97_c[rot97_c["stress"]].index
v_stress = float(np.prod(1.0 + rot97_c.loc[sidx, "ret"].values) - 1.0)
q_stress = float(np.prod(1.0 + repro72_c.loc[sidx, "ret"].values) - 1.0)
stress_attr = {
    "stress_days": len(sidx),
    "variant_compounded_stress_day_return": v_stress,
    "qqq_compounded_stress_day_return": q_stress,
    "gap_pp": float((v_stress - q_stress) * 100.0),
    "accounting_note": ("Entry-day switch costs are inside the stress-day "
                        "returns; exit-day switch costs land on the first "
                        "non-stress day and are inside the overall costed "
                        "total but outside this 26-day window. See the "
                        "per-episode plus-exit-day returns for the full "
                        "episode economics."),
    "total_cost_variant": float(rot97_c["cost"].sum()),
    "total_cost_q72": float(repro72_c["cost"].sum()),
    "extra_switch_cost_vs_72": float(rot97_c["cost"].sum()
                                     - repro72_c["cost"].sum()),
}

print("ROTATION97", json.dumps({
    "costed_total": st97_c["overall"]["total"], "costed_sharpe": st97_c["overall"]["sharpe"],
    "costed_maxDD": st97_c["overall"]["maxDD"], "priceonly_total": st97_p["overall"]["total"],
    "priceonly_sharpe": st97_p["overall"]["sharpe"], "priceonly_maxDD": st97_p["overall"]["maxDD"],
    "ref72_costed_total": st72_c["overall"]["total"],
    "ref72_priceonly_total": st72_p["overall"]["total"],
    "G_costed": {g: st97_c[g]["total"] for g in fe.GATE_PERIODS},
    "G_ref72_costed": {g: st72_c[g]["total"] for g in fe.GATE_PERIODS},
    "bars": bars97, "diag": diag97, "parking": park97,
    "episodes": episode_rows, "stress_attribution": stress_attr}, indent=1, default=str))

results = {"status": "OK", "controls": controls, "benchmarks": bench,
           "riskon_days": riskon_days, "stress_days": stress_days,
           "stress_threshold": STRESS_THR,
           "groups": {"riskon": GROUPS3, "defensive": DEF_GROUPS},
           "ref72": {"costed": st72_c, "price_only": st72_p,
                     "diagnostics": repro72_diag},
           "control33_costed": fe.period_stats(
               pd.Series(costed_ctrl["ret"].values, index=costed_ctrl.index)),
           "rotation97": {"costed": st97_c, "price_only": st97_p, "bars": bars97,
                          "diagnostics": diag97, "parking": park97,
                          "episodes": episode_rows,
                          "stress_attribution": stress_attr,
                          "standalone_defensive": std_def}}

with open(os.path.join(FILES, "test-97-stress-riskoff-destination-results.json"), "w") as f:
    json.dump(results, f, indent=1, default=str)
print("WROTE test-97-stress-riskoff-destination-results.json")
