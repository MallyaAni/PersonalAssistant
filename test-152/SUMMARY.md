# Test #152: FAIL. The trend helps, but the gain is too small to wait for

Run once by Claude on 2026-12-29 with every trade locked at 22:28 ET. 1,803 sessions, January 2010
to March 2017, about 900 companies a day that the system never graded. Points per trade over five
sessions, against the same share of money put in at the open.

| Entry | Trades | Edge | t | Bar (0.20, t 2.4) |
|---|---|---|---|---|
| Level alone | 759,900 | +0.02 | 1.6 | shown only |
| **Level + trend** | 354,314 | **+0.07** | **2.9** | **FAIL on size** |
| Level + trend + market | 286,121 | +0.08 | 2.7 | shown only |
| Level + trend + grade A | 44,945 | -0.02 | -0.4 | shown only |
| **Level + trend + reclaim** | 124,004 | **+0.05** | 2.4 | **FAIL on size** |
| Level + trend + reclaim + volume | 30,317 | +0.06 | 1.9 | shown only |
| **All six conditions** | 2,959 | **-0.01** | -0.1 | **FAIL** |
| Trend, bought at the open | 777,158 | +0.02 | 0.7 | shown only |

- **Ani was right that a level needs the trend.** Adding it takes the edge from +0.02 to +0.07, and
  that is very likely real.
- **It is worth about $7 on a $10,000 purchase.** Not enough to wait and risk missing the buy.
- Reclaim, market state, volume and grade add nothing useful on top. Stacking all six leaves few
  trades and no edge.

**Consequence:** no entry rule goes live and none is shown as a buy. A planned buy is simply bought.
Levels and trend stay on the chart as information. The three arms are closed.

## Checks

- `recheck.py`, separate code, stock by stock: same trade counts, +0.0247, +0.0695 and +0.0540.
- Dates used before and fresh dates agree: level + trend +0.06 and +0.09.

## Limits

Daily bars: the reclaim uses the day's average price, not VWAP. Perfect fills at the level, so the
real edge is a little smaller. Intraday bars on ungraded companies were the next step only if an
arm passed.
