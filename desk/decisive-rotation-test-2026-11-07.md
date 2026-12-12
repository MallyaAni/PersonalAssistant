# Decisive Rotation Test — Decision Gate Before Any Live Rotation Trading
**Date run:** 2026-11-07/08 · **Starting capital:** $10,000 · **Costs:** 7.5 bps/side, no slippage/tax
**Test window (primary):** 2022-10-03 to 2026-11-06 (1,017 trading days; signals start after a 200-day warm-up)
**Script:** `decisive-rotation-test-2026-11-07.py` in this folder · **Trade logs:** `trades_V1/V2/V3/V5/V5b_*.csv` in this folder

## Verdict first — NONE PASS. Default is just hold SPY/QQQ. Do not trade rotation live.

| Variant | Overall total | Beats SPY & QQQ overall? | Gates beaten (of 3) | Max DD vs SPY | PASS / FAIL |
|---|---:|---|---|---:|---|
| V1 Balanced single-position (proxy) | +435.3% | Yes (+435% vs SPY +111%, QQQ +146%) | 2 of 3 (G2, G3) | −61.4% vs SPY −18.8% (**42.6pp worse**) | **FAIL — drawdown** |
| V2 Slower / stricter single-position | +26.4% | No | 1 of 3 (G2 only) | −36.7% | **FAIL** |
| V3 Balanced + park in SPY | +432.9% | Yes | 2 of 3 (G2, G3) | −64.7% (**45.9pp worse**) | **FAIL — drawdown** |
| V4 Equal-weight, weekly rebalance | +205.4% | Yes | 1 of 3 (G2 only) | −32.7% (13.9pp worse) | **FAIL** |
| V5 Barbell: Strong-Buy volatile only + park in SPY | −1.3% | No | 1 of 3 (G2 only) | −52.5% | **FAIL** |
| V5b Barbell + park in QQQ | +2.3% | No | 1 of 3 (G2 only) | −52.5% | **FAIL** |
| SPY buy-hold (total, Adj Close) | +111.2% | — | — | −18.8% | benchmark |
| QQQ buy-hold (total, Adj Close) | +145.6% | — | — | −22.8% | benchmark |

**Decision gate (agreed in advance):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, with max drawdown no worse than SPY by more than 5pp. **No variant passes.** V1/V3/V4 beat on headline total return overall, but all fail the drawdown leg by a wide margin, and V4 fails the consistency leg too.

**And a caveat that matters more than the table:** V1/V3/V4's headline wins are *proxy* wins, not dashboard wins (see Calibration failure below). Their 1-year numbers do not reproduce the dashboard's Portfolio A (+10.09%). Do not quote +435% as "the system beat SPY by 324pp" — that number is not trustworthy as a test of the dashboard system.

## 1. Longer data — what worked, what did not

- **(a) yfinance — WORKED.** `pip install yfinance` (1.8.0, `--break-system-packages`) fetched daily closes 2022-01-03 to 2026-11-06 for 55 of 56 tickers, 1,217 bars each. SPY/QQQ closes match the dashboard exactly on 2025-10-27 and 2026-11-06 (SPY $685.24 → $735.29; QQQ $628.09 → $656.10). This is the route the previous run could not use.
- **(b) Stooq — FAILED.** `stooq.com/q/d/l/` timed out for SPY and returned a JavaScript bot-check page for QQQ. Not usable here.
- **(c) Direct Yahoo chart API — NOT retried** once yfinance worked; yfinance is the same Yahoo source through a maintained client.
- **ARM:** batch download failed ("possibly delisted"); a single-ticker fetch worked (791 bars from its Sep 2023 IPO). ARM is included in the price files but was not in the dashboard either (pre-existing quote failure) and is not in any variant's universe except via the full list — its absence does not change the verdict.
- **Tickers that did not exist for part of the window:** CRWV from 2025-03-28, NBIS from 2024-10-21, SNDK (current listing) from 2025-02-13, CORZ from 2024-01-24, APLD from 2022-04-13, CRDO from 2022-01-27. Excluded before their first available date; no prices invented. A 3-year test is therefore not the same universe as the 1-year test — several top rotation names have no 3-year history.
- **Splits:** yfinance Close is split-adjusted (e.g. KLAC/LRCX after 10:1 splits). Returns, EMAs and signals are computed on the adjusted series, which is correct for return testing; price levels are not comparable to unadjusted dashboard levels for those tickers.

## 2. Calibration failure — read this before trusting V1/V3/V4

The task required V1 to reproduce the dashboard's 1-year Portfolio A (+10.09%) within 0.5pp. **It does not, and the reason is important.**

