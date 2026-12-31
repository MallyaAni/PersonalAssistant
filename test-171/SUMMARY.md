# Test #171, piece 1: per-share figures and dilution. Passes alone, the exact run is still open

December 31, 2026, Claude. Rules locked in `../test-171-registration.md` before any return after February 2017 was joined to these scores. Free data, no options, nothing live.

**Added the same evening:** on about 1,000 smaller companies a week, 2012 to 2017, piece 1 pointed the right way but was not confirmed (order +0.009, t 0.9, `../test-174/SUMMARY.md`). So it has passed once, not twice.

## In plain words

- **Ani was right to count per share.** Companies with few new shares, growing revenue per share, free cash flow and light spending went on to do better than the others. That held in every one of the ten years the test had not seen.
- **The level counts. Trend and acceleration do not.** Which companies stand well today matters. Whether the figures have just turned better or faster says little or nothing.
- **It is an edge over the average stock, not over QQQ.** The best fifth grew 16.1% a year, its list 13.3%, QQQ 19.1%.
- **It would not have picked IREN's kind.** CIFR, APLD, CORZ and WULF stood near the last place for new shares all the time and still rose, by 22% to 24% in 60 sessions on average since they came into the data (2022 to 2024). A rule "never buy a diluter" would have missed them.
- **Not final:** the share counts of 2017 to 2026 are read from stored ranks here, so they are rough. Buddy's machine has the raw filings. The piece passes only if that exact run agrees.

![What happened after companies printed shares, and the score year by year](per-share.png)

## Level, trend or acceleration?

486 weeks, April 2017 to November 24, 2026, about 700 companies a week. Order is the rank correlation with what followed, after market, size and swing are taken out. t counts 13 weeks as one reading.

| Score, 60 sessions | Order (t) | Luck does as well | Best less worst fifth, points a year (t) | Best fifth after costs against its list (t) | Bars |
|---|---|---|---|---|---|
| Letter of today | +0.006 (0.7) | | | | |
| **Level** | **+0.034 (4.1)** | **0.1%** | **+4.5 (2.2)** | **+2.6 (2.7)** | **all four met** |
| Trend | +0.013 (1.9) | 14.6% | +1.1 (0.6) | +0.5 (0.4) | missed two |
| Acceleration | -0.001 (-0.3) | 95.2% | -1.9 (-1.3) | -1.3 (-1.8) | missed all four |
| All three | +0.022 (3.2) | 1.1% | +2.2 (1.4) | +1.2 (1.6) | all four met |

- **20 sessions:** the level meets its bars there too (order +0.018, t 2.8, luck 2.5%, best less worst +4.6). All three together do not (luck 11.0%).
- **Against the letter:** the level's order is 0.029 higher at 60 sessions (t 3.4).
- **I had expected something else.** On the old years the three together looked strongest. The unseen years say: leave trend and acceleration out.

## What carries it

| Unseen years, 60 sessions | Order (t) |
|---|---|
| Few new shares over the year | +0.036 (4.1) |
| Few filings with new shares | +0.027 (3.3) |
| Revenue growth per share | +0.022 (2.7) |
| Free cash flow against the price | +0.015 (2.0) |
| Light spending | +0.008 (1.1) |
| Quarters of cash | +0.008 (1.1) |

**Dilution in money** (looked at afterwards, no bar): companies with over 25% more shares than a year ago trailed the average stock by 7.7 points a year (t -2.1, about 14 a week). Those with fewer shares led by 1.6 (t 2.4).

## Where it does not help

- **Against QQQ:** the best fifth trails by 2.7 points a year (t -0.6). Nobody should trade this alone.
- **Among the jumpiest third,** where Ani trades: best less worst fifth only +2.1 points a year (t 0.5). Not usable there as it stands.
- **As a veto:** the worst fifth trailed its list by only 1.6 points a year (t -1.2).

## What makes the result weaker or stronger

1. **Rough figures** for the unseen years. On old years they agree with the exact ones to 0.94 for the level.
2. **Missing losers.** The unseen list holds only companies that still exist. On old years that shrinks the gap between best and worst fifth from 7.9 to 2.2 points a year. So it works against this piece, not for it.
3. **A cousin was read before.** The simple grade of #160 held free cash flow, spending and share growth among its six groups. Trend, streak, acceleration, issue frequency, runway and growth per share were never read.
4. **Not an industry bet:** inside industries the order is +0.030 (t 4.3).
5. **Known effect.** That companies which issue shares lag those which buy back is one of the better documented effects in the research. That is a reason to believe it, and a reason to expect a small edge.

## What could not be done

- **IREN itself:** the free figures start in October 2025 and hold no share count of a year earlier, probably because it used the forms for foreign companies before. So no score for it.
- **Backlog and contracts:** not in the free figures.

## Next

Buddy: `bash test-171/run.sh` (about ten minutes). It repeats everything here, then runs the exact version from the filings of #160 and prints the final word.

Files: `run.txt` and `results.json` (the one run), `old-years.txt` (study), `recheck.txt` (second program, same numbers), `after.txt` (looks taken afterwards, no bar), `analysis-rules.md` (the bar for every piece).
