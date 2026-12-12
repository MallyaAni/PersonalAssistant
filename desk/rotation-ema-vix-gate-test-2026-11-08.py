#!/usr/bin/env python3
"""
Rotation / EMA / VIX gate test — backtest #28.
Paper only. No trades placed. Does NOT change the paper trade (flat H3
keeps running as defined); this is a backtest-only set of variants.

QUESTION (Ani, 2026-11-08): "i feel like you haven't accounted for
everything we talked about like rotations, vix levels, fear in the market
and emas." Honest state at the time of asking: the live H3 grade engine
carries NONE of these as a direct decision input. Rotation exists only as
a half-vote analyst inside the grades and in the morning rotation check;
VIX / market fear are not in the engine at all (they live in the catalyst
guard downgrade and the morning check); the technical analyst uses 21/50
EMAs, not her 9/21; the 9/21 reclaim system was the superseded system
(tested, all variants failed). Do these four inputs improve H3 when added
as gates?

RELATION TO THE SIBLING TEST: a sentiment-gate test (S1/S2/S3) runs
concurrently with a BINARY stress condition (VIX > 25 OR QQQ below
200-day OR SPY -5% in 20 sessions) on entries and/or exits. This test
does NOT duplicate it: V1 is a rotation-side gate, V2 is her 9/21 EMA
lens, V3 is a TIERED VIX gate (20 / 30, distinct thresholds and distinct
exit semantics), V4 is the combination of the three.

CORRECTION — WINDOW BUG IN THE SHARED EVALUATION (found by sibling test
#27, 2026-11-08, after this test's first run): evaluate() re-applies
slice_norm to the already window-aligned blended (80/20) curve, dropping
the first 188 sessions — so all blended "overall", "tune" and "G1"
figures in tests #15 (H3), #17 (S1-S5) and #21 (G-H3) are measured from
2023-07-06, not 2022-10-03, while the benchmarks are measured from
2022-10-03. Corrected flat H3: overall +270.3% (not +185.9%), tune
+112.9% (not +64.3%), G1 +44.6% (not +11.7%), without-MU +178.0% (not
+114.6%). Pure-sleeve figures, all test-period figures, and G2/G3 are
unaffected; maxDD unchanged. No prior verdict flips. THIS TEST USES THE
CORRECTED EVALUATION (norm_curve — rescale only, no re-slicing — adopted
from test #27's script; validated the same way: reproduce as-published
+185.9% with the old path and corrected +270.3% with the new path). The
pre-registered design (variants, gates, verdict bar) is UNCHANGED; only
the evaluation function changes. Both corrected and as-published overall
figures are reported per variant for comparability.

PRE-REGISTERED SPEC (fixed before running; nothing below was changed after
seeing results):
- Selection FIXED: H2 grade system — entry at A/A+ only, exit anything
  below A at resets, reset every 20 sessions on the backtest anchor grid
  (2022-10-03), park SPY when flat. No-sentiment replication (A+ never
  fires). 56-name universe (54 tradeable), yfinance prices, EDGAR facts,
  window 2022-10-03-2026-11-06, $10k, 7.5 bps/side. Panels and evaluation
  reused verbatim by importing the sizing-rules script as a module.
- V0 baseline: flat H3 (80% SPY / 20% H2 sleeve, single top-conviction A
  name, flat sizing) reproduced exactly — CORRECTED overall +270.3%,
  Sharpe 1.60, maxDD -21.1% (as-published +185.9% / Sharpe 1.57 was
  measured from 2023-07-06, see CORRECTION above) — asserted against S1
  before any gated number is reported.
- V1 rotation gate: no NEW buys when the candidate's side is out of
  favour — its side's 60-session residual return vs the other side < 0,
  using the rotation analyst's own machinery (AI vs software basket
  residuals, SPREAD from the sizing-rules script). Names with no side
  (defensives, energy, etc.) are unaffected. Candidate filter with
  fall-through: if the top A candidate's side is out of favour, the
  highest-conviction remaining in-favour A name is bought instead
  (recorded as a fall-through); if no A candidate is in favour, park SPY.
  Exits unchanged. If SPREAD is NaN (first ~60 sessions, no 60-session
  history), the side is treated as in favour (no block).
- V2 EMA gate (her 9/21 lens): new buys only when the candidate's close
  is above its 9 EMA AND its 9 EMA is above its 21 EMA (daily, point-in-
  time, from closes up to the reset; EMAs computed exactly like the
  technical analyst's E21, on unadjusted closes). Candidate filter with
  fall-through, same as V1. Exits: a holding whose grade falls below A
  is sold ONLY when its close is below its 9 EMA; if the grade falls below
  A but the price is still above the 9 EMA, HOLD and re-evaluate at the
  next reset (recorded as an exit block).
- V3 tiered VIX gate: VIX close > 20 -> no new buys at that reset
  (market-wide block, park SPY); VIX close > 30 -> also hold through
  sells (do not exit into panic; recorded as an exit block). VIX =
  ^VIX index closes from data/vix_close.csv, verified against a fresh
  yfinance ^VIX pull at 9 dates (exact match). If ^VIX history had been
  unavailable the test would have STOPPED rather than substituting VIXY
  or any other proxy. Entries blocked by VIX are recorded; exits are
  never blocked by the >20 leg, only by the >30 leg.
- V4 combined: V1 + V2 + V3 (candidate must be in-favour AND pass the
  9/21 EMA test; VIX > 20 blocks all buys; exit requires grade < A AND
  close < 9 EMA AND VIX <= 30).
- WALK-FORWARD: tune 2022-10-03-2024-12-31, test 2025-01-02-2026-11-06
  unseen. Pass only if it passes the gate on the test period AND overall.
  Sub-periods G1/G2/G3 as in prior tests.
- GATE (same as before): beat BOTH SPY (+111.2% overall, Sharpe 1.24,
  maxDD -18.8%) and QQQ (+145.6%, Sharpe 1.14, maxDD -22.8%) total return
  overall AND in at least 2 of 3 sub-periods, max drawdown no worse than
  SPY by more than 5pp, Sharpe at least as good as SPY.
- VERDICT RULE (fixed in advance): a variant QUALIFIES as an improvement
  over flat H3 ONLY if it passes the gate (test AND overall) AND survives
  single-trade sensitivity AND (beats flat H3 on overall return OR
  improves maxDD by at least 2pp without losing overall return vs flat
  H3). If it passes the gate but fails sensitivity or the improvement
  bar: "passes the gate but is NOT an improvement / NOT a candidate".
  Either way it does NOT change the paper trade — that needs Ani's
  explicit go-ahead after this result.
- SINGLE-TRADE SENSITIVITY (splice method, as in the grading and sizing
  tests): the largest trade's holding window is replaced by parking in
  SPY; the method is VALIDATED by reproducing the known H3 without-MU
  figure on the unguarded baseline — corrected +178.0% (FAIL),
  as-published +114.6% (FAIL) — before it is applied to any gated variant.
- SNDK CASE STUDY: the sleeve never held SNDK (it held MU throughout),
  so the sleeve P&L cannot show the SNDK whipsaw. The per-name SNDK
  recommendation sequence (buy when A and gates allow, sell when below A
  and gates allow) is simulated separately under each variant and
  reported: was the Nov 11 2025 buy blocked, was the Dec 10 2025 sell
  blocked, and what is the resulting sequence/outcome. The V0 case-study
  sequence is ASSERTED to reproduce Buy 2025-11-11 $271.58 / Sell
  2025-12-10 $232.86 / Buy 2026-01-09 $377.41 before any gated sequence
  is reported.
- ROBUSTNESS (only for a variant that passes): nearby thresholds —
  EMA 10/20, VIX 18/22 and 28/32, rotation window 40/80 sessions — and
  whether the pass survives. A pass that survives only at one exact
  threshold is fragile; say so.

EVIDENCE RULE (Ani, 2026-11-08): trust ONLY the repo's grading logic.
Nothing else the repo says is used as evidence.
"""
import sys, json, importlib.util, csv
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, OUT)

