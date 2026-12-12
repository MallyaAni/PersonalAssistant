# Rotation / EMA / VIX gate test — backtest #28

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `rotation-ema-vix-gate-test-2026-11-08.py`
(results JSON: `rotation_ema_vix_gate_results.json`; trade logs: `trades_gate_V1.csv`, `trades_gate_V2.csv`, `trades_gate_V3.csv`, `trades_gate_V4.csv`; run logs: `rotation-ema-vix-gate-run.log` = first run on the old window, `rotation-ema-vix-gate-run2.log` = corrected run)

## Verdict

| Variant | Overall (corrected) | As-published | Sharpe | Max DD | Test | Gates | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| V0 flat H3 (baseline) | **+270.3%** | +185.9% | 1.60 | −21.1% | +73.3% | 2/3 | baseline |
| V1 Rotation gate | +267.6% | +195.4% | 1.63 | −20.4% | +79.0% | 2/3 | **PASSES the gate but is NOT an improvement over flat H3** |
| V2 EMA 9/21 gate | +235.4% | +160.0% | 1.49 | −21.4% | +70.1% | 2/3 | **FAILS the gate — test consistency** |
| V3 Tiered VIX gate | +221.9% | +155.7% | 1.45 | −21.1% | +55.0% | 2/3 | **FAILS the gate — test consistency** |
| V4 Combined (V1+V2+V3) | +234.8% | +157.5% | 1.43 | −21.4% | +68.5% | 2/3 | **FAILS the gate — test consistency** |

Benchmarks: SPY +111.2%, Sharpe 1.24, maxDD −18.8%; QQQ +145.6%, Sharpe 1.14, maxDD −22.8%.
Test benchmarks: SPY +28.2%, Sharpe 0.88, maxDD −18.8%; QQQ +29.7%, Sharpe 0.73, maxDD −22.8%.

**None of the four inputs earns adoption as a gate on H3. Stay flat H3; the paper trade is unchanged.** V1 is the closest — it passes the gate and survives single-trade sensitivity on the corrected window — but it does not beat flat H3 (+267.6% vs +270.3%), improves maxDD by only 0.7pp (bar: 2pp), and its robustness check is fragile (1/2, and the surviving alternate is a byte-identical duplicate). V2, V3 and V4 all pass the overall gate but fail test consistency: every one of them trails QQQ in Jan–Oct 2025, the test period's first sub-slice.

## 0. The window bug — why two sets of figures exist

Sibling test #27 found a bug in the shared evaluation after this test's first run: `evaluate()` re-applies `slice_norm` to the already window-aligned blended (80/20) curve, dropping the first 188 sessions — so all blended "overall", "tune" and "G1" figures in tests #15 (H3), #17 (S1–S5) and #21 (G-H3) are measured from 2023-07-06, not 2022-10-03, while the benchmarks are measured from 2022-10-03. Corrected flat H3: overall **+270.3%** (not +185.9%), tune **+112.9%** (not +64.3%), G1 **+44.6%** (not +11.7%), without-MU **+178.0%** (not +114.6%), Sharpe 1.60 (not 1.57). Pure-sleeve figures, all test-period figures, and G2/G3 are unaffected; maxDD unchanged. No prior verdict flips.

