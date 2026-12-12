# Grade-change profit audit — do the grade changes actually make money?

Ani's question, 2026-11-10: *"go through the chart and see if the grade change actually makes money, otherwise there's no point."*

This is a descriptive audit of the existing test #41/#46 artefacts — not a new strategy test. For each configuration it rebuilds the exact markers the dashboard draws (grade **transitions** at the 52 twenty-session resets) and prices every signal-trade: in at the Buy reset's adjusted close, out at the Sell reset's adjusted close, with the worst peak-to-trough fall suffered *during* the hold. A streak still running at the last reset is an open trade, marked to the 2026-11-06 close and flagged OPEN.

Configurations: **C5-V3** — the completed grades (DeepSeek sentiment, value analyst weight 3) adopted 2026-11-10; **CTRL** — the no-sentiment replication grades the system ran before.

## Headline — C5-V3 — completed grades (adopted)

| trades | still open | win rate | mean return | median return | geometric mean / trade | mean worst fall during hold | compounded (see note) |
|---|---|---|---|---|---|---|---|
| 122 | 5 | 54.1% | +23.21% | +1.48% | +9.28% | -16.53% | +5,058,134.8% |

By entry period (register sub-periods):

| period | trades | open | win rate | mean | median | geo mean / trade | mean worst fall | compounded |
|---|---|---|---|---|---|---|---|---|
| G1 (2022-10-03 → 2023-12-29) | 41 | 0 | 65.9% | +21.33% | +3.48% | +12.06% | -11.51% | +10,552.5% |
| G2 (2024-01-02 → 2025-10-24) | 54 | 2 | 55.6% | +37.89% | +2.09% | +15.49% | -16.81% | +238,146.8% |
| G3 (2025-10-27 → 2026-11-06) | 27 | 3 | 33.3% | -3.29% | -3.17% | -5.80% | -23.61% | -80.1% |

Note on "compounded": every signal traded standalone with equal capital, returns compounded in date order — a signal-quality yardstick, **not** a portfolio (signals overlap in time and there are 122 of them, so the figure explodes: for C5-V3 it is the product of 122 trade returns). The geometric mean per trade is the interpretable version.

## Headline — CTRL — no-sentiment replication (before)

| trades | still open | win rate | mean return | median return | geometric mean / trade | mean worst fall during hold | compounded (see note) |
|---|---|---|---|---|---|---|---|
| 89 | 6 | 66.3% | +15.92% | +4.66% | +11.15% | -14.34% | +1,223,004.7% |

By entry period (register sub-periods):

| period | trades | open | win rate | mean | median | geo mean / trade | mean worst fall | compounded |
|---|---|---|---|---|---|---|---|---|
| G1 (2022-10-03 → 2023-12-29) | 34 | 0 | 79.4% | +16.62% | +8.84% | +13.43% | -10.86% | +7,160.7% |
| G2 (2024-01-02 → 2025-10-24) | 36 | 1 | 55.6% | +16.02% | +2.24% | +9.98% | -13.91% | +2,967.2% |
| G3 (2025-10-27 → 2026-11-06) | 19 | 5 | 63.2% | +14.46% | +3.14% | +9.38% | -21.36% | +449.2% |

Note on "compounded": every signal traded standalone with equal capital, returns compounded in date order — a signal-quality yardstick, **not** a portfolio (signals overlap in time and there are 89 of them, so the figure explodes: for CTRL it is the product of 89 trade returns). The geometric mean per trade is the interpretable version.

## What the comparison actually says

- The completed grades fire **more** signals (122 vs 89) with a **lower** win rate (54.1% vs 66.3%) but a higher arithmetic mean (+23.21% vs +15.92%), because the mean is carried by a few enormous winners (see best-10 below). Per trade, compounded (geometric mean), CTRL is actually ahead: +11.15% vs +9.28%.
- The median completed-grade signal makes almost nothing (+1.48%); the median CTRL signal makes +4.66%. The typical signal is a coin toss in both systems; the money is in the right tail.
- **The recent period is the weak spot for the completed grades.** For entries since 2025-10-27 (G3), C5-V3 signals: 27 trades, 33.3% win rate, mean -3.29%, compounded -80.1%, and an average worst fall during the hold of -23.6%. CTRL signals over the same entries: 19 trades, 63.2% win, mean +14.46% (5 of them still open, marked at the final close). The backtest win of the completed system (+306% vs +271% blended) was earned in G1/G2 and by the sleeve's one-name concentration — not by recent signal quality.
- Every hold hurts on the way: the average signal-trade in C5-V3 fell -16.5% peak-to-trough at some point before its Sell marker (CTRL -14.3%). Because exits only exist at resets, that fall is simply endured — exactly the CRWV pattern below.

## CRWV — the full page (Ani's example)

CRWV's grades are **identical under C5-V3 and CTRL at every one of the 52 resets** (the two configurations disagree on 778 of 2,808 name-resets overall — just not on this name), so there is one CRWV story, not two.

Context: CRWV first traded 2025-03-28 at $40.00. Its all-time-high close was $183.58 on 2025-06-20. It closed 2026-11-06 at $46.40.

Every grade change (both configurations):

| reset | change | reset close (adj) |
|---|---|---|
| 2022-10-03 | — (start) → C | — (not yet listed) |
| 2025-08-18 | C → B | $96.80 |
| 2025-11-11 | B → C | $88.39 |
| 2026-02-09 | C → B | $96.79 |
| 2026-05-06 | B → A | $137.98 |
| 2026-07-06 | A → B | $86.46 |
| 2026-09-29 | B → A | $85.93 |
| 2026-10-27 | A → B | $59.57 |

The two A-signal trades (identical under both configurations):

| bought (Buy marker) | at | sold (Sell marker) | at | return | sessions held | worst fall during hold |
|---|---|---|---|---|---|---|
| 2026-05-06 (grade A) | $137.98 | 2026-07-06 (grade B) | $86.46 | **-37.34%** | 40 | -40.76% |
| 2026-09-29 (grade A) | $85.93 | 2026-10-27 (grade B) | $59.57 | **-30.68%** | 20 | -40.87% |

