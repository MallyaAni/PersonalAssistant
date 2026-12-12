# Wider-Exit Test — High-Beta Barbell with a Wider Exit
**Date run:** 2026-11-07/08 · **Starting capital:** $10,000 · **Costs:** 7.5 bps/side, no slippage/tax
**Test window:** 2022-10-03 to 2026-11-06 (1,029 trading days in window; signals start after a 200-day warm-up)
**Script:** `wider-exit-test-2026-11-07.py` in this folder · **Trade logs:** `trades_wider_exit_V5m/V6a/V6b/V6c.csv` in this folder
**Data:** yfinance daily closes 2022-01-03..2026-11-06, 55 tickers, reusing `/tmp/blended/prices` (verified: SPY $685.24 on 2025-10-27 → $735.29 on 2026-11-06, QQQ $628.09 → $656.10, matching the dashboard exactly). Split-adjusted Close for signals, Adj Close for total-return benchmarks / parked SPY.

## Verdict first — NONE PASS. Stay 100% SPY/QQQ. Do not trade rotation live.

| Variant | Overall total | Beats SPY & QQQ overall? | Gates beaten (of 3) | Max DD vs SPY −18.8% | Sharpe vs SPY 1.24 | PASS / FAIL |
|---|---:|---|---|---:|---:|---|
| V5m (baseline repro: Strong Buy, 9-EMA exit, momentum tie-break) | +2.8% | No | 0 of 3 | −63.6% (44.8pp worse) | 0.28 | **FAIL** |
| V6a (2× ATR trailing stop only) | −56.5% | No | 0 of 3 | −79.9% (61.1pp worse) | −0.04 | **FAIL — worse than V5** |
| V6b (weekly close below 21 EMA only) | +97.7% | No (fails QQQ +145.6%) | 1 of 3 (G2 only) | −69.4% (50.6pp worse) | 0.58 | **FAIL — drawdown, Sharpe, consistency** |
| V6c (2× ATR stop OR weekly 21 EMA, whichever first) | −54.8% | No | 0 of 3 | −79.9% (61.1pp worse) | −0.03 | **FAIL — same as V6a** |
| V6a-blend (80% SPY / 20% V6a sleeve, cash when flat) | +58.3% | No | 0 of 3 | −28.6% (9.8pp worse) | 0.69 | **FAIL** |
| V6b-blend (80% SPY / 20% V6b sleeve, cash when flat) | +130.3% | No (fails QQQ) | 1 of 3 (G2 only) | −22.2% (3.4pp worse — passes drawdown leg alone) | 1.10 | **FAIL — total return, consistency, Sharpe** |
| SPY buy-hold (total, Adj Close) | +111.2% | — | — | −18.8% | 1.24 | benchmark |
| QQQ buy-hold (total, Adj Close) | +145.6% | — | — | −22.8% | 1.14 | benchmark |

**Decision gate (agreed in advance, same as before):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY (1.24). **No variant passes.** V6b is the closest on total return and V6b-blend is the closest on risk, but neither passes all three legs at once.

## 1. Method — fixed in advance, no tuning after seeing results

- **Entry (all variants, identical):** volatile/high-beta names only — neoclouds IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ; memory MU, WDC, STX, SNDK; other beta>2 names AMD, COHR, CRDO, LRCX, NVDA, PLTR (17 names, same universe as V5) — on strict 8-condition Strong Buy (2 consecutive closes above 9 EMA + confluence ≥2 + weekly NOT in downtrend + QQQ above pivot + volume + close above 200-day + QQQ above its 200-day + Hurst 2-of-3 + regime UP + catalyst guard in 2026-10-27→11-06 only). **Tie-break FIXED: highest 20-day momentum.** 165 strict buys fired across the volatile universe in the window.
- **Park:** full barbells park 100% in SPY (Adj Close, total return) when flat. Blends are 80% SPY buy-hold + 20% volatile-only sleeve (cash when flat, no internal SPY park), daily rebalanced — same method as the blended test B1–B3, so the sleeve's wider-exit trades are isolated at small size.
- **Exits (fixed in advance):**
  - **V6a — 2× ATR(14) trailing stop only.** Stop = highest close since entry − 2×ATR(14), updated daily at the close; exit at that close if close < stop. No 9-EMA exit.
  - **V6b — weekly close below 21 EMA only.** Checked on the last trading day of each week; weekly EMA21 is computed on Friday weekly closes including that week; exit at that Friday close if close < weekly EMA21. No other exit.
  - **V6c — whichever of V6a / V6b comes first.**
  - **V5m — baseline reproduction.** Same entry and momentum tie-break as V6, exit = daily close below 9 EMA (the decisive V5 used a Sharpe tie-break and got −1.3%; V5m is the momentum tie-break version, so the V6 comparison is apples-to-apples).
