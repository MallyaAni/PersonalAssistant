# Market-sentiment gate test — would a stress gate have helped H3?

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `sentiment-gate-test-2026-11-08.py`
(results JSON: `sentiment_gate_results.json`; trade logs: `trades_sentiment_S0.csv`,
`trades_sentiment_S1.csv`, `trades_sentiment_S2.csv`, `trades_sentiment_S3.csv`;
stress table: `stress_table_sentiment.csv`; VIX closes: `data/vix_close.csv`)

## 0. Pre-registration (written BEFORE running — nothing below was changed after seeing results)

**Question (Ani, 2026-11-08):** the H3 grade system does not consider market
sentiment — specifically the AI-crash regime (Nov 4–6, 2025 midterm-driven
selloff). The concrete case: the SNDK per-name signal bought Nov 11, 2025 at
$271.58, sold Dec 10, 2025 at $232.86 (−14.3%), rebought Jan 9, 2026 at
$377.41 (+62% from the sell). It sold low and bought back higher. Would a
market-sentiment gate have avoided that whipsaw and improved the system
overall?

**Fixed spec:**
- Window 2022-10-03–2026-11-06, 56-name universe (54 tradeable), $10,000,
  7.5 bps/side, 20-session resets anchored 2022-10-03, H2 equal-weight
  no-sentiment grades — **reused from `h3-paper-trading/grade_actions_history.json`,
  NOT recomputed**. 80% SPY / 20% sleeve (flat H3 baseline).
- Walk-forward: tune 2022-10-03–2024-12-31, test 2025-01-02–2026-11-06.
- **Stress at a reset** = ANY of (all point-in-time, from closes up to the
  reset): VIX close > 25; QQQ close below its trailing 200-day moving
  average; SPY down > 5% over the trailing 20 sessions. VIX = CBOE VIX index
  (^VIX) daily closes, fetched via yfinance; QQQ 200-day MA from cached
  QQQ closes (leg is False while fewer than 200 closes are available —
  affects only the first reset, 2022-10-03); SPY 20-session return from
  cached SPY Adj Close. If any gate input cannot be sourced point-in-time,
  the test stops rather than substituting a different input.
- **S0 baseline flat H3** — reproduced exactly as a control. NOTE, found
  during this test (§7): the as-published H3 figure (+185.9%) is measured
  from 2023-07-06, not 2022-10-03, because of a window bug in the shared
  evaluation. The CORRECTED true-window H3 is +270.3%. This test validates
  the engine against the as-published figure AND reports all variants on
  the corrected true window.
- **S1 entry gate:** no NEW sleeve buys at a reset when stress holds at that
  reset. Exits unchanged. If flat and no name passes, park in SPY.
- **S2 exit gate:** when the sleeve holds a name whose grade falls below A
  at a reset BUT stress holds at that reset, HOLD through instead of selling
  (re-evaluate next reset). Entries unchanged. The same rule is applied to
  the per-name SNDK sequence for the case study.
- **S3 both gates** (S1 + S2).
- **Verdict bar (the standard decision gate):** beat BOTH SPY and QQQ total
  return overall AND in at least 2 of 3 sub-periods (G1 2022-10-03–2023-12-29,
  G2 2024-01-02–2025-10-24, G3 2025-10-27–2026-11-06), max drawdown no worse
  than SPY by > 5pp, Sharpe at least as good as SPY. **Pass only if it
  passes on test AND overall.** Plus without-top-trade sensitivity (replace
  the largest trade's return with parking in SPY from entry — the variant
  must still pass to be a candidate). A variant that passes the gate but
  fails without-top-trade is NOT a candidate — reported as such. The splice
  sensitivity method is validated first by reproducing the known H3
  without-MU figure (+114.6% as-published window, FAIL) on the S0 baseline.
- **Robustness (only if a variant passes):** re-run the passing variant at
  nearby stress thresholds (VIX 20 / 30, SPY −3% / −8%, one at a time) and
  report whether the pass survives; a pass that survives only at one exact
  threshold is fragile — stated as such.