**Verdict on Ani's observation: it holds, exactly as she read the chart.** The first A arrived on 2026-05-06 at $137.98 — an *upgrade* into a stock that had already peaked at $183.58 the previous June. In the 20 sessions after that Buy marker the price **never once closed above the entry price** (the highest close of the window is the entry close itself); by session 20 it was $108.03 and the worst fall during the hold reached -40.8%. No Sell marker existed until session 40 (2026-07-06), by which point the trade had lost 37.3%. The second A, on 2026-09-29 at $85.93, flickered up +6.7% at best, then fell 40.9% peak-to-trough before its Sell marker 20 sessions later — another -30.7%. Two A signals, two losses of roughly a third each. And the completed grades did not fix this name: sentiment and the heavier value vote changed nothing in CRWV's grade path.

One distinction that matters: **the sleeve never held CRWV** — under either configuration (see cross-check below). The sleeve was always parked in a higher-conviction name, so these losses are what the *signals* would have done to anyone following the chart markers name-by-name; they are not in the +306% / +271% sleeve results.

## Sleeve cross-check — the trades the one-name sleeve actually took (test #46, price-only)

### C5-V3 sleeve — blended result +306.00% (80% SPY / 20% sleeve, from #46); open position: SNDK

| ticker | in | out | net | entry grade |
|---|---|---|---|---|
| AVGO | 2022-10-03 | 2024-09-30 | +293.65% | A+ |
| NVDA | 2024-09-30 | 2025-03-25 | -0.60% | A+ |
| STX | 2025-03-25 | 2025-04-23 | -11.22% | A |
| GOOGL | 2025-04-23 | 2025-05-21 | +8.50% | A+ |
| KLAC | 2025-05-21 | 2025-08-18 | +13.66% | A |
| WDC | 2025-08-18 | 2025-11-11 | +123.08% | A+ |
| SNDK | 2025-11-11 | OPEN | +207.48% unrealised at 2026-11-06 | A+ |

Buy signals fired in 34 tickers under C5-V3; the sleeve held 7 of them. Signals the sleeve did **not** take (27 tickers): AMAT, AMD, ANET, ASML, CAT, CLS, COHR, CORZ, CRWV, ETN, GE, JNJ, KO, LIN, LLY, LRCX, META, MU, NBIS, NEE, ORCL, PG, SLB, SNPS, TSM, UNH, WMT. CRWV: 2 signals, 0 sleeve trades.

Note: a sleeve entry is not always a fresh Buy marker — when the sleeve frees up it buys the highest-conviction name grading A at that reset, even if that name's A streak began while the sleeve was busy (e.g. CTRL's AVGO, NVDA and META entries were mid-streak). Signal quality and sleeve outcome are different questions; this audit answers both separately, on purpose.

### CTRL sleeve — blended result +270.97% (80% SPY / 20% sleeve, from #46); open position: MU

| ticker | in | out | net | entry grade |
|---|---|---|---|---|
| KLAC | 2022-10-03 | 2023-04-25 | +13.78% | A |
| AVGO | 2023-04-25 | 2023-08-18 | +33.47% | A |
| ANET | 2023-08-18 | 2024-01-11 | +39.44% | A |
| NVDA | 2024-01-11 | 2025-03-25 | +120.23% | A |
| META | 2025-03-25 | 2025-05-21 | +1.47% | A |
| KLAC | 2025-05-21 | 2025-10-14 | +31.97% | A |
| MU | 2025-10-14 | OPEN | +269.28% unrealised at 2026-11-06 | A |

Buy signals fired in 27 tickers under CTRL; the sleeve held 6 of them. Signals the sleeve did **not** take (21 tickers): AMAT, CAT, COHR, COP, COST, CRWV, CVX, EOG, ETN, GE, GOOGL, KO, LIN, LLY, LRCX, MSFT, NEE, ORCL, SNDK, STX, WDC. CRWV: 2 signals, 0 sleeve trades.

Note: a sleeve entry is not always a fresh Buy marker — when the sleeve frees up it buys the highest-conviction name grading A at that reset, even if that name's A streak began while the sleeve was busy (e.g. CTRL's AVGO, NVDA and META entries were mid-streak). Signal quality and sleeve outcome are different questions; this audit answers both separately, on purpose.

## Best and worst signal-trades

### C5-V3 — best 10

| ticker | bought | sold / mark | return | worst fall during hold |
|---|---|---|---|---|
| SNDK | 2025-09-16 @ $91.55 | 2026-11-06 (OPEN) @ $835.06 | +812.14% | -65.46% |
| MU | 2025-06-20 @ $123.27 | 2026-11-06 (OPEN) @ $690.00 | +459.76% | -45.90% |
| STX | 2025-08-18 @ $157.27 | 2026-05-06 @ $785.23 | +399.27% | -21.00% |
| NVDA | 2023-03-27 @ $26.45 | 2025-03-25 @ $120.39 | +355.20% | -28.41% |
| AVGO | 2022-10-03 @ $43.07 | 2024-09-30 @ $169.56 | +293.65% | -25.25% |
| CORZ | 2024-04-09 @ $3.17 | 2024-06-05 @ $7.15 | +125.55% | -16.29% |
| WDC | 2025-08-18 @ $76.06 | 2025-11-11 @ $169.67 | +123.08% | -13.85% |
| CLS | 2025-05-21 @ $114.03 | 2025-08-18 @ $194.88 | +70.90% | -8.70% |
| WDC | 2026-04-08 @ $338.58 | 2026-08-03 @ $527.05 | +55.66% | -38.08% |
| GE | 2024-01-11 @ $101.92 | 2024-07-05 @ $158.16 | +55.18% | -7.80% |

### C5-V3 — worst 10

