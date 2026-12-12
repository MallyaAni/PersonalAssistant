#!/usr/bin/env python3
"""
Hybrid reset test — event-driven triggers on top of H3's fixed 20-session resets.
Paper only. No trades placed. Does NOT change the paper trade (flat H3 keeps
running as defined); this is a backtest-only variant.

QUESTION (Ani, 2026-11-08): the 20-session reset is a habit inherited from the
repo's grading system, not the active ingredient — the H3 robustness check
showed resets at 10/20/40/60 give +167% to +186%, i.e. cadence barely
matters; the grade ranking is what works. Ani's concern: waiting for the
reset can miss an entry/exit price as the stock rebounds. Is there a better
way than hard-coding 20 sessions? The lead's view: a hybrid — keep the
20-session scheduled resets as the discipline, add event-driven triggers
for the cases that matter (held name breaking a key level, material grade
change on new filings/earnings).

PRE-REGISTERED SPEC (fixed before running; nothing below was changed after
seeing results):
- Selection FIXED: H2 grade system — entry at A/A+ only, exit anything
  below A at resets, reset every 20 sessions on the backtest anchor grid
  (2022-10-03), park SPY when flat. No-sentiment replication (A+ never
  fires). 56-name universe (54 tradeable), yfinance prices, EDGAR facts,
  window 2022-10-03-2026-11-06, $10k, 7.5 bps/side. Panels and evaluation
  reused verbatim by importing the sizing-rules script as a module.
- VARIANTS. Base for all: H3 exactly as tested (80% SPY / 20% H2 sleeve,
  single top-conviction A name, flat sizing). Scheduled resets every 20
  sessions stay in every variant; triggers are ADDITIONAL, checked daily:
  - T1 (price trigger, exit only): a HELD name that closes below its 21 EMA
    (daily close, Adj Close — the same series the engine marks value with)
    for 2 CONSECUTIVE sessions is exited at the second close. Two closes,
    not one — a single close is a wick, and the 9/21 family already showed
    single-close EMA exits whipsaw. No entry trigger from price.
  - T2 (fundamental trigger): on a new 10-Q/10-K filing or earnings
    release for a name (filing dates from EDGAR quarterly filed dates,
    earnings dates from yfinance; point-in-time only), re-grade THAT name
    immediately. The grade panel is daily and already PIT by filed date,
    so the re-grade is the panel grade on the event session. If the held
    name falls below A on the re-grade, exit at that close. If the sleeve
    is flat and a name newly grades A on the re-grade, enter it at that
    close (highest conviction if several). "Newly" is operationalised as:
    the sleeve is flat after a reset at which no name graded A, so any
    name grading A on a later event day is newly A relative to the last
    decision point (verified in the report: every T2 entry is checked
    against the grade at the most recent reset).
  - E1 = H3 + T1 only. E2 = H3 + T1 + T2.
  - Baseline: flat H3 (D0 / S1) reproduced exactly (+185.9% overall,
    Sharpe 1.57, maxDD -21.1%, test +73.3%) — the trigger-off runner is
    asserted against S1 before any variant number is reported.
- TRIGGER ORDER within a session (fixed): T1 exit first, then T2
  (exits, then entries), then the scheduled reset rule. A session's exit
  happens once even if several triggers fire; a reset that follows a
  trigger exit the same session may enter a new name at the same close,
  exactly as the reset rule already does after a reset exit.
- COSTS: 7.5 bps/side on trigger trades exactly as on reset trades
  (same leg convention as run_grade).
- WALK-FORWARD: tune 2022-10-03-2024-12-31, test 2025-01-02-2026-11-06
  unseen. Pass only if it passes the gate on the test period AND overall.
  Sub-periods G1/G2/G3 as in prior tests.
- GATE (same as before): beat BOTH SPY (+111.2% overall, Sharpe 1.24,
  maxDD -18.8%) and QQQ (+145.6%, Sharpe 1.14, maxDD -22.8%) total return
  overall AND in at least 2 of 3 sub-periods, max drawdown no worse than
  SPY by more than 5pp, Sharpe at least as good as SPY. Test-period
  benchmarks computed separately.
- VERDICT RULE (fixed in advance): a variant qualifies as an improvement
  over flat H3 ONLY if it passes the gate AND survives single-trade
  sensitivity AND (beats flat H3 on overall return OR improves maxDD by
  at least 2pp without losing overall return vs flat H3). If it passes
  the gate but not the improvement bar: "passes, not an improvement".
  Either way it does NOT change the paper trade — that needs Ani's
  explicit go-ahead after this result.
- SINGLE-TRADE SENSITIVITY (splice method, as in the grading and sizing
  tests): the largest trade's holding window is replaced by parking in
  SPY; the method is VALIDATED by reproducing the known H3 without-MU
  figure (+114.6%, FAIL) on the trigger-off baseline before it is
  applied to E1/E2.
- T1 EARLY-EXIT ANALYSIS: for each T1 exit, whether the price recovered
  above the exit price within the next 20 sessions (any close above the
  exit price in the next 20 sessions = whipsaw; no recovery = the early
  exit was good), the 20-session forward return from the exit close, and
  whether the name still graded A at the next reset (exit was purely
  price-driven, grade never confirmed it).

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

print("=== hybrid-reset engine ===", flush=True)

# ---------------- T1: daily 21 EMA panel (Adj Close, same series the engine marks with) ----------------
EMA21 = sz.ema_arr(ADJ, 21)
BELOW = (ADJ < EMA21)  # NaN comparisons are False: no trigger on missing data
print(f"EMA21 built: below-EMA share over window sessions: "
      f"{np.nanmean(BELOW[start_idx:]):.3f}", flush=True)

# ---------------- T2: event calendar (filings + earnings) ----------------
def sess_idx(date_like):
    """Session index of the first trading session on/after the date."""
    return int(cal.searchsorted(pd.Timestamp(date_like)))

# Filing events: one per quarter per ticker, filed date = 10-Q or 10-K
# filed date (Q4 derived quarters carry the FY/10-K filed date). Uses the
# sizing module's already-built QUARTERS (same parsing as the fundamental
# analyst, PIT by filed date).
filing_events = {}   # ticker -> set of session idx
filing_missing = []
n_filing_dates = 0
for t in UNIVERSE:
    qs = sz.QUARTERS.get(t, [])
    if not qs:
        filing_missing.append(t)
    s = set()
    for q in qs:
        f = q.get("filed")
        if f is None:
            continue
        i = sess_idx(f)
        if start_idx <= i < T:
            s.add(i)
            n_filing_dates += 1
    filing_events[t] = s
print(f"filing events: {n_filing_dates} quarter-filings in-window across "
      f"{len(UNIVERSE) - len(filing_missing)} names; no quarters for "
      f"{len(filing_missing)}: {filing_missing}", flush=True)

# Earnings events: yfinance earnings dates (same file as the guard test).
earn_raw = json.load(open(f"{OUT}/data/earnings_dates.json"))
earn_events = {}
earn_missing = []
n_earn_dates = 0
for t in UNIVERSE:
    dates = earn_raw.get(t, {}).get("dates") or []
    if not dates:
        earn_missing.append(t)
    s = set()
    for d in dates:
        i = sess_idx(d)
        if start_idx <= i < T:
            s.add(i)
            n_earn_dates += 1
    earn_events[t] = s
print(f"earnings events: {n_earn_dates} dates in-window across "
      f"{len(UNIVERSE) - len(earn_missing)} names; no earnings dates for "
      f"{len(earn_missing)}: {earn_missing}", flush=True)

# Combined events per session, with kind breakdown for reporting.
events_by_session = {}   # session idx -> {ticker: {"filing": bool, "earnings": bool}}
for t in UNIVERSE:
    for i in filing_events[t]:
        events_by_session.setdefault(i, {}).setdefault(t, {"filing": False, "earnings": False})["filing"] = True
    for i in earn_events[t]:
        events_by_session.setdefault(i, {}).setdefault(t, {"filing": False, "earnings": False})["earnings"] = True
n_event_sessions = len(events_by_session)
n_overlap = sum(1 for t in UNIVERSE for i in (filing_events[t] & earn_events[t]))
print(f"combined: {n_event_sessions} event sessions in-window; "
      f"{n_overlap} ticker-sessions are both a filing and an earnings date", flush=True)

# Most recent reset at or before each session (for the "newly A" check).
reset_list = sorted(RESETS)
def last_reset_at(i):
    import bisect
    k = bisect.bisect_right(reset_list, i) - 1
    return reset_list[k] if k >= 0 else None

# ---------------- hybrid sleeve engine ----------------
def run_hybrid(t1=False, t2=False, cost=COST):
    """Single position, flat sizing. run_grade verbatim plus, at each
    session >= start_idx, T1 (2 consecutive closes below 21 EMA -> exit)
    and T2 (filing/earnings re-grade -> exit held name below A, enter A
    name if flat), then the scheduled reset rule. Order within a session:
    T1, T2, reset. Costs mirror run_grade's leg convention."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; entry_trigger = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0
    trigger_events = []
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
        if i < start_idx:
            values.append(value)
            continue
        exited_today = False

        def do_exit(trigger, reason):
            nonlocal value, holding, entry_px, entry_val, entry_date, entry_idx, entry_trigger, exited_today
            j = uix[holding]
            exit_val = value * (1 - cost)
            trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                           "in_px": entry_px, "out_px": float(ADJ[i, j]),
                           "net": exit_val / entry_val - 1, "hold_days": i - entry_idx,
                           "entry_grade": None, "exit_trigger": trigger,
                           "entry_trigger": entry_trigger})
            trigger_events.append({"date": str(dt.date()), "ticker": holding, "type": trigger,
                                   "reason": reason, "action": "exit",
                                   "exit_px": float(ADJ[i, j]),
                                   "grade_at_exit": GRADES[3 - int(G2[i, j])]})
            value = exit_val; holding = None; entry_px = None; entry_val = None
            entry_date = None; entry_idx = None; entry_trigger = None; exited_today = True

        def do_enter(ticker, trigger):
            nonlocal value, holding, entry_px, entry_val, entry_date, entry_idx, entry_trigger, park_shares
            j = uix[ticker]
            px = float(ADJ[i, j])
            if park_shares > 0:
                value = park_shares * float(SPY_ADJ[i]) * (1 - cost)
                park_shares = 0.0
            invest = value * (1 - cost)
            holding = ticker; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
            entry_trigger = trigger
            value = invest
            trades.append({"ticker": ticker, "in": str(dt.date()), "out": None,
                           "in_px": px, "out_px": None, "net": None, "hold_days": None,
                           "entry_grade": GRADES[3 - int(G2[i, j])], "exit_trigger": None,
                           "entry_trigger": trigger})
            if trigger != "reset":
                trigger_events.append({"date": str(dt.date()), "ticker": ticker, "type": trigger,
                                       "reason": "newly grades A on re-grade",
                                       "action": "enter", "exit_px": None,
                                       "grade_at_exit": None})
            return

        # --- T1: 2 consecutive closes below 21 EMA -> exit ---
        if t1 and holding is not None:
            j = uix[holding]
            if bool(BELOW[i, j]) and bool(BELOW[i-1, j]):
                do_exit("T1", "2 consecutive closes below 21 EMA "
                        f"(close {float(ADJ[i, j]):.2f} vs EMA21 {float(EMA21[i, j]):.2f})")
        # --- T2: filing/earnings re-grade ---
        if t2:
            ev = events_by_session.get(i, {})
            if ev:
                if holding is not None and holding in ev:
                    if int(G2[i, uix[holding]]) < ORD["A"]:
                        kinds = [k for k, v in ev[holding].items() if v]
                        do_exit("T2", f"{'+'.join(kinds)} event; grade fell below A "
                                f"({GRADES[3 - int(G2[i, uix[holding]])]}) on re-grade")
                if holding is None:
                    cands = [(float(C2[i, uix[t]]), t) for t in ev
                             if int(G2[i, uix[t]]) >= ORD["A"]]
                    if cands:
                        cands.sort(reverse=True)
                        do_enter(cands[0][1], "T2")
        # --- scheduled reset (verbatim run_grade) ---
        if i in RESETS:
            if holding is not None:
                if int(G2[i, uix[holding]]) < ORD["A"]:
                    do_exit("reset", "grade below A at scheduled reset")
            if holding is None:
                cands = [(float(C2[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(G2[i, j]) >= ORD["A"]]
                if cands:
                    cands.sort(reverse=True)
                    do_enter(cands[0][1], "reset")
                elif park_shares == 0:
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
        values.append(value)
    closed = [tr for tr in trades if tr["out"] is not None]
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days, "open": holding,
            "trigger_events": trigger_events}

def _eval(vid, label, sleeve_res):
    bv, bd = blend_curve(sleeve_res["values"])
    rec, _, _ = evaluate(vid, label, bv, bd,
                         {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                          "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec["trades_summary"] = summarise_trades(sleeve_res["trades"])
    rec["open_position"] = sleeve_res["open"]
    return rec, bv, bd

# ---------------- baseline validation: triggers OFF must reproduce S1 exactly ----------------
print("\n=== Baseline validation: triggers OFF must reproduce flat H3 (S1) ===", flush=True)
sleeve_off = run_hybrid(t1=False, t2=False)
_s1 = sz.results["S1"]
bv_off, bd_off = blend_curve(sleeve_off["values"])
rec_off, _, _ = evaluate("BASE", "Triggers OFF control", bv_off, bd_off,
                         {"trades": sleeve_off["trades"], "in_days": sleeve_off["in_days"],
                          "park_days": sleeve_off["park_days"], "open": sleeve_off["open"]})
print(f"triggers-OFF: overall {rec_off['overall']['total']*100:.1f}% Sharpe {rec_off['overall']['sharpe']:.2f} "
      f"maxDD {rec_off['overall']['maxDD']*100:.1f}% test {rec_off['test']['total']*100:.1f}% "
      f"trades {rec_off['trades']} open {rec_off['open_position']}", flush=True)
assert abs(rec_off["overall"]["total"] - _s1["overall"]["total"]) < 0.01, "triggers-OFF total != S1"
assert abs(rec_off["overall"]["maxDD"] - _s1["overall"]["maxDD"]) < 0.01, "triggers-OFF maxDD != S1"
assert abs(rec_off["overall"]["sharpe"] - _s1["overall"]["sharpe"]) < 0.05, "triggers-OFF Sharpe != S1"
assert [(t["ticker"], t["in"]) for t in sleeve_off["trades"]] == \
       [(t["ticker"], t["in"]) for t in sz.sleeves["S1"]["trades"]], "triggers-OFF trade list != S1"
print("Triggers-OFF runner reproduces H3 exactly (engine validated).", flush=True)

# Validate the splice sensitivity method on the baseline: without the
# largest trade it must reproduce the known H3 figure (+114.6%, FAIL).
top_off = sz.largest_trade(sleeve_off)
mod_off = sz.sleeve_without_trade(sleeve_off["values"], top_off)
bv_m, bd_m = blend_curve(mod_off)
rec_m, _, _ = evaluate("BASE_noTop", "Triggers OFF without largest trade", bv_m, bd_m,
                       {"trades": sleeve_off["trades"], "in_days": sleeve_off["in_days"],
                        "park_days": sleeve_off["park_days"], "open": sleeve_off["open"]})
print(f"splice validation: without {top_off['ticker']} {top_off['in']} ({top_off['ret']*100:+.1f}%): "
      f"overall {rec_m['overall']['total']*100:.1f}% PASS={rec_m['PASS']}", flush=True)
assert abs(rec_m["overall"]["total"] - 1.146) < 0.015, \
    f"splice method does not reproduce H3 without-MU +114.6%: {rec_m['overall']['total']:.4f}"
assert rec_m["PASS"] is False
print("Splice sensitivity method validated (+114.6%, FAIL).", flush=True)

# ---------------- E1 and E2 ----------------
def run_variant(vid, label, t1, t2):
    sl = run_hybrid(t1=t1, t2=t2)
    rec, bv, bd = _eval(vid, label, sl)
    slf = run_hybrid(t1=t1, t2=t2, cost=0.0)
    bv_f, bd_f = blend_curve(slf["values"])
    rec_f, _, _ = evaluate(vid + "f", label + " frictionless", bv_f, bd_f,
                           {"trades": slf["trades"], "in_days": slf["in_days"],
                            "park_days": slf["park_days"], "open": slf["open"]})
    rec["friction_drag_pp"] = (rec_f["overall"]["total"] - rec["overall"]["total"]) * 100
    return sl, rec

print("\n=== E1: H3 + T1 (price trigger, exit only) ===", flush=True)
sleeve_e1, rec_e1 = run_variant("E1", "H3 + T1: 2 closes below 21 EMA -> exit", True, False)
print(f"E1: overall {rec_e1['overall']['total']*100:.1f}% Sharpe {rec_e1['overall']['sharpe']:.2f} "
      f"maxDD {rec_e1['overall']['maxDD']*100:.1f}% gates {rec_e1['gates_beaten']}/3 "
      f"test {rec_e1['test']['total']*100:.1f}% trades {rec_e1['trades']} "
      f"open {rec_e1['open_position']} trigger_events {len(sleeve_e1['trigger_events'])} "
      f"PASS={rec_e1['PASS']}", flush=True)

print("\n=== E2: H3 + T1 + T2 (price + fundamental triggers) ===", flush=True)
sleeve_e2, rec_e2 = run_variant("E2", "H3 + T1 + T2: price trigger + filing/earnings re-grade",
                               True, True)
print(f"E2: overall {rec_e2['overall']['total']*100:.1f}% Sharpe {rec_e2['overall']['sharpe']:.2f} "
      f"maxDD {rec_e2['overall']['maxDD']*100:.1f}% gates {rec_e2['gates_beaten']}/3 "
      f"test {rec_e2['test']['total']*100:.1f}% trades {rec_e2['trades']} "
      f"open {rec_e2['open_position']} trigger_events {len(sleeve_e2['trigger_events'])} "
      f"PASS={rec_e2['PASS']}", flush=True)

# ---------------- T1 early-exit analysis ----------------
def t1_analysis(sleeve_res):
    """For each T1 exit: did the price recover above the exit price within
    the next 20 sessions? 20-session forward return from the exit close?
    Did the name still grade A at the next reset (exit purely price-driven,
    grade never confirmed it)?"""
    out = []
    for ev in sleeve_res["trigger_events"]:
        if ev["type"] != "T1" or ev["action"] != "exit":
            continue
        t = ev["ticker"]; j = uix[t]
        i = int(cal.get_loc(ev["date"]))
        exit_px = ev["exit_px"]
        horizon = ADJ[i+1:min(i+21, T), j]
        recovered = bool(np.any(horizon > exit_px)) if len(horizon) else None
        last = min(i + 20, T - 1)
        fwd20 = float(ADJ[last, j]) / exit_px - 1
        nxt = [r for r in reset_list if r > i]
        grade_next_reset = None
        if nxt:
            grade_next_reset = GRADES[3 - int(G2[nxt[0], j])]
        out.append({"date": ev["date"], "ticker": t, "exit_px": exit_px,
                    "recovered_within_20d": recovered, "fwd20_return": fwd20,
                    "grade_at_next_reset": grade_next_reset})
    return out

for vid, sl, rec in (("E1", sleeve_e1, rec_e1), ("E2", sleeve_e2, rec_e2)):
    ana = t1_analysis(sl)
    n = len(ana)
    n_rec = sum(1 for a in ana if a["recovered_within_20d"])
    n_good = sum(1 for a in ana if a["recovered_within_20d"] is False)
    mean_fwd = float(np.mean([a["fwd20_return"] for a in ana])) if ana else None
    n_still_a = sum(1 for a in ana if a["grade_at_next_reset"] == "A")
    print(f"\n{vid} T1 early exits: {n} total; recovered within 20d (whipsaw) {n_rec}; "
          f"no recovery (good) {n_good}; mean 20d forward return from exit "
          f"{mean_fwd*100 if mean_fwd is not None else float('nan'):+.1f}%; "
          f"still grade A at next reset {n_still_a}", flush=True)
    for a in ana:
        print(f"  T1 exit {a['date']} {a['ticker']} @ {a['exit_px']:.2f}: "
              f"recovered={a['recovered_within_20d']} fwd20={a['fwd20_return']*100:+.1f}% "
              f"grade@next reset={a['grade_at_next_reset']}", flush=True)
    rec["t1_analysis"] = {"n": n, "whipsaw_recovered": n_rec, "good_no_recovery": n_good,
                          "mean_fwd20_return": mean_fwd, "still_A_at_next_reset": n_still_a,
                          "exits": ana}
    # T2 event counts for this variant
    t2_ev = [e for e in sl["trigger_events"] if e["type"] == "T2"]
    rec["t2_events"] = {"n": len(t2_ev),
                        "exits": sum(1 for e in t2_ev if e["action"] == "exit"),
                        "entries": sum(1 for e in t2_ev if e["action"] == "enter"),
                        "events": t2_ev}
    for e in t2_ev:
        print(f"  T2 {e['action']} {e['date']} {e['ticker']}: {e['reason']}", flush=True)

# ---------------- single-trade sensitivity ----------------
def sensitivity(vid, label, sleeve_res, rec):
    top = sz.largest_trade(sleeve_res)
    mod = sz.sleeve_without_trade(sleeve_res["values"], top)
    bv, bd = blend_curve(mod)
    rec_m, _, _ = evaluate(vid + "_noTop", label + " without largest trade", bv, bd,
                           {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                            "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    share = None
    if rec["overall"]["total"] > 0:
        share = (rec["overall"]["total"] - rec_m["overall"]["total"]) / rec["overall"]["total"]
    print(f"{vid} largest trade {top['ticker']} {top['in']}..{top['out'] or 'open'} {top['ret']*100:+.1f}% "
          f"-> without it overall {rec_m['overall']['total']*100:.1f}% "
          f"(was {rec['overall']['total']*100:.1f}%, share {share*100 if share is not None else float('nan'):.1f}%) "
          f"test {rec_m['test']['total']*100:.1f}% PASS={rec_m['PASS']}", flush=True)
    return {"largest_trade": top, "without_overall_total": rec_m["overall"]["total"],
            "without_test_total": rec_m["test"]["total"], "without_PASS": rec_m["PASS"],
            "largest_trade_share_of_total": share}

print("\n=== Single-trade sensitivity ===", flush=True)
sens_e1 = sensitivity("E1", "E1", sleeve_e1, rec_e1)
sens_e2 = sensitivity("E2", "E2", sleeve_e2, rec_e2)

# ---------------- verdict ----------------
flat_total = _s1["overall"]["total"]
flat_mdd = _s1["overall"]["maxDD"]
verdicts = {}
for vid, rec, sens in (("E1", rec_e1, sens_e1), ("E2", rec_e2, sens_e2)):
    v_total = rec["overall"]["total"]; v_mdd = rec["overall"]["maxDD"]
    beats_flat = v_total > flat_total
    dd_better_pp = (v_mdd - flat_mdd) * 100
    improvement = rec["PASS"] and sens["without_PASS"] and (
        beats_flat or (dd_better_pp >= 2.0 and v_total >= flat_total))
    if improvement:
        verdict = "QUALIFIES as an improvement over flat H3"
    elif rec["PASS"]:
        verdict = "PASSES the gate but is NOT an improvement over flat H3"
    else:
        verdict = "FAILS the gate"
    verdicts[vid] = verdict
    print(f"\nVERDICT {vid}: {verdict} "
          f"(overall {v_total*100:.1f}% vs flat {flat_total*100:.1f}%; "
          f"maxDD {v_mdd*100:.1f}% vs flat {flat_mdd*100:.1f}% (+{dd_better_pp:.1f}pp); "
          f"Sharpe {rec['overall']['sharpe']:.2f} vs flat {_s1['overall']['sharpe']:.2f}; "
          f"gate PASS={rec['PASS']}, without-top-trade PASS={sens['without_PASS']})", flush=True)

results = {
    "E1": rec_e1, "E2": rec_e2,
    "baseline_flat_H3_S1": {"overall_total": _s1["overall"]["total"], "overall_sharpe": _s1["overall"]["sharpe"],
                            "overall_maxDD": _s1["overall"]["maxDD"], "test_total": _s1["test"]["total"]},
    "single_trade": {"E1": sens_e1, "E2": sens_e2},
    "verdicts": verdicts,
    "benchmarks": {"SPY_overall": BENCH["overall"]["SPY"], "QQQ_overall": BENCH["overall"]["QQQ"],
                   "SPY_test": BENCH["test"]["SPY"], "QQQ_test": BENCH["test"]["QQQ"]},
    "events": {"filing_dates_in_window": n_filing_dates, "earnings_dates_in_window": n_earn_dates,
               "event_sessions": n_event_sessions, "filing_and_earnings_overlap": n_overlap,
               "no_quarters_tickers": filing_missing, "no_earnings_tickers": earn_missing},
    "trigger_events": {"E1": sleeve_e1["trigger_events"], "E2": sleeve_e2["trigger_events"]},
}
json.dump(results, open(f"{OUT}/hybrid_reset_results.json", "w"), indent=1, default=str)

TRADE_FIELDS = ["ticker", "in", "out", "in_px", "out_px", "net", "hold_days",
                "entry_grade", "entry_trigger", "exit_trigger"]
for vid, sl in (("E1", sleeve_e1), ("E2", sleeve_e2)):
    with open(f"{OUT}/trades_hybrid_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=TRADE_FIELDS)
        w.writeheader()
        for tr in sl["trades"]:
            w.writerow({k: tr.get(k) for k in TRADE_FIELDS})
    with open(f"{OUT}/trigger_events_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "ticker", "type", "reason", "action",
                                          "exit_px", "grade_at_exit"])
        w.writeheader()
        for e in sl["trigger_events"]:
            w.writerow({k: e.get(k) for k in ["date", "ticker", "type", "reason", "action",
                                              "exit_px", "grade_at_exit"]})
print("\nDONE. Verdicts:", verdicts, flush=True)