- **Case-study reporting:** for each variant, what happened to the SNDK
  Dec 10, 2025 sell (blocked? sold anyway? resulting SNDK trade outcome)
  and whether the Nov 11, 2025 buy would have been blocked — reported
  separately from the sleeve P&L, because the sleeve itself never held SNDK
  (it held MU throughout), so the sleeve-level P&L cannot show the SNDK
  loss.
- **Scope:** backtest only. The paper trade stays flat H3; no rule change
  follows from this test without Ani's explicit go-ahead. Report failures
  honestly; do not force a pass.

## 1. Verdict

**NO — a market-sentiment gate, as pre-registered, would not have helped.**

- **It does not avoid the SNDK whipsaw.** The SNDK per-name sequence is
  byte-identical under S0, S1, S2 and S3: buy Nov 11, 2025 at $271.58, sell
  Dec 10, 2025 at $232.86 (−14.4%), rebuy Jan 9, 2026 at $377.41 (open,
  +121.3% unrealised to Nov 6, 2026). Stress was False at all three resets
  (§4).
- **No variant is a candidate.** All three pass the gate but fail the
  without-top-trade sensitivity, and none survives robustness (§5).
  S1 is worse than flat H3 (−11.0pp overall); S3 is worse (−4.8pp); S2 is
  better (+5.9pp) but the entire gain is a single NVDA exit decision, and
  it still rests on the MU trade.
- **The paper trade stays flat H3.** No rule change follows from this test.

## 2. Results (corrected true window, 2022-10-03–2026-11-06)

Benchmarks (true window): SPY +111.2%, Sharpe 1.24, maxDD −18.8%;
QQQ +145.6%, Sharpe 1.14, maxDD −22.8%. Test benchmarks: SPY +28.2%,
Sharpe 0.88; QQQ +29.7%, Sharpe 0.73. G1 benchmarks: SPY +32.2%,
QQQ +51.1%. G2: SPY +46.4%, QQQ +54.8%. G3: SPY +8.5%, QQQ +5.0%.

| Variant | Overall | Sharpe | MaxDD | Tune | Test | Gates | Trades | Win | In | PASS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **S0 flat H3** | **+270.3%** | 1.60 | −21.1% | +112.9% | +73.3% | 2/3 | 6 | 100% | 99.9% | **PASS** |
| S1 entry gate | +259.3% | 1.60 | −20.2% | +106.9% | +73.0% | 2/3 | 5 | 80% | 88.2% | PASS gate |
| S2 exit gate | +276.2% | 1.61 | −21.4% | +112.9% | +76.0% | 2/3 | 5 | 100% | 99.9% | PASS gate |
| S3 both gates | +265.5% | 1.59 | −21.4% | +106.9% | +76.0% | 2/3 | 5 | 80% | 92.1% | PASS gate |

Sub-periods (G1/G2/G3): S0 +44.6% / +81.5% / +40.7% (beats both in G2, G3;
G1 beats SPY +32.2% but not QQQ +51.1%). S1 +40.6% / +81.2% / +40.7%.
S2 +44.6% / +84.3% / +40.7%. S3 +40.6% / +84.3% / +40.7%.
Test sub-periods (2025 Jan–Oct / G3): S0 +21.8% / +40.7%; S1 +21.7% /
+40.7%; S2 +23.8% / +40.7%; S3 +23.8% / +40.7%.

### Without-top-trade sensitivity (splice: largest trade replaced by parking in SPY)

| Variant | Largest trade | Without it: overall | Test | Gates | PASS |
|---|---|---:|---:|---:|---|
| S0 | MU 2025-10-14, open, +269.3% | +178.0% | +30.1% | 1/3 | **FAIL** |
| S1 | MU 2025-10-14, open, +269.3% | +169.7% | +29.9% | 1/3 | **FAIL** |
| S2 | MU 2025-10-14, open, +269.3% | +182.4% | +32.1% | 1/3 | **FAIL** |
| S3 | MU 2025-10-14, open, +269.3% | +174.4% | +32.1% | 1/3 | **FAIL** |

