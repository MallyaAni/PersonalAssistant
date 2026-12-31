# Test #177: new companies and new years, the decisive check for what is still standing

Registered December 31, 2026, by Claude, **before the data exist.** Free sources only (Yahoo, SEC), no account, no options, nothing live. Buddy downloads, Claude writes the program for the files as they come, the rules below stay.

## Why

Every set so far had one weak spot. The main list since 2017 has been read many times. The smaller companies of #174 share the years in which pieces 1 and 4 were studied. **Smaller companies from April 2017 to December 2026 have never been touched by any test here:** other companies and other years at once.

## The companies

679 US companies, `test-177/names.txt`: on the smaller list (2 to 20 million dollars traded a day, 5 dollars or more) in March 2017, with filings, with a number at the SEC, and never used by any test after that. Picked by rule from the public archive that ends on March 31, 2017. A company counts only if Yahoo's returns from July 2016 to March 2017 agree with the archive's to 0.9 or better, or the ticker belongs to somebody else today.

They stay on the list as long as they trade for 2 to 20 million dollars a day at 5 dollars or more (the price of that day, not adjusted for later splits). At least 200 companies a week are needed, or the test stops there.

## Three things, six tries

| | What | Periods | Direction |
|---|---|---|---|
| 1 | **Piece 1, per share:** the level, exact figures, as in `test-171/per_share.py` | 20, 60 sessions | high is good |
| 2 | **Chart score learned from the evidence,** weights of each year frozen in `test-175/weights-by-year.json` | 5, 20 sessions | high is good |
| 3 | **Jumpy stocks whose 21-week average stands under the 50-week one,** as in `test-175/analyst.py` | 20, 60 sessions | to be avoided |

## Bars, all needed for the same try

1. **Knows:** above zero in its direction, luck does as well in at most 2.5% of cases, counting all six tries.
2. **Knows in both halves.**
3. **Pays,** scores only: best fifth beats worst fifth before costs in both halves, best fifth beats its list after 0.25% a side over the whole time.

Shown, no bar: against QQQ, by year, volume and VWAP readings of #175 (Yahoo has the volume), the jumpiest and the largest third.

**A known tilt:** Yahoo holds only companies that still trade. On old years that worked against piece 1 and against "avoid". A miss close to the bar is reported as open.

**My guesses:** piece 1 passes 30%, the chart score 10%, avoiding 15%.

## What follows

- **One passes:** first confirmed piece. It goes on the page as information, if Ani says yes. It still has to beat QQQ in a combination before money follows it.
- **Two or more pass:** they are combined. Each weight is set by its evidence on this set (its order times its certainty), then swept from 0 to 100% to show how much depends on it. No weight by hand.
- **None passes:** no piece of the grade is confirmed. The page shows facts only, and the work moves from picking stocks to how much of the market to own (#164).

## For Buddy

`SEC_CONTACT="a name and an address" bash test-177/pull.sh`, about 680 Yahoo requests and the SEC's quarterly files, a stopped run carries on. Everything lands in `~/test-177-work`, outside the repository. Then send me the three packed files or run the program I will write for them.
