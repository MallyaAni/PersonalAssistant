# Grading-system test — Ani's GitHub repo grading rule vs our rotation gate

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `grading-system-test-2026-11-08.py`
(results JSON: `grading_system_results.json`; trade logs: `trades_grading_H1.csv`, `trades_grading_H2.csv`)

## Verdict

| Variant | Overall | Gates | Max DD | Sharpe | Test | Verdict |
|---|---:|---:|---:|---:|---:|---|
| H1 Grade system as installed, value 3, veto on (no-sentiment) | +647.5% | 3/3 | −58.1% | 1.17 | +90.1% | **FAIL — drawdown, Sharpe** |
| H2 Equal weights, value 1, veto on (no-sentiment) | +2,185.3% | 3/3 | −45.9% | 1.61 | +329.6% | **FAIL — drawdown only** |
| **H3 80% SPY / 20% H2 sleeve** | **+185.9%** | 2/3 | **−21.1%** | **1.57** | **+73.3%** | **PASS — overall gate AND test gate** |

Benchmarks: SPY +111.2%, Sharpe 1.24, maxDD −18.8%; QQQ +145.6%, Sharpe 1.14, maxDD −22.8%.
Test benchmarks: SPY +28.2%, Sharpe 0.88, maxDD −18.8%; QQQ +29.7%, Sharpe 0.73, maxDD −22.8%.

**H3 passes the pre-registered gate — the second variant in the whole series to do so
after R4 (which then failed its robustness check). But read §5 before acting on it:
H3's pass depends on a single open trade (MU, entered 2025-10-14, +269% unrealised).
Without that one trade H3 falls to +114.6% and FAILS. The honest next step is a
robustness check on H3, exactly as was done for R4 — not live trading, not
paper-trading it forward as a candidate yet.**

## 1. What was tested

The grading rule from Ani's repo (`backend/agents/trading/desk/grading.py`):
five analysts vote on each name; grades A+/A/B/C; entry only at A/A+; flat sizing
(A+ = A = full position, B = 0, C = not a candidate); reset every 20 sessions;
rotate out of anything below A at the reset; park SPY when flat. Weights as
installed: fundamental 1.0, technical 1.0, sentiment 1.0, value 3.0, rotation 0.5.
Veto: any bearish core analyst caps the grade at B.

**Approach used: replication (approach 2).** The repo's own desk code could not be
run directly — its analysts read the repo's own point-in-time data layers (EDGAR
feature store, DeepSeek release-tone layer, side/basket definitions) which are not
in this workspace. Each analyst's stance rule was replicated from its source file
using yfinance price data (`data/prices/`) and SEC EDGAR company facts
(`data/edgar/`), point-in-time only. No hindsight helper was used.

### Per-analyst replication

| Analyst | Status | What was done |
|---|---|---|
| Fundamental (`desk/fundamental.py`, `market/edgar.py`) | REPLICATED | Score = mean of cross-sectional percentile ranks of log revenue YoY, log revenue QoQ, revenue acceleration (YoY less prior-quarter YoY), quarterly gross margin; ≥2 legs required. Quarterly revenue / gross profit from cached EDGAR facts, PIT by filed date, Q4 = FY minus three 10-Qs, same parsing/validation as `build_edgar_gate.py` (earliest-filed periodic filing wins; derived GP only where it validates; UNH/CIFR/SLB derived-GP exclusion). |
| Technical (`desk/technical.py`, `market/levels.py`, `market/baselines.py`) | REPLICATED | Score = rank_blend(weekly_trend, daily_trend, residual momentum 120 skip 21, fade) with fade = −band_position (`STRETCH_LEG='band'` as installed); when the AI basket's 60-session return is positive, fade is replaced by range_position_60. Weekly trend = close above rising weekly 21 EMA; daily trend = 21 EMA above 50 and rising. Residual momentum uses trailing 120-session beta vs SPY (clipped 0–3, 1 where unknown). |
| Value (`desk/value.py` v1, `market/valuation.py`) | REPLICATED | Score = size-neutral cheapness of log price/sales vs side peers (relative to side median, blended with the same comparison against similar-size names via rank_blend, falling back to the peer view where the size view is empty). TTM revenue from EDGAR quarters; shares from EDGAR (CommonStockSharesOutstanding instant, fallback weighted-average basic shares); market cap = shares × close. Eligible only for names with a side. |
| Sentiment (`desk/sentiment.py`) | **MISSING** | Reads a DeepSeek reader's tone scores of earnings press releases — a data layer that cannot be sourced point-in-time here. Grade runs WITHOUT sentiment; weights rescaled per the repo's own `analyst_weights` logic; variant labelled **no-sentiment**. |
| Rotation (`desk/regime.py`) | REPLICATED | Rotation score = 60-session trailing sum of the AI basket's residual log returns minus the software basket's, × +1 (AI) / −1 (software); `signed=False` (installed behaviour: percentile ranks of the two-valued score). Blanked (NaN) on sessions where AI participation (median log dollar-volume trend, 20d vs 250d) sits below its trailing-500-session median, exactly as `_judge` sets selection confidence < 1. |