| ticker | bought | sold / mark | return | worst fall during hold |
|---|---|---|---|---|
| CLS | 2026-09-29 @ $366.47 | 2026-11-06 (OPEN) @ $206.68 | -43.60% | -47.03% |
| ORCL | 2026-06-04 @ $234.65 | 2026-07-06 @ $142.73 | -39.17% | -40.65% |
| CRWV | 2026-05-06 @ $137.98 | 2026-07-06 @ $86.46 | -37.34% | -40.76% |
| CRWV | 2026-09-29 @ $85.93 | 2026-10-27 @ $59.57 | -30.68% | -40.87% |
| STX | 2025-01-27 @ $101.18 | 2025-04-23 @ $76.98 | -23.92% | -35.17% |
| COHR | 2023-01-27 @ $45.14 | 2023-03-27 @ $35.04 | -22.37% | -26.50% |
| LLY | 2024-08-30 @ $946.76 | 2024-11-25 @ $745.81 | -21.23% | -24.13% |
| NBIS | 2025-10-14 @ $128.15 | 2025-11-11 @ $102.22 | -20.23% | -23.04% |
| LLY | 2025-02-25 @ $892.36 | 2025-05-21 @ $718.83 | -19.45% | -23.03% |
| STX | 2026-08-31 @ $827.72 | 2026-10-27 @ $667.85 | -19.31% | -33.32% |

### CTRL — best 10

| ticker | bought | sold / mark | return | worst fall during hold |
|---|---|---|---|---|
| MU | 2025-10-14 @ $186.85 | 2026-11-06 (OPEN) @ $690.00 | +269.28% | -45.90% |
| NVDA | 2023-09-18 @ $43.84 | 2025-03-25 @ $120.39 | +174.63% | -28.41% |
| WDC | 2025-08-18 @ $76.06 | 2025-11-11 @ $169.67 | +123.08% | -13.85% |
| SNDK | 2026-01-09 @ $377.41 | 2026-11-06 (OPEN) @ $835.06 | +121.26% | -65.46% |
| AVGO | 2022-10-03 @ $43.07 | 2023-08-18 @ $79.51 | +84.59% | -11.90% |
| STX | 2026-04-08 @ $495.55 | 2026-09-29 @ $913.45 | +84.33% | -31.81% |
| LRCX | 2025-05-21 @ $82.04 | 2025-10-14 @ $137.67 | +67.81% | -11.92% |
| WDC | 2026-04-08 @ $338.58 | 2026-08-03 @ $527.05 | +55.66% | -38.08% |
| LRCX | 2022-10-03 @ $37.51 | 2023-05-23 @ $55.62 | +48.25% | -21.39% |
| ANET | 2023-08-18 @ $45.13 | 2024-01-11 @ $62.94 | +39.44% | -14.03% |

### CTRL — worst 10

| ticker | bought | sold / mark | return | worst fall during hold |
|---|---|---|---|---|
| CRWV | 2026-05-06 @ $137.98 | 2026-07-06 @ $86.46 | -37.34% | -40.76% |
| CRWV | 2026-09-29 @ $85.93 | 2026-10-27 @ $59.57 | -30.68% | -40.87% |
| WDC | 2024-04-09 @ $54.65 | 2024-08-02 @ $43.05 | -21.23% | -28.68% |
| ANET | 2024-12-24 @ $114.65 | 2025-02-25 @ $92.88 | -18.99% | -28.60% |
| COHR | 2024-11-25 @ $99.80 | 2025-01-27 @ $81.32 | -18.52% | -27.41% |
| KLAC | 2024-08-30 @ $80.72 | 2024-10-28 @ $66.43 | -17.70% | -19.89% |
| CAT | 2023-01-27 @ $250.41 | 2023-03-27 @ $206.36 | -17.59% | -18.72% |
| SNDK | 2025-11-11 @ $271.58 | 2025-12-10 @ $232.86 | -14.26% | -31.34% |
| GOOGL | 2024-07-05 @ $189.02 | 2024-08-02 @ $165.28 | -12.56% | -12.83% |
| CAT | 2023-10-16 @ $259.00 | 2023-11-13 @ $232.34 | -10.29% | -16.66% |

## Full signal ledgers — every grade-change trade, in the open

### C5-V3 (122 signal-trades)

