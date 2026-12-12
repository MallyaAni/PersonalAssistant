# R4 Robustness Check — Does the First Pass Survive?
**Date run:** 2026-11-08 · **Starting capital:** $10,000 · **Costs:** 7.5 bps/side, no slippage/tax
**Test window:** 2022-10-03 to 2026-11-06 (1,029 trading days; signals from 2022-01-03, 200-day warm-up)
**Script:** `r4-robustness-check-2026-11-08.py` in this folder · **Trade logs:** `trades_robust_A10.csv` … `trades_robust_E20.csv` in this folder · **Results JSON:** `r4_robustness_results.json`
**Data:** yfinance daily closes 2022-01-03..2026-11-06, 55 tickers, saved under `data/prices/` (re-verified: SPY $685.24 on 2025-10-27 → $735.29 on 2026-11-06, QQQ $628.09 → $656.10, matching the dashboard exactly). C02 baseline reproduced exactly (+708.7%, Sharpe 1.25, maxDD −51.8%, 11 trades) before any new variant was run.
**Engine:** copied verbatim from `regime-vol-scaled-test-2026-11-08.py`, with `run_rv` parameterised (target_vol, floor, regime_mode) and `regime_at` parameterised (both / spy_only / both_calm). No other changes.

## Verdict first — R4's pass is FRAGILE. It does not survive the robustness check.

| Verdict-rule leg (fixed in advance) | Result | Needed |
|---|---|---|
| Nearby-parameter variants (A+B+C1+C2, excl. R4 repro and R3 control) passing the **overall** gate | **3 of 7** (A20, B00, C1) | ≥ 4 |
| Alternate splits where R4 passes the test gate | **1 of 2** (D1 passes, D2 fails) | ≥ 1 |
| **Candidate to paper-trade forward** | **NO** | both legs |

The second leg is met; the first is not. Under the rule agreed in advance, **R4 is judged a lucky pass, not a system. Default stays 100% SPY/QQQ. Do not trade R4 live, do not paper-trade it forward as a candidate, and do not re-tune parameters to rescue it** — that is exactly what this check was designed to prevent. The report below is the evidence, then it stops.

## 1. Results — all variants

Benchmarks, original split: SPY +111.2% overall, Sharpe 1.24, maxDD −18.8% (drawdown limit −23.8%); QQQ +145.6%, Sharpe 1.14, maxDD −22.8%. Test (2025-01-02–2026-11-06): SPY +28.2%, Sharpe 0.88, maxDD −18.8%; QQQ +29.7%, Sharpe 0.73, maxDD −22.8%. "Margin" = maxDD minus the −23.8% limit (overall) / test limit; positive = passes the drawdown leg.

| Variant | Overall | Gates | Max DD | Margin | Sharpe | Tune legs | Test | Test DD | Trades | Win % | Avg win / loss | Avg exposure | Friction drag | Overall gate | Full PASS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| A10 R4, target 10% | +309.5% | 2/3 | −23.8% | **−0.07pp** | 1.34 | 0/3 | +154.2% | −23.8% | 17 | 64.7% | +24.1% / −7.2% | 0.39 | 16.7pp | **FAIL — drawdown** | FAIL |
| **A15 R4 reproduction (15%)** | **+321.4%** | 2/3 | **−23.1%** | **+0.62pp** | 1.31 | 0/3 | +156.3% | −23.1% | 17 | 64.7% | +24.1% / −7.2% | 0.51 | 18.3pp | PASS | PASS |
| A20 R4, target 20% | +322.3% | 2/3 | −23.4% | +0.31pp | 1.27 | 0/3 | +163.8% | −23.4% | 17 | 64.7% | +24.1% / −7.2% | 0.61 | 18.3pp | PASS | PASS |
| A25 R4, target 25% | +333.7% | 2/3 | −24.3% | −0.54pp | 1.24 | 0/3 | +175.4% | −24.3% | 17 | 64.7% | +24.1% / −7.2% | 0.68 | 18.6pp | **FAIL — drawdown, Sharpe** | FAIL |
| B00 R4, floor 0% | +311.0% | 2/3 | −22.5% | +1.25pp | 1.32 | 0/3 | +150.0% | −22.5% | 17 | 64.7% | +24.1% / −7.2% | 0.48 | 18.2pp | PASS | PASS |
| B50 R4, floor 50% | +413.5% | 2/3 | −26.9% | −3.11pp | 1.29 | 0/3 | +214.4% | −26.9% | 17 | 64.7% | +24.1% / −7.2% | 0.62 | 21.3pp | **FAIL — drawdown** | FAIL |
| C1 regime SPY-only | +373.0% | 2/3 | −23.5% | +0.22pp | 1.41 | 0/3 | +154.9% | −23.5% | 18 | 55.6% | +26.5% / −3.8% | 0.52 | 21.8pp | PASS | PASS |
| C2 regime both + calm | +438.1% | 2/3 | −22.5% | +1.30pp | 1.16 | 1/3 | +116.7% | −20.9% | 41 | 48.8% | +12.0% / −4.4% | 0.54 | 52.8pp | **FAIL — Sharpe** | FAIL |
| C3 R3 control (no gate) | +316.8% | 2/3 | −18.6% | +5.12pp | 1.55 | 3/3 | +82.7% | −18.6% | 11 | 63.6% | +44.7% / −7.4% | 0.57 | 12.9pp | PASS | FAIL — test consistency |
| E10 R3, target 10% | +269.6% | 2/3 | −19.9% | +3.90pp | 1.51 | 3/3 | +78.2% | −19.9% | 11 | 63.6% | +44.7% / −7.4% | 0.43 | 10.8pp | PASS | FAIL — test consistency |
| E20 R3, target 20% | +375.4% | **3/3** | −18.0% | +5.72pp | 1.57 | 2/3 | +89.4% | −18.0% | 11 | 63.6% | +44.7% / −7.4% | 0.70 | 14.8pp | PASS | FAIL — test consistency |
| SPY buy-hold | +111.2% | — | −18.8% | — | 1.24 | — | +28.2% | −18.8% | — | — | — | — | — | benchmark | — |
| QQQ buy-hold | +145.6% | — | −22.8% | — | 1.14 | — | +29.7% | −22.8% | — | — | — | — | — | benchmark | — |

