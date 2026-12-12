# Test #54 — Grades layered ON TOP of the technical signals: do they improve buy/sell quality?

**Date:** 2026-11-11 · **Register row:** #54 · **Status:** COMPLETED
**Script:** `grade-overlay-test-2026-11-11.py` · **Results:** `grade_overlay_results.json` · **Trades:** `grade_overlay_trades.csv`
**Pre-registration:** experiment-register.md, row #54 + pre-registration section (written BEFORE running; the bar below is the registered bar, applied as written).

## Verdict — FAIL: the grade overlay does not improve the technical signals

Ani asked three times on voice (2026-11-11) whether the grades are used on top of the strategy's buy/sell signals to improve them. They are not — and until today that combination had never been tested. It has now: **both registered overlay forms make every headline metric worse than the technical signals alone.** Requiring an A grade at the break (V1) keeps the worst subset of entries and fails all four bar legs. Vetoing deep-negative C entries (V2) removes the *best* subgroup of entries and fails three of four legs. At a trendline break, the grade is not merely uninformative in this sample — it is **inversely** related to episode quality: breaks in C-graded names (win 49.3%, mean +1.80%) beat breaks in B names (41.0%, +0.07%), which beat breaks in A/A+ names (31.6%, +0.41%, median −2.10%). This is a proposal-grade negative: **do not layer the grades onto the technical entries.** No live rule changed.

## What was tested

Base signal (the trendline+volume core of the live Buy/exit conditions, per name, on raw bars from `data/prices/`): **entry** at a daily close above the name's ACTIVE descending trendline — builder machinery (`build_zones_trendlines.py` replica validated in #38: fractal pivots 5-bar, ATR(14), major swing highs ≥20 sessions apart, calendar-day extrapolation, active = no earlier close through the line), the line state computed point-in-time from bars ≤ t−1 — with volume above its prior-20-session mean. **Exit** at the first close below the nearest floor-pivot support (prior session's S1/S2, #48's operationalisation) or back below the entry trendline. Prices: `close_adj` from `grade_actions_daily.json`; price-only; window 2022-10-03 → 2026-11-10 (raw bars end 2026-11-06; no episode was left open, so the two-session tail is moot). The live Buy condition's other gates (2 independent signals, weekly direction, QQQ gate, catalyst guard) are portfolio/context gates and were excluded from the registered base by design, stated in advance.

Variants share the engine, exits and prices; only entries are filtered. **V1 GRADE-CONFIRM:** enter only if the daily completed C5-V3 grade is A/A+ on the entry close or within the prior 3 sessions. **V2 GRADE-VETO:** skip the entry iff the entry-day grade is C with conviction ≤ −1.0. **V3 (ML risk veto) was DROPPED at registration, not run:** risk predictions exist only at the 52 reset dates (`risk_model_rows.csv` is (reset × name) rows; the fitted models were trained once on tune pairs with forward windows ending ≤ 2024-12-31, so tune-period predictions are in-sample; `grades.json` carries risk only as of the last reset). There is no daily point-in-time P(drawdown > 15%) series, and technical entries essentially never fall on reset dates, so the variant cannot be evaluated on the same episode population. Building a walk-forward daily risk model is a separate test, not a silent component of this one.

## Controls (hard stops — all passed)

| Check | Expected | Got |
|---|---|---|
| Trendline-driver fidelity vs the builder's own code path (`build_zones_trendlines.py` imported and re-run on the identical trailing-252-bar window ending 2026-11-06, 23 zones tickers) | anchors/slope reproduced | **23/23** ✓ (anchor dates exact; prices within the builder's own 2dp output rounding, max diff 0.005; slopes within its 4dp rounding — a first run with a 1e-9 price tolerance tripped on that rounding alone and was corrected before any results were read) |
| Filter-off identity (same engine: always-true filter; V1 with the confirm set widened to all grades over all history; V2 with threshold −1e18) | reproduce V0 episode-for-episode | **exact, all three** ✓ |
| Grade/price data integrity | entries/exits priced; grades present | missing-grade events **0**, unpricable entries **0**, open episodes **0** ✓ |

## Headline results vs the registered bar

Bar (ALL legs, vs V0): (i) higher aggregate compounded return (sum over names of per-name compounded closed-episode returns); (ii) pooled median episode return > V0's median AND > 0; (iii) pooled win rate ≥ V0 + 5pp; (iv) ≥ 60 closed episodes in the variant.

