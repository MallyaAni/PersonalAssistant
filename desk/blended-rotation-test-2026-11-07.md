# Blended Rotation Test — Smaller Size + Diversification
**Date run:** 2026-11-07/08 · **Starting capital:** $10,000 · **Costs:** 7.5 bps/side, no slippage/tax
**Test window:** 2022-10-03 to 2026-11-06 (1,029 trading days in window; signals start after a 200-day warm-up)
**Script:** `blended-rotation-test-2026-11-07.py` in this folder · **Trade logs:** `trades_blended_V1_momentum.csv`, `trades_blended_DIV_*.csv` in this folder
**Data:** yfinance daily closes 2022-01-03..2026-11-06, 55 tickers (re-fetched for this run; /tmp/decisive prices from the decisive run were gone — /tmp is ephemeral — and the re-fetch matches: 1,217 bars, SPY/QQQ closes match the dashboard exactly). Split-adjusted Close for signals, Adj Close for total-return benchmarks.

## Verdict first — NONE PASS. Stay 100% SPY/QQQ, do not trade rotation live even at small size.

| Blend | Overall total | Beats SPY & QQQ overall? | Gates beaten (of 3) | Max DD vs SPY | Sharpe vs SPY 1.24 | PASS / FAIL |
|---|---:|---|---|---:|---:|---|
| B1 80% SPY / 20% V1 | +146.8% | Yes, barely (+146.8% vs SPY +111.2%, QQQ +145.6%) | 1 of 3 (G3 only) | −24.3% (5.5pp worse) | 1.18 | **FAIL — consistency, drawdown, Sharpe** |
| B2 70% SPY / 30% V1 | +160.2% | Yes | 2 of 3 (G1, G3) | −28.9% (10.1pp worse) | 1.05 | **FAIL — drawdown, Sharpe** |
| B3 50% SPY / 50% V1 | +175.4% | Yes | 2 of 3 (G1, G3) | −38.4% (19.6pp worse) | 0.87 | **FAIL — drawdown, Sharpe** |
| B4 80% SPY / 20% diversified Balanced (vol-scaled) | +132.3% | No (fails QQQ +145.6%) | 1 of 3 (G2 only) | −21.4% (2.6pp worse) | 1.18 | **FAIL — total return, consistency, Sharpe** |
| B5 80% SPY / 20% diversified Strict (vol-scaled) | +87.3% | No | 0 of 3 | −17.9% (better than SPY) | 1.06 | **FAIL — total return, consistency, Sharpe** |
| B4eq sensitivity: 80% SPY / 20% diversified Balanced (equal weight) | +128.3% | No (fails QQQ) | 1 of 3 (G2 only) | −20.4% (1.6pp worse) | 1.23 | **FAIL — total return, consistency, Sharpe (by 0.01)** |
| SPY buy-hold (total, Adj Close) | +111.2% | — | — | −18.8% | 1.24 | benchmark |
| QQQ buy-hold (total, Adj Close) | +145.6% | — | — | −22.8% | 1.14 | benchmark |

**Decision gate (agreed in advance, same as the decisive test, applied to the BLENDED portfolio):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY (1.24). **No blend passes.** B1 is closest on total return (beats QQQ by only 1.2pp overall) and B4/B4eq are closest on risk (drawdown passes, Sharpe misses by 0.06 / 0.01) — but no blend passes all three legs at once.

## 1. What smaller size did — and did not — do

Ani's point was right in direction: smaller size cuts the *portfolio* drawdown in dollars even though the sleeve's own % drawdown is unchanged.

- Pure V1 momentum sleeve: maxDD **−60.8%**. On a $523,000 portfolio that is **−$317,818** at the worst point.
- B1 (20% sleeve): maxDD **−24.3%**, **−$127,178** on $523k. Final value on $523k: **$1,290,584** vs SPY $1,104,794 and QQQ $1,284,524.
- B2 (30%): maxDD −28.9%, −$151,059 on $523k, final $1,360,808.
- B3 (50%): maxDD −38.4%, −$200,750 on $523k, final $1,440,553.
- B4 (20% diversified): maxDD −21.4%, −$111,725 on $523k, final $1,214,781.
- B5 (20% diversified strict): maxDD −17.9%, −$93,650 on $523k — the *only* blend with a smaller drawdown than SPY — but final $979,510, below both benchmarks.

