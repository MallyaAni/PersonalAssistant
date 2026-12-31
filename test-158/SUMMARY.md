# Test #158 results: the first model

Run once on Dec 30, 2026, by Claude, after the lock. **Not a pass. Both questions are closed for these inputs.**

491 weekly dates, April 2017 to November 2026. Points per 20 sessions, best fifth against holding its own group, after costs.

| | Jumpy stocks | Whole list | Needed |
|---|---|---|---|
| **Whole record** | **+0.26 (t 1.1)** | **+0.10 (t 0.4)** | +0.30, t 2.2 |
| To 2020 | +0.86 (t 1.8) | +0.55 (t 1.3) | above zero |
| **From 2021** | **-0.12 (t -0.5)** | **-0.19 (t -0.7)** | above zero |
| Best fixed rule from the same parts | +0.33 (t 0.9) | -0.30 (t -1.3) | model at least as good |
| Growth a year, model against group | 17.6% against 13.7% | 13.1% against 11.4% | |
| April 2017 to November 2020 only: model, QQQ with dividends | 20.9%, 24.4% | 19.1%, 24.4% | |

- **It worked for a decade and then stopped.** Among jumpy stocks: +0.42 on 2010 to 2017 (old years), +0.86 to 2020, nothing since. By year: 2017 +0.35, 2018 +0.21, 2019 +0.58,
  2020 +2.16, 2021 -0.45, 2022 +0.49, 2023 -0.75, 2024 +0.90, 2025 -0.09, 2026 -0.80.
- **A model did not beat a rule.** Among jumpy stocks a plain "strong, near its high, calm" ranking did as well: +0.59 to 2020 and +0.16 from 2021 (t 0.4). That is not evidence either.
- **Confirmed with separate code** and a different tree library (`recheck.py`, before cost): +0.86 to 2020, -0.11 from 2021.
- **The narrower company set after 2020 is not the reason.** On the same years (July 2017 to October 2020) the wide set, the 783 survivors in the same file and the 783 in the #153 file give +1.00,
  +0.95 and +0.90.
- **The board's names, 2017 to 2020 only (57):** correlation 0.061 (t 1.7), best third ahead of the worst third by 0.82 (t 1.4). Suggestive, and from the years when it still worked.

## What was tried on old years before the lock

- **Targets:** five (table in `../desk/model-plan-2026-12-30.md`).
- **Inputs:** sets of 12, 10, 8, 6, 5, 4 and 3, each input dropped in turn, and the grade's votes added.
- **Forms:** straight lines, straight lines split by regime, with curves, trees of depth 2, 3 and 5. All between 0.045 and 0.048 except the plain straight line (0.015).
- **Training:** frozen in 2009, retrained yearly, jumpy stocks only, plain return as the answer, a 30-week gap, another random seed, shuffled answers (0.006).
- **How fragile it is:** another definition of "the market" moved the old-year result by 0.14. I kept the plain one, which scored lower.
- **Old-year sample for the entry models:** 2,989,054 stock-days (which end of the day) and 151,725 decision points in the 2016 minute prices (rest of the day).