| Variant | Closed | Filtered | Win rate | Mean | Median | Sum | Aggregate compounded (Σ names) | (i) | (ii) | (iii) | (iv) | Bar |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **V0 base** | 398 | — | 46.0% | +1.33% | −0.48% | +528.4pp | +465.0pp | — | — | — | — | — |
| **V1 confirm** | 43 | 355 | 32.6% | +0.40% | −1.85% | +17.3pp | +14.3pp | ✗ | ✗ | ✗ | ✗ | **FAIL (0/4)** |
| **V2 veto** | 294 | 104 | 44.9% | +1.07% | −0.53% | +314.5pp | +275.2pp | ✗ | ✗ | ✗ | ✓ | **FAIL (1/4)** |

V0's 398 closed episodes clear the 60-episode sample floor easily, so this is a settled negative at the registered bar, not an inconclusive one. Descriptive extras: pooled compounded product V0 +3,327.9% / V1 +3.5% / V2 +875.3% (an equal-weight episode chain, not a portfolio); mean hold V0 4.7 sessions; both filters acted as pure subsets of the V0 episode set in this run (each variant's kept-episode statistics match the corresponding static split of V0's episodes to rounding), so the comparisons below are clean subtractions, not path artefacts.

## Why each variant failed — the grade points the wrong way at a break

**The base signal's anatomy (V0).** 398 episodes across all 54 names; 38 names net positive, 16 net negative (AMD, ASML, AVGO, CDNS, CIFR, CLS, GOOGL, MSFT, NBIS, NEE, PG, SCHD, SLB, SNDK, WDC, XOM). The exit is the hair trigger the pre-registration predicted from #48: 290 of 398 exits are pure floor-pivot exits and 367 (92%) involve the pivot leg (31 trendline-only, 77 both); mean hold 4.7 sessions. The median episode is negative (−0.48%) and the win rate 46.0% — the base signal's positive mean (+1.33%) and +465.0pp aggregate are carried by its right tail. So the base is no star either; the question was only whether grades improve it. They do the opposite:

**V1 (confirm) — keeps the worst entries.** The confirm discards 355 of 398 signals and keeps 43 whose quality is the worst of any group measured: win 32.6%, median −1.85%. Split V0's episodes by entry-day grade and the ordering is exactly inverted — **A/A+ entries: n=38, win 31.6%, mean +0.41%, median −2.10%; B entries: n=78, win 41.0%, mean +0.07%; C entries: n=282, win 49.3%, mean +1.80%, sum +507.2pp of V0's +528.4pp.** The mechanism is the same one #52/#53 diagnosed from the other side: the vote reaches A only after strength is established — after the run — so a descending-trendline break that coincides with an A is typically a late-cycle break in an already-extended name, while a break in a still-C name is an early reversal the vote has not yet ratified. Confirmation selects for lateness.

**V2 (veto) — removes the best entries.** The 104 entries the veto targets (grade C, conviction ≤ −1.0) are the strongest subgroup in the whole test: **win 49.0%, mean +2.06%, sum +213.9pp** — better than the 294 it keeps (44.9%, +1.07%). The most hated names at a trendline break were, on average, the best breaks. A veto built on the grade would have systematically deleted them.

## CRWV and ORCL in full

CRWV's technical signal fired only three times in the window (its raw history starts at the 2025-03 IPO), and all three entries were graded C/C/B — so V1 takes none of them, and the veto (which needs conviction ≤ −1.0; CRWV's entry convictions were +0.65/+0.43/+1.08) removes none. The three episodes net **+16.2pp** of sum — the technical signal on CRWV is profitable where the grade signals lost −62.6% in #52, because the entries are early reversals (Jan 2026, off the lows) rather than A-confirmations at tops.

| Variant | Entry | Grade (conv) | Entry px | Exit | Exit px | Exit by | Return | Held |
|---|---|---|---|---|---|---|---|---|
| V0 | 2025-12-19 | C (+0.65) | 83.00 | 2025-12-23 | 80.26 | pivot | -3.30% | 2 |
| V0 | 2026-01-02 | C (+0.43) | 79.32 | 2026-01-20 | 95.22 | pivot | +20.05% | 11 |
| V0 | 2026-08-03 | B (+1.08) | 85.76 | 2026-08-06 | 85.33 | pivot | -0.50% | 3 |
| V1 | — no episodes — | | | | | | | |
| V2 | 2025-12-19 | C (+0.65) | 83.00 | 2025-12-23 | 80.26 | pivot | -3.30% | 2 |
| V2 | 2026-01-02 | C (+0.43) | 79.32 | 2026-01-20 | 95.22 | pivot | +20.05% | 11 |
| V2 | 2026-08-03 | B (+1.08) | 85.76 | 2026-08-06 | 85.33 | pivot | -0.50% | 3 |

