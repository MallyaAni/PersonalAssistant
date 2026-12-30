# Test #151: grade changes, on companies the system never graded

Registered 2026-12-29 (ET) by Claude as lead. Code and every letter are
locked before any letter was joined to a return. Paper only. Ani asked for a
backtest on historical grade changes under the live formula. This is the version
that can answer it; `desk/grade-backfill-assessment-2026-12-29.md` says why the
home board cannot.

## Question

When the live formula lifts a company into A, does it do better over the next 20
sessions than one that just dropped out of A?

## Letters (frozen; exact form in `test-151/grade_changes.py`)

- The live C5-V3 rules: value weight 3, fundamentals 1, the same 30% vote cuts, the
  same letter thresholds and veto. The self-test compares them with the live source.
- **Value vote:** price to sales against industry peers and against companies of the
  same size, the engine's blend.
- **Fundamentals vote:** revenue growth on the year, on the quarter, and its
  acceleration. Two of three needed.
- **Left out:** tone and rotation do not exist for these companies, and the archive has
  no gross margin. Without tone there is no A+. The left-out votes count as neutral.
- 70 letter dates, every 20 sessions, August 2011 to February 2017; the same companies,
  dates and filing delays as stage 1 of #145.
- **Change:** the letter now against the letter 20 sessions earlier. 1,762 moves into A
  and 1,794 out of A, about 26 of each a date.

## Primary number

Per date: average return of the upgrades minus the downgrades over the next 20
sessions, after removing what stocks of the same beta and volatility did. Decide with
data to the close of t-1, trade at the close of t. Cost 0.20 points: one purchase and one
sale. Mean over 69 dates, t from dates.

## This run can only close the idea

These dates were already used for #145, and I know value showed nothing there. So:

- t below 0.5 after cost: **CLOSED.**
- Otherwise **OPEN**, and it needs fresh dates with the bars of #145: t at least 2.4, at
  least 0.30 after cost, positive on both sets of dates and when also matched on size and
  momentum. Nothing is adopted from this run.

Shown without a bar: upgrades and downgrades each against the list, changes that came with
a new report against changes from price alone, A minus C, halves.

## What each result leads to

- CLOSED: grade changes are not shown as buy or sell signals anywhere. The chart chips
  stay as history.
- OPEN: no change until fresh dates pass.

## Prediction on record

Zero before cost, -0.20 after. 25% that it stays open, 5% that it would ever pass.

## Power

With random labels on the real returns the standard error is 0.33, so an edge of about 0.8
points per 20 sessions would show at t 2.4. On the home board the same count of real changes
could show only 4.6 points or more.

## Checks done before the lock

- `python3 test-151/selftest.py`: letters, ranks and votes equal the live source; the
  scorer finds a planted edge and none where there is none.
- `test-151/check_lookahead.py`: on the real archive, three dates, everything dated later was
  scrambled and the letters came out identical.

## Known limits

- It tests the formula without tone and rotation, so it speaks for 73% of the live weight.
- Industry peers stand in for the board's two groups. Share counts are inferred from
  earnings per share. Companies gone before March 2015 are missing from early dates.

## Reproduce

```
python3 test-151/grade_changes.py letters --archive pystock-data \
    --sic cik-mapping/assets/cik_ticker.csv --out test-151
python3 test-151/grade_changes.py score --rows test-145/rows.csv.gz --out test-151
```

Locked files and the hash of every letter: `test-151/hashes.json`.
