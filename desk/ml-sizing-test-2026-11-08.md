# ML Sizing Test — Logistic Regression for the H3 Grade System (2026-11-08)

**Verdict: FAIL. ML sizing does not earn adoption. Keep flat H3 (80/20, flat sizing) in the paper trade.**

- M1 (primary, tune-trained model): **+114.1% overall, Sharpe 1.36, maxDD −20.0% — FAIL** the old gate (misses QQQ +145.6% by 31.5pp) and **−71.7pp vs flat H3 (+185.9%)**. Test +41.9% beats both benchmarks on total but fails test consistency (Jan–Oct 2025 +17.5% vs QQQ +21.4%).
- M2 (alternate split, extended model from 2025-07-01): **identical portfolio to M1** (+114.1%) — both models sized the MU entry at the 0.25 floor, so the portfolios coincide. Alt sub-period 2025-07-01–2026-11-06 beats both benchmarks (+34.5% vs +20.7%/+20.7%) but that does not rescue the overall failure.
- **The model has no out-of-sample signal: test AUC 0.37, alternate-split AUC 0.43** — both below 0.5, i.e. worse than chance. In-sample AUC 0.63. This is the repo's ridge lesson repeating on our data: signal in-sample, nothing out of sample.
- The single most damning detail: the model gave the MU trade — the +269% trade that carries H3's pass — a predicted probability of **0.456**, sizing it at the **0.25 floor**, the smallest size of any entry except the first KLAC.

Paper only. No trades placed. Report + script:
`~/workspace/goals/daily-end-of-day-stock-analysis/files/ml-sizing-test-2026-11-08.md`
`~/workspace/goals/daily-end-of-day-stock-analysis/files/ml-sizing-test-2026-11-08.py`
Results JSON: `ml_sizing_results.json`. Trade logs: `trades_ml_M1.csv`, `trades_ml_M2.csv`. Run log: `ml-sizing-run.log`.

## Question

Ani approved "backtest sizing rules first, then ML". The sizing-rules test found no sizing rule beats flat H3. This test answers the ML half: does one small pre-registered ML model, used ONLY for sizing (selection stays the H2 grade system), beat flat H3 out of sample?

**Evidence rule (Ani, 2026-11-08):** trust ONLY the repo's grading logic. Nothing else the repo says is used as evidence. The repo's ridge lesson is used as a CAUTION only: fitted weights looked better in-sample and failed walk-forward — this test was designed not to repeat that mistake (one model, one transform, walk-forward, no tuning on test).

## Method (pre-registered, fixed before running)

- **Selection fixed:** H2 grade system — entry at A/A+ only, exit anything below A at resets, single position in the sleeve, tie-break highest conviction. No-sentiment replication. 56-name universe (54 tradeable), yfinance prices, EDGAR facts, window 2022-10-03–2026-11-06, $10k, 7.5 bps/side, reset every 20 sessions, park SPY when flat. Panels and engines reused verbatim by importing the sizing-rules script as a module — selection, costs and evaluation are byte-identical to the sizing test. S1 reproduction asserted on import (+185.9% / Sharpe 1.57 / maxDD −21.1%).
- **Target (ONE — classification, not regression):** y = 1 if the candidate A name's 20-session forward total return (Adj Close) minus SPY's 20-session forward total return is > 0, else 0. Regression was not tested and the better of the two was not kept: with ~130 tune samples and a 20-session return distribution dominated by a few huge winners, a regression target would be fitted to outliers; the sign of the excess return is the robust signal for a sizing decision, which is about sizing up vs sizing down, not forecasting magnitude.
- **Samples:** every (reset, name) with H2 grade A at the reset. Training samples are resets whose 20-session forward window ends on or before the training cutoff (strict: no label uses prices from the test period). Tune n = 145 (positive rate 57.2%); test n = 98 (61.2%); alt-train n = 164 (56.1%); alt-test n = 80 (62.5%).
- **Features (9, all point-in-time at the reset close):** conviction (C2 summed); value analyst percentile rank (NaN → 0.5); technical stance (−1/0/1); rotation stance (−1/0/1); 20-day annualised realised vol; distance to 200-day SMA ((close − SMA200)/SMA200, NaN → 0); SPY above/below its 200-day (1/0); QQQ above/below its 200-day (1/0); ATR14 / close.
- **Model (ONE):** sklearn LogisticRegression(C=1.0, solver='lbfgs', max_iter=1000), StandardScaler fitted on the training split only. No hyperparameter tuning, no tuning on the test period. Justification: ~130 tune samples and 9 features is a small-data problem; a linear model is the right complexity — it outputs a calibrated probability for the sizing map, its coefficients are interpretable, and it cannot memorise the training set the way a tree ensemble could. No deep learning, no DGX needed; the data is small.
- **Sizing map (fixed in advance):** f = clamp(0.25 + 1.5 × (p − 0.5), 0.25, 1.0), i.e. p = 0.5 → 0.25, p = 1.0 → 1.0, linear in between. f is set at ENTRY only; share count held until exit (mirror S3/S4). Remainder of the sleeve parked in SPY.
- **Walk-forward (primary, M1):** train on tune 2022-10-03–2024-12-31 ONLY, apply to test 2025-01-02–2026-11-06 unseen.
- **Alternate split (secondary, M2):** train on tune + resets through 2025-06-30 (labels ending ≤ 2025-06-30), apply to entries on/after 2025-07-01; tune model used for earlier entries. Report the 2025-07-01–2026-11-06 sub-period vs SPY/QQQ and the model's AUC on that period.
- **Gate (same as before, PLUS the H3 bar):** beat BOTH SPY and QQQ total return overall AND in ≥2 of 3 sub-periods, maxDD no worse than SPY by >5pp, Sharpe ≥ SPY — AND beat flat H3 (+185.9% overall, Sharpe 1.57, maxDD −21.1%, test +73.3%) on overall return without worsening drawdown or Sharpe. A variant that passes the old gate but not flat H3 is NOT an improvement.

