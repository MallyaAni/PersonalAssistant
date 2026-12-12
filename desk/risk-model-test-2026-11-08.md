# Risk-Model Test — the model predicts RISK, not return

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `risk-model-test-2026-11-08.py`
(results JSON: `risk_model_results.json`; rows: `risk_model_rows.csv`;
trade logs: `trades_risk_R1.csv`, `trades_risk_R2.csv`, `trades_risk_R3.csv`;
run log: `risk-model-run.log`)

## Verdict — read this first

| Variant | Overall | Sharpe | Max DD | Test | Gate | Beats flat H3 | Verdict |
|---|---:|---:|---:|---:|---|---|---|---|
| **R1 Vol-targeting** (f = 15% / predicted forward vol) | +109.6% | 1.34 | −19.8% | +43.8% | FAIL | No (−76.3pp) | **FAIL** |
| **R2 Drawdown guard** (exit / no-entry if predicted 20d MDD < −15%) | +92.9% | 1.09 | −21.1% | +16.9% | FAIL | No (−93.0pp) | **FAIL** |
| **R3 Both together** | +83.8% | 1.18 | −19.8% | +26.1% | FAIL | No (−102.1pp) | **FAIL** |
| Flat H3 (S1, baseline) | +185.9% | 1.57 | −21.1% | +73.3% | PASS | — | baseline |
| Trailing-vol rule (S2) | +100.7% | 1.34 | −19.9% | +38.2% | FAIL | No | baseline |

**No risk-model variant beats flat H3. The risk model does not earn adoption
as a sleeve rule.** The models themselves are good — the vol ridge has test R²
0.601 and Spearman 0.816 — but they do **not** beat the dumb single-feature
baseline (atr_frac alone, IC 0.888), and the rules built on them give up the
return that the grade system earns while buying almost no drawdown
improvement. The guard is the worst of the three: it exited MU after 20 days
(+28.7%) on a predicted −16.9% drawdown, then sat in SPY while MU ran to
+269%. **What the risk model IS still good for: a dashboard/alert layer** —
predicted vol and P(drawdown > 15%) shown next to each holding, so Ani can
judge exposure herself. Automatic sizing or exiting on these predictions is
what the backtest refutes, not the predictions themselves (§6).

Benchmarks: SPY +111.2%, Sharpe 1.24, maxDD −18.8%; QQQ +145.6%, Sharpe 1.14,
maxDD −22.8%. Test benchmarks: SPY +28.2%, Sharpe 0.88; QQQ +29.7%, Sharpe 0.73.

## 1. What was tested — the problem first

The label-predictability diagnostic proved forward volatility and drawdown are
predictable (forward vol IC 0.888, t=101; forward max drawdown IC −0.717,
t=−23) while forward return is effectively unpredictable. This test asks the
one question that follows from that: **does a forward-risk model earn its
keep as a sleeve rule?** It serves one decision only — how much of the 20%
sleeve to hold at each reset, and whether to stay parked when predicted risk
is extreme. It does not pick names (grades do that) and does not size by
conviction.

Pre-registered design (fixed before running; nothing changed after seeing
results — the full spec is in the script docstring):

- **Targets:** for the held name at each reset, 20-session forward realised
  vol (annualised) and 20-session forward max drawdown.
- **Features:** the diagnostic's 23 point-in-time features, copied verbatim.
- **Models (one each):** ridge (alpha=1.0) → forward vol; ridge (alpha=1.0)
  → forward MDD; logistic (C=1.0) → P(forward MDD < −15%). All trained on
  tune pairs only (forward window ends ≤ 2024-12-31), StandardScaler fit on
  tune only, NaN imputed with the tune median. Training population: all
  (reset, name) tune pairs (n=1,401), as the diagnostic's models were.
- **Dumb baseline the model must beat:** atr_frac alone (test IC 0.888 vol,
  −0.717 MDD). If the model does not beat the single feature out-of-sample,
  say so plainly.
- **Prediction sanity clip (fixed in advance):** predicted forward vol clipped
  to [0.05, 2.00] before the f computation.
- **Rules:** (a) R1 vol-targeting f = clamp(15% / predicted forward vol,
  0.25, 1.0), set at entry, held until exit; (b) R2 drawdown guard — no
  entry / exit to SPY if predicted 20d MDD < −15% at a reset, otherwise flat
  H3 sizing (the logistic is a diagnostic only, not the guard trigger);
  (c) R3 both together. Selection fixed as H3 in every variant.
