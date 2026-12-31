# Audit of the whole design space, and rules for the search behind Test #169

Written December 31, 2026, by Claude, before the first table. Ani's order: check every dimension first, then test. Claude decides the design, Buddy runs and verifies, live money needs Ani's yes.

## What the live grade does today

Votes of -1, 0 or +1 for each part: +1 for the best 30% of the board, -1 for the worst 30%. Weights: value 3, fundamentals 1, tone 1, rotation 0.5, technicals 0. A needs 2 points, or 1 if the last release had a good
tone. B needs 0.5. All after scaling by 4.5 / 5.5. A vote counts only after it has held three sessions.

**Three faults follow from the build alone, without any backtest:**

1. **Value can overrule everything.** A company among the dearest 30% gets -2.5 points. All other parts together can add at most 2.0. It is C whatever its business, news or chart does. That is IREN's year.
2. **Steps instead of a scale.** Between 30 and 70 value counts zero, at 70 it counts 2.5. Nothing moves for months, then the letter jumps from C to A.
3. **Slow inputs.** Fundamentals change four times a year, tone with each release, value only as fast as the price against sales. Nothing in the grade reads the chart.

## Every dimension: what is known, what is new here

| Dimension | Live | Tested before | New in #169 |
|---|---|---|---|
| Value | vote, weight 3 | level closed (#145, #160), flips closed (#166) | as a continuous scale, and with less weight |
| Fundamentals | vote, weight 1, sales growth only | level closed (#145, #160 with 22 figures) | continuous, and **fading** after each filing |
| Sentiment | vote, weight 1 | masked tone no signal (#148), stand-in no (#165) | nothing: no dated tone exists for companies the system never graded |
| **Technicals, daily** | weight 0 | veto and vote (#92, #93, #100, #101), levels and VWAP (#77 to #81, #154), one 21-day trend inside #158 | trend, EMA, RSI and distance to support as one scale |
| **Technicals, weekly** | display only | **never** | the same four on weekly bars |
| **Technicals, monthly** | display only | **never** | the same four on monthly bars |
| Technical weight | 0 | 1 against 0 as a vote (#101) | 0, equal, higher |
| Rotation | vote, weight 0.5, two groups | baskets (#72, #94 to #97), industries (#155) | 5, 10, 20 and 60 sessions, by industry |
| Letter or scale | letters | letter changes closed (#151) | letter, scale, and change of the scale side by side |
| Horizon | 20 sessions | 20, and 1 to 20 for flips only (#166) | 5, 10 and 20 for everything |
| Regime | gate for rotation | #161, #162, #163 | every system with and without "QQQ while the market is below its 200-day average" |
| Sizing | caps, hand-made | #44, #146, #153: less risk, no more profit | equal amounts, or smaller amounts in wilder stocks |
| Exits | rules on levels | #48, #60, #61 on the board only | after 5, 10, 20 sessions, when the score falls below the middle, when the price falls below its 21-day EMA |
| How many names | board | best fifth | best fifth, or the best 20 |
| Learning the weights | no | #158, #160, #161 without charts | the same small trees with every input, charts of all three timeframes among them |

**Never tested until today: weekly charts, monthly charts, RSI, fading, all timeframes together.** That was a gap, and Ani found it.

## Data and honest split

- **The board is out.** Its formula and its members were chosen on October 2022 to December 2026.
- **Companies the system never graded.** Old years for choosing: August 2011 to February 2017, about 920 a day, prices since 2009. Unseen for this question: April 2017 to November 2026, about 660 a week.
- **How unseen?** The years are not new. Value, growth, profit and share counts, twelve-month strength, the distance to the high and one 21-day trend were read on them inside #158, #160 and #161. Weekly and monthly charts, RSI,
  support, rotation speed, fading, the continuous grade, its change, the technical weights and the exits were not. The bar is raised for that: 2.5% after correcting for every try, not 5%.
- Missing after 2017: volume, highs and lows (support means the lowest close), tone, companies that disappeared. The last point flatters every stock system.

## The pieces

Every piece is a place in the list of the day, from worst to best, never a vote.

- **Value:** cheap on price to sales against peers and against companies of the same size, as live. **Fundamentals:** sales growth, as live. **Fading:** the same, halved every 30 sessions after the figures became known.
- **Rotation:** how a company's industry did against the list over 5, 10, 20 and 60 sessions.
- **Chart strength on daily, weekly and monthly bars,** the same four readings on each: price above its average (50 days, 40 weeks, 12 months), above its EMA (21 days, 21 weeks, 10 months), RSI over 14 bars, distance above the lowest
  close (20 days, 20 weeks, 12 months). All four measure strength, so they are averaged. Bars end on the day itself, no unfinished week or month.
- **The total:** value 3, fundamentals 1, rotation 0.5 as live, and technicals with **no weight, the same weight as each other part, or half of everything.**

## Rules for looking at the old years

1. **Which way does chart strength point?** For each timeframe the sign is taken from the old years: strength goes on (+) or turns back (-). It is the sign of the average t over 5, 10 and 20 sessions.
2. **Rotation speed:** the one of 5, 10, 20 and 60 sessions with the highest t. **Fading:** used if its t is higher than without.
3. **My system:** of all systems in the space, the one with the highest t against the list on the old years, ahead of the list in both halves and ahead of QQQ over the whole time. If none is ahead of QQQ, the one with the highest t.
4. Then everything is locked and committed. After that the unseen years are read once, the whole space at once.
