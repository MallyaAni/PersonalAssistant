# Label-Predictability Diagnostic — 2026-11-08

**Question (Ani, 2026-11-08): "if your features or label is an unpredictable thing it wont work."**
Before any pre-trained model test (Kronos / TimesFM-3), establish whether the LABEL is
predictable at all from point-in-time features. Paper only — no trades.

**Files:** script `label-predictability-diagnostic-2026-11-08.py`,
results `label_predictability_results.json`, rows `label_predictability_rows.csv`,
run log `label-predictability-run.log` (all in this folder).

## Verdict — read this first

| Population | Label | Verdict by the pre-registered bar | What it actually means |
|---|---|---|---|
| All names | 20-session forward **excess** return vs SPY | **PASS** (feature legs) | Weak univariate signal exists (best test IC 0.109), but it does **not** combine into a usable model — the tune-trained model predicts the **wrong way** on test. For modelling purposes the return label is effectively unpredictable from these features. |
| All names | 20-session forward **raw** return | **PASS** (feature legs) | Same as excess (see §6 — the two ICs are identical by construction). |
| All names | 20-session forward **volatility** | **PASS — overwhelmingly** | Past vol predicts future vol: IC 0.89, t≈101. Risk is predictable. |
| All names | 20-session forward **max drawdown** | **PASS — overwhelmingly** | IC −0.72, t≈−23. Risk is predictable. |
| A-only | excess / raw return | **PASS** (pooled legs) | Pooled conviction IC 0.318 reproduces the conviction diagnostic's test Spearman — and that diagnostic already showed rank 2 beats rank 1. No picking signal within A. The tune-trained model predicts A-name excess **backwards** (Spearman −0.36). |
| A-only | vol / drawdown | **PASS — overwhelmingly** | Same risk story on the smaller set (vol IC 0.74, MDD −0.60). |

**Bottom line for Ani:** the return label passes the letter of the bar we set, but the bar
was low and the signal does not survive the step that matters — training a model on the
past and using it on the future. A model (pre-trained or from scratch) trained to predict
20-session forward excess return is fighting the label, not the model class. **A model's
job is RISK, not picking/sizing.** The pre-trained tests may still proceed (the verdict
is a PASS, not a FAIL), but they must beat the hand-feature ceiling measured here —
best test mean per-reset IC **0.109** — and Kronos's reported zero-shot RankIC (~0.048)
is **below** that ceiling already (§7).

## 1. Method (fixed in advance, no changes after seeing results)

- **Panels:** exactly the grading-system test's panels (H2 equal-weight, no-sentiment
  grading, 56-name universe, window 2022-10-03–2026-11-06, resets every 20 sessions on
  the 2022-10-03 anchor). Grades, conviction, analyst stances/scores recomputed from
  the same price/fundamental pipeline; sentiment absent, so no-sentiment and A+ can
  never fire (same as the grading test).
- **Labels** (each tested separately, measured from each reset close):
  (a) 20-session forward excess return vs SPY — the label every sizing/picking model
  so far has tried to predict; (b) 20-session forward raw return; (c) risk labels —
  20-session forward realised volatility and 20-session forward max drawdown.
- **Features (23, all point-in-time at the reset close, no look-ahead):** grade
  (ordinal), conviction, each analyst stance/score (fundamental, technical, value,
  rotation), 5/10/20/60-day trailing returns, 20-day realised vol, distance to
  9/21/50/200-day EMAs, distance to 200-day SMA, ATR/price, SPY/QQQ above/below
  200-day — including the 9 features from the ML sizing test. No features added
  after seeing results.
- **IC:** for each feature and label, mean per-reset Spearman IC on the **test period
  only** (2025-01-02–2026-11-06; ranks formed within each reset from data available
  at that reset), plus pooled Spearman and overall-window IC. Quintile spread:
  per reset, top-quintile minus bottom-quintile mean forward label, averaged across
  resets (discrete features use top-minus-bottom distinct value; binary use 1-minus-0).
