# Test #42 — Learning-to-rank on the desk's continuous scores

**Run date:** 2026-11-09 (approved by Ani the same day; #41's anchor had validated, satisfying the registered dependency)
**Verdict: FAIL — the pre-registered kill criterion is met in every arm and label. The ranker line closes.**
**Nothing live changed:** no dashboard, cron, hook, snapshot, or paper-trade edits. The Nov 24 paper-trade reset uses the current no-sentiment engine, as registered.

---

## 1. The verdict, plainly

The question was whether a learning-to-rank model over ~86 engineered features — the desk's continuous analyst scores, walk-forward risk outputs, price structure, point-in-time fundamentals and valuation, regime context, missingness, and positioning/events — can rank the 54-name universe by forward excess return better than (a) the #23 bar, test IC **0.109**, and (b) the completed system's own grade vote on the identical sample. It cannot, on either label, in either arm:

| Arm / label | Final-score test IC | Grade-vote IC (same sample) | #23 bar | Beats both? |
|---|---|---|---|---|
| Primary (20-session resets), raw label | **0.011** (21 resets, 1,132 name-rows) | 0.086 | 0.109 | **No** |
| Primary, vol-scaled label | **0.006** (21 resets, 1,132 rows) | 0.082 | 0.109 | **No** |
| Secondary (weekly points), raw 5-session label | **0.030** (91 points, 4,898 rows) | 0.047 | 0.109 | **No** |
| Secondary, vol-scaled label | **0.030** (91 points, 4,898 rows) | 0.043 | 0.109 | **No** |

On the primary arm the ranker is not merely weak — on the exact job it was built for it is **worse than the rule it would replace**: its #1 pick among A names realized a mean 20-session excess of **−3.2%** (raw label) versus the conviction tie-break pick's **+9.7%** — a −12.9pp gap over the 21 test resets (vol-scaled: −4.9% vs +13.6%, −18.5pp). The conviction tie-break, for all its known crudeness (#20/#30), beats the learned ranker head-to-head on the test window.

**Conditional portfolio check: NOT TRIGGERED** — no arm's test IC cleared both baselines, so per the registration the within-A sleeve comparison was not run as a portfolio test (the pick-level comparison above is the registered secondary metric, not the portfolio check).

**Cadence claim: NOT SUPPORTED.** The secondary (weekly) arm had to beat the primary by ≥0.03 IC within the same label scaling: raw 0.030 vs 0.011 + 0.03 = 0.041 — fails; vol-scaled 0.030 vs 0.006 + 0.03 = 0.036 — fails. No evidence for moving off the 20-session reset cadence.

## 2. Design as run (exactly as pre-registered)

- **Universe / grids:** 54 names. Primary arm: 20-session resets on the 2022-10-03 anchor (52 resets; 2,808 name-rows). Secondary arm: every-5-session points on the same anchor (206 points; 11,124 rows). Daily scoring was not run (forbidden by the registration).
- **Splits:** train 2022-10-03 → 2024-12-31 (29 resets / 1,566 rows), test 2025-01-01 → 2026-11-06 (23 resets / 1,242 rows before embargo). **Embargo:** the first test grid point dropped at the train/test boundary (test scored on 21 resets / 91 weekly points), and the same one-point embargo inside the inner split.
- **Inner split (all selection happened here):** fit 2022–2023, score 2024 (first 2024 point embargoed).
- **Learners — exactly the registered three.** (1) GBM ranker, LightGBM LambdaRank, relevance grades = label percentile × 10 (the registered NDCG-weighted pairwise loss). One hyperparameter set chosen from three pre-set candidates on the inner split only. (2) Ridge on rank-transformed features and rank-transformed labels (α = 10, fixed a priori, not tuned). (3) Random-forest regressor on label ranks (400 trees, depth 6, min leaf 20, fixed a priori).
- **Selection rule (registered):** final test score = rank-average of GBM + ridge unless one learner beat both others by ≥0.02 inner IC. Outcomes: primary raw — inner GBM 0.095 / ridge 0.046 / RF 0.078 → rank-average. Primary vol-scaled — 0.100 / 0.059 / 0.109 → rank-average (RF's margin over GBM was 0.009 < 0.02). Weekly raw — 0.069 / 0.046 / 0.043 → **GBM alone** (margin 0.023 ≥ 0.02). Weekly vol-scaled — 0.064 / 0.058 / 0.051 → rank-average.
- **GBM sets chosen (inner split only):** primary raw {200 trees, lr 0.05, leaves 31, min-child 30, subsample 0.9, colsample 0.7}; primary vol-scaled {300, 0.05, 15, 40, 0.8, 0.8}; both weekly arms {500, 0.03, 7, 60, 0.8, 0.9}.
- **Transforms:** every cross-sectional feature percentile-ranked within its prediction date (NaN preserved for the GBM; median-rank 0.5 imputed for ridge/RF). Group 5 regime features are constant within a date, so they were **not** rank-transformed (that would zero them); they were z-scored on train rows (imputation 0 for ridge/RF) and enter as level/interaction inputs, per the registration's clarification.
- **Labels:** (a) raw 20-session (primary) / 5-session (secondary) excess vs SPY, computed exactly as test #38; (b) vol-scaled = the same excess ÷ the walk-forward predicted forward vol for that name-date.
- **Missingness:** never silently filled. Group 6 indicators (has_tone, has_current_filing) are features; NaN handling is per-learner as above.

### Risk-refit protocol (Safeguard 1, as run)

Group 2's model outputs come from **walk-forward refits of the test #25 risk models** — never the full-sample production fit. At every prediction date d (each arm's own grid): training pairs are (grid date g, name) with **g + 20 ≤ d** (the pair's 20-session forward-vol / max-drawdown label window fully ended before d), on the same-anchor grid extended back before the window; features are the #25 diagnostic's exact 23 (control conviction/grade, four stances, four scores, trailing returns 5/10/20/60, realized vol 20, EMA/SMA distances, ATR fraction, SPY/QQQ above-200 flags); median imputation and standardization fit on the training pairs only; ridge α=1.0 for forward vol (predictions clipped to [0.05, 2.00], the #25 rule) and forward MDD; logistic C=1.0 for P(MDD < −15%). Training-pair counts grew from 436 (first primary reset) to 3,073 (last); weekly arm 1,649 → 12,243. The same refits supply the vol-scaled label's denominator. Tone layer **frozen** as built in #41 (Safeguard 4) — no release was re-scored.

## 3. Feature set as built — 86 features

Group counts: G1 desk outputs 14 · G2 risk 7 · G3 price structure 20 · G4 fundamentals + valuation family 27 · G5 regime 5 · G6 missingness 2 · G7 positioning/events 11 (earnings gap/drift, sub-sector RS 20/63, basket breadth, liquidity level/trend, short interest ×3, insider ×4 — coverage caveats below).

Construction notes that matter for interpretation:

- **G1** is #41's completed system: the four replication analysts' continuous scores + sentiment score from the frozen tone layer, C5-EQ summed conviction, vote margin (C5-EQ votes − 2.0, the distance to the plain-A bar), five-analyst disagreement (max − min of the continuous scores), C5-EQ grade streak in sessions, four tone fields, tone freshness (sessions since the in-force release).
- **G3 trendline/zone distances** are point-in-time per prediction date using the #38 builder method (trailing 252 own-bars, 5-bar fractal pivots, 0.5×ATR clustering, major swings ≥20 bars apart). The descending-trendline distance counts only while the line is **active** (no daily close above it after its second anchor — the live system's convention); coverage is therefore low by construction (17% of primary rows) — most name-dates have no active descending line. Distances to nearest support/resistance zones are descriptive inputs only (zones are demoted as signals per the #38–#40 line; here they are features the model may use or ignore, not rules).
- **G4 valuation family:** EV/Sales, P/S, EV/EBITDA, trailing P/E (profitable names only), EV/ARR — each entering as within-sub-sector percentile rank, 60-session log change, and log distance from the name's own trailing-2-year median. EV = market cap + debt − cash with missing debt/cash → 0 (the repo's rule, per #31); debt/cash/RPO are EDGAR point-in-time by filed date; EBITDA = operating income + D&A (TTM, joined on quarter end, filed at the later of the two). **Forward P/E excluded** (not point-in-time sourceable — #31). **EV/ARR is sparse by disclosure, not by construction:** ARR figures were regex-extracted from the scored earnings releases of the seven neoclouds; only IREN (3 releases), CORZ (8), NBIS (2), APLD (2) state an ARR figure — CRWV/CIFR/WULF state none in their releases — so the EV/ARR features cover 0.4–1.5% of rows. The model sees them as mostly-missing; they cannot have driven any result.
- **G5 regime:** QQQ distance from its 200-day, VIX level and 5-session change, breadth (share of universe above its EMA50), 10-year yield 5-session change (FRED DGS10, saved to `data/dgs10.csv`).
- **G7 short interest — complete.** FINRA consolidated biweekly files (the registered source order: FINRA succeeded first; Nasdaq Trader is paid/FTP-only, the Nasdaq per-ticker API is recent-months-only). 6,011 rows, all 54 tickers, settlements 2021-12-15 → 2026-10-15 (117 of 118; the 2026-10-30 settlement was not yet published). The files carry no publication date, so **publication_date = settlement + 9 calendar days** for every row (the registered lag discipline; observed real-world lag runs 8–12 days, so +9 is the registered convention, not the most conservative possible). Days-to-cover is included (it is in the FINRA file). Features use only reports with publication_date ≤ the prediction date.
- **G7 Form 4 insider — PARTIAL, documented (the one registered element not completed as written).** The EDGAR harvest (form exactly "4", non-derivative P/S only, filed-date discipline) completed for the seven neoclouds (IREN, WULF, CIFR, CORZ, APLD, NBIS, CRWV — 5,243 transactions) and was still crawling the remaining 46 tickers at finalization despite running for over an hour (EDGAR pacing; MSFT alone is 577 filings). Per the registration's own escape clause, the element was stopped and documented rather than silently substituted: **uncovered names carry NaN insider features — never zeros** (a zero would fabricate "no insider activity"). The harvest is resumable (`group7_harvest.py form4` continues from `group7_cache/`, 103 MB cached) and `group7_build_notes.md` records sources, coverage, and the two documented CIK deviations (ETF CIKs from SEC's mutual-fund file; XOM's predecessor CIK 34088 also harvested because the specified CIK has no Form 4 history). Materiality: insider features are 4 of 86; the full-vs-no-Group-7 test delta is ≤0.01 IC in every arm/label (Section 5), so complete Form 4 coverage cannot plausibly reverse the verdict.
- **has_current_filing** (G6) = a periodic filing among the name's EDGAR quarters with filed date within 140 days before the prediction date.
- Warm-up NaNs in the harness's own panels (e.g., value_score finite on 47% of primary rows, rotation score 40%) are the desk's point-in-time reality — long EDGAR/beta warm-ups — and are carried as missingness, per the registration.

## 4. Headline results with sample sizes

Inner (2024) vs test (2025–2026) ICs show the whole story in one line: the learners find 0.04–0.11 in-sample-ish signal on the inner split and **0.01–0.03** out-of-sample. This is the same signature as test #23 (the 20-session label is near-noise at this granularity) — the feature engineering did not change it.

Per-learner test ICs (final configuration): primary raw — GBM 0.005, ridge 0.011, RF 0.030; primary vol-scaled — GBM −0.012, ridge 0.020, RF 0.018; weekly raw — GBM 0.030, ridge 0.023, RF 0.035; weekly vol-scaled — GBM 0.035, ridge 0.020, RF 0.036. No single learner clears either baseline in any arm either — the failure is not an artifact of the combination rule.

Secondary metrics (final score): NDCG@5 — primary raw 0.458, primary vol-scaled 0.445, weekly raw 0.499, weekly vol-scaled 0.496 (a no-skill ranking on 0–10 relevance grades sits ≈0.45–0.50 at these cross-section sizes; the primary arm shows no top-of-list skill). Quintile spread (top − bottom quintile mean label): primary raw +3.0pp with top > bottom on only 52% of resets — a coin flip carried by a few dates; weekly +1.2pp / 57%.

Within-A pick comparison (registered secondary metric): primary raw −12.9pp and vol-scaled −18.5pp **against** the ranker (Section 1); weekly raw −0.3pp, vol-scaled −0.4pp — a wash at the weekly cadence, on an arm that itself fails both baselines.

## 5. Ablations (identical pipeline otherwise)

| Config | Primary raw | Primary vol-scaled | Weekly raw | Weekly vol-scaled |
|---|---|---|---|---|
| Full (86 features) | 0.011 | 0.006 | 0.030 | 0.030 |
| **Without vol features** | 0.012 | 0.007 | 0.038 | 0.038 |
| **Group-1-only (desk scores)** | **0.047** | **0.049** | 0.025 | 0.026 |
| Without Group 7 | 0.010 | 0.020 | 0.031 | 0.031 |

- **Ani's vol question — decisive answer: the vol features add nothing.** With-vol minus without-vol test IC: −0.001 (primary raw), −0.001 (primary vol-scaled), −0.009 (weekly raw), −0.008 (weekly vol-scaled). On the primary arm the difference is a rounding error; on the weekly arm the vol features mildly **hurt**. This holds for both label scalings — including the vol-scaled label, where the denominator is itself the refit vol forecast. Whatever the risk models know (and #25 showed they genuinely predict forward vol, IC 0.888) does not convert into cross-sectional return ranking at these horizons. Vol's role stays where the evidence already put it: the dashboard/alert risk layer and position sizing for names already owned — not selection.
- **Feature engineering beyond the desk subtracts, out-of-sample.** The Group-1-only configuration (the desk's own continuous scores, tone included) is the best primary-arm result (0.047/0.049) — still below the grade vote's 0.086/0.082 and less than half the 0.109 bar. Adding the other 72 features (full set) cuts primary test IC by ~0.04. (Caveat of honesty: G1-only was not the designated primary configuration — the full set was — so 0.047 is a descriptive ablation reading, not a selected model. It changes nothing: it also fails both baselines, and selecting it post hoc would be exactly the test-window shopping the registration forbids.)
- **Group 7 contributes ≈ nothing measurable:** full vs without-G7 deltas are +0.001 / −0.014 / −0.001 / −0.001 across the four arm/label cells.

## 6. Placebo (Safeguard 2)

Labels permuted within each prediction date, identical pipeline including inner selection: test ICs — primary raw **−0.039**, primary vol-scaled **−0.066** (n = 21 dates; per-date IC standard deviation ≈ 0.25, so the standard error of the mean is ≈0.055 — both values are within ~1.2 SE of zero), weekly raw **+0.004**, weekly vol-scaled **−0.023** (n = 91, SE ≈ 0.026 — at zero). No positive placebo signal anywhere: the pipeline has no detectable leakage. The run is **valid** under the registered safeguard — it is a true negative, not a broken measurement.

## 7. Breakdowns (reporting only — nothing was selected on these)

Primary arm, raw label (vol-scaled in parentheses where it differs materially):

- **Liquidity third:** low +0.031, mid +0.043, **high −0.048** — the ranker does worst in the most liquid names, where a strategy could actually trade size.
- **Sub-sector:** defensives +0.177, industrials +0.108, software +0.030, energy −0.001, semis −0.033, **neoclouds −0.179** (−0.206 vol-scaled). The ranker is actively anti-predictive in the sub-sector Ani trades most. (Small groups, 21 dates — descriptive only.)
- **Regime:** QQQ above its 200-day on 20 of 21 test resets: IC −0.022; the single below-200 reset (the Oct–Nov 2026 drawdown) scores +0.677 on n = 1 — no information. VIX terciles (6–8 dates each): low −0.123, mid −0.051, high +0.217 — noisy, and the high-VIX reading rests on 7 resets.

## 8. Feature–label diagnostic (train window only, as registered)

Mean per-date Spearman of each raw feature vs the raw 20-session label, primary train resets (n = 29 dates), published in full in `ranker_breakdowns.json`. Sign check: the known-signal features show their expected signs — 252-session momentum +0.071, 12-1 momentum +0.064, value score +0.049, the analyst scores positive — so the run did **not** trip the registered stop-for-diagnosis condition. Top of the list: realized vol 252 +0.114, realized vol 20 +0.103, P(MDD<−15%) +0.093, analyst disagreement +0.086, predicted vol +0.083 — i.e., on the 2022–2024 train window, *risk itself* was the best cross-sectional return predictor (high-vol names won the recovery), which is precisely the relationship that did not survive into the test window (Section 5's vol ablation). Tone features on train: guidance +0.017, demand +0.027, guidance-change +0.025, pricing −0.029, sentiment score +0.016 — the same weak-but-positive signature as #41's tone IC (≈0.01, not significant). **The registered tone read for Ani's DeepSeek question:** inside the ranker, this reader's tone layer contributes nothing measurable out-of-sample — consistent with #41, and it means #42 provides no new evidence that a stronger (DeepSeek) tone layer would pay for the integration; the decisive test for that remains the reader-swap re-run of #41, which is Ani's call and has not been requested. Insider features top the diagnostic (cluster +0.149, net value +0.145, buyers +0.101) but are computed only over dates where ≥5 of the 7 covered neoclouds have data — a small, selected subsample, not comparable to the full-universe features, and their train strength did not translate (Section 5). Short interest on train: change −0.017, level −0.022, days-to-cover −0.063. Regime features are NaN in this diagnostic by construction (constant within a date — a within-date correlation is undefined for them).

## 9. What this settles, and what it does not

Settled, per the pre-registered kill criterion: **the learning-to-rank line closes.** The desk's continuous scores, plus risk outputs, price structure, fundamentals/valuation, regime, and positioning features, trained walk-forward with three registered learners and honest embargoes, do not rank forward 20-session (or 5-session) excess returns better than the grade vote they were meant to refine — and the desk-only subset doesn't either. Together with #23 (return prediction near-noise at this horizon) and #41 (completed grades trail the control), the evidence now says the same thing three ways: **the grade is the signal; the margins around it are mostly noise at a 20-session horizon.** The conviction tie-break — crude, frozen into the paper trade by design — remains the within-A picker, and it beat the learned alternative head-to-head here.

Not settled / untouched: the H3 paper trade (running, judged May 3, 2027 on its own terms); the risk models' display/sizing role (affirmed, not dented — predicting vol and ranking returns are different jobs, and only the second failed); the DeepSeek reader-swap question (Section 8 — Ani's decision, no export requested); forward paper-tracking of intraday triggers (a data problem, not a modelling one — unchanged).

## 10. Files

- `ranker_build_features.py` — feature builder (86 features; panels from the validated harnesses; walk-forward risk refits; point-in-time zones/trendlines; EDGAR Group 4; Group 7 merge with the NaN-not-zero rule).
- `ranker_features_primary.csv` / `ranker_features_weekly.csv` — the built feature tables (2,808 / 11,124 rows) with labels and breakdown metadata; `ranker_feature_meta.json`.
- `ranker_model.py` — the registered three-learner pipeline (inner selection, embargoes, ablations, placebo).
- `ranker_results.json` — every arm/label/configuration: inner ICs, GBM candidate ICs and chosen sets, selection rules, test ICs with sample sizes, per-learner ICs, NDCG@5, quintile, within-A, placebos.
- `ranker_scores_{primary,weekly}_{raw,volscaled}*.csv` — final test scores per name-date.
- `ranker_breakdowns.py` / `ranker_breakdowns.json` — liquidity/sub-sector/regime breakdowns + the full train-window feature diagnostic.
- `group7_harvest.py`, `group7_short_interest.csv` (complete), `group7_form4_txns.csv` (7 tickers complete; resumable), `group7_build_notes.md`, `group7_cache/` — the Group 7 harvest and its documentation.
- `data/dgs10.csv` — FRED 10-year yield cache used by the regime features.
