# What the data say before any model: analysis for Test #160

Dec 30, 2026, Claude. Asked for by Ani. Old years only: company figures and returns from August 2011 to February 2017, prices from 2001. The rules for keeping an input were committed
before the analysis (`analysis-rules.md`). No return after February 2017 was read.

## In plain words

- **The data are sound and nothing leaks from the future.** When I let the test cheat on purpose, by reading reports on the day a quarter ends, it lit up at once. As we really read them, it does not.
- **The signal is there, but very weak and unsteady.** Of 31 inputs only two stand clearly above luck, and 12 point one way before 2015 and the other way after.
- **Learning adds nothing we can measure.** Six sensible groups of figures, simply averaged, did as well as the trained model. So the simple version is now tested in its own right.
- **Nothing fancy helped:** not sector-neutral, not size-neutral, not combinations of inputs, not other scalings.
- **One change is free money:** renewing the holdings every 60 trading days instead of 20 cuts trading by almost half, and the result before costs stays the same.
- **What it means:** more cleverness will not rescue a weak signal. Different years and different information might.

![Three findings: only two of 22 inputs stand clearly above luck; learning adds nothing measurable; slower trading keeps more](analysis.png)

## The measure

"Order" is the rank correlation on one date between an input and the next 20 sessions, averaged over 279 weekly dates. 0 is no use, and 0.03 would already be good. "Clean" returns have
sector, market exposure, size and swing taken out. t comes from windows that do not overlap.

## Data quality

- 41,838 filings of 1,799 companies, 267,718 company-weeks.
- **Tails are extreme.** 98% of earnings yields lie between -0.56 and +0.23, the lowest is -14,700. Units and share counts slip now and then. Ranks make that harmless, so ranks stay.
- **Values that cannot be right:** under 0.9% for every input, under 0.4% for most.
- **Weak spot:** the fourth quarter is a subtraction (year less three quarters). In about 6% of years it cannot be right, because yearly and quarterly reports use different revenue lines.
  It touches 8% of company-weeks.
- **Drift:** no input changed its spread much between 2011 to 2013 and 2015 to 2017 (largest distance 0.19 of 1, earnings and operating yield).

## Missing data

- A past-year sum needs a year of history, and the archive starts in 2009. So it exists for 44% of companies in late 2011, 76% in 2012 and 90% from 2013. Rule 1 was therefore read for the full years
  2012 to 2016.
- Operating income is known for 67% of companies, and for 36% of banks, insurers and property companies.
- **Being missing is not a signal:** t between -0.7 and +1.1 on clean returns. On plain returns small and new companies do a little worse, which is a size effect.

## Leakage

| When a filing is read | Order of 17 inputs together, clean | Sales acceleration alone |
|---|---|---|
| On the day the period ends (impossible, a deliberate leak) | **+0.049 (t 5.6)** | +0.041 (t 7.1) |
| 20 days earlier than the test does | +0.021 (t 2.6) | +0.013 (t 2.7) |
| **As the test does: 50 days, 105 for yearly reports** | **+0.020 (t 2.4)** | +0.008 (t 1.6) |
| 30 days later | +0.019 (t 2.2) | +0.002 (t 0.4) |

- Real filings since April 2015: quarterly reports arrive after 36 days in the middle and 99% within 47. Yearly ones after 59 and 99% within 93. The assumed 50 and 105 days are safe.
- Tone stays out for the same reason: its reader knows how those years ended.

## Overlap

The locked twelve carried 6.7 independent directions, all 31 candidates 11.0. Copies (rank correlation 0.80 or more), one of each pair kept: return on assets and on equity; change in operating
and in net profit; cash returned and outside money.

## Which inputs say something, and do they keep saying it?