- **Costs, window, benchmarks:** $10k, 7.5 bps/side, no slippage/tax, no look-ahead, entry/exit at signal close. Gate sub-periods G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24, G3 2025-10-27–2026-11-06. Returns are continuous-run, not restarted at each break.
- **No fundamental data** was used (price/volume only) — the fundamental score is left blank per the skill, not filled with a neutral placeholder.

## 2. Results — overall and per sub-period

### Overall (2022-10-03–2026-11-06)

| Variant | Total | Final $10k | Ann. | Sharpe | Max DD | Calmar | Volatile trades | Win % | Avg win | Avg loss | Avg hold (days) | Median hold | % time volatile | % time parked SPY | Frictionless |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V5m | +2.8% | $10,278 | +0.7% | 0.28 | −63.6% | 0.01 | 58 | 34.5% | +12.3% | −6.1% | 7.0 | 5 | 39.4% | 60.6% | +21.6% |
| V6a | −56.5% | $4,346 | −18.4% | −0.04 | −79.9% | −0.23 | 38 | 28.9% | +23.4% | −11.6% | 14.7 | 7 | 54.2% | 47.1% | −51.4% |
| V6b | +97.7% | $19,772 | +18.1% | 0.58 | −69.4% | 0.26 | 12 | 50.0% | +39.0% | −18.1% | 62.3 | 52 | 72.7% | 27.3% | +104.7% |
| V6c | −54.8% | $4,523 | −17.6% | −0.03 | −79.9% | −0.22 | 38 | 28.9% | +23.4% | −11.4% | 14.6 | 7 | 53.9% | 47.4% | −49.4% |
| V6a-blend | +58.3% | $15,826 | +11.9% | 0.69 | −28.6% | 0.41 | — (sleeve = V6a trades) | — | — | — | — | — | — | — | — |
| V6b-blend | +130.3% | $23,034 | +22.6% | 1.10 | −22.2% | 1.02 | — (sleeve = V6b trades) | — | — | — | — | — | — | — | — |
| SPY | +111.2% | $21,124 | +20.0% | 1.24 | −18.8% | 1.07 | — | — | — | — | — | — | — | — | — |
| QQQ | +145.6% | $24,561 | +24.5% | 1.14 | −22.8% | 1.08 | — | — | — | — | — | — | — | — | — |

### Dollar drawdown on a $523,000 portfolio

| Variant | Final on $523k | Max drawdown $ on $523k |
|---|---:|---:|
| V5m | $537,563 | −$332,609 |
| V6a | $227,293 | −$417,755 |
| V6b | $1,034,087 | −$363,131 |
| V6c | $236,550 | −$417,638 |
| V6a-blend | $827,683 | −$149,788 |
| V6b-blend | $1,204,658 | −$115,927 |
| SPY | $1,104,794 | −$98,090 |
| QQQ | $1,284,524 | −$119,078 |

### Gate sub-periods (total return)

| | G1 | G2 | G3 | Beats BOTH in |
|---|---:|---:|---:|---|
| V5m | −12.0% | +20.7% | −6.7% | none |
| V6a | −31.2% | −11.2% | −28.9% | none |
| V6b | +51.0% | +138.6% | −44.9% | G2 only (G1 misses QQQ by 0.1pp: +51.0% vs QQQ +51.1%) |
| V6c | −31.2% | −11.1% | −26.1% | none |
| V6a-blend | +14.3% | +33.5% | +3.1% | none |
| V6b-blend | +36.9% | +67.7% | −0.0% | G2 only |
| **SPY** | **+32.2%** | **+46.4%** | **+8.5%** | — |
| **QQQ** | **+51.1%** | **+54.8%** | **+5.0%** | — |

### Volatile trades vs SPY over the same windows

Compounding the volatile trades sequentially, vs compounding SPY (Adj Close) over exactly those same entry→exit windows:

| Variant | Volatile trades compounded | SPY over same windows |
|---|---:|---:|
| V5m | −19.3% | +46.4% |
| V6a | −69.6% | +35.7% |
| V6b | +62.9% | +69.7% |

Even the best wider exit (V6b) still underperforms SPY over its own trade windows. V6a's volatile trades lost −69.6% while SPY gained +35.7% in those same windows.

## 3. Why the wider exit did not fix it

