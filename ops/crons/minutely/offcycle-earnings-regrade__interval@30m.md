---
id: offcycle-earnings-regrade
title: Off-cycle earnings regrade (universe prints → grade + delivery)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: interval
  timezone: America/New_York
  at: 2026-12-09T17:32:09
  every: 30m
timeout_secs: 1800
delivery:
  - chat_id: REDACTED
metadata:
  tags: [cron:automatic-interval-anchor]
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
OFF-CYCLE EARNINGS REGRADE — built Dec 9, 2026 at Ani's direction: when any company in the 56-name grading universe reports earnings, its grade must reflect the print immediately, not wait for the next 07:39 / 16:10 daily close run. (The Dec 1 CRDO fix was a manual rule for HELD names only; AVGO reported Dec 9 AMC, is not held, and nothing fired — that gap is what this job closes.)

Work in Ani's local time (America/New_York). Gate: run only Mon–Fri 07:00–22:00 ET; outside that window, end silently. Also end silently on NYSE holidays (use ~/hooks/scripts/market-calendar.sh if available).

Each run:
1. Run `~/workspace/goals/daily-end-of-day-stock-analysis/files/.venv-grades/bin/python ~/workspace/goals/daily-end-of-day-stock-analysis/files/offcycle_regrade.py` from the files/ directory.
2. The script prints a delivery block to stdout ONLY when a regrade delivery is due (a grade moved after a print, a first-time pending notice, or an unchanged-after-print closure). If it prints a block, send it to Ani VERBATIM as the run's message — one short message, max a few lines, with the new grade + conviction and the tone-stale flag when present. If stdout is empty, send nothing at all.
3. Diagnostics go to the script's stderr; a non-zero exit means unreadable inputs — log it, do not invent a grade, do not message Ani.

Never change grade logic, thresholds, veto rules, decision levels, or the 07:39/16:10 daily run times. Never invent tone data: if DeepSeek is unreachable the script flags the regrade tone-stale and retries scoring on later polls. Dedupe lives in hidden_files/offcycle-regrade-state.json (once per print). Verified earnings dates live in files/data/earnings_verified.json — a Yahoo-sourced date alone never triggers.
