---
id: overnight-position-update
title: Overnight position update (8pm session open)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: weekly
  timezone: America/New_York
  time: 20:05:00
  dow: [Mon, Tue, Wed, Thu, Sun]
delivery:
  - chat_id: REDACTED
metadata:
  tags: [cron:exact-time]
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","provider":"main","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
Overnight position update for Ani (America/New_York). The broker overnight session runs Sun 8:00pm–Fri 4:00am ET; this update fires just after the 8pm open, Sun–Thu nights. Ani required a per-position update for EVERY position he owns (2026-11-29) — partial updates covering only some names are the failure this job exists to prevent. (Superseded in part 2026-12-06: small positions and very long-term sold puts are no longer reported — see the exclusions in step 1.)

Do:
1. Read the current holdings from ~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/current-holdings.json (Ani's accounts + dad's managed account). That file is the position list — cover every entry, never a hardcoded subset. TRACKING EXCLUSIONS (Ani, 2026-12-06 — "dont track small position sizes and very long term sell puts"): using the structured position_details map in that same file, a position is EXCLUDED FROM REPORTING when (a) it is a share position worth under $1,000 at the latest available price (e.g. AVAV, 1 share), or (b) it is a short put expiring more than 12 months out (e.g. ASTS — short 30 Jan 19, 2029 $20 puts, its only position). An excluded position gets NO line in the step 7 message and NO flag line. The exclusion is reporting-only: step 6 still writes prices for EVERY holdings entry, excluded ones included.
2. If tonight's overnight session is not running (e.g. the next trade date is an NYSE holiday), send nothing.
3. For each equity position, get its live overnight price from TradingView's symbol page ("Overnight via BOATS" line) via a read-only browser check. Take ONLY the price from TradingView — never its displayed % change, which is computed against TradingView's own close reference and can disagree with ours (Dec 10, 2026: TradingView showed SNDK −2.55% while our authoritative close implied a different percentage — the two disagreed, so never trust its %). Compute the % vs the prior regular close yourself from files/zones_trendlines.json: pct = (price / last_close − 1) × 100, rounded to 2 decimals, using that ticker's last_close as the authoritative prior regular close (standing CLOSE RULE). If the zones file has no last_close for a ticker, report the price with no % rather than using TradingView's %. Yahoo does NOT carry the overnight session — never substitute a stale Yahoo print.
4. For options positions (e.g. short ASTS puts), report the underlying's overnight price and % move, labelled as the underlying.
5. For IRE: it follows IREN's levels and has no separate overnight market — report it in one line as tracking IREN's overnight move.
6. WRITE THE SHARED PRICE FILE — using the same prices just read, also write ~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/overnight-prices.json, following the shared writer procedure in ~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/overnight-price-writer-spec.md (the same file the overnight-price-writer cron maintains every 30 min): {"generated_at_et": ET now ISO with offset, "session": "overnight", "prices": {"<TICKER>": {"price": number|null, "pct_vs_prior_close": number|null (percent units), "read_at_et": ET read time ISO with offset, "source": "TradingView BOATS", "error": null|"<short reason>"}}} — one entry per holdings ticker: options positions under their underlying's ticker, IRE carrying IREN's values, an entry with no securities held recorded as price null with an error note, and any price that could not be obtained recorded as null with an error note — never omit an entry, never invent a price. Write ATOMICALLY: write a temp file in the same directory, then rename it over the target.
7. Send ONE message covering every non-excluded position: one short line per position (name, overnight price, % vs prior close). Add a flag line only if a non-excluded name is within ~2% of one of its decision levels (from the zones file) or has moved ≥5% overnight. No trade recommendations — closes decide; overnight prints are execution information only.
8. If a non-excluded name's overnight price cannot be obtained, say so on its line rather than omitting the position.