ORCL shows the confirm's selection in miniature: of its six technical episodes, V1 keeps the two one-day losers from Aug 2023 (−1.66%, −4.18% — both A/A+ entries) plus the Sep 2025 runner (+29.09%), and drops three small B-graded losers. Net for ORCL the confirm happens to help (+23.2pp kept vs +19.3pp all six) — one name; the book-wide pattern is the reverse, which is why the bar is judged on the book.

| Variant | Entry | Grade (conv) | Entry px | Exit | Exit px | Exit by | Return | Held |
|---|---|---|---|---|---|---|---|---|
| V0 | 2022-10-13 | B (-0.63) | 61.99 | 2022-10-14 | 61.15 | trendline | -1.36% | 1 |
| V0 | 2023-08-15 | A (+0.60) | 112.80 | 2023-08-16 | 110.93 | both | -1.66% | 1 |
| V0 | 2023-08-23 | A+ (+0.72) | 113.33 | 2023-08-24 | 108.59 | both | -4.18% | 1 |
| V0 | 2024-02-05 | B (-0.83) | 112.78 | 2024-02-06 | 111.73 | trendline | -0.94% | 1 |
| V0 | 2024-06-12 | B (+2.16) | 136.47 | 2024-06-14 | 134.28 | pivot | -1.60% | 2 |
| V0 | 2025-09-08 | A (+1.18) | 234.92 | 2025-09-11 | 303.27 | pivot | +29.09% | 3 |
| V1 | 2023-08-15 | A (+0.60) | 112.80 | 2023-08-16 | 110.93 | both | -1.66% | 1 |
| V1 | 2023-08-23 | A+ (+0.72) | 113.33 | 2023-08-24 | 108.59 | both | -4.18% | 1 |
| V1 | 2025-09-08 | A (+1.18) | 234.92 | 2025-09-11 | 303.27 | pivot | +29.09% | 3 |
| V2 | 2022-10-13 | B (-0.63) | 61.99 | 2022-10-14 | 61.15 | trendline | -1.36% | 1 |
| V2 | 2023-08-15 | A (+0.60) | 112.80 | 2023-08-16 | 110.93 | both | -1.66% | 1 |
| V2 | 2023-08-23 | A+ (+0.72) | 113.33 | 2023-08-24 | 108.59 | both | -4.18% | 1 |
| V2 | 2024-02-05 | B (-0.83) | 112.78 | 2024-02-06 | 111.73 | trendline | -0.94% | 1 |
| V2 | 2024-06-12 | B (+2.16) | 136.47 | 2024-06-14 | 134.28 | pivot | -1.60% | 2 |
| V2 | 2025-09-08 | A (+1.18) | 234.92 | 2025-09-11 | 303.27 | pivot | +29.09% | 3 |

## Per-name table (closed episodes)