**Reproduction checks (exact):** A15 reproduces R4 (+321.4% / 1.31 / −23.1% / 17 trades) and C3 reproduces R3 (+316.8% / 1.55 / −18.6% / 11 trades) to the decimal. C02 baseline also reproduced exactly. The engine is the same one that produced the pass — the fragility is in the parameters, not in a coding difference.

## 2. Why the pass is fragile — the drawdown leg is a coin flip

The A-series is the cleanest demonstration. All four variants hold **the same 17 trades** (same win rate, same avg win/loss, same 50-day average hold); only the exposure scaling differs. Total return barely moves: +309.5% → +333.7% across target vols 10% → 25%. But the drawdown margin flips sign twice across that range:

- target 10% → margin **−0.07pp** (fails by seven hundredths of a point)
- target 15% (R4) → margin **+0.62pp** (passes)
- target 20% → margin **+0.31pp** (passes)
- target 25% → margin **−0.54pp** (fails)

The B-series does the same thing on the floor: floor 0% passes by +1.25pp, floor 50% fails by −3.11pp. C1 passes by +0.22pp. In other words, whether R4 "passes" is decided by ±0.5pp of drawdown noise around the −23.8% limit — well inside the difference that a slightly different drawdown definition (intraday vs close-to-close), one more year of data, or a different cost assumption would produce. A rule whose verdict changes when you move the target vol from 15% to 10% or 25% is not a rule you can trust with real money. The return is insensitive to the parameters; the pass/fail is not. That is the signature of a lucky pass, not a robust edge.

