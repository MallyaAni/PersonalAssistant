# Pivot-Retrace Test — Retrace to the 21 / 50 EMA Pivot as Entry (and Exit)
**Date run:** 2026-11-08 · **Starting capital:** $10,000 · **Costs:** 7.5 bps/side, no slippage/tax
**Test window:** 2022-10-03 to 2026-11-06 (1,029 trading days in window; signals start after a 200-day warm-up)
**Script:** `pivot-retrace-test-2026-11-07.py` in this folder · **Trade logs:** `trades_pivot_R21.csv`, `trades_pivot_R50.csv`, `trades_pivot_R21_sleeve.csv`, `trades_pivot_R50_sleeve.csv` · **Trigger logs:** `triggers_pivot_R21.csv`, `triggers_pivot_R50.csv`
**Data:** yfinance daily closes 2022-01-03..2026-11-06, 55 tickers (reused the pullback-test price cache; re-verified: SPY $685.24 on 2025-10-27 → $735.29 on 2026-11-06, QQQ $628.09 → $656.10, matching the dashboard exactly). Split-adjusted Close for signals, Adj Close for total-return benchmarks / parked SPY.

## Verdict first — NONE PASS. Stay 100% SPY/QQQ. Do not trade rotation live.

| Variant | Overall total | Beats SPY & QQQ overall? | Gates beaten (of 3) | Max DD vs SPY −18.8% | Sharpe vs SPY 1.24 | PASS / FAIL |
|---|---:|---|---|---:|---:|---|
| R21 — retrace to 21 EMA, park SPY | −65.8% | No | 0 of 3 | −82.7% (63.9pp worse) | −0.24 | **FAIL — everything** |
| R50 — retrace to 50 EMA, park SPY | −53.3% | No | 0 of 3 | −62.0% (43.2pp worse) | −0.14 | **FAIL — everything** |
| R21-blend (80% SPY / 20% R21 sleeve) | +59.2% | No | 0 of 3 | −23.3% (4.5pp worse) | 0.69 | **FAIL — total return, consistency, Sharpe** |
| R50-blend (80% SPY / 20% R50 sleeve) | +62.8% | No | 0 of 3 | −21.6% (2.8pp worse) | 0.75 | **FAIL — total return, consistency, Sharpe** |
| SPY buy-hold (total, Adj Close) | +111.2% | — | — | −18.8% | 1.24 | benchmark |
| QQQ buy-hold (total, Adj Close) | +145.6% | — | — | −22.8% | 1.14 | benchmark |

**Decision gate (agreed in advance, same as before):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY (1.24). **No variant passes.** Both blends pass the drawdown leg alone (within 5pp of SPY) and fail everything else.

## 1. Method — fixed in advance, no tuning after seeing results