| ticker | bought | grade | entry $ | sold / mark | exit $ | return | sessions | worst fall in hold | made money |
|---|---|---|---|---|---|---|---|---|---|
| AVGO | 2022-10-03 | A+ | 43.07 | 2024-09-30 | 169.56 | +293.65% | 500 | -25.25% | yes |
| COHR | 2022-10-03 | A+ | 36.22 | 2022-10-31 | 33.61 | -7.21% | 20 | -19.84% | no |
| KLAC | 2022-10-03 | A | 30.52 | 2023-02-27 | 36.79 | +20.56% | 100 | -20.01% | yes |
| KO | 2022-10-03 | A | 50.42 | 2022-11-29 | 55.61 | +10.29% | 40 | -4.21% | yes |
| LRCX | 2022-10-03 | A+ | 37.51 | 2022-10-31 | 38.97 | +3.87% | 20 | -21.39% | yes |
| NEE | 2022-10-03 | A+ | 72.45 | 2023-01-27 | 67.79 | -6.44% | 80 | -14.71% | no |
| SLB | 2022-10-03 | A | 34.83 | 2022-12-28 | 48.00 | +37.81% | 60 | -14.03% | yes |
| UNH | 2022-10-03 | A | 477.08 | 2023-01-27 | 451.21 | -5.42% | 80 | -13.95% | no |
| CAT | 2022-11-29 | A | 221.51 | 2023-01-27 | 250.41 | +13.05% | 40 | -4.46% | yes |
| LIN | 2022-11-29 | A | 314.99 | 2023-03-27 | 331.73 | +5.32% | 80 | -10.79% | yes |
| ASML | 2022-12-28 | A | 514.13 | 2023-04-25 | 587.08 | +14.19% | 80 | -13.50% | yes |
| LLY | 2022-12-28 | A+ | 354.93 | 2023-01-27 | 332.46 | -6.33% | 20 | -6.79% | no |
| COHR | 2023-01-27 | A+ | 45.14 | 2023-03-27 | 35.04 | -22.37% | 40 | -26.50% | no |
| GE | 2023-01-27 | A | 65.14 | 2023-05-23 | 79.67 | +22.30% | 80 | -3.93% | yes |
| SLB | 2023-01-27 | A | 51.99 | 2023-03-27 | 42.88 | -17.52% | 40 | -22.23% | no |
| CAT | 2023-02-27 | A+ | 227.17 | 2023-04-25 | 208.08 | -8.40% | 40 | -18.07% | no |
| ETN | 2023-02-27 | A | 165.64 | 2023-03-27 | 156.44 | -5.56% | 20 | -10.30% | no |
| ANET | 2023-03-27 | A | 41.99 | 2023-05-23 | 35.12 | -16.37% | 40 | -20.98% | no |
| NVDA | 2023-03-27 | A | 26.45 | 2025-03-25 | 120.39 | +355.20% | 500 | -28.41% | yes |
| PG | 2023-03-27 | A | 132.31 | 2023-05-23 | 134.60 | +1.73% | 40 | -5.76% | yes |
| NEE | 2023-04-25 | A | 70.24 | 2023-05-23 | 66.94 | -4.70% | 20 | -4.87% | no |
| ORCL | 2023-04-25 | A+ | 90.15 | 2023-09-18 | 107.92 | +19.71% | 100 | -13.50% | yes |
| ETN | 2023-05-23 | A | 164.42 | 2023-08-18 | 206.77 | +25.76% | 60 | -4.18% | yes |
| GOOGL | 2023-05-23 | A | 121.40 | 2023-06-22 | 121.99 | +0.48% | 20 | -5.31% | yes |
| KO | 2023-05-23 | A+ | 55.46 | 2023-06-22 | 56.29 | +1.50% | 20 | -2.83% | yes |
| LIN | 2023-05-23 | A | 338.27 | 2023-08-18 | 359.79 | +6.36% | 60 | -4.35% | yes |
| ANET | 2023-07-21 | A+ | 42.91 | 2023-08-18 | 45.13 | +5.19% | 20 | -13.21% | yes |
| GE | 2023-08-18 | A+ | 87.64 | 2023-11-13 | 90.63 | +3.41% | 60 | -8.93% | yes |
| GOOGL | 2023-08-18 | A | 126.26 | 2023-10-16 | 137.79 | +9.13% | 40 | -6.97% | yes |
| JNJ | 2023-08-18 | A | 157.25 | 2023-09-18 | 149.19 | -5.13% | 20 | -7.73% | no |
| LLY | 2023-08-18 | A+ | 535.29 | 2023-11-13 | 600.22 | +12.13% | 60 | -12.37% | yes |
| WMT | 2023-08-18 | A | 51.01 | 2023-09-18 | 52.78 | +3.48% | 20 | -1.44% | yes |
| ANET | 2023-09-18 | A | 46.51 | 2024-03-11 | 67.75 | +45.69% | 120 | -13.73% | yes |
| MU | 2023-10-16 | A | 68.42 | 2023-11-13 | 74.07 | +8.25% | 20 | -6.67% | yes |
| SLB | 2023-10-16 | A | 55.04 | 2023-11-13 | 49.99 | -9.17% | 20 | -12.96% | no |
| WMT | 2023-10-16 | A | 52.07 | 2023-12-12 | 49.07 | -5.76% | 40 | -10.81% | no |
| ETN | 2023-11-13 | A | 215.26 | 2024-04-09 | 304.51 | +41.46% | 100 | -5.03% | yes |
| LRCX | 2023-11-13 | A | 65.69 | 2024-02-09 | 89.16 | +35.73% | 60 | -8.12% | yes |
| META | 2023-11-13 | A | 326.07 | 2023-12-12 | 331.05 | +1.53% | 20 | -7.04% | yes |
| UNH | 2023-12-12 | A | 514.23 | 2024-02-09 | 488.31 | -5.04% | 40 | -10.13% | no |
| WDC | 2023-12-12 | A | 37.32 | 2024-01-11 | 38.06 | +1.98% | 20 | -6.61% | yes |
| GE | 2024-01-11 | A | 101.92 | 2024-07-05 | 158.16 | +55.18% | 120 | -7.80% | yes |
| KO | 2024-01-11 | A | 55.30 | 2024-02-09 | 55.07 | -0.42% | 20 | -2.45% | no |
| MU | 2024-01-11 | A | 82.70 | 2024-08-02 | 92.11 | +11.37% | 140 | -39.54% | yes |
| NEE | 2024-01-11 | A | 56.00 | 2024-02-09 | 52.18 | -6.82% | 20 | -8.31% | no |
| LLY | 2024-02-09 | A+ | 726.41 | 2024-08-02 | 792.24 | +9.06% | 120 | -16.86% | yes |
| STX | 2024-02-09 | A | 84.94 | 2024-03-11 | 87.15 | +2.61% | 20 | -6.99% | yes |
| LIN | 2024-03-11 | A | 453.20 | 2024-05-07 | 416.31 | -8.14% | 40 | -11.64% | no |
| WDC | 2024-03-11 | A | 46.67 | 2024-08-02 | 43.05 | -7.77% | 100 | -28.68% | no |
| CORZ | 2024-04-09 | A | 3.17 | 2024-06-05 | 7.15 | +125.55% | 40 | -16.29% | yes |
| META | 2024-04-09 | A | 512.54 | 2024-05-07 | 464.29 | -9.41% | 20 | -17.77% | no |
| ETN | 2024-05-07 | A+ | 318.61 | 2024-06-05 | 317.80 | -0.26% | 20 | -7.25% | no |
| KLAC | 2024-05-07 | A | 70.10 | 2024-10-28 | 66.43 | -5.24% | 120 | -25.38% | no |
| LRCX | 2024-05-07 | A | 89.67 | 2024-08-02 | 74.93 | -16.45% | 60 | -32.32% | no |
| TSM | 2024-05-07 | A | 136.77 | 2024-08-02 | 145.71 | +6.54% | 60 | -21.56% | yes |
| ANET | 2024-06-05 | A | 74.39 | 2024-08-02 | 79.83 | +7.32% | 40 | -16.08% | yes |
| KO | 2024-06-05 | A | 59.57 | 2024-10-28 | 63.05 | +5.83% | 100 | -8.06% | yes |
| ORCL | 2024-08-02 | A | 129.93 | 2024-08-30 | 137.74 | +6.01% | 20 | -5.54% | yes |
| LLY | 2024-08-30 | A+ | 946.76 | 2024-11-25 | 745.81 | -21.23% | 60 | -24.13% | no |
| COHR | 2024-09-30 | A | 88.91 | 2025-02-25 | 76.13 | -14.37% | 100 | -32.04% | no |
| ETN | 2024-09-30 | A+ | 323.60 | 2025-02-25 | 281.54 | -13.00% | 100 | -23.83% | no |
| ANET | 2024-10-28 | A | 98.09 | 2024-11-25 | 99.93 | +1.87% | 20 | -14.05% | yes |
| META | 2024-10-28 | A | 574.40 | 2025-03-25 | 623.29 | +8.51% | 100 | -20.88% | yes |
| NEE | 2024-10-28 | A+ | 78.12 | 2024-11-25 | 72.73 | -6.90% | 20 | -10.41% | no |
| TSM | 2024-10-28 | A | 189.99 | 2024-11-25 | 180.62 | -4.93% | 20 | -8.01% | no |
| UNH | 2024-11-25 | A | 577.59 | 2024-12-24 | 484.36 | -16.14% | 20 | -20.20% | no |
| NEE | 2024-12-24 | A | 69.19 | 2025-01-27 | 70.07 | +1.26% | 20 | -8.16% | yes |
| TSM | 2024-12-24 | A | 202.00 | 2025-01-27 | 188.27 | -6.79% | 20 | -14.38% | no |
| KLAC | 2025-01-27 | A | 69.42 | 2025-03-25 | 71.47 | +2.96% | 40 | -14.39% | yes |
| MU | 2025-01-27 | A | 90.75 | 2025-02-25 | 92.85 | +2.32% | 20 | -12.71% | yes |
| STX | 2025-01-27 | A | 101.18 | 2025-04-23 | 76.98 | -23.92% | 60 | -35.17% | no |
| CLS | 2025-02-25 | A | 106.11 | 2025-03-25 | 97.37 | -8.24% | 20 | -27.34% | no |
| GOOGL | 2025-02-25 | A+ | 174.40 | 2025-05-21 | 167.77 | -3.80% | 60 | -17.42% | no |
| KO | 2025-02-25 | A | 68.12 | 2025-03-25 | 66.05 | -3.04% | 20 | -4.35% | no |
| LLY | 2025-02-25 | A | 892.36 | 2025-05-21 | 718.83 | -19.45% | 60 | -23.03% | no |
| ORCL | 2025-02-25 | A | 165.08 | 2025-03-25 | 150.77 | -8.67% | 20 | -16.40% | no |
| NEE | 2025-03-25 | A | 65.63 | 2025-04-23 | 64.37 | -1.92% | 20 | -11.13% | no |
| AMAT | 2025-05-21 | A | 160.42 | 2025-08-18 | 162.17 | +1.09% | 60 | -18.83% | yes |
| CLS | 2025-05-21 | A | 114.03 | 2025-08-18 | 194.88 | +70.90% | 60 | -8.70% | yes |
| COHR | 2025-05-21 | A | 79.56 | 2025-07-21 | 99.88 | +25.54% | 40 | -6.85% | yes |
| ETN | 2025-05-21 | A | 317.85 | 2025-07-21 | 368.47 | +15.92% | 40 | -2.83% | yes |
| KLAC | 2025-05-21 | A | 77.31 | 2025-08-18 | 87.86 | +13.66% | 60 | -8.42% | yes |
| MU | 2025-06-20 | A+ | 123.27 | 2026-11-06 OPEN | 690.00 | +459.76% | 348 | -45.90% | yes |
| NEE | 2025-06-20 | A | 69.00 | 2025-08-18 | 73.04 | +5.86% | 40 | -9.21% | yes |
| TSM | 2025-06-20 | A | 206.66 | 2025-08-18 | 238.13 | +15.23% | 40 | -5.79% | yes |
| GE | 2025-07-21 | A | 261.13 | 2025-12-10 | 282.08 | +8.02% | 100 | -9.76% | yes |
| JNJ | 2025-07-21 | A | 159.57 | 2025-11-11 | 189.56 | +18.80% | 80 | -3.99% | yes |
| ORCL | 2025-07-21 | A+ | 239.91 | 2025-09-16 | 302.08 | +25.91% | 40 | -13.04% | yes |
| AMD | 2025-08-18 | A | 176.14 | 2025-09-16 | 160.46 | -8.90% | 20 | -14.19% | no |
| STX | 2025-08-18 | A+ | 157.27 | 2026-05-06 | 785.23 | +399.27% | 180 | -21.00% | yes |
| WDC | 2025-08-18 | A+ | 76.06 | 2025-11-11 | 169.67 | +123.08% | 60 | -13.85% | yes |
| CLS | 2025-09-16 | A | 254.39 | 2026-01-09 | 302.30 | +18.83% | 80 | -23.17% | yes |
| SNDK | 2025-09-16 | A+ | 91.55 | 2026-11-06 OPEN | 835.06 | +812.14% | 288 | -65.46% | yes |
| LLY | 2025-10-14 | A | 807.26 | 2025-11-11 | 982.42 | +21.70% | 20 | -3.27% | yes |
| NBIS | 2025-10-14 | A | 128.15 | 2025-11-11 | 102.22 | -20.23% | 20 | -23.04% | no |
| COHR | 2025-12-10 | A+ | 197.45 | 2026-01-09 | 178.06 | -9.82% | 20 | -14.14% | no |
| SNPS | 2026-01-09 | A | 525.18 | 2026-02-09 | 438.90 | -16.43% | 20 | -23.06% | no |
| ASML | 2026-02-09 | A | 1420.78 | 2026-04-08 | 1414.26 | -0.46% | 40 | -17.85% | no |
| COHR | 2026-02-09 | A+ | 242.46 | 2026-05-06 | 344.67 | +42.16% | 60 | -26.52% | yes |
| META | 2026-02-09 | A | 675.48 | 2026-03-10 | 652.39 | -3.42% | 20 | -5.90% | no |
| NEE | 2026-02-09 | A | 87.57 | 2026-03-10 | 90.20 | +3.00% | 20 | -4.22% | yes |
| TSM | 2026-02-09 | A | 352.64 | 2026-03-10 | 344.38 | -2.34% | 20 | -12.60% | no |
| WDC | 2026-02-09 | A+ | 285.69 | 2026-03-10 | 266.07 | -6.87% | 20 | -17.26% | no |
| ETN | 2026-03-10 | A+ | 359.18 | 2026-05-06 | 419.20 | +16.71% | 40 | -8.39% | yes |
| GE | 2026-03-10 | A | 325.62 | 2026-04-08 | 307.21 | -5.65% | 20 | -16.31% | no |
| KLAC | 2026-03-10 | A | 144.94 | 2026-04-08 | 166.83 | +15.10% | 20 | -11.72% | yes |
| CLS | 2026-04-08 | A+ | 320.70 | 2026-06-04 | 425.36 | +32.63% | 40 | -19.68% | yes |
| LIN | 2026-04-08 | A | 497.26 | 2026-05-06 | 498.65 | +0.28% | 20 | -3.37% | yes |
| WDC | 2026-04-08 | A+ | 338.58 | 2026-08-03 | 527.05 | +55.66% | 80 | -38.08% | yes |
| CAT | 2026-05-06 | A+ | 923.02 | 2026-06-04 | 936.51 | +1.46% | 20 | -7.20% | yes |
| CRWV | 2026-05-06 | A | 137.98 | 2026-07-06 | 86.46 | -37.34% | 40 | -40.76% | no |
| KLAC | 2026-05-06 | A | 181.19 | 2026-08-31 | 175.45 | -3.17% | 80 | -43.59% | no |
| LRCX | 2026-05-06 | A | 296.65 | 2026-08-03 | 294.30 | -0.79% | 60 | -41.76% | no |
| AMAT | 2026-06-04 | A+ | 501.16 | 2026-09-29 | 512.01 | +2.16% | 80 | -42.49% | yes |
| ASML | 2026-06-04 | A | 1752.89 | 2026-08-03 | 1640.36 | -6.42% | 40 | -21.95% | no |
| ORCL | 2026-06-04 | A+ | 234.65 | 2026-07-06 | 142.73 | -39.17% | 20 | -40.65% | no |
| ETN | 2026-08-31 | A+ | 401.88 | 2026-11-06 OPEN | 341.72 | -14.97% | 48 | -26.53% | no |
| STX | 2026-08-31 | A+ | 827.72 | 2026-10-27 | 667.85 | -19.31% | 40 | -33.32% | no |
| CLS | 2026-09-29 | A+ | 366.47 | 2026-11-06 OPEN | 206.68 | -43.60% | 28 | -47.03% | no |
| CRWV | 2026-09-29 | A | 85.93 | 2026-10-27 | 59.57 | -30.68% | 20 | -40.87% | no |
| WDC | 2026-09-29 | A+ | 453.48 | 2026-10-27 | 380.88 | -16.01% | 20 | -28.23% | no |
| META | 2026-10-27 | A | 620.19 | 2026-11-06 OPEN | 610.15 | -1.62% | 8 | -3.96% | no |

