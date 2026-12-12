# Pullback-Entry Test — Strong Buy as Watch, Enter Only on Pullback + Reclaim (Track A)
**Date run:** 2026-11-08 · **Starting capital:** $10,000 · **Costs:** 7.5 bps/side, no slippage/tax
**Test window:** 2022-10-03 to 2026-11-06 (1,029 trading days in window; signals start after a 200-day warm-up)
**Script:** `pullback-entry-test-2026-11-07.py` in this folder · **Trade logs:** `trades_pullback.csv`, `triggers_pullback.csv`, `trades_pullback_sleeve.csv` in this folder
**Data:** yfinance daily closes 2022-01-03..2026-11-06, 55 tickers, re-fetched for this run (/tmp is ephemeral — the blended/wider-exit price cache was gone; re-fetch matches: 1,217 bars, SPY $685.24 on 2025-10-27 → $735.29 on 2026-11-06, QQQ $628.09 → $656.10, matching the dashboard exactly). Split-adjusted Close for signals, Adj Close for total-return benchmarks / parked SPY.

## Verdict first — NONE PASS. Stay 100% SPY/QQQ. Do not trade rotation live.

| Variant | Overall total | Beats SPY & QQQ overall? | Gates beaten (of 3) | Max DD vs SPY −18.8% | Sharpe vs SPY 1.24 | PASS / FAIL |
|---|---:|---|---|---:|---:|---|
| PULLBACK (full barbell, park in SPY) | +233.5% | Yes (+233.5% vs SPY +111.2%, QQQ +145.6%) | 3 of 3 | −64.5% (45.7pp worse) | 0.79 | **FAIL — drawdown, Sharpe** |
| PULLBACK-blend (80% SPY / 20% pullback sleeve, cash when flat) | +140.3% | No (fails QQQ +145.6% by 5.4pp) | 1 of 3 (G3 only) | −18.2% (0.6pp *better* than SPY) | 1.21 | **FAIL — total return, consistency, Sharpe (by 0.03)** |
| SPY buy-hold (total, Adj Close) | +111.2% | — | — | −18.8% | 1.24 | benchmark |
| QQQ buy-hold (total, Adj Close) | +145.6% | — | — | −22.8% | 1.14 | benchmark |

**Decision gate (agreed in advance, same as before):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY (1.24). **No variant passes.** The full pullback barbell is the first variant in this whole series to beat both benchmarks in all 3 sub-periods — and it still fails, because it buys that return with a −64.5% drawdown. The blend passes the drawdown leg and nearly passes Sharpe, but fails total return and consistency.

## 1. Method — fixed in advance, no tuning after seeing results

- **Universe:** volatile/high-beta names only — neoclouds IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ; memory MU, WDC, STX, SNDK; other beta>2 names AMD, COHR, CRDO, LRCX, NVDA, PLTR (17 names, same as V5/V6).
- **Trigger:** strict 8-condition Strong Buy (2 consecutive closes above 9 EMA + confluence ≥2 + weekly NOT in downtrend + QQQ above pivot + volume + close above 200-day + QQQ above its 200-day + Hurst 2-of-3 + regime UP + catalyst guard in 2026-10-27→11-06 only). **A trigger is a WATCH, not a buy. No shares are bought on the trigger day.**
- **Entry (pullback + reclaim, fixed in advance):** within the next **10 trading days** after the trigger, the daily **close** must first touch the daily 21 EMA (**close ≤ 21 EMA** — close-based, chosen for consistency with the close-based signals; the intraday low is NOT used), and then a later daily **close back above the 21 EMA**. Enter at that reclaim close. If no pullback+reclaim within 10 trading days, the trigger expires. A fresh Strong Buy while a watch is active resets the watch (new trigger, new 10-day window, touched reset). Watches are tracked even while the portfolio holds another name; a reclaim while holding is counted as skipped-holding.
- **Exit:** weekly close below the 21 EMA only (Friday close, exit Friday close — same as V6b, the best exit so far). No exit on the entry day itself.
- **Park:** full barbell parks 100% in SPY (Adj Close, total return) when flat. Blend is 80% SPY buy-hold + 20% pullback sleeve (cash when flat), daily rebalanced — same method as the blended test and V6 blends.
- **Tie-break FIXED in advance: highest 20-day momentum** if two names reclaim on the same day. Single position only.
- **Costs, window, benchmarks:** $10k, 7.5 bps/side, no slippage/tax, no look-ahead, entry/exit at signal close. Gate sub-periods G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24, G3 2025-10-27–2026-11-06. Returns are continuous-run, not restarted at each break.
- **No fundamental data** was used (price/volume only) — the fundamental score is left blank per the skill, not filled with a neutral placeholder.
- **The put-selling leg (Track B) is NOT part of this backtest.** Historical options premiums/IV are not in price data and must not be approximated or invented (no Black-Scholes / guessed-IV backtest). Track B is forward paper-tracking only, separately (`put-paper-tracking.md`).

## 2. Results — overall and per sub-period

### Overall (2022-10-03–2026-11-06)