- **Ani's idea, in her words:** when the trend changes, the stock breaks the 9 EMA, hits the 21 or 50 EMA or a key level, then retraces back to a pivot point before continuing the trend — that retrace-to-pivot should be the best entry (in an uptrend) or exit (in a downtrend).
- **Universe:** all 55 watchlist tickers EXCEPT SPY (the park asset — buying it would be circular) and VIXY (inverse-volatility ETF, not a long trend name): 53 tradeable names, including QQQ. This is broader than the pullback test, which used volatile-only + Strong Buy only.
- **Trigger (long):** Balanced Buy — daily close above 9 EMA (reclaim: prev close ≤ prev 9 EMA) + confluence ≥2 + weekly NOT in downtrend + QQQ above its pivot + volume above 20-day average + no catalyst guard in 2026-10-27→11-06. Same 5-condition definition as the decisive test; the trendline gate is OMITTED from the proxy, as documented in the decisive test.
- **Pivot = the EMA only.** A "key level" in this test is the 21 EMA (R21) or the 50 EMA (R50) — no per-ticker horizontal pivots invented from chart reading. Stated limitation: a real chart pivot (prior swing high / support level) is not tested here.
- **R21 entry:** after the trigger, price must REACH the 21 EMA (daily close ≥ 21 EMA) within 5 trading days of the trigger (trigger day = day 0; if the trigger close is already ≥ 21 EMA, reached on day 0), then PULL BACK to it (daily close ≤ 21 EMA) within 10 trading days of the trigger, then RECLAIM it (next daily close > 21 EMA, also within 10 trading days). Enter at that reclaim close. If no reach/pullback/reclaim in window, the trigger expires. A fresh Balanced Buy while a watch is active resets the watch (the old trigger row is logged as "superseded-reset").
- **R50 entry:** same, with the 50 EMA instead of the 21 EMA.
- **Exit (both):** weekly close below the entry EMA (21 for R21, 50 for R50), exit Friday close. Weekly EMA computed from Friday weekly closes, reindexed to the daily calendar (same as V6b / pullback test). No exit on the entry day. This is also the downtrend exit: a break of the 9 EMA down, retrace to the EMA/pivot, and failure to reclaim it (weekly close below it) is the exit — no short positions are taken in this test.
- **Park:** full barbells park 100% in SPY (Adj Close, total return) when flat. Blends are 80% SPY buy-hold + 20% retrace sleeve (cash when flat), daily rebalanced — same method as the blended test.
- **Tie-break FIXED in advance: highest 20-day momentum.** Single position only.
- **Costs, window, benchmarks:** $10k, 7.5 bps/side, no slippage/tax, no look-ahead, entry/exit at signal close. Gate sub-periods G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24, G3 2025-10-27–2026-11-06. Returns are continuous-run, not restarted at each break.
- **No fundamental data** was used (price/volume only) — the fundamental score is left blank per the skill, not filled with a neutral placeholder.

## 2. Results — overall and per sub-period

### Overall (2022-10-03–2026-11-06)

| Variant | Total | Final $10k | Ann. | Sharpe | Max DD | Calmar | Trades | Win % | Avg win | Avg loss | Avg hold (days) | Median hold | % time invested | % time parked SPY | Frictionless |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R21 | −65.8% | $3,422 | −23.1% | −0.24 | −82.7% | −0.28 | 33 | 33.3% | +7.6% | −7.6% | 27.6 | 10 | 88.6% | 11.3% | −63.6% |
| R50 | −53.3% | $4,666 | −17.0% | −0.14 | −62.0% | −0.27 | 16 | 31.3% | +7.9% | −10.3% | 58.3 | 24.5 | 90.6% | 9.3% | −51.8% |
| R21-blend | +59.2% | $15,922 | +12.0% | 0.69 | −23.3% | 0.52 | — (sleeve = 33) | — | — | — | — | — | — | — | — |
| R50-blend | +62.8% | $16,285 | +12.7% | 0.75 | −21.6% | 0.59 | — (sleeve = 16) | — | — | — | — | — | — | — | — |
| SPY | +111.2% | $21,124 | +20.0% | 1.24 | −18.8% | 1.07 | — | — | — | — | — | — | — | — | — |
| QQQ | +145.6% | $24,561 | +24.5% | 1.14 | −22.8% | 1.08 | — | — | — | — | — | — | — | — | — |

### Dollar drawdown on a $523,000 portfolio

| Variant | Final on $523k | Max drawdown $ on $523k |
|---|---:|---:|
| R21 | $178,953 | −$432,325 |
| R50 | $244,022 | −$324,219 |
| R21-blend | $832,727 | −$121,766 |
| R50-blend | $851,705 | −$112,983 |
| SPY | $1,104,795 | −$98,090 |
| QQQ | $1,284,524 | −$119,078 |

### Gate sub-periods (total return)

| | G1 | G2 | G3 | Beats BOTH in |
|---|---:|---:|---:|---|
| R21 | +23.4% | −51.4% | −41.0% | none (G1 misses both) |
| R50 | +1.4% | −21.2% | −42.5% | none |
| R21-blend | +30.7% | +20.9% | +1.0% | none |
| R50-blend | +25.4% | +30.3% | −1.1% | none |
| **SPY** | **+32.2%** | **+46.4%** | **+8.5%** | — |
| **QQQ** | **+51.1%** | **+54.8%** | **+5.0%** | — |

