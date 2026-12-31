# Test #158: a small model that ranks stocks for the next 20 sessions

Registered Dec 30, 2026, before any pick of this model after March 2017 was scored. Branch `claude/first-model`. Author: Claude (lead).
Asked for by Ani: a model instead of fixed rules, few inputs, old years for training, unseen years for the test, no waiting period.

## Question

Can one small model, trained on old years, pick stocks that beat holding their own group after costs in years it never saw?

- **Jumpy:** inside the jumpiest third of the list, the kind of stock on the board.
- **All:** on the whole list.

The two are judged apart. Because two questions are asked, each needs t 2.2 instead of 2.0.

## Why this target first

Measured on old years only (2004 to March 2017, always predicting ahead). Correlation is between the model's order and what followed, 0 to 1.

| Target | Small model | Best simple yardstick | Verdict |
|---|---|---|---|
| **Which stocks do better over 20 sessions** | 0.041 (t 3.0) | 0.007, twelve-month strength alone | **First model** |
| How much a stock will swing | 0.760 | 0.740, its own 60-day swing | A model adds almost nothing. The live risk display is enough |
| Which end of the day to buy at | 0.089 (t 22) | the fixed gap rule | Predictable, but worth 0.016% a purchase since 2010, and nothing on the board's names |
| The rest of the day, from VWAP, EMAs, levels and the clock | 0.010 (t 0.9) | VWAP alone 0.002 | Nothing to learn from 103 days of minute data |
| Market up or down | about 12 independent years | #62 | Too few examples for any model |

## Inputs: six, all known at the close, all from daily returns

| Family | Input |
|---|---|
| Trend | twelve-month strength, last month left out |
| Trend | price against its 21-day average, in units of the stock's swing |
| Level | distance to the 52-week closing high, same units |
| Risk | 60-day swing |
| Regime | the list against its own 200-day average |
| Regime | VIX against its ten-day average |

The first four are ranks within the list. **Tried on old years and left out because they added nothing:** 20-day VWAP, volume, last week, last month,
overnight against daytime gains, and the grade's value and fundamental votes (best fifth +0.49 without the grade, +0.48 with it, 2013 to 2017; the
grade alone 0.008, t 0.8). The hard limit is 12 inputs.

## Model and training

- 150 trees of at most 8 leaves (LightGBM), settings fixed before the first fit and never tuned. A bigger model (300 trees of 31 leaves) was no better on old
  years, and a straight-line model misses the pattern unless it is told the regime.
- **Answer it learns:** the next 20-session return per unit of swing, as a rank within the date. Bought one session after the signal.
- **Past:** 561,726 rows on 811 weekly dates, 2001 to March 2017. From 2010 failed companies are included.
- **Walk-forward:** trained from scratch each January on every row whose 20-session answer was complete by November 25. That leaves a gap of five
  weeks before the first prediction.
- It trains in seconds on two processor cores. More computing power would only help it memorise.

## Unseen data

| | Source | Companies | Dates |
|---|---|---|---|
| A | public Qlib daily prices | about 1,400 | April 2017 to October 2020 |
| B | `test-153/later-prices.npz` | 783 | October 2020 to December 2026 |

One continuous record. **Limits.** Failed and bought companies are missing after 2017 (87% of jumpy rows on old years were survivors, and leaving the rest out
changed the result from +0.60 to +0.59). The board's names are only in A, 57 of them, kept apart. Test #155 already showed that plain
twelve-month leaders earned nothing extra on part of these years. That is a cousin of one input, so I expect less than on old years.

## Bars, on the unseen record

1. The best fifth beats holding its group by at least 0.30 points per 20 sessions after costs (0.10 per unit traded), t at least 2.2.
2. Above zero both to 2020 and from 2021.
3. Above zero after its market exposure is taken out.
4. Above 97.5% of worthless picks.
5. At least as good as the best fixed rule from the same parts (strong, near the high, calm). Otherwise the rule is enough.

**Kill:** any miss closes that question for these inputs. No second setting is tried on these years.

**What a pass would mean.** "Better than other stocks of the same kind." To be offered as a portfolio of its own it must also beat QQQ with dividends
over the same days, because that is what she could hold instead. For the board it must also order the board's names correctly. Then Ani decides.

## What to expect

| Old years 2010 to March 2017, failed companies included | After cost, per 20 sessions | t | Growth a year |
|---|---|---|---|
| Jumpy: best fifth against the group | +0.42 | 1.9 | 15.0% against 9.3% |
| All: best fifth against the list | +0.19 | 1.1 | 15.3% against 12.7% |
| QQQ, price only | | | 16.2% |

It does not clear its own bars on old years, and it does not beat QQQ there. **Predicted chance of a pass: jumpy 20%, all 8%.**

## Checks on made-up data

Four random markets: none passed. A planted pattern that flips when the market crosses its 200-day average is found (t 6.4) and beats the fixed rule. Learned from
shuffled answers it finds nothing (t 1.0). Changing every later price changes no pick, retraining included.

## Files

`test-158/pick_model.py`, `plan.json`, `rows-2001-2009.npz`, `rows-2010-2017.npz` (training rows, ranks only), `qqq-2017-2020.npz`, `hashes.json`.
