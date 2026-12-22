#!/usr/bin/env python3
"""Snapshot-only grading for board names outside the engine universe.

GLW (Corning) joined the board 2026-12-17 at Ani's request
("grade?" / "make sure to do it like the others"). It is graded by
exactly the same pipeline as every other name — the same four
analysts (fundamental, value, rotation, DeepSeek-read earnings
sentiment), the same C5-V3 vote rule/thresholds/soft veto, the same
valuation method (trailing P/E vs the semis peer median, with COHR),
the same plain-language reasons — with no shortcut and no
special-case math.

Why snapshot-only instead of joining h3_paper_update.UNIVERSE:
analyst stances are rank thresholds across the universe, so adding
one name re-ranks everyone. Verified 2026-12-17 on the Dec 16 close:
inserting GLW into the universe flipped CRDO C->A and NFLX B->C on
rank movement alone, with no new information about either company.
Existing grades must not move because a watchlist name was added, so
GLW's grade is computed in a second panels run with GLW included
(its scores, stances and conviction are the engine's own outputs for
GLW in that universe) and only GLW's row is appended to
daily_grades; every other row from that run is discarded. The
engine universe, paper tracks and reset history are untouched.

Inputs are the same files the engine reads for any name: price
history (shared + forward caches), EDGAR company facts
(h3-paper-trading/data/edgar/GLW.json), and the DeepSeek tone layer
(GLW is in build_tone_layer_harvest.UNIVERSE, so tone_pickup scores
its releases like any other name; 21 releases scored 2026-12-17,
latest Oct 27, 2026 Q3). A missing input reads neutral and is
disclosed in the reasons, same as other names.

Rotation side: software basket, like COHR/CRDO (the optical/
connectivity names sit there). Value group: semis.
"""
import copy
import os
import sys

FILES = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, FILES)
sys.path.insert(0, os.path.join(FILES, "h3-paper-trading"))

# ticker -> (rotation side list name, value peer group)
EXTRA_NAMES = {
    "GLW": {"side": "SW_SIDE", "value_group": "semis"},
}


def _grade_extra(ticker, latest):
    """Run the full engine with `ticker` included; return its
    daily_grades entry. Restores every module global it touches."""
    import completed_grades as cg
    import grade_reasons as gr
    import h3_paper_update as h
    import numpy as np

    cfg = EXTRA_NAMES[ticker]
    saved = {
        "TICKERS": h.TICKERS, "UNIVERSE": h.UNIVERSE,
        "SW_SIDE": h.SW_SIDE, "AI_SIDE": h.AI_SIDE, "SIDES": h.SIDES,
        "VALUE_GROUPS": h.VALUE_GROUPS, "VALUE_METRIC": h.VALUE_METRIC,
        "VALUE_GROUP_OF": h.VALUE_GROUP_OF,
        "LAST_ANALYST_PANELS": h.LAST_ANALYST_PANELS,
    }
    try:
        h.TICKERS = list(h.TICKERS) + [ticker]
        h.UNIVERSE = [t for t in h.TICKERS if t not in ("SPY", "VIXY")]
        side = list(getattr(h, cfg["side"])) + [ticker]
        setattr(h, cfg["side"], side)
        h.SIDES = {t: "ai" for t in h.AI_SIDE} | \
            {t: "software" for t in h.SW_SIDE}
        groups = copy.deepcopy(h.VALUE_GROUPS)
        groups[cfg["value_group"]] = groups[cfg["value_group"]] + [ticker]
        h.VALUE_GROUPS = groups
        h.VALUE_METRIC = {}
        for g, ts in groups.items():
            for t in ts:
                h.VALUE_METRIC[t] = "ev_sales" if g == "neocloud" else \
                    ("ev_ebitda" if g == "energy" else "pe")
        h.VALUE_GROUP_OF = {t: g for g, ts in groups.items() for t in ts}

        cal, grades_ns, _conv_ns, uix = h.build_panels(latest)
        records, _cov = cg.load_tone_records(list(h.UNIVERSE))
        comp = cg.completed_from_panels(
            cal, list(h.UNIVERSE), h.LAST_ANALYST_PANELS, records,
            ctrl_grades=grades_ns)
        if not comp["stance_check"] or comp["ctrl_match"] is not True:
            raise RuntimeError(
                f"extra-name control check failed for {ticker} "
                f"(stance_check={comp['stance_check']}, "
                f"ctrl_match={comp['ctrl_match']})")
        grades, conv = comp["C5-V3"][0], comp["C5-V3"][1]
        votes = comp["C5-V3"][2]
        ap = h.LAST_ANALYST_PANELS
        j = uix[ticker]
        row = len(cal) - 1

        def letter(r):
            return h.GRADES[3 - int(grades[r, j])]

        def stance(mat, r):
            v = float(mat[r, j])
            return int(v) if np.isfinite(v) else 0

        def grade_row(r):
            sent_r = stance(comp["s_st"], r)
            vv = float(votes[r, j])
            vv = vv if np.isfinite(vv) else 0.0
            # Pre-veto ordinal, same thresholds as grade_stances_gen
            # (mirrors build_grades_snapshot._pre_veto_ord).
            pre = 0
            if vv >= 0.5:
                pre = 1
            if vv >= 2 or (sent_r == 1 and vv >= 1):
                pre = 2
            if sent_r == 1 and vv >= 2:
                pre = 3
            capped = int(grades[r, j])
            return {
                "grade": letter(r),
                "conviction": round(float(conv[r, j]), 3),
                "stances": {
                    "fund": stance(ap["fund_stance"], r),
                    "value": stance(ap["value_stance"], r),
                    "rot": stance(ap["rot_stance"], r),
                    "sent": sent_r,
                },
                "veto_cap": {2: "A", 1: "B"}.get(capped)
                if capped < pre else None,
            }

        now = grade_row(row)
        prior = grade_row(row - 1) if row >= 1 else None
        now_g = now["grade"]
        prev_g = prior["grade"] if prior else now_g
        veto_cap = now["veto_cap"]
        conviction = now["conviction"]
        # Grade-change WHY (Ani approved 2026-12-22): prior completed
        # session vs today, explanation only.
        from grade_change_why import grade_change_why
        why = grade_change_why(prior, now)
        reasons, _date = gr.build_reasons(
            cal, list(h.UNIVERSE), records, h.load_history,
            {ticker: (now_g, conviction)})
        return {
            "ticker": ticker,
            "grade": now_g,
            "conviction": conviction,
            "prior_grade": prev_g,
            "grade_change_why": why,
            "action": cg._transition_action(
                prev_g in ("A", "A+"), now_g in ("A", "A+")),
            "stances": now["stances"],
            "veto_cap": veto_cap,
            "reasons": reasons.get(ticker, {}),
        }
    finally:
        for k, v in saved.items():
            setattr(h, k, v)


def apply_extra_names(daily_grades, latest):
    """Append each extra name's engine-graded entry to daily_grades
    (replacing any existing entry). Returns {ticker: entry}.
    Failure is loud: the caller writes nothing, so a stale or
    missing grade never ships silently."""
    results = {}
    for ticker in EXTRA_NAMES:
        entry = _grade_extra(ticker, latest)
        daily_grades[:] = [e for e in daily_grades
                           if e["ticker"] != ticker]
        daily_grades.append(entry)
        results[ticker] = entry
    return results
