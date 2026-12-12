# Test #52 — Backtest of the DISPLAYED daily-grade chart signals

**Directive (Ani, 2026-11-11):** looking at the ORCL and IREN verification charts from the parity work — "do you see how the buy and sell signals are actually losing money there? i need you to run backtest on that." Audit standard: chart-by-chart, trade-by-trade; a portfolio total alone does not satisfy it.

**What was tested — exactly what the charts draw, nothing re-derived.** Source: `h3-paper-trading/grade_actions_daily.json` (daily completed C5-V3 grades). Buy = first session of an A/A+ streak → enter at that session's close. Sell = first session the grade falls below A → exit at that session's close. Episodes still open at the last session (2026-11-10) are marked at the latest close and reported separately as OPEN. Prices are the `close_adj` series embedded in the actions file itself — the grading harness's adjusted closes, the same series the charts plot. **Price-only, no costs.** Window: the full file span, 2022-10-03 → 2026-11-10 (1,031 sessions).

**Reconciliation (hard requirement): PASS, exact.** The audit's trade list contains every Buy/Sell marker in the file and nothing else — file Buy 273 / audit 273; file Sell 269 / audit 269; 4 episodes open (MU, STX, WDC, SNDK), asserted per name. Protected artefacts (actions/markers files, grades.json, completed history) are md5-identical before and after the run; nothing live was touched.

---

## 1. ORCL — every episode

| # | Buy | Grade | Buy px | Sell | Grade | Sell px | Return | Sessions held | Best in-trade | Worst in-trade |
|---|-----|-------|--------|------|-------|---------|--------|------|------|------|
| 1 | 2023-04-20 | A+ | 90.88 | 2023-08-03 | B | 110.17 | **+21.22%** | 72 | +33.4% | −1.2% |
| 2 | 2023-08-11 | A | 108.74 | 2023-09-14 | C | 109.31 | **+0.53%** | 23 | +12.1% | −3.1% |
| 3 | 2024-07-12 | A | 141.13 | 2024-08-08 | B | 125.72 | **−10.92%** | 19 | +0.0% | −13.0% |
| 4 | 2025-02-20 | A | 172.39 | 2025-02-27 | B | 161.38 | **−6.39%** | 5 | +0.0% | −6.4% |
| 5 | 2025-03-10 | A | 145.74 | 2025-03-13 | B | 144.63 | **−0.76%** | 3 | +1.4% | −3.1% |
| 6 | 2025-05-30 | A | 162.72 | 2025-06-12 | B | 196.46 | **+20.74%** | 9 | +20.7% | +0.0% |
| 7 | 2025-06-23 | A | 203.52 | 2025-09-12 | C | 287.82 | **+41.42%** | 57 | +58.9% | +0.0% |
| 8 | 2026-05-12 | A+ | 185.50 | 2026-06-15 | B | 191.26 | **+3.11%** | 23 | +32.8% | −2.9% |

