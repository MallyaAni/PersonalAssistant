# Test #38 — Does the papers ensemble's 9/21 leg earn its place?

**Date:** 2026-11-09 · **Register row:** #38 · **Status:** COMPLETED
**Script:** `ensemble-leg-test-2026-11-09.py` · **Results:** `ensemble_leg_results.json`
**Pre-registration:** experiment-register.md, row #38 + pre-registration section (written BEFORE running; nothing below was changed after seeing results, except one disclosed branch-implementation correction — see "Verdict").

## Question

The §0d papers layer in both daily-note crons gates Buys with a 2-of-3 ensemble — {9/21 EMA agreement, 12-month return sign, 50/200 agreement}. Ani's decision rule (2026-11-09): whichever variant returns the best backtested results over multiple names decides whether the 9/21 leg stays. The notes keep the current filter (variant A) until she sees this verdict — **this test makes NO live change.**

## Variants

| Variant | Gate (applied to entries only) |
|---|---|
| A (current) | ≥2 of {EMA9>EMA21, 12m return > 0, EMA50>EMA200} |
| B (leg dropped) | 12m return > 0 AND EMA50>EMA200 |
| C (leg replaced) | ≥2 of {zone/trendline state, 12m return > 0, EMA50>EMA200} |
| D (control) | no gate |