The sensitivity failure is not marginal: without MU every variant fails
overall consistency (1/3 — only G2 beats both) AND the test gate (0/2 test
sub-periods beat both; test Sharpe fails SPY). The gate pass rests on the
same single open trade at every threshold (§5). As-published-window
check: S0 without MU is +114.6% (reproduced exactly, FAIL) — the splice
method itself is validated; the corrected +178.0% is the same fact measured
on the true window.

### As-published window (2023-07-06 start) for comparability with tests #15/#17/#21

| Variant | Overall | Sharpe | MaxDD | Test |
|---|---:|---:|---:|---:|
| S0 flat H3 | +185.9% | 1.57 | −21.1% | +73.3% |
| S1 entry gate | +185.4% | 1.59 | −20.2% | +73.0% |
| S2 exit gate | +190.4% | 1.58 | −21.4% | +76.0% |
| S3 both gates | +190.4% | 1.58 | −21.4% | +76.0% |

These are the figures the prior pipeline would have reported. Note how the
bug HID the real differences: on the as-published window S1 looks only
0.5pp worse than flat; on the true window it is 11.0pp worse (the KLAC
entry delay, §3). Test-period figures are identical on both windows.

## 3. What the gate actually did

Stress fired at only **6 of 52 resets** (11.5%). Legs: VIX>25 at 3 resets,
QQQ below 200-day at 5, SPY −5%/20d at 2 (some resets fire multiple legs).
The six stressed resets: 2022-10-03, 2022-10-31, 2022-11-29, 2022-12-28,
2025-03-25, 2025-04-23.

### S1 — entry gate (6 blocked entries)

| Reset | Top candidate (conv) | Legs fired |
|---|---|---|
| 2022-10-03 | KLAC (2.15) | VIX 30.1>25; SPY 20d −6.2% |
| 2022-10-31 | KLAC (2.12) | VIX 25.9>25; QQQ 277.95 < 200d 314.17 |
| 2022-11-29 | LRCX (2.30) | QQQ 280.57 < 200d 306.23 |
| 2022-12-28 | KLAC (2.70) | QQQ 260.10 < 200d 300.26 |
| 2025-03-25 | META (2.02) | QQQ 493.46 < 200d 494.27 (by 0.17%) |
| 2025-04-23 | META (2.10) | VIX 28.5>25; QQQ 454.56 < 200d 491.75; SPY 20d −7.0% |

Effect: the first KLAC entry was delayed from Oct 3, 2022 ($30.52) to
Jan 27, 2023 ($38.64) — after a 26.6% run the gate sat out — and that trade
then LOST −10.2% (sold Apr 25, 2023 at $34.72) instead of gaining +13.7%.
That one delayed entry is the whole −11.0pp vs flat. The 2025 META blocks
were near-neutral: S1 parked in SPY Mar 25–May 21, 2025 instead of holding
META (+1.4%), then bought KLAC May 21 as flat H3 did. S1 win rate falls to
80% (4W/1L) and time invested to 88.2%.

### S2 — exit gate (2 held-through exits, both NVDA)

| Reset | Holding | Grade | Legs fired |
|---|---|---|---|
| 2025-03-25 | NVDA | C | QQQ 493.46 < 200d 494.27 (by 0.17%) |
| 2025-04-23 | NVDA | B | VIX 28.5>25; QQQ 454.56 < 200d 491.75; SPY 20d −7.0% |

Effect: NVDA (entered Jan 11, 2024) was held through the Mar–Apr 2025
tariff crash instead of being sold Mar 25 at $120.39, and sold May 21 at
$131.47. Trade +140.3% instead of +120.1%. The ENTIRE +5.9pp overall gain
vs flat is this one decision. The META trade disappears (NVDA was still
held Mar 25), and KLAC entered May 21 as in flat H3. No other exit in the
whole window was held through — the exit gate fired exactly twice in
52 resets.

### S3 — both gates

S1's delayed KLAC entry (−10.2%) plus S2's NVDA extension (+140.3%):
+265.5%, between S1 and S2, below flat. The 2025 META blocks never fired
in S3 because the sleeve was holding NVDA (not flat) at Mar 25 / Apr 23 —
so S3 blocked only the 4 late-2022 entries.

