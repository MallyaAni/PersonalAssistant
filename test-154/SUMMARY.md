# Test #154 results: when in the day to buy

Run Dec 30, 2026, by Claude, after the lock (commits "registered and locked"). All of it on data this project had never used.

**VWAP, EMA, level and clock entries: CLOSED. None gets a better price than buying at the open.**
**One rule passes: trade the right side of an opening gap.** It passed on 2000 to 2008 and 2017. Test #156 decides whether it still works.

## 1. The rules from the live logs

71 Nasdaq-100 companies, 103 days of one-minute prices, July to December 2016, 7,225 stock-days. Every rule buys once and always by
15:55. Numbers are in typical daily ranges: 0.02 is 0.10% on a stock that moves 5% a day.

| Rule | Saved against the open | t | Against the same clock times | t |
|---|---|---|---|---|
| wait for VWAP | -0.013 | -1.1 | -0.001 | -0.2 |
| dip below VWAP | -0.016 | -0.9 | +0.001 | +0.4 |
| dip + trend + level (the live alert) | -0.021 | -1.0 | -0.000 | -0.1 |
| dip, then reclaim | -0.012 | -0.5 | +0.002 | +0.8 |
| do not chase | -0.024 | -1.4 | -0.003 | -1.8 |
| 9/21 EMA turn | -0.012 | -0.5 | +0.002 | +0.7 |
| level, then reclaim | -0.004 | -0.2 | -0.002 | -0.7 |
| 10:30 | -0.017 | -0.9 | | |
| close | -0.011 | -0.3 | | |
| gap rule (first version) | +0.009 | +1.0 | +0.011 | +2.8 |

- The last two columns are the precise ones. Any VWAP or EMA skill bigger than 0.01 of a daily range is ruled out: $5 on each $10,000
  of a stock that moves 5% a day.
- Seven years of daily bars (1,824 sessions, 1.6 million stock-days) agree on the clock: buying at the close instead of the open saves
  -0.012 (t -1.6).
- Even buying the exact low of the day would have saved only 0.9% on these stocks, once per purchase.
- Scores use 1 minus price paid over opening price. `results-y2016.json` holds the first, slightly kinder formula, as locked.

## 2. Why the logs looked good

The logs count how often price comes back to VWAP after a stretch in the first two hours. Purely random prices do that too
(`reclaim.py`):

| Dip below VWAP, in daily ranges | Random prices come back the same day | Real stocks, 2016 | Real: close above the dip price |
|---|---|---|---|
| 0.10 | 94% | 90% | 51% |
| **0.20 (the live alert)** | **86%** | **81%** | **51%** |
| 0.30 | 78% | 73% | 51% |

"12 of 12 came back" is what chance gives. **The 80% bar in Tests #87 and #90 can be passed by random prices, so a pass there proves
nothing.** What matters is the price afterwards, and that is a coin flip.

## 3. The opening gap (amendment 1): PASS

Own gap: the stock's opening gap in daily ranges, less the market's. Deciding years: 2000 to 2008 and April to December 2017, 2,433 sessions,
1.3 million stock-days.

| | Buying at the close instead of the open | t |
|---|---|---|
| after an own gap up (+0.25 or more, 1 day in 9) | saves 0.053 of a range, **0.19%** | 8.0 |
| the same, jumpiest third of stocks | saves 0.35% | 7.3 |
| beyond what the average stock did that day | saves 0.052 | 18.4 |
| after an own gap down (-0.25 or less) | costs 0.076, **0.23%** | -11.3 |

Every bar is met, in each of the four periods (0.18%, 0.11%, 0.31%, 0.09%). Separate code gives the same numbers (`recheck.py`). Dropping
the $5 price floor changes nothing.

**Three cautions.**

- On the 2016 minute prices, most of it happens between the opening print and 09:35. From 09:35 to 10:15 waiting saved a further 0.037 (standard error 0.020), after
  that nothing.
- On the board's own names since October it shows nothing either way: +0.10%, t 0.4, 547 stock-days (`board_check.py`).
- 2017 is the weakest of the four periods (t 1.9).

Test #156 settles all three on December 2017 to December 2026 and on today's five-minute bars.