- **Models ("simple-model ceiling"):** one ridge regression (return labels) and one
  logistic regression (sign of excess) on ALL 23 features, trained on tune only
  (forward window ends ≤ 2024-12-31), evaluated on test. The ML sizing test's
  9-feature logistic is reproduced as a validation, not re-tuned.
- **Verdict bar (fixed in advance):** the return label is "predictable enough to
  bother" ONLY if some feature (or the small all-feature model) achieves |IC| ≥ 0.05
  on the test period, or a top-minus-bottom quintile spread ≥ 3pp on the test period.
  Same bar for the risk labels, reported separately.
- **Evidence rule:** only the repo's grading logic (analyst votes, weights, veto,
  letters, conviction) is trusted. No other repo claim is used as evidence.

### Samples

2,637 (reset, name) pairs across 51 resets; test period 22 resets, 1,184 pairs.
A-only: 247 pairs overall, 98 on test. A sets average 4.45 names per reset on test
(max 7). Coverage notes: value_score finite only for AI/software names (n=599 on
test); fund_score n=931; rotation analyst defined for 14 of 22 test resets (n=460).

### Documented deviation — A-only estimators (design, not post-hoc)

Per-reset ICs and per-reset quintile spreads are **undefined for A-only**: A sets
average 4.45 names per reset, below the 8-name minimum for a rank correlation and
the 10-name minimum for quintiles. So the A-only bar uses the **pooled** test
Spearman IC and the **pooled** quintile spread, with the same thresholds
(|IC| ≥ 0.05, |spread| ≥ 3pp). The bar value is unchanged; only the estimator
adapts to the thin population. Pooled ICs confound cross-sectional and time-series
variation and are reported as such — they are weaker evidence than per-reset ICs,
and the report treats them that way (§5).

### Documented correction — model leg of the bar

The model leg uses the ridge's test-period Spearman between predicted and actual
return, and it must be **positive** (≥ +0.05) to count. A negative correlation
means the tune-trained model predicts the wrong way on test — evidence *against*
predictability, not for it; taking |·| would credit a reversed model. The feature
legs keep |·| (a single feature's sign is fixed by construction — you would use it
with its observed sign). This correction changes no verdict: every return verdict
is already decided by the feature legs, and every model leg is negative or
near-zero in any case (see §4).

## 2. Verdict table (by the pre-registered bar)

| Population | Label | Best feature | Best |IC| (test) | Best quintile spread (test) | Model leg | Verdict |
|---|---|---|---|---|---|---|
| All names | excess_20d | value_score | 0.109 (t=2.29) | atr_frac +8.43% | ridge pred Spearman −0.096 — FAIL | **PASS** (feature legs) |
| All names | raw_20d | value_score | 0.109 | atr_frac +8.43% | ridge pred Spearman −0.111 — FAIL | **PASS** (feature legs) |
| All names | fwd_vol_20d | atr_frac | 0.888 (t=101.42) | atr_frac +73.60% | n/a (ridge is return-only) | **PASS** |
| All names | fwd_mdd_20d | atr_frac | −0.717 (t=−23.34) | atr_frac −15.61% | n/a | **PASS** |
| A-only | excess_20d | conviction (pooled) | 0.318 | dist_ema9 +21.47% (pooled) | ridge on A-only −0.364 — FAIL | **PASS** (pooled legs) |
| A-only | raw_20d | ret_5d (pooled) | 0.324 | dist_ema9 +24.78% (pooled) | ridge on A-only −0.328 — FAIL | **PASS** (pooled legs) |
| A-only | fwd_vol_20d | atr_frac (pooled) | 0.738 | atr_frac +60.16% (pooled) | n/a | **PASS** |
| A-only | fwd_mdd_20d | atr_frac (pooled) | −0.596 | atr_frac −14.34% (pooled) | n/a | **PASS** |

## 3. Per-feature tables — test period (2025-01-02–2026-11-06), all names

IC = mean per-reset Spearman IC. t = mean IC / (std / √n_resets), 22 resets.
Q = per-reset top-minus-bottom quintile spread. n = test pairs with finite feature
and label.