### The no-sentiment limitation (stated, not hidden)

A+ requires a bullish release (sentiment bullish), and one A branch requires it too.
Without the sentiment analyst **A+ can never fire and the grade is effectively
A/B/C**. The repo's own reported numbers (book 25.0%/yr Sharpe 1.11, walk-forward
23.8% at 0.95) were measured WITH sentiment, on a different universe (S&P 500 /
AI-and-software book) and window — they are NOT this test's result and are not
presented as such. This test judges the grading rule, minus sentiment, on OUR
universe and OUR gate. If the grade system looks good here, the missing analyst
is a reason to expect the full system could differ, not a reason to assume it is
better.

### Sides

The repo's book splits AI vs software. Our universe has no side file, so sides
were defined here, fixed in advance, from the watchlist tiers:
- **AI (22):** IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, NVDA, AMD, AVGO, MU, WDC,
  STX, SNDK, TSM, ASML, LRCX, AMAT, KLAC, ARM, PLTR, ORCL
- **Software (11):** MSFT, GOOGL, META, AAPL, SNPS, CDNS, ANET, CLS, ETN, CRDO, COHR
- **No side (21):** everything else — no value score, no rotation vote, exactly as
  the repo treats names with no side (eligible=False).

### Universe note

The ticker list in the shared scripts contains **56 names (54 tradeable)**,
identical in this script and in every prior test (regime/sweep scripts). Prior
reports describe it as "55 tickers / 53 tradeable" — that label is a miscount;
the list itself is unchanged, so results remain comparable across tests.

### Engine

- Stances: percentile rank per session across the 54 names; bullish top 30%,
  bearish bottom 30%; persisted 3 sessions (repo `opinions.persist`); conviction
  from ranks with sharpness 2. Tie-break for entry: the repo's summed conviction.
- Decisions ONLY at reset sessions (every 20 sessions from 2022-10-03): if holding
  and grade < A → sell at the reset close; if flat and any A/A+ → buy the
  highest-conviction A/A+ name. Between resets the position is held (the installed
  rule "holds through B"). Park SPY when flat. $10k, 7.5 bps/side, entry/exit at
  the reset close, Adj Close total return.
- Scaled weights (repo `analyst_weights`: rescaled so the total equals the
  equal-weight total): H1 — fundamental 0.636, technical 0.636, value 1.909,
  rotation 0.318. H2 — 1.0 / 1.0 / 1.0 / 0.5.

## 2. Results in detail

