# Test #43 — Random-forest improvement attempt on the #42 ranker problem

**Run date:** 2026-11-10 (pre-registered the same day, BEFORE running; Ani's direction — "why did the random forest fail? make it better")
**Verdict: FAIL — the pre-registered bars are not both met. The ranker line stays closed.**
**Nothing live changed:** no dashboard, cron, hook, snapshot, or paper-trade edits. Nothing from this test is adopted, and no forward-confirmation proposal is earned.

---

## 1. The verdict, plainly

#42's random forest ran one fixed, untuned config (400 trees, depth 6, min leaf 20) while the GBM beside it got an inner-split choice among three candidates. #43 gave the RF what #42 didn't: a pre-declared 48-config tuning grid selected on the inner split only, and feature-set discipline (three arms: G1 desk-only / G1+G2 desk+risk / full 86), with #42's exact pipeline, splits and frozen panels.

Tuning helped — measurably, in every arm — and it was not enough:

| Arm | #42-config control (inner / test-ref) | Tuned RF selected (inner) | Tuned RF test (reference) | Vol-scaled test (readout) |
|---|---|---|---|---|
| A — G1 desk only (14) | 0.034 / 0.010 | depth 8, leaf 10, mf 0.1 → **0.067** | 0.046 | 0.041 |
| B — G1+G2 desk+risk (21) | 0.076 / 0.059 | depth 6, leaf 10, mf 0.1 → **0.084** | **0.080** | 0.073 |
| C — full (86) | 0.079 / 0.030 | depth 4, leaf 20, mf 0.1 → **0.096** | 0.041 | 0.059 |

Baselines: grade vote inner IC **−0.021**, test IC 0.086 (raw) / 0.082 (vol-scaled); #23 bar 0.109. Effective N is dates, not rows: inner score 12 dates, test 21 IC dates (22 scored, 1,132 rows), train 29 dates.

**Against the registered bars:** the decision metric keys on the best arm *by inner IC* — Arm C (0.096). Bar (i), inner beats the vote's inner: **passes** (0.096 > −0.021) — but see §4: the vote was *anti*-predictive on the 2024 inner window, so this bar carried almost no information. Bar (ii), that arm's reference test IC ≥ 0.060: **fails** (0.041). Both bars were required. **FAIL.**

Arm B is the descriptive observation of the run — the best reference-window numbers (tuned 0.080, and even its *untuned* control 0.059) — but B was **not** the arm the registered rule selected, and its window is the contaminated one (§4). Promoting B on those numbers would be test-window shopping of exactly the kind the registration forbade. It is recorded here as a hypothesis for future forward data, nothing more; any further look needs a new registration and Ani's explicit go-ahead.

## 2. Diagnosis — why #42's RF failed

Five causes, in order of how much of the failure each explains, now with #43's evidence attached:

1. **The label is the ceiling (the dominant cause).** The tuned forests fit the train window almost arbitrarily well — in-sample train ICs of **0.47–0.60** — while scoring 0.07–0.10 on the inner window and 0.04–0.08 on the reference window. A model that can memorize its training cross-sections and still transfer almost nothing is not underfitting or mistuned; the 20-session forward excess label, at a 54-name cross-section, carries very little learnable signal beyond what the grade vote already extracts. This is the same signature as #23 and #42; #43 confirms it for a tuned tree, closing the "the RF just wasn't tuned" explanation.
2. **Effective sample size is ~50 dates, not 2,808 rows.** The selection window is **12 dates**. With per-date IC sd ≈ 0.25 (measured by #42's placebo), the inner IC's standard error is ≈ **0.072** — larger than the spread between most of the 48 grid configs (Arm A grid: 0.029–0.067; Arm C: 0.071–0.096). Selecting the max over 144 configs on 12 dates guarantees winner's-curse inflation of the winner's inner IC, which is why the registration keyed the *decision* to inner but required the reference bar (ii) as a second leg — the leg that failed.
3. **Feature dilution is real — and the fix works, partially.** Every arm's winner chose **max_features = 0.1**, the most aggressive feature subsampling in the grid (Arm A's entire top-5 is mf 0.1). On the reference window the 21-feature Arm B (0.080) clearly beat the 86-feature Arm C (0.041), echoing #42's G1-only > full result. But note the trap: on the *inner* window the ranking reverses (C 0.096 > B 0.084, a 0.012 gap ≪ the 0.072 SE). The two windows disagree about which feature set is best — with samples this small, "feature discipline" is itself being selected on noise.
4. **The fixed untuned config cost real but second-order performance.** Tuning improved the reference test IC in every arm versus that arm's own #42-config control: A 0.010 → 0.046 (+0.036), B 0.059 → 0.080 (+0.020), C 0.030 → 0.041 (+0.011). Ani's suspicion was partly right — #42's RF was handicapped — but the handicap was worth roughly 0.01–0.04 of IC, not the ~0.06–0.08 the RF needed. (On Arm B the untuned control was already at 0.059 on the reference window: there, the feature set mattered more than the tuning.)
5. **Regime shift between the windows.** The grade vote itself flips sign across the split: inner (2024) **−0.021**, test (2025–26) **+0.086**. What was learnable in 2022–24 — #42's train diagnostic showed risk/vol features on top, the recovery-regime pattern — did not persist. An inner-selected config inherits the inner window's regime; with ~12 selection dates there is no way to average that away.

## 3. What the improvement attempt actually bought

- A tuned RF is better than #42's RF everywhere it was measured: +0.011 to +0.036 of reference test IC, inner ICs up from 0.034–0.079 (controls) to 0.067–0.096 (selected).
- The single best configuration on the reference window — Arm B tuned (desk scores + walk-forward risk outputs, 21 features, depth 6 / leaf 10 / mf 0.1) at **0.080** — is still below the grade vote's 0.086 on that same window and far below the 0.109 bar. The vol-scaled readouts tell the same story (B 0.073 vs votes 0.082; C 0.059; A 0.041).
- Feature-subsampling (max_features 0.1) is a genuine, repeatable preference of the inner window across arms — the one tuning finding that is consistent rather than marginal.
- Net: the attempt moved the RF from "clearly worst-served learner" to "best of the failed learners on one window, under a selection rule that cannot certify it." The registered verdict stands: **FAIL**.

## 4. Contamination disclosure and honesty caveats (as registered)

- This follow-up was **motivated by #42's known test-window results** (RF 0.030; G1-only > full). The 2025–26 window is therefore **not a clean holdout** for #43: every test IC above is a labelled **reference**, reported for context, and bar (ii) was deliberately set at 2× #42's RF number (≥ 0.060) to demand more than a re-measurement of a known quantity.
- Bar (i) passed against a baseline that was **negative** on the inner window (votes inner −0.021). Beating the 2024 vote is close to vacuous; the report does not count it as evidence of skill, and the overall verdict does not rest on it — bar (ii) is the leg with content, and it failed for the arm the rule selected.
- The winner's inner IC (0.096) is the max of 144 fits scored on 12 dates (SE ≈ 0.072). It should be read as "somewhere in a wide band around ~0.02–0.10," not as a point estimate.
- Arm B's reference numbers (0.080 tuned / 0.059 control) are the most favourable figures in this report and the least trustworthy as evidence: they come from the contaminated window, from an arm the registered rule did not select, at n = 21 dates (SE ≈ 0.055). They justify a hypothesis, not a conclusion.

## 5. Method fidelity

- The #43 script imports #42's `ranker_model.py` (Transformer, label_pct, mean_ic_frame, G1_FEATURES) and reuses its split definitions verbatim; no feature was rebuilt and the #41 tone layer inside the panel is untouched.
- **Fidelity check PASSED exactly:** the #42-config control on Arm C reproduces #42's published RF numbers to the printed precision (inner 0.0785, test 0.0298), and the grade vote's test IC reproduces 0.0864. The pipeline measured here is the pipeline #42 measured.
- Erratum (naming only): the registration text initially wrote the P(drawdown) feature as `risk_pred_mdd15`; the panel's actual column is `risk_p_mdd15`. The registration was corrected in place before the run; the feature set is unchanged (G2 = the same 7 risk outputs).
- Reproducibility note: the run used a throwaway venv (`/tmp/rf43-venv`, system site-packages + lightgbm 4.7.0) because `ranker_model.py` imports lightgbm at module level and the system env no longer provides it; sklearn 1.9.1 / pandas 2.1.4 match #42's environment, as the exact fidelity reproduction confirms. Runtime ~7 min.

## 6. Files

- `rf-improvement-2026-11-10.py` — the registered run (grid, arms, control, fidelity check, verdict logic).
- `rf_improvement_results.json` — every grid config's inner IC per arm, control/selected/train/test/vol-scaled numbers with date counts, the votes baselines, and the verdict block.
- `learning-to-rank-2026-11-09.md` / `ranker_results.json` — test #42, unchanged.
- Registration + verdict row: `experiment-register.md` #43.
