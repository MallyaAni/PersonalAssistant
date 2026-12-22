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
- ~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/deepmatter-tracking/latest.json — the last confirmed snapshot: {captured_at, desk_as_of, source, grades: {TICKER: grade}}. The baseline was re-set from the local snapshot on 2026-11-24 (grades as of the 2026-11-23 close).
- Append each run's snapshot as one JSON line to snapshots.jsonl in the same folder.

PROCEDURE:
1. Read ~/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/grades.json. Take the grades from its daily_grades list (ticker → grade) for the 32 tracked tickers, and note grades_as_of and tone_stale. Also keep each tracked ticker's prior_grade and grade_change_why from the same daily_grades row (the plain-language factor(s) that changed vs the prior completed session, Ani approved 2026-12-22 — the same why the dashboard and desk show).
2. FRESHNESS CHECK: grades_as_of must be the most recent completed trading session (today's date on a normal weekday run; the prior session after a market holiday). If grades_as_of is older than that, the 16:10 snapshot run did not complete — message Ani once: "Grade tracker: the close-based snapshot is stale (as of <grades_as_of>) — no grade changes reported tonight." Do NOT compare or update state on stale data, and do not retry in a loop.
3. Compare against latest.json. Every difference is a confirmed change — the snapshot is a computed file, not a scrape, so no second-read confirmation is needed. If tone_stale is true, record the grades anyway and note the stale tone in the run log only.
4. Save the new snapshot to latest.json ({captured_at: now, desk_as_of: grades_as_of, source: "local close-based snapshot (grades.json)", grades: {...}}) and append it as one JSON line to snapshots.jsonl. ALL changes are recorded in the snapshot regardless of whether they are reported. If a tracked ticker is missing from daily_grades, carry its previous grade and flag it missing in the run log.
5. DELIVERY (narrowed by Ani 2026-11-17 — grades are treated as binary, A-band vs not): message Ani in the main chat ONLY about reportable changes, defined as (a) a crossing of the A eligibility line — exactly one of the old/new grades is in {A+, A} (e.g. B → A, A → B, C → A+); moves within the A band (A+ ↔ A) are NOT reportable; and (b) ANY confirmed change on IREN, whatever the grades, because Ani holds it. All other confirmed changes (e.g. B ↔ C flips on names Ani doesn't hold) are logged in the snapshot only and are NOT messaged. Format when reporting: header "Desk grade changes (close-based, as of <grades_as_of>):", then one line per reportable change "TICKER old → new — <why>", A-line crossings first and marked (e.g. "⬆ into A" / "⬇ out of A"), then the IREN line if it changed without crossing. The <why> is that ticker's grade_change_why from grades.json, used ONLY when the row's prior_grade equals the old grade being reported (it explains that exact prior-session move); if grade_change_why is missing/null or prior_grade does not match the old grade, write "why unavailable — prior factor data wasn't stored" instead — never invent a reason from today's analyst reasons. No commentary beyond the why and one line if the change is on a name Ani holds or has options on (IREN). If there are NO reportable changes, send nothing at all.
6. If grades.json is missing or unreadable, message Ani once saying the grade check could not run and why; do not retry in a loop.