| | H1 (value 3) | H2 (equal) | H3 (80/20 H2) |
|---|---:|---:|---:|
| Overall total | +647.5% | +2,185.3% | +185.9% |
| Overall ann. | +63.5% | +114.8% | +37.0% |
| Overall Sharpe | 1.17 | 1.61 | 1.57 |
| Overall maxDD | −58.1% | −45.9% | −21.1% |
| Overall Calmar | 1.09 | 2.50 | 1.75 |
| Gates beaten | 3/3 | 3/3 | 2/3 |
| Tune total | +281.9% | +416.5% | +64.3% |
| Tune Sharpe / maxDD | 1.70 / −25.3% | 1.85 / −27.0% | 2.02 / −11.5% |
| Tune legs | 2/3 | 2/3 | 2/3 |
| Test total | +90.1% | +329.6% | +73.3% |
| Test Sharpe / maxDD | 0.86 / −58.1% | 1.47 / −45.9% | 1.34 / −21.1% |
| Test sub-slices beaten | 2/2 | 2/2 | 2/2 |
| Closed trades | 11 | 6 | 6 (sleeve) |
| Win rate | 82% | 100% | 100% |
| Avg win / avg loss | +40.8% / −10.5% | +40.0% / — | +40.0% / — |
| Avg hold / median | 85 d / 80 d | 127 d / 100 d | 127 d / 100 d |
| % time invested | 96.0% | 99.9% | 99.9% (sleeve) |
| Friction drag | 13.6pp | 20.7pp | n/a (blend) |
| MaxDD on $523k | −$303,831 | −$240,032 | −$110,452 |
| Final on $523k | $3,909,629 | $11,952,373 | $1,495,014 |
| Open position at end | SNDK (−46.7% unrealised) | MU (+269.3% unrealised) | MU |

H1 fails drawdown (−58.1% vs the −23.8% limit) and Sharpe (1.17 vs 1.24) on both
gates despite beating both benchmarks on return in every sub-period. H2 fails
only drawdown (−45.9%) on both gates — it beats both benchmarks everywhere else,
with Sharpe 1.61 overall and 1.47 on the test. H3 passes every leg of both gates.

### Trades

H1 (11 closed): AVGO +84.5% (220 d), ANET +50.0%, AVGO +34.7%, ANET +4.1%,
NVDA −11.3%, KLAC +31.9%, MU +104.9% (80 d), STX −9.6%, COHR +32.1%, WDC +9.1%,
MU +15.5%. Open: SNDK entered 2026-08-31, −46.7% unrealised at window end.

H2 (6 closed): KLAC +13.7% (140 d), AVGO +33.4%, ANET +39.3%, NVDA +120.1%
(300 d, entered 2024-01-11), META +1.4%, KLAC +31.9%. Open: MU entered
2025-10-14 at $186.85, +269.3% unrealised at window end ($690.00).

H2's equal weights traded less and held longer (avg 127 d vs 85 d) — the value-3
weight in H1 churns more (12 entries vs 7) and caught the SNDK collapse.
Notably the repo's claim that value-at-3 is the gain does NOT reproduce on our
universe: H2 (equal) beats H1 on total return, Sharpe and drawdown. The
difference is the universe (ours is concentrated in the same names the value
analyst ranks, and the 2025–2026 memory run), not necessarily a refutation of
the repo's S&P 500 measurement — but on OUR gate, value-at-3 is not the winner.

## 3. Calibration — do the grades rank returns on our universe?