| Name | V0 closed | V0 win% | V0 mean | V0 median | V0 comp | V1 closed | V1 comp | V2 closed | V2 win% | V2 mean | V2 comp |
|---|---|---|---|---|---|---|---|---|---|---|---|
| AAPL | 6 | 66.7% | +1.74% | +1.18% | +10.67% | 0 | — | 3 | 33.3% | -0.16% | -0.52% |
| AMAT | 4 | 100.0% | +6.35% | +2.79% | +26.72% | 1 | +19.28% | 4 | 100.0% | +6.35% | +26.72% |
| AMD | 9 | 22.2% | -1.25% | -2.32% | -11.30% | 0 | — | 3 | 33.3% | -0.07% | -0.43% |
| ANET | 7 | 85.7% | +4.88% | +2.41% | +37.92% | 1 | +4.61% | 3 | 100.0% | +4.27% | +13.24% |
| APLD | 13 | 38.5% | +3.44% | -2.34% | +24.26% | 0 | — | 6 | 50.0% | +6.76% | +43.31% |
| ARM | 5 | 80.0% | +3.32% | +1.89% | +17.25% | 0 | — | 1 | 100.0% | +3.95% | +3.95% |
| ASML | 7 | 42.9% | -1.57% | -2.81% | -10.97% | 1 | -5.00% | 6 | 50.0% | -0.72% | -4.64% |
| AVGO | 4 | 25.0% | -0.34% | -0.53% | -1.38% | 1 | -1.25% | 2 | 0.0% | -0.89% | -1.77% |
| CAT | 7 | 57.1% | +3.47% | +0.22% | +26.01% | 1 | -1.02% | 6 | 50.0% | +2.89% | +17.83% |
| CDNS | 10 | 40.0% | -1.13% | -0.43% | -11.70% | 0 | — | 4 | 75.0% | -1.07% | -4.43% |
| CIFR | 11 | 45.5% | +1.01% | -4.00% | -3.66% | 0 | — | 8 | 50.0% | +4.37% | +24.45% |
| CLS | 8 | 12.5% | -2.38% | -3.09% | -19.03% | 1 | -9.33% | 8 | 12.5% | -2.38% | -19.03% |
| COHR | 12 | 50.0% | +0.55% | -0.28% | +4.24% | 4 | +4.99% | 12 | 50.0% | +0.55% | +4.24% |
| COP | 8 | 62.5% | +1.40% | +0.84% | +11.33% | 0 | — | 6 | 66.7% | +1.66% | +9.97% |
| CORZ | 6 | 50.0% | +1.90% | -1.40% | +9.24% | 1 | -9.43% | 3 | 33.3% | -4.08% | -11.99% |
| COST | 8 | 62.5% | +1.05% | +1.08% | +8.48% | 0 | — | 3 | 100.0% | +1.95% | +5.95% |
| CRDO | 5 | 40.0% | +5.40% | -0.86% | +23.71% | 0 | — | 1 | 0.0% | -11.62% | -11.62% |
| CRWV | 3 | 33.3% | +5.41% | -0.50% | +15.50% | 0 | — | 3 | 33.3% | +5.41% | +15.50% |
| CVX | 5 | 60.0% | +0.43% | +0.39% | +2.07% | 0 | — | 2 | 50.0% | +0.80% | +1.52% |
| EOG | 5 | 60.0% | +0.15% | +0.16% | +0.64% | 0 | — | 2 | 100.0% | +1.60% | +3.21% |
| ETN | 10 | 60.0% | +1.25% | +2.21% | +10.48% | 2 | -14.80% | 10 | 60.0% | +1.25% | +10.48% |
| GE | 7 | 28.6% | +2.27% | -1.22% | +13.81% | 2 | -3.32% | 7 | 28.6% | +2.27% | +13.81% |
| GOOGL | 11 | 27.3% | -2.09% | -2.83% | -20.95% | 1 | -4.96% | 10 | 30.0% | -1.79% | -16.75% |
| HD | 5 | 40.0% | +0.24% | -1.34% | +1.05% | 0 | — | 3 | 33.3% | -0.59% | -1.83% |
| IREN | 11 | 36.4% | +3.65% | -4.41% | +25.12% | 0 | — | 8 | 37.5% | +3.71% | +15.73% |
| JNJ | 6 | 50.0% | +0.08% | +0.17% | +0.42% | 0 | — | 4 | 25.0% | -0.41% | -1.66% |
| JPM | 4 | 50.0% | +1.59% | +1.60% | +6.32% | 0 | — | 2 | 50.0% | +1.58% | +3.09% |
| KLAC | 8 | 50.0% | +1.26% | +0.29% | +8.50% | 3 | -16.04% | 7 | 42.9% | -0.22% | -2.75% |
| KO | 9 | 44.4% | +0.34% | -1.07% | +2.84% | 0 | — | 9 | 44.4% | +0.34% | +2.84% |
| LIN | 10 | 50.0% | +0.08% | -0.19% | +0.66% | 3 | -3.63% | 7 | 28.6% | -0.93% | -6.41% |
| LLY | 8 | 62.5% | +0.23% | +1.80% | +0.72% | 1 | -3.22% | 8 | 62.5% | +0.23% | +0.72% |
| LRCX | 7 | 71.4% | +3.93% | +6.00% | +29.94% | 1 | +6.00% | 7 | 71.4% | +3.93% | +29.94% |
| META | 5 | 60.0% | +1.45% | +1.09% | +6.89% | 1 | +1.09% | 5 | 60.0% | +1.45% | +6.89% |
| MSFT | 6 | 33.3% | -1.09% | -1.67% | -6.60% | 0 | — | 1 | 0.0% | -1.08% | -1.08% |
| MU | 5 | 40.0% | +2.24% | -3.85% | +10.18% | 2 | +9.70% | 4 | 50.0% | +3.78% | +14.65% |
| NBIS | 5 | 40.0% | -4.04% | -4.16% | -19.45% | 0 | — | 3 | 33.3% | -3.75% | -11.36% |
| NEE | 8 | 12.5% | -1.01% | -0.99% | -7.80% | 2 | -2.77% | 8 | 12.5% | -1.01% | -7.80% |
| NVDA | 5 | 40.0% | +0.42% | -2.82% | +1.59% | 2 | -0.05% | 5 | 40.0% | +0.42% | +1.59% |
| ORCL | 6 | 16.7% | +3.22% | -1.48% | +16.95% | 3 | +21.64% | 6 | 16.7% | +3.22% | +16.95% |
| PG | 8 | 37.5% | -0.06% | -0.55% | -0.78% | 0 | — | 5 | 20.0% | +0.33% | +1.43% |
| PLTR | 9 | 55.6% | +0.83% | +0.34% | +6.94% | 0 | — | 2 | 100.0% | +0.79% | +1.59% |
| QQQ | 5 | 60.0% | +0.87% | +0.91% | +4.39% | 0 | — | 5 | 60.0% | +0.87% | +4.39% |
| SCHD | 9 | 22.2% | -0.18% | -0.54% | -1.65% | 0 | — | 9 | 22.2% | -0.18% | -1.65% |
| SLB | 9 | 55.6% | -0.03% | +0.31% | -0.55% | 1 | +4.83% | 8 | 62.5% | +0.19% | +1.20% |
| SNDK | 2 | 50.0% | -1.14% | -1.14% | -2.29% | 1 | -2.72% | 2 | 50.0% | -1.14% | -2.29% |
| SNPS | 7 | 57.1% | +0.59% | +1.52% | +3.02% | 0 | — | 3 | 33.3% | -0.82% | -3.44% |
| STX | 6 | 50.0% | +6.30% | +2.77% | +40.23% | 2 | +21.80% | 6 | 50.0% | +6.30% | +40.23% |
| TSM | 9 | 44.4% | +0.64% | -0.21% | +5.59% | 1 | -2.07% | 8 | 50.0% | +0.75% | +5.93% |
| UNH | 9 | 55.6% | +1.81% | +2.54% | +16.54% | 2 | +1.75% | 9 | 55.6% | +1.81% | +16.54% |
| WDC | 9 | 22.2% | -1.77% | -2.47% | -14.96% | 2 | -1.74% | 9 | 22.2% | -1.77% | -14.96% |
| WMT | 6 | 50.0% | +2.46% | +0.92% | +15.20% | 0 | — | 5 | 40.0% | +1.63% | +8.07% |
| WULF | 11 | 45.5% | +14.50% | -4.04% | +152.63% | 0 | — | 3 | 33.3% | +15.62% | +35.65% |
| XLE | 9 | 66.7% | +0.16% | +0.54% | +1.43% | 0 | — | 9 | 66.7% | +0.16% | +1.43% |
| XOM | 11 | 27.3% | -0.10% | -0.93% | -1.41% | 0 | — | 11 | 27.3% | -0.10% | -1.41% |