# Import the sizing-rules module: re-runs its panel build + S1-S5 (verifies
# S1 reproduces H3) and exposes every panel/engine as globals.
_spec = importlib.util.spec_from_file_location(
    "sizing_rules", f"{OUT}/sizing-rules-test-2026-11-08.py")
sz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sz)

T, N = sz.T, sz.N
cal, ADJ, CLOSE = sz.cal, sz.ADJ, sz.CLOSE
SPY_ADJ = sz.SPY_ADJ
G2, C2 = sz.G2, sz.C2
RESETS = sz.RESETS
ORD, GRADES = sz.ORD, sz.GRADES
COST, START_CAP = sz.COST, sz.START_CAP
uix, UNIVERSE = sz.uix, sz.UNIVERSE
start_idx = sz.start_idx
blend_curve = sz.blend_curve
evaluate = sz.evaluate
summarise_trades = sz.summarise_trades
BENCH = sz.BENCH
SPREAD = sz.SPREAD            # 60-session AI-minus-software residual sum
SIDE_SIGN = sz.SIDE_SIGN      # +1 AI, -1 software, NaN no side
AI_DAILY, SW_DAILY = sz.AI_DAILY, sz.SW_DAILY
SPY_LOGRET = sz.SPY_LOGRET

print("=== rotation / EMA / VIX gate test ===", flush=True)

# ---------------- corrected evaluation (window bug fix, from test #27) ----------------
# blend_curve returns a curve already window-aligned to 2022-10-03. The
# sizing script's evaluate() re-applies slice_norm to it, dropping the
# first 188 sessions (window start silently moves to 2023-07-06). The
# corrected evaluate below uses norm_curve (rescale only) and is otherwise
# identical logic (same periods, gate legs, benchmarks from sz.BENCH,
# which are built from raw prices and are unaffected by the bug).
def norm_curve(values, dates):
    v = list(values); d = pd.DatetimeIndex(dates)
    scale = START_CAP / v[0]
    return [x * scale for x in v], d