### 3a. Excess return vs SPY (raw return identical — see §6)

| Feature | Mean IC | t | Pooled IC | Q spread | n |
|---|---:|---:|---:|---:|---:|
| value_score | +0.109 | +2.29 | +0.104 | +3.01% | 599 |
| rot_score | +0.096 | +1.32 | +0.007 | +5.03% | 460 |
| ret_60d | +0.094 | +1.33 | +0.078 | +6.01% | 1,178 |
| value_stance | +0.093 | +2.72 | +0.084 | +2.81% | 1,184 |
| dist_ema50 | +0.089 | +1.55 | +0.091 | +4.83% | 1,184 |
| conviction | +0.088 | +2.16 | +0.083 | +4.71% | 1,184 |
| vol20_ann | +0.087 | +0.92 | +0.065 | +7.56% | 1,182 |
| dist_ema21 | +0.082 | +1.57 | +0.101 | +4.16% | 1,184 |
| atr_frac | +0.080 | +0.85 | +0.053 | +8.43% | 1,184 |
| dist_ema9 | +0.079 | +1.31 | +0.100 | +5.20% | 1,184 |
| dist_ema200 | +0.064 | +1.08 | +0.058 | +5.35% | 1,184 |
| ret_5d | +0.060 | +1.07 | +0.071 | +4.79% | 1,184 |
| fund_score | +0.058 | +1.56 | +0.061 | +3.36% | 931 |
| dist_200d_sma | +0.055 | +0.92 | +0.056 | +4.24% | 1,157 |
| grade_ord | +0.048 | +1.28 | +0.047 | +0.83% | 1,184 |
| rot_stance | +0.043 | +1.00 | +0.026 | +1.25% | 1,184 |
| ret_10d | +0.042 | +0.61 | +0.043 | +1.94% | 1,183 |
| fund_stance | +0.035 | +1.18 | +0.041 | +1.99% | 1,184 |
| tech_score | +0.030 | +0.67 | +0.045 | +1.56% | 1,166 |
| tech_stance | +0.020 | +0.48 | +0.019 | +0.46% | 1,184 |
| ret_20d | +0.016 | +0.27 | +0.043 | +1.19% | 1,182 |
| spy_above_200 | n/a* | — | −0.085 | 0.00% | 1,184 |
| qqq_above_200 | n/a* | — | −0.085 | 0.00% | 1,184 |

\* Regime features are constant within every reset by construction (the whole
market is either above or below its 200-day at a given reset), so per-reset IC is
undefined. Pooled −0.085 is a time-series association, not a cross-sectional one.

Overall-window (2022–2026) mean ICs for the same label, top 5: vol20_ann +0.097,
atr_frac +0.083, value_score +0.075, value_stance +0.062, rot_score +0.054. The
univariate associations are roughly stable in magnitude across windows — the
instability is in their *joint* combination, not in each feature alone (§4).

### 3b. Forward realised volatility (fwd_vol_20d)

