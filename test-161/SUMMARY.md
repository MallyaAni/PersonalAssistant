# Test #161 results: training for the market of the day

Run once on Dec 30, 2026, by Claude, after the lock (`bf462d7`). **Not a pass. Adapting models on these prices are closed.**

## For Ani

- The model of #158 learned "strong, calm stocks near their high do better". That paid to 2020. After 2020 it paid one year and cost the next.
- **Training only for the new market did worse, not better.** A model that knows just the last three years lost 0.43 points per 20 sessions from 2021 on. The one that remembers
  everything lost 0.15. The likely reason: by the time a model has learned the new pattern, the pattern has turned again.
- **Two models, one for good markets and one for bad ones, did the same as one model.** The 200-day average and VIX do not show when this pattern stops paying.
- So the answer is not a cleverer switch on the same prices. It is three things: new information (#160, the raw company figures), a long memory with a retrain each January, and a stop
  rule agreed before the first trade.

## Numbers

491 weekly dates, April 2017 to November 2026. Points per 20 sessions, best fifth against holding its own group, after costs. Every way is the average of five seeds.

| Jumpiest third | Whole record | To 2020 | From 2021 |
|---|---|---|---|
| Plain: everything so far (#158) | +0.24 (t 1.0) | +0.86 (t 1.8) | -0.15 (t -0.6) |
| **Tested: own model above and below the 200-day average** | **+0.26 (t 1.1)** | +1.00 (t 2.1) | **-0.21 (t -0.8)** |
| Shown: recent weeks count more, half after one year | -0.12 (t -0.6) | +0.15 (t 0.4) | -0.28 (t -1.4) |
| Shown: last three years only | -0.31 (t -1.7) | -0.12 (t -0.4) | -0.43 (t -2.0) |
| Needed | +0.30, t 3.0 | above zero | above zero |

| Whole list | Whole record | To 2020 | From 2021 |
|---|---|---|---|
| Plain: everything so far (#158) | +0.10 (t 0.4) | +0.55 (t 1.3) | -0.18 (t -0.7) |
| **Tested: own model above and below the 200-day average** | **+0.10 (t 0.5)** | +0.49 (t 1.3) | **-0.15 (t -0.6)** |
| Shown: recent weeks count more, half after one year | -0.16 (t -0.9) | +0.08 (t 0.2) | -0.30 (t -1.7) |
| Shown: last three years only | -0.15 (t -0.9) | 0.00 | -0.25 (t -1.4) |

- **Tested way less the plain way on the same days:** +0.02 (t 0.2) in the jumpy third, -0.01 (t -0.2) on the whole list. The +0.14 of the old years did not come back.
- **Last three years only, less the plain way:** -0.55 (t -2.5) and -0.26 (t -1.3).
- **Confirmed with separate code** and another tree library (`recheck.py`, before costs, jumpy third): plain +0.27, two models +0.18, last three years -0.24. The last three years
  less the plain way: -0.51 there (t -1.8).
- By year, plain and tested, jumpy third: 2017 +0.40 and +0.45, 2018 +0.28 and +0.40, 2019 +0.46 and +0.87, 2020 +2.17 and +2.12, 2021 -0.55 and -0.41, 2022 +0.41 and +0.09,
  2023 -0.71 and -0.82, 2024 +0.87 and +0.75, 2025 -0.10 and -0.02, 2026 -0.82 and -0.84.
- The list stood below its 200-day average on 20% of the later dates.
- **Limits.** #158 was already known to fail on these years, so this was a second look with a higher bar. Companies that disappeared after 2020 are missing.

## What stays

- Learn from every year. Retrain each January. The market's state is an input, not a switch.
- The stop rule in `../test-161-registration.md`, for any model that ever goes live. It caps a bad start at 7 to 9 points behind the group. It cannot tell a bad year from a dead model.
- These price inputs reopen only with new years or new information.
