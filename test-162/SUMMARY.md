# Test #162: how much of the market to own. Result

**NOT A PASS. Five of six bars met, the luck bar missed.** Locked at 05:13 UTC on December 31, 2026 (hashes.json, first commit), run once right after. Nothing is live.
Part B was not run, because part A had to pass first.

| January 2000 to December 2026, after all costs | The dial | Holding QQQ |
|---|---|---|
| Growth a year | 10.8% | 8.3% |
| 2000 to 2008 | -7.1% | -11.7% |
| 2009 to 2017 | **19.3%** | **21.4%** |
| 2018 to 2026 | 22.6% | 18.5% |
| Deepest fall | 75% | 83% |
| Deepest fall since 2009 | 35% | 35% |

| Bar | Needed | Found | |
|---|---|---|---|
| More than holding | +2.0 a year | +2.5 | met |
| Ahead in two of three parts, the last among them | 2 | 2 | met |
| Ahead of a steady share with the same swing | whole time and 2 parts | +2.4, 2 parts | met |
| **Not luck** | **above 97.5% of copies on wrong days** | **95.0%** | **missed** |
| Falls no deeper | 83%, and 40% since 2009 | 75%, 35% | met |
| Neighbours ahead of holding | 3 of 4 | 4 of 4 (+2.4 to +3.2) | met |

A second program (recheck.py) gives the same: 10.8% against 8.3%, above 94.8% of all 6,288 possible shifts, +3.4% a year beyond its market exposure with t 1.5.

## What it means

- One series of dates in twenty does as well without any knowledge. That is not enough to put money on, and the bar was set before the run. It stays a miss.
- **The rule is hard to live with.** Its lead over QQQ of March 2009 was not reached again until June 2022, thirteen years later. In July 2016 it was a third behind.
  2011 (-14.7% against +3.7%), 2016 (-5.7% against +7.1%) and 2026 (0.0% against +10.4%) are what quick dips do to it.
- **Since 2009 the extra came from borrowing, not from timing:** +1.0 a year against holding, -1.9 against a steady share with the same swing.
- Information only: with twice the trading costs +2.1 a year, with borrowing at bills plus 3% +1.9. Never borrowing (1 and 0.5) +0.8 with a fall of 65%.

**Closed on QQQ:** no other average, band or share will be tried on these years. Whether the edge is luck can only be told by markets nobody here has looked at.
That is Test #163, with the rule unchanged and a higher bar.

**Corrections to the locked pages, which stay as they were.** The first pass had 79 settings, not 80. One monthly setting (150 days) won two of six blocks, not three or four.
And explore.py repeats the main settings, not all of them: the full list is settings-tried.txt. Only 200 and 250 days looked at daily passed rule 1.

Files: run.txt, results.json, daily.csv.gz, recheck.py, recheck.txt, analysis.md, settings-tried.txt.
