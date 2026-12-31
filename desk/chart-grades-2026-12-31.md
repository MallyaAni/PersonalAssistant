# Grades on every chart (December 31, 2026)

Asked for by Ani: IREN's monthly chart showed no grade in 2022, and MU's drops to B and C were hard to see on the higher timeframes. Designed by Claude. Buddy applies, checks parity and publishes. No grade, formula or rule changes.

![Before and after: IREN monthly in 2022, MU monthly from 2021 to 2026](chart-grades-2026-12-31.png)

## What was wrong

1. **The first grade was never drawn.** Only changes were. IREN was a C from October 3, 2022 to November 11, 2025, so three years of its monthly chart said nothing. Ten names never changed and showed no grade on any chart.
2. **Weeks and months kept only their last change.** 77 of 927 changes vanished on the weekly chart, 314 on the monthly one, drops among them.
3. **Chips covered the candles,** and each other where changes came thick.
4. **A view without a change showed no grade.** The line under the chart still spoke of a grade strip that no longer exists.

## The rules now, the same on daily, weekly, monthly and 15 minutes, on both pages

- A chip stands where a grade became a new one, with the new letter only. **The first grade counts.** Still no strip and no blocks.
- **Every view opens with the grade in force there,** drawn pale and dashed. The two dates above the chart carry their grades too.
- **Several changes in one week or month:** the last one on top, and below it a lower or higher grade that was touched on the way. A month that went A, C, B shows C and B. Tap the chip for every date.
- **Chips have their own room below the candles** and never overlap. When it gets tight, the newest grade and drops to B or C stand first, steps between A and A+ go last. What does not fit is counted above the chart ("6 more bars with a new grade, zoom in").
- **Monthly opens on all years** instead of three, or 2022 would stay out of sight. Weekly has a new 3Y button.
- The panel after a tap shows dates with the year.

## Checked

| | |
|---|---|
| Rules alone, all 57 names: daily, weekly, monthly, every range, every year 2022 to 2026, four widths | 5,244 views. No overlap, no chip cut off, every view with a grade, newest grade always there |
| The real page, all 54 names with prices here: 15 minutes, daily, weekly, monthly, every range button, first and last chip tapped, phone and wide screen | 2,808 presses, 0 errors |
| Drops to B or C without room | only on All, and on three years of weeks on a phone: 14 in all 57 names together at phone width, counted above the chart |
| Tests, types | 109 pass, no new type error |

**Found on the way:** the chart library hands every layer a property called `layout`. My first version used that name and would have broken the page. Drawing the real component showed it.

**Also:** three share counts of Ani's left the public code (`dashboard/server/src/actions.ts`). Others remain in older notes under `ops/` and `desk/` and in `dashboard/DATA-PLAN.md`.

## Not checked here

A real phone or browser: panning and pinching use the old code, which was not touched. DRAM, SCHD and XLE have no prices here, they passed the rules alone.

## For Buddy

1. Apply the patch, run `bun test shared/compose/compose.test.ts` and `bun run typecheck` in `dashboard/`.
2. **Rebuild the desk snapshot.** The first grades are written into it. `parity-check.py` now expects 4, 36 and 18 markers for IREN, CRDO and NVDA, was 3, 35 and 17.
3. Open IREN monthly (C in October 2022) and MU weekly, 3Y (C in October 2024, B in December, A in January 2025, C in February) on both pages, then publish.