## 4. SNDK case study — the direct answer

Stress at the three SNDK resets (all point-in-time, closes up to the reset):

| Reset | VIX | QQQ vs 200d | SPY 20d | Stress? |
|---|---|---|---|---|
| 2025-11-11 (buy) | 17.28 | 621.57 vs 540.36 (+15%) | +3.14% | **No** |
| 2025-12-10 (sell) | 15.77 | 627.61 vs 548.89 (+14%) | +0.67% | **No** |
| 2026-01-09 (rebuy) | 14.49 | 626.65 vs 561.93 (+12%) | +1.24% | **No** |

Result — identical under S0, S1, S2, S3:

- Buy Nov 11, 2025 at $271.58 → sell Dec 10, 2025 at $232.86, net **−14.4%** (20 days).
- Rebuy Jan 9, 2026 at $377.41, open at window end, unrealised **+121.3%** to Nov 6, 2026.

**The Nov 11 buy would NOT have been blocked, and the Dec 10 sell would
NOT have been held through, under any variant.** The gate never fires
anywhere near the SNDK sequence.

Why: the AI crash was Nov 4–6, 2025 — it fell BETWEEN resets (Oct 14 and
Nov 11). By the Nov 11 reset the market had already calmed: VIX 17.3, QQQ
15% above its 200-day, SPY up 3.1% over 20 sessions. A stress test
consulted only at 20-session resets cannot see a 3-day crash that happens
mid-cycle. This is a sampling problem, not a threshold problem: no
threshold in §5 changes the SNDK outcome, because stress is False at those
resets under every threshold tried. (A gate evaluated DAILY, or a different
sentiment input, would be a different design — not tested here.)

For the record: the sleeve itself never held SNDK in any variant (it held
MU throughout from Oct 14, 2025), so the SNDK −14.4% never touches the
sleeve P&L. The whipsaw is a per-name-signal fact, not a paper-trade fact.

## 5. Robustness (nearby thresholds, one at a time)

Gate PASS (overall + test) and sensitivity PASS (without-top-trade):

| Variant | Base | VIX 20 | VIX 30 | SPY −3% | SPY −8% | Pass gate+sens. |
|---|---|---|---|---|---|---|
| S1 | PASS / FAIL | FAIL / FAIL (+221.5%) | PASS / FAIL | PASS / FAIL | PASS / FAIL | **0/4** |
| S2 | PASS / FAIL | PASS / FAIL (+258.1%) | PASS / FAIL | PASS / FAIL | PASS / FAIL | **0/4** |
| S3 | PASS / FAIL | PASS / FAIL (+248.0%) | PASS / FAIL | PASS / FAIL | PASS / FAIL | **0/4** |

The gate pass itself is fairly threshold-stable (S2/S3 pass the gate at all
4 nearby thresholds; S1 at 3/4 — VIX 20 blocks 9 entries and falls to
+221.5%, FAIL). But the without-top-trade sensitivity fails at EVERY
threshold for every variant. The pass is carried by the MU trade at every
threshold — **fragile by the pre-registered bar**.

## 6. Window bug in the prior pipeline — disclosure

While validating the S0 control, this test found that the shared
evaluation mislabels the window for every blended (80/20) variant.

**Mechanism.** `blend_curve()` slices the sleeve curve to the window
(2022-10-03 onward) and returns a 1,029-session curve. `evaluate()` then
calls `slice_norm(values, dates)`, which assumes full-length (1,217
session) input and slices `[start_idx:]` again — dropping the first 188
sessions (2022-10-03 to 2023-07-05). The blended curve is therefore
measured from **2023-07-06**, while the benchmarks it is compared against
are measured from 2022-10-03.

