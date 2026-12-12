# Test #44 — Risk-scaled sizing on the live #35 vol-scaled hybrid

**Registered 2026-11-10 in `experiment-register.md` (#44) BEFORE running.** Buddy's direction as system lead (Ani asked what improvements can be worked on). Price-only, window 2022-10-03–2026-11-06 (1,028 return sessions). Nothing live was touched.

**Question:** #35's binding constraint is drawdown, and the one ML capability that demonstrably works in this system is risk prediction (#25: forward-vol IC 0.888, MDD AUC 0.786) — while return ranking is noise (#23/#42/#43). Does scaling #35's risk-on basket weight by a walk-forward *predicted*-risk factor — sizing, not selection — buy drawdown relief at an acceptable return cost?

## Verdict: FAIL

Arm B (the only arm that could pass) clears the amended gate but fails both quantitative legs of the pre-registered bar: drawdown improves by only **+1.30pp** (bar: ≥ 3.0pp) and total return retains only **75.0%** of the control's gain (bar: ≥ 85%). The risk scaler cuts exposure almost every risk-on day, yet the drawdown it was meant to fix barely moves — because the binding drawdown episode is an index-led crash in which the regime rule already has the system sitting in QQQ. **No change to the live #35 system; no proposal to Ani arises from this test.**

## 1. Controls and instrument fidelity (all exact)

| Check | Expected | Got |
|---|---|---|
| #33 plain hybrid (in-run control) | +1,017.8% / Sh 1.43 / DD −36.2% | +1,017.8% / 1.43 / −36.2% |
| Arm A = #35 (vs saved `vol_scaled_hybrid_results.json`) | +644.3% / Sh 1.60 / DD −28.5% | +644.3% / 1.604 / −28.45% — **drift 0.00e+00 on all three** |
| Benchmarks | SPY +111.2% (1.24, −18.8%) / QQQ +145.6% (1.14, −22.8%) | reproduced exactly |
| Refit fidelity vs #42's saved reset-date predictions | ≤ 1e-6 | max \|diff\| **2.2e-16** (pred vol) / **1.1e-16** (P(MDD)), 2,808 values each, 0 NaN-pattern mismatches |
| Fit-cache equivalence (daily refits vs verbatim #42 function) | exact | max \|diff\| 0.0 on all three outputs; n_train identical |

Walk-forward discipline: prediction for session t made at the grading-panel index of t−1 (features through the close of t−1); training pairs (grid date g, name) with g + 20 ≤ t−1 on the #42 RESET_EXT grid; training pairs grew 436 → 3,073 across the window. The registered availability fallback (factor = 1.00 when fewer than 4 of 8 basket names have a finite prediction) **never fired — 0 fallback days in either arm**; predictions were available for every session.

## 2. Results

| Arm | Total | Sharpe | maxDD | G1 | G2 | G3 | Amended gate |
|---|---|---|---|---|---|---|---|
| SPY | +111.2% | 1.24 | −18.8% | +32.2% | +45.6% | +9.7% | — |
| QQQ | +145.6% | 1.14 | −22.8% | +51.1% | +52.2% | +6.8% | — |
| **A — #35 control** | **+644.3%** | **1.60** | **−28.5%** | +110.8% | +263.0% | −2.7% | PASS (2/3 subs) |
| **B — predicted-vol scaling** | **+483.5%** | **1.58** | **−27.2%** | +100.8% | +189.6% | +0.3% | PASS (2/3 subs) |
| C — predicted-P(MDD) scaling (readout only) | +352.2% | 1.54 | −25.4% | +80.9% | +144.7% | +2.2% | PASS (2/3 subs) |

**Verdict bar, leg by leg (Arm B):** (i) maxDD improvement ≥ 3.0pp → **+1.30pp — FAIL**. (ii) Return retained ≥ 85% of control → **75.0% — FAIL**. (iii) Amended gate → PASS. Two of three legs fail, so the test FAILS.

**Exchange rate:** Arm B surrenders 160.8pp of return for 1.30pp of drawdown — ≈ **124pp of return per pp of drawdown removed**, versus ≈ 48pp/pp for #35's own trailing-vol scaling and ≈ 53pp/pp for #36's defensive leg. Arm C surrenders 292.1pp for 3.03pp (≈ 96pp/pp); its drawdown leg would have cleared 3.0pp, but its return retention (54.7%) fails by far more, and by the registration Arm C could not pass in any case.

## 3. What the scaler actually did

- **It binds almost always, and mostly as a blunt haircut.** Predicted basket vol (the equal-weight mean of the eight names' predicted 20-session vols) averaged **0.82** (median 0.80, p10–p90 0.65–1.02) — above the registered 0.60 target on nearly every day. Arm B's factor therefore bound on **98.7%** of the 374 risk-on days (mean factor 0.763; mean weight cut 12.7pp, i.e. a 23.7% relative reduction; never at the 0.50 floor). Arm C bound on **100%** of risk-on days (mean factor 0.538; mean cut 25.3pp; at the 0.50 floor on 59.9% of risk-on days — mean predicted P(MDD<−15%) was 0.56). A factor that is nearly constant is close to a uniform exposure reduction, not day-by-day timing.
- **The binding drawdown episode is untouched.** Arms A and B share the identical worst episode — 2025-01-22 → 2025-04-08, the index-led crash (basket −52.4%, QQQ −21.6% over the episode) — at −28.5% vs −27.2%. As #35's own anatomy established, that episode is mostly risk-OFF days (the system sits in QQQ, whose own −21.6% fall sets the floor); a scaler that only acts on the risk-on basket weight has little surface to bite on exactly when the drawdown happens. Arm C's worst episode widens slightly (from 2024-12-16) and reaches −25.4%.
- **G3 — the family's weak regime — improves directionally, at a price.** Risk scaling flips G3 from −2.7% (A) to **+0.3%** (B) and **+2.2%** (C), and G3 maxDD improves from −19.6% to −16.8% (B) / −16.1% (C). In G3 the scaler bound on 100% of the 75 risk-on days with lower mean factors (B 0.70, C 0.52): predicted risk is high in the recent chop, and cutting basket exposure there does help. But G3 still trails both benchmarks (SPY +9.7%, QQQ +6.8%), so the sub-period count stays 2/3 — and the G3 gain is paid for in G2, where B gives back 73.4pp (+263.0% → +189.6%) and C gives back 118.3pp.
- **Sharpe does not reward it:** 1.60 (A) → 1.58 (B) → 1.54 (C). Predicted vol and #35's trailing realized vol are largely the same signal read two ways; scaling by both is close to scaling by trailing vol twice — the second application mostly removes return rather than reshaping risk.

## 4. Honest limits

- **One window, one functional form — by design.** The 0.60 target and [0.50, 1.00] clip were fixed in advance and not tuned; a different target would be a different test, and re-asking with a friendlier target after seeing this result would be variant-shopping. The registered question — *this* form, *this* bar — is answered: no.
- **Definition note:** predicted_basket_vol20 is the mean of *name-level* predicted vols (the registered definition), which sits on a higher scale than the vol of the basket return series that #35's w targets (diversification). That is part of why the factor binds near-constantly; it does not rescue the verdict, since even the drawdown leg — the thing a near-constant haircut should most reliably buy — improved by only 1.3pp.
- **Redundancy is the substantive finding, not a data problem.** Predictions were available every day, the refits reproduce #42 to machine precision, and the control is byte-exact. The risk models are good at their job (that was #25); the job, applied as a second sizing scaler on top of #35, has almost nothing left to add — #35's trailing-vol rule and the regime rule already encode most of the same de-risking, and the residual drawdown lives in the index leg during risk-off stretches, where no basket scaler can reach it. This closes the "risk model as sizing scaler on #35" variant, not risk modelling in general (its live use — the dashboard risk display — is unaffected).
- The window ends 2026-11-06 like every test in this family; nothing here is evidence about forward performance either way. Per the registration, even a pass would have earned only a proposal to Ani.

## Files

- Script: `risk-scaled-sizing-test-2026-11-10.py` (run log: `risk_scaled_sizing_run.log`)
- Results: `risk_scaled_sizing_results.json`; daily frame (weights, factors, predictions, per-arm returns/equity): `risk_scaled_sizing_daily.csv`
- Registration + verdict: `experiment-register.md` (#44)
