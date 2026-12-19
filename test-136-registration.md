# Test #136 registration — main-cell across past regimes (2026-12-19)
Written BEFORE running. Ani: "can you not pull different regimes from the past?"

## Data sources probed first (honest limits)
- Yahoo 5m/15m/30m: last 60d only; old period1/period2 chunk = HTTP 422.
  Yahoo 1m ~7d. Yahoo 60m range=730d WORKS: IREN/QQQ/NVDA
  2024-01-24..2026-12-18, ~5,097 bars. Daily 5y works.
- Stooq: JS verification wall, no bars retrieved. No Alpaca/Tiingo/
  Polygon keys in env. ThetaData = options connector, not stock bars.
- Archived local bars: none pre-dating the 60d window found.
=> Long-history intraday = Yahoo 60m/730d (~3y, hourly VWAP proxy).
  Hourly granularity UNDERCOUNTS triggers vs live 1m (Dec 18 IREN
  09:48 spike invisible on 5m closes, worse on 60m) and coarsens
  fade/rebuy timing. Rates are hourly-rule rates, not live-rule rates.
  Overlap check: last-60d hourly vs test-135 5m results reported.

## Rule (exact live main-cell, hourly adaptation declared)
Universe: same 129 tickers as #135. First trigger per ticker-day.
Gates: prior close < daily 21EMA; intraday up (price>session VWAP,
>open, >hourly EMA9, VWAP slope>0 vs prior bar); basket peers mean
day return >0 at trigger bar (QQQ proxy if no basket); extension
>=+3% above session VWAP (hourly typical-price VWAP); support
distance >=1 ATR (test-135 units); VIX contango prior close
(VIX<VIX3M) for LIVE cell. Also run ungated-contango main cell to
test the gate per regime. Sleeve 12.5%, costs 0.05%/leg, pp vs
hold-all. Rebuy strict: ext<=+0.5% and price>=trigger-0.25ATR.
Outcomes: fade>=1%/>=2% intraday (hourly lows), round-trip win,
close/+1/+5 trim+rebuy and trim-cash win/mean, false positive,
missed run. Dumb baselines: hold-all (=0pp), trim-cash.

## Regimes (prior close, mutually exclusive, priority order)
1. HIGHVIX_BACKWARDATION: VIX>=25 and VIX>=VIX3M
2. BEAR: QQQ<EMA200 and EMA50<EMA200
3. CORRECTION: QQQ drawdown from prior-60d high <=-7% and ret5<=0
4. RECOVERY: drawdown <=-5% and ret5>0 and contango
5. BULL: QQQ>EMA50 and drawdown >-5%
6. SIDEWAYS: everything else
Also slices: calendar half-years, contango vs backwardation,
VIX <18/18-25/>=25, IREN/CRWV per regime (small n flagged).
Survivorship: universe is today's 129; names that died/IPO'd later
(CRWV from 2025-03) contribute only when listed. Grades not used.
No live change from this test alone; Ani decides.
