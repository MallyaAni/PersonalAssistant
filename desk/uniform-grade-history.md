# Uniform grade history — dashboard/desk display (2026-12-29, for Claude review)

Audit finding: chart historical grade chips (dashboard artifact + DeepMatter desk,
shared compose/markers.ts) came from grade_actions_daily.json — frozen letters
mixing several formula eras (41.9% of cells differ from current formula).
Recent post-baseline chips come from the Desk tracker live record.

Change: both surfaces now read grade_actions_uniform.json (57 names x 54 resets,
2022-10-03..2026-12-23, current frozen formula recomputed point-in-time,
with-tone variant). Chips labelled "uniform current-formula backfill" in
reason/source and chart legend ("history: uniform current-formula backfill;
recent: live record"). Frozen file untouched, kept as record; each uniform
row also carries grade_frozen_historical for comparison. Sleeve-marker
enrichment now uses latest reset on/before trade date. EOD chart PNGs carry
no grade series (price/zones only) — nothing to update there.
Builder: scripts/build_uniform_grade_history.py. Data: desk/uniform-grade-history.json.
Contamination unchanged: tone hindsight, survivorship universe, formula tuned
on these names/years. Display/mechanics use only, not selection evidence.
No positions in this change. Claude: please check markers.ts merge/baseline
logic and parity for mistakes.