The dashboard only serves ~260 bars / 1 year, so its signals cannot be used for a longer test. I recomputed a Balanced proxy from price data:
- Buy: daily close above 9 EMA with prior close below it (reclaim) + confluence ≥2 of [close > pivot, close > 21 EMA, volume > 20-day avg, 9 EMA > 21 EMA] + weekly NOT in downtrend (not lower-highs/lower-lows for 3 weeks) + QQQ close above its pivot + no catalyst guard.
- Sell: daily close below 9 EMA.
- Trendline gate was **omitted** from the proxy: the dashboard's own trendline was "not in force" on most sampled Balanced buys, and a swing-high approximation over-fired — it blocked the known 2026-09-17 IREN buy. That omission is documented here, not hidden.

Buy-count calibration on the 1-year window is close-ish (IREN proxy 12 vs dashboard 16; QQQ 20 vs 21; WDC 15 vs 20; CRWV 12 vs 15; AAPL 8 vs 16; MSFT 13 vs —; NVDA 20 vs —), but **trade selection is not**:

| Same Balanced proxy, same 1-year window, only the same-day tie-break changed | 1-year return | Overall 4-year return |
|---|---:|---:|
| Trailing-252d Sharpe tie-break (primary) | **+107.1%** | +435.3% |
| Highest 20-day momentum tie-break (sensitivity) | **+18.7%** | +196.3% |
| Dashboard Portfolio A (full-window Sharpe tie-break, look-ahead) | **+10.09%** | — (1 year only) |

