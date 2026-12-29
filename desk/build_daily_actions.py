#!/usr/bin/env python3
"""
Build grade_actions_daily.json + grade_markers_daily.json from the DAILY
completed grades — Ani's directive 2026-11-10 (live grading is DAILY, as
in her repo desk; the 20-session reset sampling was the replication's
shortcut). Authorised build — see files/daily-grading-build-2026-11-10.md.

Source of truth: the live panel path — h3_paper_update.build_panels +
completed_grades.completed_from_panels with the live DeepSeek tone layer
(tone_layer_deepseek/) — the same computation the grades snapshot runs.
Primary variant = C5-V3 (5 analysts incl. DeepSeek-read sentiment, value
weight 3, veto), the live snapshot's basis.

HARD GATES (any failure: write nothing, exit non-zero):
  1. analyst stance control check (completed_from_panels stance_check);
  2. completed-grades CTRL reproduces build_panels' own no-sentiment
     grades exactly (ctrl_match);
  3. FROZEN HISTORY IS THE RECORD (Option A, Ani Dec 25, 2026):
     past adopted resets are taken from
     grades_completed_history_deepseek.json as recorded, never
     re-derived from today's panel. A filing that enters the EDGAR
     cache late and is backfilled by its filed date changes how an
     old reset recomputes (10 cells by Dec 24, 2026, first ORCL
     2022-10-03 panel C vs history B) — that is a panel revision,
     recorded in gates["panel_revisions"], not a reason to rewrite
     history or to stop the markers. The hard stops that remain:
     (a) the frozen slice itself must match its pinned SHA-256 and
     structural checks — a corrupted or silently restated frozen
     record fails; (b) the live/current computation must agree
     with the grades snapshot (grades.json daily_grades) at the
     latest close — genuine live drift fails. The frozen-basis
     panel is still recomputed every run so revisions are counted
     and disclosed, never hidden.
  4. IREN daily A-days (from the 2022-10-03 anchor) are DISCLOSED,
     not gated (external review Dec 29, 2026): the adopted record
     had no IREN A under daily completed grading, but a future
     genuine A day must not stop the build from writing actions and
     markers for every name. The count lands in
     gates["iren_a_days"] and the validation doc; IREN then flows
     through the actions/markers/sleeve like any other name.

PER-NAME HISTORY GATING (Option B, Ani Dec 9, 2026 — start fresh,
no backfill): a name joins the daily actions only once it has a
full reset cycle — a recorded grade at the last two resets.
Names without reset history (AMZN, NFLX, joined Dec 4, 2026) are
SKIPPED from the actions, markers and sleeve simulation instead of
hard-stopping the whole build, and are listed in
gates["skipped_no_history"] and the output doc. They keep getting
graded daily and enter the daily actions once they have recorded
grades at two consecutive resets (extend_completed_history
initializes missing names with None placeholders for prior resets).
The same rule applies to any new name going forward.

ACTION MAPPING (identical semantics to build_completed_actions.py, with
sessions in place of resets):
  transition action, per name per session, from grade transitions only:
    Buy  = A/A+ now, not A/A+ at the prior session
    Hold = A/A+ now and at the prior session
    Sell = A/A+ at the prior session, below A now
    Wait = below A now and before
  (anchor session: prior treated as below A.)
  action_occupancy, from the daily sleeve's holdings entering the
  session: Buy = A/A+ now AND sleeve does not hold the name entering;
  Hold = A/A+ now AND sleeve holds it entering; Sell = sleeve holds it
  entering AND it grades below A now; Wait = everything else.
  The sleeve is run_grade's sleeve on daily grades (single
  highest-conviction A/A+ name, ties (conviction, ticker) descending;
  exit when the held name grades below A at a close), simulated from
  the 2022-10-03 anchor — the same sleeve semantics as
  build_completed_actions.simulate_sleeve, iterated over sessions.

MARKERS (grade_markers_daily.json): Buy at a sleeve entry session, Sell
at a full exit session, Hold at sessions strictly between entry and
exit (and, for the open position, at later sessions) where the held
name's grade letter changes. Share counts are null (the sleeve is a
simulation); size is % of account (20% sleeve / 0%). Trim never fires
(all exits are full).

The reset-based grade_actions_history.json / grade_markers.json are
NOT read or written here — they stay untouched as the record, and the
paper tracks (H3, C5-V3, #35) remain reset-based.
"""
import datetime
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

