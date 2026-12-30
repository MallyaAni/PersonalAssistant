# Backfilled grade changes: what they can and cannot prove

Claude, 2026-12-29. Based on `desk/uniform-grade-history.json` (57 names, 54 resets,
October 2022 to December 2026, today's formula applied to every date).

**Short answer: Buddy is right that it cannot prove the grade picks stocks. It can kill
the idea, and it is good for questions about mechanics. The clean test runs the same
formula on companies the system never graded (Test #151).**

## Why a good result on the board proves nothing

| Problem | Which way it pushes |
|---|---|
| The names were chosen knowing how they did | up |
| Tone was read by a model that may know the outcome | up |
| The formula was tuned on these names and years | up |
| The same returns were already used in #141, #143 and others | up |

All four flatter the grade. So a pass is not evidence, and a failure is strong evidence
against it. #143 already failed on exactly these letters.

## It is also far too small

- 476 letter changes in four years. Outside memory, 101 moved into A or A+ and 102 out.
- With 53 dates and returns this spread out, only an edge of about 4.6 points per 20
  sessions would show. Nothing in this project has come close to that.
- Daily letters add rows but not evidence: the same change is counted on many days.

## What it can be used for

| Use | OK? |
|---|---|
| How often letters change, how long they last (19% are undone at the next reset) | yes |
| Which vote caused each change, and whether price or a filing did it | yes |
| Checking that chart, desk and alerts agree | yes |
| Comparing two ways to size or time the same holding on the same day | yes, both sides carry the same bias |
| Showing that A beats C, or that an upgrade is a buy | no |
| Choosing weights, thresholds or which analyst to keep | no |

## Rules for using it

1. Label every use "backfill, not a record". The letters shown at the time stay in the
   frozen file.
2. Use the version without tone for any backtest. Keep the tone version for display.
3. Compare a stock with itself on other days, never with the board average.
4. A failure closes an idea. A pass only earns a test on companies never graded.
