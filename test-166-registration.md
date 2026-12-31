# Test #166: when the value vote flips at its 70% line, does the price follow?

Registered Dec 31, 2026 by Claude, before any return after a flip was read. Asked for by Ani the same day: a small move took a board company from the 69th to the 70th value percentile and the letter from C to A.
Ani's idea: the value score may be good, and such a flip may be a leading indicator. Start with short periods. Use the last months of 2026 as the unseen part, if the formula was not trained on them.
Local and free data only. The live grade does not change, whatever comes out, without Ani's yes.

## First: was the formula tuned on the last months of 2026? Yes, on the board's companies

| Choice | When | Judged on |
|---|---|---|
| What the value score is, its 30% and 70% lines, its weight of 3 | before Nov 8, 2026, in the original repository | not documented here |
| The board's companies | during 2026 | picked knowing which had risen |
| Weight 3 made live, because it was "test #46's best variant" | Nov 10, 2026 | the board, Oct 3, 2022 to **Nov 6, 2026** |
| Veto softened, technical vote removed (#92, #93, #100, #101) | Dec 9 and 10, 2026 | the board, to **Dec 9, 2026** |
| Formula frozen | Dec 29, 2026 | |

- **So on the board no month of 2026 is unseen.** Only about 14 sessions since December 10 are. That is far too few for any test, and the board itself was picked with hindsight.
- **What is unseen: companies the system never graded.** Nobody ever tuned the formula on them. Their months of 2026 are not new to the formula, but the companies are.
- **And years:** before October 2022 neither the months nor these companies were used to choose the formula.
- One thing about these companies I do know. Over 20 sessions the value vote's level and letter changes showed nothing on them (#145, #151, #160). Shorter periods, and flips of the vote itself, have never been read.

## The split

| | Companies | Days | Part |
|---|---|---|---|
| **Daily years** | never graded | Aug 2011 to Feb 2017, every day | clean, and by far the most flips |
| **2017 to 2025** | never graded | Apr 2017 to Dec 2025, weekly votes | second proof |
| **2026, nine months** | never graded | January to September | Ani's training part: it chooses the period |
| **2026, last months** | never graded | October 1 to November 24 | Ani's unseen part, with the caveat above |

The later percentiles were stored once a week and as votes only. Buddy can repeat 2017 to 2026 with daily percentiles (`flips.py later`) and look at the board in 2026 (`flips.py board`, shown only).

## What a flip is

- **Up:** the company was below the 70th percentile yesterday and is at or above it today, both known at the close, exactly as the live formula ranks it. **Down:** the reverse.
- **Counted when quiet:** no other crossing by that company in the ten sessions before. Every crossing, flicker included, is shown beside it.
- **Also shown, without a bar:** small crossings (from 65 to 75 at most, the case that started this), large ones, crossings that hold for three sessions (the live rule waits that long), flips that move the letter
  into or out of A while the fundamentals vote stays, flips from price alone, flips from new figures.
- In the weekly years a flip is a vote that differs from the week before.

## How it is measured

- **1, 3, 5, 10 and 20 sessions.** Bought at the close of the next session, because the grade appears in the evening. Shown as well: from the next open, and from the flip's own close, which nobody can trade.
- **The main number:** up-flips less down-flips, each against ten companies of the same day that had moved the same way (last session, last week, usual swing) but did not flip. This matters. A value score mostly
  rises because the price has just fallen, so without this control a flip would only be another name for "it fell".
- **The other yardsticks:** the whole list of that day, QQQ, companies that stayed within five points of the line without crossing, and 500 sets of the same flips moved to other dates.
- **Costs:** 0.20 for buying and selling. t allows for overlapping periods and for many flips on one day.

## Bars, for each period

**It leads,** if all hold at the same period:

1. daily years: up less down above zero with **t 2.58** (5% shared by five periods);
2. same direction in both halves, and with the market above and below its 200-day average;
3. above 97.5% of the shifted dates, and better than companies that stayed near the line;
4. 2017 to 2025: same direction, t 2.0;
5. 2026: right direction in January to September and from October.

**It pays,** if in addition an up-flip, bought at the next close and sold at the end of the period, beats the list after costs in the daily years, in 2017 to 2025 and from October 2026, and beats QQQ in 2017 to 2025.

**PASS** = it leads and it pays at one period at least. **Leads but does not pay** = may be shown as information, no reason to trade.

**Ani's split by itself:** the period with the best t in January to September is judged once on October and November: t 1.65 and money above zero after costs. It is reported whatever it shows. Alone it cannot pass
the test, because 37 flips each way cannot carry it.

**Kill:** bar 1 missed at all five periods. Then the flip is closed as a signal in either direction, and the page keeps saying only that the vote changed. A result in the wrong direction is reported and not turned round.

## How many flips, counted before any return was read

| | Up | Down |
|---|---|---|
| Daily years, 1,394 sessions, about 920 companies a day | 1,452 | 1,278 |
| 2017 to 2025, weekly | 1,976 | 1,925 |
| January to September 2026, weekly | 181 | 175 |
| October 1 to November 24, 2026, weekly | **37** | **37** |

- Of the 2,730 daily flips: 2,175 small, 555 large, 1,540 that held three sessions, 1,681 that moved the letter, 2,480 from price alone, 250 from new figures.
- **Without the quiet rule there are 10,334 crossings in the daily years, and 60% of them are undone within five sessions.** That is no result yet, but it says what a move from 69 to 70 usually is.

**What this can see.** With a usual swing of about 4.5 points in five sessions, the daily years show a lead of about 0.45 points at t 2.58, 2017 to 2025 about 0.35 at t 2.0, and the last months of 2026 only
2 points or more. So a miss in October and November says little, and so would a hit.

## What I expect

Nothing after the same-move control: 3% that it leads, 1% that it passes. Short periods could show a small bounce after a fall, and that is what the control takes out.

## Checks before the lock

Self-test: 0 of 30 periods pass on six random markets, a planted lead is found, no flip and no control changes when later prices change. The events are fixed by these digests: daily `e6871091627feedb`, weekly `e788e887978eb990` (`test-166/locked.json`). The run stops if they differ.

## Addendum after the run, Dec 31, 2026: one follow-up question, fixed before anyone looks

The test is closed as registered. One of the versions shown without a bar, votes that held three sessions, had the best of forty figures. It is settled by one run on days that have only been read week by week so far:

- **Question:** daily flips of never-graded companies, April 2017 to December 2026. The vote flipped and held three sessions. Bought at the next close after the third, sold five sessions later. One period, one version.
- **Bars:** up less down against same-move companies of that day, t 2.0; both halves above zero; an up-flip after costs ahead of the list and ahead of QQQ. Any miss closes it for good.
- **Who:** Buddy, `flips.py later`, if the filings and closes of #160 are still on his machine. Nothing needs to be bought. My guess: 3%.
