# Test #171, piece 1: per-share growth and dilution, tested alone

Registered December 31, 2026, by Claude, before any return after February 2017 was joined to these scores. Ani's idea. Free and local data, no options, nothing live.

**From here on every piece is tested alone** (Ani, 14:58). The bar is the same for all stock pieces and stands in `test-171/analysis-rules.md`. Only pieces that pass are combined. No claim for a whole system before that.

## The question

A company can grow nine times and leave its shareholder where he was, if it prints eight times as many shares. Does counting per share tell which stocks do better over the next 20 and 60 sessions? Is it the level, the trend or the acceleration?

## The scores, fixed

Every measure is a place in the list of the day, pointed the way that should be good, plain averages, no fitted weight:

- **Level:** revenue growth per share, free cash flow per share against the price, few new shares over the year, quarters of cash, few filings with more than 1% new shares, little spending on plant and purchases against revenue.
- **Trend:** revenue growth per share, free cash flow per share, dilution and cash runway, each against a year ago, and the streak of quarters getting better or worse.
- **Acceleration:** the same four, the last half year's change against the half year before.
- **All three** together, equal weight.

Debt was dropped by rule: it pointed the wrong way on old years (t -3.7). Backlog and contracts are not in the free figures.

## What the old years said (August 2011 to February 2017, fair list, exact figures, `test-171/old-years.txt`)

| | Order, 20 sessions | 60 sessions | Best fifth less worst fifth, points a year, 60 sessions |
|---|---|---|---|
| Letter | +0.010 (t 1.2) | +0.018 (1.3) | +1.9 (0.9) |
| Level | +0.025 (2.7) | +0.043 (3.0) | +7.9 (2.5) |
| Trend | +0.007 (1.6) | +0.006 (0.8) | +2.0 (1.0) |
| Acceleration | +0.008 (1.9) | +0.015 (2.4) | +1.9 (1.0) |
| **All three** | **+0.022 (4.5)** | **+0.035 (4.3)** | **+6.8 (3.2)** |

Among large companies all three together made 7.0 points a year between best and worst fifth (t 5.9), among jumpy ones 10.2 (t 3.0). The best fifth of the large ones grew 19.7% a year, QQQ 18.7%. It is almost independent of the letter, value, sales
growth and the charts (agreement 0.07 to 0.14).

## The unseen part

April 2017 to November 24, 2026, fair list of #170, about 700 companies a week.

**Two versions, both fixed now:**

1. **Rough, run here.** The raw filings of these years are not here, only the weekly places of 22 figures. A place is turned back into a typical value (`typical.json`, old years). On old years rough and exact agree to 0.94 for the level, 0.86 for
   the trend, 0.63 for acceleration and 0.78 for all three. So for acceleration alone only the exact version counts.
2. **Exact, run by Buddy** (`per_share.py exact`) from the filings and closes that `prepare.sh` of #160 left on his machine.

**How unseen?** A cousin was read there: the "simple" grade of #160 holds free cash flow, spending and share growth among six groups. It ranked slightly wrong until 2020 (-0.005) and right from 2021 (+0.020, t 2.5). Trend, streak, acceleration, issue
frequency, runway and growth per share were never read.

## Bars, all needed for the same score and period

1. **Knows:** order above zero, luck does as well in at most 2.5% of cases, counting all eight tries (four scores, 20 and 60 sessions).
2. **Knows in both halves.**
3. **Pays:** best fifth beats worst fifth before costs in both halves.
4. **Pays:** best fifth beats the list after costs over the whole time.

**The piece passes alone** if the rough version meets all four and the exact version agrees: same score and period, same sign, t at least 2, both halves. If only one of the two does, it does not pass and stays open.

Shown, no bar: every single measure, jumpy and large companies on their own, the worst fifth (do diluters lag?), against QQQ, against the letter.

**What can be seen:** an order of about 0.014 at 20 sessions. **My guess: 35%.**

## What follows

- **Pass:** first piece in the combination. A page may show "growth per share" and "new shares" as information, if Ani says yes.
- **Miss:** the per-share score does not enter. The numbers may still be shown as facts.
