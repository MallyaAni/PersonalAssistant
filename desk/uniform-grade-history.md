# Uniform grade history — dashboard/desk display (2026-12-31)

Ani Dec 31, 2026: daily backfill every stock; chart marks ONLY at
grade-change dates, new grade letter only — no grade strip/blocks.

Both surfaces (Stock Dashboard artifact + DeepMatter desk, shared
compose/markers.ts) read grade_actions_uniform.json: uniform DAILY
current-formula backfill, 57 tickers x 1065 days, 2022-10-03..2026-12-30,
current frozen formula recomputed point-in-time, with-tone variant,
independently recomputed 0 mismatches. Stored as transitions only —
first day + each change = 984 entries (57 firsts + 927 changes) — so
chart grade markers are exactly the change dates (IREN 3, CRDO 35,
NVDA 17), labelled "uniform daily current-formula backfill".
No Desk-baseline splice and no Desk-transition chart overlay: the
daily series covers every date under today's formula; Desk transitions
still drive board/Today/last-change text, not chart markers. Sleeve
trade markers remain, enriched with the grade in force. Frozen
historical letters (grade_actions_daily.json) untouched, record only,
not displayed. EOD chart PNGs carry no grade series.
Builder: scripts/build_uniform_grade_history.py.
Data: desk/uniform-grade-history.json (+ goals grade_actions_uniform.json).
Contamination unchanged: tone hindsight, survivorship universe, formula
tuned on these names/years. Display/mechanics use only, not selection
evidence. No live formula/rule change, no positions in this change.