| Input | Order on clean returns | To 2014 | From 2015 | In the old twelve? |
|---|---|---|---|---|
| Equity share of assets (less debt) | **-0.026 (t -3.3)** | -0.029 | -0.022 | no |
| Current assets over current debts | **-0.019 (t -3.2)** | -0.024 | -0.010 | no |
| Growth in shares | -0.015 (t -2.0) | -0.021 | -0.006 | yes |
| Cash put into investment | -0.013 (t -2.0) | -0.017 | -0.006 | no |
| Unsteady margins | -0.011 (t -1.9) | -0.013 | -0.006 | no |
| Free cash flow over market value | +0.014 (t 1.9) | +0.024 | -0.002 | no |
| Operating income over market value | +0.013 (t 1.4) | +0.013 | +0.013 | yes |
| Change in quarterly profit | +0.008 (t 1.3) | +0.006 | +0.011 | yes |
| Quarterly sales growth | +0.002 (t 0.2) | +0.001 | +0.004 | yes |
| Operating margin | -0.003 (t -0.4) | -0.010 | +0.009 | yes |

- Two of 31 candidates are beyond t 3. Luck alone would give one in about twelve studies of this size. **12 of 31 change sign between the halves.** Only three point the same way in all five full years.
- **The two strongest say that companies with more debt and less spare cash did better.** Those were years of near-zero interest rates. I do not trust that to last, and there is no agreed
  reason for it. The learned grade may use it, the simple one does not.
- Sales growth has a shape: both ends did worse than the middle (t -3.1).
- **Market state:** no company input pays differently above and below the 200-day average (largest t 1.7). Price inputs do, see below.

## Forms

The whole model on the 22 inputs that passed, always predicting ahead, January 2013 to February 2017. A form had to win by t 2.5,
with the same sign in both halves.

| Form | Order on clean returns | Less the plain rank |
|---|---|---|
| **Plain rank against the list** | **+0.014 (t 2.0)** | |
| Rank within the sector | +0.012 | -0.002 (t -0.5) |
| Size and swing taken out | +0.009 | -0.005 (t -1.6) |
| Sector, size and swing taken out | +0.008 | -0.006 (t -1.5) |
| Distance from the middle instead of rank | +0.013 | -0.001 (t -1.4) |
| The raw figures themselves | +0.015 | +0.001 (t 0.4) |
| Six inputs against their own past added | +0.013 | -0.002 (t -0.7) |
| Learn the clean return | +0.008 | -0.006 (t -1.3) |
| Learn the next 60 sessions | +0.015 | +0.001 (t 0.3) |
| Straight lines instead of trees | +0.014 | 0.000 (t 0.0) |

**Sector bets are not the source.** Of the old twelve's +0.44 before costs in the jumpiest third, +0.34 (t 1.8) is choice inside sectors and +0.10 (t 0.8) sector bets, nearly all of it from
holding less energy.

## Pairs of inputs

300 pairs were tested. 16 are beyond t 2, which is what luck gives, and none is beyond t 3. No pair goes in.

## What the model leans on

- Between random seeds the ranking of inputs agrees at 0.90, from one January to the next at 0.66 to 0.94, from 2013 to 2017 at 0.55.
- Shuffling one input at a time in years the model had not seen, only three cost anything measurable: equity share (t 2.7), change in quarterly profit (t 2.7), sales growth (t 2.4).

## Learning or not

| Jumpiest third, 60-session books, after costs | Points per 20 sessions | Growth a year |
|---|---|---|
| **Simple: six groups averaged, nothing learned** | **+0.41 (t 1.6)** | 14.4% |
| Learned: 22 inputs | +0.40 (t 1.7) | 14.5% |
| Learned, with price and market | +0.44 (t 1.7) | 14.8% |
| Today's formula | +0.11 (t 0.5) | 9.7% |
| Holding the group | 0 | 8.3% |

## Trading and costs

Learned grade, jumpiest third, weekly bookkeeping, so the level differs a little from the table above.

