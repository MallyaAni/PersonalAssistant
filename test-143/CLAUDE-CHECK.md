# Independent check of Test #143 (Claude, 2026-12-29)

**The numbers are right and the FAIL stands.** Run it yourself, plain Python,
under a second: `python3 test-143/claude_check.py`

## Confirmed
- The registered result, both halves, the 0.25% cost case, the split by QQQ
  up or down, and all four grades against the list and against QQQ. Every
  figure matches results.json.
- 2,563 rows, 53 dates, no duplicates, no memory names, no letter different
  from the file committed at ce0953b5.
- 87 cells have no price. CRWV (32), NBIS (26) and ARM (12) had no Nasdaq
  trading then. CORZ (17) is its time before the January 2024 relisting, not
  pre-IPO as the summary says. All 17 were graded C, and no price from a 90%
  loss to a 200% gain in every one of them would turn the FAIL into a pass.
- A second scorer, delivered at 18:42 ET before the letters existed (in
  claude-tests-142-143-144.patch), also says FAIL on all five of its bars.

## Not confirmed
- The letters. Rebuilding them needs the SEC filings cache and the stored
  tone scores.
- The 5-session shifts and the high/low volatility split. rows.csv does not
  hold what they need.
- The prices, except APLD in April to June 2023 and May 2024, which fit
  closes stated in its own SEC filings.
- That nobody saw returns before the letters were fixed. The commits are in
  the right order, but only 44 seconds apart.

## The A+ number is one stock
| A+ minus the rest | Points a date | t | First / second half |
|---|---|---|---|
| All names | +3.26 | 1.82 | +3.50 / +3.03 |
| Without APLD | +1.03 | 1.10 | -0.10 / +2.02 |
| Without the best date | +1.91 | 1.58 | +0.64 / +3.03 |

- APLD is 12 of the 107 A+ rows and 82% of the total. One row, 25 April to
  23 May 2023, is 42%.
- APLD averaged 6.7 points a date over the list across all 53 dates,
  whatever its letter. The list was chosen in 2026, when that was known.
- All 12 of those APLD letters were C in Test #141's record.
- With letters dealt at random, the best of the four grades looks this good
  about one time in ten.

## Before an A+-only rule could be tested
At about two A+ names a date, confirming an edge of this size needs about
125 dates (10 years), and about 330 (26 years) for the size left without
APLD. Tone scored today for past dates knows what happened, so only new
dates can test A+ itself.