## Results

### Headline table (full portfolio: 80% SPY + sleeve)

| Variant | Overall | Sharpe | maxDD | Calmar | Tune | Test | Gates | Test subs | Avg f | Friction | maxDD on $523k | PASS | Beats H3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **S1 Baseline H3 (flat)** | **+185.9%** | 1.57 | −21.1% | 1.75 | +64.3% | +73.3% | 2/3 | 2/2 | 1.00 | 0.43pp | $110,452 | **PASS** | — |
| M1 ML sizing (tune model) | +114.1% | 1.36 | −20.0% | 1.28 | +50.6% | +41.9% | 2/3 | 1/2 | 0.474 | 0.20pp | $104,744 | **FAIL** | No (−71.7pp) |
| M2 ML sizing (alt split) | +114.1% | 1.36 | −20.0% | 1.28 | +50.6% | +41.9% | 2/3 | 1/2 | 0.474 | 0.20pp | $104,744 | **FAIL** | No (−71.7pp) |

Benchmarks: SPY +111.2% overall (Sharpe 1.24, maxDD −18.8%), QQQ +145.6% (1.14, −22.8%). Test: SPY +28.2%, QQQ +29.7%.

Both variants: 6 closed trades, 100% win rate, same trade list as S1 (selection unchanged by construction), open position MU +269.3% unrealised. Final value on $523k: M1/M2 $1,119,764 vs S1 $1,495,014.

### Where each gate leg fails

- **Overall gate: FAIL.** M1 beats SPY overall by only 2.9pp (+114.1% vs +111.2%) and misses QQQ by 31.5pp. G1 is again the failed sub-period (+10.7% vs QQQ +51.1%); G2 (+61.2% vs QQQ +54.8%) and G3 (+19.5% vs +5.0%) are beaten.
- **Test gate: FAIL.** Test total +41.9% beats both benchmarks, drawdown and Sharpe pass on test, but test consistency is 1/2: Jan–Oct 2025 +17.5% vs QQQ +21.4% (miss 3.9pp); G3 passes (+19.5% vs +5.0%).
- **H3 bar: FAIL by 71.7pp overall and 31.3pp on test.** Not close.
- **Single-trade sensitivity: not run** — neither variant passes the old gate, so there is no pass to test for survival. (The dependence is visible directly: see the MU row below.)

### The model itself: no out-of-sample signal

| Split | n | Positive rate | AUC |
|---|---|---|---|
| Tune (in-sample) | 145 | 57.2% | **0.631** |
| Test (out-of-sample) | 98 | 61.2% | **0.372** |
| Alt-train (in-sample) | 164 | 56.1% | **0.625** |
| Alt-test (out-of-sample) | 80 | 62.5% | **0.429** |

AUC 0.5 is chance. The model finds signal in-sample (0.63) and **reverses out of sample (0.37 and 0.43)** — its ranking is worse than random on both unseen windows. The two out-of-sample windows agree in direction, which is the pattern to take seriously even though neither AUC is individually significant at these sample sizes (test AUC 0.37 is ~1.3 standard errors below 0.5). Stated plainly: **the model has no out-of-sample signal.** This is the repo's ridge lesson, reproduced on our data with our own test: in-sample fit that does not survive walk-forward.

Caveat on the AUCs: samples within one reset share the same market day, so they are correlated — the effective sample size is smaller than n, and the AUCs should be read as indicative, not precise. The portfolio result is the judgement that matters, and it agrees.

### Feature importance (tune model, standardised coefficients)

| Feature | Coefficient | Reading |
|---|---|---|
| dist_200d | −0.314 | Strongest. Names far above their 200-day were LESS likely to beat SPY over the next 20 sessions — mean reversion, in-sample. |
| rot_stance | +0.262 | Rotation-bullish names more likely to beat SPY, in-sample. |
| tech_stance | −0.223 | Bearish technical stance predicted positive excess, in-sample — counterintuitive, likely noise/collinearity. |
| value_score | −0.171 | Cheaper names slightly less likely to beat SPY next 20 sessions, in-sample. |
| vol20_ann | +0.158 | Higher-vol names slightly more likely to beat SPY, in-sample. |
| spy_above_200 / qqq_above_200 | +0.112 each | Identical coefficients — the two regime dummies move together almost always, so they split one effect. |
| atr_frac | −0.107 | Small. |
| conviction | −0.059 | **Essentially zero.** The grade's own conviction carries no sizing signal — consistent with S4 (conviction-scaled sizing was a near-copy of flat). |