The Sharpe leg is nearly as thin in places: A25 fails Sharpe too (1.24 vs SPY's 1.24 — it does not clear the bar), and C2 fails the overall gate on Sharpe alone (1.16 vs 1.24) despite the highest total return in the grid (+438.1%).

## 3. The regime definitions do not rescue it

- **C1 (SPY-only regime)** passes both gates (+373.0%, Sharpe 1.41) — but its drawdown margin is **+0.22pp**, thinner than R4's. It is not a more robust R4; it is the same knife-edge with a different label. Adopting C1 because it happens to pass would be exactly the post-hoc parameter selection this check was run to prevent. It is reported, not adopted.
- **C2 (both + calm, VIXY below its 20-day average)** is the worst-behaved variant in the grid: 41 trades (vs 17), 36 regime exits (vs 6), 318 blocked entries, average hold 17 days, win rate 48.8%, and a **52.8pp friction drag** — the calm condition flips in and out of UP 243 MIXED days, churning the portfolio. It makes the most money (+438.1%) and still fails the gate on Sharpe (1.16). The calm condition adds churn, not safety. VIXY data was usable (full history in `data/prices/`), so the VIXY-based condition was used as specified, not the SPY-vol fallback.
- The regime gate's contribution remains what the R4 report found: a different trade path, not a demonstrated risk improvement. C1's 18 trades vs R4's 17 differ by one name; the drawdown is the same Jan–Apr 2025 window.

## 4. Alternate splits — 1 of 2, and the failure is the same leg again

R4 parameters exactly, different walk-forward splits:

| Split | Tune | R4 tune | Tune legs | Test | R4 test | Test benchmarks | Test subs beaten | Test maxDD vs limit | Test Sharpe | Test-gate PASS |
|---|---|---|---|---|---|---|---|---|---|---|
| **D1** tune 2022-10-03–2023-12-29 / test 2024-01-02–2026-11-06 | +23.6% | 0/3 | +242.3% | SPY +60.7%, QQQ +65.3% | 2/2 (G2 +179.3%, G3 +20.7%) | −23.1% vs limit −23.8% (**+0.7pp**) | 1.48 vs 1.15 | **PASS** |
| **D2** tune 2023-01-02–2025-06-30 / test 2025-07-01–2026-11-06 | +120.6% | 2/3 | +84.5% | SPY +20.7%, QQQ +20.7% | 2/2 (+50.5%, +20.7%) | −14.5% vs limit −13.9% (**−0.6pp**) | 1.95 vs 1.15 | **FAIL — drawdown** |

D1 passes, but on the same +0.7pp drawdown margin as the original test. D2 fails even though R4 beats both benchmarks by 64pp on the test period and posts a Sharpe of 1.95 — the test-period SPY drawdown was only −8.9% (a calm half-year), so the 5pp allowance gives a −13.9% limit and R4's −14.5% misses it by 0.6pp. The split test is 1–1, and both outcomes are decided by the drawdown leg within a point. There is no split on which R4 passes comfortably.

Note also that the tune period still does not corroborate the pass: original tune 0/3 legs, D1 tune 0/3 legs, D2 tune 2/3 legs. A rule that looks bad for two years, good for two years, and middling on a third split has not earned trust.

## 5. What IS robust — the vol-scaling drawdown fix (but not the consistency)

The E-series was run because R3 was the strongest mechanism in the R4 report. Its drawdown fix **does** survive parameter changes:

| Variant | Overall | Max DD | Margin | Sharpe | Gates | Tune legs | Test | Test sub-slices |
|---|---|---|---|---|---|---|---|---|
| E10 R3, target 10% | +269.6% | −19.9% | +3.90pp | 1.51 | 2/3 | 3/3 | +78.2% | Jan–Oct +13.1% (misses both), G3 +55.2% |
| C3 R3, target 15% | +316.8% | −18.6% | +5.12pp | 1.55 | 2/3 | 3/3 | +82.7% | Jan–Oct +14.1% (misses both), G3 +57.5% |
| E20 R3, target 20% | +375.4% | −18.0% | +5.72pp | 1.57 | **3/3** | 2/3 | +89.4% | Jan–Oct +15.5% (misses both), G3 +61.1% |

Across target vols 10% → 20%, the R3 drawdown stays −18.0% to −19.9% — 4 to 6 points inside the limit, with Sharpe 1.51–1.57 and tune legs 2–3 of 3. That is a robust mechanism: vol scaling cuts the drawdown at every nearby parameter, because it sizes down exactly when a holding's realised vol spikes. What it does **not** fix is test consistency: in Jan–Oct 2025 all three variants return +13.1% to +15.5%, missing SPY (+16.9%) by 1.4–3.8pp and QQQ (+21.4%) by 5.9–8.3pp, while crushing G3 (+55–61%). E20 even passes all 3 gate sub-periods overall and still fails the full gate on that one sub-slice. So vol scaling is worth keeping as a sizing rule for positions already owned — it is the only mechanism in the whole series whose risk benefit survives parameter changes — but the R3 family is not a tradable rotation system either, because it fails the same consistency leg at every target vol.

## 6. Single-trade dominance

The return in every passing variant rests heavily on one trade. APLD, entered 2025-06-02 at the Balanced Buy, exited 2025-11-21, **+107.7% over 121 days**, is the top trade in all seven R4-family variants (same 17-trade path) and in C1. Removing just that trade's leg factor (crude approximation — ignores exposure scaling and park returns during the trade, so indicative only):

| Variant | Overall with APLD | Overall without APLD (approx) | Still beats SPY/QQQ? |
|---|---|---|---|
| A15 (R4) | +321.4% | +102.9% | No — misses both |
| A20 | +322.3% | +103.3% | No — misses both |
| B00 | +311.0% | +97.9% | No — misses both |
| B50 | +413.5% | +147.2% | Marginally beats QQQ (+145.6%) |
| C1 | +373.0% | +127.7% | Beats SPY, misses QQQ |
| A10 / A25 | +309.5% / +333.7% | +97.2% / +108.8% | No |

The same concentration holds for the R3 family: SNDK +125.3% (Feb 18–Jul 17, 2026, 103 days) is the top trade, and without it C3 falls +316.8% → +85.0%, E10 → +64.0%, E20 → +111.0% (about SPY, misses QQQ). Every variant in this series that looks good rests on one or two trades. That is not, on its own, a failure — trend systems are supposed to be carried by a few big winners — but combined with the knife-edge drawdown margin it means the pass has no slack anywhere: remove one trade, or move one parameter, and it is gone.

## 7. Method — fixed in advance, and what was not changed

- **Grid:** exactly the pre-registered grid — A (target 10/15/20/25%), B (floor 0/25/50%), C1 (SPY-only regime), C2 (both + calm via VIXY below its 20-day average; VIXY data was usable, so the SPY-vol fallback was not used), C3 (R3 control), D (two alternate splits), E (R3 at 10%/20%). No variants added or dropped after seeing results.
- **Regime definitions:** "both" = SPY and QQQ above 200-day SMA; "spy_only" = SPY above 200-day only (MIXED never occurs: 888 UP / 141 DOWN / 0 MIXED days); "both_calm" = both above AND VIXY close below its 20-day average (645 UP / 141 DOWN / 243 MIXED days — the calm condition is what creates the extra MIXED days and the churn). DOWN = SPY below its 200-day in all modes. First 11 window days have no valid SMA200 and are treated as DOWN, as before.
- **Vol scaling:** exposure = min(1.0, target / 20-day realised vol of current holding, annualised), floor as stated, recomputed at Friday closes only, remainder in SPY. While flat, 100% SPY park, exposure reset to 1.0. Entry/exit costs on the rotation leg only; weekly rebalancing pays 7.5 bps on |Δexposure|.
- **Verdict rule (fixed in advance):** candidate to paper-trade forward ONLY if ≥ 4 of the 7 nearby variants (A10/A20/A25/B00/B50/C1/C2) pass the overall gate AND R4 passes the test gate on ≥ 1 alternate split. Result: 3 of 7 and 1 of 2 — the first leg fails, so the verdict is FRAGILE regardless of the second leg.
- **What was not done:** no parameter was re-tuned after seeing results; C1 was not adopted despite passing both gates (margin +0.22pp, thinner than R4); no variant was added to reach 4 of 7; no split was added to reach 2 of 2. The check stops here, as instructed.
- **Costs, window, benchmarks:** $10,000, 7.5 bps/side, no slippage/tax, no look-ahead, entry/exit at signal close, Balanced Buy trigger, weekly-21 EMA exit, tie-break fixed highest 20-day momentum, single position, park SPY. Benchmarks are Adj Close total return. Signals are the same recomputed proxy as the sweep (trendline gate omitted, as documented in the decisive test).

## 8. Recommendation

**R4's pass was a lucky pass. Stay 100% SPY/QQQ. Do not trade rotation live, do not paper-trade R4 forward as a candidate.**

The pass fails the robustness check on the leg that matters: only 3 of 7 nearby parameter choices still pass the overall gate, and the drawdown margin flips sign across target vols 10% → 25% and floors 0% → 50%. It passes one alternate split by 0.7pp and fails the other by 0.6pp, both times on the drawdown leg. The tune period never corroborates it (0/3, 0/3, 2/3 across the three splits). And the return rests on a single APLD trade — without it, R4 falls below both benchmarks.

Two findings are worth keeping, neither of which is a tradable system:

1. **Vol scaling genuinely fixes drawdown, robustly.** R3 at target vols 10/15/20% holds maxDD −18.0% to −19.9% with Sharpe 1.51–1.57 at every nearby parameter. Keep it as a sizing rule for positions already owned — it is the only mechanism in the series whose risk benefit survives parameter changes.
2. **The regime gate adds nothing robust.** SPY-only passes on a +0.22pp margin; adding a calm condition churns the portfolio (41 trades, 52.8pp friction) and fails on Sharpe. The drawdown it was meant to gate was idiosyncratic single-name risk in an UP market, and no market-regime definition fixes that.

If testing continues, the next honest avenue is not another parameter of this family — it is the remaining untested family (put-selling, forward paper-tracking only, already started) or re-testing the fundamental gate with complete EDGAR filing history, since the yfinance gate was barely testable. Either way, the rotation engine itself has now failed a robustness check, and the default remains hold SPY/QQQ.

*End of report. Backtest only — no trades were placed, no orders, no positions changed.*