### CTRL (89 signal-trades)

| ticker | bought | grade | entry $ | sold / mark | exit $ | return | sessions | worst fall in hold | made money |
|---|---|---|---|---|---|---|---|---|---|
| ANET | 2022-10-03 | A | 28.96 | 2022-11-29 | 33.43 | +15.44% | 40 | -17.66% | yes |
| AVGO | 2022-10-03 | A | 43.07 | 2023-08-18 | 79.51 | +84.59% | 220 | -11.90% | yes |
| COP | 2022-10-03 | A | 96.60 | 2022-11-29 | 109.56 | +13.42% | 40 | -7.88% | yes |
| CVX | 2022-10-03 | A | 129.13 | 2022-11-29 | 155.26 | +20.23% | 40 | -4.42% | yes |
| KLAC | 2022-10-03 | A | 30.52 | 2023-04-25 | 34.72 | +13.78% | 140 | -20.01% | yes |
| LRCX | 2022-10-03 | A | 37.51 | 2023-05-23 | 55.62 | +48.25% | 160 | -21.39% | yes |
| NEE | 2022-10-03 | A | 72.45 | 2022-10-31 | 69.16 | -4.54% | 20 | -14.71% | no |
| ORCL | 2022-10-03 | A | 59.67 | 2022-10-31 | 74.23 | +24.40% | 20 | -6.11% | yes |
| EOG | 2022-10-31 | A | 117.05 | 2022-11-29 | 121.14 | +3.49% | 20 | -7.83% | yes |
| LLY | 2022-11-29 | A | 353.70 | 2023-01-27 | 332.46 | -6.00% | 40 | -8.71% | no |
| NEE | 2022-11-29 | A | 73.98 | 2023-01-27 | 67.79 | -8.38% | 40 | -13.28% | no |
| ANET | 2022-12-28 | A | 29.79 | 2023-01-27 | 31.52 | +5.78% | 20 | -10.17% | yes |
| LIN | 2022-12-28 | A | 310.31 | 2023-03-27 | 331.73 | +6.90% | 60 | -8.46% | yes |
| CAT | 2023-01-27 | A | 250.41 | 2023-03-27 | 206.36 | -17.59% | 40 | -18.72% | no |
| COHR | 2023-01-27 | A | 45.14 | 2023-02-27 | 42.48 | -5.89% | 20 | -8.39% | no |
| ORCL | 2023-01-27 | A | 84.93 | 2023-08-18 | 112.01 | +31.88% | 140 | -10.40% | yes |
| ANET | 2023-02-27 | A | 34.50 | 2023-04-25 | 38.40 | +11.29% | 40 | -9.33% | yes |
| GE | 2023-02-27 | A | 65.62 | 2023-05-23 | 79.67 | +21.41% | 60 | -3.93% | yes |
| META | 2023-03-27 | A | 200.92 | 2023-05-23 | 244.40 | +21.64% | 40 | -6.29% | yes |
| NVDA | 2023-04-25 | A | 26.16 | 2023-05-23 | 30.59 | +16.95% | 20 | -4.66% | yes |
| KO | 2023-05-23 | A | 55.46 | 2023-06-22 | 56.29 | +1.50% | 20 | -2.83% | yes |
| MSFT | 2023-05-23 | A | 307.39 | 2023-08-18 | 309.24 | +0.60% | 60 | -11.78% | yes |
| NVDA | 2023-06-22 | A | 42.89 | 2023-08-18 | 43.17 | +0.64% | 40 | -13.98% | yes |
| LIN | 2023-07-21 | A | 368.84 | 2023-08-18 | 359.79 | -2.45% | 20 | -4.08% | no |
| ANET | 2023-08-18 | A | 45.13 | 2024-01-11 | 62.94 | +39.44% | 100 | -14.03% | yes |
| GE | 2023-08-18 | A | 87.64 | 2023-11-13 | 90.63 | +3.41% | 60 | -8.93% | yes |
| GOOGL | 2023-08-18 | A | 126.26 | 2023-11-13 | 130.84 | +3.63% | 60 | -13.08% | yes |
| LLY | 2023-08-18 | A | 535.29 | 2023-12-12 | 573.89 | +7.21% | 80 | -12.37% | yes |
| AVGO | 2023-09-18 | A | 81.84 | 2023-10-16 | 87.37 | +6.76% | 20 | -4.38% | yes |
| META | 2023-09-18 | A | 299.68 | 2023-12-12 | 331.05 | +10.47% | 60 | -12.04% | yes |
| NVDA | 2023-09-18 | A | 43.84 | 2025-03-25 | 120.39 | +174.63% | 380 | -28.41% | yes |
| CAT | 2023-10-16 | A | 259.00 | 2023-11-13 | 232.34 | -10.29% | 20 | -16.66% | no |
| AVGO | 2023-11-13 | A | 91.67 | 2023-12-12 | 103.80 | +13.24% | 20 | -9.25% | yes |
| COST | 2023-11-13 | A | 555.89 | 2024-01-11 | 662.29 | +19.14% | 40 | -3.32% | yes |
| LLY | 2024-01-11 | A | 623.91 | 2024-03-11 | 721.99 | +15.72% | 40 | -7.31% | yes |
| META | 2024-01-11 | A | 366.16 | 2024-02-09 | 463.67 | +26.63% | 20 | -4.27% | yes |
| ANET | 2024-02-09 | A | 70.61 | 2024-03-11 | 67.75 | -4.05% | 20 | -9.90% | no |
| AVGO | 2024-02-09 | A | 124.82 | 2024-09-30 | 169.56 | +35.85% | 160 | -25.25% | yes |
| ETN | 2024-02-09 | A | 268.83 | 2024-03-11 | 283.97 | +5.63% | 20 | -2.50% | yes |
| META | 2024-03-11 | A | 479.51 | 2024-05-07 | 464.29 | -3.17% | 40 | -18.43% | no |
| LRCX | 2024-04-09 | A | 95.40 | 2024-05-07 | 89.67 | -6.00% | 20 | -11.73% | no |
| WDC | 2024-04-09 | A | 54.65 | 2024-08-02 | 43.05 | -21.23% | 80 | -28.68% | no |
| KLAC | 2024-05-07 | A | 70.10 | 2024-06-05 | 77.19 | +10.10% | 20 | -4.53% | yes |
| LLY | 2024-05-07 | A | 764.66 | 2024-06-05 | 819.13 | +7.12% | 20 | -2.58% | yes |
| MU | 2024-05-07 | A | 118.34 | 2024-07-05 | 130.64 | +10.39% | 40 | -14.29% | yes |
| NEE | 2024-05-07 | A | 66.96 | 2024-07-05 | 67.52 | +0.84% | 40 | -12.08% | yes |
| GOOGL | 2024-07-05 | A | 189.02 | 2024-08-02 | 165.28 | -12.56% | 20 | -12.83% | no |
| NEE | 2024-08-02 | A | 74.18 | 2024-11-25 | 72.73 | -1.95% | 80 | -13.10% | no |
| KLAC | 2024-08-30 | A | 80.72 | 2024-10-28 | 66.43 | -17.70% | 40 | -19.89% | no |
| LLY | 2024-08-30 | A | 946.76 | 2024-10-28 | 883.22 | -6.71% | 40 | -8.57% | no |
| ANET | 2024-09-30 | A | 95.95 | 2024-11-25 | 99.93 | +4.14% | 40 | -14.05% | yes |
| COHR | 2024-11-25 | A | 99.80 | 2025-01-27 | 81.32 | -18.52% | 40 | -27.41% | no |
| ANET | 2024-12-24 | A | 114.65 | 2025-02-25 | 92.88 | -18.99% | 40 | -28.60% | no |
| META | 2024-12-24 | A | 604.28 | 2025-05-21 | 632.44 | +4.66% | 100 | -34.15% | yes |
| ETN | 2025-01-27 | A | 305.04 | 2025-02-25 | 281.54 | -7.70% | 20 | -12.09% | no |
| KLAC | 2025-01-27 | A | 69.42 | 2025-03-25 | 71.47 | +2.96% | 40 | -14.39% | yes |
| STX | 2025-01-27 | A | 101.18 | 2025-02-25 | 97.50 | -3.63% | 20 | -9.66% | no |
| LLY | 2025-03-25 | A | 843.42 | 2025-04-23 | 820.73 | -2.69% | 20 | -15.42% | no |
| GOOGL | 2025-05-21 | A | 167.77 | 2025-06-20 | 166.06 | -1.02% | 20 | -6.70% | no |
| KLAC | 2025-05-21 | A | 77.31 | 2025-10-14 | 102.02 | +31.97% | 100 | -13.77% | yes |
| LRCX | 2025-05-21 | A | 82.04 | 2025-10-14 | 137.67 | +67.81% | 100 | -11.92% | yes |
| MU | 2025-06-20 | A | 123.27 | 2025-07-21 | 113.03 | -8.30% | 20 | -11.39% | no |
| NEE | 2025-07-21 | A | 73.47 | 2025-08-18 | 73.04 | -0.59% | 20 | -9.21% | no |
| ORCL | 2025-07-21 | A | 239.91 | 2025-09-16 | 302.08 | +25.91% | 40 | -13.04% | yes |
| GE | 2025-08-18 | A | 266.69 | 2025-12-10 | 282.08 | +5.77% | 80 | -9.76% | yes |
| META | 2025-08-18 | A | 764.26 | 2025-09-16 | 775.84 | +1.52% | 20 | -4.20% | yes |
| STX | 2025-08-18 | A | 157.27 | 2025-09-16 | 209.23 | +33.04% | 20 | -2.89% | yes |
| WDC | 2025-08-18 | A | 76.06 | 2025-11-11 | 169.67 | +123.08% | 60 | -13.85% | yes |
| CAT | 2025-09-16 | A | 435.70 | 2025-11-11 | 563.14 | +29.25% | 40 | -6.47% | yes |
| MU | 2025-10-14 | A | 186.85 | 2026-11-06 OPEN | 690.00 | +269.28% | 268 | -45.90% | yes |
| NEE | 2025-11-11 | A | 83.36 | 2025-12-10 | 79.53 | -4.59% | 20 | -7.71% | no |
| SNDK | 2025-11-11 | A | 271.58 | 2025-12-10 | 232.86 | -14.26% | 20 | -31.34% | no |
| STX | 2025-11-11 | A | 286.31 | 2026-03-10 | 383.04 | +33.78% | 80 | -21.00% | yes |
| LLY | 2026-01-09 | A | 1058.45 | 2026-02-09 | 1039.65 | -1.78% | 20 | -7.79% | no |
| SNDK | 2026-01-09 | A | 377.41 | 2026-11-06 OPEN | 835.06 | +121.26% | 208 | -65.46% | yes |
| WDC | 2026-02-09 | A | 285.69 | 2026-03-10 | 266.07 | -6.87% | 20 | -17.26% | no |
| CAT | 2026-03-10 | A | 712.30 | 2026-06-04 | 936.51 | +31.48% | 60 | -7.20% | yes |
| NEE | 2026-03-10 | A | 90.20 | 2026-05-06 | 93.99 | +4.21% | 40 | -4.74% | yes |
| STX | 2026-04-08 | A | 495.55 | 2026-09-29 | 913.45 | +84.33% | 120 | -31.81% | yes |
| WDC | 2026-04-08 | A | 338.58 | 2026-08-03 | 527.05 | +55.66% | 80 | -38.08% | yes |
| CRWV | 2026-05-06 | A | 137.98 | 2026-07-06 | 86.46 | -37.34% | 40 | -40.76% | no |
| AMAT | 2026-06-04 | A | 501.16 | 2026-07-06 | 592.16 | +18.16% | 20 | -18.01% | yes |
| KLAC | 2026-06-04 | A | 212.87 | 2026-07-06 | 233.05 | +9.48% | 20 | -22.67% | yes |
| EOG | 2026-08-03 | A | 144.71 | 2026-11-06 OPEN | 147.13 | +1.67% | 68 | -12.47% | yes |
| LLY | 2026-08-03 | A | 1119.76 | 2026-09-29 | 1184.63 | +5.79% | 40 | -12.86% | yes |
| COP | 2026-08-31 | A | 132.49 | 2026-11-06 OPEN | 136.27 | +2.85% | 48 | -12.06% | yes |
| CVX | 2026-08-31 | A | 206.14 | 2026-11-06 OPEN | 212.61 | +3.14% | 48 | -9.73% | yes |
| CRWV | 2026-09-29 | A | 85.93 | 2026-10-27 | 59.57 | -30.68% | 20 | -40.87% | no |
| META | 2026-10-27 | A | 620.19 | 2026-11-06 OPEN | 610.15 | -1.62% | 8 | -3.96% | no |