| Feature | Mean IC | t | Pooled IC | Q spread | n |
|---|---:|---:|---:|---:|---:|
| atr_frac | +0.888 | +101.42 | +0.827 | +73.60% | 1,184 |
| vol20_ann | +0.856 | +98.92 | +0.805 | +70.93% | 1,182 |
| fund_score | +0.335 | +14.37 | +0.302 | +17.53% | 931 |
| dist_ema200 | +0.304 | +3.84 | +0.296 | +27.57% | 1,184 |
| dist_200d_sma | +0.281 | +3.31 | +0.278 | +24.59% | 1,157 |
| rot_score | +0.264 | +3.89 | +0.300 | +16.27% | 460 |
| fund_stance | +0.254 | +10.94 | +0.226 | +13.66% | 1,184 |
| ret_60d | +0.175 | +1.76 | +0.156 | +14.76% | 1,178 |
| conviction | +0.153 | +4.85 | +0.142 | +12.53% | 1,184 |
| value_score | −0.151 | −3.77 | −0.145 | −15.11% | 599 |
| ret_10d | +0.140 | +1.32 | +0.134 | +11.87% | 1,183 |
| ret_5d | +0.134 | +1.53 | +0.167 | +10.60% | 1,184 |
| dist_ema9 | +0.131 | +1.42 | +0.126 | +8.79% | 1,184 |
| dist_ema50 | +0.131 | +1.30 | +0.097 | +9.74% | 1,184 |
| ret_20d | +0.123 | +1.36 | +0.050 | +9.11% | 1,182 |
| dist_ema21 | +0.122 | +1.26 | +0.090 | +9.21% | 1,184 |
| grade_ord | +0.094 | +2.47 | +0.088 | −8.05%† | 1,184 |
| value_stance | −0.075 | −4.29 | −0.077 | −10.91% | 1,184 |
| rot_stance | −0.070 | −2.84 | −0.049 | −0.71% | 1,184 |
| tech_score | +0.018 | +0.33 | +0.028 | +7.34% | 1,166 |
| tech_stance | +0.016 | +0.26 | +0.022 | −2.69% | 1,184 |
| spy_above_200 | n/a* | — | +0.032 | 0.00% | 1,184 |
| qqq_above_200 | n/a* | — | +0.032 | 0.00% | 1,184 |

† grade_ord's per-reset quintile spread is negative while its IC is positive:
grade is a 4-level discrete variable, so the "quintile" construction collapses
to top-minus-bottom distinct value and is not comparable to the continuous
features. Ignore it.

Overall-window mean ICs: atr_frac +0.855, vol20_ann +0.818 — the risk signal is
as strong on the whole window as on test. This is volatility clustering, and it
does not decay.

### 3c. Forward max drawdown (fwd_mdd_20d; more negative = deeper drawdown)

| Feature | Mean IC | t | Pooled IC | Q spread | n |
|---|---:|---:|---:|---:|---:|
| atr_frac | −0.717 | −23.34 | −0.635 | −15.61% | 1,184 |
| vol20_ann | −0.685 | −20.91 | −0.605 | −15.32% | 1,182 |
| dist_ema200 | −0.261 | −4.57 | −0.248 | −5.51% | 1,184 |
| dist_200d_sma | −0.251 | −4.13 | −0.246 | −4.99% | 1,157 |
| rot_score | −0.232 | −4.30 | −0.207 | −3.19% | 460 |
| fund_score | −0.214 | −8.25 | −0.196 | −3.42% | 931 |
| value_score | +0.206 | +3.90 | +0.164 | +4.50% | 599 |
| fund_stance | −0.166 | −6.94 | −0.149 | −2.73% | 1,184 |
| ret_60d | −0.130 | −1.72 | −0.087 | −2.00% | 1,178 |
| ret_5d | −0.126 | −1.64 | −0.108 | −1.61% | 1,184 |
| value_stance | +0.119 | +3.90 | +0.102 | +3.25% | 1,184 |
| dist_ema9 | −0.094 | −1.24 | −0.036 | −1.02% | 1,184 |
| ret_10d | −0.091 | −1.05 | −0.030 | −2.29% | 1,183 |
| dist_ema50 | −0.087 | −1.21 | −0.030 | −1.23% | 1,184 |
| ret_20d | −0.085 | −1.28 | −0.001 | −1.89% | 1,182 |
| conviction | −0.081 | −2.60 | −0.067 | −2.05% | 1,184 |
| dist_ema21 | −0.080 | −1.10 | −0.012 | −1.26% | 1,184 |
| rot_stance | +0.049 | +2.17 | +0.040 | +0.22% | 1,184 |
| grade_ord | −0.048 | −1.17 | −0.049 | +2.30%† | 1,184 |
| tech_score | −0.013 | −0.28 | +0.002 | −1.30% | 1,166 |
| tech_stance | −0.002 | −0.04 | −0.006 | +1.04% | 1,184 |
| spy_above_200 | n/a* | — | −0.181 | 0.00% | 1,184 |
| qqq_above_200 | n/a* | — | −0.181 | 0.00% | 1,184 |