The alternate-split model's coefficients are similar in sign and size (dist_200d −0.264, rot_stance +0.148, tech_stance −0.201, conviction +0.097) — the fit is stable across training windows, which makes the out-of-sample failure a property of the features, not of one unlucky fit.

### Entries: what the model actually sized

| Entry | Date | Model p | Sleeve f | Trade outcome |
|---|---|---|---|---|
| KLAC | 2022-10-03 | 0.471 | 0.25 (floor) | +13.7% |
| AVGO | 2023-04-25 | 0.513 | 0.269 | +33.4% |
| ANET | 2023-08-18 | 0.787 | 0.68 | +39.3% |
| NVDA | 2024-01-11 | 0.629 | 0.444 | +120.1% |
| META | 2025-03-25 | 0.651 | 0.477 | +1.4% |
| KLAC | 2025-05-21 | 0.561 | 0.342 | +31.9% |
| **MU** | **2025-10-14** | **0.456** | **0.25 (floor)** | **+269.3% unrealised, open** |

Average invested fraction 0.474 — the model sized at roughly half on average, and at the floor on the two entries that matter most for the headline (the first KLAC and MU). It sized the biggest winner (NVDA +120.1%) at 0.444 and the trade carrying the whole pass (MU +269.3%) at 0.25. The model's probabilities are also compressed: no entry ever scored above 0.79, so no entry ever reached f above 0.68. Even a well-calibrated version of this model could not have matched flat sizing on MU, because the pre-registered map only reaches f = 1.0 at p = 1.0 — a probability a logistic model essentially never outputs. That is a property of the fixed transform, stated as a lesson rather than an excuse: the transform was fixed in advance, the result stands, and any future sizing map would need to reach full size at attainable probabilities to have a chance against flat.

### Why M2 is identical to M1

The alternate-split model gave MU p = 0.448 (vs 0.456 for the tune model) — both below 0.5, so both clamp to the 0.25 floor, and every other entry predates the 2025-07-01 switch, so both portfolios coincide exactly. The alternate split therefore adds no new portfolio information; it adds a second out-of-sample AUC (0.43) that agrees with the first (0.37).

### Alternate-split sub-period (M2, 2025-07-01–2026-11-06)

M2 +34.5% (Sharpe 1.39, maxDD −10.3%) vs SPY +20.7% and QQQ +20.7% — beats both on that window. This is the MU run at f = 0.25 still beating the benchmarks over that window; it does not rescue the overall failure, and M1 shows the identical numbers (same portfolio).

## Verdict

**Keep flat H3. ML sizing does not earn adoption.**

- M1 and M2 both fail the old gate and miss flat H3 by 71.7pp overall. The model has no out-of-sample signal (AUC 0.37 / 0.43), sizes the carrying trade at the floor, and underperforms even on the tune period it was trained on (+50.6% vs SPY +65.1% / QQQ +89.8%).
- The structural lesson from the sizing-rules test survives and sharpens: with a single-position sleeve, every sizing rule that cuts exposure also cuts the one trade that carries the return, while buying almost no drawdown improvement (M1 maxDD −20.0% vs H3 −21.1% — 1.1pp for 71.7pp of return). Sizing cannot fix single-trade dependence — only selection (finding the next MU) or diversification could.
- **The paper trade is unchanged** — flat 80/20 H3, first forward reset Mon Nov 24, 2026. Changing its sizing needs Ani's explicit go-ahead, and there is no basis for one here.
- **This closes the "sizing rules first, then ML" sequence Ani approved.** Both families were tested, pre-registered, walk-forward, same gate: no sizing rule and no ML sizing variant beats flat H3. The next families to try, if any, should be selection or diversification — not another sizing rule.

## Caveats and checks

- S1 reproduction asserted on import (+185.9% / Sharpe 1.57 / maxDD −21.1%); the ML sleeve engine mirrors `run_sleeve` exactly (same share accounting, same leg-cost convention) with only the f-at-entry computation replaced by the model. The trade list is identical to S1 (same 6 closed trades + open MU), confirming selection was untouched.
- Friction is negligible (0.20pp overall). Sizing does not change the friction story.
- The test AUCs are computed on correlated samples (multiple names per reset share a market day); treat them as indicative. The portfolio verdict does not depend on them.
- No models were compared and the best kept; no hyperparameters were tuned on the test period; no features were added after seeing results. One model, one transform, one verdict.
- scikit-learn 1.9.1 was installed for this test (`pip install --user --break-system-packages scikit-learn`, scipy 1.11.4 already present); the script needs it to re-run.
