# Test #172, piece 4: getting better does not matter. Being good meets the bar weakly, then fails the repeat

December 31, 2026, Claude. Rules locked in `../test-172-registration.md` before any return after February 2017 was joined to these scores. Free data, no options, nothing live.

## In plain words

- **The trend of the business tells nothing.** Companies whose sales growth, margins or returns were improving did not do better than others. Not on old years, not on new ones.
- **A fresh pick-up tells nothing either.** It looked best on the old years (t 2.2) and was gone on the unseen ones (t 0.5). That is why a second set of years matters.
- **What passes is the level:** growing, profitable companies with a good return on equity did a little better over the next 20 sessions.
- **I do not trust that pass yet.** It meets every bar as written, one of them by a hair: on the old years the same score knew nothing (+0.001, t 0.1). In money the gap between best and worst fifth is 2.7 points a year and could be chance (t 0.8).
- **So it had to show itself again** on companies nobody here had looked at. **It did not** (#174, luck does as well in 17% of cases). Piece 4 is out.

## Numbers

486 weeks, April 2017 to November 24, 2026, about 700 companies a week. Order is the rank correlation with what followed, after market, size and swing are taken out.

| Score | Order, 20 sessions (t) | Luck does as well | Order, 60 sessions (t) | Best less worst fifth, points a year, 20 sessions (t) | Old years, 20 sessions (t) | Bars |
|---|---|---|---|---|---|---|
| Letter of today | +0.003 (0.5) | | +0.006 (0.7) | | +0.010 (1.2) | |
| **Level** | **+0.023 (3.0)** | 1.7% | +0.034 (3.0) | +2.7 (0.8) | **+0.001 (0.1)** | met at 20. At 60 the old years point the other way |
| Trend | +0.005 (1.0) | 55% | +0.006 (0.8) | -0.5 (-0.2) | +0.006 (1.0) | missed |
| Acceleration | +0.003 (0.5) | 78% | +0.003 (0.5) | +0.6 (0.3) | +0.009 (2.2) | missed |
| All three | +0.017 (3.1) | 1.6% | +0.024 (2.9) | +1.8 (0.8) | +0.006 (0.8) | met at 20, carried by the level |

- **Best single measures at 60 sessions:** cash return +0.027 (t 2.0) and return on equity +0.026 (t 2.7), both levels.
- **Year by year** the best fifth led the worst in 7 of 10 years, not in 2021, 2022 and 2026.
- **Not an industry bet:** inside industries +0.019 at 20 sessions (t 3.7).
- **Overlap with piece 1:** the two levels agree to 0.35. Once piece 1 is taken out, piece 4 still knows +0.017 at 20 sessions on the unseen years (t 2.3), but -0.009 on the old ones (t -1.0). Piece 1 keeps its knowledge in both.
- **Missing losers** do not explain the pass: on old years, survivors alone make the level look worse, not better.
- **Against QQQ:** the best fifth trails by 3.9 points a year (t -1.2).

## Checks

`recheck.py`, separate code: order and money of the level agree to the last digit shown. The level needs no history, so rough and exact are the same thing here. Trend and acceleration are rough (agreement 0.94 and 0.73 on old years).

## Next

Buddy, only if you want the exact trend as well: `python3 business.py exact` with the files of #160, after `test-171/run.sh`. The verdict on the level does not depend on it.

Files: `run.txt`, `results.json` (the one run), `old-years.txt` (study), `recheck.txt`, `after.txt` (looks taken afterwards, no bar), `analysis-rules.md`.
