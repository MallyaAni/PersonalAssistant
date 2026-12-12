# Test #49 — Price-triggered completed grades, formulation 2: swing-structure exit (2026-11-10)

**Verdict: FAIL — four of the five pre-registered bar legs pass, including both return legs; the sub-period consistency leg fails (1 of 3 vs C5-V3). Nothing is adopted; no live surface changed.**

Formulation 2 of 2 for the price-triggered-exit idea. Per the pre-registration, this FAIL closes the price-triggered-exit line unless Ani directs a new formulation.

## What was run (as pre-registered — one change from #48)

- **Panel:** identical to #48 — #46's completed grading machinery via its byte-identical code path (grading-test panel prefix + DeepSeek tone layer, frozen #46 harvest corpus + repo sentiment analyst + `grade_stances_gen`), C5-V3 configuration, computed at **every session**, window 2022-10-03 → 2026-11-06 (1,029 sessions), 54 names, strictly point-in-time.
- **Portfolio:** blended 80% SPY / 20% sleeve, #48's sibling accounting unchanged. Entry at any session close when flat: highest-conviction A/A+ name that day. Exit at every close while held, whichever first: (a) daily grade drops below A (retained from #48); (b) **the one change** — close below the operative **confirmed swing low**: a session whose adjusted low is lower than the lows of the 2 sessions before and the 2 sessions after it, usable only 2 sessions after it prints (no lookahead). While a position is open the operative level is the highest confirmed swing low formed since entry (ratchets up only, never down); if none has formed since entry, the initial level is the most recent confirmed swing low available at entry. After an exit the sleeve parks in SPY that close; re-entry on any later session.
- **Costs:** price-only primary (Ani's convention); costed variant at 7.5 bps/side alongside.

Two boundary readings, fixed in the code before the run and disclosed here: a swing low printed **on** the entry session counts as "formed since entry" (usable from entry+2); a swing low printed the session **before** entry (confirming at entry+1) was neither available at entry nor formed since entry, so it never enters the level — the letter of the registration.

## Fidelity gate — PASS, exact

The daily panel sampled at the 52 reset dates reproduces #46's reset grades **54/54 names at every reset, for C5-V3 (required) and C5-EQ (bonus)** — zero mismatches. Control reproduction through the copied machinery: CTRL costed **+270.3%** / price-only **+271.0%** (closed trade list matches `trades_grading_H2.csv`, open position MU); reset C5-V3 price-only **+306.0%**; C5-EQ **+283.8%**. The panel is #46's system at daily cadence, exactly as in #48.

## Headline results (price-only unless stated)

| System | Overall | Sharpe | maxDD | G1 | G2 | G3 |
|---|---|---|---|---|---|---|
| **#49 swing exit (daily)** | **+318.0%** | 1.77 | −21.1% | +47.8% | +87.9% | +50.4% |
| #49 costed | +295.4% | 1.70 | −21.7% | +45.3% | +83.2% | +48.4% |
| C5-V3 reset-grid (the system #49 claims to improve) | +306.0% | 1.63 | −22.2% | +51.4% | +73.1% | +55.7% |
| Control — flat H3 (no sentiment) | +271.0% | 1.60 | −21.1% | +44.7% | +81.7% | +40.7% |
| #48 floor-pivot exit (formulation 1, for contrast) | +259.0% | 1.63 | −21.5% | +45.2% | +49.5% | +66.4% |
| SPY / QQQ benchmarks | +111.2% / +145.6% | 1.24 / 1.14 | −18.8% / −22.8% | +32.2 / +51.1 | +46.4 / +54.8 | +8.5 / +5.0 |

### The bar (fixed in advance, not lowered) — FAIL on one leg

| Leg | Requirement | Result |
|---|---|---|
| (i) | Beat reset C5-V3 +306.0% overall | **PASS** — +318.0% (+12.0pp) |
| (ii) | Beat CTRL +271.0% overall | **PASS** — +318.0% (+47.0pp) |
| (iii) | Beat C5-V3 in ≥ 2 of 3 sub-periods | **FAIL** — 1 of 3: G1 +47.8% vs +51.4% ✗ (−3.6pp); G2 +87.9% vs +73.1% ✓ (+14.8pp); G3 +50.4% vs +55.7% ✗ (−5.3pp) |
| (iv) | Sharpe ≥ SPY's 1.24 | **PASS** — 1.77 (best in family) |
| (v) | maxDD ≥ −35% absolute | **PASS** — −21.1% |

Transparency note: under #48's leg-(iii) formulation (sub-periods vs the SPY/QQQ benchmarks instead of vs C5-V3), #49 would pass — it beats both benchmarks overall and in 2 of 3 sub-periods (G2, G3). But #49's registration defines the consistency leg against C5-V3, the system it claims to improve, and the bar was not re-cut after the fact. Against that bar the verdict is FAIL.

## Mechanism — the wider trigger works as designed, and it is not enough

- **Turnover:** 94 entries / **94 round trips** (flat at window end), mean hold **9.9 sessions** — vs #48's 199 round trips at 4.2 sessions. In-market 935 of 1,029 window sessions, parked 94. The swing exit roughly halved the churn, as intended.
- **Exit mix:** **87 of 94 exits were swing exits (92.6%)**, 7 grade exits, 0 both. As in #48, the price trigger does nearly all the exiting and grade-drop exits are rare — the difference is purely the trigger's distance. A confirmed swing level was available for 95.8% of window name-sessions; no held position ever hit a missing-price mark (nan_marks = 0).
- **Cost of the remaining churn:** the costed variant gives back 22.6pp (+318.0% → +295.4%), vs #48's 39.9pp.
- **Win rate:** 45.7% of closed round trips (vs #48's 41.2%).
- **Where the +12.0pp over C5-V3 comes from:** almost entirely G2 (+87.9% vs +73.1%) — in the 2024–Oct 2025 trends the swing exit rode winners the calendar reset and #48's hair trigger both cut. The give-backs are G1 (−3.6pp) and G3 (−5.3pp): in the choppier regimes the wider stop donates back more before it fires (see CRWV below), and in G3 #48's tight trigger (+66.4%) actually beat both. One regime's medicine remains the other's poison — the same asymmetry #48 showed, with the signs on G2/G3 flipped.

## CRWV case study — Ani's evidence standard, trade by trade

**The reset system's record** (computed from the panel; reproduces the pre-registered figures to the cent). CRWV graded A at 3 resets under C5-V3 — 2026-05-06, 2026-06-04 (one streak), 2026-09-29. As per-name signals (Buy at the first A reset, Sell at the first sub-A reset), both episodes lost heavily because the exit waited for the calendar:

| Signal | Entry | Exit (next sub-A reset) | Return | Worst in-trade DD |
|---|---|---|---|---|
| Streak 1 | 2026-05-06 @ $137.98 | 2026-07-06 @ $86.46 | **−37.3%** | −40.8% |
| Streak 2 | 2026-09-29 @ $85.93 | 2026-10-27 @ $59.57 | **−30.7%** | −36.9% |

**Under daily grading with the #49 swing exit**, CRWV again has **44 A days in 7 episodes** (all Feb–Oct 2026; no A+ days). A shadow position entered at each episode's first close and exited by the registered rules (grade < A, or close below the operative confirmed swing low):

| Episode | Entry | Episode return (hold to last A close) | #49 shadow exit | Trigger | Return | Worst DD | #48 shadow return (contrast) |
|---|---|---|---|---|---|---|---|
| 2026-02-17 → 03-02 (10d) | $91.00 | −14.2% | 2026-02-27 @ $79.56 (level $88.53) | swing | −12.6% | −12.6% | −1.9% |
| 2026-04-14 → 04-27 (10d) | $117.20 | −4.4% | 2026-04-24 @ $110.14 (level $110.60) | swing | −6.0% | −6.0% | +0.2% |
| 2026-05-05 → 05-11 (5d) | $127.89 | −10.3% | 2026-05-12 @ $107.75 (level $103.05) | grade | −15.8% | −15.8% | +0.7% |
| 2026-06-04 → 06-09 (4d) | $108.03 | −8.9% | 2026-06-09 @ $98.45 (level $99.60) | swing | −8.9% | −8.9% | −7.1% |
| 2026-06-18 → 06-26 (6d) | $117.95 | −18.1% | 2026-06-29 @ $95.51 (level $91.02) | grade | −19.0% | −19.0% | −5.7% |
| 2026-08-14 → 08-20 (5d) | $105.26 | −14.7% | 2026-08-21 @ $87.85 (level $85.00) | grade | −16.5% | −16.5% | −11.5% |
| 2026-09-29 → 10-02 (4d) | $85.93 | +4.3% | 2026-10-05 @ $87.39 (level $84.50) | grade | +1.7% | 0.0% | +1.7% |

Reading it honestly, in both directions:

- **Versus the reset calendar, daily grading with the swing exit still fixes the catastrophic tail:** no shadow episode lost more than −19.0%, against the reset system's −37.3% and −30.7%. Ani's core observation — the A-then-collapse with no intervening sell signal — is again confirmed, and again mitigated by evaluating daily.
- **Versus #48's hair trigger, the swing exit was worse on CRWV in 6 of 7 episodes and identical in the seventh.** CRWV's collapses are fast: the close that breaks a confirmed swing low is often already far below it (episode 1: level $88.53, exit close $79.56), and in three episodes the price fell for days inside the noise band above the swing level until the *grade* exit fired at a worse price than #48's pivot exit had taken. The wider trigger's portfolio-level win came from riding G2 winners in other names, not from protecting CRWV. Anyone claiming the swing exit "fixes CRWV" would be generalising from the portfolio total against the name-level evidence — the opposite of the standard Ani set.
- **The price-triggered system itself still never held CRWV — 0 trades**, exactly as in #48: on every CRWV A day the one-name sleeve was holding another name or a different name carried higher conviction. The CRWV problem remains selection + exit latency; #49 addresses latency with a wider, slower band than #48, and the name-level trade-off between the two bands is now measured, not guessed.

## IREN — facts only

Under daily completed grading (C5-V3, current rules), IREN has **zero A or A+ days** in the 1,029-session window — the expected result, confirmed (reset grades: C ×51, B ×1). Removing the calendar and changing the exit does not resurrect the January 2026 A; it remains REC-configuration-only.

## Implementation notes (transparency)

- **Frozen tone corpus:** as in #48, the run filtered the live `tone_layer_deepseek/` to #46's frozen harvest accessions (one post-window record skipped and logged: CRWV accession 0001769628-26-000461, reaction_date 2026-11-11 — it post-dates the window and cannot affect any figure). Completeness gate passed: 929 scored records, exactly the with-text harvest.
- Swing lows are computed on the panel's adjusted basis (LOW_A/ADJ), the same basis #48 used for its pivot levels. 7,105 swing lows print inside the window across the universe.
- Protected artefacts verified byte-identical before and after the run (md5 over 1,772 files: H3 benchmark, #35 challenger, #45 Arm B / forward-tracking, `tone_layer/`). Nothing live was touched; the run is paper-only research.

## Bottom line

Formulation 2 is a real improvement on formulation 1 (+318.0% vs +259.0%; Sharpe 1.77 vs 1.63; churn halved) and it beats both headline return bars — but it does **not** beat the reset-based C5-V3 consistently: it wins one sub-period of three, and the pre-registered bar requires two. **FAIL.** The verdict is close, and the honest summary is that the swing exit's edge is regime-concentrated (G2 trends) rather than uniform. Under the registration's multiplicity term — formulation 2 of 2 — the price-triggered-exit line now closes unless Ani directs a new formulation. The reset-grid completed system (#46/#47) remains the best validated configuration, and the daily panel machinery built for #48/#49 remains available as the audit instrument Ani's evidence standard requires.

## Artefacts

- Script: `price-triggered-swing-exit-2026-11-10.py` (run log: `price_triggered_swing_exit_run.log`)
- Results: `price_triggered_swing_exit_results.json` (full evals, all 94 entry/exit record pairs, case-study data)
- Register: experiment-register.md row #49 + result appended under the #49 pre-registration.
