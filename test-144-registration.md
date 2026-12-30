# Test #144 registration: do the destination location rules pick a better entry? (2026-12-29)

Written before any return was computed. TEST ONLY.

Why this one before #143: the guard lifts after Mon 4 Jan 2027. From the
next close the engine names destinations again, chosen by the at-support
rule, which is live and has never passed a test (#126: "no variant passed
all bars"). Breakouts are off until a registered test passes. Both rules
need only prices, so they can be tested now on names and dates no test has
used. #143 needs a rebuilt grade history first.

Question: on a given day, does a stock that meets the location rule do
better over the next 20 sessions than the average stock on the same list
that day?

## What was already seen (so not evidence here)
#126: the full destination stack picked in 12% of resets, mean about 0.
#128: A/A+ breakouts +3.57% vs +3.24% for all A/A+ days, 20 sessions.
#142: after a break of support, stocks did slightly better than on other
dates.
Prediction on record: A is about zero, perhaps slightly positive because it
favours recent fallers. B is about zero.

## Arms (two, no others). Grades are not part of this test.
A. Live rule: price inside a support zone or at most 0.5 ATR above its top,
   and the next ceiling at least 1.5 ATR away (or none).
B. Rule that is off: close above a ceiling by at most 1 ATR, when the
   previous close was at or below its top, on the previous session's zones
   (`prior_breakout`). Room is waived, as in the code.
Both: price not below every support zone, as in the code. The 5-day
earnings exclusion cannot be applied (no earnings dates in the file).

## Sample
Public file of all US-listed companies, 2009-01-01 to 2015-03-20 (Yahoo
daily prices, github.com/eliangcs/pystock-data, three initial archives;
hashes in the results). Signals from the 253rd session to 2014-01-31, so no
date overlaps Test #142. Every ticker in the house zones file, in later
house test outputs, or in the Test #142 file is excluded, so no name
overlaps either.
Daily list: price at least $5, median dollar volume of the last 20 sessions
at least $20M, ATR(14) at least 3% of price, at least 252 earlier bars.
Names with a one-day adjusted move above +200% or below -75% are dropped as
data errors or deals.
Prices for zones and rules are adjusted for splits only (a one-day change of
20% or more in adj_close/close marks a split). Returns use adj_close, so
dividends are included.

## Timing and measure
Signal at the close of D, buy at the close of D+1, sell at the close of
D+21. Excess = the pick's return minus the average return of the whole daily
list over the same days. Primary number: excess averaged within each date,
then across dates, in percentage points.

## Baselines
1. The average stock on the same list that day (zero by construction).
2. Shifted calendar: the same picks moved by k sessions, all names
   together, wrapping round, for every k from 21 to N-21.
3. One-line rule. For A: close in the lowest fifth of its 20-session closing
   range. For B: close above the highest close of the previous 20 sessions
   when the previous close was not above its own.

## Bar, per arm (all four)
1. Above 0.
2. Higher than at least 97.5% of shifted calendars (two arms share 5%).
3. Higher than the one-line rule.
4. Above 0 in both halves.
Fewer than 300 picks or 100 dates: inconclusive, not a pass.

## Kill criteria
B misses any leg: breakout destinations stay off and this formulation is
closed.
A misses any leg: location is information, not a reason to buy. The engine
may name a destination only if Test #143 shows that the grade itself has an
edge on corrected caps. If #143 fails too, rotation reads Hold.
No re-cut on this sample. A new idea gets a new number.

## Reported, but cannot pass anything
+5 sessions; plain return of picks and of the list; the single pick the
engine's ranking would take (most room first, then 20-session strength);
how selective each rule is; market above or below its 200-day average
(equal-weight index of the daily list's names).

## Known limits
Companies listed in March 2015, so earlier failures are missing. This
affects picks and list alike. No grades: the rules might behave differently
among A/A+ names only. 2010 to 2014 was mostly a rising market.
