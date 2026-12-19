# Test #132 registration — VWAP x trend as one system (2026-12-19)

Trigger: Ani correction Dec 19, 2026: VWAP simulation must combine trend,
already discussed. Test #131 ran VWAP scenarios mostly alone; slices added
21EMA late. #132 fixes that: every VWAP scenario conditioned on trend state
as ONE system. No live grades/rules/alerts changed. Shadow hypotheses only.

## Trend state (fixed before running, all from data BEFORE trigger day
## except basket dayret/ext at trigger bar)
- Daily trend: prior close vs prior-close daily 9EMA and 21EMA.
  UP = pc>21EMA and pc>9EMA; DOWN = pc<21EMA; MIXED = pc>21EMA, pc<=9EMA.
- Weekly trend: pc vs 10-week EMA of completed weekly closes (current
  week excluded). WEEK_UP / WEEK_DOWN.
- Trendline proxy (saved historical trendlines not archived, labeled):
  20-session log-close regression slope sign + pc vs regression line.
  TL_UP = slope>0 and pc above line; else TL_DOWN.
- Zone location: NEAR_CEILING price within 2% below prior-20 high (or above);
  NEAR_SUPPORT within 5% above prior-20 low; else MID. (Ceiling/support =
  prior-20 high/low proxies, historical zones not archived.)
- Basket trend: peer basket mean 20-session return >0 (BASKET_TREND_UP)
  and basket intraday dayret at trigger >0 (BASKET_DAY_UP). Baskets as #131.
- Grade: current grade applied historically = lookahead proxy, labeled.
  Not point-in-time; grade cells are weakest evidence.

## Scenarios: #131 definitions unchanged (A,B,C,E,F,G,H,I,N,O,R; D/J
## rotation scored by destination trend; K/L/M/P/Q shadow-only, same reasons)
Plus two variants fixed now:
- B2: A/A+ flush <=-2% ext, VWAP reclaim only (strict B n=2 unsamplable).
- C2: B-grade lagger as C but break prior-20 high (ceiling) instead of
  prior-day high, volume pace>1.2, above VWAP, basket day up.

## Core cells (fixed now, reported for every scenario where n allows)
1. Trend UP vs DOWN vs MIXED.
2. WEEK_UP vs WEEK_DOWN. 3. TL_UP vs TL_DOWN.
4. BASKET_TREND_UP vs down; BASKET_DAY_UP vs down.
5. Zone NEAR_CEILING / MID / NEAR_SUPPORT.
6. Grade A+ / A / B / C.
7. SYSTEM cells (the point of the test):
   - TRIM scenarios (A,E,G,H,I-weak,N-high,O-not): trend UP vs DOWN.
     Question: trim stretch only in uptrend, or downtrend too?
   - BUY reclaim (B,B2,F,N-low,O-reclaimed,R): ABOVE21+BASKET_DAY_UP
     vs BELOW21 (any basket) vs ABOVE21+BASKET_DAY_DOWN.
   - C/C2 catch-up: ABOVE21 vs BELOW21; C2 ceiling-break any trend.
   - FULL_SYSTEM_UP = trend UP + WEEK_UP + BASKET_TREND_UP vs rest,
     applied to every scenario.

## Data/outcomes/controls (same as #131)
Yahoo 5m 60d regular session complete sessions, daily 1y, 65 tickers.
+1/+5 session close. Trim benefit -12.5% x hold; buys net 0.10% cost;
hold = raw. Controls: QQQ matched (same date/time entry, same horizon)
reported as excess mean; random-time control = same ticker-days entered
11:00 ET (deterministic dumb baseline). Report n/mean/win +1/+5 every cell,
flag n<15 anecdote, n<30 not rankable for live. One regime window,
overlapping/date-clustered events: n overstates independence.

## Bars unchanged
Forward shadow >=30 triggers/scenario or 60 trading days; mean>0 after
costs; win>=55%; worst decile no worse than holding; system prompts
before Ani >=80%. In-sample cell = shadow hypothesis, never a live rule.

Correction before final run (2026-12-19): non-basket tickers use QQQ as
basket per #131 ("others vs QQQ") for BASKET_TREND too; first run defaulted
them to BASKET_TREND_DOWN, which was a code bug, not a slice change.
