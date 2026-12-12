# Test #59 — ML likelihood model on Desk grades + price structure (2026-11-11)

**Caveat first, as registered:** the Desk grade history used here is the desk's "Recalculated grade" point-in-time replay under its current rules (history vintage asof 2026-11-04), **not** grades as published at the time. Everything below is therefore evidence about the *design* on recalculated inputs — one notch below true out-of-sample. A PASS makes this model a candidate ranking layer for the #56 forward test; it does not make it a trade caller, and the forward leg remains the confirmatory one.

**Verdict: PASS** — all three pre-registered bars met on the verdict fold (test n = 79 ≥ 60, so the low-power rule does not apply). Detail and the important honesty checks are below — including the descriptive extra, which does *not* flatter the model.

## The question and the setup

Ani's formulation, with the input correction she insisted on: the failed return-prediction models (#23/#29/#42/#43) were fed Buddy's *local* grades. This test feeds the model the **Desk's grades** plus price structure, on **gate-open setups only**, and asks a likelihood question instead of a return question: *within the next 20 sessions, does price reach the next resistance zone before it closes below the nearest support zone?*

- **Population:** first session of each Desk A/A+ streak per name, 32-name overlap universe, 2022-10-03 → 2026-11-04, local prices (`data/prices`, split-adjusted Close; zones/trendline/label all on this one basis; `close_adj` used only for the descriptive extra's returns, exactly as #57).
- **Label:** SUCCESS if a session's High first touches the resistance band's near edge; FAILURE if a session's Close first prints below the support band's low edge; zones from the point-in-time `build_zones_v2` construction (#39/#40/#57-D), recomputed as of each setup close from trailing data only.
- **Features (fixed list, all trailing-only):** grade A vs A+, Desk votes, distance to the descending trendline (%), distance to resistance (%), distance to support (%), reward-to-risk ratio of those distances, position within the trailing 52-week range, trend state (20-session range ÷ ATR14), 5- and 20-session returns, 20-session realised volatility, volume ratio.
- **Models:** random forest (500 trees, sklearn defaults otherwise, no tuning) + logistic regression comparator. Expanding-window walk-forward, yearly folds; imputation/scaling fit on each train fold only. Verdict read on the final fold only.

## Population counts (every stage)

| Stage | Count |
|---|---|
| Desk A/A+ streaks in window (recomputed; cross-checked **exact** vs #57's `gate_streaks.csv`) | 172 |
| No price bar on the setup date | 0 |
| Insufficient trailing history (< 60 bars) | 3 |
| Zones computable, but no bracketing support/resistance pair | 0 |
| Label window runs past 2026-11-04 (censored, registered) | 3 |
| Neither barrier touched within 20 sessions (unresolved race) | 6 |
| **Labelled setups** | **160** |
| — of which same-day ambiguous (both barriers same session, scored FAILURE) | 2 |
| **Overall base success rate** | **72.5%** |

Three setups (CRDO, ETN, ORCL) are window-edge continuations — streaks already at A/A+ on 2022-09-30 whose first *in-window* session (2022-10-03) is the setup, per the #57 streak frame. They are in the fold-1 training set only.

**Read the 72.5% base rate correctly:** it is partly geometric, by the registered label's own construction — success needs only an intraday *touch* of the resistance band's near edge, while failure needs a *close* through the whole support band. Most gated setups win this race. That is exactly why the verdict bars are relative (AUC, and top-quintile lift *over* the base rate), not absolute.

## Walk-forward folds

### Fold 1 — train ≤ 2022-12-31 (n=13, base 61.5%), test 2023 (n=25, base 84.0%)
RF AUC **0.857** · LR AUC **0.881** · top-quintile lift +16.0pp
Quintile success rates (n=5 each): 0.600 / 0.600 / 1.000 / 1.000 / 1.000 — monotone.
*Stability read only: a 13-row training set proves nothing by itself.*

### Fold 2 — train ≤ 2023-12-31 (n=38, base 76.3%), test 2024 (n=43, base 74.4%)
RF AUC **0.707** · LR AUC **0.707** · top-quintile lift +25.6pp
Quintile success rates (n=9/9/9/8/8): 0.556 / 0.667 / 0.667 / 0.875 / 1.000 — monotone.

### Fold 3 — VERDICT fold — train ≤ 2024-12-31 (n=81, base 75.3%), test 2025-01-01 → 2026-11-04 (n=79, base 69.6%)

| Quintile (RF probability) | n | Success rate |
|---|---|---|
| Q1 (lowest) | 16 | 0.250 |
| Q2 | 16 | 0.562 |
| Q3 | 16 | 0.875 |
| Q4 | 16 | 0.875 |
| Q5 (highest) | 15 | 0.933 |

## Verdict vs the registered bars (fold 3)

| Bar | Required | Actual | |
|---|---|---|---|
| AUC | ≥ 0.60 | **0.803** | ✓ |
| Top-quintile success ≥ base + 10pp | ≥ 79.6% | **93.3%** (lift **+23.7pp**) | ✓ |
| Quintile monotonicity | non-decreasing (one ≤2pp inversion tolerated) | **zero inversions** | ✓ |
| Low-power rule | test n ≥ 60 | n = **79** | not triggered |

**PASS.** The logistic comparator's test AUC is **0.724** — the ranking signal is not a forest artifact; a linear model on the same features also separates winners from losers, just less well. All three folds point the same way, which is more stability than this programme's ML tests usually show.

**Top-5 forest features (fold 3):** reward-to-risk ratio (0.166), distance to support (0.137), volume ratio (0.104), distance to resistance (0.097), 20-session return (0.081). The model is mostly reading *zone geometry* — how much room to the target versus how much cushion to the floor — which is precisely the question it was asked. The Desk grade features themselves rank near the bottom (votes 0.042, A-vs-A+ 0.036): within an already-gated population, *where price sits* separates outcomes; *which flavour of A* barely does.

## Descriptive extra (not a verdict leg) — and the honesty check

#57-Arm-A-style price exits (enter at setup close on `close_adj`, exit on floor-pivot break or entry-trendline failure) on the verdict fold's 79 setups — all 79 closed:

| Group | n | Mean return | Median return |
|---|---|---|---|
| All setups | 79 | +1.03% | −0.70% |
| Top quintile (RF) | 15 | +0.97% | −1.22% |

**The model's ranking does not carry into trade returns.** It genuinely predicts the zone race — high-probability setups really do reach resistance before breaking support far more often — but under Arm-A-style exits, the top quintile makes no more money than the average setup. Predicting *which barrier is touched first* is not the same as predicting a profitable trade, and this test claims only the former. Any use of this model is as a ranking/context layer (its registered role in #56 forward), never as an entry trigger.

## Operationalisations and data problems (all disclosed, none silent)

- **Trendline distance is undefined for 62.5% of labelled setups.** The #54/#57 machinery finds an active-or-broken descending trendline only when the last two major swing highs descend; in the 2023–2026 uptrends most gated setups have none. The feature was computed exactly where defined (negative when price has already run through a broken line) and median-imputed (train-fold median) elsewhere; its importance is low (0.037). This is the one registered feature the available price structure often cannot supply — flagged, not substituted.
- **Same-day ambiguity (2 setups):** both barriers touched on one session; intraday order unknowable; scored FAILURE (conservative).
- **Unresolved races (6 setups)** — neither barrier touched in 20 sessions — are excluded from the labelled set, not scored as failures.
- **52-week position** uses the trailing min(252, available) sessions: the local price cache starts 2022-01-03, so Q4-2022 setups (fold-1 training only) use ≥ 60 sessions of available history. The feature is trailing-only throughout; no test-fold setup is affected (all have the full 252).
- **Zone bars:** zones for all 32 names are built from `data/prices` (the only cache covering the full universe) with the identical `build_zones_v2` construction #57-D ran on its 21-name cache; the construction chain never reads the Open column, so no bar field was fabricated.
- **Verification:** streak recomputation matched #57 exactly (172/172); labels for a random sample plus both ambiguous rows were recomputed with independent code and matched; fold-3 AUC and quintile table recompute exactly from the per-row probabilities stored in the dataset CSV; feature spot-checks (returns, volume ratio, zone distances) matched to 3 decimals.

## Files

- Script + dataset (one row per setup: features, label, fold, model probabilities) + results JSON: `files/ml-likelihood-desk/` (`ml-likelihood-desk-2026-11-11.py`, `ml_likelihood_dataset.csv`, `ml_likelihood_results.json`)
- Registration: experiment register, "Pre-registration — #59".
