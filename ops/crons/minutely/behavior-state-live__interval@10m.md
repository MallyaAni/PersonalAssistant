---
id: behavior-state-live
title: 'Live behavior state (test #85) — IREN intraday'
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: interval
  timezone: America/New_York
  at: 2026-12-01T13:24:02
  every: 10m
delivery:
  - chat_id: REDACTED
metadata:
  tags: [cron:automatic-interval-anchor]
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
Live intraday behavior-state read for IREN (test #85, adopted for live use by Ani on 2026-12-01 — see files/experiment-register.md #85 adoption amendment). Work in America/New_York.

GATES — end silently unless ALL hold:
- Weekday Mon–Fri and the NYSE session is open today (use ~/hooks/scripts/market-calendar.sh logic / a holiday check; silent on NYSE holidays).
- Local time is between 09:35 and 12:15 ET. (The state is an open-window instrument; after 12:15 this job never speaks.)
- Today is a QUALIFYING day per the #85 definitions, which the logger script determines: premarket strength ≥ +3.0% vs the prior regular close AND prior close below the daily 21 EMA. If the script's provisional line for today does not show a qualifying day, end silently.

EACH RUN:
1. From ~/workspace/goals/daily-end-of-day-stock-analysis, run: python3 files/behavior-forward/behavior85_log_session.py — read today's PROVISIONAL line (state, RVOL 10:00 / 11:30, dip defended, confirmed-so-far).
2. Read hidden_files/behavior85_live_state.json (create if missing): {"date": "", "announced_1000": false, "announced_1130": false, "last_state": ""}. Reset it when the date differs from today.
3. Announce to Ani (ONE short message, max 3 lines — price/state + what it means + the decision mapping) ONLY when:
   - It is at/after 11:30 and announced_1130 is false: announce the resolved state (FADE / HOLD / HOLD_THIN) with its mapping — FADE: sell extensions, rebuy the VWAP reclaim; HOLD: do not fade, sell only at the structural walls (daily 21 EMA zone, then the $21 target shelf), rebuy at the defended premarket level; HOLD_THIN: same as HOLD, flagged lower confidence. Set announced_1130 and last_state.
   - The resolved state FLIPS after the 11:30 announcement (e.g. resolved HOLD at 11:30, then price loses the premarket level and the provisional read flips to FADE before 12:15): announce the flip once and update last_state.
   Otherwise send nothing.
   The 10:00 checkpoint is NEVER announced (Ani's actionable-only rule, applied 2026-12-06: a preliminary state is not tradable information). It is still evaluated and logged internally exactly as before — the step-1 logger run is unchanged, so test #85's forward logging keeps the 10:00 data point — and when the 10:00 read is in, set announced_1000 = true purely as an internal marker that the checkpoint was evaluated (legacy key name; it gates no message).
4. Save the state file. Never place trades, never edit the register or the logger, never announce the same checkpoint twice. Final trade decisions are Ani's; this job reports the model read only.