Definitions fixed in the pre-registration. Notes: "50/200 agreement" is defined as the golden-cross state EMA50 > EMA200 (the cron text gives no finer definition; the price > EMA200 reading is a footnote check below). The zone/trendline leg (C) is point-in-time per name — fractal pivots (5-bar, confirmed only), ATR(14), support zones clustered within 0.5×ATR, descending trendline through the last two major swing highs — replicating `build_zones_trendlines.py` on trailing 252 bars of `data/prices/` raw OHLC, using only bars ≤ the reset date. Price-only evaluation throughout (Ani's 2026-11-09 convention).

## Controls (hard stop — passed)

| Check | Expected | Got |
|---|---|---|
| Costed flat H3 (unmodified `run_grade`) | +270.3% | **+270.3%** ✓ |
| Price-only control D (overall) | +271.0% | **+271.0%** ✓ |
| D sub-periods G1/G2/G3 | +44.7 / +81.7 / +40.7 | **+44.7 / +81.7 / +40.7** ✓ |
| Gated runner with gate off vs original `run_grade` | identical values | **identical** (asserted) ✓ |
| History-file A grades vs harness panel | 253 = 253 | **253 = 253** (asserted per signal) ✓ |

## Signal level (PRIMARY — 54 names)

Population accounting: 253 A-grade name-resets (52 resets, 2022-10-03–2026-10-27) → 247 with a full 20-session forward window (the final reset's 6 signals have none) → **217 in the common sample** (30 signals at the first four resets lack a 252-session lookback for the 12-month leg and are excluded from ALL variants identically). Forward label: 20-session excess return vs SPY. Ungated A mean excess: **+3.64%** (median +2.06%, win 58.5%) — consistent with test #15's +3.6%.

| Variant | Pass n | Pass mean | Pass median | Block n | Block mean | Block median | Separation (pass − block) | Welch t |
|---|---|---|---|---|---|---|---|---|
| A (current) | 211 | +3.87% | +2.13% | 6 | −4.39% | −0.68% | **+8.27pp** | 1.44 |
| B (dropped) | 204 | +4.10% | +2.20% | 13 | −3.57% | −0.10% | **+7.67pp** | 2.32 |
| C (zone/TL) | 207 | +4.02% | +2.28% | 10 | −4.09% | −0.86% | **+8.11pp** | 2.05 |

**The gates work; the legs are interchangeable.** All three variants separate pass from block by ~+8pp — blocked A-signals are genuinely bad signals. But the spread between variants is **0.60pp at most (A +8.27, C +8.11, B +7.67), well inside the pre-registered 1.0pp material margin**. The 9/21 leg contributes nothing measurable beyond the other two legs.

Why: among A-grade names the legs almost always agree. Leg pass rates on the common sample — 9/21: 84.3%, 12-month: 94.5%, 50/200: 97.2%. The grades already select uptrend names, so the ensemble binds on only 6–13 of 217 signals, and the 9/21 leg is the deciding vote in a small subset of those. (The zone/trendline leg passes only 21.2% of A-signals — A names are usually mid-run, away from support — but in a 2-of-3 with two near-always-true legs it changes which few signals get blocked, not how many: C blocks 10 vs A's 6.) Blocked groups are small (n = 6–13), so the t-values are indicative only, as pre-registered; consecutive resets of one name also share overlapping forward windows.

Robustness footnote (pre-registered): variant A with the alternative 50/200 reading (price > EMA200) — separation +6.03pp (pass 212 / block 5). Same qualitative picture; the verdict does not hinge on the 50/200 reading.

## Portfolio level (SECONDARY — flat H3, price-only, gate on entries)

| Variant | Overall | Sharpe | maxDD | G1 | G2 | G3 | Entries | Top pick blocked | Parked by gate |
|---|---|---|---|---|---|---|---|---|---|
| A | +255.2% | 1.57 | −21.1% | +38.6% | +81.7% | +40.7% | 9 | 2 (fell through) | 1 |
| B | +260.6% | 1.59 | −21.1% | +40.7% | +81.7% | +40.7% | 7 | 0 | 4 |
| C | +268.8% | **1.62** | −21.1% | +43.9% | +81.7% | +40.7% | 8 | 1 (fell through) | 2 |
| D (no gate) | +271.0% | 1.60 | −21.1% | +44.7% | +81.7% | +40.7% | 7 | — | — |

Every gate costs a little versus no gate (−2.2pp to −15.8pp) and none changes maxDD (−21.1% everywhere). G2 and G3 are identical across all four variants — the gates only ever bound on 2022–23 entries (all differences are in G1); from 2024 on, every variant holds the same names, MU included. C is the best gated variant on both return and Sharpe, and the closest to ungated. These portfolio gaps rest on 7–9 sleeve entries and are NOT independent evidence of a leg effect — per the pre-registration they serve as the tiebreak, nothing more.

## Verdict (frozen decision tree, applied as registered)

- Not "keep A": A's separation beats B by 0.60pp and C by 0.16pp — both below the 1.0pp material margin.
- Not "drop the gate": separations are ~+8pp, far from zero — the ensemble (in any of the three forms) does filter out genuinely bad A-signals.
- Not "drop to B" on separation: B's separation is the lowest of the three.
- → **NO MATERIAL DIFFERENCE between A/B/C. The 9/21 leg does not earn its complexity.** Per the registered tiebreak for this branch ("the portfolio table is the tiebreak evidence"), the recommendation is **REPLACE WITH C**: C's separation is within noise of A's (0.16pp), and on the portfolio tiebreak C is the best gated variant (+268.8%, Sharpe 1.62 vs A +255.2% / 1.57, B +260.6% / 1.59). Replacing also aligns the filter with Ani's EMA doctrine — entries anchored to zones/trendlines, EMAs as context — at zero measured cost.

**Disclosure (branch implementation):** the script's first run implemented this branch's "C ≥ A descriptively" test on separations alone and printed "drop to B". The pre-registration text — written before any results — designates the portfolio table as the tiebreak evidence in this branch, so the branch was corrected to the registered text (C ≥ A := separation within the 1.0pp margin AND portfolio total ≥ A) and the script re-run. **Every number is byte-identical between the two runs** (controls and all variant figures reproduce exactly); only the branch label follows the registered rule instead of the narrower draft of it. The correction is recorded here and in the script.

## Caveats

- Signal population is A-grade name-resets only — the population the brief specified. In the live notes the ensemble also sits in front of Best-buy ideas; generalisation beyond grade-A signals is not claimed.
- EMA200 at the earliest resets is warmed on ~190–250 sessions from the 2022-01-03 panel start — identical across A/B/C, so it cannot drive the comparison.
- The zone/trendline leg inherits the builder's 1-year trailing window; with more history the leg would see older extremes. 58 of 253 A-signals had legZT true (30 above the descending trendline, 25 resting on support, 3 inside a support zone); 0 were unevaluable for lack of data.
- ~38 tests into the programme: a 0.16–0.60pp separation gap between variants sharing 204–211 of 217 pass decisions is noise by construction, and is called such.

**NO live change.** The daily notes keep variant A until Ani decides.


---

## Addendum (2026-11-09) — variant C with ACTIVE-only trendlines

Ani's trendline-quality fix (the drawn lines "dont look the best" — and they feed decisions): #38's zone/trendline leg used the mechanical descending trendline, including lines price had already broken. Variant C was re-run with clause (a) restricted to **active** descending trendlines — a line already broken by any close strictly between its second anchor and the reset bar (point-in-time, no lookahead) no longer makes the leg true. Zone clauses unchanged. Script: `ensemble-leg-active-addendum-2026-11-09.py` (this test's harness verbatim + the active check); results: `ensemble_leg_active_results.json`; logged as an addendum to register row #38, not a new test.

- **Reproduction:** exact — common sample n=217; C +8.11pp / +268.8% / Sharpe 1.62; controls +270.3% (costed) / +271.0% (price-only D).
- **Dead lines were common:** 29 trendline-clause suppressions across the 253 A-signals; 19 leg flips (True→False, every one via the above-trendline clause) in the 217-signal common sample.
- **Signal level:** C_ACT separation **+9.11pp** (pass 206 @ +4.11%, block 11 @ −5.00%, Welch t 2.45) vs C +8.11pp (t 2.05) and B +7.67pp — the corrected leg separates *better*; the dead-line readings were noise in the pass group.
- **Portfolio level:** C_ACT is **identical** to C (+268.8%, Sharpe 1.62, maxDD −21.1%, same entries/gate stats) — no sleeve entry ever hinged on a dead-line reading.
- **Conclusion:** no material change against either registered threshold (separation below B's +7.67pp; portfolio below A's +255.2%). The REPLACE WITH C recommendation survives — and now rests on the corrected trendline definition. The live notes' ensemble-leg wording was not changed by this addendum; separately, the builder (`zones_trendlines.json`) and the watchlist hook now carry/use active-vs-broken status.