This test uses the **corrected evaluation** (`norm_curve` — rescale only, no re-slicing — adopted from test #27's script). Validation, both paths, asserted in the script:
- Old path: V0 reproduces the as-published +185.9% (Sharpe 1.57, maxDD −21.1%) exactly; without-MU +114.6%, FAIL.
- Corrected path: V0 reproduces +270.3% (Sharpe 1.60, maxDD −21.1%), tune +112.9%, G1 +44.6%; without-MU +178.0%, FAIL.

The pre-registered design (variants, gates, verdict bar) is unchanged; only the evaluation function changed. Both figures are reported per variant above for comparability. All verdicts in this report are on the **corrected** window.

## 1. What was tested

The question (Ani, 2026-11-08): "i feel like you haven't accounted for everything we talked about like rotations, vix levels, fear in the market and emas." Honest state at the time: the live H3 grade engine carries NONE of these as a direct decision input. Rotation exists only as a half-vote analyst inside the grades and in the morning rotation check; VIX / market fear are not in the engine at all; the technical analyst uses 21/50 EMAs, not her 9/21; the 9/21 reclaim system was the superseded system (tested, all variants failed).

**Pre-registered spec (fixed before running; the evaluation correction in §0 is the only change, and it does not alter the design):**
- Selection FIXED: H2 grade system — entry at A/A+ only, exit anything below A at resets, reset every 20 sessions on the backtest anchor grid (2022-10-03), park SPY when flat. No-sentiment replication (A+ never fires). 56-name universe (54 tradeable), yfinance prices, EDGAR facts, window 2022-10-03–2026-11-06, $10k, 7.5 bps/side. Panels and evaluation reused verbatim by importing the sizing-rules script as a module.
- **V0** baseline: flat H3 (80% SPY / 20% H2 sleeve, single top-conviction A name, flat sizing).
- **V1 rotation gate:** no NEW buys when the candidate's side is out of favour — its side's 60-session residual return vs the other side < 0, using the rotation analyst's own machinery (AI vs software basket residuals). Names with no side are unaffected. Candidate filter with fall-through: if the top A candidate's side is out of favour, the highest-conviction remaining in-favour A name is bought instead (recorded); if none is in favour, park SPY. Exits unchanged. SPREAD NaN (first ~60 sessions) → no block.
- **V2 EMA gate (her 9/21 lens):** new buys only when the candidate's close is above its 9 EMA AND its 9 EMA is above its 21 EMA (daily, point-in-time, EMAs built exactly like the technical analyst's E21, on unadjusted closes). Candidate filter with fall-through. Exits: a holding whose grade falls below A is sold ONLY when its close is below its 9 EMA; if the grade falls below A but the price is still above the 9 EMA, HOLD and re-evaluate at the next reset (recorded as an exit block).
- **V3 tiered VIX gate:** VIX close > 20 → no new buys at that reset (market-wide block, park SPY); VIX close > 30 → also hold through sells (recorded as an exit block). VIX = ^VIX index closes from `data/vix_close.csv`, verified against a fresh yfinance ^VIX pull at 9 dates (exact match). No VIXY or other proxy was substituted.
- **V4 combined:** V1 + V2 + V3 (candidate must be in-favour AND pass the 9/21 EMA test; VIX > 20 blocks all buys; exit requires grade < A AND close < 9 EMA AND VIX ≤ 30).
- Walk-forward: tune 2022-10-03–2024-12-31, test 2025-01-02–2026-11-06 unseen. Pass only if it passes the gate on the test period AND overall.
- Gate (same as before): beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods (G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24, G3 2025-10-27–2026-11-06), max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY. Sub-period benchmarks: G1 SPY +32.2% / QQQ +51.1%; G2 SPY +46.4% / QQQ +54.8%; G3 SPY +8.5% / QQQ +5.0%; Jan–Oct 2025 SPY +16.9% / QQQ +21.4%.
- Verdict rule (fixed in advance): a variant QUALIFIES as an improvement over flat H3 ONLY if it passes the gate (test AND overall) AND survives single-trade sensitivity AND (beats flat H3 on overall return OR improves maxDD by at least 2pp without losing overall return vs flat H3).
- Single-trade sensitivity (splice method): the largest trade's holding window is replaced by parking in SPY; validated on the baseline on both paths (§0).
- SNDK case study: the sleeve never held SNDK under flat H3 (it held MU throughout), so the sleeve P&L cannot show the SNDK whipsaw. The per-name SNDK recommendation sequence is simulated separately under each variant (§3).
- Robustness (only for a variant that passes): nearby thresholds — EMA 10/20, VIX 18/22 and 28/32, rotation window 40/80 sessions.

Relation to sibling test #27 (sentiment gate, running concurrently): #27 uses a BINARY stress condition (VIX > 25 OR QQQ below 200-day OR SPY −5% in 20 sessions) on entries and/or exits. This test does not duplicate it: V1 is a rotation-side gate, V2 is the 9/21 EMA lens, V3 is a TIERED VIX gate (20/30, distinct thresholds and exit semantics), V4 is the combination. V3 overlaps #27's stress definition in spirit — that is fine, and the two tests agree (see §5).

## 2. Results in detail

### V1 — rotation gate: +267.6%, Sharpe 1.63, maxDD −20.4%, test +79.0%, gates 2/3

| | Overall | Tune | Test |
|---|---:|---:|---:|
| Total | +267.6% | +104.5% | +79.0% |
| Sharpe / maxDD | 1.63 / −20.4% | 1.87 / −11.5% | 1.44 / −20.4% |
| Gate legs | beats both, 2/3, DD ok, Sharpe ok → PASS | 3/3 | 2/2 sub-slices, DD ok, Sharpe ok → PASS |

