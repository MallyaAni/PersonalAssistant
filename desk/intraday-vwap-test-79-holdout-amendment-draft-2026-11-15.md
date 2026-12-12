# DRAFT amendment — Test #79 historical holdout (NOT registered; Ani's decision)

_Prepared Sun Nov 15, 2026, in response to Ani's objection to #79 as registered: "Now you can get the data from all sessions too. You don't have to wait" and "It depends on where you're backtesting."_

## The dispute, stated fairly
- #79 as registered is forward-only: it excludes the entire #77/#78 window (2026-08-21 → 2026-11-13) because that window generated the stretched-vs-unstretched hypothesis, and at the old accrual rates it needs ~55+ fresh sessions before a verdict.
- Ani is right that "fresh sessions only" is not the only clean design. A backtest **can** prove/disprove the idea if it runs on data that never generated the hypothesis and the conditioning is fixed in advance. She is also right that location in the structure is part of the claim — her stated hypothesis is trend-conditioned, not pooled.
- Buddy is right about one constraint only: re-running the same Aug–Nov window, split after looking inside its cells, would be in-sample and proves nothing.

## Proposed holdout design (pre-register before any data is pulled)
**Claim (Ani's, restated testably):** a level touch that arrives stretched beyond VWAP, in the direction of the prevailing trend, fades back toward VWAP by the close more often than an un-stretched touch — specifically, in a downtrend, an up-touch to a level while extended above VWAP is sold off; the mirror holds in an uptrend.

**Arms and definitions:** identical to #79 (EXTENDED iff the level is beyond VWAP at the touch bar in the touch direction; ATR14 distance recorded, descriptive only). **Added pre-registered conditioning, fixed now, not after seeing results:**
1. Trend state from the *prior* session's close: downtrend = prior close below its daily 21 EMA and below the prior lower-high structure; uptrend = mirror. (One definition, chosen before the run.)
2. Location: touch level is (a) prior-day high/low, or (b) a saved pivot/resistance zone — reported separately, never pooled silently.

**Clean data — two genuinely untouched sources, either is honest:**
- **Option A (tickers):** names never in the #77/#78/#79 universe (the 12 were QQQ, SPY, IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, NVDA, AMD, MU). Run the identical 15-min touch protocol on a pre-named set of liquid watchlist names outside that 12, over the same Aug–Nov window. The hypothesis was never derived from these names.
- **Option B (time + resolution):** 60-minute bars back to Nov 2024 (the depth that actually exists — 15-min Yahoo data only reaches ~60 days, so a pre-August 15-min window does **not** exist; this is a data limit, not a choice). VWAP computed on 60-min bars is coarser, so Option B tests a coarser version of the claim and must be reported as such.

**Bar (unchanged from #79):** +10-point hold/fade gap, ≥100 touches per arm, per trend-condition — a pooled pass with the downtrend cell failing does **not** count as supporting Ani's claim, and vice versa.

**What each outcome means:**
- Holdout passes → the VWAP-extension rule earns a place in the intraday plan (post-catalyst only, per Ani's own timing condition) without waiting ~55 sessions.
- Holdout fails → the idea is closed on evidence Ani helped design, and #79's forward track continues as the confirmatory leg only.
- Either way, Monday Nov 16's standing IREN plan does not change.

## Decision needed from Ani
Pick A, B, or both (A first is Buddy's recommendation — same resolution as the original tests, fastest honest read), and this gets registered verbatim before any data is pulled.
