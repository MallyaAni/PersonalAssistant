# Test #160: one learned grade from raw numbers, price and market state

Registered Dec 30, 2026 by Claude (lead). Branch `claude/raw-grade`. **Approved by Ani on Dec 30:** raw grade numbers plus price and regime, a learned grade, a locked test on unseen
years, costs, dumb baselines, no tone, no waiting period. Claude designs, Buddy verifies, Ani approves anything live.

**State at the lock:** no company figure from after March 2017 has been read or joined to a return. The unseen years need one download that this workspace cannot make. How the price
half did after 2017 is known (#158: it worked to 2020 and not since), so the grade that contains it needs a higher bar. An earlier lock of the same afternoon covered the company half
alone. It was never sent out and never run.

## The grade in plain words

- Each week every company gets a place in the list, twice. Once for its raw figures: how cheap, how fast it grows, how profitable. Once for price and market: strength, trend, distance
  to its high, swing, and whether the market is above its 200-day average and VIX is high or low.
- A small model learned from old years what such figures were followed by. No votes, no letters, no tone.
- The grade is the plain average of the two places. Best fifth of the list A, next 30% B, the rest C.

## Questions

1. **Full grade:** in years it never saw, does the best fifth of the jumpiest third beat holding that whole group, after costs?
2. **Company half alone:** the same question. It tells whether price and regime earn their place.

## Inputs

| From | Inputs, each ranked against the list of the day |
|---|---|
| Value | past-year earnings, sales, operating income and operating cash flow, each over market value |
| Fundamentals | quarterly revenue growth on the year and its acceleration; operating margin; operating income over assets; change in quarterly profit; profit not backed by cash; growth in assets; growth in shares |
| Price | twelve-month strength; 21-day trend; distance to the 52-week high; swing |
| Market state | the list against its 200-day average; VIX against its ten-day average (not ranked, the same for every company) |

- **Tone is out, here and in any past test.** A language model has read those years and knows how they ended, so its score for an old release can carry the answer. On the board 929
  releases showed no edge anyway (#148).
- **Rotation is out.** On old years it made the company half worse (+0.27 with it, +0.43 without, first version).
- A figure counts from 50 days after a quarter ends and 105 days after a year ends, or from the day after filing if that is later. The same rule holds in every year. A filing is dropped
  once its period is 230 days old. A company needs six of the twelve figures. A missing price place counts as the middle.

## Model

- Each half: the trees of #158, unchanged. 150 trees of at most 8 leaves, five seeds averaged. The answer to learn is the next 20-session return per unit of swing, ranked within the date.
- **Two halves instead of one big model,** because prices go back to 2001 and company figures to 2011. Each half learns from all the years it has. One model on all 18 inputs did no better
  on old years (+0.39 and +0.21 in two forms, against +0.43).
- **Equal weights,** because nothing on old years says which half deserves more.
- **Changing markets.** Both halves are trained again from scratch each January on everything so far, with a five-week gap. Forgetting faster did worse, on old years and on later ones
  (`test-161/SUMMARY.md`). The market's state is an input. Three other ways are shown for the company half without a bar: market state as an input there too, recent weeks counting more,
  and one model per market state.

## Data

| | Learning | Unseen |
|---|---|---|
| Dates | company half 279 weekly, August 2011 to February 2017; price half 811 weekly, 2001 to March 2017 | about 486 weekly, April 2017 to November 2026 |
| Companies | about 940 a date. Those gone before March 2015 are missing | about 680 a date from `test-153/later-prices.npz`. Those gone since 2017 are missing |
| Figures | the public archive of #145 | SEC Financial Statement Data Sets, free and in the public domain |
| Returns | the same archives as #158 | the frozen file of #153. Price rules have been run on it, no company figure has |

- The board's 54 companies are ranked against the list. They are never on it, never in the training, and never in the main result.
- The price half has no twelve-month history before July 2017 in this file. Until then the full grade is the company half.

## Dumb baselines, on the same days

1. Holding the whole group.
2. Today's grade formula, rebuilt from the live rules without tone and rotation, 73% of its weight (#151).
3. The same numbers without learning: each figure ranked and added up with a fixed sign. For price: strong, near its high, calm.
4. Worthless picks: 1,000 sets of scores with no information.
5. QQQ with dividends.

## Bars, on the unseen years, jumpiest third

| | Full grade | Company half |
|---|---|---|
| Best fifth beats holding its group, points per 20 sessions after costs (0.10 per unit traded) | at least 0.30, **t 2.5** | at least 0.30, **t 2.2** |
| To 2020 and from 2021 | both above zero | both above zero |
| After its market exposure is taken out | above zero | above zero |
| Worthless picks | above 97.5% of them | above 97.5% of them |
| Today's formula | better | better |
| The same numbers without learning | better | better |

The whole list is shown and has no bar. On old years the edge there was about 0.2, too small to pass.

**Kill.** A missed bar closes that question for these inputs. One run. No second setting on these years.

## What each result leads to

- **Full grade passes and is ahead of the company half:** the full grade goes to Ani.
- **Only the company half passes, or it is ahead of a full grade that also passes:** the company half goes to Ani. Price and regime stay as risk information.
- **Neither passes:** closed. The letters stay information only.
- **The letter on the board** follows the result on the list. The order among the board's own companies is shown and is not a bar, for the reason below.
- To be offered as a portfolio of its own, a grade must also beat QQQ with dividends over the same days.

**If Ani then says yes:** the new grade is computed each evening from the newest filings and closes, trained again each January, and shown with the three figures that moved it most. The stop
rule of `test-161-registration.md` is written down before the first trade. Dashboard and desk change together, after Buddy's parity check.

## Why the board cannot judge a grade

The board was picked knowing who won. I repeated that on companies the system never graded, 2013 to February 2017 (`old_walk.py`). Order between grade and next 20 sessions, average of 60
boards of fifty:

| How the board of fifty was picked | Full grade | Company half | Price half | Today's formula |
|---|---|---|---|---|
| At random | +0.024 | +0.015 | +0.021 | +0.007 |
| 25 from the best fifth by 2017, 25 at random | +0.006 | +0.004 | +0.003 | +0.013 |
| 25 from the best fifth by 2017, 25 calm ones | -0.010 | -0.005 | -0.013 | +0.030 |
| 25 that rose most by 2017, 25 calm ones | -0.045 | -0.036 | -0.042 | +0.015 |
| **Ani's real board, 38 names** | **-0.051** | **-0.043** | **-0.040** | **+0.014** |

- **Picking with hindsight turns a small right-way order into a wrong-way one, and lifts today's formula.** A company with weak numbers is on such a board only because it rose later.
  The real board shows just that pattern.
- So the board's record can neither clear nor condemn a grade. That holds for today's letters too.

## What to expect

Old years, always predicting ahead, January 2013 to February 2017, the locked code. Points per 20 sessions after costs, best fifth against its group:

| | Jumpiest third | Growth a year | Whole list |
|---|---|---|---|
| **Full grade** | **+0.43 (t 1.6)** | 14.4% | +0.18 (t 1.0) |
| **Company half** | **+0.37 (t 1.6)** | 13.9% | +0.19 (t 1.3) |
| Price half | +0.49 (t 1.4) | 14.4% | +0.18 (t 0.7) |
| Both without learning | +0.30 (t 1.0) | 12.7% | +0.19 (t 0.9) |
| Company figures without learning | +0.12 (t 0.4) | 9.6% | +0.11 (t 0.6) |
| Today's formula | -0.04 (t -0.1) | 7.2% | +0.03 (t 0.2) |
| Holding the group | 0 | 8.0% | 0 (12.0% a year) |

- **Neither grade would pass its own bars on old years.** Four years are too few, and about 40 versions were looked at there. Trees on company figures gave +0.2 to +0.5, straight lines
  +0.12 and -0.02, any single figure alone -0.65 to +0.40.
- **Adding price and regime gained nothing that can be measured:** +0.06 (t 0.3). Since 2021 that half has earned nothing (#158, #161), so there the company half has to carry the grade.
- Learning beat the same numbers without learning by +0.13 (t 0.6) for the full grade and +0.25 (t 0.7) for the company half. That is not proven either.
- With shuffled answers the company half gave -0.06, -0.27 and -0.12.
- It is not only a taste for calm, large or rising stocks. With those held equal, +0.37 of +0.48 remained (first version, 29 inputs).
- **Predicted chance of a pass: full grade 8%, company half 17%.**
- **How sharp the test is** depends on how wild the later years are. If the company half's true edge is +0.36, it passes between one time in four (results as jumpy as #158's were after
  2017) and a bit more than half the time (as jumpy as in the old years). A true edge of 0.20 passes between one time in twelve and one in five.

## Checks before the lock

- Four random markets: neither grade passed in any. A planted company pattern is found by both (full t 5.7, company half t 6.4), while today's formula finds nothing.
- Changing every later filing, price and return changes no earlier input and no earlier grade. The price half sees exactly what #158 saw.
- The step from filings to inputs, written twice, agrees on all 86,837 filings of the archive.
- `prepare.sh` was rehearsed from start to end on made-up downloads, and a missing figure stops it. A dry run on **made-up** company figures with the real prices and returns: full
  grade +0.03 (t 0.2), company half -0.13 (t -1.0). Neither passed, as it should be. `recheck.py` showed the same picture, +0.08 and -0.10 before costs.
- The SEC's links were read on its page: every quarter from 2015 to 2026 Q3 is there under the same pattern.

## Run it (Buddy)

Where sec.gov and Yahoo are reachable. About 46 archives of 45 to 125 MB. Each is cut to our companies and dropped, and a stopped run carries on. Needs numpy, pandas and lightgbm (I used
4.7.0), and scikit-learn for the recheck. Everything else is in the repository, the VIX closes included (`test-160/vix.csv`, from github.com/datasets/finance-vix, commit b9b45d9).

```
SEC_CONTACT="a name and an address" bash test-160/prepare.sh          # add ANSWERS=folder if the Yahoo answers of #153 are still there
git add test-160/rows-later.npz test-160/board-returns.npz test-160/picks.txt && git commit -m "Test #160: later rows and picks, no result read"
cd test-160 && python3 grade_model.py run --plan plan.json --out .
python3 recheck.py --plan plan.json
```

- `prepare.sh` reads no result. **It stops by itself on a data fault:** a figure present for fewer than half of the companies (operating income, its margin and its return on assets: 40%),
  or fewer than 500 companies on any date. Then write to me before going on.
- The commit between the two steps proves that the picks came before the result.
- `recheck.py` is the second opinion: own price inputs, own training loop, another tree library. It should show the same picture before costs, not the same decimals.
- `filings.csv.gz` and `closes.npz` stay on the machine and out of git. The SEC asks for a contact with every request. It goes into the request and is never written to a file.

## Limits

- The models have not seen the later years. I know in general how value, growth and strong stocks did in them. So inputs, settings and weights were fixed on old years only.
- Companies that disappeared after 2017 are missing, and the list was drawn in 2016. In the old years the same holds before March 2015. The pages of #155 and #158 say the old
  table holds failed companies from 2010 on. That is wrong: it holds them from March 2015 on.
- Old share counts come from profit over earnings per share, later ones from the reported average count.
- Banks and insurers have no operating income and are judged on fewer numbers.
- Foreign companies without 10-Q filings (ASML, TSM, ARM and others) get no company half, so no learned grade.
