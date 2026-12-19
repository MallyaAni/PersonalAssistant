# Test #135 registration — daily-down / intraday-up stretched trim (2026-12-19, before running)

Ani approved Dec 19: H/G uptrend-only would miss Dec 18 IREN 09:48 trim
(daily downtrend, below 21EMA, grade B, under ceiling). Missing cell:
daily downtrend + intraday uptrend + basket up + VWAP stretched =
partial trim + rebuy-on-compression. Also report CRWV specifically.
No live change; adoption is Ani's. Bars unchanged (#131 forward bars).
In-sample = shadow hypothesis only.

Universe: pooled expanded 129 tickers (65 board + earnings-log union +
QQQ), Yahoo 5m/60d + daily 1y, as #134. Board/builders slices too.

Definitions (point-in-time, prior close unless intraday):
- Daily downtrend: prior close < daily 21EMA. Record also <9EMA, grade
  (lookahead proxy, labeled).
- Intraday uptrend at bar (all): price > session VWAP; price > day open;
  price > intraday EMA9 (5m bars, seeded at open); VWAP slope >0 over
  prior 30 min (6 bars; if <6 bars, since open).
- Basket up: builders/memory/chips/hyperscalers peers mean day return
  >0 at trigger minute. Pooled names without basket: QQQ day return >0
  (market proxy, labeled). Record basket mean ext too.
- Stretched variants (first bar per ticker-day, each variant separate):
  raw ext >= +3%; ext_atr >= 0.5 (ext_pct/ATR14%); ext_rv >= 0.5
  (ext / prior-20-session realized intraday vol). No ceiling requirement
  (that was the miss). Record ext %, ATR units, RV units.
- Support distance: (price/prior-20 close low -1)/ATR14% in ATR units;
  slices <1 ATR (near support) vs >=1 ATR. Ceiling distance recorded.
- Catalyst proxy (labeled, not news): volume pace >1.5x (cumvol vs
  20d avg pro-rata) OR |gap| >=0.5 ATR. Slice yes/no.

Policies on 12.5% sleeve, costs 0.05%/leg, scored vs hold-all to
same-session close, +1, +5 session closes (sleeve pp):
(a) hold-all; (b) trim-cash; (c) trim + strict rebuy-on-compression:
rebuy same session first bar ext <= +0.5% while price >= trigger
-0.25 ATR; if none, stay cash. Missed-run rate = close>trigger and
no rebuy fired. Continuation: P(run +1 ATR within 5 sessions).

Controls (same stretched variants): daily UP + intraday up + basket up;
daily DOWN + intraday NOT up + basket up; daily DOWN + intraday up +
basket DOWN. Dumb baseline = hold-all (0 by construction).

Report: pooled, board-only, builders-only; IREN and CRWV every event
(date/time/price/ext/trend/basket/support/catalyst/outcomes) and
explicitly whether Dec 18 2026 IREN ~09:48 ET trigger fires, and any
CRWV analogous days. n/mean/median/win, date-clustering caveat, one
regime. No threshold tuning beyond above.

## Fade addendum (Ani Dec 19, before running this part)
IREN alert: extension dropped 3.6% to 0.8% before recovery, tradeable.
Per trigger measure intraday fade: lowest low after trigger same session
(depth % and ATR units from trigger, minutes to trough), extension at
trough, time to strict compression rebuy, rebuy price vs trigger
(round-trip gain on sleeve), round-trip P&L vs hold at close/+1/+5.
Report fade distribution (median/p25/p75, share fading >=1%/>=2%/
>=0.25ATR, share compressing within 30/60/120 min) for main cell by
variant, IREN, CRWV. Note 5m-close vs 1m trigger granularity for
Dec 18 IREN explicitly.

## Regime/VIX-structure addendum (Ani Dec 19, before running this part)
Broad market recovery, correction duration, VIX structure (not level:
VIX moves too fast). Features as of prior close: QQQ vs 21/50EMA,
QQQ recovery % from trailing-60d low, days since that low, QQQ ret5/20;
VIX spot, VIX/VIX9D, VIX/VIX3M, VIX9D/VIX3M (contango if VIX<VIX3M,
backwardation if >), VIX vs 9/21EMA, VIX EMA9 slope 5d, VIX ROC 1/5d;
breadth proxy = % of pooled universe above daily 21EMA prior close.
Regime split pre-registered: RECOVERY = QQQ ret5>0 and VIX<VIX3M
(contango) ; STILL-FALLING = QQQ ret5<=0 or VIX>=VIX3M; also split by
contango/backwardation alone, VIX ROC5 sign, breadth tercile-ish
(<40/40-60/>60). Main cell raw3/rv0.5. IREN/CRWV Dec 18 case values.
Label: Yahoo index closes, no VIX futures curve (spot indices proxy).

## Weekly candle addendum (Ani Dec 19, before running this part)
Weekly candle nasty Wed/Thu double bottom reversed Friday. Features
point-in-time at trigger: current ISO week OHLC so far (prior sessions
this week + today to trigger), intraweek low, distance from weekly
low %/ATR, double-bottom proxy (two distinct days this week with lows
within 0.5% of weekly low, second after first), weekly hammer proxy
(lower shadow >=2x body so far), prior completed weekly candle
direction/body, day-of-week, Friday-reversal proxy (Friday trigger,
week low set Wed/Thu, price > weekly open). Split main cell by
double-bottom, hammer, Friday-reversal, dist-weekly-low >=2% vs <2%.
IREN/CRWV Dec 18 case values.
