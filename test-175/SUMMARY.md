# Test #175, piece 2: the cross can be seen coming, but it does not pay. Not passed

December 31, 2026, Claude. Asked for by Ani. Rules locked in `../test-175-registration.md`: only the study years had been looked at, the three other sets were read once. Free data, no options, nothing live.

![Left: what crosses are worth on three sets. Right: which chart readings know something](analyst.png)

## In plain words, for Ani

- **Yes, the turn can be seen before the cross.** 89% of the weekly 21/50 crosses were announced a week or more ahead, the middle one three weeks. After a warning 67% crossed within eight weeks, without one 6%.
- **But the warning is about the lines, not about the money.** After an announced or a fresh cross, stocks did about what the average stock did. On one set a bit worse, on the next a bit better.
- **What leads knows less than what lags.** Slope, curve, closing gaps and speed ranked stocks like a coin on the week chart and slightly the wrong way on the day chart. The slow lines on the month chart ranked best.
- **The timeframes do matter.** Month knows most, week a little, day nothing.
- **One thing was right on all four sets:** jumpy stocks whose 21-week average *stands* under the 50-week one lagged by 2 to 10 points a year. Too weak to pass, worth keeping an eye on.
- **Weight in the grade: zero in anything that trades.** The best chart score, with weights learned from the evidence alone, names the better of two stocks 50.7 times out of 100. On $1,000 that is worth about 70 cents a week, and one trade costs about $2.

## Your two examples

| Weekly 21/50 | Warning | Cross | What the stock did next |
|---|---|---|---|
| IREN down, 2026 | 3 weeks before, -20% until the cross | November 6, 2026 | **-33% in 4 weeks. The signal was right** |
| IREN down, 2025 | 4 weeks before | April 18, 2025 | **+50% in 4 weeks, +190% in 12. The same signal was wrong** |
| IREN down, 2023 | 3 weeks before | October 27, 2023 | +11% in 4 weeks, +35% in 12 |
| LRCX down, 2024 | 4 weeks before | November 22, 2024 | -1% in 4 weeks, +14% in 12 |
| LRCX now | announced | not yet on my prices: the 21 stood 0.2% above the 50 on December 29. A chart without dividends can show it as crossed | open |

One right, three wrong or flat. The big test says the same with 3,351 crosses.

## Numbers

**1. Does a score rank stocks?** Main list, 486 weeks, about 700 companies, 40 tries. Bar for luck: 0.8%.

| Score, next 5 sessions | Order (t) | Luck does as well | Best less worst fifth, points a year | Best fifth after costs against its list | Smaller companies | 1998 to 2010 |
|---|---|---|---|---|---|---|
| **Learned from the evidence** | **+0.022 (4.4)** | **0.1%** | +3.7 (t 0.8), both halves | **-1.1, missed** | +0.008 (1.6) | +0.011 (1.9) |
| **Lines, month** | **+0.021 (3.6)** | **0.6%** | -2.3, missed | -1.9 | +0.007 (1.2) | +0.003 (0.5) |
| Lines, week | +0.013 (2.6) | 7% | -0.8 | -2.2 | | |
| Lines, day | -0.002 (-0.5) | 99% | -4.6 | -6.4 | | |
| Alignment 0 to 9 | +0.009 (1.9) | 25% | -2.0 | -6.2 | 0.000 (0.0) | -0.006 (-1.0) |
| Early, all | +0.002 (0.4) | 89% | -4.8 | -6.4 | -0.001 (-0.1) | -0.016 (-2.6) |
| Early, day | -0.008 (-1.7) | 100% | -8.6 | -11.8 | 0.000 (-0.1) | -0.021 (-4.1) |

The learned score met five of six bars. It misses "pays after costs", at 10, 20 and 60 sessions it misses the bar for luck. Its largest weights: month 21 over 50 (+12%), month gap opening (-11%), month curve (-10%). It bets on the slow trend and against its acceleration.

**2. Avoid or enter?** 36 tries, points a year against the average stock, held 60 sessions (t). Best of all: luck does as well in 67% of cases.

| | Study | Main list | Smaller | 1998 to 2010 |
|---|---|---|---|---|
| Jumpy, week 21 stands under 50 | -4.9 (-2.4) | -2.4 (-1.0) | -2.6 (-1.2) | -9.6 (-2.5) |
| Jumpy, crossed under in the last 4 weeks | -0.9 | -0.9 (-0.3) | -1.8 (-0.4) | -2.8 (-0.6) |
| Jumpy, cross under announced | -1.3 | -6.1 (-1.6) | +5.7 (1.6) | -7.9 (-1.4) |
| All, cross over announced | -4.6 | -2.2 (-0.9) | -2.0 (-1.0) | -9.0 (-3.0) |
| All, all nine lines up | +0.2 | -2.4 (-1.5) | +0.2 (0.1) | -2.7 (-0.9) |

**Buying on a bullish cross was worse than the average purchase** on nearly every set.

**3. Sell on a cross?** 8 rules, 16 tries. The best added 0.3 points a year after costs (day and week both under, jumpy, t 0.9), luck does as well in 39% of cases or more. The worst purchases ended at -40% instead of -41% with the weekly cross. As protection it is nearly useless, #173 shows what works better.

**4. VWAP and volume:** only on the two repeat sets, because the main list has no volume here after 2017. Wrong way on both: -0.002 (t -0.3) on smaller companies, -0.011 (t -1.8) from 1998 to 2010. The range (ATR from closes) knew nothing on the study years.

## What to keep in mind

- **Missing losers** tilt the main list and 1998 to 2010 against "avoid". The smaller companies include the failed ones, and there the state reads -2.6, too.
- **Crosses on calendar weeks and months,** rankings on bars that end today. EMA on log prices with dividends.
- **#169 had read other chart scores on these years.** That is why the bar was 0.8% and three sets had to agree.

## Checks

`recheck.py`, separate code: month lines, early day readings and the weekly state agree within 0.0005 and 0.1 points. Self-test: no reading uses a price after its day.

## Next

- **On the page, if Ani wants it:** "21 crosses 50 in about three weeks if this goes on". As a fact about the chart, not as a signal.
- **For Buddy, optional:** volume for the main list after 2017 lies in the Yahoo answers of #153. With it VWAP and volume can be judged there as well. My odds: 3%.

Files: `run.txt`, `results.json` (the one run), `old-years.txt` (study), `recheck.txt`, `analysis-rules.md`, `signs.json`.
