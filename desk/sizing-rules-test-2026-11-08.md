# Sizing-Rules Test — H3 Grade System (2026-11-08)

**Verdict: NO sizing rule beats flat H3 sizing. Stay with H3 as paper-traded (flat 80/20). Do not change the paper trade's sizing.**

- S1 (baseline H3, flat) reproduces exactly: **+185.9% overall, Sharpe 1.57, maxDD -21.1% — PASS**.
- S4 (conviction-scaled) passes the gate too (+183.3%) but **fails single-trade sensitivity** and is functionally identical to S1 (98.6% of S1's return) — **not a candidate**.
- S2 (vol-scaled), S3 (ATR), S5 (half-Kelly) all **FAIL**.
- Every sizing rule tested here gives up return for almost no drawdown improvement. The gate is won on total return, and all five variants already pass drawdown.

Paper only. No trades placed. Report + script:
`~/workspace/goals/daily-end-of-day-stock-analysis/files/sizing-rules-test-2026-11-08.md`
`~/workspace/goals/daily-end-of-day-stock-analysis/files/sizing-rules-test-2026-11-08.py`
Results JSON: `sizing_rules_results.json`. Trade logs: `trades_sizing_S1.csv` … `trades_sizing_S5.csv`.

## Question

Ani asked whether sizing should come from the grade/conviction ("backtest different things or use a ML model?") and approved **"backtest sizing rules first, then ML"**. This test answers the sizing half: given the H2 grade system's selection, does any sizing rule beat flat 20% sleeve sizing?

**Evidence rule (Ani, 2026-11-08):** trust ONLY the repo's grading logic. Nothing else the repo says is used as evidence — not its sizing-ladder sweep numbers, not its ridge-weight results, not its Sharpe/CAGR claims in code comments. The only repo-derived thing here is the grading logic itself (analyst votes, weights, veto, A/B/C letters, conviction), which WE validated on our universe in the grading test. Every sizing conclusion below comes from OUR OWN tests, judged by OUR gate.

## Method

- **Selection fixed for all variants:** H2 grade system — entry at A/A+ only, exit anything below A at resets, single position in the sleeve, tie-break highest conviction. No-sentiment replication (A+ never fires). 56-name universe (54 tradeable), yfinance prices, EDGAR facts, window 2022-10-03–2026-11-06, $10k, 7.5 bps/side, reset every 20 sessions on the backtest anchor grid, park SPY when flat. Reuses the grading test's replication exactly.
- **All variants are full portfolios: 80% SPY + sleeve, sleeve MAX 20% of the account.** The sizing rule decides how much of that 20% is actually invested vs parked in SPY.
- **S1 Baseline H3** — sleeve fully invested at 20% whenever holding an A name (flat sizing). Uses `run_grade` verbatim + `blend_curve`. Must reproduce +185.9% / Sharpe 1.57 / maxDD -21.1% exactly. It does.
- **S2 Vol-scaled sleeve** — invested fraction = min(1.0, 15% target vol / 20-day realised vol of the current holding, annualised), floor 0.25; remainder parked in SPY. Weekly Friday update; cost |Δf| × value on the change (the `run_rv` convention from the regime test — re-tested here on the grade system).
- **S3 ATR risk sizing** — position sized so a 2× ATR(14) stop loses 1% of the account: sleeve dollars = 0.01 × account × entry_px / (2 × ATR14), capped at the 20% sleeve max; i.e. f = min(1, 0.025 × entry_px / ATR14) (account value cancels). Size set only at entry; share count held until the next reset or exit (f drifts with prices).
- **S4 Conviction-scaled sleeve** — invested fraction = clamp(conviction / 2.5, 0.4, 1.0) at entry; share count held. This directly tests sizing from the grade/conviction — the question Ani asked.
- **S5 Half-Kelly sizing** — Kelly fraction f* = (p × (b+1) − 1) / b computed ONLY from the tune period's H2 closed trades (2022–2024); sleeve invested fraction = min(1.0, 0.5 × f*), fixed for the whole window. See Kelly section below.
- **New engine:** S2–S5 run on `run_sleeve`, a share-accounting sleeve engine (holding shares + SPY park shares) with the same selection as `run_grade` and the same leg-cost convention (each leg pays 7.5 bps on the dollars moved). Because selection is identical, **the trade list is the same for all five variants** (same 6 closed trades + open MU); only the dollars invested differ. Trade win rates etc. are therefore price-based and identical across variants — the portfolio totals are what the gate judges.
- **Walk-forward:** tune 2022-10-03–2024-12-31, test 2025-01-02–2026-11-06 unseen. A variant passes only if it passes the gate on the test period AND overall. Sub-periods G1/G2/G3 as in prior tests.
- **Gate (same as before):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY. Plus the single-trade sensitivity check for any passing variant (largest trade replaced by parking in SPY from entry — does the pass survive without it?).

## Benchmarks

| Period | SPY total | SPY Sharpe | SPY maxDD | QQQ total | QQQ Sharpe | QQQ maxDD |
|---|---|---|---|---|---|---|
| Overall 2022-10-03–2026-11-06 | +111.2% | 1.24 | -18.8% | +145.6% | 1.14 | -22.8% |
| Tune 2022-10-03–2024-12-31 | +65.1% | — | — | +89.8% | — | — |
| Test 2025-01-02–2026-11-06 | +28.2% | 0.88 | -18.8% | +29.7% | 0.73 | -22.8% |
| G1 2022-10-03–2023-12-29 | +32.2% | — | — | +51.1% | — | — |
| G2 2024-01-02–2025-10-24 | +46.4% | — | — | +54.8% | — | — |
| G3 2025-10-27–2026-11-06 | +8.5% | — | — | +5.0% | — | — |
| Test sub Jan–Oct 2025 | +16.9% | — | — | +21.4% | — | — |

## Results

### Headline table (full portfolio: 80% SPY + sleeve)

| Variant | Overall | Sharpe | maxDD | Calmar | Tune | Test | Gates | Test subs | Avg f | Friction drag | maxDD on $523k | PASS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **S1 Baseline H3 (flat)** | **+185.9%** | 1.57 | -21.1% | 1.75 | +64.3% | +73.3% | 2/3 | 2/2 | 1.00 | 0.43pp | $110,452 | **PASS** |
| S2 Vol-scaled | +100.7% | 1.34 | -19.9% | 1.16 | +45.1% | +38.2% | 2/3 | 1/2 | 0.37 | 0.61pp | $104,287 | FAIL |
| S3 ATR risk | +148.2% | 1.47 | -20.7% | 1.51 | +59.8% | +54.8% | 2/3 | 1/2 | 0.81 | 0.34pp | $108,268 | FAIL |
| **S4 Conviction-scaled** | **+183.3%** | 1.57 | -20.9% | 1.75 | +62.9% | +73.3% | 2/3 | 2/2 | 0.96 | 0.42pp | $109,293 | **PASS gate, FAILS single-trade** |
| S5 Half-Kelly | +131.7% | 1.42 | -20.1% | 1.42 | +50.4% | +53.8% | 2/3 | 1/2 | 0.61 | 0.21pp | $105,336 | FAIL |

All five variants: 6 closed trades, 100% win rate, avg win +39.9%, no losses, avg hold 126.7 sessions (median 100), % time invested 99.9% (sleeve essentially always holding an A name; park_days 0), open position MU +269.3% unrealised. Final value on $523k: S1 $1,495,014; S4 $1,481,863; S3 $1,298,135; S5 $1,211,792; S2 $1,049,682.

### Why each variant failed or passed

- **G1 is the failed sub-period for every variant** (best is S1/S4 at +11.7% vs QQQ +51.1% in G1). G2 and G3 are beaten by all five. So "gates 2/3" is the same for all — the gate is decided by the overall total and the test-period consistency leg.
- **S2 vol-scaled — FAIL.** Average invested fraction 0.37: the scaler sat at or near the 0.25 floor for most of the window, because the holdings' 20-day realised vol runs far above the 15% target (MU especially). It gave up 85pp of return vs S1 for 1.2pp of drawdown improvement (-19.9% vs -21.1%) and missed the final MU leg badly (G3 +15.7% vs S1 +40.7%). The mechanism that fixed drawdown in the regime test (R3) does NOT transfer: there the sleeve held many names and vol scaling cut exposure during the Jun–Aug 2026 crash; here the drawdown and the upside are both a single-name event, so cutting f cuts both symmetrically — and the gate is won on total return, not drawdown. Also fails test consistency: Jan–Oct 2025 +18.2% vs QQQ +21.4%.
- **S3 ATR risk — FAIL.** Passes the overall gate (148.2% beats QQQ by 2.6pp) but fails the test gate: Jan–Oct 2025 +19.5% vs QQQ +21.4% (miss 1.9pp). The ATR rule halves the MU position at entry (f = 0.50; ATR14 $9.36 on a $186.85 entry), and MU is the trade that carries the pass — halving it costs 37pp overall. Entry fractions: KLAC 0.65, AVGO 1.00, ANET 0.82, NVDA 0.85, META 0.67, KLAC 0.82, MU 0.50.
- **S4 conviction-scaled — PASSES the gate, but NOT a candidate.** +183.3%, test +73.3%, both test subs beaten — but it is S1 with a 4% average haircut. Conviction on every A entry is 2.02–2.82, so clamp(conviction/2.5) lands at 0.81–1.00, and MU — the trade that matters — enters at f = 1.00 (conviction 2.82). Sizing from conviction adds no information here: the conviction range across A entries is too narrow to differentiate the entries that matter, and the biggest winner already had the highest conviction. It passes the same way S1 does and fails the same way without MU (see below).
- **S5 half-Kelly — FAIL.** Overall +131.7% misses QQQ by 13.9pp; Jan–Oct 2025 +18.8% vs QQQ +21.4%. Halving every position halves the MU gain. Average f drifts to 0.61 (not 0.50) because the share count is held while MU appreciates. See Kelly section: the 0.50 itself is not a data-driven optimum.

### Kelly inputs (stated plainly)

Tune-period H2 closed trades (exited 2022–2024): **3 trades, all wins** — KLAC +13.7% (in 2022-10-03, out 2023-04-25), AVGO +33.4% (2023-04-25 → 2023-08-18), ANET +39.3% (2023-08-18 → 2024-01-11). Win rate **p = 1.0**, avg win **+28.8%**, **avg loss: none observed, b undefined**. With zero losses the Kelly fraction degenerates (f* → 1.0 in the limit), so **f* = 1.0, half-Kelly sleeve fraction = 0.50 fixed**. That 0.50 is essentially an arbitrary halving, not a data-driven optimum — three trades with no losses carry no information about the loss side. NVDA (entered 2024-01-11, exited 2025-03-25, +120.1%) is excluded: it was not closed in the tune period.

### Single-trade sensitivity (passing variants only)

Largest trade for every variant: **MU, entered 2025-10-14 at $186.85, +269.3% unrealised at window end, still open.**

| Variant | Without MU: overall | Without MU: test | Pass survives? |
|---|---|---|---|
| S1 Baseline H3 | +114.6% (was +185.9%) | +30.1% | **No — FAIL** (misses QQQ +145.6% overall) |
| S4 Conviction-scaled | +112.7% (was +183.3%) | +30.1% | **No — FAIL** |

Same qualification as H3 itself: the pass is not a parameter accident, but it is single-trade dependent. Only forward paper-trading can test whether the system finds the next MU. S4 does not fix this — it rides the same trade at the same size.

## Verdict

**Stay with H3 as paper-traded (flat 80/20). Do not change sizing.**

- No sizing rule improves on flat sizing. S2, S3 and S5 all fail the gate outright; S4 passes the gate but is a near-copy of S1 and fails the same single-trade check, so it is not a candidate sizing for the paper trade under the pre-registered rule (pass AND survive single-trade sensitivity).
- The lesson is structural, not a tuning miss: with a single-position sleeve, every sizing rule that cuts exposure also cuts the one trade that carries the return, while buying almost no drawdown improvement (all five variants pass the drawdown leg; maxDDs span only -19.9% to -21.1%). Sizing cannot fix single-trade dependence — only selection (finding the next MU) or diversification (more than one sleeve position) could, and neither is in this test's scope.
- **The paper trade is unchanged** — changing its sizing needs Ani's explicit go-ahead, and there is no basis for one here. The H3 paper trade continues as defined (flat 80/20, first forward reset Mon Nov 24, 2026).
- **Queued next family (approved): ML model test.** Per Ani's "sizing rules first, then ML": one small pre-registered ML variant, used only for sizing (not selection), walk-forward validated, same gate. The bar is now clear — it must beat flat H3, not vol scaling (vol scaling just failed here). The repo's ridge-fit lesson is cautionary: it looked better in-sample and failed walk-forward.

## Caveats and checks

- **S1 reproduces H3 exactly** (+185.9%, Sharpe 1.57, maxDD -21.1%; asserts in the script pass). S1/S4's test-consistency leg passes by only **0.4pp** in Jan–Oct 2025 (21.8% vs QQQ 21.4%) — thin, same as H3.
- **Trade-net convention, ~0.1pp:** S1's trade nets come from `run_grade` (park-transition legs); S2–S5's from `run_sleeve` ((out/in) × (1−cost)²). KLAC's net is +13.69% in S1 vs +13.61% in S2–S5; avg win +39.95% vs +39.85%. Immaterial, and the portfolio totals (what the gate uses) are computed from the value series in both engines.
- **Entry-grade column blank in the trade CSVs:** a pre-existing quirk of `attach_entry_grades` (also blank in `trades_grading_H2.csv`) — the exit row overwrites the entry row's grade in the lookup dict. Cosmetic only; every entry is grade A by construction (entry requires A/A+, A+ never fires without sentiment). Entry convictions are recorded in `f_entries` in the results JSON.
- **Friction is negligible for all variants** (0.21–0.61pp overall). S2 is highest (weekly resizing); S5 lowest. Sizing does not change the friction story.
- No variants were added or dropped after seeing results; no sizing formula was changed; no repo-reported numbers were used as evidence.
