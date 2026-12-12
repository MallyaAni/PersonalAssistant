#!/usr/bin/env python3
"""TEST #96 — Rotation lookback sensitivity: is the 20-session ruler the
right length? (experiment-register.md, section #96, registered 2026-12-10
at Ani's direction on the Dec 9, 2026 voice call: "That's up to you. I feel
like it would yield better results.")

Question: #72 ranks baskets by trailing 20-session equal-weight relative
strength. Ani's hypothesis is a longer window yields better results; his
counter-concern is that sector moves are news/catalyst-driven and can flip
at any moment, so a longer window may lag too much. The test decides.

Machinery frozen exactly as #72/#94 (final-engine harness's verbatim
Chassis33): same regime gate, risk-off = 100% QQQ, leader = highest
trailing-L-session equal-weight basket return at the prior close
(point-in-time), ties -> Builders, window 2022-10-03 -> 2026-11-04,
costs 7.5 bps x sum|delta| at each open rebalance (#58 segment
accounting); reported costed AND price-only. ONLY L changes: arms
L = 20 (control), 40, 60. Same 3 baskets as #72, no gate changes.

Price data: OHLC names load from data/hybrid_ohlc + final-engine-audit/
engine_ohlc as in #72/#94. Basket series are computed over the full
calendar, so the 40- and 60-session rulers have genuine history from the
first window day (asserted in the run: genuine at window start for all
three L values).

CONTROL GATE (all must pass before any arm is read):
  (a) verbatim harness reproduces #33: +1,017.8% price-only
      (published window), +1,078.9% price-only (engine window),
      +618.17% costed (engine window);
  (b) this generalised runner, 3-group mode with chooser forced to
      Builders, is byte-identical (max |dRet| < 1e-12) to the
      verbatim costed control;
  (c) the 20-session arm reproduces #72 (+706.9% costed /
      +1,291.4% price-only, 70 switches) against #72's saved
      results JSON;
  (d) the AdjOpen construction reproduces engine_ohlc AdjOpen for NVDA
      to the cent (max |d| < $0.02) over the window.

BARS (registration, identical to #94): an arm beats #72 on costed AND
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
LOOKBACKS = [20, 40, 60]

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
ORDER3 = ["Builders", "Chips", "Memory"]          # #72 tie-break order
UNION3 = GROUPS3["Builders"] + GROUPS3["Chips"] + GROUPS3["Memory"]
assert all(t in UNIVERSE for t in UNION3) and len(UNION3) == 23
_PRICE_DIR = os.path.join(FILES, "data", "prices")
_AL93 = pd.read_csv(os.path.join(FILES, "test-93-opens-aligned.csv"))
_ALIGNED_TICKERS = set(_AL93["ticker"])
_OHLC_TICKERS = {f[:-4] for f in os.listdir(os.path.join(FILES, "data", "hybrid_ohlc"))} | \
    {f[:-4] for f in os.listdir(os.path.join(FILES, "final-engine-audit", "engine_ohlc"))}
for _t in UNION3:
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
    """Open-validation violation dates per ticker, from the #93
    alignment report. On those dates the aligned open is unreliable and
    the split is collapsed (see fetch_constructed)."""
    out = {}
    rep = json.load(open(os.path.join(FILES, "test-93-opens-alignment-report.json")))
    for t, v in rep.items():
        for d in v.get("fallback_dates_open_out_of_range", []):
            out.setdefault(t, []).append(pd.Timestamp(d))
    return out


VIOLATIONS = _violation_dates()

_ALIGNED = {}
for _t, _g in _AL93.groupby("ticker"):
    _ALIGNED[_t] = _g.set_index(pd.to_datetime(_g["Date"]))["Open"]


def fetch_constructed(sym):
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
for a in ["QQQ"] + sorted(set(UNION3)):
    o, i = leg_returns(fetch_price(a))
    OVER[a], INTRA[a] = o.reindex(QCAL), i.reindex(QCAL)

# control (d): the AdjOpen construction must reproduce engine_ohlc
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
print(f"control (d): AdjOpen construction vs engine_ohlc, NVDA: "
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
for name in GROUPS3:
    s = basket_daily_series(GROUPS3[name])
    RARR[name] = s.values.astype(float)
QPOS = {d: i for i, d in enumerate(QCAL)}


def make_leader(order, L):
    """Leader by trailing-L-session equal-weight basket return at the
    prior close. Falls back to Builders only while the window is not
    yet full (warm-up); the runner asserts genuine at window start."""

    def trailing(name, p):
        if p < L + 1:
            return None
        w = RARR[name][p - L:p]
        if np.isnan(w).any():
            return None
        return float(np.prod(1.0 + w) - 1.0)

    def leader_at_pos(p):
        best, best_val = None, None
        for name in order:                   # first in order wins ties
            v = trailing(name, p)
            if v is None:
                continue
            if best_val is None or v > best_val:
                best, best_val = name, v
        return best if best is not None else "Builders"

    def genuine(p):
        return all(trailing(n, p) is not None for n in order)

    def leader_for_day(d):
        return leader_at_pos(QPOS[d])

    return leader_at_pos, genuine, leader_for_day


LEADERS = {L: make_leader(ORDER3, L) for L in LOOKBACKS}

# Warm-up check: the ruler must be genuine from the first window day,
# otherwise the longer arms would hold Builders by fallback inside the
# window and the comparison would not be a clean ruler test.
warmup = {}
for L in LOOKBACKS:
    _at, _gen, _ld = LEADERS[L]
    p0 = QPOS[cal[1]]
    warmup[L] = {"genuine_at_window_start": bool(_gen(p0)),
                 "window_start_pos_in_full_cal": int(p0)}
print("warmup:", json.dumps(warmup, default=str))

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


def diagnostics(run_df, order, lead_at, genuine, persist_horizon):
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
    # Persistence at the arm's own horizon (primary) and at 20d
    # (comparability with #72/#94).
    pers = {}
    for hz in (persist_horizon, 20):
        hits, n = 0, 0
        for d in ron.index:
            p = QPOS[d]
            if p + hz < len(QCAL) and genuine(p) and genuine(p + hz):
                n += 1
                hits += int(lead_at(p) == lead_at(p + hz))
        pers[f"{hz}d"] = {"hits": int(hits), "n": int(n),
                          "fraction": float(hits / n) if n else None}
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
        "persistence": pers,
    }


# ================= control (b): forced-Builders fidelity =============
gen_b = run_rotation(lambda d: "Builders", costed=True, groups=GROUPS3, union=UNION3)
max_diff = float(np.max(np.abs(gen_b["ret"].values - costed_ctrl["ret"].values)))
controls["FIDELITY_forced_builders_vs_verbatim"] = {
    "max_abs_dret": max_diff, "reproduces": bool(max_diff < 1e-12)}
print(f"fidelity cross-check: max |dRet| generalised(Builders) vs verbatim = {max_diff:.2e}")

# ================= control (c): reproduce #72 with L=20 ==============
ref72 = json.load(open(os.path.join(
    FILES, "subsector-rotation-test-72-2026-11-12-results.json")))
ref72_costed = ref72["rotation"]["costed"]["overall"]["total"]
ref72_price = ref72["rotation"]["price_only"]["overall"]["total"]
ref72_diag = ref72["rotation"]["diagnostics"]

lead20_at, genuine20, leader20 = LEADERS[20]
repro72_c = run_rotation(leader20, costed=True, groups=GROUPS3, union=UNION3)
repro72_p = run_rotation(leader20, costed=False, groups=GROUPS3, union=UNION3)
repro72_diag = diagnostics(repro72_c, ORDER3, lead20_at, genuine20, 20)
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

controls["ALL_PASS"] = all(v["reproduces"] for v in controls.values()
                           if isinstance(v, dict))
print(json.dumps({"controls": controls, "warmup": warmup}, indent=1, default=str))
if not controls["ALL_PASS"]:
    out = {"status": "CONTROL_FAIL", "controls": controls, "warmup": warmup}
    with open(os.path.join(FILES, "test-96-lookback-sensitivity-results.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    print("CONTROL_FAIL — stopping, no arm verdicts.")
    sys.exit(1)
if not all(warmup[L]["genuine_at_window_start"] for L in LOOKBACKS):
    print("WARMUP_FAIL — a ruler is not genuine at window start; "
          "stopping before reading arms.")
    sys.exit(1)

bench = chassis.bench_on(cal)
riskon_days = int(sig.loc[cal[1:]].sum())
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


# ================= run the three arms =================================
arms = {}
for L in LOOKBACKS:
    lead_at, genuine, leader = LEADERS[L]
    rot_c = run_rotation(leader, costed=True, groups=GROUPS3, union=UNION3)
    rot_p = run_rotation(leader, costed=False, groups=GROUPS3, union=UNION3)
    st_c = fe.period_stats(pd.Series(rot_c["ret"].values, index=rot_c.index))
    st_p = fe.period_stats(pd.Series(rot_p["ret"].values, index=rot_p.index))
    diag = diagnostics(rot_c, ORDER3, lead_at, genuine, L)
    arms[L] = {"run_c": rot_c, "run_p": rot_p, "st_c": st_c, "st_p": st_p,
               "diag": diag, "bars": bars_for(st_c, st_p) if L != 20 else None,
               "leader": leader, "lead_at": lead_at, "genuine": genuine}
    print(f"L={L}: costed {st_c['overall']['total']:+.2%} "
          f"price-only {st_p['overall']['total']:+.2%} "
          f"sharpe {st_c['overall']['sharpe']:.3f} "
          f"maxDD {st_c['overall']['maxDD']:.2%} "
          f"switches {diag['switches_total']} "
          f"bars={'CONTROL' if L == 20 else arms[L]['bars']['PASS']}")


# ================= stress-episode edge analysis =======================
# Episodes from the #95 feasibility check: all days the system sat parked
# in QQQ. For each episode, per arm: leader on the last risk-on day before
# the episode, leader on the first risk-on day after it, the settled leader
# (leader on the 20th risk-on session after re-entry), switches in the
# first 20 risk-on sessions after re-entry, and days-to-settle (first
# risk-on session index whose leader equals the settled leader).
EPISODES = [
    ("2022-10-04", "2022-10-20"), ("2024-08-06", "2024-08-06"),
    ("2025-04-04", "2025-04-17"), ("2025-04-22", "2025-04-23"),
    ("2026-03-30", "2026-03-31"),
]
riskon_idx = [d for d in cal[1:] if bool(sig.loc[d])]
riskon_pos = {d: i for i, d in enumerate(riskon_idx)}


def episode_edges():
    out = []
    for s, e in EPISODES:
        s_ts, e_ts = pd.Timestamp(s), pd.Timestamp(e)
        in_ep = [d for d in cal[1:] if s_ts <= d <= e_ts]
        off = [d for d in in_ep if not bool(sig.loc[d])]
        if not off:
            out.append({"episode": f"{s}..{e}", "note": "no risk-off days in range"})
            continue
        last_off = max(off)
        after = [d for d in riskon_idx if d > last_off]
        before = [d for d in riskon_idx if d < min(off)]
        if not after or not before:
            out.append({"episode": f"{s}..{e}", "note": "no risk-on day on one side"})
            continue
        first_re = after[0]
        i0 = riskon_pos[first_re]
        window20 = riskon_idx[i0:i0 + 20]
        rec = {"episode": f"{s}..{e}",
               "last_riskoff_day": str(last_off.date()),
               "first_riskon_after": str(first_re.date()),
               "n_riskon_after_available": len(window20)}
        for L in LOOKBACKS:
            leader = arms[L]["leader"]
            pre = leader(before[-1])
            seq = [leader(d) for d in window20]
            settled = seq[-1]
            settle = next((i for i, b in enumerate(seq) if b == settled), None)
            switches = sum(1 for a, b in zip(seq[:-1], seq[1:]) if a != b)
            rec[f"L{L}"] = {"pre_episode_leader": pre,
                            "first_reentry_leader": seq[0],
                            "settled_leader": settled,
                            "flipped_across_episode": bool(pre != seq[0]),
                            "switches_first_20_riskon": int(switches),
                            "days_to_settle": int(settle) if settle is not None else None}
        out.append(rec)
    return out


edges = episode_edges()
print("EPISODE_EDGES", json.dumps(edges, indent=1, default=str))

results = {"status": "OK", "controls": controls, "warmup": warmup,
           "benchmarks": bench, "riskon_days": riskon_days,
           "lookbacks": LOOKBACKS,
           "groups": GROUPS3,
           "fidelity_max_diff": max_diff,
           "ref72": {"costed": st72_c, "price_only": st72_p,
                     "diagnostics": repro72_diag},
           "control33_costed": fe.period_stats(
               pd.Series(costed_ctrl["ret"].values, index=costed_ctrl.index)),
           "arms": {str(L): {"costed": arms[L]["st_c"],
                             "price_only": arms[L]["st_p"],
                             "bars": arms[L]["bars"],
                             "diagnostics": arms[L]["diag"]}
                    for L in LOOKBACKS},
           "episode_edges": edges}

with open(os.path.join(FILES, "test-96-lookback-sensitivity-results.json"), "w") as f:
    json.dump(results, f, indent=1, default=str)
print("WROTE test-96-lookback-sensitivity-results.json")