- **Gate:** the same decision gate as all prior tests (beat both SPY and QQQ
  overall AND in ≥2 of 3 sub-periods, maxDD no worse than SPY by >5pp,
  Sharpe ≥ SPY, on test AND overall) AND beat flat H3 on overall return
  without worsening drawdown or Sharpe. Single-trade sensitivity for any
  variant passing the gate AND beating flat H3.
- **Robustness (fixed in advance):** R1 at target vols 10% and 20%; R2 at
  guard thresholds −10% and −20%.

**Caveat stated in advance:** the models are trained on tune only and applied
to all resets, so predictions on tune resets are in-sample. The test-period
leg (2025-01-02–2026-11-06) is the clean out-of-sample read; the model
diagnostics in §2 are test-period only. The variants' failures are visible on
the test leg too (R1 test +43.8% vs H3 +73.3%; R2 test +16.9%), so no verdict
here rests on in-sample predictions.

## 2. Model diagnostics — the model is good, and still adds nothing

Test period only (2025-01-02–2026-11-06), out-of-sample. Dumb baselines from
the diagnostic: vol atr_frac IC 0.888, vol20_ann 0.856; MDD atr_frac −0.717,
vol20_ann −0.685.

| Model | All names (n=1,184) | A-only (n=98) | Beats dumb baseline? |
|---|---|---|---|
| Ridge → forward vol | R² **0.601**, Spearman **0.816** | R² 0.447, Spearman 0.736 | **No** — atr_frac alone 0.888 (all), 0.738 (A-only) |
| Ridge → forward MDD | R² **0.273**, Spearman **0.592** | R² 0.026, Spearman 0.471 | **No** — atr_frac alone \|−0.717\| (all), 0.596 (A-only) |
| Logistic → P(MDD < −15%) | AUC **0.786** (base rate 25.8%) | AUC 0.776 (base rate 31.6%) | n/a — no single-feature AUC baseline; usable discrimination |

Two honest readings of this table:

1. **The risk models work.** A vol R² of 0.60 out-of-sample is a real model,
   not noise — volatility clustering is that strong. The logistic separates
   >15% drawdowns from the rest at AUC 0.79. Nothing here failed the way the
   return models failed (those predicted the wrong way; these predict the
   right way, with the right sign, stably).
2. **They still add nothing over one feature.** The 23-feature ridge's vol
   Spearman (0.816) is *below* atr_frac alone (0.888); on A-only it ties
   (0.736 vs 0.738). The MDD ridge is further behind (0.592 vs 0.717). The
   ridge leans hardest on distance-to-EMA features (vol ridge top
   coefficients: dist_ema21 +0.387, dist_ema50 −0.255, atr_frac +0.199) —
   combining features dilutes the strongest one, the same lesson as the
   return label, milder: it doesn't reverse, it just underperforms the best
   single feature. **If a risk display is ever built, use trailing ATR/vol,
   not a 23-feature ridge.** Simpler, same accuracy, no fit risk.

Predicted vs realised at the seven actual entries (the model is
well-calibrated in level — the problem is what the rule does with it):

| Entry | Predicted vol | Realised fwd vol | Predicted MDD | Realised fwd MDD | f (R1) |
|---|---|---:|---:|---:|---:|---:|
| KLAC 2022-10-03 | 0.43 | 0.51 | −0.110 | −0.200 | 0.35 |
| AVGO 2023-04-25 | 0.20 | 0.26 | −0.044 | −0.044 | 0.76 |
| ANET 2023-08-18 | 0.43 | 0.32 | −0.093 | −0.065 | 0.35 |
| NVDA 2024-01-11 | 0.43 | 0.33 | −0.105 | −0.020 | 0.35 |
| META 2025-03-25 | 0.40 | 0.76 | −0.089 | −0.226 | 0.38 |
| KLAC 2025-05-21 | 0.32 | 0.32 | −0.052 | −0.048 | 0.47 |
| MU 2025-10-14 | 0.55 | 0.62 | −0.131 | −0.071 | 0.27 |

## 3. Results — full portfolio (80% SPY + sleeve)

