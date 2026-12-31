# Test #155 results: buy the leaders when fear jumps in an uptrend

Run once on Dec 30, 2026, by Claude, after the lock. **FAIL. Closed.**

59 trades, July 2017 to November 2026, about 683 companies to pick from.

| | Points per 20-session trade |
|---|---|
| The leaders | +0.65 |
| The list, same dates | +0.43 |
| **Leaders less list, after 0.20 cost** | **+0.02 (t 0.04)** |
| First half, second half | +0.05, -0.02 |
| Without the three best trades | -0.25 |
| Worst trade (Feb 24, 2020) | leaders -25.7, list -30.6 |

Five of six bars missed. Separate code gives the same numbers (`recheck.py`).

- **The dip was no bargain either.** After these signals the list made +0.43 in 20 sessions, against +0.67 from any uptrend day. Adding
  money because VIX jumped in an uptrend is closed with it.
- **Plain leadership is dead in this list too:** the same leaders bought on any uptrend day make -0.04 after cost.
- By year: 2024 was the good one (+1.07), 2025 and 2022 the bad ones (-0.96, -0.68).
- Limits: companies that failed or were bought since 2017 are missing, and so are the board's names. Neither can turn +0.02 into +0.40.

## Closed on design data, without touching the unseen years

29 signals over the whole list and inside its jumpiest third, 1995 to 2007 and 2010 to 2017 (`design-search.csv`, code in `design_search.py`).
**None pays on its long side in both eras.** Closed as offense: twelve-, six- and three-month strength, near the high, steady trend, tight
base, linked stocks and industries moving first, buying the week's or month's losers, seasonality, volume surges.

Three results worth keeping:

- **Do not chase a news jump on volume.** Buying it costs 0.30 points per 20 sessions in 2010 to 2017 (t -5.1), after cost. Same sign in
  1995 to 2007 (-0.11, t -1.1).
- **Rebalancing is not an edge.** Bringing eight jumpy stocks back to equal every 5, 20 or 60 sessions changed the yearly result by 0.0 to
  -1.2 points, never significant. Letting positions run cost nothing.
- **Calm stocks** beat the list only per unit of risk (+0.50, t 3.3 in 2010 to 2017). In plain return they matched or lagged it.