Overall-window mean ICs: atr_frac −0.671, vol20_ann −0.630 — again stable across
windows. Read the sign as: high past vol / high ATR → deeper forward drawdown.

## 4. The simple-model ceiling — the number that decides the question

| Model | Trained on | Test result |
|---|---|---|
| Ridge, all 23 features → excess_20d | tune only (n=1,401) | Test R² **−0.173**; predicted-vs-actual Spearman **−0.096** (pred std 0.058 vs label std 0.164) |
| Ridge, all 23 features → raw_20d | tune only | Test R² **−0.180**; pred Spearman **−0.111** |
| Logistic, all 23 features → sign(excess) | tune only | Test AUC **0.478** (worse than a coin flip; test positive rate 54.1%) |
| Logistic, all 23 features → sign(excess), evaluated on **A-only** test pairs | tune only | Test AUC **0.441**; ridge pred Spearman on A-only **−0.364** (excess), **−0.328** (raw) |
| Logistic, 9 ML-test features → sign(excess), A-only (validation) | tune only | Test AUC **0.375** — reproduces the ML sizing test's 0.37 exactly |

A negative test R² means the model does worse than predicting the mean. A
negative predicted Spearman means the model systematically predicts the
**opposite** of what happens. This is the decisive result: the univariate ICs in
§3a look passable in isolation, but the moment you fit a model on the past and
apply it to the future, it bets the wrong way.

Why — sign flips between tune and test. The tune-fit logistic's largest
coefficients are the opposite sign to the features' test-period ICs:

| Feature | Tune-fit logistic coefficient | Test-period univariate IC |
|---|---:|---:|
| value_score | −0.343 | +0.109 |
| dist_ema9 | −0.645 | +0.079 |
| dist_ema50 | −0.618 | +0.089 |
| fund_score | −0.302 | +0.058 |
| value_stance | +0.327 | +0.093 (same sign — the exception) |

The features are correlated with each other, so the joint fit on tune locks in a
combination that reverses on test. This is the same failure the ML sizing test
found (AUC 0.37) and the same failure the sizing-rules and conviction tests found
from other angles: **the return label has weak, unstable univariate associations
and no stable joint structure.** A model cannot learn what is not stable.

## 5. A-only population (the decision that matters — picking within A)

Per-reset measures are undefined (mean 4.45 A names per reset). Pooled test
Spearman IC and pooled quintile spread, n=98 pairs, excess return:

| Feature | Pooled IC | Pooled Q spread |
|---|---:|---:|
| conviction | +0.318 | +13.96% |
| ret_5d | +0.318 | +20.36% |
| dist_200d_sma | +0.291 | +12.96% |
| dist_ema9 | +0.269 | +21.47% |
| dist_ema200 | +0.231 | +12.49% |
| dist_ema21 | +0.227 | +13.90% |
| dist_ema50 | +0.195 | +9.99% |
| ret_60d | +0.193 | +8.70% |
| tech_score | +0.154 | +10.72% |
| ret_20d | +0.135 | +12.92% |
| vol20_ann | +0.106 | +6.70% |
| value_score | +0.039 | +0.68% |
| grade_ord | n/a (constant within A) | 0.00% |

Two cautions that the pooled numbers do not show on their own:

1. **Conviction's 0.318 reproduces the conviction diagnostic's test Spearman
   (0.32, p=0.0014) — and that diagnostic already dissected it: rank 2 beats
   rank 1 on mean, median, and win rate in both windows.** The pooled correlation
   is a bottom-of-A effect (the weakest A names underperform), not a top-pick
   signal. It does not say "buy the highest-conviction A name" — that is exactly
   the claim the diagnostic refuted.
2. **Pooled quintile spreads on n=98 are outlier-driven.** The test window
   contains the MU (+269%) and SNDK (+207%) runs; a top-quintile mean over ~20
   pairs is dominated by one or two names. The +21% spreads are not a usable
   expectation.

A-only risk labels (pooled): forward vol — atr_frac +0.738, vol20_ann +0.704,
dist_ema200 +0.646; forward MDD — atr_frac −0.596, vol20_ann −0.559. The risk
story holds inside A as well.