| Variant | Overall | Sharpe | Max DD | Calmar | Tune | Test | Gates | Test subs | Avg f | Friction | maxDD on $523k | PASS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **R1 Vol-targeting** | **+109.6%** | 1.34 | −19.8% | 1.30 | +45.7% | +43.8% | 2/3 | 1/2 | 0.481 | 0.18pp | $103,554 | **FAIL** |
| **R2 Drawdown guard** | **+92.9%** | 1.09 | −21.1% | 0.94 | +64.3% | +16.9% | 1/3 | 1/2 | 1.000 | 0.46pp | $110,353 | **FAIL** |
| **R3 Both** | **+83.8%** | 1.18 | −19.8% | 1.03 | +45.7% | +26.1% | 1/3 | 0/2 | 0.455 | 0.19pp | $103,554 | **FAIL** |
| S1 flat H3 | +185.9% | 1.57 | −21.1% | 1.75 | +64.3% | +73.3% | 2/3 | 2/2 | 1.00 | 0.43pp | $110,452 | PASS |
| S2 trailing-vol | +100.7% | 1.34 | −19.9% | 1.16 | +45.1% | +38.2% | 2/3 | 1/2 | 0.371 | 0.61pp | $104,287 | FAIL |

Gate sub-periods (total return): R1 G1 +9.1% (misses QQQ +51.1%), G2 +59.0%
beats both, G3 +20.3% beats both. R2 G1 +11.7%, G2 +81.5% beats both, G3
**−5.1%** — the guard sat in SPY through the whole final up-leg. R3 G1
+9.1%, G2 +59.0%, G3 +5.5% (misses SPY +8.5%).

### Why each variant failed

- **R1 vol-targeting — FAIL.** Same trade list as H3 (6 closed trades, 100%
  win, avg win +39.9%), only the dollars differ — and the dollars are the
  whole story. Predicted forward vols at entry run 0.20–0.55, so a 15%
  target puts f at 0.27–0.47 for six of seven entries (only AVGO, the
  lowest-vol name, gets 0.76). MU — the trade that carries the pass — enters
  at **f = 0.27** (predicted vol 0.55, realised 0.62); NVDA at **0.35**.
  The sizing cut the two trades that carry the return, and bought only
  1.3pp of drawdown (−19.8% vs −21.1%). It beats the trailing-vol rule S2
  on total return (+109.6% vs +100.7%) — the forward model is better than
  trailing vol at sizing — but that is beating a rule that already failed;
  the bar was flat H3, and R1 misses it by 76pp. It also fails test
  consistency (Jan–Oct 2025 +18.2% vs QQQ +21.4%). The structural lesson
  is the same as S2's: with a single-position sleeve, the drawdown and the
  upside are the same single-name event, so cutting f cuts both
  symmetrically — and the gate is won on total return.
- **R2 drawdown guard — FAIL, worst mechanism.** The guard fired 10 entry
  blocks and 1 exit. The exit is the story: **MU, 2025-11-11, sold at
  $240.84 (+28.7% in 20 days) on a predicted MDD of −16.9% — then MU ran
  to $690.00 (+186% more).** The guard then blocked re-entry into MU at
  five more resets (Dec 2025–Aug 2026) and into SNDK at three (Feb–Apr
  2026) and WDC at two (May–Jun 2026). It was right about the dip about
  half the time — realised 20-session MDDs after the blocks: SNDK Feb
  −20.9%, Mar −25.9% (guard right), Apr −6.4% (wrong); MU Dec −14.5%
  (just inside), Jan −13.3% (wrong), Jul −25.5% (right), Aug −10.0% and
  −10.1% (wrong); WDC May −11.6% (wrong), Jun −27.8% (right) — but being
  right about a 20-session dip is not the same as being right to exit.
  In a momentum run the dip is the entry, not the exit. The guard trades a
  20-session drawdown forecast as if it were a trend break, and the
  backtest charges it the full run: G3 −5.1% while flat H3 gained +40.7%
  in the same window. Its one consolation is none: maxDD is identical to
  flat H3 (−21.1%) — the guard did not even buy drawdown protection,
  because the sleeve's drawdown comes from the 80% SPY leg and from the
  SNDK loss it did take (SNDK entered 2025-11-11, exited −14.4%).
- **R3 both — FAIL.** The two mechanisms compound the give-up: MU at
  f = 0.27 *and* exited after 20 days on the guard; SNDK entered at
  f = 0.25 and lost −14.4%. Lowest total return of the three (+83.8%).

Single-trade sensitivity: no variant passed the gate, so no single-trade
check was required by the pre-registered rule (it applies to passing
variants only). All three variants ride the same MU trade as H3, at smaller
size (R1/R3) or not at all after November 2025 (R2/R3).