So smaller size did make the stress survivable in dollar terms, and B4/B5 did bring the drawdown down to SPY-like levels. What it did **not** do is buy a return that beats QQQ consistently: the extra return from the sleeve is diluted by the SPY base, and the sleeve's own return is not reliable enough (see §3) to carry the blend past QQQ in more than one or two periods.

## 2. Method — fixed in advance

- **Tie-break FIXED: highest 20-day momentum**, for every rotation sleeve. This is the conservative momentum tie-break from the decisive report. The Sharpe tie-break version is NOT reported as headline and was not switched to make a blend pass.
- **Blends are daily-rebalanced to target weights:** each day, portfolio return = w_SPY × r_SPY + w_sleeve × r_sleeve, so the allocation stays at target. The SPY leg is Adj Close (total return, with dividends). The sleeve leg is the sleeve's own daily equity curve (cash earns 0% when flat).
- **V1 sleeve (B1–B3):** single-position Balanced proxy (same signal definition as the decisive test: reclaim above 9 EMA + confluence ≥2 + weekly NOT in downtrend + QQQ above its pivot + no catalyst guard in 2026-10-27→11-06), enter at Buy close, exit at Sell close (close below 9 EMA), cash when flat. 160 trades, 77.3% of window days invested.
- **Diversified sleeve (B4/B5):** up to 5 open Balanced (B4) or Strict (B5) Buy names at once, momentum-ranked entry, Sell on close below 9 EMA, weekly (Friday) rebalance. **Vol-scaled sizing:** target weights at rebalance are ∝ 1/ATR(14) — vol-scaled *relative* weights, fully invested. The absolute 1%-risk / 2×ATR sizing was NOT used as the position size: for volatile names it would give a position of only ~3–8% of the sleeve (shares = 1% × sleeve / (2×ATR)), leaving most of the sleeve in cash, so the result would have been a cash-drag test, not a diversification test. This is stated here, not hidden. An equal-weight sensitivity (B4eq) is also reported. New names are funded from available cash only — if the sleeve is fully invested, a new Buy that fires gets no cash until a Sell frees some. That is realistic and it matters in G3 (see §4).
- **Catalyst guard:** only the known 2026-10-27→11-06 midterm window, as in the decisive test. Earlier years: guard off (dates not reliably dated for every ticker/year), stated rather than invented.
- **Gate sub-periods:** G1 2022-10-03–2023-12-29 (bear bottom + recovery), G2 2024-01-02–2025-10-24 (rally + AI hype run-up), G3 2025-10-27–2026-11-06 (the 1-year window). Returns are continuous-run, not restarted at each break.

## 3. Reproduction discrepancy — the fragility is worse than the decisive report suggested

My V1 momentum sleeve does **not** reproduce the decisive report's momentum number:

| V1 single-position, momentum tie-break | Overall | G1 | G2 | G3 (1Y) |
|---|---:|---:|---:|---:|
| This run | **+138.5%** | +110.4% | +18.3% | **+10.3%** |
| Decisive report, momentum tie-break | +196.3% | — | — | +18.7% |
| Decisive report, Sharpe tie-break | +435.3% | +13.8% | +146.5% | +107.1% |
| Dashboard Portfolio A (1Y only) | — | — | — | +10.09% |

My G3 (+10.3%) actually lands almost exactly on the dashboard's +10.09%, while the decisive momentum version gave +18.7% for the same window. My G1 (+110.4%) is wildly different from the decisive Sharpe version's G1 (+13.8%). The signal definition is the same on paper; the difference is in implementation details of the proxy (entry/exit timing on same-day sell+buy, momentum look-back handling, universe handling for newly-listed names). I did not tune anything to land on the dashboard number — the code was written from the decisive script's signal definition and the tie-break was fixed before running.

