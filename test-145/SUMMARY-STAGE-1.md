# Test #145, stage 1: two ideas closed, one still open

Run once by Claude on 2026-12-29, right after the code was locked at 21:17 ET
(`hashes.json`). 70 entry dates, August 2011 to February 2017, about 920 US
companies a date that the system never graded. Points per 20 sessions.

| Idea | After cost | t | 90% range | Predicted | Outcome |
|---|---|---|---|---|---|
| 1 value as a score | -0.14 | -0.71 | -0.45 to +0.18 | +0.05 | **CLOSED** |
| 2 share-count growth as a veto | +0.20 | +1.21 | -0.07 to +0.48 | +0.20 | **open** |
| 5 profitability instead of growth | -0.13 | -0.88 | -0.38 to +0.12 | +0.15 | **CLOSED** |

The smallest edge worth using was set at +0.30. For value and profitability
even the top of the range is below it.

## What this means for the grade

- Value carries 55% of the grade. On companies the system never saw, cheap
  stocks did no better than expensive ones in the same industry.
- Swapping revenue growth for profitability does not help. Revenue growth
  itself, shown for comparison, was -0.10 (t -0.63).
- No part of the grade has passed on unseen companies. Value is closed, revenue
  growth showed nothing, and tone and rotation have not been tested there. The
  letter describes a company. It is not a reason to buy, sell or move.
- As registered, I propose zero weight for value when the formula next changes.
  The formula stays frozen and nothing changes live.

## Idea 2 is parked, not passed

- Heavy issuers lagged the list by 0.20, as predicted, but t 1.21 is weak and
  the second half of the dates shows almost nothing (+0.37, then +0.04).
- To pass, stage 2 would have to come in near +0.44, twice stage 1. I put that
  at about 1 in 10.
- Stage 2 needs prices that keep delisted companies. The cheapest source found
  that also handles spin-offs is Sharadar, $39 for one month of full history.
  Its terms keep the full file away from hosted AI services, so the locked code
  would run on Ani's machine and only results would leave it.
- **Decision: no data pull and no purchase now.** It reopens if such data arrives
  for another reason, under the same locked rules.

## Other readings (no bar)

| | Value | Share count | Profitability |
|---|---|---|---|
| First / second half | +0.04 / -0.31 | +0.37 / +0.04 | -0.49 / +0.22 |
| Rising market (62 dates) / falling (8) | -0.10 / -0.42 | +0.24 / -0.12 | -0.13 / -0.19 |
| Also matched on size and momentum | -0.05 | +0.24 | -0.15 |
| Without its best industry | -0.18 | +0.14 | -0.20 |
| At 2.5 times the cost | -0.24 | +0.12 | -0.22 |
| Best 30% against the list | -0.06 | | -0.01 |
| Held 60 sessions, per 20 | -0.04 | +0.32 | -0.06 |

12-month momentum, for comparison: +0.29 (t +1.09).

## Checks

- Signals in the rows file are identical to the ones hashed before the run.
- `recheck.py`, separate code, gives the same three means and t values.
- The signals measure what they claim: over the same windows the value spread
  moves with the published US value factor (correlation 0.53) and the momentum
  spread with published momentum (0.68). Window and calendar month do not line
  up, which caps these near 0.7 (the list against the published market: 0.70).
- The published value factor was weak in these years too: +0.15 per 20 sessions,
  t 0.75. The null result is not a quirk of my signal.

## Limits

- These years were poor for value in general. The registered rule still closes
  it: a part that holds 55% of the weight has to show something.
- Companies gone before March 2015 are missing from the early dates.
- This says nothing about the timing rules or about names on the home list.

## Reproduce

Commands are in `../test-145-registration.md`. The rows file is rebuilt from the
two public repositories, so it is not committed here. Unpacked, its sha256 is
`015aff98d2bedd147bcd45a5763291fb8e6d6fe159b0b9c868f4b182c12f8363`.
Prices and filings: pystock-data (c) Chang-Hung Liang, CC BY-SA 4.0.