## 4. Robustness — the verdict does not flip at nearby parameters

| Variant | Overall | Sharpe | Max DD | Test | Gates | Test subs | Avg f | PASS | Beats H3 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| R1 target 10% | +103.1% | 1.31 | −19.5% | +42.3% | 2/3 | 1/2 | 0.377 | FAIL | No (−82.8pp) |
| R1 target 20% | +121.8% | 1.38 | −20.1% | +48.5% | 2/3 | 1/2 | 0.606 | FAIL | No (−64.1pp) |
| R2 guard −10% | +68.0% | 0.95 | −21.1% | +24.0% | 0/3 | 0/2 | 1.000 | FAIL | No (−117.9pp) |
| R2 guard −20% | +142.6% | 1.39 | −21.1% | +47.0% | 2/3 | 2/2 | 1.000 | FAIL | No (−43.3pp) |

No robustness variant beats flat H3 or passes the gate. Two notes:

- **R2 at −20% is the closest variant in the whole test** (+142.6%, misses
  QQQ by only 3.0pp; test +47.0% beats both benchmarks, test subs 2/2).
  A looser guard fires less (4 blocks, 2 exits instead of 10 and 1) and
  avoids the worst of the whipsaw — but it still misses QQQ overall, and
  it still misses flat H3 by 43pp. Same shape as the hybrid-reset E1, which
  missed QQQ by 3.1pp: the guard family keeps landing just short, and the
  shortfall is the MU run it keeps interrupting.
- **R2 at −10% is the worst** (+68.0%, gates 0/3): a tighter guard fires
  more (19 blocks, 3 exits, including blocking the MU entry itself on
  2025-10-14 at predicted −13.1%). The guard's performance is monotone in
  the threshold — looser is better, which is the same as saying the guard
  itself is the cost.

## 5. What the risk model IS still good for

The backtest refutes automatic sizing and exiting on risk predictions. It
does not refute the predictions. Three uses survive:

1. **Dashboard / alert layer (the recommendation).** Show predicted
   20-session forward vol and P(drawdown > 15%) next to each holding, so
   Ani can judge exposure herself before a reset. The vol model's R² of
   0.60 and the logistic's AUC of 0.79 are real information about the chop
   ahead — e.g. MU at the Oct 27, 2026 reset (grade A, conviction 2.25)
   carried a predicted forward vol of 52% and a predicted 20-session
   drawdown of −12.3%, i.e. "expect a wild 20 sessions on a name that is
   still grade A." That is a decision aid, not a rule: it tells her *what
   to expect*, and the grade tells her *whether to hold*. It must not
   auto-size or auto-exit — that is what this test killed.
2. **Use the single feature, not the model.** atr_frac alone (IC 0.888) and
   vol20_ann alone (0.856) match or beat the 23-feature ridge on both
   targets. Any risk display should be built on trailing ATR / realised
   vol — no fit risk, no training window, same accuracy.
3. **A different guard design, untested.** This test's guard exits on a
   20-session drawdown forecast. A guard that only *warns* (flag the
   holding, require a second confirming signal such as a grade drop or a
   close below the 21 EMA) was not tested and is not claimed here. If it is
   ever tested, it must beat flat H3 under the same gate — the burden is
   on the new design, not on the old one's reputation.

## 6. Reproducibility

- Script: `risk-model-test-2026-11-08.py` (run with `python3
  risk-model-test-2026-11-08.py` from this folder; exit 0, ~35 s including
  the imported sizing module's panel build and S1–S5 reproduction).
  **Re-run reproduced the verdicts exactly** (all variant totals, maxDDs,
  Sharpes, PASS flags, robustness totals, and model diagnostics identical
  to six decimals on the second run).
- Data: `risk_model_rows.csv` (2,637 (reset, name) rows with all 23 features
  and both risk labels), `risk_model_results.json` (model diagnostics,
  variant records, robustness, single-trade), `trades_risk_R1/R2/R3.csv`,
  `risk-model-run.log`.
- Baselines reproduced exactly on import: S1 +185.9% / Sharpe 1.57 / maxDD
  −21.1% (asserted in the sizing module); S2 +100.7%.
- Logged in the experiment register (#25). Verdict delivered to Ani via the
  parent agent. Paper only — no test here placed a trade.
- **Paper trade unchanged:** flat H3, first forward reset Mon Nov 24, 2026.
