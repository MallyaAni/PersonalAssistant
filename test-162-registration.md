# Test #162: how much of the market to own (registered December 31, 2026, before QQQ was scored)

**Question.** Does a simple dial on the market fund itself beat holding QQQ after all costs: 1.5 times the market while it is above its 200-day average,
half of it while it is below?

## Why this comes next

1. The grades of #160 carry information, but very little: the best one names the better of two stocks 50.6 times out of 100.
2. All of the gain of the jumpy group came from the best 5% of names each month. On old years a model taught to find them held twice as many of them as
   chance and twice as many of the worst 5%. Before the fact they look the same. That idea is closed (test-162/analysis.md).
3. The equal-money stock list grew 11.7% a year from April 2017 to December 2026, QQQ 19.0%. No grade closes that gap. An index owns every winner and lets it grow.
4. How much of the market to own, and when, has never been tested here on long history. #83 tested a gate that switched every two days and asked for a
   slower one with its own registration. This is that test.

## The rule, fixed

- QQQ closes more than 1% above its 200-day average: own 1.5 times the money in the market. More than 1% below: own half, the rest in Treasury bills.
  In between: leave it as it is.
- Decided at the close, done at the next close. About two or three switches a year on old data.
- Costs: 0.10% of what is traded, so 0.10% per switch. Borrowed money costs the Treasury bill rate plus 1.5% a year.
- In practice 1.5 is three quarters QQQ and one quarter TQQQ. No margin loan is needed.

**Chosen on 1885 to 1998 only**, by rules written before the first table (test-162/analysis-rules.md): four families and 80 settings, then 15 bands and 14 pairs of
shares. Only trend looked at daily beat
a steady share with the same swing in at least five of six 19-year blocks. Calm against wild markets, monthly or weekly checks and twelve-month
strength did not. 1.5 and 0.5 is the highest share whose falls were no deeper than those of holding in five of six blocks.

| 1885 to 1998, above Treasury bills, after costs | Rule | Holding | Steady share, same swing |
|---|---|---|---|
| Growth a year | 7.8% | 5.1% | 5.3% |
| Deepest fall | 76% | 86% | 88% |
| 19-year blocks ahead of it | | 6 of 6 | 5 of 6 |

## Data

| | Source | Used for |
|---|---|---|
| 1885 to 1998 | Dow to 1949, S&P 500 from 1950, total US market and bill rates from 1926 (public packages rdatasets and arch) | choosing |
| QQQ, March 1999 to December 2026 | archive of #155, Yahoo from July 2016 (test-160) | part A, read once |
| 14 markets abroad, all years Yahoo has | Buddy pulls them after this lock | part B, read once |

QQQ was only checked for missing days, dates and dividends (test-162/pack_data.py). No share, switch or result was computed on it before this lock.
**What cannot be undone:** the 200-day average is the best-known rule in the market, and everyone knows 2000 to 2002 and 2008 were long falls. So the last nine
years, with their short dips, must pass on their own, and markets nobody here has looked at must agree.

## Part A: QQQ, January 2000 to December 2026. All six needed

1. At least 2 points a year more than holding QQQ.
2. Ahead of holding in at least two of 2000 to 2008, 2009 to 2017 and 2018 to 2026, the last one among them.
3. Not just borrowing: ahead of a steady share with the same swing over the whole time and in two of the three parts.
4. Not luck: above 97.5% of 2,000 copies of the same shares moved to wrong days.
5. Falls: no deeper than QQQ's own over the whole time, and since 2009 at most 5 points deeper.
6. Not one lucky setting: at least three of four neighbours (150 or 250 days, band 0% or 2%) are also ahead of holding.

The house limit of a 40% fall cannot be the bar here: QQQ itself fell more than 80% after 2000. The falls are reported, and Ani weighs them.

## Part B: 14 markets abroad, only if part A passes. All three needed

1. Ahead of holding in at least 70% of the markets. 2. Ahead of a steady share with the same swing in at least 70%. 3. The average gain is above 97.5% of
copies on wrong days. Fewer than 12 markets with 15 years: stop, no verdict. Price moves stand in for returns above bills.

## How good is this test?

On old years the rule passes all of part A in 53% of 27-year stretches. The same shares on wrong years pass in 0 to 2%, random markets in 8 of 400.
**My guess before looking:** part A 35%, both parts 25%. Most likely miss: bar 3, because short dips punish a rule that sells late and buys back late.

## What follows

- **Both parts pass:** goes to Ani for a yes or no. No waiting period. Nothing is bought or shown before that.
- **Any miss:** closed. No other average, band or share on these years, and the base stays plain QQQ.

**Not in the numbers:** taxes (each switch in a taxable account is a sale), and what it feels like to hold 1.5 times the market into a crash before
the average is crossed. In October 1987 the rule was caught with 1.5.

## Run

```
python3 test-162/market_dial.py selftest
python3 test-162/market_dial.py run --out test-162/results.json --daily test-162/daily.csv.gz
python3 test-162/pull_world.py --out test-162/world.csv.gz
python3 test-162/market_dial.py world --data test-162/world.csv.gz --out test-162/world.json
python3 test-162/market_dial.py funds --data test-162/world.csv.gz
```
