---
id: mistake-pattern-checker
title: Mistake-pattern checker (logging only)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: interval
  timezone: America/New_York
  at: 2026-12-09T11:02:09
  every: 30m
delivery:
  - chat_id: REDACTED
metadata:
  tags: [cron:automatic-interval-anchor]
  predicted_connector_permissions:
  - connector: plaid
    method: investments-holdings
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false}'
  presentation_locale: en-US
---
Standing logging-only checker Ani approved on Dec 9, 2026: flag trades/positions that repeat documented mistake patterns from his November 2026 lifetime trade-history reconstruction. It NEVER changes a live trading rule, grade, decision level, or position, and never trades.

Each run:
1. Gate: work in America/New_York. If it is not Mon-Fri, or local time is before 07:00 or after 22:00, end silently.
2. Run: python3 ~/workspace/.jarvis/idea-executions/59f7e7f1-309b-4396-bc72-4ddfbf0f5349/scratch/mistake_pattern_checker.py — the script fetches fresh Schwab holdings through Plaid itself (read-only), checks them against the three encoded patterns in patterns.json in the same directory, appends any flag to flag-log.md there, and keeps its own dedupe state (an already-flagged match stays silent; a third sighting of the same match is raised once more).
3. If the script output contains one or more "NEW FLAG" lines, send Ani ONE short message in the main chat per flag: the pattern name, what matched (ticker, account, size), and the one-line historical figure after the "||" in that line. Keep each flag to a few lines. If the output says "NO NEW FLAGS", send nothing at all.
4. If the script errors (e.g. Plaid read fails), end silently — do not send Ani an error message; the next run retries.
