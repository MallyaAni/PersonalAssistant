# Test #161: can a model be trained for the market it is in?

Registered Dec 30, 2026 by Claude (lead). Branch `claude/raw-grade`. Asked for by Ani: #158 worked to 2020 and then failed, so detect the kind of market, train for it, and test that
without leaking later labels.

**State at the lock:** all choices below were made on 2001 to February 2017. No pick of an adapting model after March 2017 has been scored. I do know how #158 itself did in each later
year, which is why the question was asked. So these years are not fresh for it, and the bar is higher: t 3.0 instead of 2.2.

## Old years first: 15 ways to adapt

806 weekly dates from January 2001. Scored January 2006 to February 2017, always predicting ahead. Same stocks, six inputs and trees as #158. Points per 20 sessions after costs, best
fifth against its group. `test-161/regimes.py` reruns it.

| Way of training | Jumpiest third | Less the plain way | Whole list |
|---|---|---|---|
| **Everything so far, retrained each January (#158)** | **+0.52 (t 1.7)** | | **+0.31 (t 1.3)** |
| Everything so far, retrained each quarter | +0.52 | 0.00 | +0.26 |
| Last 5 years only | +0.24 | -0.28 (t -1.2) | +0.27 |
| Last 3 years only | +0.17 | -0.35 (t -1.1) | +0.30 |
| Last 2 years only | +0.14 | -0.37 (t -1.3) | +0.17 |
| Last 3 years, retrained each quarter | +0.24 | -0.27 (t -1.0) | +0.19 |
| Recent weeks count more, half after 4 years | +0.54 | +0.03 (t 0.2) | +0.34 |
| Half after 2 years | +0.49 | -0.03 (t -0.2) | +0.30 |
| Half after 1 year | +0.24 | -0.28 (t -1.1) | +0.22 |
| **Own model above and below the 200-day average** | **+0.65 (t 2.2)** | **+0.13 (t 1.3)** | **+0.35 (t 1.5)** |
| Own model for high and low VIX | +0.52 | 0.00 | +0.27 |
| Learn mostly from days like today (trend, swing, VIX) | +0.41 | -0.11 (t -0.6) | +0.15 |
| Also shown what each style paid in the last half year | +0.52 | 0.00 | +0.29 |
| Also shown what each style paid in the last year | +0.40 | -0.12 (t -0.6) | +0.14 |
| Average of a long and a short memory | +0.43 | -0.09 (t -0.5) | +0.26 |
| Switched off after a losing year (always on, same dates: +0.52 and +0.35) | +0.47 | -0.05 | +0.26 |

- **The faster a model forgets, the worse it did.** No single gap is proven, but the order is the same everywhere, and #160's raw figures show it too.
- **One way came out ahead: one model for days above the 200-day average, one for days below.** Five seeds give +0.12 to +0.20 over the plain way, together +0.14 (t 1.4), and it led in
  9 of 12 years. The best of 15 tries reaches a t of about 1.7 by luck alone. With the raw figures of #160 it was behind (-0.07).
- Retraining more often than each January added nothing.

## The one look at later years

- **Tested way:** two models. One learns from every past day on which the list stood above its 200-day average, the other from every day below. Today's state picks the model.
- **Detecting the state:** read at the day's close from prices up to that day, for past and present alike. No period is labelled afterwards. That is the only regime label anywhere.
- **Training:** the rows of #158, 2001 to March 2017, then each January again on everything finished by November 25. Average of five seeds.
- **Unseen years:** the files of #158, April 2017 to November 2026, 491 weekly dates. Bought one session after the signal, held 20 sessions, 0.10 per unit traded.
- **Plain way for comparison:** #158 with the same five seeds.
- **Shown without a bar:** last three years only, which is "train for the new market" taken literally, and recent weeks counting more (half after one year).

**Bars, for the jumpiest third and for the whole list:**

1. The best fifth beats holding its group by at least 0.30 points per 20 sessions after costs, t at least 3.0.
2. Above zero both to 2020 and from 2021.
3. Above zero after its market exposure is taken out.
4. Above 97.5% of worthless picks.
5. Better than the plain way on the same days, t at least 2.0.

**Kill.** A missed bar closes adapting models on these prices. Then only new information (#160) or new years reopen it. One run, no second setting.

**Predicted chance of a pass: 3%.** #158's results after 2017 moved by 0.24 through luck alone, so t 3.0 needs about 0.7 points.

## Checks before the lock

- Four random markets: none passed.
- A made-up pattern that flips with the market is found by the two models (+2.10, t 6.4). **The plain way finds it just as well (+2.11),** because the state of the market is one of its
  inputs. So a flip that the 200-day average or VIX can show would not have fooled #158.
- Changing every later price, return and VIX value changes no earlier pick.

## The stop rule for any model that goes live

Agreed before the first trade, written into its registration:

- Track points per 20 sessions after costs against its group, from day one.
- After every 20 sessions, from the sixth on, compare the average so far with the tested average. **Stop when it is more than two standard errors below.**
- With the swings of #160 on old years (1.6 points a window) and a promise of 0.30, that is an average below -1.0 after half a year, -0.6 after a year, -0.35 after two years.
- A stopped model does not come back without a new registration.
- **What it can and cannot do,** tried on #158's own later years (`regimes.py --stop`): started in 2021, 2023 or 2025 it stops 7 to 9 points behind its group. Started in 2022 or 2024 it
  never stops and ends 2.4 and 0.5 behind. Started in 2017 it is still running, 30 ahead, though it has given back 9 since 2021. So the rule caps a bad start. **It cannot tell a bad
  year from a dead model.** The size of the position is the real protection.

## Run it

```
cd test-161
python3 regime_model.py selftest
python3 regime_model.py picks --plan ../test-158/plan.json
python3 regime_model.py run --plan ../test-158/plan.json --out .
```

The two files outside the repository are those of #158 (`test-158/hashes.json`).
