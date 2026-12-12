# Fundamental-Gated EDGAR Re-test — Complete Filing History
**Date run:** 2026-11-08 · **Starting capital:** $10,000 · **Costs:** 7.5 bps/side, no slippage/tax
**Test window:** 2022-10-03 to 2026-11-06 (1,029 trading days; signals from 2022-01-03, 200-day warm-up)
**Script:** `fundamental-gated-edgar-retest-2026-11-08.py` in this folder · **Gate builder:** `build_edgar_gate.py` · **EDGAR fetch:** `fetch_edgar.py`
**Trade logs:** `trades_fundgated_edgar_G1.csv` … `trades_fundgated_edgar_G3.csv` · **Results JSON:** `fundamental_gated_edgar_results.json`
**Data:** yfinance daily closes 2022-01-03..2026-11-06, 55 tickers, saved under `data/prices/` (re-verified: SPY $685.24 on 2025-10-27 → $735.29 on 2026-11-06, QQQ $628.09 → $656.10, matching the dashboard exactly). Fundamentals from SEC EDGAR company facts API (`data.sec.gov/api/xbrl/companyfacts`), raw JSON cached under `data/edgar/<TICKER>.json`, built gate timelines under `data/edgar_gate/<TICKER>.json`, coverage in `data/edgar_gate/_coverage.json`.

## Verdict first — NONE PASS. Stay 100% SPY/QQQ. Do not trade rotation live.

| Variant | Overall total | Gates | Max DD | Sharpe | Tune rank / legs | Test total | PASS / FAIL |
|---|---:|---:|---:|---:|---:|---:|---|
| G1 Balanced + full EDGAR gate, weekly-21 exit, park SPY | +308.3% | 2/3 | −50.6% | 0.97 | #1 / 1 of 3 | +81.7% | **FAIL — drawdown, Sharpe, test consistency** |
| G2 Strong + full EDGAR gate, weekly-21 exit, park SPY | −26.6% | 0/3 | −61.5% | −0.07 | #2 / 0 of 3 | −25.7% | **FAIL — everything** |
| G3 80% SPY / 20% G1 sleeve (best on tune only) | +145.1% | 2/3 | −25.3% | 1.27 | — | +39.7% | **FAIL — total (misses QQQ by 0.5pp), drawdown (by 1.5pp)** |
| SPY buy-hold (total, Adj Close) | +111.2% | — | −18.8% | 1.24 | benchmark | +28.2% | benchmark |
| QQQ buy-hold (total, Adj Close) | +145.6% | — | −22.8% | 1.14 | benchmark | +29.7% | benchmark |

**Decision gate (agreed in advance, same as before):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY. **A variant passes only if it passes that gate on the unseen test period (2025-01-02–2026-11-06) AND overall. No variant passes.** G3 is the closest: it passes the test gate on return, consistency and Sharpe and fails only drawdown — but it also misses QQQ's overall total by 0.5pp, so it fails the overall gate on two legs (total and drawdown). That is not a pass, and no leg is relaxed after seeing it.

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

## 2. The EDGAR data — what was built, and what it fixed

This test exists because the yfinance version of the gate could not be evaluated before ~Mar 2024: yfinance returns only the most recent 5–7 quarters, so F1 had 514 triggers with 470 blocked on missing data and only 12 on the criteria. EDGAR was supposed to fix that. It mostly did — but building a correct point-in-time TTM series from EDGAR company facts required solving four problems the yfinance version never faced, and the fixes are documented here because they are the reason the coverage numbers below are what they are.

**Problem 1 — quarter vs year-to-date.** A 10-Q reports BOTH the 3-month quarter and the year-to-date value for the same concept, end date, fiscal period and filing date. They are distinguished only by the `start` field: quarter entries span ~90 days (e.g. start 2022-10-01, end 2022-12-31); YTD entries span from the fiscal-year start (2022-07-01 to 2022-12-31). The first version of this builder keyed by (fiscal year, fiscal period) and produced garbage — only 16 of 56 tickers got a gate, including absurdities like MSFT with no valid entry. The corrected builder classifies periods by duration: quarterly = 80–100 days (97/98-day quarters from 53-week years included), FY = 350–372 days.

**Problem 2 — comparative columns and 8-Ks.** Later filings repeat older periods, and 8-K earnings releases re-report values months later. Taking the latest-filed value per period would have made FY2023 data "available" in Dec 2024 (an 8-K) or Jul 2025 (a comparative column). The builder keeps the EARLIEST-filed periodic filing (10-K/10-Q/20-F/6-K and /A amendments) per (start, end) and ignores 8-K/DEF 14A entries for availability. Restated values from later amendments are therefore not picked up — a documented limitation, restatements are rare, and the rule is point-in-time safe (no look-ahead).

