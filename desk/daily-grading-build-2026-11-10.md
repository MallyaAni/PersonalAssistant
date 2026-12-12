# Daily live grading — build record, 2026-11-10 (STOPPED at the fidelity gate)

**Directive (Ani, 2026-11-10 late-evening voice call, restated three times):**
live grading should be DAILY, as in her repo desk — the 20-session reset
sampling was the replication's shortcut, not her design. Build: every
grades refresh also computes each name's completed C5-V3 grade as of the
latest close; charts draw markers from daily grade transitions (new daily
actions file); dashboard wired to daily only after the fidelity gate
(daily grades reproduce the adopted C5-V3 reset history 54/54 at all 52
resets) and the existing control gates pass; on failure the dashboard
stays on the reset history.

**Outcome: NOT SHIPPED.** The control gates pass; the fidelity gate
FAILS on the live panel path (41 of 2,808 reset cells). Root cause found
and a fix proven offline (2,808/2,808), but the fix edits
`h3_paper_update.build_panels` — the frozen H3 benchmark track's engine
file, shared by every track — so it was NOT applied under this build's
mandate. The dashboard remains wired to the reset history
(grade_actions_history.json / grade_markers.json), untouched. No
pipeline code, cron, or dashboard file was modified. Decision needed
from Ani (see "Decision needed" at the end).

## Gate results (live panel path, run 2026-11-10 ~22:20 ET)

Panel source tested: exactly what the live snapshot computes every
refresh — `h3_paper_update.build_panels(latest)` +
`completed_grades.completed_from_panels` with the live DeepSeek tone
layer (tone_layer_deepseek/, post-pickup; latest close 2026-11-10).

- Control gate 1 — analyst stance check (recomputed stances vs stored):
  **PASS**.
- Control gate 2 — completed-grades CTRL reproduces build_panels' own
  no-sentiment grades exactly: **PASS**.
- Fidelity gate — daily panel sampled at the 52 adopted resets vs
  grades_completed_history_deepseek.json (C5-V3): **FAIL — 2,767/2,808
  cells match; 41 mismatches** (full list in the appendix). Resets
  affected run 2024-02-09 → 2026-08-31; the most recent reset
  (2026-10-27) matches 54/54, which is why the #47 adoption verification
  (last-reset only) did not catch this.

Daily-panel context (same run): CRWV 44 A-days in 7 episodes — identical
to tests #48/#49. IREN **6 A-days** (2025-11-11, 11-19, 11-20, 11-21,
11-24, 11-25, all grade A) — tests #48/#49 and the adopted record say
IREN has ZERO A-days under daily completed grading. Had this shipped,
the IREN chart would have drawn a Buy marker in November 2025 that the
adopted system never produced.

## Root cause (proven, not hypothesised)

