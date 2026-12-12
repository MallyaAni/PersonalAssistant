# Live snapshot basis fix — C5-EQ → C5-V3 (2026-11-10)

Ani's question ("Have you made sure that the live system contains the
best code?") found one mismatch: the #47 adoption build wired the live
snapshot grades to C5-EQ (equal analyst weights), but test #46's best
completed variant is C5-V3 — value analyst weight 3, the repo's own
installed ANALYST_WEIGHTS — +306.0% (gate PASS, not one-trade-dependent)
vs C5-EQ's +283.8%. The C5-V3 forward paper track also grades on V3.
Fix: one configuration everywhere.

## Changes
- `files/h3-paper-trading/build_grades_snapshot.py` — the snapshot now
  binds `comp["C5-V3"]` from `files/completed_grades.py` (the same code
  path as test #46; grading math untouched). `grades_engine` =
  "C5-V3 completed (DeepSeek tone)". Tone pickup, tone_stale fallback,
  catalyst guard incl. name_blocks, the risk display (still computed
  from the no-sentiment panels, unchanged), and the H3 paper block are
  functionally identical.
- `files/grades_completed_history_deepseek.json` — added
  `conviction_C5-V3` and `actions_C5-V3` (computed via completed_grades
  on the grading-test panels; validated: 0 grade mismatches vs the
  stored C5-V3 grades at all 52 resets; EQ convictions reproduced to
  5.0e-07). `completed_grades.extend_completed_history` now maintains
  the V3 conviction/actions at future resets alongside the EQ ones.
- `files/build_completed_actions.py` — chart actions/markers now build
  from the C5-V3 grades/convictions; the sleeve is validated against
  #46's saved C5-V3 costed trade list (AVGO → NVDA → STX → GOOGL →
  KLAC → WDC → SNDK open); the A-list cross-check is pinned to #46's
  C5-V3 panel (the #46 snapshot candidate is EQ-basis).
- Grades-snapshot-refresh crons (AM/PM) — descriptive text updated to
  C5-V3. The notes crons were NOT touched (read-only sweep scope); both
  still say "C5-EQ" in their tone-staleness sections — label only, the
  grades they read self-report C5-V3 (see sweep finding 1).
- EQ-basis outputs backed up in `files/`: `grades_eq.json`,
  `grade_actions_history_eq.json`, `grade_markers_eq.json`,
  `grade_actions_history_validation_eq.json`.

## Regenerated snapshot (2026-11-10 18:25 ET build)
- Engine "C5-V3 completed (DeepSeek tone)"; tone_stale=false,
  tone_updated_at 2026-11-10T18:24:52-05:00; last reset 2026-10-27.
- A-list at last reset — BEFORE (C5-EQ): MU A+, SNDK A+, COP A, CLS A+,
  META A, AMAT A, STX A, SNPS A, ETN A+, KLAC A (10 names).
  AFTER (C5-V3): MU A+ (Hold, conv 3.125), SNDK A+ (Buy, 3.002),
  CLS A+ (Buy, 2.617), META A (Buy, 2.234), ETN A+ (Buy, 1.614) — 5 names.
- Live informational A names at the 2026-11-10 close — BEFORE (EQ):
  SNPS, MU, STX, WDC, SNDK, AMAT. AFTER (V3): MU A+, STX A, WDC A, SNDK A+.
- IREN completed V3 grade: C at the last reset; across all 52 resets
  B×1, C×51, never A/A+ (the January 2026 A remains REC-only).
- Chart markers regenerated: 58 sleeve markers (was 59 on EQ);
  occupancy Buy 320 / Hold 45 / Sell 6.

## Dashboard validation (Ani's acceptance criterion)
1. Served grades payload vs the C5-V3 completed history at the last
   reset: 54/54 names compared, 0 grade mismatches. PASS.
2. Served chart markers match V3, not EQ, for AVGO (sleeve Buy
   2022-10-03 → Sell 2024-09-30, 26 markers; EQ ended Sell 2023-08-18),
   GOOGL (sleeve Buy 2025-04-23 / Sell 2025-05-21; EQ: none) and STX
   (sleeve Buy 2025-03-25 / Sell 2025-04-23; EQ: none). PASS.
3. Audit-probe render of the main board: see the inspection result
   recorded with this fix's delivery (grades header, V3 A-list, no
   stale chip, three tracker lines, strategy panel).
4. Ticker detail: IREN (grade C at reset, no markers — correct under
   V3; risk 84.7% fwd vol / 70.4% P(MDD)) and MU (A+ at reset; risk
   53.5% / 32.2%) return V3-basis grades + unchanged risk numbers. PASS.

## Consistency sweep (read-only; nothing else changed)
1. FINDING — both notes crons (premarket §9, EOD §6) still describe the
   live grades as "C5-EQ" in their tone-staleness sections. Label only;
   grades.json self-reports C5-V3. Fix = a one-line text update to each
   notes cron, outside this task's scope.
2. Dashboard strategy payload vs the #35 track DEFINITION.md /
   status.json: exact match ($10,025.34, regime INDEX, w 0, 1 session,
   judgement 2027-05-03). None found.
3. Notes crons' Buy/exit framework vs doctrine: conforms — trendline /
   level entries, EMAs context-only, zones context-only, guard scope
   elections/FOMC/own-earnings only, CPI/jobs/PPI context-only. None found.
4. Hook level sets vs latest pivots: the IREN hook's $20.20/$19.00 are
   the Nov-9-session pivots (S1/S2); the Nov-10 session (H 21.67,
   L 19.03, C 19.73) implies P $20.14 / S1 $18.61 / S2 $17.50 — one
   session stale, pending the EOD-cycle refresh already tasked with
   updating them. QQQ hook levels are saved levels by design.
   Watchlist hook: trendline-only triggers, zones context — conforms.