**How it was caught.** S0 and S1 have identical tune and G1 totals to 6
decimal places (0.643242 / 0.116592 on the old window) despite S1's KLAC
entry differing in Oct 2022–Apr 2023 — a difference that MUST show in the
tune window. It doesn't, because the effective window starts Jul 2023.
Direct check: the blended H3 curve is $10,000 at 2022-10-03, $12,954 at
2023-07-06, $37,030 at 2026-11-06. True overall = +270.3%; the reported
+185.9% is $37,030 / $12,954 − 1.

**Scope of the error.**
- Affected: blended (80/20) variants' **overall, tune and G1** figures in
  test #15 (H3), test #17 (S1–S5) and test #21 (G-H3). Their as-published
  figures understate the true-window figures (H3: +185.9% → +270.3%;
  tune +64.3% → +112.9%; G1 +11.7% → +44.6%; without-MU +114.6% →
  +178.0%).
- NOT affected: pure-sleeve figures (H2 +2,185.3% is a true-window
  figure — its evaluate call received full-length values); all
  **test-period** figures (test starts 2025-01-02, after the dropped
  window); G2 and G3 sub-periods; Sharpe/maxDD are also Jul-2023-based
  for the blended variants, but H3's maxDD is unchanged (−21.1% — the
  maximum drawdown occurred after Jul 2023) and Sharpe moves only
  1.57 → 1.60.
- The paper trade is **unaffected** (forward from Nov 9, 2026, separate
  script, $10,000 notional).

**Does it change any prior verdict?** No verdict flips on the evidence in
hand: H3's gate PASS stands on the corrected window (overall +270.3% vs
SPY +111.2% / QQQ +145.6%; gates still 2/3 — G1 +44.6% beats SPY +32.2%
but not QQQ +51.1%; test unchanged; without-MU still FAILS, now on
consistency 1/3 and test subs 0/2 rather than on the total). The sizing
test's S1–S5 comparisons were all made on the same (buggy) window, so
their RELATIVE ordering is unaffected — but their absolute overall / tune /
G1 figures are understated and should not be quoted as Oct-2022 figures.
G-H3's +161.5% is likewise understated. The register's "Flat H3
benchmark: +185.9%" line should read **+270.3% (true window)**. This test
fixed the measurement in its own script (`norm_curve` in place of
`slice_norm` inside `evaluate`) and reports both windows; the earlier
scripts were NOT retro-edited — that is a separate decision for Ani.

## 7. Limitations and what was NOT tested

- The gate is consulted **only at resets** (every 20 sessions). A daily
  stress check, an intra-cycle exit rule, or a sentiment input from news /
  options flow would be a different design and was not tested.
- Stress is a blunt 3-leg OR (VIX / QQQ-200d / SPY-20d). No news-sentiment
  series, no put/call, no credit spreads, no AI-basket-specific stress
  (e.g. the neocloud basket's own drawdown) was tested — the AI crash was
  concentrated in AI names, and a basket-level leg might have fired where
  the market-level legs did not. That is a hypothesis for a future test,
  not a conclusion from this one.
- The Mar 25, 2025 QQQ leg fired on a 0.17% margin (493.46 vs 494.27).
  The S2 gain depends on that one knife-edge firing plus the Apr 23
  firing; at nearby thresholds the gate pass survives, but the S2 gain is
  still one decision.
- Only 6 stressed resets in 52 — the gate is rarely active, so the test
  has low power to distinguish "gate helps" from "gate got lucky twice".
  The NVDA extension is a single observation.
- Grades are the no-sentiment replication (A+ never fires). The repo's
  full system, with its sentiment analyst, grades differently — including
  IREN A/A+ in Jan 2026 — so these results describe OUR replication, not
  the repo's desk.

## 8. Recommendation

**Do not add a market-sentiment gate to H3.** The pre-registered version
does not avoid the SNDK whipsaw, does not beat flat H3 robustly, and no
variant survives the without-top-trade test. The paper trade stays flat
H3. Ani's underlying observation stands — the grade system has no
market-sentiment input — but this gate is not the fix for it. If she wants
to pursue it, the next test to pre-register would be a DAILY-evaluated
stress (or an AI-basket-level stress leg), since the failure here is
largely that a reset-sampled gate never sees a mid-cycle crash. That test
is not started.