G1 +39.0% (beats SPY +32.2%, misses QQQ +51.1% — the only sub-period any variant misses), G2 +87.5%, G3 +40.7%. Test sub-slices 2/2: Jan–Oct 2025 +25.9% (beats QQQ +21.4%), G3 +40.7%. 9 trades, win 67%, avg win +43.3%, avg loss −7.1%, avg hold 84 d, 99.9% invested, friction drag 1.0pp. 0 blocked entries, **3 fall-throughs** (KLAC→COP 2022-10-03, LRCX→NEE 2022-11-29, META→LLY 2025-03-25), 0 exit blocks.

Trades: COP +13.3% (40 d), NEE −8.4%, KLAC −10.2%, AVGO +33.4%, ANET +39.3%, NVDA +120.1% (300 d), LLY −2.8%, META +22.1%, KLAC +31.9%. Open: MU (entered 2025-10-14, +269.3% unrealised).

Without largest trade (MU): overall +176.0%, test +34.4%, **PASS=True** — V1 survives sensitivity on the corrected window (on the old window it failed: +121.7%).

**Verdict: PASSES the gate but is NOT an improvement over flat H3.** It passes the gate and survives sensitivity, but +267.6% does not beat flat H3 (+270.3%) on overall return, and maxDD improves by only 0.7pp (−20.4% vs −21.1%, bar: 2pp). Not a candidate. Note the gate churned MORE, not less (9 trades vs flat's 6): the fall-throughs to lower-conviction names cost return early (NEE −8.4%, KLAC −10.2% in the first year), and the gate never blocked an entry outright.

### V2 — EMA 9/21 gate: +235.4%, Sharpe 1.49, maxDD −21.4%, test +70.1%, gates 2/3

| | Overall | Tune | Test |
|---|---:|---:|---:|
| Total | +235.4% | +96.3% | +70.1% |
| Sharpe / maxDD | 1.49 / −21.4% | 1.75 / −11.5% | 1.29 / −21.4% |
| Gate legs | beats both, 2/3, DD ok, Sharpe ok → PASS | 3/3 | 1/2 sub-slices → **FAIL** |

G1 +44.0% (misses QQQ +51.1%), G2 +65.0%, G3 +40.7%. Test sub-slices 1/2: Jan–Oct 2025 +19.7% vs QQQ +21.4% — **misses by 1.7pp**; G3 +40.7% beats. 6 trades, win 100%, avg win +23.2%, avg hold 120 d, 96.0% invested, friction drag 0.8pp. **2 blocked entries** (KLAC 2022-10-03, META 2025-04-23), 1 fall-through (AVGO→GE 2023-04-25; GE +3.2% in 20 d), **2 exit blocks** (ANET 2024-01-11 grade B, NVDA 2025-03-25 grade C — both held through and sold later at a profit: ANET +50.0%, NVDA +19.7%).

Trades: KLAC +13.7%, GE +3.2%, AVGO +20.8%, ANET +50.0%, NVDA +19.7%, KLAC +31.9%. Open: MU (entered 2025-10-14, +269.3% unrealised).

Without largest trade (MU): overall +151.8%, test +27.7%, FAIL.

**Verdict: FAILS the gate — test consistency only.** The overall gate passes; the failure is Jan–Oct 2025 alone. Note the split inside V2: the EMA *exit* rule worked (both delayed exits sold later at a profit, and it fixed the SNDK whipsaw — §3), but the EMA *entry* filter cost more than the exit rule saved: it blocked the first KLAC entry (Oct 2022) and the META entry (Apr 2025), and fell through to GE.

### V3 — tiered VIX gate: +221.9%, Sharpe 1.45, maxDD −21.1%, test +55.0%, gates 2/3

| | Overall | Tune | Test |
|---|---:|---:|---:|
| Total | +221.9% | +106.9% | +55.0% |
| Sharpe / maxDD | 1.45 / −21.1% | 1.89 / −11.5% | 1.08 / −21.1% |
| Gate legs | beats both, 2/3, DD ok, Sharpe ok → PASS | 3/3 | 1/2 sub-slices → **FAIL** |

G1 +40.6% (misses QQQ +51.1%), G2 +72.6%, G3 +32.2%. Test sub-slices 1/2: Jan–Oct 2025 +15.9% vs QQQ +21.4% — **misses by 5.5pp**; G3 +32.2% beats. 7 trades, win 71%, avg win +40.7%, avg loss −12.3%, avg hold 94 d, 86.3% invested, friction drag 1.0pp. **7 blocked entries**, all VIX > 20 at a reset: 2022-10-03 (VIX 30.1), 2022-10-31 (25.9), 2022-11-29 (21.9), 2022-12-28 (22.1), 2025-05-21 (20.9), 2025-06-20 (20.6), 2025-10-14 (20.8). **0 exit blocks** — VIX never exceeded 30 at a reset where a below-A holding needed selling (VIX > 30 on 63 sessions in the window, none coinciding with a reset exit).

Trades: KLAC −10.2%, AVGO +33.4%, ANET +39.3%, NVDA +120.1%, META +1.4%, KLAC +9.5%, SNDK −14.3%. Open: MU — entered **2025-12-10**, +161.9% unrealised.

Without largest trade (MU, entered 2025-12-10): overall +158.0%, test +24.2%, FAIL.

**Verdict: FAILS the gate — test consistency.** The mechanism is visible in the trade list: the most expensive block was the MU entry on 2025-10-14 (VIX 20.81 — 0.8 points over the line). The sleeve entered MU two months late, on Dec 10, at a higher price (+161.9% instead of +269.3%). A hairline VIX threshold cost the single biggest trade. And the sleeve *did* take the SNDK whipsaw trade (−14.3%) because VIX was calm at the SNDK resets (§3).

### V4 — combined: +234.8%, Sharpe 1.43, maxDD −21.4%, test +68.5%, gates 2/3

| | Overall | Tune | Test |
|---|---:|---:|---:|
| Total | +234.8% | +97.9% | +68.5% |
| Sharpe / maxDD | 1.43 / −21.4% | 1.81 / −11.5% | 1.17 / −21.4% |
| Gate legs | beats both, 2/3, DD ok, Sharpe ok → PASS | 3/3 | 1/2 sub-slices → **FAIL** |

G1 +45.2% (misses QQQ +51.1%), G2 +57.0%, G3 +46.3%. Test sub-slices 1/2: Jan–Oct 2025 +13.9% vs QQQ +21.4% — **misses by 7.5pp**, the worst of the four; G3 +46.3% beats. 4 trades, win 100%, avg win +30.2%, avg hold 155 d, 84.4% invested, friction drag 0.7pp. **8 blocked entries** (all VIX-entry), 1 fall-through (KLAC→AVGO 2023-01-27), **3 exit blocks** (ANET 2024-01-11, NVDA 2025-03-25, SNDK 2025-12-10 — all EMA).

Trades: AVGO +41.4%, ANET +50.0%, NVDA +19.7%, KLAC +9.5%. Open: SNDK (entered 2025-11-11, +207.5% unrealised — the EMA hold-through, §3).

Without largest trade (SNDK, +207.5%): overall +148.2%, test +24.9%, FAIL.

**Verdict: FAILS the gate — test consistency.** Combining the gates compounded the costs: fewest trades, lowest time invested (84.4%), worst Jan–Oct 2025. The gates do not stack; they filter each other out of the market.

## 3. SNDK case study — the whipsaw under each variant

Per-name SNDK recommendation sequence (separate from sleeve P&L; the sleeve never held SNDK under flat H3). V0 asserted to reproduce Buy 2025-11-11 $271.58 / Sell 2025-12-10 $232.86 (−14.4%) / Buy 2026-01-09 $377.41. Rotation spread at the three resets: Nov 11 +0.327 (AI in favour), Dec 10 +0.148 (in favour), Jan 9 −0.012 (out of favour — barely). VIX at the three resets: 17.28 / 15.77 / 14.49 — all calm.

| Variant | Nov 11 buy | Dec 10 sell | Jan 9 buy | Resulting sequence |
|---|---|---|---|---|
| V0 flat H3 | Buy $271.58 | Sell $232.86 (−14.4%) | Buy $377.41 | Whipsaw; open +121.3% ($835.06) |
| V1 rotation | Buy $271.58 | Sell $232.86 (−14.4%) | **Blocked** (AI out of favour, SPREAD −0.012) | Re-buy Feb 9 $583.40; open +43.1% — worse: missed $377→$583 |
| V2 EMA | Buy $271.58 | **Hold-through** (close $232.86 still above 9 EMA) | — (still holding, grade back to A) | One trade; open **+207.5%** — whipsaw avoided |
| V3 VIX | Buy $271.58 | Sell $232.86 (−14.4%) | Buy $377.41 | Identical to V0 — VIX never fired at a SNDK reset |
| V4 combined | Buy $271.58 | **Hold-through** (EMA) | — (still holding) | One trade; open **+207.5%** — same as V2 |

Three points:
- **The EMA exit rule is the only gate that fixed the whipsaw.** Holding through the Dec 10 grade drop because the price was still above its 9 EMA turned −14.4% + rebuy into a single +207.5% hold. But it fired only twice in the whole sleeve history (ANET, NVDA — both profitable delays), and V2/V4 still fail the gate overall. It is an observation, not a candidate — and per the pre-registered design, no post-hoc variant ("EMA exit only, no entry filter") is run here; that would be a new pre-registered test if Ani wants it.
- **The rotation gate made the SNDK sequence worse.** It did not prevent the sell; it blocked the Jan 9 rebuy on a spread of −0.012 — essentially a coin flip at the threshold — and the re-entry came a month later at $583.40, 55% higher. A hard side gate is fragile at the boundary.
- **The VIX gate never touched SNDK.** VIX was 17.3 / 15.8 / 14.5 at the three resets; the Nov 4–6 crash fell between resets. Same sampling problem as test #27: a gate checked only every 20 sessions cannot see a 3-day mid-cycle crash. Any future fear/stress gate would need to be evaluated daily (or at the event), not at resets.

## 4. Robustness

Only V1 passes, so only V1 gets a robustness check:

| Alternate | Overall | Test | Gate | Without-top | Survives |
|---|---:|---:|---|---:|---|
| Rotation window 40 | +267.6% | +79.0% | PASS | PASS | yes |
| Rotation window 80 | +243.1% | +73.3% | PASS | FAIL | no |

**1/2 survive — FRAGILE.** And the surviving alternate is not independent evidence: the 40-session spread produced byte-identical results to the 60-session base (overall 2.6764171950839097 in both cases) — the spread sign was the same at every decision reset, so the gate made identical decisions. The only genuinely different alternate (80 sessions) passes the gate but fails single-trade sensitivity. V2/V3/V4: robustness skipped (do not pass).

## 5. What this means

**Stay flat H3. None of the four inputs — rotations, VIX levels, market fear, her 9/21 EMAs — improves H3 when added as a gate.** The paper trade is unchanged. The honest accounting for Ani's question:
- Rotations (V1): passes the gate and survives sensitivity, but does not beat flat H3 and is fragile. The rotation analyst's half-vote and the morning rotation check stay as context, not as a gate.
- VIX / fear (V3): fails the gate outright. A hairline threshold (VIX 20.81 vs the 20 line) cost the MU entry and two months of the biggest trade. Consistent with test #27 (S1/S2/S3 pass the gate but fail sensitivity; V3 fails the gate) — VIX gating does not improve H3 by either construction.
- Her 9/21 EMAs (V2): fails the gate on test consistency by 1.7pp in Jan–Oct 2025. The exit half of the rule is the one piece in this whole test that demonstrably fixed a real mistake (the SNDK whipsaw), but the entry half cost more than the exit half saved.
- Combined (V4): the worst Jan–Oct 2025 of the four. The gates compound each other's costs.

What survives: flat H3 (+270.3% corrected, Sharpe 1.60, maxDD −21.1%) remains the live strategy, still single-trade dependent (without MU it falls to +178.0% and fails — §0). The next candidate direction, already offered after #27 and unanswered, is a **daily-evaluated** stress / AI-basket-level stress leg — the reset-sampling problem (§3) is now confirmed by two tests, and it is the one structural gap these gates could not address.

## 6. Reproducibility

- Script: `rotation-ema-vix-gate-test-2026-11-08.py` (pre-registered spec in the header; CORRECTION note added before the variants were re-run; baseline asserted on both the old and corrected paths; SNDK V0 sequence asserted before any gated sequence is reported).
- Results: `rotation_ema_vix_gate_results.json` (per-variant records incl. `as_published_overall`, blocked entries, fall-throughs, exit blocks, SNDK sequences, robustness).
- Trade logs: `trades_gate_V1.csv`, `trades_gate_V2.csv`, `trades_gate_V3.csv`, `trades_gate_V4.csv` (closed trades; open positions: V1/V2/V3 MU, V4 SNDK).
- Logs: `rotation-ema-vix-gate-run.log` (first run, old window — preserved for the as-published comparison), `rotation-ema-vix-gate-run2.log` (corrected run — the numbers in this report).
- VIX: `data/vix_close.csv` (^VIX index closes, verified against a fresh yfinance ^VIX pull at 9 dates, exact match). EMAs: causal ewm (adjust=False) on unadjusted closes, same construction as the technical analyst's E21. Rotation spread: 60-session AI-minus-software residual sum from the sizing-rules engine (SPREAD), with 40/80-session alternates for robustness.
- Nothing in this test touches the dashboard, the paper trade, `grades.json`, `grade_markers.json`, or `grade_actions_history.json`.