FILES = os.path.dirname(os.path.abspath(__file__))
BASE = f"{FILES}/h3-paper-trading"
sys.path.insert(0, BASE)
sys.path.insert(0, FILES)
import h3_paper_update as h  # noqa: E402
import completed_grades as cg  # noqa: E402

HISTORY = f"{FILES}/grades_completed_history_deepseek.json"
OUT_ACTIONS = f"{BASE}/grade_actions_daily.json"
OUT_MARKERS = f"{BASE}/grade_markers_daily.json"
OUT_VALIDATION = f"{BASE}/grade_actions_daily_validation.json"
ANCHOR = "2022-10-03"
ORD = cg.ORD
GRADES_SNAPSHOT = f"{BASE}/grades.json"

# Option A (Ani Dec 25, 2026): the adopted resets in the frozen
# history are the record. This pin covers exactly that slice — the
# 53 frozen-basis resets (2022-10-03..2026-11-24) x the 54-name
# adopted universe, C5-V3 grades — so legitimately appended
# live-basis resets (extensions from Dec 4, 2026 on) do not trip it,
# but any edit/corruption/restatement of a frozen cell does.
# Changing this pin is a history-restatement decision (Option B),
# never a routine fix.
FROZEN_HISTORY_SHA256 = (
    "4cfb3e88c6d239764c62dff63d0559a106a41fc2f758f77e41e24e6817a33d67")


def live_basis_resets(hist):
    """Resets appended by the snapshot pickup after the Dec 2026
    basis changes — computed on the live basis, not part of the
    frozen adopted record."""
    return {r for e in hist.get("extensions", [])
            if e.get("at", "") >= "2026-12-04"
            for r in e.get("resets", [])}


def frozen_slice(hist):
    """The frozen adopted record: frozen-basis resets x adopted
    universe, C5-V3 grades, exactly as recorded."""
    live = live_basis_resets(hist)
    resets = [d for d in hist["resets"] if d not in live]
    idx = [hist["resets"].index(d) for d in resets]
    return {
        "resets": resets,
        "universe": list(hist["universe"]),
        "grades": {t: [hist["grades"]["C5-V3"][t][i] for i in idx]
                   for t in hist["universe"]},
    }


def verify_frozen_history(hist):
    """Hard gate on the frozen record itself. Returns the frozen
    slice; raises ValueError on any structural problem or pin
    mismatch (corruption / silent restatement)."""
    resets = hist["resets"]
    if resets != sorted(set(resets)):
        raise ValueError("history resets are not sorted/unique")
    if len(set(hist["universe"])) != len(hist["universe"]):
        raise ValueError("history universe has duplicates")
    for t in hist["universe"]:
        recs = hist["grades"]["C5-V3"].get(t)
        if recs is None or len(recs) != len(resets):
            raise ValueError(f"{t}: grade record length != resets")
        for v in recs:
            if v is not None and v not in ORD:
                raise ValueError(f"{t}: invalid grade letter {v!r}")
    sl = frozen_slice(hist)
    canon = json.dumps(sl, sort_keys=True,
                       separators=(",", ":")).encode()
    digest = hashlib.sha256(canon).hexdigest()
    if digest != FROZEN_HISTORY_SHA256:
        raise ValueError(
            f"frozen history pin mismatch: slice sha256 {digest} != "
            f"pinned {FROZEN_HISTORY_SHA256} — the adopted record "
            "was edited or corrupted; restating it is Ani's "
            "Option B decision, not a builder fix")
    return sl