### Trades vs SPY over the same windows

Compounding the retrace trades sequentially, vs compounding SPY (Adj Close) over exactly those same entry→exit windows:

| Variant | Retrace trades compounded | SPY over same windows |
|---|---:|---:|
| R21 (33 trades) | **−64.1%** | **+108.3%** |
| R50 (16 trades) | **−58.7%** | **+81.1%** |
| Pullback test (9 trades, for comparison) | +152.7% | +56.9% |

This is the worst such comparison in the whole series: the retrace trades lost about two-thirds of their value while simply holding SPY over those exact same windows would have roughly doubled the money.

## 3. Triggers — most Balanced Buys never become a trade, and the ones that do mostly lose

| Trigger outcome (1,245 Balanced Buys in window) | R21 | R50 |
|---|---:|---:|
| Entered (reach + pullback + reclaim in window) | 33 (2.7%) | 16 (1.3%) |
| Expired (no reach/pullback/reclaim in 10 days) | 689 (55.3%) | 819 (65.8%) |
| Skipped — reclaim while holding another name | 304 (24.4%) | 167 (13.4%) |
| Superseded — fresh trigger reset the watch | 219 (17.6%) | 243 (19.5%) |
| Still pending at end of window | 0 | 0 |

Only 1 in 37 (R21) / 1 in 78 (R50) Balanced Buys turns into a position. The single-position portfolio was invested 88.6% (R21) / 90.6% (R50) of the time, so a quarter of R21 triggers were wasted on reclaims while already holding.

### 3 largest winning and losing trades per variant

| R21 wins | | R21 losses | |
|---|---|---|---|
| LRCX 2023-03-16→2023-09-15 | +20.9% (126 days) | CORZ 2024-12-16→2025-01-31 | −25.9% (30 days) |
| LRCX 2024-01-11→2024-07-19 | +20.6% (130 days) | CRDO 2024-07-23→2024-09-06 | −20.2% (32 days) |
| COHR 2026-03-16→2026-07-17 | +12.2% (85 days) | CIFR 2023-03-02→2023-03-10 | −17.0% (6 days) |

| R50 wins | | R50 losses | |
|---|---|---|---|
| LIN 2023-02-22→2024-12-13 | +31.9% (456 days) | NBIS 2026-08-25→2026-10-16 | −25.5% (37 days) |
| LIN 2022-10-21→2022-10-28 | +4.7% (5 days) | APLD 2024-12-24→2025-03-14 | −20.2% (53 days) |
| AVGO 2022-11-10→2022-11-11 | +2.3% (1 day) | ANET 2025-10-15→2026-03-27 | −15.8% (112 days) |

The result does NOT rest on 1–2 trades the way the pullback test did with WDC: R21's best win is +20.9% and its losses are just as large. R50 is more concentrated — the LIN +31.9% trade (456 days, the only big win) is doing a lot of the work, and without it R50 would be worse still.

## 4. Why the pivot retrace did not work — three findings

**1. The trigger is too weak, so the "retrace" is usually a falling knife, not a pivot retest in a healthy trend.** Balanced Buy fires 1,245 times in 4 years across 53 names — roughly once a week somewhere — because a single daily reclaim above the 9 EMA, with only confluence ≥2 and a weekly structure filter, happens constantly in chop and in downtrends. Contrast the pullback test: its Strict 8-condition Strong Buy fired only 165 times, and its trades won 66.7% with avg win +32.2% vs avg loss −13.1%. Here the win rate is ~33% and avg win ≈ avg loss (R21 +7.6% vs −7.6%; R50 +7.9% vs −10.3%) — no asymmetry, no edge. The entry was, on average, slightly *below* the trigger price (R21 −1.2%, R50 −2.0%), so the "buy the retrace cheaper" part worked a little — and it still lost, because the trend did not continue after the reclaim.