**ORCL totals:** 8 episodes, all closed. Win rate 62.5% (5 of 8). Mean episode **+8.62%**, median **+1.82%**. Compounded, trading every signal back-to-back: **+77.56%**. Buy-and-hold ORCL over the identical window (2022-10-03 close → 2026-11-10 close): **+97.72%**. The signals were invested only **20%** of sessions. (Framing note: measured from the first Buy date instead of the window start, buy-and-hold is +29.8% and the signals' +77.6% beats it — the signals did dodge the 2022 drawdown and the post-Sep-2025 collapse. Both framings are shown; the headline uses the identical-window framing throughout this report.)

**What Ani's eye caught is real, episode by episode:** 3 of the 8 trades lose money, and episodes 3 and 4 — the Jul 2024 and Feb 2025 Buys — **never traded above their entry close for a single session** (best in-trade +0.0%): the A printed at the local top, after the run, and the Sell came 19 and 5 sessions later at −10.9% and −6.4%. Those are the buy-high/sell-lower pairs visible on the chart. What the aggregate adds: two strong trend rides (episodes 6–7, +20.7% and +41.4%) more than pay for them, so ORCL's signals are net positive — but they still trail simply holding ORCL across the full window.

## 2. IREN — the file's own count

**Buys: 0. Sells: 0. Holds: 0.** Read directly from the actions file: across all 1,031 sessions IREN's daily completed grade was **B on 47 sessions and C on 984** — it never reached A/A+ on a single day, so the chart correctly shows no markers and the system never took a trade. For IREN, "no trades" is the result: the displayed system neither made nor lost money on it — and it also never once flagged the name Ani actually holds as buyable in four years.

## 3. Whole book — per name (every name with ≥1 episode)

Episodes = Buy markers; Win/Mean/Median over closed episodes; Compounded = trading that name's signals back-to-back, closed episodes (open episodes excluded, marked separately in the CSV); B&H = buy-and-hold over the name's full priced span in the file; Exposure = share of sessions the signals were invested.

| Ticker | Eps | Closed | Open | Win rate | Mean | Median | Compounded | B&H | Exposure |
|--------|-----|--------|------|----------|------|--------|-----------|-----|----------|
| CRWV | 7 | 7 | 0 | 14.3% | -12.86% | -15.75% | -62.59% | +21.82% | 11% |
| NEE | 17 | 17 | 0 | 23.5% | -2.18% | -1.76% | -31.96% | +19.08% | 19% |
| ANET | 15 | 15 | 0 | 40.0% | -1.82% | -0.90% | -28.70% | +538.94% | 21% |
| UNH | 7 | 7 | 0 | 42.9% | -2.62% | -3.75% | -17.38% | -15.08% | 10% |
| ASML | 9 | 9 | 0 | 44.4% | -0.29% | -1.70% | -4.15% | +262.28% | 17% |
| SNPS | 2 | 2 | 0 | 50.0% | -1.98% | -1.98% | -4.01% | +45.10% | 3% |
| NBIS | 1 | 1 | 0 | 0.0% | -3.39% | -3.39% | -3.39% | +570.00% | 3% |
| KO | 12 | 12 | 0 | 41.7% | -0.23% | -0.70% | -3.13% | +92.21% | 17% |
| GOOGL | 7 | 7 | 0 | 57.1% | +0.48% | +0.27% | +1.30% | +194.11% | 12% |
| CAT | 5 | 5 | 0 | 80.0% | +0.44% | +1.14% | +1.44% | +264.80% | 8% |
| PG | 2 | 2 | 0 | 50.0% | +2.07% | +2.07% | +3.83% | +46.71% | 3% |
| CORZ | 2 | 2 | 0 | 100.0% | +3.21% | +3.21% | +6.43% | +281.69% | 6% |
| WMT | 7 | 7 | 0 | 71.4% | +1.07% | +1.04% | +7.67% | +197.78% | 7% |
| JNJ | 3 | 3 | 0 | 33.3% | +4.18% | -1.44% | +11.59% | +92.75% | 7% |
| COHR | 15 | 15 | 0 | 46.7% | +2.28% | -0.97% | +11.80% | +492.66% | 29% |
| LIN | 12 | 12 | 0 | 50.0% | +1.00% | +0.01% | +11.86% | +99.37% | 18% |
| SLB | 3 | 3 | 0 | 33.3% | +5.50% | -5.03% | +12.82% | +43.25% | 12% |
| AMAT | 4 | 4 | 0 | 50.0% | +4.01% | +3.39% | +16.25% | +346.39% | 11% |
| META | 9 | 9 | 0 | 55.6% | +1.90% | +0.19% | +17.11% | +367.16% | 14% |
| LLY | 10 | 10 | 0 | 60.0% | +2.37% | +4.14% | +23.58% | +359.62% | 31% |
| ETN | 18 | 18 | 0 | 55.6% | +2.10% | +0.46% | +29.79% | +172.03% | 39% |
| AMD | 3 | 3 | 0 | 66.7% | +16.15% | +11.75% | +49.37% | +679.32% | 1% |
| KLAC | 7 | 7 | 0 | 42.9% | +8.02% | -0.23% | +62.91% | +401.33% | 37% |
| LRCX | 6 | 6 | 0 | 33.3% | +10.94% | -2.55% | +68.50% | +492.83% | 18% |
| TSM | 15 | 15 | 0 | 66.7% | +3.82% | +2.78% | +69.11% | +508.05% | 15% |
| ORCL | 8 | 8 | 0 | 62.5% | +8.62% | +1.82% | +77.56% | +97.72% | 20% |
| STX | 12 | 11 | 1 | 54.5% | +9.28% | +3.86% | +94.93% | +918.98% | 29% |
| CLS | 7 | 7 | 0 | 57.1% | +20.34% | +2.16% | +112.91% | +2473.45% | 26% |
| GE | 12 | 12 | 0 | 75.0% | +7.99% | +2.15% | +127.60% | +770.42% | 36% |
| WDC | 13 | 12 | 1 | 50.0% | +12.21% | +1.51% | +176.33% | +1029.18% | 30% |
| AVGO | 4 | 4 | 0 | 100.0% | +48.01% | +18.91% | +268.50% | +670.71% | 47% |
| NVDA | 6 | 6 | 0 | 33.3% | +64.05% | -3.89% | +315.57% | +1254.69% | 49% |
| MU | 12 | 11 | 1 | 27.3% | +67.49% | -5.25% | +593.57% | +1329.67% | 48% |
| SNDK | 1 | 0 | 1 | — | — | — | — | +2288.86% | 70% |

20 further names in the 54-name book never produced a single Buy in four years (AAPL, APLD, ARM, CDNS, CIFR, COP, COST, CRDO, CVX, EOG, HD, IREN, JPM, MSFT, PLTR, QQQ, SCHD, WULF, XLE, XOM) — including MSFT, AAPL and PLTR, which buy-and-hold returned +129%, +149% and +1,949% over the same span while the displayed system sat out entirely.

**Names whose displayed signals lose money in aggregate — Ani is right on every one of these 8:** **CRWV −62.6%** (7 episodes, 14.3% win rate — the worst record in the book), **NEE −32.0%**, **ANET −28.7%**, **UNH −17.4%**, **ASML −4.2%**, **SNPS −4.0%**, **NBIS −3.4%** (single episode), **KO −3.1%**.

**Book aggregate (closed episodes):** 273 episodes (269 closed, 4 open). Win rate **49.8%** — a coin flip. Mean episode **+7.84%**, but the **median episode is −0.14%**: the typical displayed trade loses a little. Mean hold 24 sessions. 25 of 33 names with closed episodes are net positive; 8 lose (above). **The displayed signals trail buy-and-hold on all 33 names with closed episodes — zero exceptions.** Part of that gap is mechanical (the signals sit in cash ~79% of sessions in a window where holding almost anything paid), but a timing system that is out of the market four days in five has to *win* its in-days to justify itself — and at the median it does not.

The open episodes, for completeness (marked 2026-11-10, not counted above): SNDK +1738% (bought 2025-08-25 @ 46.78, still A), MU −22.9% (bought 2026-08-18 @ 940.61), STX and WDC one open each — full rows in the CSV.

## 4. Verdict

**ORCL: Ani is right about the trades she can see, and the aggregate only partly acquits the signals.** Three of eight trades lose; two Buys were printed at local tops and never showed a profit for one session. Net, ORCL's signals made +77.6% — carried by two mid-2025 trend rides — yet still trailed holding ORCL (+97.7%) across the same window while being invested a fifth of the time.

**Across the book: the displayed daily-grade signals, traded name-by-name exactly as drawn, do not earn their timing.** The median trade loses (−0.14%), the win rate is 49.8%, 8 of 33 traded names lose money outright (CRWV catastrophically), 20 names never get a Buy at all, and no traded name beats simply holding it. The positive book mean (+7.8%) is not the typical signal working — it is four enormous trend rides (MU +755% over 240 sessions, NVDA +402%, AVGO +149%, CLS +123%) carrying 269 trades.

**Diagnosis — one line per pattern, no fix proposed:**
- **Late entries at turns:** 79 of 269 closed episodes (29%) never traded even +1% above their entry close and closed negative — the A/A+ vote confirms strength only after a run, so a large share of Buys print at local tops (ORCL episodes 3–4 are the type case).
- **Late exits / give-back:** the average closed episode gives back **8.0pp** from its in-trade peak before the below-A Sell prints; 22 episodes were up ≥5% in-trade and still closed negative — the grade falls below A only after the move has already reversed.
- **What actually makes the money is streak persistence, not the signal edges:** when an A-streak survives for months the system rides a real trend (the four episodes above); the median streak is 24 sessions and adds nothing.
- **Absence is also a cost:** the grade bar is so rarely met that 20 of 54 names — including some of the window's biggest winners — never display a Buy in four years.

**One follow-up, proposed for separate registration only:** test whether a persistence filter on entry (e.g. buy only once an A-streak has already survived k sessions) removes the never-profitable top-tick entries without killing the long trend rides that carry the book.

## Artefacts
- Script: `chart-signal-backtest-2026-11-11.py`
- Full trade list (all 273 episodes, incl. peak/trough per episode): `chart_signal_backtest_trades.csv`
- Results JSON (per-name stats, aggregates, reconciliation): `chart_signal_backtest_results.json`
- Register: experiment-register.md, #52.