def simulate_daily_sleeve(dates, grades_ord, conv, universe, start_i):
    """run_grade sleeve semantics on daily grades, from the anchor
    session: at each session, exit the held name if it grades below A;
    when flat, enter the highest-conviction A/A+ name (ties:
    (conviction, ticker) descending, exactly run_grade's sort).
    Returns interval list [{ticker, in_i, out_i}] (out_i None = open)."""
    uix = {t: j for j, t in enumerate(universe)}
    intervals = []
    holding = None
    for i in range(start_i, len(dates)):
        if holding is not None and int(grades_ord[i, uix[holding]]) < ORD["A"]:
            intervals[-1]["out_i"] = i
            holding = None
        if holding is None:
            cands = sorted(((float(conv[i, j]), t) for j, t in enumerate(universe)
                            if int(grades_ord[i, j]) >= ORD["A"]), reverse=True)
            if cands:
                holding = cands[0][1]
                intervals.append({"ticker": holding, "in_i": i, "out_i": None})
    return intervals


def a_day_stats(grades_ord, j, start_i):
    """(A-days, A episodes) for one name from the anchor session."""
    seg = grades_ord[start_i:, j]
    a_days = int((seg >= ORD["A"]).sum())
    eps = 0
    inrun = False
    for v in seg:
        if v >= ORD["A"] and not inrun:
            eps += 1
            inrun = True
        elif v < ORD["A"]:
            inrun = False
    return a_days, eps


def iren_a_day_gate(iren_days, iren_eps=0):
    """IREN A-days are disclosed, never fatal: a genuine future A
    day writes actions/markers for all names like any other name.
    Returns the gate fields to record plus a note to print when the
    count is non-zero (None when it is the historical zero)."""
    return {
        "proceed": True,
        "iren_a_days": int(iren_days),
        "iren_a_episodes": int(iren_eps),
        "iren_a_days_zero": int(iren_days) == 0,
        "note": (None if iren_days == 0 else
                 f"NOTE: IREN has {iren_days} daily A-day(s) in "
                 f"{iren_eps} episode(s) since the {ANCHOR} anchor "
                 "— disclosed in gates, build proceeds and writes "
                 "all names"),
    }


