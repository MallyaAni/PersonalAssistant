# Fundamental-Gated Test — a Different Rule Family
**Date run:** 2026-11-08 · **Starting capital:** $10,000 · **Costs:** 7.5 bps/side, no slippage/tax
**Test window:** 2022-10-03 to 2026-11-06 (1,029 trading days; signals from 2022-01-03, 200-day warm-up)
**Script:** `fundamental-gated-test-2026-11-08.py` in this folder · **Trade logs:** `trades_fundgated_F1.csv` … `trades_fundgated_F5.csv` in this folder · **Results JSON:** `fundamental_gated_results.json`
**Data:** yfinance daily closes 2022-01-03..2026-11-06, 55 tickers, saved under `data/prices/` (re-verified: SPY $685.24 on 2025-10-27 → $735.29 on 2026-11-06, QQQ $628.09 → $656.10, matching the dashboard exactly). Fundamentals fetched 2026-11-08 via yfinance quarterly + annual income statements, saved under `data/fundamentals/<TICKER>.json` (rows: Total Revenue, Gross Profit, Net Income).

## Verdict first — NONE PASS. Stay 100% SPY/QQQ. Do not trade rotation live.

| Variant | Overall total | Gates | Max DD | Sharpe | Tune rank / legs | Test total | PASS / FAIL |
|---|---:|---:|---:|---:|---:|---:|---|
| F1 Balanced + full fundamental gate, weekly-21 exit, park SPY | +170.3% | 1/3 | −54.4% | 0.79 | #4 / 0 of 3 | +84.6% | **FAIL — consistency, drawdown, Sharpe** |
| F2 Strong + full fundamental gate, weekly-21 exit, park SPY | +65.6% | 0/3 | −37.5% | 0.57 | #3 / 0 of 3 | +9.9% | **FAIL — everything** |
| F3 Balanced + neocloud-exclusion gate, weekly-21 exit, park SPY | +595.9% | 3/3 | −54.1% | 1.24 | #1 / 1 of 3 | +115.0% | **FAIL — drawdown, Sharpe (by 0.007)** |
| F4 Strong + neocloud-exclusion gate, weekly-21 exit, park SPY | +91.9% | 2/3 | −46.9% | 0.64 | #2 / 1 of 3 | −23.1% | **FAIL — total, drawdown, Sharpe** |
| F5 80% SPY / 20% F3 sleeve (best on tune only) | +183.9% | 2/3 | −18.3% | 1.48 | — | +47.8% | **FAIL — test consistency only (1 of 2 test sub-slices)** |
| SPY buy-hold (total, Adj Close) | +111.2% | — | −18.8% | 1.24 | benchmark | +28.2% | benchmark |
| QQQ buy-hold (total, Adj Close) | +145.6% | — | −22.8% | 1.14 | benchmark | +29.7% | benchmark |

**Decision gate (agreed in advance, same as before):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY. **A variant passes only if it passes that gate on the unseen test period (2025-01-02–2026-11-06) AND overall. No variant passes.** F5 is the closest any variant in the whole series has come: it passes the overall gate in full (return, consistency, drawdown, Sharpe) and passes return, drawdown and Sharpe on the test period — and fails only test consistency, missing QQQ in one test sub-slice by 4.2pp. That is not a pass, and the leg is not relaxed after seeing it.

## 1. Benchmarks per period

| Period | SPY total | SPY Sharpe | SPY maxDD | QQQ total | QQQ Sharpe | QQQ maxDD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Overall 2022-10-03–2026-11-06 | +111.2% | 1.24 | −18.8% | +145.6% | 1.14 | −22.8% |
| Tune 2022-10-03–2024-12-31 | +65.1% | 1.61 | −10.0% | +89.8% | 1.54 | −13.6% |
| Test 2025-01-02–2026-11-06 (unseen) | +28.2% | 0.88 | −18.8% | +29.7% | 0.73 | −22.8% |
| G1 2022-10-03–2023-12-29 | +32.2% | 1.49 | −10.0% | +51.1% | 1.67 | −11.2% |
| G2 2024-01-02–2025-10-24 | +46.4% | 1.34 | −18.8% | +54.8% | 1.25 | −22.8% |
| G3 2025-10-27–2026-11-06 | +8.5% | 0.65 | −8.9% | +5.0% | 0.33 | −14.8% |
| 2025 Jan–Oct 2025-01-02–2025-10-24 | +16.9% | 1.03 | −18.8% | +21.4% | 1.09 | −22.8% |