## 6. Notes on the label construction

- **Excess and raw ICs are identical by construction.** Within a reset, the SPY
  return is a constant, so ranking names by excess vs raw gives the same ranks.
  The two labels differ only in level, not in cross-sectional information. The
  tables report excess; raw is the same numbers.
- **Quintile spreads are means, not medians.** They are sensitive to the few
  huge winners in the test window (MU, SNDK). A median-based spread would be
  smaller. The IC (rank-based) is the robust measure; the spread is reported
  because the verdict bar names it.
- **Multiple comparisons.** 23 features × 4 labels. On the return label, only
  three features have |t| ≥ 2 on test (value_stance +2.72, value_score +2.29,
  conviction +2.16); the rest of the top-10 ICs sit at t 0.85–1.57, consistent
  with chance under 23 simultaneous tests. The features that clear the bar are
  also correlated with each other (value_score / value_stance / conviction share
  the value analyst), so they are not independent evidence. The bar was set low
  on purpose (0.05) — passing it is a weak claim, and §4 shows it does not
  survive combination.

## 7. What this implies for the pre-trained tests (Kronos / TimesFM-3)

The verdict is a PASS by the pre-registered bar, so the pre-trained tests proceed
as planned — but the bar they must beat is the ceiling measured here, not 0.05:

- **Hand-feature ceiling (test period, per-reset IC):** best 0.109 (value_score),
  with a cluster at 0.08–0.11 (rot_score, ret_60d, value_stance, dist_ema50,
  conviction, vol20_ann, dist_ema21, atr_frac, dist_ema9). Pooled ceiling 0.104.
- **Kronos's reported zero-shot RankIC (~0.048) is below that ceiling.** On its
  headline number, Kronos does not beat what hand features already achieve —
  and hand features' signal does not even survive into a usable model (§4).
- **So the pre-trained test must measure two things, not one:**
  1. The model's own test-period per-reset IC (same methodology as here) — it
     must beat **0.109**, not 0.05, to add anything over hand features.
  2. **Stability:** a model whose predictions correlate 0.11 with forward
     returns but whose sign flips between tune and test is the same failure as
     §4. The test must check the model's predictions on tune vs test separately,
     and report the joint-model Spearman (predicted vs actual), not only a
     univariate RankIC.
- If Kronos/TimesFM-3 cannot beat the 0.109 ceiling with a stable sign, the
  pre-trained route adds nothing and is closed — the label, not the model class,
  is the constraint. If either beats it stably, the next question is still
  whether the edge is combinable into a position (the H3 edge is a coarse
  A-vs-B/C bucket effect, and no within-A ranking has survived three separate
  tests).

**No implementation from scratch before the pre-trained tests.** That was Ani's
instruction, and this diagnostic does not change it: the label check was the
precondition, and it is now done.

## 8. Reproducibility

- Script: `label-predictability-diagnostic-2026-11-08.py` (run with
  `python3 label-predictability-diagnostic-2026-11-08.py` from this folder;
  exit 0, ~60 s). Re-run reproduced the verdicts exactly after the two fixes
  in §9.
- Data: `label_predictability_rows.csv` (2,637 rows, all features and labels per
  (reset, name) pair), `label_predictability_results.json` (full IC tables,
  model metrics, verdicts), `label-predictability-run.log`.
- Fixes applied after the first run (both before finalising, both documented in
  the script): (1) A-only model metric no longer reuses the all-names ridge
  correlation — it is now evaluated on A-only test pairs (−0.364, was wrongly
  reported as the all-names −0.096); (2) A-only IC/quintile use the pooled
  construction with the documented reason (thin A sets). Neither fix changes any
  verdict — every verdict is decided by the feature legs, and the model legs are
  negative in all cases.
- Logged in the experiment register (#23) as: return label passes the bar on
  weak univariate signal but the joint model predicts the wrong way; risk label
  overwhelmingly predictable; model's job is risk, not picking/sizing.
- Verdict delivered to Ani: this report, via the parent agent. Paper only —
  no test here placed a trade.