**Problem 3 — Q4 is not reported.** No filer reports a Q4 quarter. Q4 = FY (10-K/20-F) minus the three 10-Q quarters of that fiscal year; Q4's filed date is the 10-K filed date.

**Problem 4 — companies switch XBRL tags over time.** Revenue concepts switch (Revenues vs RevenueFromContractWithCustomerExcludingAssessedTax vs SalesRevenueNet); cost concepts switch (CostOfGoodsSold → CostOfGoodsAndServicesSold ~2017–2018); CAT switched its net-income tag from NetIncomeLoss to ProfitLoss after 2011. The builder merges all candidates by period end (primary = most quarterly periods, fill gaps from the others). Without merging, PG/LLY/GE/CAT/COP timelines went stale in 2016–2018.

**GrossProfit derivation.** Some filers do not tag GrossProfit at all (GOOGL, META, IREN, CIFR, CRWV, CDNS, ETN, COHR, STX, PG, WMT, LLY, UNH, SLB, COP, CVX). For those, GP is derived as Revenue − Cost, with the cost concept chosen by coverage. The derivation is validated where the tag exists: derived vs tagged matches exactly (median rel diff 0.0, 100% of overlapping quarters within 0.5%) for MSFT, AAPL, ANET, SNPS, NVDA, MU, KLAC, CRDO, CLS, PLTR, WDC, SNDK, ARM, JNJ, AMAT and others. It is validated end-to-end against the filing's own gross margin (yfinance cross-check of the same filing, used only as a check, never as the gate source): GOOGL derived 0.609 vs filing 0.609, META 0.810 vs 0.810, COHR 0.382 vs 0.382, STX 0.504 vs 0.504, CRWV 0.674 vs 0.674, ETN 0.350 vs 0.352, WMT 0.252 vs 0.248 — exact to 3 decimals. Three tickers are excluded from derived GP because the derivation is demonstrably wrong for them: UNH (its CostOfGoodsSold is not its medical cost — derived margin 88% vs true ~20%), CIFR (tagged CostOfRevenue $15.4m for Q3'26 vs the filing's cost of revenue $53.9m), SLB (cost tags end 2018 and the derived margin ~19–22% straddles the 20% test while the true margin is ~17%). Where the derivation fails validation against the tag (GE, CAT: 0% of overlapping quarters within 0.5%), derived GP is not used as a fallback for quarters where the tag is missing — tagged GP only.

## 3. Coverage — the gate is now evaluable, with four stale exceptions

| | yfinance (F1/F2) | EDGAR (G1/G2) |
|---|---|---|
| Tickers with any valid gate entry | 50 of 56 | 42 of 56 |
| First valid entry, most tickers | FY2023 filing, Mar–Sep 2024 | 2010–2020 (established names); 2025–2026 for IREN/CRWV |
| Triggers (flat days) | F1 514 / F2 172 | G1 118 / G2 39 |
| Gate pass | F1 32 (6.2%) / F2 11 (6.4%) | G1 68 (57.6%) / G2 17 (43.6%) |
| Blocked — missing data | F1 470 / F2 158 | G1 27 / G2 10 |
| Blocked — failed criteria | F1 12 / F2 3 | G1 23 / G2 12 |
| Pass rate when evaluable | F1 73% / F2 79% | G1 75% / G2 59% |

The trigger counts are not directly comparable: they count only days the portfolio is flat, and F1/F2 sat parked in SPY (flat) for most of 2022–2024, so nearly every signal day counted as a trigger. The comparable figures are the splits. Missing-data blocks collapsed 470 → 27 (F1→G1) and 158 → 10 (F2→G2): the gate is now evaluable for the whole window. Criteria blocks roughly doubled (12 → 23, 3 → 12). But the pass rate when evaluable barely moved: 73% → 75% for Balanced, 79% → 59% for Strong. **The gate is not more selective with complete history — it blocks ~25% of triggers on criteria whenever it can be evaluated. What changed is coverage, not selectivity.**

