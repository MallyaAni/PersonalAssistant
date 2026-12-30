# Test #143 — Grade evidence, split-corrected, memory removed, board-relative

Registered 2026-12-29 (ET), before any Test #143 grade letter or return
was computed. Ani delegated the call; destinations stay Hold until this
test passes (decisions-2026-12-29). Claude proposed this test; Buddy runs
it; row-level output goes to Claude for independent recompute (Ani
2026-12-29: Buddy backtests are not trusted alone). One run. No live
change from the result alone — adoption is Ani's decision.

## Question

Does the current live grade (C5-V3 as of 2026-12-29: technical analyst
removed Dec 10, per-ticker valuation Dec 15, split-corrected market cap
Dec 29, no-value-data capped at B Dec 29), regenerated point-in-time at
the Test #141 resets, rank forward returns once memory names are removed
and returns are measured against the same-date board — i.e. is "grade A
or better" a proven reason to name a rotation destination?

Disclosed basis difference vs #141: #141 graded the frozen adopted
history (pre-Dec-10/15 configuration, split-broken caps). #143 grades
today's live configuration with split-corrected caps over the same
resets. This is the grade a destination rule would use now; it is not a
pure one-variable rerun of #141, and the report must say so.

## Sample (frozen)

- Resets: the 54 recorded resets in
  `grades_completed_history_deepseek.json` (2022-10-03 → 2026-12-23,
  every 20 sessions). A reset is used only if its full 20-session
  forward window exists in the price cache; incomplete resets excluded
  and listed.
- Universe: the 54-name recorded universe of that file. Names with no
  price at reset or reset+20 (pre-IPO) are skipped and counted.
- Memory names removed from ALL legs (buckets, board mean, baselines):
  MU, SNDK, STX, WDC. (DRAM is not in the 54-name universe.)
- Grades: regenerated with `desk/h3_paper_update.build_panels`
  (value_basis="live", split-corrected share basis) +
  `desk/completed_grades.completed_from_panels` C5-V3, tone layer as
  loaded by `load_tone_records`. Grade letters at every reset are
  committed to `test-143/grade-letters.json` BEFORE any forward return
  is computed. Control gates stance_check and ctrl_match must pass or
  the test aborts with no result.
- Forward return: 20-session close-to-close, adjusted closes from the
  #141 price cache (`grade-bucket-live-prices.csv`) extended only if a
  needed date is missing (extension disclosed). Grade changes inside
  the window ignored.

## Primary number (one)

Per reset: mean board-relative return of A/A+ names minus mean
board-relative return of B/C names, where board-relative = name return
minus that reset's mean return over all included non-memory names.
Primary = mean of the per-reset spreads across resets (dates counted,
not rows), net of 0.10% rotation cost charged once to the A/A+ leg.
Stress: same at 0.25%.

## Baselines (dumb, all reported)

1. Holding / board: board-relative zero by construction; A/A+ leg vs 0.
2. QQQ: A/A+ mean excess vs QQQ and B/C mean excess vs QQQ, per reset.
3. Shifted dates: same grade letters shifted ±5 sessions (letters from
   reset applied to returns starting 5 sessions earlier/later, board
   mean recomputed on the shifted window); primary must beat both
   shifts. Also label-shuffle within reset (1,000 shuffles, seed 143):
   primary percentile reported.

## Bar (pass = all)

(i) Primary (net 0.10%) > 0 with per-reset t ≥ 2.0.
(ii) Primary positive in both halves of resets (split by reset date).
(iii) Primary beats both ±5-session shifted-date versions.
(iv) A/A+ bucket mean board-relative > 0 (the destination leg itself
     beats the average name, not only B/C).
Stress cost 0.25% reported; sign flip under stress = fail (v).

## Kill criteria / honesty rules

- Control gate failure, missing tone coverage collapse, or grade-letter
  commit after returns = test void, reported as void.
- Regime split (QQQ 20-session forward sign) and vol split (reset-date
  trailing 20-session QQQ vol, median split) reported; a primary that
  is positive in only one regime/vol half is labelled regime-dependent
  even if the bar passes.
- Bucket table A+/A/B/C with n (rows and resets), monotonicity stated.
- Sample sizes: resets used, rows per bucket, skipped rows.
- Survivorship: universe chosen in 2026, AI-heavy; board-relative
  removes the universe-vs-market effect but not name selection.
  Sentiment tone was scored with hindsight knowledge of releases;
  disclosed, not repaired here.
- Max two versions of this registration; this is version 1. One run of
  the scoring script; a crash before any number prints may be fixed and
  rerun, disclosed. A printed number is the result.

## Hashes (filled at registration commit)

- This file, grade script, scoring script: sha256 recorded in
  `test-143/hashes.json` at each commit stage.
- Input files hashed: frozen history json, price cache csv,
  desk/h3_paper_update.py, desk/completed_grades.py, desk/share_basis.py.
