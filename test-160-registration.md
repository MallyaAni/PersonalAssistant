# Test #160: grades from raw company figures, simple and learned, with and without price

Registered Dec 30, 2026 by Claude (lead). Branch `claude/raw-grade`. **Approved by Ani on Dec 30:** raw grade numbers plus price and regime, a learned grade, a locked test on unseen years,
costs, dumb baselines, no tone, no waiting period. Claude designs, Buddy verifies, Ani approves anything live. **Put on hold by Ani the same evening until the data had been analysed.** This is the
version after that analysis (`test-160/analysis.md`).

**State at the lock:** no company figure from after March 2017 has been read or joined to a return. Two earlier versions were locked the same day, and the second was sent to Buddy. Neither was run on later years. How the
price half did after 2017 is known (#158: it worked to 2020 and not since).

## The three grades in plain words

| Grade | How it is made |
|---|---|
| **Simple** | Six groups of raw figures: cheap, pays out, growing, profitable, careful, sound. Each company gets a place in the list for each group. The grade is the average place. **Nothing is learned.** |
| **Learned** | A small model learned from old years what the same 22 raw figures were followed by, and is trained again each January. |
| **Full** | The learned grade averaged with the price and market half of #158: strength, trend, distance to the high, swing, and the state of the market. |

Best fifth of the list A, next 30% B, the rest C. No votes, no letters, no tone.

## Questions

In years none of them saw:

1. **Evidence.** Does the grade put the companies of the whole list in the right order?
2. **Money.** Does the best fifth of the jumpiest third beat holding that whole group, after costs?

Asked of each of the three grades, so the evidence needs t 2.5, and t 3.0 for the full one.

## Inputs

| Group | Figures, each ranked against the list of the day |
|---|---|
| Cheap | past-year earnings, sales, operating income, operating cash flow and book value, each over market value |
| Pays out | free cash flow over market value; little money raised from outside |
| Growing | quarterly sales on the year and on the quarter before; change in quarterly profit |
| Profitable | operating margin; return on equity; cash flow and sales over assets |
| Careful | little growth in assets; little spent on investment; few new shares |
| Sound | profit backed by cash; steady margins |
| Learned grade only | equity, cash and liquidity. They have no agreed direction, so the simple grade leaves them out |
| Full grade only | twelve-month strength, 21-day trend, distance to the 52-week high, swing; the list against its 200-day average, VIX against its ten-day average |

- The 22 company figures are what was left of 31 after rules written before the analysis: known often enough, same figure at the SEC, sound, not leaning on timing, no copies, not against reason.
- **Tone is out, here and in any past test.** A language model has read those years and knows how they ended. **Rotation is out:** it made the model worse on old years.
- A figure counts from 50 days after a quarter ends and 105 days after a year ends, or from the day after filing if that is later. The same rule holds in every year. A filing is dropped once its
  period is 230 days old. A company needs 11 of the 22. Something missing counts as the middle.

## Model and books

- Trees as in #158: 150 of at most 8 leaves, five seeds averaged. The answer to learn is the next 20-session return per unit of swing, ranked within the date. Trained from scratch each January
  on everything finished by November 25. Forgetting faster did worse (`test-161/SUMMARY.md`).
- **A new book each week, held 60 sessions,** so twelve run side by side. Bought one session after the signal, 0.10 per unit traded. Results in points per 20 sessions, as in earlier tests. t allows
  for the 60 sessions of overlap.

## Data

| | Learning | Unseen |
|---|---|---|
| Dates | company figures 279 weekly, August 2011 to February 2017; prices 811 weekly, 2001 to March 2017 | about 486 weekly, April 2017 to November 2026 |
| Companies | about 940 a date. Those gone before March 2015 are missing | about 680 a date from `test-153/later-prices.npz`. Those gone since 2017 are missing |
| Figures | the public archive of #145 | SEC Financial Statement Data Sets, free and in the public domain |
| Returns | the same archives as #158 | the frozen file of #153. Price rules have been run on it, no company figure has |

- The board's 54 companies are ranked against the list. They are never on it, never in the training, and never in the main result.
- **Same figure from both sources.** Winter 2016/17 is covered by both. `prepare.sh` compares the places company by company and stops below 0.80 for any figure or 0.90 on average. No return is
  read for that.

## Bars, on the unseen years

| | Simple | Learned | Full |
|---|---|---|---|
| **Evidence:** order in the whole list, clean returns | above zero, **t 2.5** | above zero, **t 2.5** | above zero, **t 3.0** |
| **Money:** best fifth of the jumpiest third against holding that group, points per 20 sessions after costs | **+0.30** | **+0.30** | **+0.30** |
| Money to 2020 and from 2021 | both above zero | both above zero | both above zero |
| Money after its market exposure is taken out | above zero | above zero | above zero |
| Money against worthless picks (1,000 sets without information) | above 97.5% | above 97.5% | above 97.5% |
| Money against today's formula, rebuilt without tone and rotation (73% of its weight, #151) | better | better | better |
| Money against the simple grade | | **better** | **better** |
| Money against the simple grade with a plain price rule (strong, near its high, calm) | | | better |

- **Order** is the rank correlation between grade and the next 20 sessions on each date, averaged. **Clean returns** are per unit of swing, with sector, market exposure, size and swing taken out. t from
  windows that do not overlap.
- **Why two bars.** The first version asked t 2.5 of the best fifth itself. A rehearsal with made-up company figures and the real returns showed how wild the later years are: the simple grade would
  have needed +0.72 points, nearly twice its old-year edge. Such a test can hardly say yes to anything. The order uses about 680 companies a date instead of 45, so t 2.5 is asked where it can be seen,
  and the money bar stays at +0.30.
- **Why t 3.0 for the full grade.** Its price half has been seen on these years. In the rehearsal it alone lifted the order to t 1.6 with made-up company figures.
- The whole list's money result is shown and has no bar. QQQ with dividends is shown beside each grade.

**Kill.** A missed evidence bar closes that grade for these inputs. One run. No second setting on these years.

## What each result leads to

- **All bars passed: the simplest such grade goes to Ani** as a grade that may guide buying. The learned one only if it beats the simple one, the full one only if price earns its place.
- **Evidence passed, money missed:** there is information, but not enough to pay for trading on it. The simplest such grade may replace today's letter as information, if its order is better than that of
  today's formula. Still no reason to buy. Ani decides.
- **Evidence missed by all three:** closed. The letters stay information only.
- **The letter on the board** follows the result on the list. The order among the board's own companies is shown and is not a bar, for the reason below.
- To be offered as a portfolio of its own, a grade must also beat QQQ with dividends over the same days.

**If Ani then says yes:** the new grade is computed each evening from the newest filings and closes and shown with the groups that moved it most. The stop rule of `test-161-registration.md` is
written down before the first trade. Dashboard and desk change together, after Buddy's parity check.

## Why the board cannot judge a grade

The board was picked knowing who won. I repeated that on companies the system never graded, 2013 to February 2017 (`old_walk.py`). Order between grade and next 20 sessions, average of 60 boards of
fifty:

| How the board of fifty was picked | Simple | Learned | Full | Today's formula |
|---|---|---|---|---|
| At random | +0.008 | +0.013 | +0.023 | +0.008 |
| 25 from the best fifth by 2017, 25 calm ones | +0.020 | -0.017 | -0.019 | +0.030 |
| 25 that rose most by 2017, 25 calm ones | +0.005 | -0.047 | -0.058 | +0.015 |

Picking with hindsight turns a small right-way order into a wrong-way one for the learned grades, and lifts today's formula. The real board showed the same pattern (first version: learned -0.043,
formula +0.014, 38 names). So the board's record can neither clear nor condemn a grade. That holds for today's letters too.

