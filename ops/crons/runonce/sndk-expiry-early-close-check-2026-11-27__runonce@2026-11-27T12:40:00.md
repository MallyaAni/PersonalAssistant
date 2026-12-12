---
id: sndk-expiry-early-close-check-2026-11-27
title: SNDK expiry / early-close check — Fri Nov 27, 12:40pm ET
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: runonce
  timezone: America/New_York
  at: 2026-11-27T12:40:00
delivery:
  - chat_id: REDACTED
metadata:
  tags: [cron:exact-time]
  originating_chat_context_json: '{"origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false}'
  presentation_locale: en-US
---
One-off early-close decision check for Friday Nov 27, 2026 — the market closes at 1:00pm ET today, so the regular 3:55pm pre-close check would fire after the close. This run replaces it for today only.

Check, in order:
1. SNDK expiring short calls (Schwab eConfirm, trade date Nov 25, account ending 855 / Individual …5855): SHORT 4x SNDK Nov 27, 2026 $75 calls (sold to open @ $1.28, after buying to close a prior 4 @ $1.77 the same day) and SHORT 4x SNDK Nov 27, 2026 $80 calls (sold to open @ $0.47). These expire TODAY. Ani holds 400 SNDK shares in that Individual account (755 total across accounts; the other 355 are in the Rollover and do not cover Individual-account calls). Fetch SNDK's live price. If SNDK is at or above $75, or within about $2 below $75 with the close approaching, send Ani ONE short live-alert-format message: price vs the $75 and $80 strikes, that the $75s are covered by his 400 Individual shares if assigned but the $80s are not covered in that account, and that any close-out/roll decision must happen before the 1:00pm ET close — final decision and execution are Ani's, never place trades. If SNDK is comfortably below $73, send nothing about the calls.
2. The usual close-based decision points for held names (IREN close below $11.21 fires the next 15% trim step; read levels fresh from zones_trendlines.json, holdings fresh from Plaid) — include a line only if a rule is on track to trigger on today's early close.
Keep any message to Ani's live-alert format: maximum 3 short lines. Log the run briefly in ~/memory/2026-11-27.md. This is a one-off; do not reschedule.
