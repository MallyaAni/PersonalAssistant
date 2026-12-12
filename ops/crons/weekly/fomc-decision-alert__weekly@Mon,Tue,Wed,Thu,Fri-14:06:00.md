---
id: fomc-decision-alert
title: FOMC decision alert
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: weekly
  timezone: America/New_York
  time: 14:06:00
  dow: [Mon, Tue, Wed, Thu, Fri]
timeout_secs: 900
delivery:
  - chat_id: REDACTED
metadata:
  originating_chat_context_json: '{"origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device":"app-audio","device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7","voice_call_id":"97AD6F27-E230-4023-9002-C3D1D844AEBE"}'
  presentation_locale: en-US
---
FOMC decision alert for Ani. Runs weekdays at 14:06 ET; rate decisions land at 14:00 ET on FOMC decision days.

1. Determine whether TODAY is an FOMC decision day. Read the catalyst calendar at ~/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/catalyst_calendar.json and check its guard_events for an fomc entry whose decision date is today (America/New_York). If the calendar does not cover today's date, fall back to the Federal Reserve's published meeting calendar via web search. If today is NOT a decision day, end quietly — send nothing to chat.
2. If the decision printed at 14:00 today: fetch the decision (hold / hike / cut and by how much, the new target range, dissent count if reported) and what was expected going in (consensus / futures-implied). Cross-check against two sources (the Federal Reserve statement itself plus a news source); never alert with an unverified decision. Context: Chair Warsh gives no forward guidance and statements/pressers are shortened — report the decision and the reaction; do not invent a signalled path.
3. Fetch the immediate reaction (first minutes after 14:00): SPY and QQQ move since just before 14:00, VIX level/change, 10-year yield move if readily available, and IREN's move.
4. Deliver ONE alert to the main chat, maximum 4 short lines: (line 1) the decision vs expected, called plainly; (line 2) the market reaction — QQQ/SPY direction and size, VIX; (line 3) what it means for IREN and her key levels today (use live values); (line 4) note that FOMC is no longer a catalyst-guard event (test #89, 2026-12-02: the FOMC leg failed its backtest on the Warsh-regime sample and Ani removed it the same day) — no buy block attaches to this window; the decision is context only.
5. Rules: information only, no trade recommendations, no buy/sell language. FOMC is NOT a catalyst-guard event since 2026-12-02 (test #89) — it is context only, like CPI/jobs/PPI; never describe the day or its window as guarded or suppressed. If the decision cannot be verified within the run, say so in one line rather than guessing.