## Method, data gaps, reproducibility

- Signals are grade **transitions** (the dashboard's marker method): prior to the 2022-10-03 anchor reset a name counts as below A; Buy = first reset at A/A+ after below A; Sell = first reset below A after an A/A+ streak. Occupancy variants in the source files were not used.
- Prices are adjusted closes from `data/prices/<TICKER>.csv`; worst fall during hold is the worst close-to-close peak-to-trough over the hold's daily closes.
- Data gap 1: `grades_completed_history_deepseek.json` stores transition actions only for C5-EQ. The C5-V3 signals here were recomputed from its stored C5-V3 grades using the transition rules above.
- Data gap 2: `h3-paper-trading/grade_actions_history.json` no longer contains the no-sentiment actions — the 2026-11-10 adoption build regenerated it with C5-EQ completed grades. CTRL grades were therefore recomputed by exec'ing the panel prefix of `grading-system-test-2026-11-08.py` verbatim (the original builder's own method) and sampling its G2 panel at the resets. Cross-validation: all six known H2 sleeve trades grade A/A+ at entry and below A at exit with a Sell transition at the exit reset in the recomputed panel, and all of #46's saved CTRL sleeve entries/exits are consistent with it (details in the results JSON). As a further check, the recomputed CRWV grade path (C×39, B×10, A×3 across the 52 resets) matches the replication's previously recorded CRWV distribution exactly.
- Artefacts: `grade-change-audit-2026-11-10.py` (audit), `grade-change-audit-report-2026-11-10.py` (this report's renderer), `grade_change_audit_results.json` (every number above). Nothing live was touched; the experiment register was not edited (test #48 is running concurrently); this audit is descriptive, not a new strategy test.
