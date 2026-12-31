# Piece 2: a technical analyst that sees the turn before the cross. Rules before the first table

Written December 31, 2026, by Claude, before any table. Asked for by Ani: the technical part does not weigh the timeframes, and EMA crosses come late. The bar is the one for every piece (`test-171/analysis-rules.md`), plus one more line, see below.

## What is measured

Three frames: **day, week, month** (a bar every 1, 5 and 21 sessions, all ending today). On each: exponential averages over 9, 21 and 50 bars of the log price. Distances are divided by the stock's usual move for that bar length, so that calm and jumpy stocks compare.

| | Reading, on each frame | Late or early |
|---|---|---|
| **Lines** | price over the 9, 9 over 21, 21 over 50 | late: this is what a cross shows |
| **Alignment score** | how many of these nine stand the right way, 0 to 9 | late |
| **Early** | slope of the 21, last three bars | early |
| | its curve: slope now against three bars ago | early |
| | gap 9/21 opening or closing over three bars | early |
| | gap 21/50 opening or closing over three bars | early |
| | speed of the price against the 21 over three bars | early |
| | where the gap 21/50 will stand in five bars if it goes on like this | sees the cross coming |
| **Volume and range** | price over the volume-weighted average price of 20, 100 and 250 sessions | |
| | buying pressure: money traded on up days less down days, 20, 60, 120 sessions | |
| | volume rising: last 10 sessions against 60. Range shrinking: usual move of 10 sessions against 60 (stands for ATR) | |

**Scores:** lines on each frame and together, the alignment score, early on each frame and together, volume, and one **learned** score: a ridge regression on all price readings, trained each January on everything that was known by then. Its weights come from the evidence alone. Horizons 5, 10, 20 and 60 sessions.

## Three separate questions about crosses

1. **Does the early reading see the cross coming?** Share of weekly 21/50 crosses announced, how many weeks ahead, how many false alarms.
2. **Avoid or enter:** what do stocks do after a cross, before an announced cross, with all lines up or all down? Against the average stock of the list, 20 and 60 sessions.
3. **Exit:** thirteen rules of #173 were judged alone. The same program now judges crosses on day, week and month, and the early warnings.

## Data

| Set | Use | Read before? |
|---|---|---|
| Main list, 2011 to 2017 | **study,** everything may be looked at | yes, other readings |
| Main list, April 2017 to December 2026 | **judge** | #169 read trend, EMA distance, RSI and support there. Never crosses, alignment, slope, curve or gaps |
| Smaller companies, 2012 to 2017 (#174) | **repeat** | nothing about charts was ever read |
| Large companies, 1998 to 2010 | **repeat** | #170 read three chart scores there |

Prices only on the main list since 2017: no volume there. So volume is judged on the two repeat sets, and the later years wait for Buddy's price files.

## Rules for looking at the study years

1. Every reading is shown, whatever it says.
2. **Signs:** up is good by default. If the readings of a frame point the other way together (t beyond 2 at 20 sessions for the score of that frame), the frame is turned round, as #169 did for the day. The report says so.
3. A single reading that points the wrong way with t beyond 2 at 20 sessions inside a score that points the right way is dropped.
4. No reading is added after the first table.

## One more line in the bar

**It repeats:** same sign on both repeat sets. #174 showed why: two pieces passed on one set and faded on the next.