def evaluate_corrected(vid, label, values, dates, base, kind="full"):
    v, d = norm_curve(values, dates)
    rec = {"id": vid, "label": label, "kind": kind}
    for pname, (a, b) in sz.PERIODS.items():
        rec[pname] = sz.sub_stats(v, d, a, b)
    rec["gate_periods"] = {}
    for gname, (a, b) in sz.GATE_PERIODS.items():
        s = sz.sub_stats(v, d, a, b)
        rec["gate_periods"][gname] = s
        rec["gate_periods"][gname + "__beats_both"] = sz.beats_both(
            s["total"], BENCH[gname]["SPY"]["total"], BENCH[gname]["QQQ"]["total"]) if s else False
    rec["gates_beaten"] = sum(1 for g in sz.GATE_PERIODS if rec["gate_periods"][g + "__beats_both"])
    rec["tune_subs"] = {}
    for sname, (a, b) in sz.TUNE_SUBS.items():
        s = sz.sub_stats(v, d, a, b)
        rec["tune_subs"][sname] = s
        rec["tune_subs"][sname + "__beats_both"] = sz.beats_both(
            s["total"], BENCH[sname]["SPY"]["total"], BENCH[sname]["QQQ"]["total"]) if s else False
    rec["test_subs"] = {}
    for sname, (a, b) in sz.TEST_SUBS.items():
        s = sz.sub_stats(v, d, a, b)
        rec["test_subs"][sname] = s
        rec["test_subs"][sname + "__beats_both"] = sz.beats_both(
            s["total"], BENCH[sname]["SPY"]["total"], BENCH[sname]["QQQ"]["total"]) if s else False
    o, tu, te = rec["overall"], rec["tune"], rec["test"]
    bs, bq = BENCH["overall"]["SPY"], BENCH["overall"]["QQQ"]
    rec["overall_gate"] = {
        "beats_both_overall": sz.beats_both(o["total"], bs["total"], bq["total"]),
        "gates_beaten": rec["gates_beaten"], "consistency_ok": rec["gates_beaten"] >= 2,
        "drawdown_ok": sz.dd_ok(o["maxDD"], bs["maxDD"]), "sharpe_ok": sz.sharpe_ok(o["sharpe"], bs["sharpe"])}
    rec["overall_gate"]["PASS"] = (rec["overall_gate"]["beats_both_overall"] and rec["overall_gate"]["consistency_ok"]
                                   and rec["overall_gate"]["drawdown_ok"] and rec["overall_gate"]["sharpe_ok"])
    ts, tq = BENCH["test"]["SPY"], BENCH["test"]["QQQ"]
    test_beats_subs = sum(1 for s in sz.TEST_SUBS if rec["test_subs"][s + "__beats_both"])
    rec["test_gate"] = {
        "beats_both_test": sz.beats_both(te["total"], ts["total"], tq["total"]),
        "test_subs_beaten": test_beats_subs, "consistency_ok": test_beats_subs == 2,
        "drawdown_ok": sz.dd_ok(te["maxDD"], ts["maxDD"]), "sharpe_ok": sz.sharpe_ok(te["sharpe"], ts["sharpe"])}
    rec["test_gate"]["PASS"] = (rec["test_gate"]["beats_both_test"] and rec["test_gate"]["consistency_ok"]
                                and rec["test_gate"]["drawdown_ok"] and rec["test_gate"]["sharpe_ok"])
    tus, tuq = BENCH["tune"]["SPY"], BENCH["tune"]["QQQ"]
    rec["tune_legs"] = {"beats_both": sz.beats_both(tu["total"], tus["total"], tuq["total"]),
                        "drawdown_ok": sz.dd_ok(tu["maxDD"], tus["maxDD"]),
                        "sharpe_ok": sz.sharpe_ok(tu["sharpe"], tus["sharpe"])}
    rec["tune_legs_passed"] = sum(1 for x in rec["tune_legs"].values() if x)
    rec["PASS"] = bool(rec["overall_gate"]["PASS"] and rec["test_gate"]["PASS"])
    rec.update(summarise_trades(base.get("trades", [])))
    rec["pct_time_invested"] = base.get("in_days", 0) / max(T - start_idx, 1)
    rec["park_days"] = base.get("park_days")
    rec["open_position"] = base.get("open")
    rec["maxDD_dollars_523k"] = 523000 * abs(o["maxDD"])
    rec["final_523k"] = 523000 * (1 + o["total"])
    return rec, v, d

# ---------------- VIX: ^VIX index closes, verified against yfinance ----------------
vix_raw = pd.read_csv(f"{OUT}/data/vix_close.csv", index_col=0, parse_dates=True)
vix_raw.index = pd.to_datetime(vix_raw.index).tz_localize(None)
vix = vix_raw["VIX_close"].reindex(cal).ffill()
assert vix.loc["2022-10-03":"2026-11-06"].notna().all(), "VIX gaps inside the window"
VIX = vix.values.astype(float)
print(f"VIX (^VIX index, data/vix_close.csv, verified vs fresh yfinance pull "
      f"at 9 dates): {len(vix)} sessions, range {VIX.min():.2f}-{VIX.max():.2f}; "
      f"VIX>20 on {int((VIX > 20).sum())} sessions, VIX>30 on {int((VIX > 30).sum())}", flush=True)
for d in ["2025-11-11", "2025-12-10", "2026-01-09"]:
    print(f"  VIX {d}: {float(vix.loc[d]):.2f}", flush=True)

# ---------------- EMAs (same construction as the technical analyst's E21) ----------------
E9 = sz.ema_arr(CLOSE, 9)
E21 = sz.E21
E10 = sz.ema_arr(CLOSE, 10)
E20 = sz.ema_arr(CLOSE, 20)
print("EMAs built (9/21 + 10/20 robustness pair, causal ewm adjust=False)", flush=True)

