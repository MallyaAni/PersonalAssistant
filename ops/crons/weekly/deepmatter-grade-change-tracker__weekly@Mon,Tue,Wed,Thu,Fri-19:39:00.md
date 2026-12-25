---
id: deepmatter-grade-change-tracker
title: Desk grade-change tracker (close-based snapshot)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: weekly
  timezone: America/New_York
  time: 19:39:00
  dow: [Mon, Tue, Wed, Thu, Fri]
timeout_secs: 3600
delivery:
  - chat_id: REDACTED
metadata:
  tags: [cron:flexible-time]
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
Desk grade-change tracking for Ani. SOURCE CHANGED 2026-11-24 at Ani's direction: this tracker no longer reads the deep-matter.com website (its displayed grades lagged by days and disagreed with the daily computation — e.g. on 2026-11-23 the site showed IREN B and ORCL A+ on Nov 20 data while the close-based desk had IREN C and ORCL B). The tracker now reads the local close-based snapshot — the same C5-V3 completed-grades snapshot that feeds the dashboard and picking, computed daily by the 16:10 ET grades run. One grade source everywhere.

TRACKED TICKERS (32): ORCL, CRWV, IREN, MU, NVDA, MSFT, AAPL, AMAT, NBIS, APLD, CIFR, WULF, CORZ, AVGO, META, GOOGL, AMD, PLTR, WDC, STX, SNDK, TSM, ASML, LRCX, KLAC, SNPS, CDNS, ETN, CRDO, COHR, ANET, ARM.

STATE FILES (under the goal's hidden_files; folder name kept for history continuity):
- ~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/deepmatter-tracking/latest.json — the last confirmed snapshot: {captured_at, desk_as_of, source, grades: {TICKER: grade}, rows: {TICKER: frozen factor row}, changes: [...]}. The baseline was re-set from the local snapshot on 2026-11-24 (grades as of the 2026-11-23 close). Factor rows (grade/conviction/stances/veto_cap/prior_grade/grade_change_why) were added 2026-12-24 after the MU why-unavailable incident: letters alone cannot explain a change when an input revision rewrites the builder's recomputed prior.
- Append each run's snapshot as one JSON line to snapshots.jsonl in the same folder. Legacy letters-only lines remain valid history.

PROCEDURE (deterministic script since 2026-12-24 — do NOT hand-compare or hand-write state):
1. FRESHNESS CHECK first: read grades_as_of from ~/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/grades.json. It must be the most recent completed trading session (today's date on a normal weekday run; the prior session after a market holiday). If grades_as_of is older than that, the 16:10 snapshot run did not complete — message Ani once: "Grade tracker: the close-based snapshot is stale (as of <grades_as_of>) — no grade changes reported tonight." Do NOT run the script, compare, or update state on stale data, and do not retry in a loop.
2. Run exactly: python3 ~/workspace/goals/daily-end-of-day-stock-analysis/files/grade_tracker_snapshot.py
   It reads grades.json daily_grades for the 32 tracked tickers, compares against latest.json, computes each change's why from the FROZEN prior factor row (previous latest.json rows, falling back to files/h3-paper-trading/daily_grades_history.jsonl), writes latest.json + appends snapshots.jsonl with letters AND frozen rows/changes, carries+flags any missing tracked ticker, and prints one JSON result. If tone_stale is true in the result, the grades are still recorded; note stale tone in the run log only.
3. DELIVERY (narrowed by Ani 2026-11-17 — grades are treated as binary, A-band vs not): message Ani in the main chat ONLY about the script result's `reportable` changes (A-eligibility-line crossings, plus any IREN change; within-A-band and other non-crossing changes are recorded only). Format: header "Desk grade changes (close-based, as of <grades_as_of>):", then one line per reportable change "TICKER old → new — <why>", A-line crossings first and marked (e.g. "⬆ into A" / "⬇ out of A"), then the IREN line if it changed without crossing. Use the script's `why` verbatim — it is computed from the frozen prior capture, never from today's analyst reasons. NEVER write "why unavailable — prior factor data wasn't stored": a change in `held_legacy` (prior capture was letters-only with no frozen factors anywhere) is held from user delivery and logged internally only, because it cannot be distinguished from an input-revision artifact. No commentary beyond the why and one line if the change is on a name Ani holds or has options on (IREN). If `reportable` is empty, send nothing at all.
4. If the script exits non-zero or grades.json is missing/unreadable, message Ani once saying the grade check could not run and why; do not retry in a loop, and do not hand-write tracker state as a fallback.
