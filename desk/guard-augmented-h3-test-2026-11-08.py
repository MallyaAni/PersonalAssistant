#!/usr/bin/env python3
"""
Guard-augmented H3 backtest — catalyst guard on ENTRIES ONLY.
Paper only. No trades placed. Does NOT change the paper trade (flat H3
keeps running as defined); this is a backtest-only variant.

QUESTION (Ani, 2026-11-08): the catalyst guard (no new buy in the 5 trading
days before a major catalyst, or on the day of / day after it) is enforced
on the dashboard and in the alerts, but NOT inside the H3 paper trade's
reset rule. Does adding it to H3 improve H3?

PRE-REGISTERED SPEC (fixed before running; nothing below was changed after
seeing results):
- Selection FIXED: H2 grade system — entry at A/A+ only, exit anything
  below A at resets, reset every 20 sessions on the backtest anchor grid
  (2022-10-03), park SPY when flat. No-sentiment replication (A+ never
  fires). 56-name universe (54 tradeable), yfinance prices, EDGAR facts,
  window 2022-10-03-2026-11-06, $10k, 7.5 bps/side. Panels and evaluation
  reused verbatim by importing the sizing-rules script as a module.
- VARIANT G-H3: H3 exactly as tested (80% SPY / 20% H2 sleeve, single
  top-conviction A name, flat sizing) PLUS the catalyst guard on ENTRIES
  ONLY:
  - Guard window (same as the dashboard guard, confirmed by Ani): a buy
    is blocked if its date falls within [C - 5 trading days, C + 1 trading
    day] of a major catalyst date C.
  - At a reset, if the guard blocks entry, the sleeve stays parked in SPY
    until the next reset. The guard NEVER blocks an exit: a holding that
    grades below A is still sold at the reset.
  - MACRO catalysts (block ALL entries at that reset): FOMC decision
    dates, CPI release dates, Employment Situation (jobs) release dates,
    US federal elections. Calendar below, with sources.
  - OWN-EARNINGS catalysts (block THAT candidate only): each candidate
    name's own earnings date, from yfinance earnings dates. A candidate
    whose own earnings fall in the guard window is removed from the
    candidate list; the highest-conviction remaining A name is bought.
    If no A candidate remains, stay parked. (Earnings are name-specific:
    one name's earnings cannot freeze the whole system — there is an
    earnings release almost every week among 54 names. Fall-through buys
    of a lower-conviction A name are recorded and reported.)
  - If a name has no earnings dates on file, its earnings guard is
    skipped (counted and listed in the report).
- BASELINE: flat H3 (D0 / S1) reproduced exactly (+185.9% overall,
  Sharpe 1.57, maxDD -21.1%, test +73.3%) — the guard-off runner is
  asserted against S1 before any guarded number is reported.
- WALK-FORWARD: tune 2022-10-03-2024-12-31, test 2025-01-02-2026-11-06
  unseen. Pass only if it passes the gate on the test period AND overall.
  Sub-periods G1/G2/G3 as in prior tests.
- GATE (same as before): beat BOTH SPY (+111.2% overall, Sharpe 1.24,
  maxDD -18.8%) and QQQ (+145.6%, Sharpe 1.14, maxDD -22.8%) total return
  overall AND in at least 2 of 3 sub-periods, max drawdown no worse than
  SPY by more than 5pp, Sharpe at least as good as SPY. Test-period
  benchmarks computed separately.
- VERDICT RULE (fixed in advance): G-H3 qualifies as an improvement over
  flat H3 ONLY if it passes the gate AND survives single-trade
  sensitivity AND (beats flat H3 on overall return OR improves maxDD by
  at least 2pp without losing overall return vs flat H3). If it passes
  the gate but not the improvement bar: "passes, not an improvement".
  Either way it does NOT change the paper trade — that needs Ani's
  explicit go-ahead after this result.
- SINGLE-TRADE SENSITIVITY (splice method, as in the grading and sizing
  tests): the largest trade's holding window is replaced by parking in
  SPY; the method is VALIDATED by reproducing the known H3 without-MU
  figure (+114.6%, FAIL) on the unguarded baseline before it is applied
  to G-H3.
- BLOCKED-ENTRY HIT RATE: for each entry the guard blocked, the
  would-be trade is simulated from the grade panel (enter at the reset
  close, exit at the first later reset where the name grades below A, or
  hold to window end) and its net is reported — so the guard is judged
  on what it actually saved vs cost, not assumed to help.

CATALYST CALENDAR (point-in-time; actual release dates are used — a
release that never occurred has no catalyst date, e.g. Oct 2025 CPI and
the Nov 7 2025 jobs report, both cancelled by the 2025 federal shutdown;
delayed releases use their actual dates, which BLS announced in advance:
Sep 2025 CPI Oct 24, Nov 2025 jobs Dec 16, Jan 2026 jobs Feb 11, Jan
2026 CPI Feb 13. Sources: Federal Reserve FOMC meeting calendar;
BLS schedule of releases for the CPI and the Employment Situation,
verified 2026-11-08 via BLS pages and BLS-derived calendars.):
- FOMC decision dates: 2022 Jan 26, Mar 16, May 4, Jun 15, Jul 27,
  Sep 21, Nov 2, Dec 14; 2023 Feb 1, Mar 22, May 3, Jun 14, Jul 26,
  Sep 20, Nov 1, Dec 13; 2024 Jan 31, Mar 20, May 1, Jun 12, Jul 31,
  Sep 18, Nov 7, Dec 18; 2025 Jan 29, Mar 19, May 7, Jun 18, Jul 30,
  Sep 17, Oct 29, Dec 10; 2026 Jan 28, Mar 18, Apr 29, Jun 17, Jul 29,
  Sep 16, Oct 28, Dec 9.
- CPI: 2022 Jan 12, Feb 10, Mar 10, Apr 12, May 11, Jun 10, Jul 13,
  Aug 10, Sep 13, Oct 13, Nov 10, Dec 13; 2023 Jan 12, Feb 14, Mar 14,
  Apr 12, May 10, Jun 13, Jul 12, Aug 10, Sep 13, Oct 12, Nov 14,
  Dec 12; 2024 Jan 11, Feb 13, Mar 12, Apr 10, May 15, Jun 12, Jul 11,
  Aug 14, Sep 11, Oct 10, Nov 13, Dec 11; 2025 Jan 15, Feb 12, Mar 12,
  Apr 10, May 13, Jun 11, Jul 15, Aug 12, Sep 11, Oct 24, Dec 18;
  2026 Jan 13, Feb 13, Mar 11, Apr 10, May 12, Jun 10, Jul 14, Aug 12,
  Sep 11, Oct 14, Nov 10.
- Jobs (Employment Situation): 2022 Jan 7, Feb 4, Mar 4, Apr 1, May 6,
  Jun 3, Jul 8, Aug 5, Sep 2, Oct 7, Nov 4, Dec 2; 2023 Jan 6, Feb 3,
  Mar 10, Apr 7, May 5, Jun 2, Jul 7, Aug 4, Sep 1, Oct 6, Nov 3,
  Dec 8; 2024 Jan 5, Feb 2, Mar 8, Apr 5, May 3, Jun 7, Jul 5, Aug 2,
  Sep 6, Oct 4, Nov 1, Dec 6; 2025 Jan 10, Feb 7, Mar 7, Apr 4, May 2,
  Jun 6, Jul 3, Aug 1, Sep 5, Oct 3, Dec 16; 2026 Jan 9, Feb 11, Mar 6,
  Apr 3 (Good Friday, market closed — maps to next session Apr 6),
  May 8, Jun 5, Jul 2, Aug 7, Sep 4, Oct 2, Nov 6.
- Elections: Nov 8 2022 (midterms), Nov 5 2024 (general), Nov 3 2026
  (midterms).
- Earnings: per-name dates from yfinance (data/earnings_dates.json),
  fetched 2026-11-08. Dates are historical facts; a company's earnings
  date is normally announced 2-4 weeks ahead, so the actual date is the
  standard point-in-time approximation for the guard. Earnings reported
  after close vs before open is not distinguished in the source; the
  guard window is computed from the date (next session on/after it),
  a stated one-session approximation.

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

print("=== guard-augmented H3 engine ===", flush=True)

# ---------------- catalyst calendar ----------------
FOMC = ["2022-01-26","2022-03-16","2022-05-04","2022-06-15","2022-07-27","2022-09-21","2022-11-02","2022-12-14",
        "2023-02-01","2023-03-22","2023-05-03","2023-06-14","2023-07-26","2023-09-20","2023-11-01","2023-12-13",
        "2024-01-31","2024-03-20","2024-05-01","2024-06-12","2024-07-31","2024-09-18","2024-11-07","2024-12-18",
        "2025-01-29","2025-03-19","2025-05-07","2025-06-18","2025-07-30","2025-09-17","2025-10-29","2025-12-10",
        "2026-01-28","2026-03-18","2026-04-29","2026-06-17","2026-07-29","2026-09-16","2026-10-28","2026-12-09"]
CPI = ["2022-01-12","2022-02-10","2022-03-10","2022-04-12","2022-05-11","2022-06-10","2022-07-13","2022-08-10","2022-09-13","2022-10-13","2022-11-10","2022-12-13",
       "2023-01-12","2023-02-14","2023-03-14","2023-04-12","2023-05-10","2023-06-13","2023-07-12","2023-08-10","2023-09-13","2023-10-12","2023-11-14","2023-12-12",
       "2024-01-11","2024-02-13","2024-03-12","2024-04-10","2024-05-15","2024-06-12","2024-07-11","2024-08-14","2024-09-11","2024-10-10","2024-11-13","2024-12-11",
       "2025-01-15","2025-02-12","2025-03-12","2025-04-10","2025-05-13","2025-06-11","2025-07-15","2025-08-12","2025-09-11","2025-10-24","2025-12-18",
       "2026-01-13","2026-02-13","2026-03-11","2026-04-10","2026-05-12","2026-06-10","2026-07-14","2026-08-12","2026-09-11","2026-10-14","2026-11-10"]
JOBS = ["2022-01-07","2022-02-04","2022-03-04","2022-04-01","2022-05-06","2022-06-03","2022-07-08","2022-08-05","2022-09-02","2022-10-07","2022-11-04","2022-12-02",
        "2023-01-06","2023-02-03","2023-03-10","2023-04-07","2023-05-05","2023-06-02","2023-07-07","2023-08-04","2023-09-01","2023-10-06","2023-11-03","2023-12-08",
        "2024-01-05","2024-02-02","2024-03-08","2024-04-05","2024-05-03","2024-06-07","2024-07-05","2024-08-02","2024-09-06","2024-10-04","2024-11-01","2024-12-06",
        "2025-01-10","2025-02-07","2025-03-07","2025-04-04","2025-05-02","2025-06-06","2025-07-03","2025-08-01","2025-09-05","2025-10-03","2025-12-16",
        "2026-01-09","2026-02-11","2026-03-06","2026-04-03","2026-05-08","2026-06-05","2026-07-02","2026-08-07","2026-09-04","2026-10-02","2026-11-06"]
ELECTIONS = ["2022-11-08","2024-11-05","2026-11-03"]
MACRO = ([(d, "FOMC") for d in FOMC] + [(d, "CPI") for d in CPI] +
         [(d, "Jobs") for d in JOBS] + [(d, "Election") for d in ELECTIONS])

def sess_idx(date_str):
    """Session index of the first trading session on/after the date.
    Returns T if the date is beyond the window (guard windows are then
    clamped into the window by the caller)."""
    return int(cal.searchsorted(pd.Timestamp(date_str)))

def guard_window(c_idx):
    """Session indices blocked by a catalyst at session c_idx:
    [c-5, c+1] in trading days, clamped to the window."""
    return range(max(0, c_idx - 5), min(T, c_idx + 2))

macro_blocked = {}   # session idx -> [catalyst labels]
for d, kind in MACRO:
    c = sess_idx(d)
    for i in guard_window(c):
        macro_blocked.setdefault(i, []).append(f"{kind} {d}")
print(f"macro catalysts: {len(MACRO)} (FOMC {len(FOMC)}, CPI {len(CPI)}, "
      f"Jobs {len(JOBS)}, Elections {len(ELECTIONS)}); "
      f"macro-blocked sessions: {len(macro_blocked)} of {T}", flush=True)

# ---------------- earnings dates ----------------
earn_raw = json.load(open(f"{OUT}/data/earnings_dates.json"))
earn_blocked = {}    # ticker -> set of session indices
earn_missing = []
earn_counts = {}
for t in UNIVERSE:
    rec = earn_raw.get(t, {})
    dates = rec.get("dates") or []
    earn_counts[t] = len(dates)
    if not dates:
        earn_missing.append(t)
        earn_blocked[t] = set()
        continue
    s = set()
    for d in dates:
        e = sess_idx(d)
        for i in guard_window(e):
            s.add(i)
    earn_blocked[t] = s
print(f"earnings dates: {sum(earn_counts.values())} total across {len(UNIVERSE)} names; "
      f"no earnings dates for {len(earn_missing)}: {earn_missing}", flush=True)

# ---------------- guard-aware sleeve (flat sizing, run_grade verbatim + guard) ----------------
def run_guard_sleeve(guard_on=True, cost=COST):
    """Single position, flat sizing. Line-for-line copy of run_grade with
    the guard applied to ENTRIES ONLY at resets:
    - macro-blocked reset: no entry (recorded).
    - otherwise: candidates whose own earnings fall in the guard window
      are removed; the highest-conviction remaining A name is bought.
      If that is not the top candidate, the fall-through is recorded.
    - exits are NEVER blocked.
    Returns a run_grade-style dict plus 'blocked' and 'fall_throughs'."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0
    blocked = []; fall_throughs = []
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
                    exit_val = value * (1 - cost)
                    trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                                   "in_px": entry_px, "out_px": float(ADJ[i, uix[holding]]),
                                   "net": exit_val / entry_val - 1, "hold_days": i - entry_idx,
                                   "entry_grade": None})
                    value = exit_val; holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None
            if holding is None:
                cands = [(float(C2[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(G2[i, j]) >= ORD["A"]]
                cands.sort(reverse=True)
                cands_eff = cands
                if guard_on and cands:
                    if i in macro_blocked:
                        blocked.append({"date": str(dt.date()), "top_ticker": cands[0][1],
                                        "top_conviction": cands[0][0],
                                        "reason": "macro",
                                        "catalysts": sorted(set(macro_blocked[i])),
                                        "n_a_candidates": len(cands)})
                        cands_eff = []
                    else:
                        kept = [(cv, t) for cv, t in cands if i not in earn_blocked.get(t, set())]
                        dropped = [(cv, t) for cv, t in cands if i in earn_blocked.get(t, set())]
                        dropped_set = {t for _, t in dropped}
                        if dropped and not kept:
                            # every A candidate is earnings-blocked: top
                            # candidate is cands[0] (dropped[0] == cands[0])
                            b = cands[0]
                            ed = [d for d in earn_raw.get(b[1], {}).get("dates", [])
                                  if i in guard_window(sess_idx(d))]
                            blocked.append({"date": str(dt.date()), "top_ticker": b[1],
                                            "top_conviction": b[0], "reason": "earnings",
                                            "earnings_date": ed, "n_a_candidates": len(cands)})
                        elif dropped and kept and cands[0][1] in dropped_set:
                            # TRUE fall-through only: the TOP candidate itself
                            # is earnings-blocked and a lower-conviction A
                            # name is entered instead. (A dropped candidate
                            # ranked below the entered name is not a
                            # fall-through — the top pick was unaffected.)
                            fall_throughs.append({"date": str(dt.date()),
                                                 "blocked_top": cands[0][1],
                                                 "blocked_top_conviction": cands[0][0],
                                                 "entered": kept[0][1],
                                                 "entered_conviction": kept[0][0]})
                        cands_eff = kept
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
            "blocked": blocked, "fall_throughs": fall_throughs}

def would_be_trade(ticker, reset_idx):
    """Counterfactual for a blocked entry: enter at the reset close, exit
    at the first later reset where the name grades below A, else hold to
    window end. Returns (outcome, exit_date_or_None, hold_days). Net uses
    the trade-log convention (1-cost)^2 on a closed trade; open trades
    report unrealised return without cost (stated as such)."""
    j = uix[ticker]
    entry_px = float(ADJ[reset_idx, j])
    exit_idx = None
    for i in sorted(RESETS):
        if i > reset_idx and int(G2[i, j]) < ORD["A"]:
            exit_idx = i
            break
    if exit_idx is not None:
        out_px = float(ADJ[exit_idx, j])
        net = (out_px / entry_px) * (1 - COST) ** 2 - 1
        return net, str(cal[exit_idx].date()), exit_idx - reset_idx
    unrl = float(ADJ[-1, j]) / entry_px - 1
    return unrl, None, (T - 1) - reset_idx

def _eval(vid, label, sleeve_res):
    bv, bd = blend_curve(sleeve_res["values"])
    rec, _, _ = evaluate(vid, label, bv, bd,
                         {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                          "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec["trades_summary"] = summarise_trades(sleeve_res["trades"])
    rec["open_position"] = sleeve_res["open"]
    return rec, bv, bd

# ---------------- baseline validation: guard OFF must reproduce S1 exactly ----------------
print("\n=== Baseline validation: guard OFF must reproduce flat H3 (S1) ===", flush=True)
sleeve_off = run_guard_sleeve(guard_on=False)
_s1 = sz.results["S1"]
bv_off, bd_off = blend_curve(sleeve_off["values"])
rec_off, _, _ = evaluate("BASE", "Guard OFF control", bv_off, bd_off,
                         {"trades": sleeve_off["trades"], "in_days": sleeve_off["in_days"],
                          "park_days": sleeve_off["park_days"], "open": sleeve_off["open"]})
print(f"guard-OFF: overall {rec_off['overall']['total']*100:.1f}% Sharpe {rec_off['overall']['sharpe']:.2f} "
      f"maxDD {rec_off['overall']['maxDD']*100:.1f}% test {rec_off['test']['total']*100:.1f}% "
      f"trades {rec_off['trades']} open {rec_off['open_position']}", flush=True)
assert abs(rec_off["overall"]["total"] - _s1["overall"]["total"]) < 0.01, "guard-OFF total != S1"
assert abs(rec_off["overall"]["maxDD"] - _s1["overall"]["maxDD"]) < 0.01, "guard-OFF maxDD != S1"
assert abs(rec_off["overall"]["sharpe"] - _s1["overall"]["sharpe"]) < 0.05, "guard-OFF Sharpe != S1"
assert [(t["ticker"], t["in"]) for t in sleeve_off["trades"]] == \
       [(t["ticker"], t["in"]) for t in sz.sleeves["S1"]["trades"]], "guard-OFF trade list != S1"
print("Guard-OFF runner reproduces H3 exactly (engine validated).", flush=True)

# Validate the splice sensitivity method on the baseline: without the
# largest trade it must reproduce the known H3 figure (+114.6%, FAIL).
top_off = sz.largest_trade(sleeve_off)
mod_off = sz.sleeve_without_trade(sleeve_off["values"], top_off)
bv_m, bd_m = blend_curve(mod_off)
rec_m, _, _ = evaluate("BASE_noTop", "Guard OFF without largest trade", bv_m, bd_m,
                       {"trades": sleeve_off["trades"], "in_days": sleeve_off["in_days"],
                        "park_days": sleeve_off["park_days"], "open": sleeve_off["open"]})
print(f"splice validation: without {top_off['ticker']} {top_off['in']} ({top_off['ret']*100:+.1f}%): "
      f"overall {rec_m['overall']['total']*100:.1f}% PASS={rec_m['PASS']}", flush=True)
assert abs(rec_m["overall"]["total"] - 1.146) < 0.015, \
    f"splice method does not reproduce H3 without-MU +114.6%: {rec_m['overall']['total']:.4f}"
assert rec_m["PASS"] is False
print("Splice sensitivity method validated (+114.6%, FAIL).", flush=True)

# ---------------- G-H3: guard ON ----------------
print("\n=== G-H3: guard ON (entries only) ===", flush=True)
sleeve_g = run_guard_sleeve(guard_on=True)
rec_g, bv_g, bd_g = _eval("G-H3", "Guard-augmented H3: 80% SPY / 20% H2 sleeve, catalyst guard on entries only",
                          sleeve_g)
# friction drag (mirror prior tests)
sleeve_gf = run_guard_sleeve(guard_on=True, cost=0.0)
bv_gf, bd_gf = blend_curve(sleeve_gf["values"])
rec_gf, _, _ = evaluate("G-H3f", "G-H3 frictionless", bv_gf, bd_gf,
                        {"trades": sleeve_gf["trades"], "in_days": sleeve_gf["in_days"],
                         "park_days": sleeve_gf["park_days"], "open": sleeve_gf["open"]})
rec_g["friction_drag_pp"] = (rec_gf["overall"]["total"] - rec_g["overall"]["total"]) * 100
print(f"G-H3: overall {rec_g['overall']['total']*100:.1f}% Sharpe {rec_g['overall']['sharpe']:.2f} "
      f"maxDD {rec_g['overall']['maxDD']*100:.1f}% gates {rec_g['gates_beaten']}/3 "
      f"test {rec_g['test']['total']*100:.1f}% trades {rec_g['trades']} "
      f"open {rec_g['open_position']} blocked {len(sleeve_g['blocked'])} "
      f"fall-throughs {len(sleeve_g['fall_throughs'])} PASS={rec_g['PASS']}", flush=True)
n_resets = len(RESETS)
n_resets_macro = sum(1 for i in RESETS if i in macro_blocked)
print(f"resets: {n_resets} total; {n_resets_macro} fall in a macro guard window "
      f"(entry would be blocked if flat with a candidate)", flush=True)

# ---------------- blocked entries: would-be outcomes ----------------
print("\n=== Blocked entries and their would-be outcomes ===", flush=True)
blocked_outcomes = []
for b in sleeve_g["blocked"]:
    ridx = int(cal.get_loc(b["date"]))
    net, out_date, hold = would_be_trade(b["top_ticker"], ridx)
    b2 = dict(b)
    b2["would_be_net"] = net
    b2["would_be_out"] = out_date
    b2["would_be_hold_days"] = hold
    b2["would_be_win"] = bool(net > 0)
    blocked_outcomes.append(b2)
    print(f"  blocked {b['date']}: {b['top_ticker']} (conv {b['top_conviction']:.2f}) "
          f"[{b['reason']}] would-be {net*100:+.1f}% "
          f"({'WIN' if net > 0 else 'LOSS'}, exit {out_date or 'open'})", flush=True)
n_blocked = len(blocked_outcomes)
n_saved = sum(1 for b in blocked_outcomes if not b["would_be_win"])
n_cost = sum(1 for b in blocked_outcomes if b["would_be_win"])
print(f"guard blocked {n_blocked} entries: {n_saved} would have LOST (saved), "
      f"{n_cost} would have WON (cost).", flush=True)
for f in sleeve_g["fall_throughs"]:
    print(f"  fall-through {f['date']}: top {f['blocked_top']} (conv {f['blocked_top_conviction']:.2f}) "
          f"earnings-blocked -> entered {f['entered']} (conv {f['entered_conviction']:.2f})", flush=True)

# ---------------- single-trade sensitivity for G-H3 ----------------
print("\n=== Single-trade sensitivity (G-H3, splice method) ===", flush=True)
top_g = sz.largest_trade(sleeve_g)
mod_g = sz.sleeve_without_trade(sleeve_g["values"], top_g)
bv_mg, bd_mg = blend_curve(mod_g)
rec_mg, _, _ = evaluate("G-H3_noTop", "G-H3 without largest trade", bv_mg, bd_mg,
                        {"trades": sleeve_g["trades"], "in_days": sleeve_g["in_days"],
                         "park_days": sleeve_g["park_days"], "open": sleeve_g["open"]})
share = None
if rec_g["overall"]["total"] > 0:
    share = (rec_g["overall"]["total"] - rec_mg["overall"]["total"]) / rec_g["overall"]["total"]
print(f"G-H3 largest trade {top_g['ticker']} {top_g['in']}..{top_g['out'] or 'open'} {top_g['ret']*100:+.1f}% "
      f"-> without it overall {rec_mg['overall']['total']*100:.1f}% "
      f"(was {rec_g['overall']['total']*100:.1f}%, share {share*100 if share is not None else float('nan'):.1f}%) "
      f"test {rec_mg['test']['total']*100:.1f}% PASS={rec_mg['PASS']}", flush=True)

# ---------------- verdict ----------------
flat_total = _s1["overall"]["total"]
flat_mdd = _s1["overall"]["maxDD"]
g_total = rec_g["overall"]["total"]
g_mdd = rec_g["overall"]["maxDD"]
beats_flat = g_total > flat_total
dd_better_pp = (g_mdd - flat_mdd) * 100
improvement = rec_g["PASS"] and rec_mg["PASS"] and (beats_flat or (dd_better_pp >= 2.0 and g_total >= flat_total))
if improvement:
    verdict = "QUALIFIES as an improvement over flat H3"
elif rec_g["PASS"]:
    verdict = "PASSES the gate but is NOT an improvement over flat H3"
else:
    verdict = "FAILS the gate"
print(f"\nVERDICT: G-H3 {verdict} "
      f"(overall {g_total*100:.1f}% vs flat {flat_total*100:.1f}%; "
      f"maxDD {g_mdd*100:.1f}% vs flat {flat_mdd*100:.1f}% (+{dd_better_pp:.1f}pp); "
      f"gate PASS={rec_g['PASS']}, without-top-trade PASS={rec_mg['PASS']})", flush=True)

results = {
    "G-H3": rec_g,
    "baseline_flat_H3_S1": {"overall_total": _s1["overall"]["total"], "overall_sharpe": _s1["overall"]["sharpe"],
                            "overall_maxDD": _s1["overall"]["maxDD"], "test_total": _s1["test"]["total"]},
    "blocked_entries": blocked_outcomes,
    "fall_throughs": sleeve_g["fall_throughs"],
    "guard_hit_rate": {"blocked": n_blocked, "would_have_lost_saved": n_saved,
                       "would_have_won_cost": n_cost},
    "resets": {"total": n_resets, "in_macro_guard_window": n_resets_macro},
    "single_trade": {"largest_trade": top_g,
                     "without_overall_total": rec_mg["overall"]["total"],
                     "without_test_total": rec_mg["test"]["total"],
                     "without_PASS": rec_mg["PASS"],
                     "largest_trade_share_of_total": share},
    "verdict": verdict,
    "improvement": bool(improvement),
    "benchmarks": {"SPY_overall": BENCH["overall"]["SPY"], "QQQ_overall": BENCH["overall"]["QQQ"],
                   "SPY_test": BENCH["test"]["SPY"], "QQQ_test": BENCH["test"]["QQQ"]},
    "calendar": {"macro_events": len(MACRO), "fomc": len(FOMC), "cpi": len(CPI),
                 "jobs": len(JOBS), "elections": len(ELECTIONS),
                 "macro_blocked_sessions": len(macro_blocked),
                 "earnings_dates_total": sum(earn_counts.values()),
                 "earnings_missing_tickers": earn_missing},
}
json.dump(results, open(f"{OUT}/guard_augmented_h3_results.json", "w"), indent=1, default=str)

with open(f"{OUT}/trades_guard_GH3.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net",
                                      "hold_days", "entry_grade"])
    w.writeheader()
    for tr in sleeve_g["trades"]:
        w.writerow({k: tr.get(k) for k in ["ticker", "in", "out", "in_px", "out_px", "net",
                                           "hold_days", "entry_grade"]})
with open(f"{OUT}/blocked_entries_GH3.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["date", "top_ticker", "top_conviction", "reason",
                                      "catalysts", "earnings_date", "n_a_candidates",
                                      "would_be_net", "would_be_out", "would_be_hold_days",
                                      "would_be_win"])
    w.writeheader()
    for b in blocked_outcomes:
        w.writerow({"date": b["date"], "top_ticker": b["top_ticker"],
                    "top_conviction": b["top_conviction"], "reason": b["reason"],
                    "catalysts": "; ".join(b.get("catalysts", [])),
                    "earnings_date": "; ".join(b.get("earnings_date", [])),
                    "n_a_candidates": b["n_a_candidates"],
                    "would_be_net": b["would_be_net"], "would_be_out": b["would_be_out"],
                    "would_be_hold_days": b["would_be_hold_days"],
                    "would_be_win": b["would_be_win"]})
print("\nDONE. Verdict:", verdict, flush=True)