**Conclusion: the total-return number for single-position rotation is not just tie-break-fragile, it is implementation-fragile — the same rule, honestly implemented twice, gives +138% vs +196% overall, and +10% vs +19% vs +107% in one year.** The drawdown, by contrast, is consistent across all implementations: −58.8% to −61.4% (decisive) and −60.8% (this run). Do not quote any of the +138% / +196% / +435% figures as "the system beat SPY" — they are proxy numbers, and the blended verdicts that depend on them inherit that uncertainty. The FAIL verdicts on drawdown and Sharpe are the robust part; the B1 overall-return win over QQQ (+1.2pp) is within that implementation noise and should not be treated as a real edge.

## 4. Results — overall and per sub-period

### Overall (2022-10-03–2026-11-06)

| Portfolio | Total | Final $10k | Ann. | Sharpe | Max DD | Calmar | Final on $523k | MaxDD $ on $523k |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B1 80/20 V1 | +146.8% | $24,677 | +24.7% | 1.18 | −24.3% | 1.02 | $1,290,584 | −$127,178 |
| B2 70/30 V1 | +160.2% | $26,019 | +26.3% | 1.05 | −28.9% | 0.91 | $1,360,808 | −$151,059 |
| B3 50/50 V1 | +175.4% | $27,544 | +28.1% | 0.87 | −38.4% | 0.73 | $1,440,553 | −$200,750 |
| B4 80/20 DIV Balanced vol | +132.3% | $23,227 | +22.9% | 1.18 | −21.4% | 1.07 | $1,214,781 | −$111,725 |
| B5 80/20 DIV Strict vol | +87.3% | $18,729 | +16.6% | 1.06 | −17.9% | 0.93 | $979,510 | −$93,650 |
| B4eq 80/20 DIV Balanced equal | +128.3% | $22,831 | +22.3% | 1.23 | −20.4% | 1.10 | $1,194,042 | −$106,622 |
| SPY buy-hold | +111.2% | $21,124 | +20.0% | 1.24 | −18.8% | 1.07 | $1,104,794 | −$98,090 |
| QQQ buy-hold | +145.6% | $24,561 | +24.5% | 1.14 | −22.8% | 1.08 | $1,284,524 | −$119,078 |

Pure sleeves, for comparison (100% sleeve, no SPY):

| Sleeve alone | Total | Sharpe | Max DD | Calmar | Trades / events | % time invested | Frictionless |
|---|---:|---:|---:|---:|---:|---:|---:|
| V1 momentum single | +138.5% | 0.65 | −60.8% | 0.39 | 160 trades | 77.3% | +190.9% |
| V2 momentum single (strict) | +32.7% | 0.38 | −43.0% | 0.17 | 71 trades | 55.1% | — |
| DIV Balanced vol (5 names) | +122.5% | 0.63 | −43.4% | 0.50 | 2,126 events | 91.5% | +135.8% |
| DIV Balanced equal (5 names) | +142.4% | 0.71 | −44.8% | 0.54 | 2,080 events | 91.5% | +200.4% |
| DIV Strict vol (5 names) | −6.6% | 0.13 | −45.7% | −0.04 | 502 events | 59.0% | −22.8%† |
| DIV Strict equal (5 names) | +29.9% | 0.36 | −40.2% | 0.16 | 476 events | 59.0% | +13.6%† |

† Frictionless diversified numbers are not cleanly comparable to net: changing the cost changes the cash available, which changes which entries can be funded, so the trade path itself diverges. The V1 single-position frictionless figure (+190.9% vs +138.5% net, 52pp drag over 160 trades) is the clean friction read. For the diversified sleeves, treat the frictionless column as indicative only.