## What to expect

Old years, always predicting ahead, January 2013 to February 2017, the locked code.

| | Evidence: order, clean returns | Money: jumpiest third, points per 20 sessions after costs | Growth a year | Money: whole list |
|---|---|---|---|---|
| **Simple** | +0.016 (t 1.9) | **+0.41 (t 1.6)** | 14.4% | +0.22 (t 1.5) |
| **Learned** | +0.015 (t 2.2) | **+0.40 (t 1.7)** | 14.5% | +0.25 (t 1.4) |
| **Full** | +0.019 (t 2.7) | **+0.44 (t 1.7)** | 14.8% | +0.17 (t 0.9) |
| Price half alone | | +0.28 (t 1.0) | 11.9% | +0.07 (t 0.3) |
| Today's formula | +0.011 (t 1.2) | +0.11 (t 0.5) | 9.7% | +0.09 (t 0.5) |
| Holding the group | 0 | 0 | 8.3% | 0 (12.0% a year) |

- About 55 versions have been looked at on these years, so the numbers flatter.
- **Learning added nothing** (-0.01 against the simple grade), and neither did price (+0.04 against the learned one).
- The signal was weaker from 2015 on than before.
- **How sharp the test is,** with the noise measured in the rehearsal. If the old-year edge lasted at full strength, the simple and the learned grade would each pass the evidence bar about one time in
  two, and all bars about one time in four and one in six. At half strength: evidence one time in nine, all bars one in thirty.
