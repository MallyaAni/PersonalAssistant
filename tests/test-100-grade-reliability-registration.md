# Test #100 — Grade reliability audit + candidate fix backtest

Registered 2026-12-10, at Ani's direction in chat: after IREN (grade C) was flat on Dec 10 while CRWV (A) fell −2.7% and SNDK (A) fell −4.8%, Ani directed "we need to fix this to be reliable", then scoped it: diagnose in the best possible way with backtests, no waiting for forward data.

## Framing (governs the whole test)

The grade is a close-based, multi-factor ranking (C5-V3: fundamental, technical, value, rotation, DeepSeek sentiment). It CANNOT be made into a reliable predictor of a single day's move — daily moves are news + beta. The fixable target is reliability at its real horizon: 10–20 sessions. This test diagnoses and fixes against that horizon, not Dec 10.

## Part 1 — Forward audit (diagnosis)

**Data (frozen, point-in-time).** Published daily grades from `h3-paper-trading/grade_actions_daily.json` (1,051 sessions, 2022-10-03 → 2026-12-09, frozen 54-name universe, per-name grade letter + conviction + adjusted close as published). Letters are as-published: hard veto through Dec 8, 2026; only the Dec 9 row carries the soft-veto restatement. Per-analyst stances/convictions come from the recomputed frozen panel (`build_panels` + `completed_from_panels`, same path as #92/#93 — stances are rule inputs, unaffected by the veto version). Never re-grade history with current rules; never touch `grades.json`, zones, or any live file.

**Audit.**
- Forward returns at 5 / 10 / 20 sessions per grade bucket (A+ / A / B / C), raw and market-adjusted (minus QQQ over the same window): n, mean, median, hit rate (forward > 0 and forward > QQQ), A/A+ minus C spread.
- Significance on the spread: per-date spread series (mean market-adj forward of A/A+ names minus mean of C names on the same date, ≥3 names each side), Newey–West t (lag = horizon), plus per-date win rate.
- Sub-periods: P1 2022-10-03–2023-12-29, P2 2024-01-02–2024-12-31, P3 2025-01-02–2026-12-09.
- Conviction check: same spread statistics for within-date conviction quartiles (top vs bottom) and the conviction IC (Spearman vs 10d/20d market-adj forward) — is the continuous conviction more reliable than the letter?
- Per-analyst: mean market-adj forward by stance (+1/0/−1) at 10d/20d, analyst-conviction IC, and a Fama–MacBeth regression of forward market-adj returns on the five stances (+ conviction) — which analyst predicts, which is noise.
- Breakdowns: brake regime (QQQ close below 200-day SMA or VIX prior close ≥ 30) on/off at the signal date; name groups Builders / Chips / Memory / neoclouds (Builders ex-COHR) / other.

**Reliability bar (frozen before the run).** The grade PASSES iff, over 20 sessions: (a) the A/A+ minus C mean market-adjusted spread > 0 with Newey–West p < 0.05; (b) per-date win rate (days the A/A+ mean beats the C mean) > 55%; (c) the spread is positive in ≥ 2 of 3 sub-periods. Otherwise FAIL. The 5d/10d figures are reported alongside; they do not change the verdict.

**Gates (before any result is read).** Panel `stance_check` + `ctrl_match` pass; recomputed soft-veto grades match production `C5-V3` from the same panel build exactly (internal-consistency gate for the paired backtest).

**GATE AMENDMENT (2026-12-10, found during the run — recorded before the audit numbers were read).** The pre-registered archive-fidelity gate (< 0.1% mismatches vs `grade_actions_daily.json`) CANNOT pass as written, and the reason is a data finding, not a script bug: (a) the Dec 10 00:14 rebuild of the archive restated the WHOLE history with the soft veto (archive SNDK Dec 8 now reads A, not the published B) — so the as-published hard-veto history no longer exists in that file, contra the registration's assumption that only the Dec 9 row was restated; (b) even the soft-veto recomputation mismatches the archive in 1,811/56,754 cells (3.19%), spread across all years (2022: 36, 2023: 406, 2024: 466, 2025: 369, 2026: 534) with symmetric letter transitions in both directions — panel vintage drift between the archive rebuild and this run, not a veto pattern. The archive letters remain valid for the Part 1 bucket audit (they are the history as it stands, disclosed as soft-veto restated), and the paired backtest is unaffected (both arms computed from the same panel build). The replacement gate is the production-consistency check above, which passes exactly.

## Part 2 — One fix, implemented as a candidate + paired backtest

**Fix selection (from the audit only).** Exactly ONE change, targeting the single weakest component the audit identifies (weakest analyst, the veto cap, the letter thresholds, or stale-analyst decay — whichever the numbers name). The fix is implemented in a separate test module under `files/test-100-grade-fix/`; it does NOT overwrite `completed_grades.py`, the snapshot builder, thresholds, veto rules, or any file the live system reads. The live system keeps running on current logic until Ani adopts a change.

**Backtest (paired, same frozen history).** Same 54-name panel, same dates, same costs:
- Bucket comparison: 20-session A/A+ minus C market-adj spread, candidate vs current (soft veto = live rule), same Newey–West treatment.
- Paired simulation in the #93 style: grade-gated equal-weight rotation portfolio, pool = A/A+ names at close t (excl. QQQ/SCHD/XLE), max 20%/name, remainder in QQQ, rebalance only on pool-membership or brake-state change at next adjusted open (opens from `test-93-opens-aligned.csv`), live brake (QQQ below 200-day SMA or VIX ≥ 30 → park in QQQ), costs 0/5/10/25 bps one-way, primary 10 bps. Paired daily spread (candidate − current), Newey–West t (lag 10) + split-sample sign consistency + Sharpe comparison.
- **Candidate bar (frozen).** The candidate earns a PROPOSAL to Ani iff ALL hold: (a) paired-sim total return at 10 bps beats current by ≥ 10pp; (b) paired daily spread Newey–West t ≥ 2; (c) candidate beats current in ≥ 2 of 3 sub-periods (costed); (d) the 20-session A−C spread improves vs current and stays positive with p < 0.05. Anything less is reported as numbers with a recommend-against / keep verdict.

**Scope.** RESEARCH ONLY. No live grade logic, veto, cron, dashboard, or alert changes, whatever the verdict. Adoption is Ani's separate decision.

**Scripts.** Audit: `files/test-100-grade-reliability-audit.py`. Fix + backtest: `files/test-100-grade-fix/`. Results: `files/test-100-grade-reliability-results.json` + `files/test-100-grade-reliability-results.md`.
