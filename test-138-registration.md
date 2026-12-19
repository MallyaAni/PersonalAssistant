# Test #138 registration (pre-registered before run, 2026-12-19)
Question (Ani): he avoided getting stuck in IREN at 42 by noticing 21 EMA cross below 50 EMA bearish on daily AND weekly. Is that a reliable exit signal?
Universe: expanded board+earnings universe (~129 names), Yahoo daily 10y, IREN/CRWV case studies.
Signals (close-based, no lookahead; weekly = last trading day of week, weekly EMA21/50 on weekly closes, >=60 weekly bars):
- D: daily EMA21 crosses below EMA50
- W: weekly EMA21 crosses below EMA50
- BOTH: second of D/W confirming within 20 trading days of first
- D_slope: D + both EMA slopes negative (5d)
- D_price: D + price below both EMAs
- BOTH_price: BOTH + price below daily 50
Outcomes from signal close: forward return 20/60/120d, max drawdown 60/120d, exit benefit = -forward return (cash), false exit = forward return >0.
Re-entry: next cross up (same timeframe; BOTH = first cross up either), cycle return vs hold (cash while out), days out, whipsaw = re-entry <20 trading days.
Bars: report n, win (exit benefit>0), mean/median; no live change without Ani adoption. Caveats: survivorship in current universe, overlapping market episodes, close execution assumed, no costs/tax.
Amendment (Ani, before run): curvature is the point. Add early-warning signals:
- CURVE21: daily EMA21 slope (5d %/day) was positive 10d ago, now <=0, price>EMA50, EMA21>EMA50 (rolling over before cross)
- FLAT50: EMA50 slope halved vs 20d ago and <=0.05%/day, EMA21>EMA50
- NARROW: spread (EMA21/EMA50-1) narrowed >=50% from 20d max, still positive, narrowing rate negative
- CURVE_COMBO: CURVE21 + NARROW
- Weekly equivalents W_CURVE21, W_NARROW.
Compare lead time to eventual cross, false alarms (no cross within 60d), forward outcomes vs cross itself.