Stance-by-stance diff of the live panels against the grading-test
panels (the #41/#46/#48 machinery) over all 1,029 shared sessions from
the anchor: fundamental, technical, rotation and sentiment stances are
**cell-identical (0 diffs)**. Only the **value analyst** diverges:
1,414 stance cells differ, and 876 C5-V3 grade cells differ at daily
resolution.

Input diff (CLOSE, TTM revenue, price/sales): cell-identical between
the two paths. Shares outstanding (SH_OUT) differs only in NaN
placement: 5,252 cells where the live path has a value and the grading
test has NaN — with zero value differences where both are present.

The mechanism, in the code:

- In `grading-system-test-2026-11-08.py` (the validated panel source),
  the per-ticker loop fills SH_OUT **after** a `if not qs: continue` on
  tickers with no parsed EDGAR quarters — so those tickers never get a
  shares fill at any session. The no-quarters set is: QQQ, CIFR, NBIS,
  TSM, ASML, SCHD, UNH, SLB, XLE.
- In `h3_paper_update.build_panels` ("copied from grading test"), the
  shares fill was restructured into its own block that runs for every
  ticker regardless of quarters. Three of the no-quarters tickers are
  value-eligible (AI side) AND have shares data — **CIFR, NBIS, ASML**
  — so in the live panels their market cap (shares × close) is finite.
- Market cap feeds `size_groups()` inside the value analyst's
  cheapness blend. With CIFR/NBIS/ASML in the eligible cap set, the
  size-bucket assignment and bucket medians shift for **every** name,
  which moves value scores/ stances for unrelated names (STX, ETN,
  GOOGL, NVDA, ANET, AMAT, AAPL, MU, SNDK, SNPS, WDC, IREN, CRWV…)
  wherever a name sat near a bucket median — a diffuse, windowed
  divergence (worst in 2024, recurring whenever those caps are
  mid-pack), exactly matching the observed mismatch pattern.

Everything else in the chain is verified identical: EDGAR caches
byte-identical (md5) between the two data dirs; both paths read the
same price cache; the value-block code, `build_shares`, `rank_blend`,
`opinion` are textually identical.

## The fix (proven offline; NOT applied)

In `build_panels`, fill SH_OUT only for tickers that have parsed
quarters — i.e. restore the grading test's skip rule. Verified
2026-11-10 by rebuilding the value analyst from the live inputs with
that one rule changed and feeding the corrected panels through
`completed_grades.completed_from_panels`:

- Fidelity: **2,808/2,808 (54/54 × 52 resets), zero mismatches.**
- IREN daily A-days: **0** (matches #48/#49 and the adopted record).
- CRWV daily A-days: **44 in 7 episodes** (unchanged — matches #48).

Blast radius, stated plainly:

- `build_panels` is the H3 benchmark track's engine. Its internal H2
  (no-sentiment CTRL) grades also carry the defect: CTRL computed with
  the corrected value panel differs from build_panels' current grades
  in 734 historical cells. The fix therefore changes the H3 engine's
  value analyst too — restoring it to the validated replication it is
  registered as running, but changing the engine file of a frozen
  track. The H3 ledger/status are NOT affected (no reset has occurred
  since the track's Nov 9 start; the first is Nov 24), and the
  snapshot's CTRL control check passes again after the fix because
  both sides derive from the same corrected panels.
- The same panels feed the C5-V3 forward paper track (first reset
  Nov 24 — nothing computed from them yet beyond the record) and the
  snapshot's risk display (value stance/score are risk features,
  evaluated at the last reset; grades at the last reset are unaffected,
  risk features would need a re-check after the fix).
- The #47 adoption's served snapshot (last reset) is unaffected:
  2026-10-27 matches under both panel versions.

## What is ready to execute the moment the fix is authorised

Everything else in the daily-grading design was validated tonight:

- The daily panel computes in ~11 s per refresh (build_panels ≈ 9.7 s,
  completed_from_panels ≈ 0.9 s) — no runtime obstacle to adding it to
  the snapshot crons as a step after build_completed_actions.py.
- Snapshot change (designed, not applied): grades.json gains
  `grades_as_of` + a per-name `daily_grades` block (grade, conviction,
  prior-session grade, transition action) from the panel row the
  snapshot already computes; all reset fields stay.
- New builder (designed, not applied): `build_daily_actions.py` —
  recomputes the panel, re-runs both control gates AND the fidelity
  gate (hard-stop, write nothing on failure), simulates the daily
  sleeve (run_grade semantics on daily grades) for occupancy, and
  writes `h3-paper-trading/grade_actions_daily.json` +
  `grade_markers_daily.json` (Buy = sleeve entry session / per-name
  transition into A, Sell = held name drops below A, Hold = sleeve
  holds at grade-change sessions; Trim never fires, as in the reset
  convention). The reset-based grade_actions_history.json /
  grade_markers.json stay untouched as the record.
- Dashboard wiring (designed, not applied; goes through the artifact
  builder per the space's AGENTS.md): privileged paths for markers +
  actions history point at the daily files; deriveHistoryMarkers
  adapted to daily (Buy arrow at the first session of each
  occupancy-Buy streak, Sell at streak end, grade label at grade
  changes); grades panel leads with the daily grades dated by
  `grades_as_of`, reset info demoted to a secondary line (paper tracks
  remain reset-based).

## Decision needed

Authorise the one-rule fix in `h3_paper_update.build_panels` (fill
SH_OUT only when the ticker has parsed EDGAR quarters — the grading
test's behaviour, proven to reproduce the adopted history exactly),
accepting that it also corrects the H3 benchmark engine's value
analyst before its first forward reset (Nov 24), or direct an
alternative. Until then: dashboard stays on the reset history, live
grading stays reset-sampled, and this build does not proceed.

---

## Completion — AUTHORISED AND SHIPPED (2026-11-10, ~22:24–22:40 ET)

**Authorisation:** Ani, 2026-11-10 22:23 ET — "Authorise the fix and
finish the daily-grading build." Executed end to end the same evening;
register entry #50.

### The fix (applied)

One rule in `h3-paper-trading/h3_paper_update.py` `build_panels`: the
shares fill is now `sh = build_shares(t) if qs else None` (plus an
explanatory comment) — SH_OUT is filled only for tickers with parsed
EDGAR quarters, restoring the grading test's `if not qs: continue`
skip rule. Nothing else in the function changed. File md5
b5d9f0bf4d8841f7a4817392aa751ef6 → 8b8e9097937e6bd15ea0e3b0d382bea0.

### Gates re-run on the live panel path (post-fix, all PASS)

- (a) Analyst stance control check: **PASS**.
- (b) Completed-grades CTRL reproduces build_panels' no-sentiment
  grades exactly: **PASS**.
- (c) FIDELITY: daily panel sampled at the 52 adopted resets vs
  grades_completed_history_deepseek.json (C5-V3): **2,808/2,808,
  zero mismatches** (was 41 mismatches pre-fix).
- (d) IREN daily A-days: **0**. CRWV daily A-days: **44 in 7
  episodes** (unchanged, matches #48/#49).

### Snapshot (daily block live)

`build_grades_snapshot.py` now also writes top-level `grades_as_of`
and a per-name `daily_grades` block (grade, conviction, prior-session
grade, transition action via completed_grades._transition_action),
plus a `daily_grades_note`; all reset fields unchanged. Full refresh
run 2026-11-10 22:26 ET: grades_as_of **2026-11-10**, 54 daily
grades, tone pickup ok (0 new releases), tone_stale=false,
tone_updated_at 2026-11-10T22:26:18-05:00. Daily grades at the
2026-11-10 close: **IREN C** (conviction −0.737, prior B, Wait);
**CRWV B** (1.596, prior B, Wait); A/A+ names: MU A+ (Hold), SNDK
A+ (Hold), STX A (Hold), WDC A (Hold).

### Daily actions builder (new)

`files/build_daily_actions.py` — recomputes the panel, re-runs both
control gates AND the fidelity gate AND an IREN-A-days==0 gate as
hard stops (writes nothing on failure), simulates the daily sleeve
(run_grade semantics on daily grades) for occupancy, and writes
`h3-paper-trading/grade_actions_daily.json` +
`grade_markers_daily.json` (+ `grade_actions_daily_validation.json`).
First run: 8/8 validations PASS. Actions: 1,031 sessions × 54 names
= 55,674 rows; transition counts Buy 273 / Hold 6,669 / Sell 269 /
Wait 48,463; occupancy counts Buy 5,924 / Hold 1,018 / Sell 12 /
Wait 48,720. Markers: **35 total — Buy 13, Hold 10, Sell 12, Trim
0**; IREN has no markers. Daily sleeve: 13 intervals (AVGO → KLAC →
AVGO → NVDA → WDC → NVDA → KLAC → GOOGL → LLY → CLS → STX → MU →
SNDK open from 2026-08-17).

### Cron wiring

`grades-snapshot-refresh-am` and `grades-snapshot-refresh-pm` both
updated (complete bodies, verified by read-back): the run order is
now 1) build_grades_snapshot.py, 2) build_completed_actions.py,
3) **build_daily_actions.py** (new), 4) build_zones_trendlines.py,
and the post-run verification also checks the two daily files'
timestamps. Schedules unchanged (Mon–Fri 07:39 / 19:39 ET). All other
instructions preserved verbatim.

### Dashboard wiring + verification (production, by the builder)

The stock-dashboard space now reads markers + actions history from
the DAILY files (the reset files remain on disk as the record, no
longer served); marker derivation is daily (Buy arrow at the first
session of each occupancy-Buy streak, Sell at the streak close,
grade letter only where the grade changes, Holds as the daily
markers file writes them, Trim never); the grades panel leads with
the daily grades headed by the grades-as-of date, with last-reset
names / risk / next reset demoted to a secondary section. Standing
rules preserved (live-strategy-only, terse text, no chart tooltip
box, no 9-EMA in text, #35 panel and paper trackers unchanged).

Production verification after a refreshDashboard run (56 updated,
0 failed):
- getDashboard serves `dailyGrades` for all 54 names with
  `gradesAsOf` = **2026-11-10** and the daily-grades note; **all 54
  served daily grades match grades.json exactly** (detailed
  spot-checks: IREN C/−0.737/prior B/Wait, CRWV B/1.596, MU A+/3.338
  Hold, ORCL B/0.482, NVDA C/−0.886, STX A Hold, SNDK A+ Hold,
  WDC A Hold). toneStale=false (no stale chip); reset fields,
  catalyst guard, #35 track ($10,025.34, INDEX) and C5-V3 track
  unchanged.
- getTickerDetail: **IREN gradeMarkers = [] — zero markers, no Buy
  anywhere.** CRWV: 14 markers, all sourced from
  grade_actions_daily.json (Buy at each A-streak start, e.g.
  2026-02-17 label A; Sell at each streak close, e.g. 2026-03-03).
  MU: 25 markers — derived streak arrows merged with the daily
  sleeve markers (Buy 2025-10-15, Hold 2026-07-22, Sell 2026-08-17
  rotating into SNDK), no duplicates, labels only on grade changes.
  No Trim markers anywhere; no marker cites the old reset files.
- The edit builder's rendered-board verification (on a copy of
  production data) confirmed the grades panel renders the daily
  grades first under the Nov 10, 2026 as-of heading.

### Post-fix side checks

- Risk display: computed for all 54 names at the last reset
  (2026-10-27), risk_error null. IREN identical to the adoption
  baseline (pred vol 84.7%, P(drawdown) 70.4%). One estimate moved:
  MU P(drawdown worse than 15%) 32.4% vs 32.2% in the adoption
  record — the corrected value analyst's stance/score features at
  the last reset shift that single logistic input slightly; the
  reset grades themselves are unchanged (fidelity gate) and the
  risk model is untouched.
- C5-V3 paper track: `c5v3_paper_update.py` runs as a clean
  pre-start no-op (exit 0; "no new trading day… ledger through
  2026-11-23"). No paper-track reset was run; H3, C5-V3 and #35
  tracks remain reset-based and their logic is unchanged.

### Protected artefacts — before/after md5 (ALL byte-identical)

| Artefact | md5 (before = after) |
|---|---|
| H3 ledger.csv | 107fd68735a640dba347c2a0e35a254d |
| H3 status.json | 544acb96ffa2f445b21d4e330609d594 |
| #35 challenger ledger.csv | dad223c0c0f86829012fd1fad6640511 |
| #35 challenger status.json | 20bef8d799388f47eefb6c13d0f3e5ac |
| #45 armb_forward.py | 55bfe44e6cffbe26ecef105135547f49 |
| #45 armb_build_extension.py | 545c788d19ff28322440f3deb3d725b6 |
| grade_actions_history.json (record) | 79d1f41bfb56dd398439a955cdc2a761 |
| grade_markers.json (record) | 01b499281443483592da233e0b862468 |
| grades_completed_history_deepseek.json | 1a99fcce7d0f998a91389eb0ca642231 |
| tone_layer/ aggregate (1,034 files) | 662ba13299fafe3fc4b4188e5ed17450 |

Changed/created by this build: h3_paper_update.py (the fix),
build_grades_snapshot.py (daily block), grades.json (regenerated),
build_daily_actions.py (new), grade_actions_daily.json,
grade_markers_daily.json, grade_actions_daily_validation.json
(all new), the two snapshot-refresh cron bodies, and the dashboard
space's data wiring. Incidents during execution: none.

## Appendix — all 41 fidelity mismatches (live panel vs adopted history)

| Reset | Ticker | Live panel | Adopted history |
|---|---|---|---|
| 2024-02-09 | ETN | A | A+ |
| 2024-02-09 | NVDA | A | A+ |
| 2024-02-09 | STX | A+ | A |
| 2024-03-11 | GOOGL | C | B |
| 2024-03-11 | STX | B | C |
| 2024-04-09 | STX | B | C |
| 2024-05-07 | STX | B | C |
| 2024-06-05 | STX | B | C |
| 2024-07-05 | ETN | C | B |
| 2024-08-02 | ETN | C | B |
| 2024-08-02 | STX | B | C |
| 2024-08-30 | ETN | C | B |
| 2024-08-30 | STX | A | B |
| 2024-09-30 | GOOGL | B | C |
| 2024-09-30 | ETN | A | A+ |
| 2024-09-30 | STX | A | B |
| 2024-10-28 | ETN | B | A+ |
| 2024-10-28 | STX | A | B |
| 2024-11-25 | ANET | A | B |
| 2024-11-25 | GOOGL | A | C |
| 2024-11-25 | ETN | B | A+ |
| 2024-11-25 | AMAT | C | B |
| 2024-12-24 | ANET | A | B |
| 2024-12-24 | ETN | B | A+ |
| 2025-06-20 | ANET | C | B |
| 2025-06-20 | AMAT | C | A |
| 2025-08-18 | GOOGL | A+ | C |
| 2025-09-16 | STX | A+ | A |
| 2025-10-14 | AAPL | C | B |
| 2025-10-14 | STX | A+ | A |
| 2025-11-11 | IREN | A | C |
| 2025-12-10 | IREN | B | C |
| 2025-12-10 | CRWV | B | C |
| 2025-12-10 | AMAT | C | B |
| 2026-01-09 | IREN | B | C |
| 2026-01-09 | CRWV | B | C |
| 2026-04-08 | WDC | A | A+ |
| 2026-08-03 | SNPS | B | C |
| 2026-08-03 | MU | B | A |
| 2026-08-03 | SNDK | A | A+ |
| 2026-08-31 | WDC | A+ | B |

Diagnostics (scratch, /tmp): fidelity_probe.py, diag_panels.py,
diag_inputs.py, diag_fix.py, fidelity_mismatches.json — rerunnable;
the panel builds take ~10–20 s each.