**Same signals, same window, three different answers spanning 88pp in one year.** Single-position rotation is extremely fragile to which of several simultaneous buys you pick. A handful of trades drive everything (V1's top wins: SNDK 2025-10-13→11-18 +81.8%, CLS 2025-05-01→07-22 +75.8%). Tuning the tie-break until it lands on +10% would be overfitting to the dashboard, so I did not do it. **Conclusion: the multi-year V1/V3 numbers are a test of this proxy, not of the dashboard system, and their PASS/FAIL on total return alone cannot be trusted. The drawdown failure, however, is robust across both tie-breaks (V1 maxDD −58.8% to −61.4%), as is V2/V5's failure.**

## 3. Variants tested (all $10k, 7.5 bps/side, enter at Buy close, exit at Sell close, no look-ahead)

- **V1 — Balanced single-position, cash when flat.** Baseline proxy. 154 trades, 33.8% win, avg win +10.63%, avg loss −3.19%, in market 922 of 1,217 days. Frictionless +544.3% → net +435.3% (friction is small here because holds are longer than the dashboard's 3.6-day average).
- **V2 — Slower / stricter single-position.** Buy only on 2 consecutive closes above 9 EMA + trendline (omitted, as above) + confluence ≥2 + weekly OK + QQQ gate + volume + close above 200-day (ticker and QQQ) + Hurst 2-of-3 + regime UP (QQQ trailing 3y/12m > 0). Sell on close below 9 EMA. 73 trades, 42.5% win, avg win +6.48%, avg loss −3.65%. Fewer trades as intended, but it also misses most of the big winners: overall +26.4%.
- **V3 — Balanced + park in SPY.** Same buys/sells as V1; when no Buy is open, hold SPY (Adj Close, i.e. with dividends) instead of cash. 154 trades, in volatile names 922 days, in SPY 294 days (counted from Jan 2022; test-window share is similar). Frictionless +642.4% → net +432.9%. Parking in SPY barely changes V1 because the system is in a name most of the time anyway.
- **V4 — Equal-weight open positions, weekly rebalance.** Same Balanced proxy signals as B, but rebalance to equal weight among open names on Fridays only (not daily). 4,477 signal events. **Bug found and fixed during this run:** the first V4 implementation did not move cash on rebalance trades and produced an impossible +41-billion% — that version was discarded, the cash accounting was fixed (buying on rebalance pays cash, selling receives cash, cost on traded amount), and the numbers below are from the fixed version.
- **V5 — Barbell (Ani's idea).** Volatile universe only, Strong-Buy only, park in SPY otherwise. Volatile universe (17): neoclouds IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ; memory MU, WDC, STX, SNDK; other beta>2 names AMD, COHR, CRDO, LRCX, NVDA, PLTR. Betas are full-period vs SPY (IREN 2.62, NBIS 2.88, SNDK 2.87, APLD 2.65, WULF 2.60, CRWV 2.59, CIFR 2.57, CORZ 2.40, AMD 2.20, CRDO 2.19, COHR 2.14, NVDA 2.11, PLTR 2.10, LRCX 2.02; MU 1.93, WDC 1.70, STX 1.44 included as named memory names despite beta < 2). VIXY (beta −3.04) excluded. Strong Buy = all 8 conditions (see V2 plus trendline omitted). Sell on close below 9 EMA, back to SPY immediately. 60 trades, 33.3% win, avg win +10.18%, avg loss −5.08%, in volatile names ~401 days (~39% of test window), in SPY ~61%.
- **V5b — Barbell + park in QQQ.** Same volatile trades as V5 (60 trades, identical), park in QQQ (Adj Close) instead of SPY. QQQ as base is slightly better than SPY as base (+2.3% vs −1.3% overall), but both fail.

Catalyst guard: only the known 2026-10-27→11-06 midterm window was applied (new buys suppressed there, as in the 1-year test). For earlier years the guard is OFF — Fed/CPI/earnings dates were not reliably dated for every ticker/year in this run, and the report states that rather than inventing guard windows.

## 4. Results — overall and per sub-period

Gate sub-periods (non-overlapping): G1 2022-10-03–2023-12-29 (bear bottom + recovery), G2 2024-01-02–2025-10-24 (rally + AI hype run-up), G3 2025-10-27–2026-11-06 (the 1-year window, itself split P1/P2/P3 below). Returns are continuous-run, not restarted at each break.

### Overall (2022-10-03–2026-11-06)

| Variant | Total | Final $ | Ann. | Sharpe | Max DD | Calmar | Trades | Win % | Frictionless |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V1 | +435.3% | $53,529 | +50.7% | 1.03 | −61.4% | 0.83 | 154 | 33.8% | +544.3% |
| V2 | +26.4% | $12,636 | +5.9% | 0.34 | −36.7% | 0.16 | 73 | 42.5% | +41.0% |
| V3 | +432.9% | $53,287 | +50.5% | 1.02 | −64.7% | 0.78 | 154 | 33.8% | +642.4% |
| V4 | +205.4% | $30,539 | +31.4% | 0.90 | −32.7% | 0.96 | — (4,477 events) | — | — |
| V5 | −1.3% | $9,869 | −0.3% | 0.23 | −52.5% | −0.01 | 60 | 33.3% | +17.6% |
| V5b | +2.3% | $10,229 | +0.6% | 0.26 | −52.5% | 0.01 | 60 | 33.3% | +21.9% |
| SPY buy-hold | +111.2% | $21,124 | +20.0% | 1.24 | −18.8% | 1.07 | — | — | — |
| QQQ buy-hold | +145.6% | $24,561 | +24.5% | 1.14 | −22.8% | 1.08 | — | — | — |

Note: SPY/QQQ Sharpe (1.24 / 1.14) is higher than every rotation variant, despite V1/V3/V4's higher total return. The rotation variants bought that return with far more volatility and drawdown.

### Gate sub-periods

| | G1 total | G2 total | G3 total |
|---|---:|---:|---:|
| V1 | +13.8% | +146.5% | +107.1% |
| V2 | −4.6% | +28.3% | +1.0% |
| V3 | +21.6% | +146.5% | +93.0% |
| V4 | +48.8% | +139.1% | −13.1% |
| V5 | −2.3% | +19.4% | −18.5% |
| V5b | +2.8% | +29.3% | −25.0% |
| **SPY** | **+32.2%** | **+46.4%** | **+8.5%** |
| **QQQ** | **+51.1%** | **+54.8%** | **+5.0%** |

Beats BOTH benchmarks per gate period: V1 — G2, G3 only; V2 — G2 only; V3 — G2, G3 only; V4 — G2 only; V5 — G2 only; V5b — G2 only. **No variant beats both in G1** (the bear-bottom/recovery period). The G2 win is the AI/memory run-up; it does not generalise.

### Detail sub-periods (total return)

| Period | V1 | V2 | V3 | V4 | V5 | SPY | QQQ |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2022 bear (Oct–Dec 2022) | −15.9% | 0.0% | −10.9% | −4.6% | +4.8% | +4.8% | −2.4% |
| 2023 recovery | +35.8% | −4.6% | +37.0% | +57.7% | −6.4% | +26.7% | +55.9% |
| 2024 rally | +45.7% | +11.7% | +39.4% | +59.9% | −10.7% | +25.6% | +27.7% |
| 2025 Jan–Oct hype | +69.2% | +14.8% | +77.3% | +49.5% | +34.1% | +16.9% | +21.4% |
| P1 chop (2025-10-27–2026-03-31) | +67.4% | +6.5% | +65.9% | −5.9% | −18.5% | −4.6% | −7.9% |
| P2 rally (2026-04-01–2026-07-31) | +28.8% | +13.0% | +27.3% | −2.1% | +26.6% | +14.3% | +17.9% |
| P3 crash (2026-08-03–2026-11-06) | −0.6% | −15.2% | −5.4% | −8.3% | −18.9% | −2.7% | −6.2% |

Note the P1/P2/P3 split here is from the *proxy* run, not the dashboard run — the proxy's P1 is +67.4% while the dashboard's P1 was −25.8%. That is the calibration failure again, not a contradiction in the market: the proxy picked different names (notably SNDK/MU memory trades) in P1. Do not mix the two runs' sub-periods.

## 5. V5 barbell — the direct test of Ani's idea

Ani's hypothesis: volatile names only at their best signs + stable index otherwise = higher total profit than holding SPY alone.

**It fails as tested:**
- V5 volatile trades, compounded sequentially: **−21.3%**. SPY (Adj Close) over those same 60 trade windows, compounded: **+47.8%**. The volatile trades as a group lost money while SPY gained in the very windows they replaced.
- V5 overall: −1.3% (park in SPY) / V5b +2.3% (park in QQQ), vs SPY +111.2% / QQQ +145.6% over the full window.
- V5 win rate 33.3%, avg win +10.18%, avg loss −5.08% — the wins are big, but there are too few of them, and the losses (e.g. APLD 2023-07-25→08-02 −18.1%, IREN 2023-12-22→12-29 −14.6%, IREN 2024-09-24→10-01 −13.9%) eat them. Top wins: NVDA 2024-01-08→02-20 +32.8%, AMD 2023-05-08→06-07 +23.9%, COHR 2025-11-25→12-12 +19.7%.
- Why it fails: Strong-Buy (8-condition) signals on volatile names are rare (60 trades in 4 years, ~39% of days in volatile names), and when they do fire on a volatile name, the name is often already extended — the "best signs" coincide with peaks (e.g. SNDK/NVDA at highs), so the subsequent Sell comes after a sharp reversal. Parking in SPY the other 61% of the time just tracks SPY, so the portfolio is SPY plus a losing volatile overlay.
- V5b vs V5: parking in QQQ beats parking in SPY by 3.6pp overall (+2.3% vs −1.3%), because QQQ beat SPY over 2022–2026. Neither is close to passing.

## 6. Friction

- V1: frictionless +544.3% → net +435.3% (109pp drag, 154 round trips).
- V3: frictionless +642.4% → net +432.9%.
- V2: frictionless +41.0% → net +26.4% (fewer trades, less drag, but also less gross edge).
- V5: frictionless +17.6% → net −1.3%.
- V4: frictionless not computed separately in the fixed run (rebalance costs are embedded); the 1-year run showed daily rebalancing was the killer, and weekly rebalancing did not rescue it in G3 (−13.1%).

## 7. What this does and does not show

- **Does show:** (1) Longer data *was* obtainable via yfinance, contrary to the previous run — the dashboard's 1-year cap is a dashboard limit, not a data limit. (2) No variant passes the agreed gate. The well-defined variants (V2 strict, V5 barbell, V4 equal-weight) fail on total return and/or consistency outright. (3) Single-position rotation is tie-break-fragile by ~90pp in one year — any verdict based on it alone would be arbitrary. (4) The barbell idea fails directly: volatile trades lost −21% while SPY gained +48% in the same windows.
- **Does not show:** that the *dashboard* system itself fails multi-year — the dashboard's signals cannot be tested multi-year, and the proxy that was tested does not reproduce them (calibration failure above). It also does not show that *no* rotation system could ever beat SPY/QQQ; it shows these five variants, as defined here, do not, on this data, under this gate.
- **Regime note:** all sub-periods here are labelled by outcome (bear/recovery/rally/hype/chop/crash), not by a pre-registered regime classifier. The gate periods G1/G2/G3 were pre-defined in the task; the detail periods were chosen from the price path, so they are descriptive, not a separate test.

## 8. Recommendation

**Default is just hold SPY/QQQ. Do not trade rotation live — not V1, not V3, not V5.**

What remains useful from the system, unchanged: the guardrails for holdings Ani already owns — catalyst guard (no new buys 5 days before/after a major catalyst), QQQ-below-200-day wait, level alerts (3 short lines), and the 8pm/8am notes as a *decision aid*, not as a rotation engine. Those parts protect against the Oct–Nov crash-type event; they do not need to beat SPY/QQQ to be worth keeping, because they are not a separate portfolio.

If Ani wants a next test after this, the honest next step is not another variant of the same 9-EMA reclaim rule — it is a different, slower rule altogether (e.g. Faber 200-day trend-following on SPY/QQQ only, or a monthly momentum rotation with 1 trade a month), tested the same way, with the same gate, and with the tie-break fixed in advance. Do not keep tuning this rule's tie-break or gates until it passes — that would be overfitting to the one window it was built on.

*End of report. Backtest only — no trades were placed, no orders, no positions changed.*
