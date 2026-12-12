# Portfolio-Rotation Backtest — Stock Dashboard System
**Date run:** 2026-11-07/08 · **Window:** 2025-10-27 to 2026-11-06 (260 trading days, 55 tickers)
**Starting capital:** $10,000 cash each portfolio · **Costs:** 7.5 bps/side · **Signals:** dashboard default mode (Balanced/loose for most, strict where that is the default — MSFT, TSM, COHR, NVDA, SNDK, PLTR, SPY, XOM)

## Verdict first — read this before the numbers

**Rotation does NOT beat SPY/QQQ buy-and-hold consistently. It wins the headline by winning the rally and the crash period — and losing badly in the chop in between.**

- **Portfolio A (single-position rotation): +10.09%** vs SPY buy-hold **+8.52% total** (+7.30% price) and QQQ **+5.27% total** (+4.46% price). Headline win: +1.57pp over SPY, +4.82pp over QQQ.
- **But it lost badly in the first sub-period** (Oct 27 2025–Mar 31 2026, down/choppy market): **A −25.83% vs SPY −5.09%, QQQ −8.11%.** Rotation was far worse than simply holding through the chop.
- **It won in the rally** (Apr 1–Jul 31 2026): **A +31.23% vs SPY +14.01%, QQQ +17.74%.**
- **And it won in the top-and-crash period** (Aug 1–Nov 6 2026): **A +11.00% vs SPY −2.95%, QQQ −6.28%** — the system rode the Aug–Sep run-up and was out / in cash through the late-October crash. **That is crash-avoidance, not proof it beats buy-hold in a normal market.**
- **Portfolio B (equal-weight open positions): +2.78% — FAILS outright** vs both benchmarks on total return in the full window, and in 2 of 3 sub-periods (P1 −13.45%, P3 −3.94%; only P2 +18.55% beat SPY's +14.01%).
- **Risk-adjusted, both rotation portfolios are worse than SPY buy-hold:** A Sharpe 0.43 vs SPY 0.58; A max drawdown −29.9% vs SPY −9.1%; A Calmar 0.33 vs SPY 0.78. B Sharpe 0.23, maxDD −22.3%.
- **One window only, no walk-forward, all-UP regime label in the dashboard.** This result does not prove rotation beats buy-hold over time. See "Longer-history check" below — a longer test was not possible with the tools available.

## Full-window results

| Portfolio | Total net | Final $ | Annualised | Sharpe | Max DD | Calmar | Trades | Win rate | Time in market |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A — single-position rotation** | **+10.09%** | $11,009.43 | +9.81% | 0.43 | −29.92% | 0.33 | 65 | 32.3% | 89.6% (233/260 days) |
| **B — equal-weight open positions** | **+2.78%** | $10,277.72 | +2.70% | 0.23 | −22.33% | 0.12 | 1,631 signal events | — | 95.8% days with ≥1 open; avg 12.8 names open |
| SPY buy-hold (price) | +7.30% | $735.29 | +7.10% | 0.58 | −9.13% | 0.78 | — | — | 100% |
| SPY buy-hold (total, incl. dividends) | **+8.52%** | — | — | — | −9.13% | — | — | — | 100% |
| QQQ buy-hold (price) | +4.46% | $656.10 | +4.34% | 0.31 | −14.82% | 0.29 | — | — | 100% |
| QQQ buy-hold (total, incl. dividends) | **+5.27%** | — | — | — | −14.82% | — | — | — | 100% |

Benchmark prices verified from the bars fetched (not copied blindly): SPY $685.24 → $735.29; QQQ $628.09 → $656.10. Total-return figures are the dashboard snapshot ret12m (SPY +8.517%, QQQ +5.266%), i.e. dividends add ~1.22pp for SPY and ~0.81pp for QQQ. Rotation portfolios are price-only (bars are unadjusted closes, dividends not included) — holdings turn over every ~4 days on average, so the dividend effect on A/B would be small, but strictly the comparison flatters buy-hold slightly and understates rotation slightly.

## Sub-period results — the date-sensitivity test

Breaks justified from the price data itself (QQQ path: $628.09 Oct 27 → $577.18 Mar 31 → $687.99 Jul 31 → peak ~$751 late Sep/early Oct → $656.10 Nov 6):

| Sub-period | | A | B | SPY (price) | QQQ (price) |
|---|---|---:|---:|---:|---:|
| **P1 — down/chop** 2025-10-27 → 2026-03-31 | Total | **−25.83%** | −13.45% | −5.09% | −8.11% |
| | Sharpe / MaxDD | −1.87 / −26.57% | −1.38 / −19.20% | −0.87 / −9.13% | −1.05 / −12.19% |
| **P2 — rally** 2026-04-01 → 2026-07-31 | Total | **+31.23%** | +18.55% | +14.01% | +17.74% |
| | Sharpe / MaxDD | 1.92 / −22.72% | 1.94 / −18.69% | 3.05 / −4.49% | 2.22 / −11.32% |
| **P3 — top + crash** 2026-08-03 → 2026-11-06 | Total | **+11.00%** | −3.94% | −2.95% | −6.28% |
| | Sharpe / MaxDD | 1.23 / −17.04% | −0.55 / −11.49% | −0.75 / −5.92% | −0.97 / −14.82% |

Sub-period returns are computed from each portfolio's daily value series (continuous run, not restarted at each break). **Reading: rotation beat buy-hold in 2 of 3 sub-periods — the rally (genuine outperformance) and the crash (by being out) — but lost badly in the chop, so the full-window headline win is driven by the rally plus crash-avoidance, not by steady outperformance in normal conditions.** Even in P2, where A returned more than double SPY, SPY's Sharpe (3.05) was far higher than A's (1.92) — A took much more volatility to get there.

## Method and assumptions

- **Signals:** dashboard `getTickerDetail` default mode for all 55 tickers (ARM is not in the dashboard — it failed at the quote source, pre-existing). Only Buy/Sell/Trim types exist; **Trim count is 0 for every ticker**, so no trims occur in either portfolio. Sell/Trim only after a Buy (verified in the earlier all-tickers audit; every sampled sequence starts with a Buy).
- **Entry/exit:** Buy signal on date D entered at D's close; Sell signal exited at its close. No look-ahead beyond the close itself. This is the same convention as the dashboard's own per-ticker backtests — validated by reproducing them from the extracted signals: IREN +15.65% reproduced vs +15.58% dashboard; QQQ +12.82% vs +12.80%; SPY −1.23% vs −1.24%; WDC +133.07% vs +132.89%; CRWV +71.85% vs +71.76% (differences ≤0.18pp, from rounding and guard handling).
- **Portfolio A tie-break:** when flat and several Buys fire the same day, enter the one with the highest per-ticker backtest Sharpe (dashboard `backtest.sharpe`, default mode). Stated in advance, not cherry-picked ex-post. 65 closed trades, 21 wins / 44 losses (32.3% win rate), average win +5.16%, average loss −2.08% — the classic trend-following shape: many small losses, fewer bigger wins. Largest winner CLS +18.70% (2026-05-29 → 06-03, $385.39 → $458.14); largest loser IREN −7.92% (2026-07-20 → 07-24, $40.20 → $37.07 — the same whipsaw trade from the earlier catalyst-guard test).
- **Portfolio B:** each day, hold equally all tickers currently in an open Buy state (bought, not yet sold); rebalance daily to equal weight; uninvested cash earns 0%. Costs 7.5 bps charged on the dollar amount actually traded at each rebalance. 1,631 signal events across the 55 tickers drive the rebalancing.
- **Catalyst guard:** no new buys with a Buy date inside a guard window. The only guard window in this data is the midterm window **2026-10-27 → 2026-11-06** (identical for all 55 tickers). **6 Buys were suppressed by it:** AMD 2026-10-27, AVGO 2026-10-27, KO 2026-10-29, LIN 2026-10-30, JNJ 2026-11-04, VIXY 2026-11-05. Positions already open when the window started exited on their normal Sell signals. Portfolio A ended the window flat (last trade AAPL Oct 21 → Oct 26; no new entry was allowed after that). The QQQ-below-200-day live guard at the end of the window is noted; no direction was assumed from it.
- **Open positions at window end:** A — none. B — VIXY still open (12 buys / 11 sells), marked to market at its 2026-11-06 close.
- **Annualised return** = (1 + total)^(252/260) − 1. **Sharpe** = mean daily return / std of daily returns × √252, risk-free 0. **Max drawdown** from the daily value series. **Calmar** = annualised return / |max drawdown|.
- **Costs are 7.5 bps/side only** — no slippage, no tax, no spread beyond that. See the friction note below: this assumption matters a lot.

## Friction note — costs are a first-order effect here, not a rounding error

- **A:** frictionless +21.37% → **+10.09% net**. 65 round trips × 0.15% round-trip ≈ 9.75pp of drag, plus compounding. The system trades a lot (average hold ~3.6 days), so even 7.5 bps/side eats roughly half the gross edge.
- **B:** frictionless **+16.92%** → **+2.78% net**. Rebalancing friction paid ≈ $1,414 (14.14pp). The signals themselves would have beaten SPY before costs; daily rebalancing across ~13 names with 1,631 signal events a year is what kills B. A tolerance-band rebalance (e.g. only rebalance when a weight drifts >5pp, or rebalance only when the open set changes) could change B materially — that is a design question for later, not a change made here.
- Real-world costs (bid/ask spread on volatile names, slippage) would be higher than 7.5 bps/side, which would hurt both portfolios further.

## Longer-history check — NOT possible with the tools available (stated plainly)

- The dashboard serves **at most ~260 daily bars (1 year)** — its range presets top out at 1Y, and the signals it generates only exist for that window. There is no longer signal history in the dashboard to test against.
- An attempt to fetch 2–3 years of Yahoo daily history directly (query1.finance.yahoo.com chart API) was **blocked by policy** in this environment, so no longer daily series could be fetched through the available tools.
- Therefore **no rotation backtest outside Oct 27 2025 – Nov 6 2026 was run, and none is claimed.** The 1-year result is one window covering an AI run-up and then a sharp crash; it cannot prove rotation beats buy-hold over time, in a normal market, or in an earlier pre-hype period.
- Structural note: a 3-year rotation test would not even be the same universe — CRWV only IPO'd in March 2025 and NBIS listed in September 2024, so several of the system's top rotation names have no 3-year history at all.

## What this does and does not show

- **Does show:** in this one window, single-position rotation (A) finished ahead of SPY/QQQ buy-hold on total return, driven by the Apr–Jul rally and by avoiding the Oct–Nov crash; equal-weight rotation (B) did not, mainly because of rebalancing friction; both rotation portfolios carried far larger drawdowns and worse Sharpe ratios than SPY buy-hold.
- **Does not show:** that rotation beats buy-hold in general, in a normal/choppy market (it lost badly there), or over multiple years. One window, one regime label (all-UP in the dashboard's own regime split), no walk-forward validation, no out-of-sample test.
- **Do not use this as a reason to change position sizing or to trade on.** It is a measurement of the system as built, in one biased window, with the corrections Ani asked for (sub-period splits, longer-history attempt) applied.

## Portfolio A — full trade log (65 trades, net of 7.5 bps/side)

| # | In | Out | Ticker | In $ | Out $ | Net % |
|---:|---|---|---|---:|---:|---:|
| 1 | 2025-11-07 | 2025-11-12 | CVX | 155.02 | 153.32 | -1.24% |
| 2 | 2025-11-12 | 2025-11-13 | AMD | 258.89 | 247.96 | -4.37% |
| 3 | 2025-11-13 | 2025-11-17 | CVX | 155.58 | 154.82 | -0.64% |
| 4 | 2025-11-17 | 2025-11-18 | GOOGL | 285.02 | 284.28 | -0.41% |
| 5 | 2025-11-19 | 2025-11-20 | AMAT | 235.13 | 220.23 | -6.48% |
| 6 | 2025-11-20 | 2025-11-21 | WMT | 107.11 | 105.32 | -1.82% |
| 7 | 2025-11-21 | 2025-11-24 | SLB | 36.19 | 35.71 | -1.47% |
| 8 | 2025-11-24 | 2025-12-03 | WDC | 150.93 | 155.59 | +2.93% |
| 9 | 2025-12-03 | 2025-12-10 | CIFR | 18.63 | 18.48 | -0.95% |
| 10 | 2025-12-10 | 2025-12-12 | CVX | 151.41 | 149.99 | -1.09% |
| 11 | 2025-12-12 | 2025-12-16 | KO | 70.52 | 70.37 | -0.36% |
| 12 | 2025-12-16 | 2025-12-17 | WDC | 174.58 | 166.26 | -4.91% |
| 13 | 2025-12-17 | 2025-12-18 | COP | 94.96 | 92.23 | -3.02% |
| 14 | 2025-12-18 | 2025-12-22 | WDC | 175.01 | 176.76 | +0.85% |
| 15 | 2025-12-22 | 2025-12-23 | COP | 93.31 | 92.73 | -0.77% |
| 16 | 2025-12-24 | 2025-12-29 | CAT | 583.76 | 578.61 | -1.03% |
| 17 | 2025-12-29 | 2026-01-06 | XLE | 44.62 | 45.64 | +2.13% |
| 18 | 2026-01-06 | 2026-01-08 | CLS | 305.00 | 288.60 | -5.52% |
| 19 | 2026-01-08 | 2026-01-15 | XLE | 46.55 | 47.61 | +2.12% |
| 20 | 2026-01-15 | 2026-01-22 | SNPS | 508.19 | 509.47 | +0.10% |
| 21 | 2026-01-22 | 2026-01-29 | QQQ | 620.76 | 629.43 | +1.24% |
| 22 | 2026-01-29 | 2026-02-13 | PG | 149.90 | 160.07 | +6.62% |
| 23 | 2026-02-13 | 2026-02-17 | CORZ | 17.84 | 17.23 | -3.56% |
| 24 | 2026-02-17 | 2026-02-26 | ASML | 1419.78 | 1463.80 | +2.95% |
| 25 | 2026-02-27 | 2026-03-02 | GOOGL | 311.76 | 306.52 | -1.83% |
| 26 | 2026-03-04 | 2026-03-05 | QQQ | 610.75 | 608.91 | -0.45% |
| 27 | 2026-03-05 | 2026-03-09 | CVX | 189.90 | 189.44 | -0.39% |
| 28 | 2026-03-09 | 2026-03-12 | QQQ | 607.76 | 597.26 | -1.87% |
| 29 | 2026-03-12 | 2026-03-18 | LIN | 490.41 | 488.57 | -0.52% |
| 30 | 2026-03-18 | 2026-03-20 | ANET | 136.07 | 131.22 | -3.71% |
| 31 | 2026-03-20 | 2026-03-26 | CRWV | 81.47 | 80.45 | -1.40% |
| 32 | 2026-03-27 | 2026-03-31 | KO | 75.71 | 76.05 | +0.30% |
| 33 | 2026-03-31 | 2026-04-15 | KLAC | 147.24 | 174.81 | +18.55% |
| 34 | 2026-04-16 | 2026-05-04 | SCHD | 30.81 | 31.52 | +2.15% |
| 35 | 2026-05-04 | 2026-05-07 | LRCX | 258.57 | 286.52 | +10.64% |
| 36 | 2026-05-07 | 2026-05-11 | COST | 1012.06 | 999.47 | -1.39% |
| 37 | 2026-05-11 | 2026-05-27 | SLB | 54.93 | 56.50 | +2.70% |
| 38 | 2026-05-27 | 2026-05-28 | KO | 81.62 | 80.41 | -1.63% |
| 39 | 2026-05-28 | 2026-05-29 | GOOGL | 390.13 | 380.34 | -2.66% |
| 40 | 2026-05-29 | 2026-06-03 | CLS | 385.39 | 458.14 | +18.70% |
| 41 | 2026-06-03 | 2026-06-05 | COP | 119.05 | 117.14 | -1.75% |
| 42 | 2026-06-05 | 2026-06-15 | KO | 79.48 | 80.91 | +1.65% |
| 43 | 2026-06-15 | 2026-06-23 | CRWV | 106.71 | 105.72 | -1.08% |
| 44 | 2026-06-23 | 2026-07-01 | KO | 80.31 | 81.29 | +1.07% |
| 45 | 2026-07-01 | 2026-07-08 | JPM | 334.07 | 330.62 | -1.18% |
| 46 | 2026-07-08 | 2026-07-16 | SLB | 47.43 | 47.08 | -0.89% |
| 47 | 2026-07-16 | 2026-07-17 | KO | 84.92 | 81.56 | -4.10% |
| 48 | 2026-07-17 | 2026-07-20 | UNH | 426.09 | 421.55 | -1.21% |
| 49 | 2026-07-20 | 2026-07-24 | IREN | 40.20 | 37.07 | -7.92% |
| 50 | 2026-07-24 | 2026-07-29 | AAPL | 333.02 | 338.19 | +1.40% |
| 51 | 2026-07-29 | 2026-08-04 | XLE | 58.65 | 58.52 | -0.37% |
| 52 | 2026-08-04 | 2026-08-19 | LRCX | 317.74 | 307.17 | -3.47% |
| 53 | 2026-08-19 | 2026-08-21 | IREN | 42.84 | 41.88 | -2.39% |
| 54 | 2026-08-21 | 2026-08-24 | ORCL | 146.47 | 142.45 | -2.89% |
| 55 | 2026-08-24 | 2026-08-26 | GOOGL | 348.06 | 342.00 | -1.89% |
| 56 | 2026-08-26 | 2026-09-01 | SLB | 53.60 | 57.15 | +6.46% |
| 57 | 2026-09-01 | 2026-09-03 | EOG | 148.35 | 145.96 | -1.76% |
| 58 | 2026-09-03 | 2026-09-09 | ORCL | 154.04 | 161.63 | +4.77% |
| 59 | 2026-09-09 | 2026-09-16 | EOG | 147.01 | 144.93 | -1.56% |
| 60 | 2026-09-16 | 2026-09-25 | CLS | 323.83 | 365.44 | +12.68% |
| 61 | 2026-09-25 | 2026-09-28 | WDC | 456.81 | 453.23 | -0.93% |
| 62 | 2026-09-28 | 2026-09-30 | PG | 149.03 | 145.28 | -2.66% |
| 63 | 2026-09-30 | 2026-10-01 | GOOGL | 344.08 | 338.24 | -1.84% |
| 64 | 2026-10-01 | 2026-10-20 | XLE | 62.70 | 67.97 | +8.24% |
| 65 | 2026-10-21 | 2026-10-26 | AAPL | 343.99 | 343.91 | -0.17% |

*End of report.*
