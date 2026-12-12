---
id: overnight-price-writer
title: Overnight price writer (BOATS → overnight-prices.json + level alerts)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: interval
  timezone: America/New_York
  at: 2026-12-06T20:32:09
  every: 30m
delivery:
  - chat_id: REDACTED
metadata:
  tags: [cron:automatic-interval-anchor]
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","provider":"main","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
Overnight price writer + level alerts for Ani's stock dashboard (America/New_York). This job maintains a data file and stays silent UNLESS the level evaluator (step 5) prints alert text — that printed text, and only that text, is sent as the chat message. The canonical write procedure lives in ~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/overnight-price-writer-spec.md; this body is self-contained and matches it.

Do:
1. SESSION GATE — first, check the overnight session is actually running. Source ~/hooks/scripts/market-calendar.sh and run overnight_session_check with the current ET day-of-week (TZ=America/New_York date +%u) and minutes-after-midnight ET; ALSO confirm the ET clock is inside the overnight window (Sun 20:00–Fri 04:00 ET: Sun from 20:00, Mon–Thu all overnight hours 20:00–24:00 and 00:00–04:00, Fri only 00:00–04:00). If ON_ACTIVE is not 1 or the clock is outside that window, end silently — write nothing, send nothing.
2. HOLDINGS — read ~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/current-holdings.json (Ani's accounts + dad's managed account). Cover EVERY entry in its tickers map — never a hardcoded subset.
3. PRICES — for each entry, get the live overnight price from TradingView's symbol page, the "Overnight via BOATS" line, via a read-only browser check. Take ONLY the price from TradingView — never its displayed % change, which is computed against TradingView's own close reference and can disagree with ours (Dec 10, 2026: TradingView showed SNDK −2.55% while our authoritative close implied a different percentage — the two disagreed, so never trust its %). Compute pct_vs_prior_close yourself from files/zones_trendlines.json: pct = (price / last_close − 1) × 100, rounded to 2 decimals, using that ticker's last_close as the authoritative prior regular close (standing CLOSE RULE). If the zones file has no last_close for a ticker, record the price with pct_vs_prior_close null and an error note instead of using TradingView's %. Yahoo does NOT carry the overnight session — never substitute a stale Yahoo print. Options positions (e.g. the short ASTS puts): price the UNDERLYING and record it under the underlying's ticker. IRE has no separate overnight market and tracks IREN: record IREN's price/pct under IRE too. An entry whose holdings note says no securities are held (e.g. QQQ — dad's account is 100% cash): record price null with an error note saying no position is held; do not price a security that isn't held. If a price cannot be obtained, record that ticker with price null, pct_vs_prior_close null, and error set to a short reason — never omit a holdings entry, never invent a price.
4. WRITE — ~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/overnight-prices.json, ATOMICALLY (write a temp file in the same directory, then rename over the target), in exactly this shape:
{"generated_at_et": "<ET now, ISO with offset>", "session": "overnight", "prices": {"<TICKER>": {"price": <number|null>, "pct_vs_prior_close": <number|null, percent units, e.g. -2.28 means -2.28%>, "read_at_et": "<ET time of that ticker's read, ISO with offset>", "source": "TradingView BOATS", "error": <null|"<short reason>">}}}
5. ALERTS — after the write, run: python3 ~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/overnight_level_alerts.py (bare python3, stdlib only). It reads the file just written, fresh zones from files/zones_trendlines.json, and its state file hidden_files/overnight-alert-state.json, and prints alert text ONLY when an overnight level event fires (a recorded target hit or a zone cross — rules in hidden_files/overnight-price-writer-spec.md). If it prints anything, send that printed text VERBATIM as your only chat message — do not add framing, context, or your own summary. If it prints nothing, send nothing. If it exits non-zero, send nothing (the failure stands in the run record; the next run retries).
6. Otherwise stay silent — no chat message, no summary. Read-only everywhere: no trades, no account changes.
