# Test #168: half as much again in markets abroad, five sessions a month, on top of QQQ

Registered December 31, 2026, by Claude, before any day after 2008 was looked at for this question. Free and local data only. Nothing live.

## Why this one

Ani asked for something that works. I went through the open ideas and ranked them by what the old years say.

| Idea | What is already known | Odds |
|---|---|---|
| **Turn of the month, on indexes** | never tested here. Right in six of six blocks of US history since 1885 and in 14 of 14 markets abroad | **about one in four** |
| Momentum in stocks, quality and momentum | closed on old years (#155), tried again in learned grades (#158, #160): no money | under 3% |
| Buyback or dividend yield | share counts were part of #160. Cheap payers trailed QQQ by far | under 3% |
| Earnings events | the stand-in of #165 lost money. Real dates are blocked here | under 3% |
| Shorting weak names | failed companies are missing in our later data, lending fees are unknown. Not a fair test | cannot be judged |
| Bitcoin and miners | three or four market cycles in all, and everybody knows how they went. No unseen part left | cannot be judged |
| Sizing QQQ by volatility | #162 and #163. Waits for Ani's yes or no | done |
| Entry timing | #159, needs an account | waits |

**All of them are low.** This one is the least bad by a wide margin, and it is cheap to trade.

## What the old years say (up to 2008, `test-168/explored*.txt`)

Four calendar ideas were looked at under rules written beforehand (`test-168/analysis-rules.md`). Three dropped out: holidays, winter, pullbacks. A fifth thought, that the effect is bigger after a fall, was wrong.

- **The last two and the first three sessions of a month** beat the other days by 0.108 points a day in the US from 1885 to 1998 (t 7.3) and by 0.136 abroad (t 3.8, or 5.4 when each day is measured against the usual swing).
- In 13 of 14 markets abroad these five sessions made more than the other sixteen together. In nine of them the other sixteen made about nothing or lost.
- The usual reason given: salaries, pensions and fund savings are paid at the turn of the month, and the money is invested within days.
- **Weaker in the US lately:** SPY 1993 to 2008 +0.06 (t 1.5), QQQ 1999 to 2008 +0.10 (t 1.1). That is why the extra goes abroad.

## The rule

- **QQQ is held all the time and never sold.**
- **Extra:** half as much again, spread evenly over the 14 markets abroad, bought on borrowed money at the close of the third-last session of a month, sold at the close of the third session of the new month.
- One version. No filter, no fitted weight. The size of one half comes from the rule on falls in the analysis rules.
- Costs: 0.05% of what is traded, the bill rate plus 1.5% a year on what is borrowed. Price moves abroad stand in for returns above bills, as in #163.

## The unseen part

January 2009 to December 18, 2026, every market. How much these markets grew then has been read here before (#163, #164). How they behave around the turn of the month has not. The effect itself is in books since 1987, and
I know in general terms that it did not vanish at once. How strong it was in these markets after 2008 I do not know.

## Bars, all eight needed

1. Still alive abroad: window days beat the other days with t at least 2.0, in units of each market's own swing.
2. Right in at least 10 of 14 markets.
3. Not luck: above 97.5% of 2,000 random calendars (five sessions in a row, anywhere in the month).
4. At least 1 point a year ahead of QQQ after costs.
5. Ahead of QQQ in both halves, 2009 to 2017 and 2018 to 2026.
6. Not just borrowing: ahead of a steady share of QQQ with the same swing.
7. Deepest fall at most 5 points deeper than QQQ's.
8. Still ahead of QQQ with twice the trading cost.

## How good is this test? (made-up futures from old months, `power.txt`)

| Strength of the effect after 2008, against before | Passes (without bar 3) |
|---|---|
| none | 1% |
| a quarter | 8% |
| half | 29% |
| three quarters | 60% |
| as before | 84% |

An extra in QQQ itself would pass only 26% of the time at full strength, so it is shown and cannot pass.

**My guess: 25%.** Published effects usually lose about half of their strength.

## What follows

- **Pass:** Buddy repeats it with one real fund on markets abroad (EFA and VEU, free prices), `turn_of_month.py funds`. Ahead of QQQ and of a steady share there as well: it goes to Ani for a yes or no. No waiting period.
- **Any miss:** closed. No other window, size or market on these years.
