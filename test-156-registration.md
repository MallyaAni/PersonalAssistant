# Test #156: trade the right side of the day

Registered Dec 30, 2026, before any opening price after December 8, 2017 was read. Branch `claude/open-price-tests`. Author:
Claude (lead). Follows amendment 1 of #154, which passed on 2000 to 2008 and 2017. No waiting period.

## Question

A stock that opens well above the rest of the market gives part of it back by the close; one that opens well below
recovers part of it. Was that still true from December 2017 to December 2026, and is it worth trading on?

**Own gap**: the stock's opening gap in typical daily ranges (ATR14), less the day's median gap across the list.

## A. The side of the day, for trades she makes anyway

| Own gap | Buying | Selling |
|---|---|---|
| +0.25 or more | at the close | at the open |
| -0.25 or less | at the open | at the close |
| between | no difference | no difference |

No extra trades, so no extra cost. The baseline is trading at the other end of the same day. **Passes** when, on ungraded companies:

1. after a gap up the open beats the close by at least 0.02 of a daily range, t at least 3;
2. after a gap down the close beats the open by at least 0.02, t at least 3;
3. both hold in 2018 to 2020, 2021 to 2023 and 2024 to 2026 separately;
4. the gap-up side holds in the jumpiest third.

## B. The swap, extra trades

A jumpy stock already held gaps up on its own by at least 0.50: sell at the opening auction, buy back at the closing auction.
Cost 0.10% for the pair. The baseline is holding through the day. **Passes** when, in the jumpiest third:

1. it makes at least 0.10% a swap after costs, t at least 3;
2. it is above zero in all three periods, without its five best days, and counting every swap once.

A swap is a taxable sale and restarts the holding period. The report gives the yearly gain so Ani can weigh that.

## C. Only the opening print?

On the last 60 days of five-minute bars, the same saving is measured from the opening print and from 09:35. If it is gone by
09:35, the live rule is "avoid the opening print", and only auction orders or orders before 09:35 are affected.

## Data

- **A and B:** the raw Yahoo files Test #153 pulled: 786 ungraded companies, daily open, high, low, close, volume. Only the adjusted
  close has been used so far. Scored from December 11, 2017. Look-alikes of the board (`test-154/lookalikes.txt`) are reported apart.
- **C:** samples C and D of #154.
- The list needs $20 million of median daily volume. No price floor, because split-adjusted prices would use later splits.

**Kill:** any missed bar closes that part. A and B are judged apart.

## What to expect

| | Design years 2010 to Mar 2017, failed companies included | 2000 to 2008 and 2017 (unseen, #154) |
|---|---|---|
| A, gap up | 0.041 of a range, 0.12%, t 5.1 | 0.053, 0.19%, t 8.0 |
| A, gap down | -0.071, -0.15%, t -8.6 | -0.076, -0.23%, t -11.3 |
| B, after cost | 0.26% a swap, t 4.9, 6 swaps a year, 0.9% a year on each stock | not scored |

One swap can go badly: the worst in the design years gave up 33% when the stock ran after the open.

**Predicted chance of a pass: A 65%, B 30%.** A 2026 master's thesis (Vainio, University of Turku) reports the same reversal every year
from 2011 to 2024, weaker after 2021, and a loss once spreads and commissions are charged. On the board's own names since
October the rule shows nothing either way: +0.10%, t 0.4 (`test-154/SUMMARY.md`).

## Checks on made-up data

Four random markets: nothing passed. A planted fade passes both parts. Part C tells a bad opening print from a slow giveback.
Made-up Yahoo files, with a missing day and an empty file, read back exactly.

## Files

`test-156/later_bars.py` (builds the table), `gap_trades.py` (A and B), `first_minutes.py` (C), `check_bars.py`, `RUN.md`, `hashes.json`.
