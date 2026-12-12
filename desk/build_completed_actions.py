#!/usr/bin/env python3
"""
Build grade_actions_history.json + grade_markers.json from the COMPLETED
grades history — test #47 (adopted 2026-11-10), replacing the no-sentiment
builders (build_grade_actions_history.py / build_grade_markers.py) as the
grades-snapshot cron's step 2.

Source of truth: grades_completed_history_deepseek.json (tests #41/#46;
extended at each new reset by the snapshot pickup). Primary variant =
C5-V3 (5 analysts incl. DeepSeek-read sentiment, value weight 3, veto) —
test #46's best completed variant and the repo's installed
ANALYST_WEIGHTS configuration; the live snapshot's basis since the
2026-11-10 basis fix (it ran on C5-EQ for the first hours of the #47
adoption).

ACTION MAPPING (identical semantics to the previous builders):
  transition action, per name per reset, from grade transitions only:
    Buy  = A/A+ now, not A/A+ at the prior reset
    Hold = A/A+ now and at the prior reset
    Sell = A/A+ at the prior reset, below A now
    Wait = below A now and before
  (anchor reset: prior treated as below A.)
  action_occupancy, from the C5-V3 sleeve's holdings entering the reset:
    Buy  = A/A+ now AND sleeve does not hold the name entering the reset
    Hold = A/A+ now AND sleeve holds it entering
    Sell = sleeve holds it entering AND it grades below A now
    Wait = everything else
  The sleeve is #46's run_grade sleeve simulated over the completed
  history (single highest-conviction A/A+ name, exit below A at a reset);
  its intervals are validated against #46's saved C5-V3 trade list before
  anything is written — a mismatch aborts the build.

MARKERS (grade_markers.json): Buy at a sleeve entry reset, Sell at a full
exit reset, Hold at resets strictly between entry and exit (and, for the
open position, at every later reset in the history). Share counts are
null (the completed sleeve is a simulation, not the paper ledger); size
is % of account (20% sleeve / 0%). Trim never fires (all exits are full).
The H3 benchmark track's own ledger artefacts are NOT read or written
here; the dashboard's H3 tracker series stays ledger-sourced elsewhere.

reset_close_adj is the Adj Close at the reset from the shared price
cache (reference only — charts place markers by date).

On any hard validation failure: write nothing, exit non-zero.
"""
import datetime
import json
import os
import sys

import numpy as np
import pandas as pd

FILES = os.path.dirname(os.path.abspath(__file__))
BASE = f"{FILES}/h3-paper-trading"
sys.path.insert(0, BASE)
import h3_paper_update as h  # noqa: E402  (read-only: load_history/calendar)

HISTORY = f"{FILES}/grades_completed_history_deepseek.json"
RESULTS46 = f"{FILES}/deepseek_swap_results.json"
CANDIDATE = f"{FILES}/grades_completed_snapshot_candidate_deepseek.json"
OUT_ACTIONS = f"{BASE}/grade_actions_history.json"
OUT_MARKERS = f"{BASE}/grade_markers.json"
OUT_VALIDATION = f"{BASE}/grade_actions_history_validation.json"

ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}


def simulate_sleeve(hist):
    """Reset-only simulation of #46's run_grade over the C5-V3 grades:
    exit the held name when it grades below A at a reset; when flat,
    enter the highest-conviction A/A+ name (ties: (conviction, ticker)
    descending, exactly run_grade's sort). Returns interval list
    [{ticker, in, out}] in entry order (out None = open)."""
    resets = hist["resets"]
    grades = hist["grades"]["C5-V3"]
    conv = hist["conviction_C5-V3"]
    universe = hist["universe"]
    intervals = []
    holding = None
    for k, d in enumerate(resets):
        if holding is not None and ORD[grades[holding][k]] < ORD["A"]:
            intervals[-1]["out"] = d
            holding = None
        if holding is None:
            cands = sorted(((float(conv[t][k]), t) for t in universe
                            if ORD[grades[t][k]] >= ORD["A"]), reverse=True)
            if cands:
                holding = cands[0][1]
                intervals.append({"ticker": holding, "in": d, "out": None})
    return intervals


