# Test #166: after the value vote flips, nothing follows. Not passed, closed

Dec 31, 2026, Claude. Asked for by Ani, registered and locked before any return after a flip was read, run once. The live grade is unchanged.

![Up-flips less down-flips after 1, 3, 5, 10 and 20 sessions, with 95% ranges](flips.png)

## In plain words, for Ani

- **No, a flip is not a leading indicator.** When the value score crosses its 70% line, the price does not follow. Not after 1, 3, 5, 10 or 20 sessions.
- **Trading on it loses the costs.** Buying each up-flip and selling after one session came out 0.18 points behind the list, after three sessions 0.20, after five sessions 0.01. Against QQQ it was
  behind at every period, in both long stretches.
- **Is the value score itself good?** Not proven. On companies the system never graded its level has not paid either (#145, #160).
- **Most crossings are noise.** 60% of them are undone within five sessions. A step from 69 to 70 is usually one of those, and because value weighs 3, it moves the letter from C to A at once.
- **The last months of 2026 cannot prove it either way.** The formula was chosen on the board with results up to November 6 and December 9. On companies it never graded there are only 37 flips each way since October.
- **What I would do about it:** show how close a letter is to its line, for example "A, only just: value 70, line 70". That is information only and changes no grade. It needs Ani's yes.

## Was the formula trained on the last months? On the board, yes

Weight 3 went live on November 10 because it was the best variant on the board from October 2022 to November 6, 2026. Veto and technical vote were changed on December 9 and 10 with results to December 9. The board's
companies were picked knowing which had risen. So only about 14 sessions on the board are unseen.

**What I used instead:** companies the system never graded, on which nobody tuned anything. About 920 a day from August 2011 to February 2017, about 660 a week from April 2017 to November 24, 2026. For Ani's split
in 2026 this means: the companies are unseen, the months are not.

## Result, by period

Up less down: up-flips against down-flips, each against ten companies that had moved the same way. Points, t in brackets. Needed: t 2.58, which is 5% shared by five periods.

| Sessions | 2011 to 2017, daily: 1,452 up, 1,278 down | Up-flip after costs, against the list | Against QQQ | 2017 to 2025, weekly: 1,976 up, 1,925 down | Up-flip after costs, against the list |
|---|---|---|---|---|---|
| 1 | -0.04 (-0.7) | -0.18 (-3.3) | -0.18 | +0.09 (+1.2) | -0.15 (-2.7) |
| 3 | -0.22 (-1.9) | -0.20 (-2.1) | -0.23 | 0.00 (0.0) | -0.07 (-0.5) |
| 5 | -0.05 (-0.3) | -0.01 (-0.1) | -0.10 | +0.09 (+0.5) | +0.02 (+0.2) |
| 10 | -0.08 (-0.3) | +0.01 (0.0) | -0.19 | +0.17 (+0.6) | +0.08 (+0.4) |
| 20 | -0.09 (-0.3) | -0.06 (-0.2) | -0.41 | +0.24 (+0.7) | +0.39 (+1.3) |

- **Bar 1 missed at all five periods: the kill rule applies.** A real lead of 0.24 points after one session, or 0.5 after five, would have been caught four times in five. Something smaller could hide. An up-flip
  gets only about half of that gap, though, and buying and selling costs 0.20.
- No help from the entry either: from the flip's own close +0.09 after one session (t 1.2), from the next open +0.12 (t 1.7), and nothing after that.
- Against companies that stayed just under the line: +0.02 after one session, +0.20 after five (t 1.5).
- Split by halves and by market (above or below its 200-day average), 17 of 20 figures are below zero.
- The same flips on shifted dates did as well in 15 to 81 of 100 cases.

## Ani's split inside 2026

| Sessions | January to September: 181 up, 175 down | October 1 to November 24: 37 up, 37 down |
|---|---|---|
| 1 | -0.01 (0.0) | -0.09 (-0.1) |
| 3 | -0.21 (-0.6) | +0.51 (+0.8) |
| 5 | -0.25 (-0.6) | +1.36 (+1.2) |
| 10 | -1.00 (-1.6) | -0.74 (-0.6) |
| 20 | -0.76 (-0.7) | +0.59 (+0.4) |

The nine months were to choose a period. **None pointed the right way, so there was nothing to judge.** The +1.36 looks tempting, but 37 flips do that by chance, and from January to September the same period pointed the other way.

## Versions shown without a bar

| Up less down after | 1 | 3 | 5 | 10 | 20 sessions |
|---|---|---|---|---|---|
| **Small crossings, the 69 to 70 case** (1,158 up, 1,017 down) | -0.06 | -0.20 | -0.09 | -0.13 | +0.04 |
| Flips that moved the letter (916, 765) | +0.04 | -0.18 | -0.05 | -0.05 | -0.29 |
| Large crossings (294, 261) | 0.00 | -0.33 | +0.09 | +0.11 | -0.58 |

All within noise, and so are flips from price alone and from new figures (135 up, 115 down).

**One stood out: votes that held three sessions,** which is how long the live rule waits. +0.62 over five sessions (t 3.0), the best of forty figures. I looked closer:

- My control there was matched two sessions too early. Matched on the day the held flip is known, it is **+0.53 (t 2.4)**, below the line of 2.58.
- On 2017 to 2025, a vote still there a week later: **+0.09 (t 0.5)**. In 2026: -0.81 to September and -1.70 since October.
- After costs: +0.15 against the list (t 0.8), **0.00 against QQQ.**
- So there is nothing to act on. Buddy can settle it with daily percentiles for 2017 to 2026. The one question and its bars are in the registration's addendum.

## Checks

`recheck.py`, separate code, gives the same 2,730 flips and the same figures. The held version was recounted separately too. Random markets: 0 of 30 periods pass. A planted lead is found. No flip and no control uses anything later.
The `after` and follow-up commands in `flips.py` were added after the run. The run itself is as locked, and the final program gives the same figures.

## Limits

- Tone and rotation do not exist for these companies, and industry peers stand in for the board's two groups.
- From 2017 on the votes are weekly, so a flip can be up to five sessions old when it is read.
- Companies gone before March 2015, or since 2017, are missing.

## For Buddy

`bash test-166/run.sh` rebuilds everything from public data, runs the test and compares every number with the committed ones. About 40 minutes the first time. It shares its work folder with #165 and keeps big files
out of the repository.

Optional: `panel.py later` and `flips.py later` with the files `prepare.sh` of #160 left behind (daily flips 2017 to 2026 and the follow-up). `flips.py board` with the board's daily value percentiles of 2026, shown only.
`panel.py later` has been tried on made-up filings only.