## 2. The fundamental gate — definition and coverage (the binding constraint)

Gate PASS requires **all** of: (a) trailing revenue growth > 0% vs prior trailing period, (b) trailing net income > 0, (c) gross margin (trailing) > 20%. Point-in-time only: the latest filing whose reporting lag has passed before the signal date governs — quarterly entries use quarter end + 45 days (10-Q lag), annual entries use fiscal-year end + 90 days (10-K lag). Quarterly TTM = sum of the last 4 quarters; prior TTM = the 4 quarters ending one quarter earlier (rolling windows shifted by one quarter). Annual = latest fiscal year vs prior fiscal year. **If no valid filing entry exists before the signal date, the gate is FAIL ("missing") — never a neutral placeholder, never current (2026) fundamentals judging a 2022 trade.**

Coverage, as fetched 2026-11-08:
- 50 of 56 tickers in the price universe have at least one valid gate entry. 6 have none and are therefore **never buyable** under the full gate: QQQ, VIXY, SPY, SCHD, XLE (ETFs — yfinance returns no financial statements for them) and **JPM** (banks do not report a Gross Profit line, so gross margin (c) cannot be computed; JPM is excluded by the gate's construction, not by a data error).
- **First valid entry for most tickers is the FY2023 filing, available Mar–Sep 2024** (earliest: SNPS/AVGO/AMAT Jan 29, 2024; latest: AAPL Dec 29, 2024; MU/COST Nov 29, 2024). Why so late: yfinance returns only the most recent 5–7 quarters, so quarterly TTM entries exist only for 2025–2026, and its annual statements carry a null earliest-year column for many names, so the first annual entry that has both a current and a prior fiscal year is FY2023 (vs FY2022 would need FY2021, which is not returned). **The full gate therefore could not be evaluated for 2022–early-2024 signals at all.** Those triggers count as "missing" and were not bought, exactly as the task specified.
- Consequence for F1/F2: they are effectively a **2024–2026 test, not a full-window test**. F1's first trade is SNPS on Feb 22, 2024; in G1 (2022-10-03–2023-12-29) F1 is parked in SPY the whole time and its G1 total (+32.2%) is exactly SPY's. F2's first trade is also Feb–Mar 2024. Any verdict on F1/F2 is a verdict on the gate *as yfinance can supply it*, not on the gate with a complete filing history. A re-test with a complete history (e.g. SEC EDGAR filings back to 2021) is the honest follow-up — see §6.

Trigger accounting (triggers counted only on days the portfolio is flat, so counts are path-dependent and not comparable across variants):

| Variant | Triggers (flat days) | Gate pass | Gate blocked | …of which missing data | …of which failed criteria |
|---|---:|---:|---:|---:|---:|
| F1 Balanced + full gate | 514 | 32 (6.2%) | 482 | 470 | 12 |
| F2 Strong + full gate | 172 | 11 (6.4%) | 161 | 158 | 3 |
| F3 Balanced + exclusion | 62 | 57 (91.9%) | 5 | 0 | 5 (neocloud tickers) |
| F4 Strong + exclusion | 17 | 16 (94.1%) | 1 | 0 | 1 (neocloud ticker) |

Only 15 of 675 full-gate triggers were blocked on the criteria themselves; the rest were blocked because no filing entry existed yet. In other words, **when the gate could actually be evaluated, it almost always passed** — the (a)–(c) bar as set is not very selective on this universe, because a Balanced/Strong Buy trigger already selects names in an uptrend, and uptrending names in 2024–2026 were mostly profitable growers. The gate's main effect in this test was *delay* (no trades before 2024), not *selection*.

## 3. Results — overall detail

| Variant | Total | Final $10k | Ann. | Sharpe | Max DD | Calmar | Trades | Win % | Avg win | Avg loss | Avg hold (days) | % time invested | Frictionless | Friction drag | MaxDD $ on $523k |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | +170.3% | $27,027 | +27.8% | 0.79 | −54.4% | 0.51 | 13 | 38.5% | +31.9% | −6.5% | 49.2 | 62.2% | +179.3% | 9.0pp | −$284,379 |
| F2 | +65.6% | $16,557 | +13.3% | 0.57 | −37.5% | 0.35 | 7 | 42.9% | +15.7% | −11.1% | 75.6 | 58.2% | +69.1% | 3.5pp | −$195,992 |
| F3 | +595.9% | $69,586 | +61.0% | 1.24 | −54.1% | 1.12 | 13 | 61.5% | +39.3% | −7.0% | 76.4 | 98.4% | +618.1% | 22.2pp | −$283,140 |
| F4 | +91.9% | $19,185 | +17.4% | 0.64 | −46.9% | 0.37 | 10 | 40.0% | +38.1% | −10.0% | 81.1 | 78.8% | +97.1% | 5.2pp | −$245,401 |
| F5 | +183.9% | $28,386 | +29.3% | 1.48 | −18.3% | 1.58 | 13 (sleeve) | 61.5% | +39.3% | −7.0% | 76.4 | 98.4% sleeve | +185.0% | 1.1pp | −$95,801 |
| SPY | +111.2% | $21,124 | +20.0% | 1.24 | −18.8% | 1.07 | — | — | — | — | — | 100% | — | — | −$98,090 |
| QQQ | +145.6% | $24,561 | +24.5% | 1.14 | −22.8% | 1.08 | — | — | — | — | — | 100% | — | — | −$119,078 |

F3's Sharpe is 1.237 vs SPY's 1.244 — it misses the Sharpe leg by 0.007, not by a rounding error in the table.

### Gate sub-periods (total return, continuous run)

| | G1 | G2 | G3 | Beats BOTH in |
|---|---:|---:|---:|---|
| F1 | +32.2% (= SPY, parked) | +88.5% | +7.0% | G2 only (G1 ties SPY, misses QQQ) |
| F2 | +32.2% (= SPY, parked) | +30.2% | −3.2% | none |
| F3 | +72.8% | +127.8% | +79.9% | **G1, G2, G3** |
| F4 | +57.6% | +78.7% | −29.4% | G1, G2 |
| F5 | +39.7% | +62.9% | +24.6% | G1, G2, G3 |
| **SPY** | **+32.2%** | **+46.4%** | **+8.5%** | — |
| **QQQ** | **+51.1%** | **+54.8%** | **+5.0%** | — |

Note F5's gate sub-periods are the *blend's* sub-periods (80% SPY + 20% F3 sleeve), not the sleeve's: the blend beats both benchmarks in all three, which is why its overall gate passes. Its test gate still fails on consistency — see §4.

### Test-period detail (unseen 2025-01-02–2026-11-06)

| Variant | Test total | Test Sharpe | Test maxDD | Test sub-slices beaten |
|---|---:|---:|---:|---|
| F1 | +84.6% | 0.86 | −54.4% | 1 of 2 (Jan–Oct +69.2% beats both; G3 +7.0% misses SPY +8.5%) |
| F2 | +9.9% | 0.32 | −37.5% | 0 of 2 |
| F3 | +115.0% | 1.02 | −54.1% | 1 of 2 (Jan–Oct +17.4% beats SPY +16.9%, misses QQQ +21.4%; G3 +79.9% beats both) |
| F4 | −23.1% | −0.29 | −46.9% | 0 of 2 |
| F5 | +47.8% | 1.16 | −18.3% | 1 of 2 (Jan–Oct +17.2% beats SPY +16.9%, misses QQQ +21.4% by 4.2pp; G3 +24.6% beats both) |
| SPY | +28.2% | 0.88 | −18.8% | — |
| QQQ | +29.7% | 0.73 | −22.8% | — |

## 4. F5 — the closest variant in the whole series, and why it still fails

F5 is the 80% SPY / 20% F3-sleeve blend, picked on the tune period only: F3 ranked #1 on tune (1 of 3 legs passed, tune total +216.3%), ahead of F4 (#2, 1 leg, +150.4%), so F3 is the pick under the legs-then-total ranking.

F5 passes **every leg of the overall gate**: total +183.9% beats SPY +111.2% and QQQ +145.6%; gates 2 of 3 (G1 +39.7% misses QQQ +51.1%, G2 and G3 beat both); maxDD −18.3% (0.5pp *better* than SPY); Sharpe 1.48 (vs SPY 1.24); Calmar 1.58, the best in the series. On the test period it passes return (+47.8% vs +28.2% / +29.7%), drawdown (−18.3% vs SPY −18.8%) and Sharpe (1.16 vs 0.88). It fails **only** test consistency: in the 2025 Jan–Oct sub-slice it returns +17.2%, beating SPY (+16.9%) by 0.3pp but missing QQQ (+21.4%) by 4.2pp. G3 it beats both (+24.6% vs +8.5% / +5.0%). One sub-slice, 4.2pp. That is the entire margin of failure — and it is still a failure under the gate agreed in advance. Relaxing the consistency leg for F5 after seeing how close it is would be moving the goalposts, so the verdict stands: FAIL.

Two honest caveats on F5: (1) its edge is the C02 weekly-21 engine plus the neocloud exclusion, not the full fundamental gate — F5's sleeve is F3, which uses no filing data at all; (2) its sleeve is the same 13 trades as F3, including SNDK +125.5% (Feb–Jul 2026) and CLS +115.6% (Aug 2023–Aug 2024), so the blend's return still rests on two big winners.

## 5. What the exclusion did — and did not — do

F3 is the C02 engine (Balanced direct, weekly-21 exit) with neoclouds removed: +595.9% vs C02's +708.7%, same 3/3 gates, Sharpe 1.237 vs 1.25, maxDD −54.1% vs −51.8%. Excluding the loss-makers removed about 113pp of return and did **not** fix the drawdown — the −54% drawdown is driven by the same crash exposure (the portfolio peaked after the SNDK exit in Jul 2026, then rode UNH −13.2%, STX −8.9% and the SPY park leg into the Nov 5 crash). F4 vs C11 (Strong direct, weekly-21): +91.9% vs +97.7%, maxDD −46.9% vs −69.4% — the exclusion *did* cut the drawdown there, but the variant still loses on the test period (−23.1%) because its G3 is −29.4% (ASML −17.6%, CLS −20.9% in mid-2026).

The earlier weighting test's finding — excluding loss-making neoclouds cut 5-day losses from −170% to −92% — does not carry over to this engine, because the weekly-21 exit already holds winners for months: the neoclouds' losses were mostly already cut by the exit, and their occasional big wins (CRWV, WULF in the C02 run) were part of the return. Exclusion is a mild improvement in trade quality (F3 win rate 61.5% vs C02 63.6%, avg win +39.3% vs +44.8%, avg loss −7.0% vs −7.3% — essentially the same) and no improvement in risk.

## 6. What this does and does not show

- **Does show:** (1) The neocloud-exclusion rule does not fix the drawdown of the best 9/21 engine (F3 −54.1% vs C02 −51.8%). (2) The full fundamental gate, as yfinance can supply it, barely trades before 2024 and is not selective when it can be evaluated (only 15 of 675 triggers blocked on criteria). (3) The 80/20 blend of the best exclusion variant is the closest any variant has come to passing — it passes the overall gate in full and fails only one test sub-slice by 4.2pp. (4) The Strong trigger + full gate (F2) is the worst of the four (+65.6%, 0/3 gates): stricter entry plus a gate that mostly says "no data yet" leaves the portfolio parked in SPY for most of the window (58.2% time invested, 7 trades).
- **Does not show:** that a fundamental gate *could never* work. F1/F2 were not given a fair full-window test by the data source: with filing history back to 2021, the gate could have been evaluated for 2022–2024 triggers, and the verdict might differ. It also does not show that F5's near-miss is a real edge — one sub-slice miss on a 13-trade sleeve is within noise, and the blend's return still rests on two trades (CLS, SNDK).
- **Regime note:** gate periods were pre-defined; sub-period labels are descriptive, not a separate test. Signals are the same recomputed proxy as the sweep (trendline gate omitted, as documented in the decisive test). Single-position total returns remain implementation-fragile; the drawdown, walk-forward and coverage findings are the robust parts.

## 7. Method — fixed in advance

- **Gate (full):** (a) trailing revenue growth > 0, (b) trailing net income > 0, (c) gross margin > 20%, all on the latest filing available before the signal date (quarterly +45d, annual +90d). No valid entry → FAIL/missing, never a neutral score. Quarterly TTM uses the last 4 quarters vs the prior 4 (shifted one quarter); annual uses latest FY vs prior FY.
- **Gate (exclusion):** ticker not in {IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ}, regardless of (a)–(c).
- **Variants:** F1 Balanced + full gate, F2 Strong + full gate, F3 Balanced + exclusion, F4 Strong + exclusion — all direct entry at trigger close, weekly-21 EMA exit (Friday close below weekly 21 EMA), park SPY when flat, single position, tie-break fixed highest 20-day momentum. F5: best of F1–F4 on tune legs-then-total, as 80% SPY / 20% sleeve (cash when flat), daily rebalanced.
- **Definitions:** Balanced Buy = 5-condition (daily close above 9 EMA reclaim + confluence ≥2 + weekly not in downtrend + QQQ above pivot + volume > 20-day average + catalyst guard 2026-10-27→11-06). Strong Buy = 8-condition (two consecutive closes above 9 EMA + confluence ≥2 + weekly OK + QQQ gate + no guard + volume + close above 200-day SMA for ticker and QQQ + Hurst 2-of-3 + regime UP). Same as the sweep.
- **Walk-forward:** tune 2022-10-03–2024-12-31 (rank by gate legs passed, tie-break tune total return); test 2025-01-02–2026-11-06 (unseen). Pass requires the gate on test AND overall. Test gate: test total beats both benchmarks' test totals; beats both in both test sub-slices (2025-01-02–2025-10-24 and G3); test maxDD no worse than SPY's test maxDD by more than 5pp; test Sharpe ≥ SPY's test Sharpe.
- **Costs, window, benchmarks:** $10k, 7.5 bps/side, no slippage/tax, no look-ahead, entry/exit at signal close. Benchmarks are Adj Close total return.
- **No variants added or dropped after seeing results; the gate was not loosened after seeing results.**

## 8. Recommendation

**Stay 100% SPY/QQQ. Do not trade rotation live — not F3, not F5, not the full gate.**

F5's near-miss is the first time a variant has passed the overall gate in full, and it is worth remembering — but it fails the unseen-test consistency leg, and its sleeve is 13 trades resting on two big winners. That is not a pass, and it is not a system to trade live.

If Ani wants to keep trying, the honest next step is **not another combination of these rules**. It is a re-test of the full fundamental gate with a complete filing history (SEC EDGAR, back to 2021), so the gate can actually be judged over 2022–2024 instead of being "missing" for that whole period — or the regime / vol-scaled family, which has not been tested yet. The put-selling paper track continues forward-only, as before.

Keep what is useful as guardrails for holdings already owned — catalyst guard, QQQ-below-200-day wait, level alerts, 8pm/8am notes as a decision aid — not as a rotation engine. The weekly-21 EMA exit remains worth remembering as a holding rule for existing positions.

*End of report. Backtest only — no trades were placed, no orders, no positions changed.*
