# Test #152: entries built from several conditions, on ungraded companies

Registered 2026-12-29 (ET) by Claude as lead. Code and the list of every trade
are locked before any trade's return was read. Paper only. Ani's point: touching
a level is not an entry on its own; it needs the trend and confirmation with it.
This design governs entry tests from here on.

## Why not on the 54 days of #147 and #150

- Those days fell: buying at the open lost 1.83 points in five sessions. Any rule that
  often stays in cash looks good there. Against the same share of money put in at the open,
  the level rule's +1.17 shrinks to **+0.28 (t 0.9)**. When the board rose it cost 0.86.
- 54 overlapping five-day windows hold about 11 separate ones.
- The names were chosen knowing how they did.

They can kill a rule. They cannot pass one. So this test uses 1,803 sessions, January 2010
to March 2017, and about 900 companies a day that the system never graded.

## The conditions (frozen; exact form in `test-152/entries.py`)

| Condition | Definition | Known |
|---|---|---|
| Level | trades at or below yesterday's low | during the day |
| Trend | last close above its 50-day average, and that average higher than ten sessions earlier | evening before |
| Market | the list's index above its 200-day average | evening before |
| Grade | letter A from Test #151 (live formula without tone) | evening before |
| Reclaim | after the touch, closes back above the level and above the day's average price | at the close |
| Volume | at least 1.2 times the usual day | at the close |

Without the last two, the order sits at yesterday's low and fills there, or at the open if it
opens lower. With them, the purchase is at the next open. The day's average price stands in
for VWAP, which daily bars do not have.

## Arms

Three carry a bar, so they share one chance of a false pass:

1. **level + trend**
2. **level + trend + reclaim**
3. **all six conditions**

Six more are shown without a bar, to see what each part adds: level alone, level + trend +
market, level + trend + grade, level + reclaim, level + trend + reclaim + volume, and trend
bought at the open.

## Primary number

Points per trade over five sessions, against the dumb baseline: **the same average share of
money spread over the whole list at the open every day** (the next open for arms 2 and 3).
Days without a fill count as cash. What the list did after the entry day, times the stock's
beta, is taken out. Costs are equal on both sides. t from dates, corrected for overlapping
five-day windows.

## Bars (PASS = all, per arm)

1. At least 0.20 points per trade, the bar of #147.
2. t at least 2.4.
3. Positive on the dates #144 already used (to January 2014) and on fresh dates after that.
4. Positive with the market above and below its 200-day average (arm 3 needs it above).
5. At least 1,000 trades.

Shown without a bar: 20 sessions, and timing alone (the arm against buying stocks that meet
the same evening conditions at the open).

## Kill rules

- One run. An arm that fails is closed. No other level, trend length or horizon on these dates.
- An extra condition is kept only if it adds 0.10 with t 2 over the arm without it.

## What each result leads to (proposals to Ani)

- An arm passes: Buddy pulls intraday bars for ungraded companies, and the same baseline
  decides whether VWAP or the 9/21 average improves the fill. Then a forward log. Then Ani.
- None passes: no entry rule goes live and none is shown as a buy. Levels stay on the chart as
  information. A planned buy is simply bought.

## Prediction on record

Level + trend 0.00, with reclaim +0.03, all six 0.00. Chance of a pass: 5%, 5%, 3%.

## Checks done before the lock

- `python3 test-152/selftest.py`: 13 checks. On random walks no arm shows an edge, whatever the
  drift; a planted bounce is found; scrambling later prices moves no trade; a split is not a
  touch. The first version failed: it credited market moves to the entry. Fixed before the lock.
- Random entries on the real returns have an error of 0.01 to 0.07 points a trade, so an edge of
  0.20 would show in every arm. Real rules move together more, so expect larger errors.

## Known limits

- Daily bars. They show whether the price reached the level, not the path inside the day.
- No spread or slippage beyond equal costs. An order resting at a level sometimes fills only
  when the price runs through it, so real fills are slightly worse.
- Companies gone before March 2015 are missing from the early dates.
- Yesterday's low is the level of #147. Support zones were tested in #144 and failed.

## Reproduce

```
python3 test-152/entries.py run --archive pystock-data \
    --letters test-151/letters.csv.gz --out test-152
```

Locked files and the hash of every trade: `test-152/hashes.json`.
