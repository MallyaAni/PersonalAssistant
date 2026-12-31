# Rules for the data analysis behind Test #168, written before any figure was looked at

Written December 31, 2026, by Claude, before the first table was made.

**Question.** Are there days, known beforehand, on which an index pays so much more than on others that owning extra only then beats owning it all the time?

**Why the index and not stocks.** Stock picks have lost to QQQ in every test here (#143 to #161, #165 to #167), and 29 price signals on single stocks were already closed on old years (#155). QQQ itself costs almost
nothing to trade. The core stays QQQ and is never sold, so nothing is given up while waiting. Only extra is added on chosen days.

**Data for looking: only days up to December 31, 2008.** The US market 1885 to 1998, 14 markets abroad from their first day, SPY from 1993, QQQ from 1999 (test-162/, test-163/).

**Locked away: January 2009 to December 2026, every market.** Their growth over these years has been read here for the trend rule (#163, #164). How they behave on the days below has not. `explore.py` cuts the
files at 2008 before it computes anything.

**What I know from books and papers, not from data here.** All four families were published before 2009. In general terms I know that some of them went on after that, not how strongly in these markets.

## Families, four and no more

1. **Turn of the month:** the last 1 to 4 and the first 1 to 5 sessions of a month.
2. **The session before a holiday.**
3. **The winter half,** November to April.
4. **A short pullback in an uptrend:** the lowest close of 3, 5, 10 or 20 sessions while above the 200-day average, held 1, 3 or 5 sessions. Bought at that close, and for comparison one close later.

## How a family stays in

Measured as the average return of its days less the average of all other days (family 4: less the other days above the 200-day average). t counts each calendar month once, all markets of a month together.

1. US 1885 to 1998: t at least 3, and right in at least five of six blocks of 19 years.
2. Abroad to 2008: right in at least 10 of 14 markets, t at least 2.
3. SPY 1993 to 2008 and QQQ 1999 to 2008: right in both.
4. Family 4 is about how quickly a market corrects itself. Index funds and futures changed that, so for it rule 1 is replaced by: right in the 1990s and in 2000 to 2008, abroad and in SPY.
5. After costs the extra position has to earn money in rule 2 and rule 3 data.

**Inside a family** the middle setting is taken, not the best. **Survivors are added up,** each with the same extra. No weights are fitted.

**Size of the extra:** 0.5 or 1.0 of the core. The larger one only if its deepest fall is at most 5 points deeper than holding in five of six US blocks and in 10 of 14 markets.

**Costs:** 0.05% of what is traded (QQQ's spread is about 0.002%, TQQQ's 0.02%), and the bill rate plus 1.5% a year on borrowed money. Everything also with twice the trading cost.

**If nothing stays in, there is no test,** and I say so.

# Addendum, written after the first two tables and before the next one (December 31, 2026)

**What the first look said** (`explored.txt`, `explored-more.txt`): the turn of the month stays in, the other three families are out. Holidays fail rule 5, winter fails rule 1, pullbacks fail rules 2 and 4.
Middle setting: the last 2 and the first 3 sessions. The size rule allows 0.5, not 1.0.

**Two more questions, still only on days up to 2008.**

1. **Is it stronger after a fall?** Large funds keep a fixed mix of stocks and bonds. After a bad month they have to buy stocks at its end. If that is part of the reason, the window should pay more when the market
   fell in the 15 sessions before it. Taken into the rule only if the window after a fall beats the window after a rise with t at least 2 in the US and abroad, in five of six US blocks and in 10 of 14 markets.
   Otherwise it is dropped and every window counts the same.
2. **Can the effect be measured more sharply?** A wild month drowns ten calm ones. Each day's return can be divided by the usual swing of the 60 sessions before. Used for the proof (not for the money) only if t is
   higher that way both in the US and abroad.

No other question will be asked of the old years.