**V6a — the 2× ATR stop was not actually wide, and it cannot catch gaps.** For these names a 2× ATR stop is only ~10–20% below the peak, and they move that much in a day or two — median hold was still only 7 days, barely longer than V5m's 5. The wins did get bigger (avg win +23.4% vs +12.3%), exactly as hypothesised, but the losses got bigger faster (avg loss −11.6% vs −6.1%) and the win rate fell (28.9% vs 34.5%). Worse, a close-based stop cannot protect against overnight gaps, which is how these names fall: APLD entered 2025-01-17 at $8.90, peaked $9.64, then gapped down on 2025-01-27 (open $8.22, close $6.48) for a −27.3% trade; CIFR entered 2026-07-21 at $22.89, peaked $25.82, then fell in successive gap-downs to $17.69 (−22.8%). The stop fires at the close *after* the gap has already happened. Result: V6a −56.5%, worse than the 9-EMA exit it was meant to improve on, with the worst drawdown in any test so far (−79.9%, −$417,755 on $523k).

**V6b — winners did run, but so did losers, and there are only 12 trades.** Avg hold 62 days, avg win +39.0%, win rate 50%. The two big winners carry almost everything: APLD 2025-06-03→11-21 **+105.6% in 120 days** and COHR 2025-11-25→2026-07-17 **+86.4% in 159 days**. But the weekly exit also let losers bleed: NBIS entered 2026-08-13 at $255.04 and was held 45 days to $165.47 (**−35.2%**) because the weekly close stayed above the weekly 21 EMA until October. G2 is a blowout (+138.6%) and G3 is a wipeout (−44.9%) — the whole variant is 12 trades, so one crash period erases the run-up. Total +97.7% still trails QQQ +145.6%, Sharpe 0.58 vs 1.24, maxDD −69.4%.

**V6c — the ATR stop dominates.** V6c is effectively identical to V6a (38 trades, −54.8% vs −56.5%): the 2× ATR stop fires first in essentially every trade, so the weekly exit never gets a chance to bind. Adding a second, wider exit on top of a tight one does nothing if the tight one always fires first.

**Blends — smaller size softened the fall, it did not create an edge.** V6b-blend (+130.3%, Sharpe 1.10, maxDD −22.2%) is the closest blend on risk — it passes the drawdown leg alone (3.4pp worse than SPY) — but it still fails QQQ overall, beats both benchmarks in only 1 of 3 periods, and misses the Sharpe leg. V6a-blend (+58.3%) fails everything. The V6b-blend's margin over SPY (+19.1pp overall) rests on the same 12-trade sleeve as V6b, so it inherits that fragility.

**V5m reproduction check.** The momentum tie-break V5 gives +2.8% (58 trades, 34.5% win, avg win +12.3% / avg loss −6.1%, volatile trades −19.3% vs SPY +46.4% over the same windows) vs the decisive Sharpe tie-break V5 at −1.3% (60 trades, 33.3% win, +10.18% / −5.08%). Same direction, same failure — the V5 failure is not a tie-break artefact.

## 4. What this does and does not show

- **Does show:** (1) The 9-EMA exit was not the (only) problem. Widening it to 2× ATR made things *worse*, not better, because gap risk and daily-move size dominate for high-beta names. (2) The weekly 21-EMA exit does let winners run (+105.6% APLD, +86.4% COHR), but it lets losers run just as far (−35.2% NBIS), and with only 12 trades in 4 years the result is concentrated, not diversified. (3) No wider-exit variant, full or blended, passes the agreed gate. (4) Friction is small here (V6b frictionless +104.7% → net +97.7%; V6a −51.4% → −56.5%) — this failure is not a costs story, it is a signal/exit story.
- **Does not show:** that a wider exit *could never* work — it shows these two fixed exits, on this entry, on this data, do not pass. It also does not show the dashboard system fails — as in the decisive test, the signals here are a recomputed proxy (trendline gate omitted, as documented there), and single-position total returns have already been shown to be implementation-fragile. The drawdown failures, however, are consistent across every implementation so far (−52.5% to −79.9% for the barbell family).
- **Regime note:** gate periods were pre-defined; sub-period labels are descriptive, not a separate test.

## 5. Recommendation

**Stay 100% SPY/QQQ. Do not trade rotation live — not V6a, not V6b, not the blends.**

The hypothesis was fair and worth testing, and the answer is clear: the exit was not the fix. V6a made it worse, V6b's gains are two trades in one period wiped out by the next, and neither survives the drawdown or consistency legs. Keep what is useful as guardrails for holdings already owned — catalyst guard, QQQ-below-200-day wait, level alerts, 8pm/8am notes as a decision aid — not as a rotation engine. If a next test is wanted, it should be a different, slower rule altogether (e.g. Faber 200-day trend-following on SPY/QQQ only, monthly), tested the same way with the same gate and the tie-break fixed in advance — not another exit-width tweak on this Strong-Buy rule. No exit width was tuned after seeing these results.

*End of report. Backtest only — no trades were placed, no orders, no positions changed.*
