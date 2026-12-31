# Test #154, amendment 1: buy at the close when a stock gaps up on its own

Registered Dec 30, 2026, before any price from the deciding years was scored. The first ten rules keep their results.

**Where it comes from.** Samples A and B closed every VWAP, EMA, level and clock rule. Looking further into sample B (January
2010 to March 2017) showed one pattern: when a stock opens well above its last close and the rest of the market does not, it
gives part of that back by the close. Sample B is therefore design data for this rule and cannot pass it.

**Rule.** Own gap = the stock's opening gap in typical daily ranges (ATR14), less the day's median gap across the list.
If the own gap is +0.25 or more, buy at the close. Otherwise buy at the open.

**Deciding data.** Daily bars from a public research repository (fulifeng/Temporal_Relational_Stock_Ranking, Google Finance
prices, commit cfbb01b), January 2000 to December 2008 and April 3 to December 8, 2017. This project has never used those years.
Opening prices start in 2000. The table matches the archive we trust on 99.4% of daily moves within one point (2009 to
2017). It holds only companies that still traded in December 2017. That does not matter here: the same stock on the
same day is compared with itself.

**List.** Same as Test #145: price at least $5, median daily dollar volume at least $20 million, 100 of the last 120 sessions.

**Score.** Saved = 1 minus price paid over opening price. For prices that move at random this is exactly zero. The first
version (opening price over price paid, minus 1) gave waiting a small free bonus; the self-test caught it. With
the fair score the ten rules look slightly worse and stay closed.

**Bars, all on the deciding years:** saves at least 0.02 of a daily range on gap-up days with t at least 3; at least 0.02 is
0.10% on a stock that moves 5% a day; beats the day's average stock with t at least 3; above zero in 2000 to 2002, 2003 to 2005,
2006 to 2008 and 2017 separately; above zero in the jumpiest third; and the mirror holds, waiting costs money after an own gap down
(t at most -3). Any miss is a fail.

**Then.** The current market decides: Yahoo five-minute bars of the last 60 days (samples C and D) must also show a saving, measured
from 09:35 as well as from the opening print, because a bad opening print would fake this pattern. After that it is Ani's yes or no.

**Design-year numbers, for comparison:** saves 0.034 of a range, 0.09% (t 4.5); 0.044 beyond the day's average stock (t 15); waiting
after an own gap down costs 0.058 (t -7.5). Expected on the deciding years: pass, 60%.