| Rule | Traded per 20 sessions | Before costs | After 0.10 | After 0.50 |
|---|---|---|---|---|
| Renewed every 20 sessions (the old rule) | 81% | +0.55 | +0.47 | +0.14 |
| Same, kept until out of the best 40% | 63% | +0.63 | +0.56 | +0.31 |
| Renewed every 40 sessions | 57% | +0.62 | +0.56 | +0.34 |
| **Renewed every 60 sessions** | **45%** | **+0.65** | **+0.60** | **+0.42** |

Taking the best fifth of every sector, so that the book has the group's sector mix, was judged on noise alone: it cut noise by 3% for the learned and 10% for the simple grade. Too little, so it
stays out.

The simple grade shows the same saving in trading (71% down to 40%). A best tenth is noisier (0.32 against 0.24) and no better. A best 30% or 40% earns less per position for the learned grade.

## Price and market inputs since 2001

| Input | All years | Above the 200-day average | Below it | Years with the same sign |
|---|---|---|---|---|
| Twelve-month strength | +0.015 (t 1.3) | **+0.033 (t 2.6)** | -0.030 (t -1.3) | 10 of 16 |
| Near its high | +0.008 (t 0.7) | **+0.033 (t 2.8)** | -0.052 (t -2.1) | 9 of 16 |
| 21-day trend | -0.010 (t -1.0) | +0.007 (t 0.7) | -0.049 (t -2.4) | 9 of 16 |
| Swing (calm is better) | -0.043 (t -3.4) | -0.059 (t -4.2) | -0.007 (t -0.2) | 11 of 16 |

Price pays in rising markets and costs in falling ones, and the price half already sees the market's state. The yearly flips are barely larger than noise (0.052 against 0.044 for strength). After
2020 it stopped paying (#158, #161). So nothing is added there.

## How sharp can a test on the later years be?

- A rehearsal with made-up company figures and the real returns of 2017 to 2026 measured the noise: 0.29 points for the simple grade's best fifth, 0.20 for the learned one.
- So with t 2.5 on that book, the simple grade would need +0.72 points and the learned one +0.51. Their old-year edge is +0.41 and +0.40. **Such a test could hardly ever say yes.**
- The order over the whole list on clean returns is much sharper. On old years it reached t 1.9 for the simple grade, 2.2 for the learned one and 2.7 with price, against 1.6 to 1.7 for the money.
- So the bar is split: t 2.5 is asked of the order (evidence), +0.30 after costs of the book (money). The grade with price needs t 3.0, because its price half has been seen on these years.

## What changed in #160

| | Before | Now |
|---|---|---|
| Company inputs | 12 | 22, chosen by the written rules |
| Out | | sales acceleration (gone within 30 days), return on assets (copy) |
| In | | free cash flow, book value, last quarter's sales, return on equity, cash flow over assets, sales over assets, outside money, cash put into investment, equity share, cash share, liquidity, unsteady margins |
| Without learning | twelve figures added up, as a yardstick | six groups averaged, **a question of its own** |
| Holdings renewed | every 20 sessions | every 60 sessions |
| Bar | t 2.5 and +0.30 on the best fifth | evidence (order, t 2.5) and money (+0.30) |
| Check of the new source | none | old and new source must give the same places for winter 2016/17, or the script stops |

**Old against new inputs, once, same dates and same 60-session books:** jumpiest third +0.54 for the old twelve, +0.47 for the new 22, difference -0.07 (t -0.7). Whole list +0.24 and +0.22. Order on
clean returns +0.011 and +0.014. **No measurable difference.** The new set is chosen for sound data and wider information, not for a better backtest.

## What this cannot tell

- Four scored years. Small changes in the code move the jumpiest third by 0.05 to 0.10, and its noise is 0.25.
- I had seen about 40 model versions on these years before writing the rules.
- `explore.py` lets anyone repeat the main tables from files in the repository. They hold old years only, so nothing can leak into the unseen ones.
