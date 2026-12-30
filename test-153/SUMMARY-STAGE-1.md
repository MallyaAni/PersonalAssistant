# Test #153, stage 1: counting linked stocks as one bet helps a little, not proven yet

Run once by Claude on 2026-12-29, right after the code was locked at 23:07 ET. Idea B only: 97 dates, July
2009 to March 2017, companies the system never graded. Baskets of eight, five of them stocks that move
together. Points per 20 sessions.

| | Hold | Equal-risk sizes (#146) | Linked stocks as one bet |
|---|---|---|---|
| Money in the five linked stocks | 62% | 62% | **46%** |
| Average return | +1.28 | +1.26 | +1.25 |
| Worst 5% of windows | -12.66 | -11.60 | **-11.19** |

- Against holding, the worst stretches are **12% smaller**. Equal-risk sizing gives 8% of that. Counting linked
  stocks together adds the last 4% (95% range 2% to 6%).
- The bar for the extra step was 5% smaller, and the return left over after matching risk is +0.04 with a range that
  touches zero (-0.01 to +0.10). So it does not pass on these dates.
- It is not closed either: it helped in both halves of the dates and with uneven starting sizes, and it does no
  harm when the stocks are unrelated. With two linked groups of four it did almost nothing.

**Outcome: idea B goes to stage 2 with idea A**, on prices from April 2017 to December 2026. That run has late
2018, early 2020 and 2022 in it. Predicted before the run: about 3% smaller, 15% chance of a pass.

## Checks

`recheck.py`, separate code with its own baskets, four random draws: worst stretches 3% to 4% smaller than equal-risk
sizing (ratio 0.960 to 0.970, test 0.964), extra +0.00 to +0.05 (average +0.03, test +0.04).