**Diversification did NOT fix the drawdown.** The pure diversified sleeves still draw down −40% to −45%, vs −60.8% single-position — better, but still more than double SPY's −18.8%. Holding 5 names instead of 1 spreads the single-name blow-ups, but the names are correlated (they all fire Buy in the same rallies and Sell in the same crashes), so in G3 the diversified sleeve fell −37.9% (vol) / −25.6% (equal) while the single-position V1 sleeve was +10.3% in G3 — diversification kept it invested in losers through the crash instead of rotating out. That is the opposite of what diversification was supposed to do here, and it is why B4's G3 is −1.8% while B1's G3 is +12.7%.

### Gate sub-periods (total return)

| | G1 | G2 | G3 | Beats BOTH in |
|---|---:|---:|---:|---|
| B1 | +50.6% | +48.6% | +12.7% | G3 only (G1 misses QQQ by 0.5pp, G2 misses QQQ) |
| B2 | +59.7% | +48.0% | +14.2% | G1, G3 (G2 misses QQQ) |
| B3 | +77.1% | +43.7% | +15.6% | G1, G3 (G2 misses both) |
| B4 | +35.0% | +75.8% | −1.8% | G2 only |
| B5 | +26.9% | +44.1% | +2.2% | none |
| B4eq | +35.6% | +66.3% | +1.8% | G2 only |
| **SPY** | **+32.2%** | **+46.4%** | **+8.5%** | — |
| **QQQ** | **+51.1%** | **+54.8%** | **+5.0%** | — |

Pure sleeves per gate period: V1 momentum G1 +110.4% / G2 +18.3% / G3 +10.3% (beats both only in G1 and G3, and G1 is the period where the decisive Sharpe version gave only +13.8% — see §3, do not trust the G1 number). DIV Balanced vol G1 +22.7% / G2 +204.0% / G3 −37.9%. DIV Strict vol G1 +2.6% / G2 +24.7% / G3 −25.9%.

## 5. What this does and does not show

- **Does show:** (1) Smaller size does cut portfolio drawdown in dollars — B1's worst fall on $523k is −$127k, not −$318k — and B4/B5 bring drawdown to SPY-like levels. (2) Even at 20–50% size, no blend passes the agreed gate: B1/B2/B3 fail on drawdown and Sharpe, B4/B5 fail on total return and consistency. (3) Diversification across 5 names did not fix the drawdown (−40% to −45% for the pure sleeve) and hurt in G3, because the names are correlated and the sleeve stays invested through the crash. (4) The strict signals (B5, DIV Strict) are the worst on return — stricter is not the fix here.
- **Does not show:** that a smaller, diversified rotation *could never* work — it shows these blends, with this proxy, on this data, under this gate, do not pass. The single-position total returns are implementation-fragile (§3), so the B1–B3 overall-return wins over QQQ (B1 by only 1.2pp) are within noise. The drawdown and Sharpe failures are the robust findings.
- **Regime note:** gate periods were pre-defined; sub-period labels are descriptive, not a separate test. No fundamental data was used in this test (price/volume only), so no fundamental score was filled in — per the skill, it is left blank rather than set to a neutral placeholder.

## 6. Recommendation

**Stay 100% SPY/QQQ. Do not trade rotation live even at small size — not B1, not B4, not B5.**

Smaller size made the idea *survivable*, but it did not make it *better than holding SPY/QQQ* on the gate we agreed. The closest blends are B1 (beats QQQ overall by 1.2pp, but fails consistency, drawdown by 5.5pp, and Sharpe) and B4eq (drawdown and Sharpe essentially at SPY's level, but beats QQQ in only 1 of 3 periods and fails overall). Neither is a pass, and B1's margin is inside the implementation noise documented in §3.

Keep what is useful as guardrails for holdings already owned — catalyst guard, QQQ-below-200-day wait, level alerts, 8pm/8am notes as a decision aid — not as a rotation engine. If a next test is wanted, it should be a different, slower rule (e.g. Faber 200-day on SPY/QQQ only, monthly rotation), tested the same way with the tie-break fixed in advance — not another size or diversification tweak on this 9-EMA reclaim rule.

*End of report. Backtest only — no trades were placed, no orders, no positions changed.*