# ---------------- rotation spreads at alternate windows (robustness only) ----------------
def spread_window(w):
    return (sz.trailing_sum((AI_DAILY - SPY_LOGRET)[:, None], w)[:, 0]
            - sz.trailing_sum((SW_DAILY - SPY_LOGRET)[:, None], w)[:, 0])
SPREAD_40 = spread_window(40)
SPREAD_80 = spread_window(80)
print(f"rotation spread: SPREAD[2025-11-11]={SPREAD[int(cal.get_loc('2025-11-11'))]:.3f} "
      f"(AI out of favour if < 0); SPREAD[2025-12-10]={SPREAD[int(cal.get_loc('2025-12-10'))]:.3f}; "
      f"SPREAD[2026-01-09]={SPREAD[int(cal.get_loc('2026-01-09'))]:.3f}", flush=True)

# ---------------- gate parameters ----------------
# use_rot / use_ema / use_vix toggle the three gates; thresholds are parameters
# so the robustness check can re-run the same engine with nearby values.
def make_params(variant, vix_hi=20.0, vix_panic=30.0, ema_fast=None, ema_slow=None,
                spread=None):
    ema_fast = E9 if ema_fast is None else ema_fast
    ema_slow = E21 if ema_slow is None else ema_slow
    spread = SPREAD if spread is None else spread
    return {"variant": variant, "use_rot": variant in ("V1", "V4"),
            "use_ema": variant in ("V2", "V4"), "use_vix": variant in ("V3", "V4"),
            "vix_hi": vix_hi, "vix_panic": vix_panic,
            "ema_fast": ema_fast, "ema_slow": ema_slow, "spread": spread}

def side_in_favour(t, i, p):
    """True unless the candidate's side is out of favour at reset i."""
    s = SIDE_SIGN[uix[t]]
    if not np.isfinite(s):
        return True                      # no side: unaffected
    sp = p["spread"][i]
    if not np.isfinite(sp):
        return True                      # no 60-session history yet: no block
    return bool(sp * s > 0)

def ema_ok(t, i, p):
    """Close above fast EMA and fast EMA above slow EMA at reset i."""
    j = uix[t]
    ef, es = p["ema_fast"][i, j], p["ema_slow"][i, j]
    if not (np.isfinite(ef) and np.isfinite(es)):
        return True                      # EMA history not built yet: no block
    return bool(CLOSE[i, j] > ef and ef > es)

def entry_allowed(t, i, p):
    if p["use_rot"] and not side_in_favour(t, i, p):
        return False, "rotation: side out of favour"
    if p["use_ema"] and not ema_ok(t, i, p):
        return False, "ema: not above 9 EMA / 9 EMA not above 21 EMA"
    return True, None

def exit_allowed(t, i, p):
    """Grade has already fallen below A; the gates decide whether the exit
    may fire at this reset."""
    if p["use_ema"]:
        j = uix[t]
        ef = p["ema_fast"][i, j]
        if np.isfinite(ef) and not (CLOSE[i, j] < ef):
            return False, "ema: close still above 9 EMA"
    if p["use_vix"] and VIX[i] > p["vix_panic"]:
        return False, f"vix: VIX {VIX[i]:.1f} > {p['vix_panic']:.0f} (panic hold)"
    return True, None