**2. The reclaim usually failed within two weeks.** R21 median hold is 10 days: the weekly close fell back below the 21 EMA almost immediately after entry in most trades. The pattern Ani described — break, hit the EMA, retrace, then continue — is real when it happens, but in this test the retrace was more often the *start of the next leg down* (or the reclaim was a dead-cat bounce) than a continuation. R21's G2 is where it died: 18 trades compounded −56.7%, max drawdown −72.3% in that period alone. R50 held longer (median 24.5 days) and lost more slowly, but still lost in every period.

**3. Friction is not the story.** R21 frictionless −63.6% → net −65.8%; R50 −51.8% → −53.3%. Costs are ~2pp over 4 years. This is a signal failure, not a costs story — same as every other variant in this series.

**What the blends show:** the 80/20 blends (+59.2% / +62.8%) are dragged down by a sleeve that lost half to two-thirds of its value. They pass the drawdown leg alone (R21-blend −23.3%, R50-blend −21.6%, both within 5pp of SPY's −18.8%) but fail total return (both trail SPY by ~50pp and QQQ by ~85pp), consistency (0 of 3 gates), and Sharpe (0.69 / 0.75 vs 1.24).

## 5. What this does and does not show

- **Does show:** (1) A retrace-to-EMA entry after a *Balanced* Buy does not work — it loses money in every sub-period, with a −82.7% (R21) / −62.0% (R50) drawdown. (2) The difference from the pullback test is the trigger, not the retrace idea itself: Strong Buy + pullback won, Balanced Buy + retrace lost, on the same data and the same exit family. Trigger quality decides whether a retrace is a pivot retest or a falling knife. (3) The weekly-EMA exit does act as the downtrend exit Ani described — positions were cut when the weekly close failed to hold the pivot — but it cut them after the loss, not before it: median 10 days (R21) is not enough time for a trend to continue, and the exit cannot protect against the gap-downs and fast reversals that follow a failed reclaim.
- **Does not show:** that a retrace entry *could never* work — it shows this definition (Balanced Buy trigger, reach-in-5 / pullback+reclaim-in-10 on closes, EMA-only pivot, weekly-EMA exit, single position) does not pass on this data under this gate. Two untested variations remain honest possibilities, not conclusions: (a) the same retrace entry after a *Strong* Buy trigger on the full universe (the pullback test did this on volatile names only, 9 trades — a full-universe version would have more trades, but it is a new test, not a tweak to this one); (b) a real chart pivot (prior swing high / horizontal support) instead of an EMA — that would need per-ticker level definitions fixed in advance, which this test deliberately did not invent. Neither should be assumed to work.
- **Regime note:** gate periods were pre-defined; sub-period labels are descriptive, not a separate test. As in prior tests, the signals here are a recomputed proxy (trendline gate omitted, as documented in the decisive test), and single-position total returns have been shown to be implementation-fragile. The drawdown and win/loss-asymmetry failures, however, are consistent across every implementation so far.

## 6. Recommendation

**Stay 100% SPY/QQQ. Do not trade rotation live — not R21, not R50, not the blends.**

Ani's intuition about the pattern is right as a description of what a healthy trend *looks like* when it works — break, hit the EMA, retrace, continue. The test says it does not work as a *systematic entry rule* off a Balanced Buy trigger: most of the time the retrace is not a pivot retest, it is the next leg down, and the reclaim does not hold. The one version of this idea that did show trade quality — Strong Buy + pullback, volatile only — had 9 trades and a −64.5% drawdown, so it did not pass either. Keep what is useful as guardrails for holdings already owned — catalyst guard, QQQ-below-200-day wait, level alerts, 8pm/8am notes as a decision aid — not as a rotation engine. If a next test is wanted, the honest next steps are a different, slower rule altogether (e.g. Faber 200-day trend-following on SPY/QQQ only, monthly), tested the same way with the same gate and definitions fixed in advance — not further tuning of this rule's EMA, window, or trigger, which would be overfitting to a losing rule.

*End of report. Backtest only — no trades were placed, no orders, no positions changed.*
