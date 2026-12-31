# The system after the full audit (December 31, 2026)

**Newer: `pieces-2026-12-31.md`,** written the same evening after each piece was tested alone (#171 to #176). Where the two differ, the newer page counts: no weights by hand, no total before two pieces are confirmed.

Written by Claude as lead of the design, after #168, #169 and #170. **Nothing here is live.** What touches money or the live page needs Ani's yes. Everything else is decided here.

**In one sentence: QQQ is the base, the grade becomes a scale that informs, stock picks stay small and Ani's own, and nothing else is added until it beats QQQ on data it has not seen.**

## Decisions, dimension by dimension

| Dimension | Decision | Why |
|---|---|---|
| **Base** | QQQ, held | 1,656 of 1,800 stock systems trailed it, on the fairer of two lists |
| **Letter** | replaced by a scale from 0 to 100 | the letter ranks like a coin, the scale a little better (#169, passed) |
| **Weights** | charts 50, value 33, sales growth 11, rotation 6 | exactly the version that passed. Not improved afterwards, although growth did better and value worse |
| **Timeframes** | month and week chart: strong is good. Day chart: pulled back is good | the month knows most, all three together are best |
| **Tone** | shown beside the scale, not inside | no history to test it on (#148, #165) |
| **Fading of old figures** | no | no better on old or unseen years |
| **Speed** | daily update, no three-day wait | the change of a score knows nothing, so nothing is bought or sold because it moved |
| **Horizon** | think in 20 sessions or longer | systems that traded every week did 2 to 3 points a year worse in both eras |
| **Exits** | keep a stock while its scale is in the upper half. No sale just because it closes below the 21-day EMA | the first was the best exit in both eras, the second the worst on unseen years |
| **Sizing** | equal amounts, a fixed cap for the whole stock part | smaller amounts in wild stocks did not pay (#44, #146, #153, #169) |
| **Regime** | no new stock purchases while the market is below its 200-day average | helped by 1 to 2 points a year on average in both eras. Not proven |
| **How much of the market to own** | the dial of #163 and #164, Ani's yes or no | the only money rule that passed in markets nobody had looked at, weak since 2009 |
| **Calendar, news, options, intraday levels** | out | closed, see below |

## What the scale is for

It says where a stock stands among about 750 others, on three charts, on price against sales and on growth. It names the better of two stocks 50.5 times out of 100. **It is not a buy or sell signal.** Its use is to stop a look at the
page from being misled by a letter that has not moved for months.

## What Buddy needs to do, once Ani says yes to the page

1. Renew the prices and company figures of the list (`test-153/pull_prices.py`, `test-160/prepare.sh`), then `python3 test-169/space.py board` prints the scale and the three charts for every board company.
2. Show the number, the three charts and the parts. Drop A, B and C from every signal and chart. Dashboard and desk must show the same number.
3. Parity check against `test-169/board.csv`, which holds November 24, 2026.

## What would change these decisions

- A source nobody here has tested that ranks stocks at an order of 0.06 or more. The best so far is 0.02.
- The one region that came close, strong week charts among jumpy stocks: +7.2 points a year since 2017, nothing from 2011 to 2017, worse than the average jumpy stock from 1998 to 2010.
  It would have to work in a market outside the US with free prices. My odds: 3%.
- In a taxable account an idea has to beat QQQ by about 8 points a year before taxes, just to end level with it (35% on short gains, 15% on long ones). That is the real bar for anything that trades.