| Variant | Total | Final $10k | Ann. | Sharpe | Max DD | Calmar | Volatile trades | Win % | Avg win | Avg loss | Avg hold (days) | Median hold | % time volatile | % time parked SPY | Frictionless |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| PULLBACK | +233.5% | $33,354 | +34.2% | 0.79 | −64.5% | 0.53 | 9 | 66.7% | +32.2% | −13.1% | 70.4 | 66 | 61.6% | 38.3% | +240.4% |
| PULLBACK-blend | +140.3% | $24,025 | +23.9% | 1.21 | −18.2% | 1.31 | — (sleeve = 9 trades) | — | — | — | — | — | — | — | — |
| SPY | +111.2% | $21,124 | +20.0% | 1.24 | −18.8% | 1.07 | — | — | — | — | — | — | — | — | — |
| QQQ | +145.6% | $24,561 | +24.5% | 1.14 | −22.8% | 1.08 | — | — | — | — | — | — | — | — | — |

### Dollar drawdown on a $523,000 portfolio

| Variant | Final on $523k | Max drawdown $ on $523k |
|---|---:|---:|
| PULLBACK | $1,744,400 | −$337,272 |
| PULLBACK-blend | $1,256,482 | −$95,003 |
| SPY | $1,104,795 | −$98,090 |
| QQQ | $1,284,524 | −$119,078 |

### Gate sub-periods (total return)

| | G1 | G2 | G3 | Beats BOTH in |
|---|---:|---:|---:|---|
| PULLBACK | +54.4% | +67.7% | +29.8% | **3 of 3** |
| PULLBACK-blend | +36.2% | +48.7% | +18.2% | G3 only (G1 misses QQQ +51.1%, G2 misses QQQ +54.8%) |
| **SPY** | **+32.2%** | **+46.4%** | **+8.5%** | — |
| **QQQ** | **+51.1%** | **+54.8%** | **+5.0%** | — |

### Volatile trades vs SPY over the same windows

Compounding the volatile trades sequentially, vs compounding SPY (Adj Close) over exactly those same entry→exit windows:

| Variant | Volatile trades compounded | SPY over same windows |
|---|---:|---:|
| PULLBACK (9 trades) | **+152.7%** | +56.9% |
| V6b (12 trades, for comparison) | +62.9% | +69.7% |
| V5m (58 trades, for comparison) | −19.3% | +46.4% |

This is the first variant in the series where the volatile trades beat SPY over their own windows — by a wide margin. But it is 9 trades, and one of them (WDC, below) carries most of it: without the WDC trade, the other 8 trades compound to only about +9%.

## 3. Triggers — most Strong Buys never become a trade

| Trigger outcome (165 strict buys in window) | Count | Share |
|---|---:|---:|
| Entered (pullback + reclaim within 10 days) | 9 | 5.5% |
| Expired (no pullback+reclaim in 10 days) | 110 | 66.7% |
| Skipped — reclaim while holding another name | 39 | 23.6% |
| Still pending at end of window (Nov 6, 2026) | 7 | 4.2% |

Only 1 in 18 Strong Buys turns into a position. Two-thirds expire because the price never closes back down to its 21 EMA within 10 days — in a strong uptrend the 21 EMA trails well below the price, so a close below it in 10 days needs a sharp drop. And nearly a quarter of triggers are wasted because the single-position portfolio is already holding another name for 60–90 days when they reclaim.

### The 9 pullback trades

| Ticker | Trigger | Trigger px | Entry | Entry px | Exit | Exit px | Net | Hold (days) | Pullback depth* |
|---|---|---|---|---|---|---|---|---|---|
| CIFR | 2023-05-30 | $2.45 | 2023-06-12 | $2.42 | 2023-08-25 | $2.97 | +22.7% | 52 | +1.2% |
| PLTR | 2023-09-28 | $15.77 | 2023-10-04 | $15.73 | 2024-01-05 | $15.98 | +1.6% | 64 | +0.3% |
| COHR | 2024-01-09 | $42.37 | 2024-01-11 | $42.50 | 2024-04-19 | $49.26 | +15.9% | 68 | −0.3% |
| NVDA | 2024-04-26 | $87.74 | 2024-05-02 | $85.82 | 2024-09-06 | $102.83 | +19.8% | 87 | +2.2% |
| NVDA | 2024-09-12 | $119.14 | 2024-09-19 | $117.87 | 2025-01-31 | $120.07 | +1.9% | 91 | +1.1% |
| IREN | 2025-01-23 | $12.28 | 2025-02-05 | $11.07 | 2025-02-21 | $10.88 | −1.7% | 11 | +9.9% |
| NVDA | 2025-08-26 | $181.77 | 2025-09-10 | $177.33 | 2025-12-12 | $175.02 | −1.3% | 66 | +2.4% |
| WDC | 2025-12-19 | $181.08 | 2026-01-02 | $187.70 | 2026-08-07 | $434.30 | **+131.4%** | 149 | −3.7% |
| NBIS | 2026-07-31 | $190.41 | 2026-08-12 | $259.20 | 2026-10-16 | $165.47 | **−36.2%** | 46 | −36.1% |