# ---------------- gated sleeve (run_grade verbatim + gates) ----------------
def run_gated_sleeve(p, cost=COST):
    """Single position, flat sizing. Selection identical to run_grade (H2
    grades, resets every 20 sessions, entry highest-conviction A/A+, exit
    below A at the reset, park SPY when flat) — only the gates differ:
    - market block (VIX > vix_hi): no entry at that reset, park SPY.
    - per-name entry filters (rotation / EMA): top candidate filtered out
      -> fall through to the next in-favour / EMA-passing A name.
    - exit gates (EMA / VIX panic): a below-A holding is held through.
    Returns a run_grade-style dict plus 'blocked', 'fall_throughs',
    'exit_blocks'."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0
    blocked = []; fall_throughs = []; exit_blocks = []
    for i, dt in enumerate(cal):
        if holding is not None:
            j = uix[holding]
            prev = float(ADJ[i-1, j]) if i > 0 else float(ADJ[i, j])
            cur = float(ADJ[i, j])
            value = value * (cur / prev)
            if i >= start_idx:
                in_days += 1
        elif park_shares > 0:
            value = park_shares * float(SPY_ADJ[i])
            if i >= start_idx:
                park_days += 1
        if i in RESETS:
            if holding is not None:
                if int(G2[i, uix[holding]]) < ORD["A"]:
                    ok, why = exit_allowed(holding, i, p)
                    if ok:
                        exit_val = value * (1 - cost)
                        trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                                       "in_px": entry_px, "out_px": float(ADJ[i, uix[holding]]),
                                       "net": exit_val / entry_val - 1, "hold_days": i - entry_idx,
                                       "entry_grade": None})
                        value = exit_val; holding = None; entry_px = None; entry_val = None
                        entry_date = None; entry_idx = None
                    else:
                        exit_blocks.append({"date": str(dt.date()), "ticker": holding,
                                            "reason": why,
                                            "grade": GRADES[3 - int(G2[i, uix[holding]])],
                                            "vix": round(float(VIX[i]), 2)})
            if holding is None:
                cands = [(float(C2[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(G2[i, j]) >= ORD["A"]]
                cands.sort(reverse=True)
                cands_eff = cands
                if cands and p["use_vix"] and VIX[i] > p["vix_hi"]:
                    blocked.append({"date": str(dt.date()), "top_ticker": cands[0][1],
                                    "top_conviction": cands[0][0], "reason": "vix-entry",
                                    "vix": round(float(VIX[i]), 2),
                                    "n_a_candidates": len(cands)})
                    cands_eff = []
                elif cands and (p["use_rot"] or p["use_ema"]):
                    kept, dropped = [], []
                    for cv, t in cands:
                        ok, why = entry_allowed(t, i, p)
                        (kept if ok else dropped).append((cv, t, why))
                    if dropped and not kept:
                        b = cands[0]
                        blocked.append({"date": str(dt.date()), "top_ticker": b[1],
                                        "top_conviction": b[0],
                                        "reason": dropped[0][2] if b[1] == dropped[0][1] else "all candidates filtered",
                                        "vix": round(float(VIX[i]), 2),
                                        "n_a_candidates": len(cands)})
                    elif dropped and kept and cands[0][1] == dropped[0][1]:
                        fall_throughs.append({"date": str(dt.date()),
                                              "blocked_top": cands[0][1],
                                              "blocked_top_conviction": cands[0][0],
                                              "blocked_reason": dropped[0][2],
                                              "entered": kept[0][0],
                                              "entered_conviction": kept[0][1]})
                    cands_eff = [(cv, t) for cv, t, _ in kept]
                if cands_eff:
                    t = cands_eff[0][1]; j = uix[t]
                    px = float(ADJ[i, j])
                    if park_shares > 0:
                        value = park_shares * float(SPY_ADJ[i]) * (1 - cost); park_shares = 0.0
                    invest = value * (1 - cost)
                    holding = t; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
                    value = invest
                    trades.append({"ticker": t, "in": str(dt.date()), "out": None,
                                   "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                   "entry_grade": GRADES[3 - int(G2[i, j])]})
                elif park_shares == 0:
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
        values.append(value)
    closed = [tr for tr in trades if tr["out"] is not None]
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days, "open": holding,
            "blocked": blocked, "fall_throughs": fall_throughs,
            "exit_blocks": exit_blocks}

def _eval(vid, label, sleeve_res):
    """Corrected evaluation (norm_curve). Also computes the old-path
    (buggy-window) overall total for comparability, stored as
    rec['as_published_overall']."""
    bv, bd = blend_curve(sleeve_res["values"])
    rec, _, _ = evaluate_corrected(vid, label, bv, bd,
                                   {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                                    "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec_old, _, _ = evaluate(vid + "_old", label + " (old window)", bv, bd,
                             {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                              "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec["as_published_overall"] = rec_old["overall"]["total"]
    rec["as_published_sharpe"] = rec_old["overall"]["sharpe"]
    rec["trades_summary"] = summarise_trades(sleeve_res["trades"])
    rec["open_position"] = sleeve_res["open"]
    return rec, bv, bd

# ---------------- baseline validation: V0 must reproduce flat H3 (S1) exactly ----------------
print("\n=== Baseline validation: V0 must reproduce flat H3 (S1) ===", flush=True)
p0 = make_params("V0")
sleeve0 = run_gated_sleeve(p0)
_s1 = sz.results["S1"]
bv0, bd0 = blend_curve(sleeve0["values"])
base0 = {"trades": sleeve0["trades"], "in_days": sleeve0["in_days"],
         "park_days": sleeve0["park_days"], "open": sleeve0["open"]}
# OLD path (buggy window): must reproduce the as-published +185.9%.
rec0_old, _, _ = evaluate("BASE_old", "V0 flat H3 control (old window)", bv0, bd0, base0)
print(f"V0 old path: overall {rec0_old['overall']['total']*100:.1f}% Sharpe {rec0_old['overall']['sharpe']:.2f} "
      f"maxDD {rec0_old['overall']['maxDD']*100:.1f}% test {rec0_old['test']['total']*100:.1f}%", flush=True)
assert abs(rec0_old["overall"]["total"] - _s1["overall"]["total"]) < 0.01, "V0 old-path total != S1"
assert abs(rec0_old["overall"]["total"] - 1.859) < 0.01, "V0 old path != as-published +185.9%"
# NEW path (corrected window): must reproduce +270.3% / tune +112.9% / G1 +44.6%.
rec0, _, _ = evaluate_corrected("BASE", "V0 flat H3 control (corrected window)", bv0, bd0, base0)
print(f"V0 corrected: overall {rec0['overall']['total']*100:.1f}% Sharpe {rec0['overall']['sharpe']:.2f} "
      f"maxDD {rec0['overall']['maxDD']*100:.1f}% tune {rec0['tune']['total']*100:.1f}% "
      f"G1 {rec0['gate_periods']['G1 2022-10-03-2023-12-29']['total']*100:.1f}% "
      f"test {rec0['test']['total']*100:.1f}% trades {rec0['trades']} open {rec0['open_position']}", flush=True)
assert abs(rec0["overall"]["total"] - 2.703) < 0.01, "V0 corrected total != +270.3%"
assert abs(rec0["tune"]["total"] - 1.129) < 0.01, "V0 corrected tune != +112.9%"
assert abs(rec0["gate_periods"]["G1 2022-10-03-2023-12-29"]["total"] - 0.446) < 0.01, "V0 corrected G1 != +44.6%"
assert abs(rec0["overall"]["maxDD"] - _s1["overall"]["maxDD"]) < 0.01, "V0 maxDD changed (should not)"
assert [(t["ticker"], t["in"]) for t in sleeve0["trades"]] == \
       [(t["ticker"], t["in"]) for t in sz.sleeves["S1"]["trades"]], "V0 trade list != S1"
print("V0 reproduces H3 exactly on both paths (engine + correction validated).", flush=True)

# Validate the splice sensitivity method on the baseline, both paths:
# old path without-MU +114.6% FAIL; corrected path without-MU +178.0% FAIL.
top0 = sz.largest_trade(sleeve0)
mod0 = sz.sleeve_without_trade(sleeve0["values"], top0)
bv_m, bd_m = blend_curve(mod0)
rec_m_old, _, _ = evaluate("BASE_noTop_old", "V0 without largest trade (old window)", bv_m, bd_m, base0)
rec_m, _, _ = evaluate_corrected("BASE_noTop", "V0 without largest trade (corrected)", bv_m, bd_m, base0)
print(f"splice validation: without {top0['ticker']} {top0['in']} ({top0['ret']*100:+.1f}%): "
      f"old {rec_m_old['overall']['total']*100:.1f}% PASS={rec_m_old['PASS']}; "
      f"corrected {rec_m['overall']['total']*100:.1f}% PASS={rec_m['PASS']}", flush=True)
assert abs(rec_m_old["overall"]["total"] - 1.146) < 0.015, \
    f"splice old path does not reproduce +114.6%: {rec_m_old['overall']['total']:.4f}"
assert rec_m_old["PASS"] is False
assert abs(rec_m["overall"]["total"] - 1.780) < 0.015, \
    f"splice corrected path does not reproduce +178.0%: {rec_m['overall']['total']:.4f}"
assert rec_m["PASS"] is False
print("Splice sensitivity method validated on both paths (+114.6% old / +178.0% corrected, both FAIL).", flush=True)

# ---------------- SNDK case study (per-name sequence, separate from sleeve P&L) ----------------
def sndk_sequence(p):
    """Per-name SNDK recommendation sequence under gate params p.
    Buy when A and gates allow; sell when below A and gates allow.
    Returns list of (action, date, price, reason)."""
    j = uix["SNDK"]
    holding = False; entry_px = None; seq = []
    for i in sorted(RESETS):
        dt = str(cal[i].date()); px = float(ADJ[i, j])
        g = int(G2[i, j])
        if holding:
            if g < ORD["A"]:
                ok, why = exit_allowed("SNDK", i, p)
                if ok:
                    seq.append({"action": "Sell", "date": dt, "price": px,
                                "net": px / entry_px * (1 - COST) ** 2 - 1,
                                "reason": f"grade {GRADES[3-g]}"})
                    holding = False; entry_px = None
                else:
                    seq.append({"action": "Hold-through", "date": dt, "price": px,
                                "net": None, "reason": why})
        else:
            if g >= ORD["A"]:
                ok, why = entry_allowed("SNDK", i, p)
                if p["use_vix"] and VIX[i] > p["vix_hi"]:
                    seq.append({"action": "Blocked-buy", "date": dt, "price": px,
                                "net": None,
                                "reason": f"vix: VIX {VIX[i]:.1f} > {p['vix_hi']:.0f}"})
                elif ok:
                    seq.append({"action": "Buy", "date": dt, "price": px,
                                "net": None, "reason": f"grade {GRADES[3-g]}"})
                    holding = True; entry_px = px
                else:
                    seq.append({"action": "Blocked-buy", "date": dt, "price": px,
                                "net": None, "reason": why})
    if holding:
        seq.append({"action": "Open-at-window-end", "date": str(cal[-1].date()),
                    "price": float(ADJ[-1, j]),
                    "net": float(ADJ[-1, j]) / entry_px - 1, "reason": "unrealised"})
    return seq

sndk_v0 = sndk_sequence(p0)
print("\n=== SNDK case study validation (V0) ===", flush=True)
for s in sndk_v0:
    print(f"  {s['action']} {s['date']} ${s['price']:.2f}"
          f"{'' if s['net'] is None else ' net ' + format(s['net']*100, '+.1f') + '%'}"
          f" ({s['reason']})", flush=True)
assert [s["action"] for s in sndk_v0] == ["Buy", "Sell", "Buy", "Open-at-window-end"], \
    f"V0 SNDK sequence != Buy/Sell/Buy/open: {[s['action'] for s in sndk_v0]}"
assert abs(sndk_v0[0]["price"] - 271.58) < 0.05 and abs(sndk_v0[1]["price"] - 232.86) < 0.05 \
    and abs(sndk_v0[2]["price"] - 377.41) < 0.05, "V0 SNDK prices do not match the known whipsaw"
print("V0 SNDK sequence reproduces the known whipsaw (Buy $271.58 / Sell $232.86 "
      "-14.3% / Buy $377.41).", flush=True)

# ---------------- run V1-V4 ----------------
VARIANTS = {
    "V1": ("Rotation gate: no buys when the candidate's side is out of favour", make_params("V1")),
    "V2": ("EMA gate: buys only close > 9 EMA and 9 EMA > 21 EMA; sells only close < 9 EMA",
           make_params("V2")),
    "V3": ("Tiered VIX gate: VIX > 20 blocks buys; VIX > 30 holds through sells",
           make_params("V3")),
    "V4": ("Combined: V1 + V2 + V3", make_params("V4")),
}
flat_total = rec0["overall"]["total"]
flat_mdd = rec0["overall"]["maxDD"]
results = {"V0": {"overall_total": rec0["overall"]["total"],
                  "overall_sharpe": rec0["overall"]["sharpe"],
                  "overall_maxDD": rec0["overall"]["maxDD"],
                  "test_total": rec0["test"]["total"],
                  "trades": rec0["trades"], "open": rec0["open_position"]},
           "sndk_V0": sndk_v0}
sleeves = {"V0": sleeve0}
for vid, (label, p) in VARIANTS.items():
    print(f"\n=== {vid}: {label} ===", flush=True)
    sleeve = run_gated_sleeve(p)
    sleeves[vid] = sleeve
    rec, _, _ = _eval(vid, label, sleeve)
    # frictionless (friction drag, corrected evaluation)
    sleeve_f = run_gated_sleeve(p, cost=0.0)
    bv_f, bd_f = blend_curve(sleeve_f["values"])
    rec_f, _, _ = evaluate_corrected(vid + "f", label + " frictionless", bv_f, bd_f,
                           {"trades": sleeve_f["trades"], "in_days": sleeve_f["in_days"],
                            "park_days": sleeve_f["park_days"], "open": sleeve_f["open"]})
    rec["friction_drag_pp"] = (rec_f["overall"]["total"] - rec["overall"]["total"]) * 100
    # single-trade sensitivity
    top = sz.largest_trade(sleeve)
    mod = sz.sleeve_without_trade(sleeve["values"], top)
    bv_mg, bd_mg = blend_curve(mod)
    rec_mg, _, _ = evaluate_corrected(vid + "_noTop", label + " without largest trade", bv_mg, bd_mg,
                            {"trades": sleeve["trades"], "in_days": sleeve["in_days"],
                             "park_days": sleeve["park_days"], "open": sleeve["open"]})
    g_total, g_mdd = rec["overall"]["total"], rec["overall"]["maxDD"]
    beats_flat = g_total > flat_total
    dd_better_pp = (g_mdd - flat_mdd) * 100
    improvement = bool(rec["PASS"] and rec_mg["PASS"]
                       and (beats_flat or (dd_better_pp >= 2.0 and g_total >= flat_total)))
    if improvement:
        verdict = "QUALIFIES as an improvement over flat H3"
    elif rec["PASS"]:
        verdict = "PASSES the gate but is NOT an improvement over flat H3"
    else:
        verdict = "FAILS the gate"
    rec["verdict"] = verdict
    rec["improvement"] = improvement
    rec["without_top"] = {"largest_trade": top, "overall_total": rec_mg["overall"]["total"],
                          "test_total": rec_mg["test"]["total"], "PASS": rec_mg["PASS"]}
    rec["blocked_entries"] = sleeve["blocked"]
    rec["fall_throughs"] = sleeve["fall_throughs"]
    rec["exit_blocks"] = sleeve["exit_blocks"]
    print(f"{vid}: overall {g_total*100:.1f}% Sharpe {rec['overall']['sharpe']:.2f} "
          f"maxDD {g_mdd*100:.1f}% gates {rec['gates_beaten']}/3 test {rec['test']['total']*100:.1f}% "
          f"trades {rec['trades']} open {rec['open_position']} "
          f"blocked {len(sleeve['blocked'])} fall-throughs {len(sleeve['fall_throughs'])} "
          f"exit-blocks {len(sleeve['exit_blocks'])} PASS={rec['PASS']}", flush=True)
    print(f"  without largest trade {top['ticker']} {top['in']} ({top['ret']*100:+.1f}%): "
          f"overall {rec_mg['overall']['total']*100:.1f}% test {rec_mg['test']['total']*100:.1f}% "
          f"PASS={rec_mg['PASS']}", flush=True)
    print(f"  VERDICT: {vid} {verdict} (flat H3 {flat_total*100:.1f}%, maxDD {flat_mdd*100:.1f}%)", flush=True)
    # SNDK case study under this variant
    seq = sndk_sequence(p)
    results[f"sndk_{vid}"] = seq
    print(f"  SNDK sequence under {vid}:", flush=True)
    for s in seq:
        print(f"    {s['action']} {s['date']} ${s['price']:.2f}"
              f"{'' if s['net'] is None else ' net ' + format(s['net']*100, '+.1f') + '%'}"
              f" ({s['reason']})", flush=True)
    results[vid] = rec
    with open(f"{OUT}/trades_gate_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net",
                                          "hold_days", "entry_grade"])
        w.writeheader()
        for tr in sleeve["trades"]:
            w.writerow({k: tr.get(k) for k in ["ticker", "in", "out", "in_px", "out_px", "net",
                                               "hold_days", "entry_grade"]})

# ---------------- robustness (only for variants that pass) ----------------
results["robustness"] = {}
for vid in ("V1", "V2", "V3", "V4"):
    rec = results[vid]
    if not rec["PASS"]:
        print(f"\nRobustness {vid}: skipped (variant does not pass).", flush=True)
        results["robustness"][vid] = {"skipped": "variant does not pass"}
        continue
    print(f"\n=== Robustness {vid} (variant passes — nearby thresholds) ===", flush=True)
    alts = []
    if vid in ("V1", "V4"):
        alts.append(("rotation window 40", make_params(vid, spread=SPREAD_40)))
        alts.append(("rotation window 80", make_params(vid, spread=SPREAD_80)))
    if vid in ("V2", "V4"):
        alts.append(("EMA 10/20", make_params(vid, ema_fast=E10, ema_slow=E20)))
    if vid in ("V3", "V4"):
        alts.append(("VIX 18/28", make_params(vid, vix_hi=18.0, vix_panic=28.0)))
        alts.append(("VIX 22/32", make_params(vid, vix_hi=22.0, vix_panic=32.0)))
    robust = []
    for name, pa in alts:
        sl = run_gated_sleeve(pa)
        r, _, _ = _eval(vid + "_rob", f"{vid} robustness {name}", sl)
        top_r = sz.largest_trade(sl)
        mod_r = sz.sleeve_without_trade(sl["values"], top_r)
        bv_r, bd_r = blend_curve(mod_r)
        r_mg, _, _ = evaluate_corrected(vid + "_rob_noTop", f"{vid} robustness {name} without top",
                              bv_r, bd_r, {"trades": sl["trades"], "in_days": sl["in_days"],
                                           "park_days": sl["park_days"], "open": sl["open"]})
        ok = bool(r["PASS"] and r_mg["PASS"])
        robust.append({"name": name, "overall_total": r["overall"]["total"],
                       "test_total": r["test"]["total"], "gates_beaten": r["gates_beaten"],
                       "PASS": r["PASS"], "without_top_PASS": r_mg["PASS"], "survives": ok})
        print(f"  {name}: overall {r['overall']['total']*100:.1f}% test {r['test']['total']*100:.1f}% "
              f"gates {r['gates_beaten']}/3 PASS={r['PASS']} without-top PASS={r_mg['PASS']} "
              f"survives={ok}", flush=True)
    n_survive = sum(1 for a in robust if a["survives"])
    results["robustness"][vid] = {"alternates": robust,
                                  "survives": f"{n_survive}/{len(robust)}",
                                  "fragile": n_survive < len(robust)}
    print(f"Robustness {vid}: {n_survive}/{len(robust)} alternates survive "
          f"({'FRAGILE' if n_survive < len(robust) else 'robust'}).", flush=True)

results["evaluation"] = {
    "method": "corrected (norm_curve: rescale only, no re-slicing). Old evaluate() re-applied "
              "slice_norm to the window-aligned blended curve, dropping the first 188 sessions "
              "(window start 2023-07-06 instead of 2022-10-03). Adopted from test #27.",
    "flat_H3_corrected": {"overall": rec0["overall"]["total"], "sharpe": rec0["overall"]["sharpe"],
                          "maxDD": rec0["overall"]["maxDD"], "tune": rec0["tune"]["total"],
                          "G1": rec0["gate_periods"]["G1 2022-10-03-2023-12-29"]["total"],
                          "test": rec0["test"]["total"]},
    "flat_H3_as_published": {"overall": rec0_old["overall"]["total"],
                             "sharpe": rec0_old["overall"]["sharpe"],
                             "maxDD": rec0_old["overall"]["maxDD"]},
    "without_MU_corrected": rec_m["overall"]["total"],
    "without_MU_as_published": rec_m_old["overall"]["total"],
    "unaffected": "pure-sleeve figures, all test-period figures, G2/G3, maxDD"}
results["benchmarks"] = {"SPY_overall": BENCH["overall"]["SPY"], "QQQ_overall": BENCH["overall"]["QQQ"],
                         "SPY_test": BENCH["test"]["SPY"], "QQQ_test": BENCH["test"]["QQQ"]}
results["vix"] = {"source": "data/vix_close.csv (^VIX index closes, verified vs fresh "
                             "yfinance ^VIX pull at 9 dates, exact match)",
                  "sessions_above_20": int((VIX > 20).sum()),
                  "sessions_above_30": int((VIX > 30).sum())}
json.dump(results, open(f"{OUT}/rotation_ema_vix_gate_results.json", "w"), indent=1, default=str)

print("\n=== SUMMARY ===", flush=True)
for vid in ("V1", "V2", "V3", "V4"):
    r = results[vid]
    print(f"{vid}: {r['verdict']} — overall {r['overall']['total']*100:.1f}% "
          f"(as-published {r['as_published_overall']*100:.1f}%) "
          f"Sharpe {r['overall']['sharpe']:.2f} maxDD {r['overall']['maxDD']*100:.1f}% "
          f"test {r['test']['total']*100:.1f}% gates {r['gates_beaten']}/3 "
          f"without-top PASS={r['without_top']['PASS']}", flush=True)
print("DONE.", flush=True)
