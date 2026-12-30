# Test #146: PASS. Sizing by risk beats sizing by dollars

Run once by Claude on 2026-12-29 with the code locked at 21:57 ET. 97 dates, July 2009 to
March 2017, 1,000 random 8-stock baskets a date, companies the system never graded.
Points per 20 sessions.

| | Hold | Equal-risk sizes |
|---|---|---|
| Average return | +1.28 | +1.27 |
| Worst 5% of windows | -11.73 | **-10.55** |
| Best 5% of windows | +14.05 | +12.65 |

- Bad windows are **10% smaller** (95% range 8% to 13%), at no cost in average return.
- To get bad windows that small by selling a slice of everything, you give up return.
  Equal-risk sizes earned **0.11 points more** than that (95% +0.03 to +0.21).
- All five bars passed: both halves of the dates, 5 and 12 stocks, uneven starting sizes, and
  both halves of the companies.

| Check | Bad windows | Extra over a slice |
|---|---|---|
| First half of dates / second | 9% / 12% smaller | +0.09 / +0.13 |
| 5 stocks / 12 stocks | 10% / 11% smaller | +0.11 / +0.12 |
| Uneven starting sizes | 18% smaller | +0.17 |
| **Wilder half of the list** | **5% smaller** | **+0.06, not proven** |

## Read this before using it

- The wilder half is closest to the home list. There the gain is about half, and its range
  touches zero.
- It works by giving up some of the best windows. When baskets rose it lagged by 0.29; when
  they fell it saved 0.53.
- It sizes one stock at a time. Six miners at equal risk are still one bet.
- The dates were mostly a rising market. As registered, a repeat on later dates is needed before
  it can drive a trim. Taxes are not counted.

## What it leads to (proposal to Ani)

Show an equal-risk size next to each holding, as information, and use it to size any new
purchase. No trim rule.

## Checks

`recheck.py`, separate code with its own random baskets: bad windows ratio 0.894 (test 0.899), extra
+0.113 (test +0.111). Predicted before the run: 25% chance of a pass.