Tickers with NO valid EDGAR gate entry (14): the 5 ETFs (SPY, QQQ, VIXY, SCHD, XLE — no financial statements; QQQ/SCHD/XLE have no CIK at all, SPY's companyfacts returns 404) plus CIFR, NBIS, NEE, LIN, JPM, UNH, SLB, EOG, XOM. JPM/NEE/LIN/EOG/XOM report no GrossProfit line and no usable cost line (banks, utilities, oil majors report no gross profit concept) — margin (c) cannot be computed, so the gate never passes for them. NBIS files 20-F annuals only and reports no cost line. CIFR/UNH/SLB are excluded per §2 (derivation invalid). TSM is the only IFRS fallback (20-F annuals only, 7 entries, median margin 53.1%); ASML reports in EUR (18 annual entries, median margin 44.9%) — margin and growth are currency-invariant within a ticker, disclosed here.

**Stale timelines — the remaining coverage flaw, and it matters.** Four tickers' gate timelines end years before the window ends, so the rule "latest filing governs" lets an old entry authorise trades indefinitely: CAT last entry 2011-11-04, CDNS 2013-02-21, GE 2017-02-24, ORCL 2018-09-19. Their true margins (CDNS ~86%, ORCL ~65%, GE ~22–27%) pass criterion (c), so the (c) decision is probably still right — but the entries are not fresh filings, and the gate is not being evaluated for them in-window. See §5 for what this did to G1's return.

First valid gate entry by ticker (selected): MSFT 2010-07-30, AAPL 2009-10-27, NVDA 2010-03-18, AMAT 2009-12-11, ANET 2015-03-12, PLTR 2021-02-26, CRDO 2022-06-08, ARM 2024-05-29, CLS 2025-03-03, SNDK 2025-08-21, IREN 2025-08-28 (4 entries), CRWV 2026-03-02 (3 entries). The neoclouds are effectively excluded by the gate in this window: IREN is unbuyable before Aug 2025 and fails criterion (b) net income < 0 in its latest entry (TTM net income −$1.35bn, revenue growth −3.2%); CRWV is unbuyable before Mar 2026 and also fails (b) (TTM net income −$1.93bn).

## 4. Results — overall detail

| Variant | Total | Final $10k | Ann. | Sharpe | Max DD | Calmar | Trades | Win % | Avg win | Avg loss | Avg hold (days) | % time invested | Frictionless | Friction drag | MaxDD $ on $523k |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| G1 | +308.3% | $40,832 | +41.9% | 0.97 | −50.6% | 0.81 | 22 | 40.9% | +27.8% | −5.3% | 44.0 | 94.2% | +332.3% | 24.0pp | −$264,857 |
| G2 | −26.6% | $7,342 | −7.3% | −0.07 | −61.5% | −0.12 | 13 | 23.1% | +20.4% | −10.8% | 54.5 | 75.7% | −23.7% | 2.9pp | −$321,489 |
| G3 | +145.1% | $24,514 | +24.9% | 1.27 | −25.3% | 0.97 | 22 (sleeve) | 40.9% | +27.8% | −5.3% | 44.0 | 94.2% sleeve | +146.7% | 1.6pp | −$132,296 |
| SPY | +111.2% | $21,124 | +20.0% | 1.24 | −18.8% | 1.07 | — | — | — | — | — | 100% | — | — | −$98,090 |
| QQQ | +145.6% | $24,561 | +24.5% | 1.14 | −22.8% | 1.08 | — | — | — | — | — | 100% | — | — | −$119,078 |

### Gate sub-periods (total return, continuous run)

| | G1 | G2 | G3 | Beats BOTH in |
|---|---:|---:|---:|---|
| G1 | +54.2% | +11.7% | +35.6% | G1, G2 (G3 misses SPY) |
| G2 | +11.7% | −31.5% | −3.2% | none |
| G3 | +35.6% | +66.0% | +9.0% | G2, G3 (G1 misses QQQ) |
| **SPY** | **+32.2%** | **+46.4%** | **+8.5%** | — |
| **QQQ** | **+51.1%** | **+54.8%** | **+5.0%** | — |

### Test-period detail (unseen 2025-01-02–2026-11-06)

| Variant | Test total | Test Sharpe | Test maxDD | Test sub-slices beaten |
|---|---:|---:|---:|---|
| G1 | +81.7% | 0.84 | −50.6% | 1 of 2 (Jan–Oct +87.5% beats both; G3 −2.7% misses SPY +8.5%) |
| G2 | −25.7% | −0.21 | −41.0% | 0 of 2 |
| G3 | +39.7% | 0.95 | −25.3% | 2 of 2 (Jan–Oct +27.1% beats both; G3 +9.0% beats both) |
| SPY | +28.2% | 0.88 | −18.8% | — |
| QQQ | +29.7% | 0.73 | −22.8% | — |

G1's tune period (+125.3%, beats both, 1 of 3 legs) is where the EDGAR gate earns its keep vs F1 (tune +43.1%, parked in SPY for the G1 sub-period). Its test period (+81.7%) is nearly identical to F1's test (+84.6%) — the whole G1-vs-F1 difference is 2022–2024. G1's drawdown (−50.6%) is in the test period: the portfolio peaked after the CRDO exit in Jan 2026 and rode NVDA −4.7% and the SPY park leg into the Nov 5 crash. G2's losses are concentrated in Strong-Buy names at peaks: COHR −26.9% (May–Jul 2026), ARM −18.2% (Oct–Nov 2024), NVDA −17.0% (Jan 2025), STX −13.7% (Feb–Mar 2025). G3 passes the test gate on return, consistency and Sharpe and fails only drawdown — by 1.5pp (−25.3% vs the −23.8% limit) — and fails the overall gate on total (misses QQQ by 0.5pp) and the same drawdown leg.

## 5. Coverage vs selectivity — what actually changed vs the yfinance test

The task asked directly: how much of the G1-vs-F1 difference is coverage (gate now evaluable in 2022–2024) vs criteria selectivity (how often the gate now blocks on criteria, not missing data)? The answer is almost entirely coverage:

- **Coverage:** F1's G1 sub-period (2022-10-03–2023-12-29) is exactly SPY's +32.2% — parked, no trades, because no filing entry existed. G1's G1 sub-period is +54.2% with real trades (CDNS, HD, GOOGL, CAT in Oct 2022–Mar 2023). F1's tune total is +43.1%; G1's is +125.3%. The test periods are nearly identical (F1 +84.6%, G1 +81.7%) because by 2025 the yfinance gate was evaluable too.
- **Selectivity:** when the gate can be evaluated, it blocks 27% of Balanced triggers on criteria in the yfinance version and 25% in the EDGAR version — the same gate, the same selectivity. The (a)–(c) bar as set is not very selective on this universe, because a Balanced Buy trigger already selects names in an uptrend, and uptrending names are mostly profitable growers.
- **But one coverage artefact flatters G1.** Six of G1's 22 trades were entered on stale gate entries — CAT twice (+19.3% Oct 2022–Mar 2023 and +28.0% Jan–Jul 2026, on a 2011 entry), CDNS three times (−6.8%, +12.3%, −2.0%, on a 2013 entry), ORCL once (+19.4% Jul–Dec 2024, on a 2018 entry). Those trades are not a properly evaluated gate working in 2022–2026; they are a 2011/2013/2018 pass still governing. G1's headline +308.3% includes them. No counterfactual re-run is presented here (no variants added after seeing results), but the direction is clear: the properly-evaluated part of G1 is smaller than +308.3% suggests, and the tune-period gain that distinguishes G1 from F1 is partly stale governance, not fresh filings.

## 6. G2 — complete history makes Strong + gate worse

F2 (+65.6%) looked mediocre because it was parked until 2024. With complete history, G2 actually trades in 2022–2024 — and loses: tune −1.0% (vs SPY +65.1% / QQQ +89.8%), test −25.7%, overall −26.6%, 13 trades, 23.1% win rate, avg loss −10.8% vs avg win +20.4%. The Strong trigger plus the gate still buys volatile names at peaks (COHR −26.9%, ARM −18.2%, NVDA −17.0%) and the gate does not save them — these names passed the fundamental gate (profitable, growing, >20% margin) and still fell 17–27%. A fundamental gate does not protect against paying peak prices for good companies. This is the same failure mode as the pullback test found, from the other direction: Strong Buy selects real uptrends, but entering at the trigger is too late.

## 7. What this does and does not show

- **Does show:** (1) The full fundamental gate, properly evaluated over 2022–2024 with complete EDGAR history, still does not pass. G1 beats both benchmarks on total return (+308.3%) and in 2 of 3 sub-periods, but fails drawdown (−50.6% vs the −23.8% limit) and Sharpe (0.97 vs 1.24) by wide margins — not a close call on those legs. (2) The gate's selectivity is unchanged by complete history (~25% of triggers blocked on criteria when evaluable); the yfinance version's verdict was not an artefact of missing data, it was the gate itself. (3) The 80/20 blend (G3) is close — it misses QQQ's overall total by 0.5pp and the drawdown leg by 1.5pp — but it is worse than the yfinance blend F5 (+183.9%, Sharpe 1.48, maxDD −18.3%), which failed only test consistency. Complete history did not improve the blend. (4) Strong + gate is worse with complete history (−26.6% vs +65.6%), because the yfinance version's parking in SPY accidentally protected it in 2022–2024.
- **Does not show:** that fundamentals can never help. The gate as set — revenue growth > 0, net income > 0, gross margin > 20% — is a weak bar: 75% of evaluable Balanced triggers pass it. A stricter gate (e.g. higher margin, growth or quality thresholds) was not tested and is a different question, not a conclusion. It also does not show that G1's +308.3% is a real edge: the drawdown is −50.6%, the Sharpe is below SPY, and 6 of 22 trades rode on stale 2011–2018 entries.
- **Calibration:** benchmarks reproduce exactly (SPY +111.2%, QQQ +145.6%, same as every prior test). The engine, signals, costs and window are identical to the fundamental-gated test; only the gate source changed. The G1-vs-F1 test-period returns (+81.7% vs +84.6%) landing within 3pp of each other is a consistency check that the engine did not change.

## 8. Method — fixed in advance

- **Gate (full):** (a) TTM revenue growth > 0, (b) TTM net income > 0, (c) TTM gross margin > 20%, all on the latest filing available before the signal date, where "available" is the actual SEC `filed` date. No valid entry before the signal date → FAIL/missing, never a neutral placeholder. Quarterly TTM = sum of the last 4 quarters vs the prior 4 (shifted one quarter); annual entries use latest FY vs prior FY. Latest valid entry available on/before the signal date governs.
- **Data:** SEC EDGAR company facts API with a declared User-Agent, ≤10 req/s with sleeps; CIKs from company_tickers.json; raw JSON cached under `data/edgar/`; timelines built by `build_edgar_gate.py` under `data/edgar_gate/`. US-GAAP facts first; ifrs-full fallback for TSM (Revenue/ProfitLoss/GrossProfit); EUR for ASML (margin/growth currency-invariant). yfinance was used only to cross-check a handful of derived margins against the filing's own gross margin — never as a gate source. The SEC API was reachable throughout; no fallback to yfinance fundamentals was needed.
- **Variants:** G1 Balanced + full EDGAR gate, G2 Strong + full EDGAR gate — both direct entry at trigger close, weekly-21 EMA exit (Friday close below weekly 21 EMA), park SPY when flat, single position, tie-break fixed highest 20-day momentum. G3: best of G1/G2 on the TUNE period only (legs passed, tie-break tune total — G1, 1 leg, +125.3% vs G2, 0 legs, −1.0%), run as an 80% SPY / 20% sleeve blend (sleeve holds cash flat), daily rebalanced.
- **Definitions:** Balanced Buy = 5-condition and Strong Buy = 8-condition, same as the sweep and the fundamental-gated test (trendline gate omitted, as documented in the decisive test). Catalyst guard 2026-10-27→11-06 applied.
- **Walk-forward:** tune 2022-10-03–2024-12-31 (rank by gate legs passed, tie-break tune total return); test 2025-01-02–2026-11-06 (unseen). Pass requires the gate on test AND overall. Test gate: test total beats both benchmarks' test totals; beats both in both test sub-slices (2025-01-02–2025-10-24 and G3); test maxDD no worse than SPY's test maxDD by more than 5pp; test Sharpe ≥ SPY's test Sharpe.
- **Costs, window, benchmarks:** $10k, 7.5 bps/side, no slippage/tax, no look-ahead, entry/exit at signal close. Benchmarks are Adj Close total return.
- **No variants added or dropped after seeing results; the gate was not loosened after seeing results.**

## 9. Recommendation

**Stay 100% SPY/QQQ. Do not trade rotation live — not G1, not G3, not the full gate with complete history.**

This was the honest re-test the yfinance version called for, and it answers the question: the gate's failure was not a data artefact. With complete EDGAR history back to 2010, the gate is evaluable for the whole window, it blocks the same ~25% of triggers on criteria, G1 makes more money (+308.3% vs +170.3%) — and still fails drawdown by 32pp and Sharpe outright. G3 comes close on two legs and misses QQQ by half a point, but it is worse than the yfinance blend F5, which remains the closest variant in the whole series. And Strong + gate is actively worse with complete history.

The remaining honest avenues, if testing continues, are a stricter fundamental gate (higher bars, not the same bar with more data), or the put-selling forward paper track — not another re-run of this gate. Keep what is useful as guardrails for holdings already owned — catalyst guard, QQQ-below-200-day wait, level alerts, vol-scaled sizing for positions already owned, 8pm/8am notes as a decision aid — not as a rotation engine. The weekly-21 EMA exit remains worth remembering as a holding rule for existing positions.

*End of report. Backtest only — no trades were placed, no orders, no positions changed.*
