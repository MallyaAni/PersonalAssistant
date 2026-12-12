---
id: grades-snapshot-refresh-am
title: Grades snapshot refresh (morning)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: weekly
  timezone: America/New_York
  time: 07:39:00
  dow: [Mon, Tue, Wed, Thu, Fri]
timeout_secs: 1800
metadata:
  tags: [cron:flexible-time]
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
Regenerate the grades snapshot for the Stock Dashboard, weekday mornings before the 8am dashboard refresh.

Run:
1. `~/workspace/goals/daily-end-of-day-stock-analysis/files/.venv-grades/bin/python ~/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/build_grades_snapshot.py`
2. `~/workspace/goals/daily-end-of-day-stock-analysis/files/.venv-grades/bin/python ~/workspace/goals/daily-end-of-day-stock-analysis/files/build_completed_actions.py`
3. `~/workspace/goals/daily-end-of-day-stock-analysis/files/.venv-grades/bin/python ~/workspace/goals/daily-end-of-day-stock-analysis/files/build_daily_actions.py`
4. `~/workspace/goals/daily-end-of-day-stock-analysis/files/.venv-grades/bin/python ~/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/build_zones_trendlines.py`

The first script builds the COMPLETED grades snapshot (test #47, adopted 2026-11-10): it first runs the DeepSeek tone pickup (files/tone_pickup.py — detects EDGAR releases published since the last completed snapshot for the 54-name universe and scores only the new ones via the DeepSeek endpoint on Ani's Spark, extending files/tone_layer_deepseek/), then computes the completed grades (C5-V3: 5 analysts incl. DeepSeek-read sentiment, value weight 3 — the repo's ANALYST_WEIGHTS configuration; the snapshot basis since the 2026-11-10 basis fix) from the live panels plus that tone layer and writes grades.json in the same folder. The snapshot's paper block still comes from the H3 benchmark track's ledger (frozen engine — unchanged). STALENESS FALLBACK: if the DeepSeek endpoint is unreachable or scoring fails, the script still writes the snapshot from the last completed tone layer with tone_stale=true and tone_updated_at set — that is the designed behaviour, not a failure; never treat a tone_stale snapshot as an error, and no-sentiment grades are never substituted. If the completed-grades control check fails, the script writes nothing and exits non-zero, leaving the previous snapshot in place.

The second script rebuilds the chart grade actions + markers from the completed grades history (files/grades_completed_history_deepseek.json, extended by the pickup at each new reset) and writes grade_actions_history.json and grade_markers.json in the h3-paper-trading folder, with the same marker semantics as before (Buy at every reset where a name grades A/A+ and is not held by the C5-V3 sleeve, one Sell per A-streak end). It validates its sleeve against test #46's saved trade list and writes nothing on a validation failure.

The third script rebuilds the DAILY chart grade actions + markers (Ani's directive 2026-11-10: live grading is daily, as in her repo desk). It recomputes the daily completed-grades panel (C5-V3) from the live panels plus the DeepSeek tone layer, re-runs the snapshot's control gates AND a fidelity gate against grades_completed_history_deepseek.json at all 52 adopted resets as hard stops, simulates the daily sleeve for occupancy, and writes grade_actions_daily.json and grade_markers_daily.json in the h3-paper-trading folder (per-name actions for every session from the 2022-10-03 anchor; markers from daily grade transitions). On any gate failure it writes nothing and exits non-zero, leaving the previous daily files in place. The reset-based grade_actions_history.json / grade_markers.json stay untouched as the record, and the paper tracks remain reset-based.

The fourth script rebuilds files/zones_trendlines.json (in the files/ folder) — the support/resistance zones and trendlines for the 21 watchlist-alert tickers, from Yahoo daily bars: zones are clusters of swing extremes, trendlines run through the last two major swing points. It feeds the watchlist-opportunity-alerts hook (Alert 2), which fires when a ticker enters a zone or crosses a trendline; the EMAs stored in that file are context only, never triggers (Ani's doctrine, 2026-11-09). It writes atomically and exits non-zero only on a broad data failure, leaving the previous file in place. A zones failure does not block the grades snapshot.

After running, verify grades.json, grade_actions_history.json, grade_markers.json, grade_actions_daily.json and grade_markers_daily.json exist and their generated_at timestamps are from this run (within the last hour), and that zones_trendlines.json was refreshed in this run. A grades.json with tone_stale=true is not a failure and needs no chat message (the 8am/8pm notes flag it in one line). If a run fails, check the script output for the cause; do not invent grades or markers. Stay quiet in chat on success — no message needed. Report in chat only if a snapshot is stale (generated_at older than 24h) after two consecutive failed runs, or if zones_trendlines.json is stale (older than 24h) after two consecutive failed runs.
