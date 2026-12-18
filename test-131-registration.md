# Test #131 registration — intraday reversal + rotation scenarios A-D (2026-12-18)

Trigger: Dec 18, 2026. Trim IREN at +3% VWAP extension fired correctly;
SNDK flush+reclaim and IREN catch-up breakout were prompted by Ani, not
the system. Ani approved mastering these scenarios Dec 18, 2026.
Design source: ~/workspace/proactivity/intraday-reversal-rotation-test-2026-12-18.md
This test changes NO live grades, rules, or alerts. Shadow logging only.

## Scenarios (fixed before running)
A. Extended trim: first 5m bar close >= +3% above session VWAP and price
   >= 98% of prior-20-session highest close (ceiling proxy; historical
   zones not archived). Trim 12.5% (midpoint of 10-15%).
B. Flush + reclaim: current-grade A/A+ proxy (see limitations), intraday
   close <= -2% vs VWAP, then reclaim VWAP, then cross prior-close daily
   9 EMA, with a higher low between flush low and reclaim, and peer-basket
   mean price-vs-VWAP >= 0 at the reclaim bar. Entry at reclaim bar close.
C. Catch-up breakout: current-grade B proxy, 20-session return below peer
   basket mean, basket intraday mean return > 0, break prior-day high,
   volume pace > 1.2x, above VWAP. Entry at trigger bar close.
D. Rotation sequence: an A event followed by a B or C event same session
   (later bar) or next session. Score rotated 12.5% sleeve vs holding A name.

Peer baskets (fixed): builders IREN/CRWV/NBIS/APLD/CIFR/WULF/CORZ;
memory MU/SNDK/WDC/STX/DRAM; chips NVDA/AMD/AVGO/ARM/TSM/ASML/LRCX/AMAT/KLAC;
hyperscalers MSFT/AAPL/GOOGL/META/AMZN; others vs QQQ.

## Data
Yahoo 5m bars, range=60d (max available, as Test #124), regular session
only, complete sessions only; Yahoo daily 1y for 9 EMA / prior highs /
forward closes. Universe: 65 daily_grades tickers as of 2026-12-18.
Costs 0.10% per B/C entry. One event per ticker-day per scenario (first).

## Outcomes and controls
Forward return to +1 session close and +5 session close from trigger price.
A: trim benefit = -12.5% x hold return (avoided loss/gain foregone).
B/C: entry return net of cost. D: 12.5% x (destination return - A-name
hold return) over matched horizon from destination trigger.
Controls: (1) all universe ticker-days entered at same clock time;
(2) QQQ return over same dates/horizons; (3) hold-only for A/D.
Report n, mean, median, win rate, worst decile per scenario/horizon.

## Bars (pre-registered in design file; must not move)
Forward shadow: minimum 30 triggers per scenario or 60 trading days,
whichever later. Go-live bars: mean > 0 after costs, win rate >= 55%,
worst decile no worse than holding, system prompts before Ani in >= 80%
of logged cases. Backtest alone cannot pass the prompt-origin bar and
cannot authorize live changes; it only screens formulations.

## Limitations (honest proxies)
Current grades applied to past 60d = grade lookahead proxy, not
point-in-time grades. Ceiling = prior-20 high proxy. Congestion level
in B proxied by VWAP + 9 EMA reclaim sequence. 60d intraday window is
one regime; sample sizes will be small for B/C/D.

## Additional scenarios E-R (added Dec 18, 2026, Ani direction; bars unchanged)
Backtested intraday where data allows, same outcomes/controls:
E. Premarket fade proxy: gap-up open >=+1% vs prior close, close below
   prior daily 9 EMA and below open within first 30m. Trim benefit.
   (True premarket bars not archived; open-gap proxy labeled.)
F. Gap-down reclaim: open <=-1%, later reclaim open price and VWAP. Buy.
G. Bull trap: intraday break prior-20 high, later bar closes back below it. Trim.
H. Repeated ceiling rejection: 2nd touch within 0.5% of prior-20 high,
   rejection close below, volume pace >1.2. Trim.
I. Basket divergence at 11:00 ET: name minus basket day return >=+2%
   (strength, hold/buy) and <=-2% (weakness, trim benefit), scored apart.
J. Leader-to-lagger: A event in basket + C trigger in same basket same/
   next session; scored as D variant.
N. Volume climax: bar volume >=3x mean prior bars that session at new
   session low then VWAP reclaim (buy); at new session high then fade
   below VWAP (trim). Scored apart.
O. Support loss: intraday loss of prior-day low, reclaimed by close
   (no-trim/hold) vs not reclaimed (trim benefit), scored apart.
R. Quiet drift: at 12:00 ET above VWAP, extension 0-1%, VWAP above its
   10:00 value, day return >0. Buy/hold.
Shadow-log only, cannot backtest honestly with available data:
K. News/catalyst: no timestamped point-in-time news feed in repo.
L. Index/forced flow/expiry/MOC: no MOC imbalance or flow data in Yahoo bars.
M. Macro spike reversal: print timestamps/surprises not archived; 60d
   intraday window contains too few prints for a sample.
P. Short squeeze: short interest not point-in-time archived (stale snapshots).
Q. Extended + earnings within 5d: earnings dates not point-in-time archived.
K/L/M/P/Q get shadow trigger logging with manual/context fields instead.