def main():
    # Frozen record first: if the adopted history itself is corrupt
    # or was silently restated, stop before computing anything.
    hist = json.load(open(HISTORY))
    try:
        frozen_record = verify_frozen_history(hist)
    except ValueError as e:
        print(f"FROZEN HISTORY GATE FAILED: {e} — writing nothing")
        return 1
    cal0 = h.trading_calendar()
    latest = cal0.max()
    cal2, grades_ns, _conv_ns, uix = h.build_panels(latest)
    records, _cov = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal2, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    gates = {}
    gates["stance_check"] = bool(comp["stance_check"])
    gates["ctrl_match"] = bool(comp["ctrl_match"] is True)
    if not gates["stance_check"] or not gates["ctrl_match"]:
        print(f"CONTROL GATE FAILED: {gates} — writing nothing")
        return 1

    G = comp["C5-V3"][0]
    CV = comp["C5-V3"][1]
    universe = list(h.UNIVERSE)
    dates = [str(d.date()) for d in cal2]
    row_of = {d: i for i, d in enumerate(dates)}

    # ---- frozen record + panel revisions (Option A) ----------------
    # The adopted history was built on the 54-name universe under the
    # hard veto. It is the record for past resets: taken as recorded
    # (pin-verified above), never re-derived. The frozen-basis panel
    # is still recomputed so that backfilled filings changing old
    # resets are counted and disclosed as panel revisions in the
    # output gates — they do not fail the build and they do not
    # rewrite history. (Verified 2026-12-10: recomputation matched
    # 2,862/2,862; by Dec 24, 2026 backfills had revised 10 cells.)
    resets = hist["resets"]
    # Frozen = the ADOPTED history universe (hist["universe"], the
    # 54 names the #41/#46 history was built on). NOT "any name with
    # a recorded grade": a post-adoption joiner (AMZN/NFLX Dec 4,
    # DRAM Dec 17, 2026) gets its first recorded grade at the first
    # reset after joining (2026-12-23), and an any-recorded-grade
    # test then pulls it into the frozen panel, shifting every rank
    # vs the 54-name history (110 mismatches, 2026-12-23 PM run).
    frozen = [t for t in hist["universe"]
              if t in universe
              and any(v is not None
                      for v in hist["grades"]["C5-V3"][t])]
    skipped_no_history = [t for t in universe
                          if t not in hist["grades"]["C5-V3"]]
    # Option B (Ani Dec 9, 2026): a name enters the daily actions
    # only once it has a full reset cycle — a recorded grade at the
    # last two resets. Names without it are skipped, not fatal.
    # (Checked over every universe name present in history, not just
    # the frozen set: a name initialized with None placeholders only
    # has no recorded grade at either of the last two resets.)
    for t in universe:
        if t not in hist["grades"]["C5-V3"]:
            continue
        recs = hist["grades"]["C5-V3"][t]
        if len(recs) < 2 or recs[-1] is None or recs[-2] is None:
            skipped_no_history.append(t)
    gated = [t for t in universe if t not in skipped_no_history]
    gates["skipped_no_history"] = skipped_no_history
    gates["fidelity_basis"] = (
        f"frozen {len(frozen)}-name hard-veto (adopted history basis); "
        "live basis is soft-veto, per-ticker valuation metric "
        "adopted Dec 15, 2026, technical analyst removed "
        "Dec 10, 2026 (AMZN/NFLX joined Dec 4, 2026; soft veto adopted "
        "Dec 9, 2026; #101 adoption Dec 10, 2026)")
    saved_universe = h.UNIVERSE
    try:
        h.UNIVERSE = tuple(frozen)
        cal_f, g_ns_f, _c_f, _uix_f = h.build_panels(latest, value_basis="frozen_legacy")
        records_f, _cov_f = cg.load_tone_records(list(h.UNIVERSE))
        comp_f = cg.completed_from_panels(
            cal_f, list(h.UNIVERSE), h.LAST_ANALYST_PANELS, records_f,
            ctrl_grades=g_ns_f)
        if not comp_f["stance_check"] or comp_f["ctrl_match"] is not True:
            print(f"FROZEN-BASIS CONTROL GATE FAILED: stance_check="
                  f"{comp_f['stance_check']}, ctrl_match="
                  f"{comp_f['ctrl_match']} — writing nothing")
            return 1
        fp_f = h.LAST_ANALYST_PANELS
        f_cv = h.conviction_from_ranks(
            h.percentile_rank(fp_f["fund_score"]))
        t_cv = h.conviction_from_ranks(
            h.percentile_rank(fp_f["tech_score"]))
        v_cv = h.conviction_from_ranks(
            h.percentile_rank(fp_f["value_score"]))
        r_cv = h.conviction_from_ranks(
            h.percentile_rank(fp_f["rot_score"]))
        st5 = {"fundamental": fp_f["fund_stance"],
               "technical": fp_f["tech_stance"],
               "value": fp_f["value_stance"],
               "rotation": fp_f["rot_stance"],
               "sentiment": comp_f["s_st"]}
        cv5 = {"fundamental": f_cv, "technical": t_cv, "value": v_cv,
               "rotation": r_cv, "sentiment": comp_f["s_cv"]}
        g_hard, _v, _c, _w = cg.grade_stances_gen(
            st5, cv5, cg.V3_W, veto=True, veto_names=cg.VETO5,
            veto_mode="hard")
        dates_f = [str(d.date()) for d in cal_f]
        row_f = {d: i for i, d in enumerate(dates_f)}
        # Revision count only (Option A): recompute the frozen-basis
        # panel at the frozen resets and record where today's data
        # now disagrees with the adopted record. Backfilled filings
        # legitimately cause this; the frozen record stands, the
        # revisions are disclosed in the output, and the build
        # proceeds. Live-basis resets appended after the Dec 2026
        # basis changes are not part of the frozen slice.
        mism = []
        compared = 0
        for d in frozen_record["resets"]:
            i = row_f[d]
            k = resets.index(d)
            for j, t in enumerate(frozen):
                theirs = frozen_record["grades"][t][
                    frozen_record["resets"].index(d)]
                if theirs is None:
                    continue
                compared += 1
                mine = cg.letter(g_hard[i, j])
                if mine != theirs:
                    mism.append({"ticker": t, "reset": d,
                                 "panel": mine, "history": theirs})
        gates["frozen_history_integrity"] = True
        gates["frozen_resets"] = len(frozen_record["resets"])
        gates["panel_revisions"] = mism
        gates["fidelity"] = True
        gates["fidelity_cells"] = (
            f"{compared - len(mism)}/{compared} recomputed cells "
            f"match the frozen record; {len(mism)} backfill "
            "revisions disclosed, frozen record stands (Option A)")
        if mism:
            print(f"NOTE: {len(mism)} panel revisions vs frozen "
                  f"record (backfilled filings), first: {mism[:5]} "
                  "— frozen record stands, build proceeds")
    finally:
        h.UNIVERSE = saved_universe

    # ---- live/current gate (hard stop) ------------------------------
    # The daily panel's latest session must agree with the grades
    # snapshot the board/desk publish (grades.json daily_grades,
    # written by build_grades_snapshot.py earlier in the same cron
    # run). Genuine live drift — panel and snapshot disagreeing on
    # today's grades — fails here; only old-reset backfill
    # revisions are tolerated, and those are disclosed above.
    try:
        snap = json.load(open(GRADES_SNAPSHOT))
    except (OSError, ValueError) as e:
        print(f"LIVE GATE FAILED: cannot read grades snapshot "
              f"({e}) — writing nothing")
        return 1
    if snap.get("latest_close") != dates[-1]:
        print(f"LIVE GATE FAILED: grades snapshot latest_close "
              f"{snap.get('latest_close')} != panel latest session "
              f"{dates[-1]} — run build_grades_snapshot.py first; "
              "writing nothing")
        return 1
    snap_grades = {r["ticker"]: r["grade"]
                   for r in snap.get("daily_grades", [])}
    # Look-through funds (DRAM, SMH, quality ETFs) carry a
    # holdings-weighted grade in the snapshot that overrides the
    # panel grade by design — they are not panel-vs-snapshot drift.
    import lookthrough_grades as lt
    compared_live = [t for t in universe
                     if t in snap_grades and t not in lt.FUNDS]
    gates["live_snapshot_excluded_lookthrough"] = [
        t for t in universe if t in snap_grades and t in lt.FUNDS]
    live_mism = [{"ticker": t, "panel": cg.letter(G[-1, uix[t]]),
                  "snapshot": snap_grades[t]}
                 for t in compared_live
                 if cg.letter(G[-1, uix[t]]) != snap_grades[t]]
    gates["live_snapshot_match"] = (len(live_mism) == 0)
    gates["live_snapshot_cells"] = (
        f"{len(compared_live) - len(live_mism)}/{len(compared_live)}")
    if live_mism:
        print(f"LIVE GATE FAILED: panel vs grades snapshot at "
              f"{dates[-1]}: {len(live_mism)} mismatches, first: "
              f"{live_mism[:5]} — writing nothing")
        return 1

    start_i = row_of[ANCHOR]
    iren_days, iren_eps = a_day_stats(G, uix["IREN"], start_i)
    crwv_days, crwv_eps = a_day_stats(G, uix["CRWV"], start_i)
    # Disclosed, not gated: an IREN A day writes all names.
    iren_gate = iren_a_day_gate(iren_days, iren_eps)
    gates["iren_a_days"] = iren_gate["iren_a_days"]
    gates["iren_a_episodes"] = iren_gate["iren_a_episodes"]
    gates["iren_a_days_zero"] = iren_gate["iren_a_days_zero"]
    if iren_gate["note"]:
        print(iren_gate["note"])

    sessions = dates[start_i:]
    n_sessions = len(sessions)

    # Adj Close per ticker (reference only — charts place markers by date)
    adj = {}
    for t in gated:
        df = h.load_history(t)
        adj[t] = ({str(d.date()): float(v) for d, v in df["Adj Close"].items()}
                  if df is not None and "Adj Close" in df else {})

    def adj_close_at(t, d):
        return adj[t].get(d)

    intervals = simulate_daily_sleeve(dates, G, CV, gated, start_i)

    # held entering each session: interval (in, out] convention, as in
    # build_completed_actions.py
    def held_entering(i):
        held = [iv["ticker"] for iv in intervals
                if iv["in_i"] < i and (iv["out_i"] is None or i <= iv["out_i"])]
        assert len(held) <= 1, f"multiple holdings entering {dates[i]}: {held}"
        return held[0] if held else None

    # ---- actions (daily) -------------------------------------------------
    # Gated universe only (Option B): names without a full reset cycle
    # are skipped from the actions, markers and sleeve simulation.
    actions = {}
    counts = {"Buy": 0, "Hold": 0, "Sell": 0, "Wait": 0}
    counts_occ = {"Buy": 0, "Hold": 0, "Sell": 0, "Wait": 0}
    for t in gated:
        j = uix[t]
        rows = []
        prev_a = False  # anchor session: prior treated as below A
        for i in range(start_i, len(dates)):
            g = cg.letter(G[i, j])
            a_now = int(G[i, j]) >= ORD["A"]
            if a_now and not prev_a:
                act = "Buy"
            elif a_now and prev_a:
                act = "Hold"
            elif (not a_now) and prev_a:
                act = "Sell"
            else:
                act = "Wait"
            counts[act] += 1
            held_this = held_entering(i) == t
            if a_now and not held_this:
                act_occ = "Buy"
            elif a_now and held_this:
                act_occ = "Hold"
            elif (not a_now) and held_this:
                act_occ = "Sell"
            else:
                act_occ = "Wait"
            counts_occ[act_occ] += 1
            px = adj_close_at(t, dates[i])
            rows.append({
                "date": dates[i], "grade": g,
                "conviction": round(float(CV[i, j]), 6),
                "action": act, "action_occupancy": act_occ,
                "close_adj": round(px, 4) if px is not None else None})
            prev_a = a_now
        actions[t] = rows

    now_et = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=-5)))
    doc = {
        "generated_at": now_et.isoformat(timespec="seconds"),
        "source": "DAILY completed grades (C5-V3 primary: 5 analysts incl. "
                  "DeepSeek-read sentiment, value weight 3, veto) from the "
                  "live panel path (h3_paper_update.build_panels + "
                  "completed_grades.completed_from_panels over "
                  "tone_layer_deepseek/). Past adopted resets are the "
                  "frozen record in grades_completed_history_deepseek.json "
                  "(53 resets, pin-verified; Option A, Ani Dec 25, 2026) "
                  "and are never re-derived — backfill revisions vs that "
                  "record are disclosed in gates.panel_revisions. The "
                  "latest session is hard-gated against grades.json. "
                  "Point-in-time only.",
        "history_gating": ("Option B (Ani Dec 9, 2026 — start fresh, no "
                           "backfill): a name enters the daily actions "
                           "only once it has a full reset cycle (a "
                           "recorded grade at the last two resets). Names "
                           "without reset history are skipped from the "
                           "actions, markers and sleeve simulation — see "
                           "skipped_no_history. They keep getting graded "
                           "daily and enter once they have recorded "
                           "grades at two consecutive resets."),
        "skipped_no_history": skipped_no_history,
        "full_universe": universe,
        "method": "Per-name grade at EVERY session from the 2022-10-03 "
                  "anchor (Ani's directive 2026-11-10: live grading is "
                  "daily). Action from grade transition vs prior session: "
                  "Buy = A/A+ now, not A/A+ before; Hold = A/A+ now and "
                  "before; Sell = A/A+ before, below A now; Wait = below "
                  "A now and before. A+ can fire (sentiment analyst "
                  "present).",
        "first_session_note": "At the 2022-10-03 anchor session there is "
                              "no prior session in the record; prior grade "
                              "is treated as below A, so a name grading "
                              "A/A+ at the anchor reads Buy.",
        "point_in_time": "A marker reflects only information available at "
                         "its session: EDGAR facts and releases published "
                         "before that session and prices up to it. "
                         "Markers are never filtered to winners.",
        "anchor": ANCHOR,
        "sessions": sessions,
        "universe": gated,
        "counts": counts,
        "method_occupancy": "action_occupancy: Buy = A/A+ at this session "
                            "AND the daily C5-V3 sleeve does not hold this "
                            "name entering the session; Hold = A/A+ and "
                            "the sleeve holds it entering; Sell = sleeve "
                            "holds it entering and it grades below A; "
                            "Wait = everything else. Holdings from the "
                            "run_grade sleeve simulated on daily grades "
                            "(single highest-conviction A/A+ name, exit "
                            "below A at a close). Point-in-time: holdings "
                            "entering a session depend only on earlier "
                            "sessions. Transition `action` is unchanged.",
        "counts_occupancy": counts_occ,
        "name_sessions": n_sessions * len(gated),
        "gates": gates,
        "actions": actions,
    }

    # ---- markers (daily) ---------------------------------------------------
    markers = {}
    skipped = []

    def add(ticker, date, mtype, price, pct_b, pct_a, reason, source):
        markers.setdefault(ticker, []).append({
            "date": date, "type": mtype,
            "price": round(price, 2) if price is not None else None,
            "shares_before": None, "shares_after": None,
            "pct_account_before": pct_b, "pct_account_after": pct_a,
            "reason": reason, "source": source})

    src_tag = "daily completed grades panel (C5-V3 sleeve, daily)"
    for iv in intervals:
        t = iv["ticker"]
        j = uix[t]
        d_in, d_out = dates[iv["in_i"]], (dates[iv["out_i"]]
                                          if iv["out_i"] is not None else None)
        add(t, d_in, "Buy", adj_close_at(t, d_in), 0.0, 20.0,
            "Entered — graded A/A+, highest-conviction A/A+ name "
            "(completed grades, daily).", src_tag)
        if d_out is not None:
            add(t, d_out, "Sell", adj_close_at(t, d_out), 20.0, 0.0,
                "Exited — grade fell below A, full exit "
                "(completed grades, daily).", src_tag)
        end_i = iv["out_i"] if iv["out_i"] is not None else len(dates)
        for i in range(iv["in_i"] + 1, end_i):
            if cg.letter(G[i, j]) != cg.letter(G[i - 1, j]):
                px = adj_close_at(t, dates[i])
                if px is None:
                    skipped.append(f"{t} Hold {dates[i]}: no cached Adj Close")
                    continue
                add(t, dates[i], "Hold", px, 20.0, 20.0,
                    "Held — still graded A/A+; grade changed this session "
                    "(completed grades, daily).", src_tag)
    for t in markers:
        seen, uniq = set(), []
        for m in sorted(markers[t], key=lambda m: (m["date"], m["type"])):
            if (m["date"], m["type"]) in seen:
                continue
            seen.add((m["date"], m["type"]))
            uniq.append(m)
        markers[t] = uniq
    total = sum(len(v) for v in markers.values())
    markers_doc = {
        "generated_at": now_et.isoformat(timespec="seconds"),
        "source": "Daily completed-grades C5-V3 sleeve simulated over the "
                  "live daily panel (build_panels + completed_grades, "
                  "DeepSeek tone layer); daily sessions from the "
                  "2022-10-03 anchor",
        "latest_close": dates[-1],
        "anchor": ANCHOR,
        "marker_types_allowed": ["Buy", "Hold", "Sell", "Trim"],
        "marker_rules": (
            "Buy = position opened at a session (graded A/A+). Hold = "
            "still held while still graded A/A+, at sessions where the "
            "held name's grade letter changes. Sell = FULL exit, grade "
            "fell below A, shares to 0. Trim = PARTIAL exit only — "
            "shares sold fewer than purchased, position reduced but not "
            "closed. No other marker types exist. Markers are placed by "
            "DATE at the chart bar's own close for that date; the "
            "`price` field here is the Adj Close for reference only and "
            "must not be used to position a marker, because the chart's "
            "price scale is unadjusted closes. Grade letters and "
            "conviction never appear in a marker."),
        "markers": markers,
        "marker_counts": {t: len(v) for t, v in sorted(markers.items())},
        "total_markers": total,
        "trim_markers": 0,
        "skipped": skipped,
        "fetch_notes": [],
    }

    # ---- validation ---------------------------------------------------------
    marker_counts = {"Buy": 0, "Hold": 0, "Sell": 0}
    for rows in markers.values():
        for m in rows:
            marker_counts[m["type"]] += 1
    closed = [iv for iv in intervals if iv["out_i"] is not None]
    ok = {
        "stance control check": gates["stance_check"],
        "CTRL reproduces build_panels no-sentiment grades": gates["ctrl_match"],
        "frozen history pin + structure": gates["frozen_history_integrity"],
        f"panel revisions disclosed ({gates['fidelity_cells']})": gates["fidelity"],
        f"live panel == grades snapshot ({gates['live_snapshot_cells']})": gates["live_snapshot_match"],
        "IREN A-days disclosed in gates (not a gate)":
            gates.get("iren_a_days") == iren_days
            and gates.get("iren_a_days_zero") == (iren_days == 0),
        "Buy markers == sleeve entries": marker_counts["Buy"] == len(intervals),
        "Sell markers == closed sleeve exits": marker_counts["Sell"] == len(closed),
        "occupancy Sell == closed sleeve exits": counts_occ["Sell"] == len(closed),
    }
    print("VALIDATION:")
    for k, v in ok.items():
        print(f"  {'PASS' if v else 'FAIL'}: {k}")
    if not all(ok.values()):
        print("ABORT — writing nothing")
        return 1

    interval_dates = [{"ticker": iv["ticker"], "in": dates[iv["in_i"]],
                       "out": (dates[iv["out_i"]] if iv["out_i"] is not None
                               else None)} for iv in intervals]
    with open(OUT_ACTIONS, "w") as f:
        json.dump(doc, f, indent=1)
    with open(OUT_MARKERS, "w") as f:
        json.dump(markers_doc, f, indent=1)
    json.dump({"validation": ok, "gates": gates,
               "sleeve_intervals": interval_dates,
               "counts": counts, "counts_occupancy": counts_occ,
               "marker_counts": marker_counts,
               "skipped_no_history": skipped_no_history,
               "iren_daily": {"a_days": iren_days,
                              "episodes": iren_eps},
               "crwv_daily": {"a_days": crwv_days, "episodes": crwv_eps},
               "note": "Daily completed grading (C5-V3). IREN A-days "
                       "are disclosed, not gated: "
                       f"{iren_days} A-day(s) in {iren_eps} episode(s) "
                       f"since the {ANCHOR} anchor (historically zero; "
                       "the January 2026 A exists only under the REC "
                       "record configuration). See daily-grading-build-"
                       "2026-11-10.md."},
              open(OUT_VALIDATION, "w"), indent=1)
    print(f"wrote {OUT_ACTIONS}")
    print(f"wrote {OUT_MARKERS} (total markers {total})")
    print(f"counts: {counts} | occupancy: {counts_occ}")
    print(f"sleeve intervals: {interval_dates}")
    print(f"CRWV daily: {crwv_days} A-days in {crwv_eps} episodes; "
          f"IREN daily: {iren_days} A-days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