\* Pullback depth = (trigger price − entry price) / trigger price. Positive = bought below the trigger price. **Average pullback depth is −2.6% — on average the entry was 2.6% ABOVE the trigger price, not below it.** Only 6 of 9 entries were below the trigger price, and the two that matter most were above it.

## 4. Why the pullback did not fix it — three findings

**1. A pullback to a rising 21 EMA is not a discount.** The 21 EMA rises with the price, so by the time the price touches it and reclaims, the EMA — and the entry price — can be well above the trigger price. NBIS is the extreme case: trigger Jul 31, 2026 at $190.41, then the price ran, pulled back to closes of $184–$193 on Aug 6–11 (below its 21 EMA), and then **gapped +34% in one day to $259.20 on Aug 12** — that gap-up close was the "reclaim", so the entry bought the gap. It then fell to $165.47 (−36.2%). The pullback rule, as defined on closes, can still buy a vertical move.

**2. The weekly exit still lets winners round-trip — and this time the round-trip is the whole drawdown.** WDC entered Jan 2, 2026 at $187.70, peaked at **$746.23 on Jun 18, 2026** (portfolio peak $93,559 on a $10k start), and the weekly close stayed above the weekly 21 EMA all the way down to the Aug 7 exit at $434.30 (+131.4% kept, ~half the peak gain given back). Then NBIS lost −36.2%, and the parked SPY leg fell into the Nov 5 crash. Peak-to-trough: **−64.5%, trough Nov 5, 2026, −$337,272 on $523k.** The drawdown is not a slow bleed — it is one peak gain round-tripping plus one bad trade, in G3. Sub-period drawdowns: G1 −48.6%, G2 −34.4%, G3 −64.5%.

**3. Nine trades is not a system, it is a sample.** Win rate improved (66.7% vs V6b 50% vs V5m 34.5%), avg win +32.2% vs avg loss −13.1%, avg hold 70 days — the pullback filter did select better trades. But with 9 trades in 4 years, one WDC (+131.4%) and one NBIS (−36.2%) decide the verdict. A rule that fires 165 times and trades 9 times, and whose headline return depends on a single memory-stock run, cannot be trusted as a repeatable edge — and its drawdown failure is not a small miss, it is 45.7pp worse than SPY.

**The blend is the closest thing to a pass on risk, and it still fails.** PULLBACK-blend has a *smaller* drawdown than SPY (−18.2% vs −18.8%), Sharpe 1.21 vs 1.24, Calmar 1.31 vs SPY 1.07 — on risk it is essentially SPY. But it fails QQQ overall by 5.4pp and beats both benchmarks in only 1 of 3 periods, and its return rests on the same 9 trades (one WDC trade). A 0.03 Sharpe miss and a 5.4pp total-return miss on a 9-trade sleeve is noise, not an edge.

## 5. What this does and does not show

- **Does show:** (1) Waiting for a pullback *does* improve trade quality — win rate 66.7%, volatile trades +152.7% vs SPY +56.9% over the same windows, the first such win in this series. (2) It does not fix the drawdown: −64.5% full, because the weekly exit lets a peak gain round-trip and a gap-up reclaim can still buy the top. (3) The entry is far rarer than the trigger: 5.5% of Strong Buys become trades, so most of the system's "signal" is waiting. (4) Friction is small (frictionless +240.4% → net +233.5%) — this is a signal/exit story, not a costs story.
- **Does not show:** that a pullback entry *could never* work — it shows this definition (close ≤ 21 EMA, reclaim within 10 days, weekly-21-EMA exit, single position) does not pass on this data under this gate. A different pullback definition (e.g. entry capped at no more than X% above the touch price, or a trailing stop to protect peak gains) is a different test, not a tweak to this one. It also does not show the dashboard system fails — as in prior tests, the signals here are a recomputed proxy (trendline gate omitted, as documented in the decisive test), and single-position total returns have been shown to be implementation-fragile. The drawdown failure, however, is consistent across every implementation so far.
- **Regime note:** gate periods were pre-defined; sub-period labels are descriptive, not a separate test.

## 6. Recommendation

**Stay 100% SPY/QQQ. Do not trade rotation live — not the full pullback barbell, not the 80/20 blend.**

The pullback idea was the most promising handling of the peak-chasing finding, and it genuinely improved trade quality — but on 9 trades, with a −64.5% drawdown driven by one round-tripped peak and one gap-up entry, it does not pass the gate we agreed. Keep what is useful as guardrails for holdings already owned — catalyst guard, QQQ-below-200-day wait, level alerts, 8pm/8am notes as a decision aid — not as a rotation engine. The put leg (Track B) continues forward on paper only (`put-paper-tracking.md`); it is not backtested and must not be quoted as a backtested return.

If a next test is wanted, the honest next steps are a different, slower rule altogether (e.g. Faber 200-day trend-following on SPY/QQQ only, monthly), or a pullback test with a *different* exit that protects peak gains (e.g. a trailing stop) — tested the same way, with the same gate, and the entry/exit definitions fixed in advance. Do not keep tuning this rule's pullback window, EMA, or exit until it passes — that would be overfitting to one WDC trade.

*End of report. Backtest only — no trades were placed, no orders, no positions changed.*
