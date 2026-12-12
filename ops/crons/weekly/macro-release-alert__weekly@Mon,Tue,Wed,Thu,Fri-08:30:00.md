---
id: macro-release-alert
title: Macro release alert (CPI / jobs / PPI)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: weekly
  timezone: America/New_York
  time: 08:30:00
  dow: [Mon, Tue, Wed, Thu, Fri]
timeout_secs: 900
delivery:
  - chat_id: REDACTED
metadata:
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
Macro release alert for Ani — CPI / jobs report / PPI mornings. Runs weekdays at 08:30 ET, at the usual 08:30 ET release time.

1. Determine whether TODAY is a release day. Read the catalyst calendar at ~/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/catalyst_calendar.json and check its context_only_events for today's date (America/New_York) with type cpi, jobs, or ppi. If the calendar file does not cover today's date (today is beyond its last entry), fall back to checking the official BLS release schedule via web search before concluding anything. If today is NOT a CPI / jobs / PPI release day, end quietly — send nothing to chat.
2. If a release printed at 08:30 today: fetch the ACTUAL figures (headline and core where applicable; for jobs: nonfarm payrolls, unemployment rate, and any big revision; for PPI: headline and core) and the pre-release consensus. Cross-check the actuals against two sources (e.g. a news-vertical search plus the BLS release text); if sources conflict on the headline number, keep checking until they agree — never alert with an unverified figure.
3. Fetch the immediate reaction, as of a few minutes after the print: Nasdaq-100 / S&P futures move since just before 08:30, QQQ pre-market move, VIX level/change, and IREN's pre-market move.
4. Deliver ONE alert to the main chat, maximum 4 short lines: (line 1) the release name + actual vs consensus, hotter/cooler called plainly; (line 2) the market reaction — futures/QQQ direction and size, VIX; (line 3) what it means for IREN / her open levels today (e.g. QQQ pressing toward or away from its 200-day SMA / rolling pivot — always compute the live values fresh: the 200-day from daily closes, the pivot from ~/workspace/goals/daily-end-of-day-stock-analysis/files/zones_trendlines.json; never quote a stored constant); (line 4, only if relevant) the December FOMC pricing shift if the print visibly moved it.
5. Rules: this alert is INFORMATION ONLY. CPI, jobs and PPI are NOT catalyst-guard events (Ani's final guard design, 2026-11-09) — never describe the day as guarded or suppressed, and never recommend a trade. No buy/sell language. If the actuals cannot be verified within the run, say so in one line rather than guessing.
