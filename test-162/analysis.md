# The data analysis behind Test #162

Three questions, in this order. The rules for the second and third were written before looking (analysis-rules.md).

## 1. Why did the grades of #160 carry information and still make no money?

This uses April 2017 to November 2026, years that are already spent. It explains, it proves nothing new. Program: test-160/recompute.py.

- **The information is tiny.** The best grade (company figures plus price) names the better of two stocks **50.6 times out of 100**. The learned grade 50.4,
  the simple one 50.3, today's formula 50.1. With 660 names a week that is enough to be visible, and far too little to pay for trading.
- **All the money is in a few names.** The jumpiest third made 1.32 points per 20 sessions on average. Without its best 5% of names each month it lost
  0.17 points. Those few names made 28 points each.
- **The new grades hold fewer of them than chance.** Chance is 5.2%. The full grade's best fifth held 3.2%, the learned one 3.5%, the simple one 4.5%, today's formula 5.6%.
  They also hold fewer of the worst names. They pick steady stocks, are right a little more often, and miss what pays.
- **Company size does not help.** Among the largest third the full grade's order was strongest (0.028, t 3.0) and still worth only 0.02 points after costs.
- **The starting line is wrong.** The equal-money list grew 11.7% a year, QQQ 19.0%.

The register shows the same shape in #55, #57 and the exit tests: rules that are right more often lose in total, because they miss the few big winners.

## 2. Can a model be aimed at the big winners? No

Old years only, January 2013 to March 2017, always predicting ahead, 22 company figures and four price places. Best fifth of the jumpiest third:

| What the model was taught | Points per 20 sessions before costs | Holds of the best 5% | Holds of the worst 5% |
|---|---|---|---|
| place by return per unit of swing (as in #160) | +0.42 | 3.1% | 2.4% |
| return in points | +0.23 | 4.0% | 3.7% |
| place by plain return | +0.43 | 3.9% | 3.2% |
| best tenth less worst tenth | +0.13 | 4.1% | 4.0% |
| **best tenth** | **+0.06** | **10.3%** | **10.1%** |

The last model does find big winners, twice as many as chance. It finds just as many of the worst losers. Before the fact they look alike. No answer beats the present
one by 0.15 points in both halves, so the idea is closed and no test is spent on it. Company figures alone and prices alone say the same.

## 3. How much of the market to own, and when

US market, 1885 to 1998, above Treasury bills. Program: explore.py prints every setting tried.

| State at the close | What followed, a year | Swing | Share of days |
|---|---|---|---|
| above the 200-day average | **+11.0%** (t 7.1) | 13.6% | 63% |
| below it | **-1.3%** (t -0.4) | 20.9% | 37% |

- Above was positive in all six 19-year blocks and better than below in all six.
- The swing of the next month is predictable (0.63), its return hardly (0.05 from the swing, 0.07 from the trend). The gain comes from being out
  of the way when the market is both weak and wild, and from having more of it when it is neither.
- **Families.** Only trend looked at daily passed the first rule (200 days: six of six blocks ahead of a steady share with the same swing, 250 days five, 100 and 150 days four).
  Weekly and monthly looks won three or four, calm against wild markets one to four, twelve-month strength three.
- **Where it does not help:** long climbs with short dips. Without borrowing it trailed holding in 1942 to 1960 and in 1980 to 1998.
- **Shares.** 1.5 above and 0.5 below beat holding in all six blocks. It is the highest share whose falls were no deeper than holding's in five of six.
- **A slow hand still works:** ahead of holding by 3.1 points a year when done at the same close, 2.6 a day later, 2.1 five days later, 1.5 ten days later.

**Where I left the written rules.** The 1% band was added after the first table, to cut the switches from 6.2 to 2.4 a year. Fifteen bands are listed, and the gain hardly
changes. Rule 4 as written would have allowed 2.0, because the crash of 1929 to 1932 was so deep that anything looks mild beside it. I took the
stricter reading, block by block, which gives 1.5.

**Limits.** Prices alone before 1926. Index levels of that time were partly stale at the close, which flatters fast rules; the slow-hand table answers that.
The rule was chosen on these years, so its results on them are the best case.
