# Test #133 registration — K/L/M/P/Q from logs (2026-12-19, before running)

Ani: use the logs to simulate remaining scenarios. Sources in workspace:
- Q extended into earnings: files/data/earnings_dates.json (120 tickers,
  history), earnings_verified.json, aplus-earnings-log.json.
- M macro: files/h3-paper-trading/catalyst_calendar.json (FOMC/CPI/jobs
  2022+, PPI/elections sparse).
- P squeeze: files/group7_short_interest.csv (53 tickers, settlement +
  publication dates, days_to_cover, to 2026-10-15).
- K news: breaking-news-watch.json holds only seen hashes, no headlines/
  timestamps — cannot simulate honestly; proxy = earnings reaction days
  + SEC filing events if timestamped in logs, labeled proxy.
- L index/forced flow: no flow log; only Dec 2026 Nasdaq-100 change in
  memory logs (CRWV out etc, effective Dec 21 2026, future) and expiry
  dates derivable (3rd Friday). Simulate expiry-day effect + report L
  index as n=0 forward only.
Prices: Yahoo daily bars (local price CSVs stale Nov 6 2026).
Outcomes +1/+5 session close vs QQQ same window, costs 0.10% buys.
Cells pre-registered:
Q: run-up into earnings (ret5>5% and/or close>21EMA extended) vs not;
  reaction day (next session after date, timing unknown labeled) and +5.
M: FOMC/CPI/jobs day QQQ + basket mean, fade vs follow next day.
P: high days_to_cover (>=5) + price breakout (close>prior20 high) vs
  high DTC no breakout vs low DTC breakout; publication-date aligned
  (no lookahead: use publication_date).
K proxy: earnings reaction |move|>5% continuation vs reversal +1/+5.
L: monthly expiry Friday vs other Fridays, QQQ/basket.
Trend split (21EMA) on Q/P/K per Ani Dec 19 correction.
Bars unchanged from #131: forward n>=30, mean>0, win>=55% before live.
In-sample = shadow hypotheses only. No live change.
