---
id: sunday-futures-open-note
title: Sunday futures-open note (6pm ET reopen)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: weekly
  timezone: America/New_York
  time: 18:15:00
  dow: [Sun]
delivery:
  - chat_id: REDACTED
metadata:
  tags: [cron:exact-time]
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
Sunday futures-open note for Ani (America/New_York). CME equity futures reopen Sundays at 6:00pm ET; this note fires ~15 minutes after the reopen. Ani asked for a market-open notification on Sundays too (2026-11-29) — his timing doctrine treats the Sunday futures open as a session window.

Do:
1. If tomorrow (Monday) is an NYSE holiday, send nothing.
2. Get the current NQ and ES futures % change vs Friday's settlement/close from a live source (finance search or a futures quote page). Note the time of the quote.
3. Send Ani ONE short message, maximum 3 lines: (a) NQ and ES % with direction; (b) the single most probable read for Monday's cash open for his held names (IREN, NBIS, and dad's QQQ) — gap up / gap down / flat, stated plainly; (c) any plan-changing headline since Friday's close, only if one exists.
4. Futures are execution/timing information only — closes still decide. Do not recommend trades off the futures print alone.
5. The broker overnight stock session runs Sun 8:00pm–Fri 4:00am ET and is already live (Ani corrected 2026-11-29: overnight opens at 8pm, not 9pm). The held-name level hooks are armed for the session from 8pm but currently stay silent overnight: their price feed (Yahoo) carries no overnight prints, so their freshness guard blocks stale prices from firing (verified 2026-11-29) — a programmatic overnight feed is a pending proposal, not yet wired. Nasdaq's own exchange overnight session (9pm) launches Sun Dec 6, 2026 inside that same window. This 6:15pm note stays futures-only.