- **Predicted chance:** all bars simple 6%, learned 4%, full 3%. Evidence alone about one in eight for the simple and the learned grade.

## Checks before the lock

- Four random markets: no grade passed in any. A planted company pattern is found by the learned and the full grade, while today's formula finds nothing.
- Changing every later filing, price and return changes no earlier input and no earlier grade. The price half sees exactly what #158 saw. A book worked out by hand matches.
- Real old filings, put into the form of the SEC files and sent through the whole new path, gave the same places as the old path (agreement 0.94 to 1.00 for each figure).
- `prepare.sh`, the verdict and the recheck were rehearsed from start to end on those real old filings and **made-up** company figures after 2016: the simple grade gave +0.12 (t 0.4),
  the learned one -0.26 (t -1.3), the full one -0.18 (t -0.8), and orders of t -0.4, -0.5 and +1.6. Nothing passed, as it should be. `recheck.py` showed the same picture: +0.15, -0.31 and -0.19 before
  costs.
- The SEC's links were read on its page: every quarter from 2015 to 2026 Q3 is there under the same pattern.

## Run it (Buddy)

Where sec.gov and Yahoo are reachable. About 46 archives of 45 to 125 MB. Each is cut to our companies and dropped, and a stopped run carries on. Needs numpy, pandas and lightgbm (I used
4.7.0), and scikit-learn for the recheck. Everything else is in the repository, the VIX closes included (`test-160/vix.csv`, from github.com/datasets/finance-vix, commit b9b45d9). The download
also keeps figures this test does not use (gross profit, research, debt, buybacks and more), so a later test needs no second one.

```
SEC_CONTACT="a name and an address" bash test-160/prepare.sh          # add ANSWERS=folder if the Yahoo answers of #153 are still there
git add test-160/rows-later-1.npz test-160/rows-later-2.npz test-160/board-returns.npz test-160/picks.txt && git commit -m "Test #160: later rows and picks, no result read"
cd test-160 && python3 grade_model.py run --plan plan.json --out .
python3 recheck.py --plan plan.json
```

- `prepare.sh` reads no result. **It stops by itself on a data fault:** the two sources disagree, a figure is present for fewer than half of the companies (operating income, its margin and its
  steadiness: 40%), or fewer than 400 companies on any date. Then write to me before going on.
- The commit between the two steps proves that the picks came before the result.
- `recheck.py` is the second opinion: own price inputs, own groups, own training loop, another tree library. It should show the same picture before costs, not the same decimals.
- `filings.csv.gz` and `closes.npz` stay on the machine and out of git. The SEC asks for a contact with every request. It goes into the request and is never written to a file.
- **For any look at the data before the run:** later years may be checked for missing and odd values only. A return after February 2017 that has been set against a company figure is spent.
  `explore.py` works on old years alone and is safe.

## Limits

- No grade has seen the later years. I know in general how value, growth and strong stocks did in them. So inputs, groups and settings were fixed on old years only.
- Companies that disappeared after 2017 are missing, and the list was drawn in 2016. In the old years the same holds before March 2015. The pages of #155 and #158 say the old table holds failed
  companies from 2010 on. That is wrong: it holds them from March 2015 on.
- The learned grade leans on low debt being bad, a pattern of years with near-zero interest rates.
- Old share counts come from profit over earnings per share, later ones from the reported average count.
- Banks and insurers have no operating income and are judged on fewer numbers.
- Foreign companies without 10-Q filings (ASML, TSM, ARM and others) get no grade.
