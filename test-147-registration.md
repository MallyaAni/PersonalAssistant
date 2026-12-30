# Test #147: intraday entry timing — open vs wait for VWAP / 9-21 EMA / level

Registered 2026-12-29 (ET), before run. Paper only, nothing live changes.

## Question
Same stock, same date, decision made at prior close: does waiting intraday
beat buying at the open, after missed fills are counted?

## Arms (fill = next finished bar's open; decision bars finished only)
- A OPEN: buy at session open (first 5m bar open).
- B VWAP: first finished 5m bar closing at/below session VWAP through that
  bar; fill next bar open.
- C EMA: 15m bars from 5m; first finished 15m bar where 9EMA>21EMA and both
  rising vs prior 15m bar; fill next 5m bar open after that 15m close.
- D LEVEL: first finished 5m bar with low at/below prior-day low; fill next
  bar open.
No trigger by 15:50 ET = missed fill: position stays cash, return 0 to
horizon (opportunity cost counted, not dropped).

## Sample
Board graded names (grades.json daily_grades) with Yahoo 5m bars, last 60d
window; sessions with >=60 5m bars and a +5-session daily close available.
Prior-day low / EMAs from prior sessions only. Count dates, not rows.

## Outcome / bar
Return entry->close +5 sessions, minus 0.05% cost per filled arm.
Primary: paired diff vs OPEN, date-clustered mean/t per arm.
PASS (per arm): diff > +0.20pp AND date-clustered t >= 2.
Kill: diff <= +0.20pp or t < 2. Fill rate and entry-price improvement
reported; missed-fill cash drag shown separately.
Limits: ~40 sessions, one market phase; can kill, weak to prove.
Row-level rows.csv for independent recompute.