## Caveats

- **The registered base is the trendline+volume core, not the full live Buy condition.** The extra live gates (2 independent signals, weekly direction, QQQ regime, catalyst guard) were excluded in advance to keep the overlay comparison clean and the population large; a grade overlay could in principle interact with those gates differently. What this test settles is the claim as Ani posed it — grades on top of the strategy's technical buy/sell signals — on the signals' core.
- **Absolute V0 numbers are not comparable to #52's.** Different entries AND a different exit (the floor-pivot exit is a hair trigger by construction — 92% pivot-involved exits, 4.7-session mean hold). Only the within-test V0-vs-variant comparison is meaningful, as registered.
- **One universe, one window, in-sample rule forms.** The variant rules were fixed before running and failed on multiple legs simultaneously (V1 0/4, V2 1/4, with the descriptive grade-split inverted), so the negative does not rest on a borderline leg or a tuned threshold; but it is still one historical window, and ~54 tests into the programme the honest statement is "no evidence grades help technical entries, and direct evidence they hurt in the two natural forms", not a law of nature.
- **V3 remains untested, for a data reason, not a results reason** — recorded at registration. If a walk-forward daily risk series is ever built (a separate test), the risk-veto variant can be registered then.

## Bottom line for the live system

Three different questions have now been asked of the grades and answered with the same audit discipline: as the signal itself (#52/#53 — no), as a sizing input on the hybrid (#44 — no), and now as an overlay on technical entries (#54 — no, and inversely related at the entry point). The grades' one demonstrated competence remains what #46 measured: ranking names against each other at 20-session resets inside the sleeve construction. The technical signals stand or fall on their own — and on this evidence, adding the desk's opinion to a trendline break subtracts value in both directions: confirming with it keeps the late entries, vetoing with it deletes the early ones.

**NO live change.** A PASS would have been a proposal to Ani; a FAIL needs no decision.