At each reset date, the 20-session forward return of each name minus SPY's,
grouped by the grade it held that day (the repo's `calibrate` idea):

| Grade | H1 n | H1 mean excess | H1 median | H1 win | H2 n | H2 mean excess | H2 median | H2 win |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 142 | **+4.03%** | +2.68% | 60% | 247 | **+3.60%** | +1.95% | 58% |
| B | 758 | +2.02% | +0.41% | 52% | 638 | +1.23% | −0.02% | 50% |
| C | 1,737 | +2.56% | +0.62% | 53% | 1,752 | +2.79% | +0.79% | 54% |
| A+ | 0 | — | — | — | 0 | — | — | — |

**The grades do rank returns on our universe: A beats B and C on mean, median and
win rate in both variants.** But two caveats: (a) ALL grades show positive mean
excess over 20 sessions — this window is a bull market for these names, so the
level is flattered and the ranking is the information, not the absolute numbers;
(b) A is rare — 4–6% of name-sessions in H1, 7–12% in H2 — so the system is
selective, making only 12 (H1) / 7 (H2) entries in four years. A+ never fires:
that is the missing sentiment analyst, not a property of the grade rule.

Grade distribution over the window (share of name-sessions): H1 — C ~63–70%,
B ~24–33%, A ~4–6% every year. H2 — C ~67–69%, B ~20–27%, A ~7–12%.

## 4. Coverage — where analysts had no view

Finite-score share over the full panel: fundamental 74.0%, technical 83.4%,
value 45.8%, rotation gated on 45.5% of sessions (participation below median).

- Fundamental: no score for QQQ, CIFR, NBIS, TSM, ASML, SCHD, UNH, SLB, XLE
  (no usable quarterly revenue + gross profit in EDGAR — ETFs, annual-only
  20-F filers, and names whose cost line does not reproduce their gross profit).
  XOM has only 4 quarters with a usable gross-profit tag. IREN/CRWV have 9–10
  quarters (recent filers). Everything else has 19–77 quarters.
- Value: no score for names with no side (21 names) plus names with no TTM
  revenue or no shares outstanding in EDGAR (notably TSM — no usable shares
  concept in its facts).
- Rotation: no vote for the 21 no-side names, and blanked on 45.5% of sessions
  by the participation gate (mostly early in the window, when the 500-session
  participation history is thin, and in low-participation regimes).
- Stance shares: fundamental bull 22.4% / bear 22.5%; technical 25.3% / 25.4%;
  value 14.4% / 14.3% (the value score is sparse, so fewer names rank each day);
  rotation bull 2.9% / bear 8.3% (the installed signed=False quirk: the half
  vote mostly penalises the lagging side rather than rewarding the leader).

## 5. The H3 pass and why it is not yet a candidate — single-trade dominance

H3's pass rests on the H2 sleeve, and the sleeve's return rests on one open
trade: **MU, entered 2025-10-14 at $186.85, +269.3% unrealised at window end
($690.00)**. Counterfactual (sleeve with that trade replaced by parking in SPY
from its entry date, everything else unchanged):

| | H3 as run | H3 without the MU trade |
|---|---:|---:|
| Overall total | +185.9% | +114.6% |
| Overall Sharpe | 1.57 | 1.34 |
| Overall maxDD | −21.1% | −21.1% |
| Gates beaten | 2/3 | 2/3 |
| Test total | +73.3% | +30.1% |
| Test sub-slices beaten | 2/2 | 1/2 |
| Test Sharpe | 1.34 | fails SPY |
| **PASS** | **True** | **False** |

Without MU, H3 misses QQQ overall (+114.6% vs +145.6%) and fails test
consistency and test Sharpe. The same single-trade pattern as C07 (PLTR) and
R4 (APLD): the headline is carried by one name's run. H2's own closed trades
compound to only +521.7%; the open MU trade multiplies the sleeve by a further
~3.7×. H1's open SNDK trade does the opposite (−46.7% unrealised, which is why
H1's closed-trade compound of +1,298% becomes +647.5% overall).

## 6. Recommendation

**Stay 100% SPY/QQQ. Do not trade rotation live, and do not paper-trade H3
forward as a candidate yet.** H3 passes the pre-registered gate — that is real
and it is the second pass in the series — but a pass that collapses when one
trade is removed is the same fragility that sank R4, and the same treatment
applies: run a robustness check first (nearby parameters — reset cadence,
value weight, veto on/off is NOT to be toggled post-hoc to rescue it; rather
check reset 10/40 sessions, entry at A only vs A/A+, and alternate
walk-forward splits, plus whether the grade ranking in §3 survives on the
test period alone). If H3's pass survives, it becomes a candidate to
paper-trade forward; if it collapses, it was a lucky pass and the default
stays 100% SPY/QQQ.

What survives regardless: **the grades rank returns on our universe** (§3) and
**vol scaling remains the only robust drawdown fix** (from the R4 robustness
check). The grade system is the most promising rule family tried so far — the
first whose selection actually orders forward returns on our names — but
promise is not a pass, and this pass is carried by one trade.
