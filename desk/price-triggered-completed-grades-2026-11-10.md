# Test #48 — Price-triggered completed grades (2026-11-10)

**Verdict: FAIL — all three legs of the pre-registered bar fail. Nothing is adopted; no live surface changed.**

Ani's directive (voice call, 2026-11-10): *"I want to get rid of the 20 session rule and try to build something based on price."* Her motivating example — CRWV improved to A, then fell with no sell signal until the next 20-session reset — is **confirmed exactly** by this test (case study below). The cure she asked us to build was run as registered, and at portfolio level it is worse than both systems it had to beat.

## What was run (as pre-registered)

- **Panel:** #46's completed grading machinery via its byte-identical code path (grading-test panel prefix + DeepSeek tone layer + repo sentiment analyst + `grade_stances_gen`), C5-V3 configuration (weights f1/t1/s1/v3/r0.5, veto on incl. sentiment), computed at **every session**, window 2022-10-03 → 2026-11-06 (1,029 sessions), 54 names, strictly point-in-time.
- **Portfolio:** blended 80% SPY / 20% sleeve, sibling accounting copied verbatim (sleeve parks in SPY when flat). Entry at any session close when flat: highest-conviction A/A+ name that day. Exit at every close while held, whichever first: (a) daily grade drops below A; (b) close below the defined support — classic floor pivots from the prior session's adjusted H/L/C (zones/trendlines machinery formulas), the defined support being the nearest of {S1, S2} strictly below the prior close. After an exit the sleeve parks in SPY that close; re-entry on any later session, no other cooldown.
- **Costs:** price-only primary (Ani's convention); costed variant at 7.5 bps/side with `run_grade`'s exact transition convention.

## Fidelity gate — PASS, exact

The daily panel sampled at the 52 reset dates reproduces #46's reset grades **54/54 names at every reset, for C5-V3 (required) and C5-EQ (bonus)**. Hard-stop controls reproduce through the copied machinery: CTRL costed +270.3% / price-only +271.0%; C5-V3 price-only +306.0%; C5-EQ +283.8%. The daily panel below is therefore #46's system at daily cadence, not an approximation of it.

## Headline results (price-only unless stated)

| System | Overall | Sharpe | maxDD | G1 | G2 | G3 |
|---|---|---|---|---|---|---|
| **#48 price-triggered (daily)** | **+259.0%** | 1.63 | −21.5% | +45.2% | +49.5% | +66.4% |
| #48 costed | +219.1% | 1.49 | −22.6% | +40.5% | +41.3% | +61.9% |
| Control — flat H3 (no sentiment) | +271.0% | 1.60 | −21.1% | +44.7% | +81.7% | +40.7% |
| C5-V3 reset-grid (the system #48 claims to improve) | +306.0% | 1.63 | −22.2% | +51.4% | +73.1% | +55.7% |
| SPY / QQQ benchmarks | +111.2% / +145.6% | 1.24 / 1.14 | −18.8% / −22.8% | +32.2 / +51.1 | +46.4 / +54.8 | +8.5 / +5.0 |

### The bar (fixed in advance) — FAIL on every leg

| Leg | Requirement | Result |
|---|---|---|
| (i) | Beat flat-H3 price-only control +271.0% | **FAIL** — +259.0% (short 12.0pp) |
| (ii) | Beat reset-grid C5-V3 +306.0% | **FAIL** — +259.0% (short 47.0pp) |
| (iii) | Amended gate | **FAIL** — beats SPY and QQQ overall ✓, Sharpe 1.63 ≥ 1.24 ✓, maxDD −21.5% ≥ −35% ✓, but sub-period consistency **1 of 3** (G1 +45.2% loses to QQQ +51.1%; G2 +49.5% loses to QQQ +54.8%; only G3 won) |

## Why it lost — the exit is a hair trigger

- **Turnover:** 200 entries / 199 round trips (open at window end: MU), mean hold **4.2 sessions**, vs the reset sleeve's 7 entries over the whole window. In days: 829 in-market, 199 parked.
- **Exit reasons:** **194 of 199 exits were support exits**; 4 were grade exits; 1 was both. The nearest floor-pivot support below the prior close is usually yesterday's S1, which for this universe sits inside a normal day's range — so an ordinary down day ejects the position, the sleeve re-enters the next A day, and the cycle repeats. Closed-trade win rate 41.2%.
- **Cost of the churn:** the costed variant gives back 39.9pp (+259.0% → +219.1%).
- **Where:** G2 is the give-back (+49.5% vs C5-V3's +73.1% and CTRL's +81.7%) — daily exits kept amputating positions that the reset system rode. G3 is the mirror image: #48's +66.4% is the best G3 of any system tested — in the recent chop, fast exits genuinely helped. One regime's medicine is the other's poison, and the registered bar prices both.

## CRWV case study — Ani's observation, confirmed exactly

**The reset system's record.** CRWV graded A at 3 resets under C5-V3 — 2026-05-06 @ $137.98, 2026-06-04 @ $108.03 (one streak), 2026-09-29 @ $85.93 — identically in the no-sentiment replication (same grades at all 52 resets). As per-name signals (Buy at the first A reset, Sell at the first sub-A reset), both lost heavily, because the exit waited for the calendar:

| Signal | Entry | Exit (next sub-A reset) | Return |
|---|---|---|---|
| Streak 1 | 2026-05-06 @ $137.98 | 2026-07-06 @ $86.46 | **−37.3%** |
| Streak 2 | 2026-09-29 @ $85.93 | 2026-10-27 @ $59.57 | **−30.7%** |

**Under daily grading**, CRWV has **44 A days in 7 episodes** (all Feb–Oct 2026; no A+ days). Six of the seven episodes fell close-to-close. A shadow position entered at each episode's first close and exited by the registered rules (grade < A, or close below the point-in-time floor-pivot support) would have been stopped out by the **support exit within 2–4 sessions in every episode**, improving the outcome in 6 of 7:

| Episode | Entry | Episode return (hold to last A close) | Shadow exit | Shadow return |
|---|---|---|---|---|
| 2026-02-17 → 03-02 (10d) | $91.00 | −14.2% | 2026-02-20 @ $89.25 (support $94.34) | −1.9% |
| 2026-04-14 → 04-27 (10d) | $117.20 | −4.4% | 2026-04-23 @ $117.42 (support $118.42) | +0.2% |
| 2026-05-05 → 05-11 (5d) | $127.89 | −10.3% | 2026-05-07 @ $128.84 (support $132.84) | +0.7% |
| 2026-06-04 → 06-09 (4d) | $108.03 | −8.9% | 2026-06-05 @ $100.39 (support $105.22) | −7.1% |
| 2026-06-18 → 06-26 (6d) | $117.95 | −18.1% | 2026-06-22 @ $111.29 (support $114.75) | −5.7% |
| 2026-08-14 → 08-20 (5d) | $105.26 | −14.7% | 2026-08-18 @ $93.17 (support $101.51) | −11.5% |
| 2026-09-29 → 10-02 (4d) | $85.93 | +4.3% | 2026-10-05 @ $87.39 (grade+support) | +1.7% |

**But the price-triggered system itself never held CRWV — 0 trades.** On every CRWV A day, the one-name sleeve was either already holding another name or a different name carried higher conviction. So the CRWV failure has two distinct parts, and daily evaluation only addresses one: (1) exit latency — real, and the shadow audit shows the price exit fixes it name-by-name; (2) selection — the sleeve never picks CRWV at all, under either cadence. At portfolio level, part (1)'s cure cost more elsewhere than it saved (see the exit-reason counts above).

## IREN — facts only

Under daily completed grading (C5-V3, current rules), IREN has **zero A or A+ days** in the 1,029-session window (reset grades: B/C only). Removing the 20-session calendar does **not** resurrect the January 2026 A. That A remains an artefact of the REC configuration (no value analyst, no veto); with the full five analysts live, the binding constraint on IREN was never the sampling grid — exactly the conclusion #34's diagnostic pointed to once the sentiment analyst exists.

## Implementation notes (transparency)

- **Frozen tone corpus:** the live `tone_layer_deepseek/` has grown since #46 via the adoption pickup (#47) — it now contains one record outside #46's harvest: CRWV accession 0001769628-26-000461, reaction_date 2026-11-11 (CRWV's earnings, scored live). The run filtered the layer to #46's frozen harvest accessions (logged in the run log and in the results JSON). Tone features are point-in-time by reaction date and the window ends 2026-11-06, so the skipped record cannot affect any figure; without the filter the completeness gate (correctly) refused a non-#46 corpus.
- A defined support existed for 95.9% of window name-sessions; no held position ever hit a missing-price mark (nan_marks = 0).
- Support levels were computed on the panel's adjusted basis (HIGH_A/LOW_A/ADJ) with the zones machinery's classic formulas — the same convention the machinery itself uses for its levels.

## Bottom line

Daily-completed grading with price exits is **not** an improvement on the reset-grid completed system: +259.0% vs +306.0%, and it also fails to beat the no-sentiment control. The test does settle two things Ani asked about: her CRWV observation is exactly right (the reset exit sat through −37% and −31% falls), and IREN's missing A was never about the calendar. The diagnostic asymmetry is worth noting for any future registration: grade-driven exits fired only 5 times in 1,029 sessions — the damage came from the pivot-support exit's tightness, not from daily grading itself. Any narrower variant (daily grades with grade-only exits, or a structurally wider support) is a new hypothesis requiring its own pre-registration; none was run here.

## Artefacts

- Script: `price-triggered-completed-grades-2026-11-10.py` (run log: `price_triggered_completed_run.log`)
- Results: `price_triggered_completed_results.json` (full evals, all 200 entry/exit records, case-study data)
- Register: experiment-register.md row #48; pre-registration section precedes this run.