def adj_close_at(ticker, date):
    df = h.load_history(ticker)
    if df is None:
        return None
    try:
        return float(df.loc[pd.Timestamp(date), "Adj Close"])
    except Exception:
        return None


def main():
    hist = json.load(open(HISTORY))
    resets = hist["resets"]
    universe = hist["universe"]
    grades = hist["grades"]["C5-V3"]
    conv = hist["conviction_C5-V3"]

    intervals = simulate_sleeve(hist)

    # ---- hard validation: sleeve intervals == #46's saved C5-V3 trades --
    ok = {}
    res46 = json.load(open(RESULTS46))
    raw46 = res46["sleeves"]["C5-V3_costed"]["trades"]
    closed46 = {(e["ticker"], e["in"]): e["out"] for e in raw46 if e["out"]}
    entries46 = sorted(
        [(e["ticker"], e["in"], closed46.get((e["ticker"], e["in"])))
         for e in raw46 if not e["out"]],
        key=lambda x: x[1])
    mine = [(i["ticker"], i["in"], i["out"]) for i in intervals]
    ok["sleeve intervals reproduce #46 C5-V3 costed entries"] = mine == entries46
    if mine != entries46:
        print("SLEEVE MISMATCH vs #46:")
        print("  mine:", mine)
        print("  #46 :", entries46)
        print("ABORT — writing nothing")
        return 1

    # held entering each reset: interval (in, out] convention, as before
    held_entering = {}
    for d in resets:
        held = [i["ticker"] for i in intervals
                if i["in"] < d and (i["out"] is None or d <= i["out"])]
        assert len(held) <= 1, f"multiple holdings entering {d}: {held}"
        held_entering[d] = held[0] if held else None

    # ---- actions history -------------------------------------------------
    actions = {}
    counts = {"Buy": 0, "Hold": 0, "Sell": 0, "Wait": 0}
    counts_occ = {"Buy": 0, "Hold": 0, "Sell": 0, "Wait": 0}
    for t in universe:
        rows = []
        prev_a = False
        for k, d in enumerate(resets):
            g = grades[t][k]
            a_now = ORD[g] >= ORD["A"]
            if a_now and not prev_a:
                act = "Buy"
            elif a_now and prev_a:
                act = "Hold"
            elif (not a_now) and prev_a:
                act = "Sell"
            else:
                act = "Wait"
            counts[act] += 1
            held_this = held_entering[d] == t
            if a_now and not held_this:
                act_occ = "Buy"
            elif a_now and held_this:
                act_occ = "Hold"
            elif (not a_now) and held_this:
                act_occ = "Sell"
            else:
                act_occ = "Wait"
            counts_occ[act_occ] += 1
            px = adj_close_at(t, d)
            rows.append({
                "reset_date": d, "grade": g,
                "conviction": round(float(conv[t][k]), 6),
                "action": act, "action_occupancy": act_occ,
                "reset_close_adj": round(px, 4) if px is not None else None})
            prev_a = a_now
        actions[t] = rows

    now_et = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=-5)))
    doc = {
        "generated_at": now_et.isoformat(timespec="seconds"),
        "source": "COMPLETED grades (C5-V3 primary: 5 analysts incl. "
                  "DeepSeek-read sentiment, value weight 3, veto) from "
                  "grades_completed_history_deepseek.json (tests #41/#46, "
                  "adopted 2026-11-10 as test #47; extended by the snapshot "
                  "pickup at each new reset). Point-in-time only.",
        "method": "Per-name grade at each 20-session reset (anchor "
                  "2022-10-03). Action from grade transition vs prior "
                  "reset: Buy = A/A+ now, not A/A+ before; Hold = A/A+ now "
                  "and before; Sell = A/A+ before, below A now; Wait = "
                  "below A now and before. A+ can fire (sentiment analyst "
                  "present).",
        "first_reset_note": "At the 2022-10-03 anchor reset there is no "
                            "prior reset; prior grade is treated as below "
                            "A, so a name grading A/A+ at the anchor reads "
                            "Buy.",
        "point_in_time": "A marker reflects only information available at "
                         "its reset: EDGAR facts and releases published "
                         "before that reset and prices up to it. Markers "
                         "are never filtered to winners.",
        "reset_anchor": "2022-10-03",
        "reset_every_sessions": 20,
        "resets": resets,
        "universe": universe,
        "counts": counts,
        "method_occupancy": "action_occupancy: Buy = A/A+ at this reset "
                            "AND the C5-V3 sleeve does not hold this name "
                            "entering the reset; Hold = A/A+ and the sleeve "
                            "holds it entering; Sell = sleeve holds it "
                            "entering and it grades below A; Wait = "
                            "everything else. Holdings from the #46 "
                            "run_grade sleeve simulated over the completed "
                            "history (validated against #46's saved trade "
                            "list at build time). Point-in-time: holdings "
                            "entering a reset depend only on trades at "
                            "earlier resets. Transition `action` is "
                            "unchanged.",
        "counts_occupancy": counts_occ,
        "name_sessions": len(resets) * len(universe),
        "actions": actions,
    }

    # ---- markers ----------------------------------------------------------
    markers = {}
    skipped = []

    def add(ticker, date, mtype, price, pct_b, pct_a, reason, source):
        markers.setdefault(ticker, []).append({
            "date": date, "type": mtype,
            "price": round(price, 2) if price is not None else None,
            "shares_before": None, "shares_after": None,
            "pct_account_before": pct_b, "pct_account_after": pct_a,
            "reason": reason, "source": source})

    src_tag = "grades_completed_history_deepseek.json (C5-V3 sleeve)"
    for iv in intervals:
        t, d_in, d_out = iv["ticker"], iv["in"], iv["out"]
        add(t, d_in, "Buy", adj_close_at(t, d_in), 0.0, 20.0,
            "Entered at the reset — graded A/A+, highest-conviction A/A+ "
            "name (completed grades).", src_tag)
        if d_out is not None:
            add(t, d_out, "Sell", adj_close_at(t, d_out), 20.0, 0.0,
                "Exited at the reset — grade fell below A, full exit "
                "(completed grades).", src_tag)
        for d in resets:
            if d_in < d and (d_out is None or d < d_out):
                px = adj_close_at(t, d)
                if px is None:
                    skipped.append(f"{t} Hold {d}: no cached Adj Close")
                    continue
                add(t, d, "Hold", px, 20.0, 20.0,
                    "Held through the reset — still graded A/A+ "
                    "(completed grades).", src_tag)
    for t in markers:
        seen, uniq = set(), []
        for m in sorted(markers[t], key=lambda m: (m["date"], m["type"])):
            if (m["date"], m["type"]) in seen:
                continue
            seen.add((m["date"], m["type"]))
            uniq.append(m)
        markers[t] = uniq
    total = sum(len(v) for v in markers.values())
    cal = h.trading_calendar()
    latest_close = str(cal.max().date())
    markers_doc = {
        "generated_at": now_et.isoformat(timespec="seconds"),
        "source": "Completed-grades C5-V3 sleeve simulated over "
                  "grades_completed_history_deepseek.json (tests #41/#46, "
                  "adopted 2026-11-10); reset grid anchored 2022-10-03, "
                  "every 20 sessions",
        "latest_close": latest_close,
        "last_reset": resets[-1],
        "reset_anchor": "2022-10-03",
        "reset_every_sessions": 20,
        "marker_types_allowed": ["Buy", "Hold", "Sell", "Trim"],
        "marker_rules": (
            "Buy = position opened at a reset (graded A/A+). Hold = still "
            "held through a reset while still graded A/A+. Sell = FULL "
            "exit, grade fell below A, shares to 0. Trim = PARTIAL exit "
            "only — shares sold fewer than purchased, position reduced "
            "but not closed. No other marker types exist. Markers are "
            "placed by DATE at the chart bar's own close for that date; "
            "the `price` field here is the Adj Close for reference only "
            "and must not be used to position a marker, because the "
            "chart's price scale is unadjusted closes. Grade letters and "
            "conviction never appear in a marker."),
        "markers": markers,
        "marker_counts": {t: len(v) for t, v in sorted(markers.items())},
        "total_markers": total,
        "trim_markers": 0,
        "skipped": skipped,
        "fetch_notes": [],
    }

    # ---- validation -------------------------------------------------------
    by_date = {t: {r["reset_date"]: r for r in rows}
               for t, rows in actions.items()}
    # The #46 snapshot candidate is C5-EQ-basis, so it is no longer the
    # cross-check for the A-list; the C5-V3 A-list at the 2026-10-27
    # reset is pinned to the set computed from #46's own C5-V3 panel
    # (validated 0-mismatch against this history's stored grades when
    # the basis fix added conviction_C5-V3). The pin anchors to that
    # reset BY DATE, not to whatever reset is currently last: the
    # history extends by design at each new reset (2026-11-24 was the
    # first extension; next 2026-12-23), and a last-reset comparison
    # fails structurally at every extension.
    my_a = sorted(t for t in universe if grades[t][-1] in ("A", "A+"))
    pin_idx = resets.index("2026-10-27")
    pin_a = sorted(t for t in universe if grades[t][pin_idx] in ("A", "A+"))
    ok["A-list at pinned reset 2026-10-27 matches #46 C5-V3 panel pin"] = (
        pin_a == ["CLS", "ETN", "META", "MU", "SNDK"])
    iren_jan = by_date["IREN"]["2026-01-09"]
    ok["IREN 2026-01-09 C5-V3 reads C / Wait (adopted configuration)"] = (
        iren_jan["grade"] == "C" and iren_jan["action"] == "Wait"
        and iren_jan["action_occupancy"] == "Wait")
    rec_jan = [hist["grades"]["REC"]["IREN"][k]
               for k, d in enumerate(resets) if d.startswith("2026-01")]
    ok["IREN Jan-2026 resets grade A under REC (record config only)"] = (
        all(g in ("A", "A+") for g in rec_jan) and len(rec_jan) == 1)
    msft_px = by_date["MSFT"]["2023-05-23"]["reset_close_adj"]
    ok["reset_close_adj spot check (MSFT 2023-05-23 = 307.3943)"] = (
        msft_px is not None and abs(msft_px - 307.3943) < 0.01)
    marker_counts = {"Buy": 0, "Hold": 0, "Sell": 0}
    for rows in markers.values():
        for m in rows:
            marker_counts[m["type"]] += 1
    ok["occupancy Sell == closed sleeve exits"] = (
        counts_occ["Sell"] == sum(1 for i in intervals if i["out"]))
    ok["occupancy Hold == sleeve Hold markers"] = (
        counts_occ["Hold"] == marker_counts["Hold"])
    print("VALIDATION:")
    for k, v in ok.items():
        print(f"  {'PASS' if v else 'FAIL'}: {k}")
    if not all(ok.values()):
        print("ABORT — writing nothing")
        return 1

    with open(OUT_ACTIONS, "w") as f:
        json.dump(doc, f, indent=1)
    with open(OUT_MARKERS, "w") as f:
        json.dump(markers_doc, f, indent=1)
    json.dump({"validation": ok, "sleeve_intervals": mine,
               "counts": counts, "counts_occupancy": counts_occ,
               "marker_counts": marker_counts,
               "a_list_at_last_reset": my_a,
               "iren_2026_01_09": iren_jan,
               "note": "IREN graded A in January 2026 ONLY under the REC "
                       "record configuration (no value analyst, no veto). "
                       "Under the adopted completed configuration (C5-V3; "
                       "C5-EQ likewise) IREN grades C at the 2026-01-09 "
                       "reset (C5-V3 votes -1.38) — so the regenerated "
                       "chart history carries no IREN Buy marker for "
                       "January 2026. See adoption-2026-11-10.md."},
              open(OUT_VALIDATION, "w"), indent=1)
    print(f"wrote {OUT_ACTIONS}")
    print(f"wrote {OUT_MARKERS} (total markers {total})")
    print(f"counts: {counts} | occupancy: {counts_occ}")
    print(f"sleeve intervals: {mine}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
