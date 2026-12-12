#!/usr/bin/env python3
"""TEST #94 — Expanded rotation: more sector baskets as a modification
of #72 (experiment-register.md, section #94, registered 2026-12-10 at
Ani's direction on the Dec 9, 2026 voice call: "keep 72 and make this 72
like just a modification of 72" — add cybersecurity, energy/oil,
Coca-Cola / consumer staples, "try to find various types of baskets").

Question: #72 (3 groups) passed; #73 widened the menu to 5 groups
(Platforms + Software) and FAILED — widening the menu diluted
leadership. Does widening with the sectors Ani named — cybersecurity,
energy/oil, consumer staples — plus the other coherent groups the
universe supports, help or hurt? The new groups are mostly defensive /
cyclical, unlike #73's growth groups, so this tests whether *which*
groups dilute matters.

Machinery frozen exactly as #72/#73 (final-engine harness's verbatim
Chassis33): same regime gate, risk-off = 100% QQQ, leader = highest
trailing 20-session equal-weight basket return at the prior close
(point-in-time), ties -> Builders, window 2022-10-03 -> 2026-11-04,
costs 7.5 bps x sum|delta| at each open rebalance (#58 segment
accounting); reported costed AND price-only.

Groups:
  Arm A PRIMARY (6 groups, 37 names):
    Builders      = IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR  (#72)
    Chips         = NVDA, AMD, AVGO, ARM, TSM, ASML, AMAT, KLAC,
                    LRCX, ANET, CRDO                                 (#72)
    Memory        = MU, SNDK, WDC, STX                               (#72)
    Cybersecurity = PANW, CRWD, FTNT, NET, ZS                        (new)
    Energy        = XOM, CVX, COP, EOG, SLB                          (new)
    Staples       = KO, PG, WMT, COST                                (new)
  Arm B SECONDARY (8 groups, 43 names): Arm A + Industrials
    (CAT, GE, ETN) + Healthcare (JNJ, LLY, UNH).
  Control (d) replays #73's 5 groups (Builders/Chips/Memory/Platforms/
  Software) to validate the runner.

Price data: OHLC names load from data/hybrid_ohlc + final-engine-audit/
engine_ohlc as in #72/#73. All other basket names load from aligned
opens (test-93-opens-aligned.csv for energy/staples/industrials/
healthcare; test-94-opens-cyber-aligned.csv for cybersecurity) combined
with data/prices closes: AdjOpen = aligned Open x (Adj Close / Close).
Open-validation violation dates (JNJ 2023-01-24 + 2023-08-23, LLY
2023-01-24, from the #93 alignment report; cyber: none) collapse the
split — AdjOpen is set to the prior close's Adj Close, preserving the
day's close-to-close return exactly and removing only the unreliable
overnight/intraday split.

CONTROL GATE (all must pass before the variant is read):
  (a) verbatim harness reproduces #33: +1,017.8% price-only
      (published window), +1,078.9% price-only (engine window),
      +618.17% costed (engine window);
  (b) this generalised runner, 3-group mode with chooser forced to
      Builders, is byte-identical (max |dRet| < 1e-12) to the
      verbatim costed control;
  (c) this generalised runner in 3-group mode reproduces #72
      (+706.9% costed / +1,291.4% price-only, 70 switches) against
      #72's saved results JSON;
  (d) this generalised runner in 5-group mode reproduces #73
      (+639.6% costed / +1,190.8% price-only, 93 switches) against
      #73's saved results JSON;
  (e) the AdjOpen construction reproduces engine_ohlc AdjOpen for NVDA
      to the cent (max |d| < $0.02) over the window.

BARS (registration): Arm A beats #72 on costed AND price-only total
return AND beats #33 costed; beats QQQ and SPY; beats #72 in >= 2 of 3
sub-periods (costed); Sharpe >= SPY (guardrail); drawdown under the
relative rule (within -40%, else excess return over #72 >= 5x excess DD
beyond -40%). Arm B judged by the same bars, reported alongside.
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
GROUPS3 = {
    "Builders": ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"],
    "Chips": ["NVDA", "AMD", "AVGO", "ARM", "TSM", "ASML", "AMAT", "KLAC",
              "LRCX", "ANET", "CRDO"],
    "Memory": ["MU", "SNDK", "WDC", "STX"],
}
GROUPS5 = dict(GROUPS3)
GROUPS5["Platforms"] = ["AAPL", "MSFT", "GOOGL", "META"]
GROUPS5["Software"] = ["ORCL", "PLTR", "CDNS", "SNPS"]
GROUPS6 = dict(GROUPS3)
GROUPS6["Cybersecurity"] = ["PANW", "CRWD", "FTNT", "NET", "ZS"]
GROUPS6["Energy"] = ["XOM", "CVX", "COP", "EOG", "SLB"]
GROUPS6["Staples"] = ["KO", "PG", "WMT", "COST"]
GROUPS8 = dict(GROUPS6)
GROUPS8["Industrials"] = ["CAT", "GE", "ETN"]
GROUPS8["Healthcare"] = ["JNJ", "LLY", "UNH"]
ORDER3 = ["Builders", "Chips", "Memory"]          # #72 tie-break order
ORDER5 = ["Builders", "Chips", "Memory", "Platforms", "Software"]
ORDER6 = ["Builders", "Chips", "Memory", "Cybersecurity", "Energy", "Staples"]
ORDER8 = ORDER6 + ["Industrials", "Healthcare"]
UNION3 = GROUPS3["Builders"] + GROUPS3["Chips"] + GROUPS3["Memory"]
UNION5 = UNION3 + GROUPS5["Platforms"] + GROUPS5["Software"]
UNION6 = UNION3 + GROUPS6["Cybersecurity"] + GROUPS6["Energy"] + GROUPS6["Staples"]
UNION8 = UNION6 + GROUPS8["Industrials"] + GROUPS8["Healthcare"]
assert all(t in UNIVERSE for t in UNION5) and len(UNION5) == 31
assert "ETN" not in UNION5 and len(set(UNION5)) == 31
assert len(UNION6) == 37 and len(set(UNION6)) == 37
assert len(UNION8) == 43 and len(set(UNION8)) == 43
# New names must have a price file and (OHLC file or aligned open).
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

# control (e): the AdjOpen construction must reproduce engine_ohlc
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
print(f"control (e): AdjOpen construction vs engine_ohlc, NVDA: "
      f"max |d| = ${_e_max:.4f} over {len(_e)} days")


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
for _g in (GROUPS3, GROUPS5, GROUPS6, GROUPS8):
    _ALL_GROUPS.update(_g)
for name in _ALL_GROUPS:
    s = basket_daily_series(_ALL_GROUPS[name])
    RARR[name] = s.values.astype(float)
QPOS = {d: i for i, d in enumerate(QCAL)}


def make_leader(order):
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
        return best if best is not None else "Builders"

    def genuine(p):
        return all(trailing20(n, p) is not None for n in order)

    def leader_for_day(d):
        return leader_at_pos(QPOS[d])

    return leader_at_pos, genuine, leader_for_day


lead3_at, genuine3, leader3 = make_leader(ORDER3)
lead5_at, genuine5, leader5 = make_leader(ORDER5)
lead6_at, genuine6, leader6 = make_leader(ORDER6)
lead8_at, genuine8, leader8 = make_leader(ORDER8)

# ================= generalised rotation runner =======================


def run_rotation(chooser, costed, groups, union):
    assets = ["QQQ"] + list(union)
    rows = []
    eq = 1.0
    prev = {a: (1.0 if a == "QQQ" else 0.0) for a in assets}
    for d in cal[1:]:
        riskon = bool(sig.loc[d])
        basket = chooser(d) if riskon else None
        tgt = {a: 0.0 for a in assets}
        if riskon:
            for s in groups[basket]:
                tgt[s] = 1.0 / len(groups[basket])
        else:
            tgt["QQQ"] = 1.0
        app = applied_weights(assets, tgt, d)
        over = seg_return(assets, prev, OVER, d)
        intra = seg_return(assets, app, INTRA, d)
        delta = sum(abs(app[a] - prev[a]) for a in assets)
        cost = COST_BPS * delta if costed else 0.0
        r = (1.0 + over) * (1.0 - cost) * (1.0 + intra) - 1.0
        eq *= (1.0 + r)
        rows.append({"date": d, "riskon": riskon, "basket": basket,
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


# ================= control (b): forced-Builders fidelity =============
gen_b = run_rotation(lambda d: "Builders", costed=True, groups=GROUPS3, union=UNION3)
max_diff = float(np.max(np.abs(gen_b["ret"].values - costed_ctrl["ret"].values)))
controls["FIDELITY_forced_builders_vs_verbatim"] = {
    "max_abs_dret": max_diff, "reproduces": bool(max_diff < 1e-12)}
print(f"fidelity cross-check: max |dRet| generalised(Builders) vs verbatim = {max_diff:.2e}")

# ================= control (c): reproduce #72 in 3-group mode ========
ref72 = json.load(open(os.path.join(
    FILES, "subsector-rotation-test-72-2026-11-12-results.json")))
ref72_costed = ref72["rotation"]["costed"]["overall"]["total"]
ref72_price = ref72["rotation"]["price_only"]["overall"]["total"]
ref72_diag = ref72["rotation"]["diagnostics"]

repro72_c = run_rotation(leader3, costed=True, groups=GROUPS3, union=UNION3)
repro72_p = run_rotation(leader3, costed=False, groups=GROUPS3, union=UNION3)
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

# ================= control (d): reproduce #73 in 5-group mode ========
ref73 = json.load(open(os.path.join(
    FILES, "subsector-rotation-5group-test-73-2026-11-12-results.json")))
ref73_costed = ref73["rotation5"]["costed"]["overall"]["total"]
ref73_price = ref73["rotation5"]["price_only"]["overall"]["total"]
ref73_diag = ref73["rotation5"]["diagnostics"]

repro73_c = run_rotation(leader5, costed=True, groups=GROUPS5, union=UNION5)
repro73_p = run_rotation(leader5, costed=False, groups=GROUPS5, union=UNION5)
repro73_diag = diagnostics(repro73_c, ORDER5, lead5_at, genuine5)
controls["R73_costed"] = {
    "got_total": float(fe.stats_from_returns(repro73_c.index, repro73_c["ret"].values)["total"]),
    "reference_total": float(ref73_costed),
    "reproduces": bool(abs(fe.stats_from_returns(repro73_c.index, repro73_c["ret"].values)["total"]
                           - ref73_costed) < 0.01)}
controls["R73_priceonly"] = {
    "got_total": float(fe.stats_from_returns(repro73_p.index, repro73_p["ret"].values)["total"]),
    "reference_total": float(ref73_price),
    "reproduces": bool(abs(fe.stats_from_returns(repro73_p.index, repro73_p["ret"].values)["total"]
                           - ref73_price) < 0.02)}
controls["R73_switches"] = {
    "got": repro73_diag["switches_total"], "reference": ref73_diag["switches_total"],
    "reproduces": bool(repro73_diag["switches_total"] == ref73_diag["switches_total"])}

controls["ALL_PASS"] = all(v["reproduces"] for v in controls.values()
                           if isinstance(v, dict))
print(json.dumps({"controls": controls}, indent=1, default=str))
if not controls["ALL_PASS"]:
    out = {"status": "CONTROL_FAIL", "controls": controls}
    with open(os.path.join(FILES, "test-94-expanded-rotation-results.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    print("CONTROL_FAIL — stopping, no variant verdicts.")
    sys.exit(1)

bench = chassis.bench_on(cal)
riskon_days = int(sig.loc[cal[1:]].sum())
SPY_SHARPE = bench["SPY"]["overall"]["sharpe"]
REF72_COST = float(ref72_diag["variant_total_cost"])
REF72_DELTA = float(ref72_diag["variant_total_delta"])
REF72_PERSIST = float(ref72_diag["persistence_20d"]["fraction"])
st72_c = fe.period_stats(pd.Series(repro72_c["ret"].values, index=repro72_c.index))
st72_p = fe.period_stats(pd.Series(repro72_p["ret"].values, index=repro72_p.index))
st73_c = fe.period_stats(pd.Series(repro73_c["ret"].values, index=repro73_c.index))
st73_p = fe.period_stats(pd.Series(repro73_p["ret"].values, index=repro73_p.index))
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


def standalone_totals(order):
    """Each group's own continuously-held total return over the window
    (from its basket daily series) — context for the leave-one-out."""
    out = {}
    for n in order:
        r = pd.Series(RARR[n], index=QCAL).dropna()
        out[n] = float(np.prod(1.0 + r.values) - 1.0)
    return out


def leave_one_out(order, groups):
    """Re-run the rotation with each group removed in turn (costed).
    delta = full costed total - LOO costed total: a negative delta means
    removing the group IMPROVED the total, i.e. the group was a drag."""
    out = {}
    for g in order:
        sub_order = [n for n in order if n != g]
        sub_groups = {n: groups[n] for n in sub_order}
        sub_union = []
        for n in sub_order:
            sub_union += groups[n]
        _lead_at, _genuine, _leader = make_leader(sub_order)
        _run = run_rotation(_leader, costed=True, groups=sub_groups,
                            union=sub_union)
        _st = fe.period_stats(pd.Series(_run["ret"].values, index=_run.index))
        out[g] = {"costed_total": float(_st["overall"]["total"]),
                  "costed_sharpe": float(_st["overall"]["sharpe"]),
                  "costed_maxDD": float(_st["overall"]["maxDD"])}
    return out


def run_arm(order, groups, union, leader, lead_at, genuine):
    rot_c = run_rotation(leader, costed=True, groups=groups, union=union)
    rot_p = run_rotation(leader, costed=False, groups=groups, union=union)
    st_c = fe.period_stats(pd.Series(rot_c["ret"].values, index=rot_c.index))
    st_p = fe.period_stats(pd.Series(rot_p["ret"].values, index=rot_p.index))
    diag = diagnostics(rot_c, order, lead_at, genuine)
    return rot_c, rot_p, st_c, st_p, diag


# ================= Arm A: 6 groups (PRIMARY) ==========================
rot6_c, rot6_p, st6_c, st6_p, diag6 = run_arm(
    ORDER6, GROUPS6, UNION6, leader6, lead6_at, genuine6)
bars6 = bars_for(st6_c, st6_p)
loo6 = leave_one_out(ORDER6, GROUPS6)
for g in loo6:
    loo6[g]["delta_vs_full_costed"] = float(st6_c["overall"]["total"]
                                            - loo6[g]["costed_total"])
std6 = standalone_totals(ORDER6)

# ================= Arm B: 8 groups (SECONDARY) ========================
rot8_c, rot8_p, st8_c, st8_p, diag8 = run_arm(
    ORDER8, GROUPS8, UNION8, leader8, lead8_at, genuine8)
bars8 = bars_for(st8_c, st8_p)
loo8 = leave_one_out(ORDER8, GROUPS8)
for g in loo8:
    loo8[g]["delta_vs_full_costed"] = float(st8_c["overall"]["total"]
                                            - loo8[g]["costed_total"])
std8 = standalone_totals(ORDER8)

print("ROTATION6", json.dumps({
    "costed_total": st6_c["overall"]["total"], "costed_sharpe": st6_c["overall"]["sharpe"],
    "costed_maxDD": st6_c["overall"]["maxDD"], "priceonly_total": st6_p["overall"]["total"],
    "priceonly_sharpe": st6_p["overall"]["sharpe"], "priceonly_maxDD": st6_p["overall"]["maxDD"],
    "ref72_costed_total": st72_c["overall"]["total"],
    "ref72_priceonly_total": st72_p["overall"]["total"],
    "G_costed": {g: st6_c[g]["total"] for g in fe.GATE_PERIODS},
    "G_ref72_costed": {g: st72_c[g]["total"] for g in fe.GATE_PERIODS},
    "bars": bars6, "diag": diag6, "leave_one_out": loo6,
    "standalone_totals": std6}, indent=1, default=str))
print("ROTATION8", json.dumps({
    "costed_total": st8_c["overall"]["total"], "costed_sharpe": st8_c["overall"]["sharpe"],
    "costed_maxDD": st8_c["overall"]["maxDD"], "priceonly_total": st8_p["overall"]["total"],
    "priceonly_sharpe": st8_p["overall"]["sharpe"], "priceonly_maxDD": st8_p["overall"]["maxDD"],
    "ref72_costed_total": st72_c["overall"]["total"],
    "ref72_priceonly_total": st72_p["overall"]["total"],
    "G_costed": {g: st8_c[g]["total"] for g in fe.GATE_PERIODS},
    "G_ref72_costed": {g: st72_c[g]["total"] for g in fe.GATE_PERIODS},
    "bars": bars8, "diag": diag8, "leave_one_out": loo8,
    "standalone_totals": std8}, indent=1, default=str))

results = {"status": "OK", "controls": controls, "benchmarks": bench,
           "riskon_days": riskon_days, "groups": {"armA": GROUPS6, "armB": GROUPS8},
           "fidelity_max_diff": max_diff,
           "ref72": {"costed": st72_c, "price_only": st72_p,
                     "diagnostics": repro72_diag,
                     "saved_total_cost": REF72_COST, "saved_total_delta": REF72_DELTA},
           "ref73": {"costed": st73_c, "price_only": st73_p,
                     "diagnostics": repro73_diag},
           "control33_costed": fe.period_stats(
               pd.Series(costed_ctrl["ret"].values, index=costed_ctrl.index)),
           "rotation6": {"costed": st6_c, "price_only": st6_p, "bars": bars6,
                         "diagnostics": diag6, "leave_one_out": loo6,
                         "standalone_totals": std6},
           "rotation8": {"costed": st8_c, "price_only": st8_p, "bars": bars8,
                         "diagnostics": diag8, "leave_one_out": loo8,
                         "standalone_totals": std8}}

with open(os.path.join(FILES, "test-94-expanded-rotation-results.json"), "w") as f:
    json.dump(results, f, indent=1, default=str)
print("WROTE test-94-expanded-rotation-results.json")
