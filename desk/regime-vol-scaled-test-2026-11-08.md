# Regime / Vol-Scaled Test — a Different Rule Family
**Date run:** 2026-11-08 · **Starting capital:** $10,000 · **Costs:** 7.5 bps/side, no slippage/tax
**Test window:** 2022-10-03 to 2026-11-06 (1,029 trading days; signals from 2022-01-03, 200-day warm-up)
**Script:** `regime-vol-scaled-test-2026-11-08.py` in this folder · **Trade logs:** `trades_regimevol_R1.csv` … `trades_regimevol_R5.csv` in this folder · **Results JSON:** `regime_vol_scaled_results.json`
**Data:** yfinance daily closes 2022-01-03..2026-11-06, 55 tickers, saved under `data/prices/` (re-verified: SPY $685.24 on 2025-10-27 → $735.29 on 2026-11-06, QQQ $628.09 → $656.10, matching the dashboard exactly). C02 baseline reproduced exactly (+708.7%, Sharpe 1.25, maxDD −51.8%, 11 trades) before any new variant was run.

## Verdict first — R4 PASSES the agreed gate. First pass in the whole series. Read the caveats in §4 before acting on it.

| Variant | Overall total | Gates | Max DD | Sharpe | Tune rank / legs | Test total | PASS / FAIL |
|---|---:|---:|---:|---:|---:|---:|---|
| R1 Regime-gated C02, park SPY | +531.0% | 2/3 | −44.6% | 1.10 | #3 / 0 of 3 | +313.4% | **FAIL — drawdown, Sharpe** |
| R2 Regime-gated C02, DOWN parks CASH | +357.4% | 2/3 | −44.6% | 0.96 | #4 / 0 of 3 | +275.2% | **FAIL — drawdown, Sharpe** |
| R3 Vol-scaled C02 (15% target, floor 25%) | +316.8% | 2/3 | −18.6% | 1.55 | #1 / 3 of 3 | +82.7% | **FAIL — test consistency only** |
| R4 Regime gate + vol scaling | **+321.4%** | 2/3 | **−23.1%** | **1.31** | #2 / 0 of 3 | **+156.3%** | **PASS — overall gate AND test gate** |
| R5 80% SPY / 20% R3 sleeve (best on tune only) | +126.2% | 1/3 | −17.5% | 1.43 | — | +35.8% | **FAIL — total, consistency** |
| SPY buy-hold (total, Adj Close) | +111.2% | — | −18.8% | 1.24 | benchmark | +28.2% | benchmark |
| QQQ buy-hold (total, Adj Close) | +145.6% | — | −22.8% | 1.14 | benchmark | +29.7% | benchmark |

**Decision gate (agreed in advance, same as before):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY. **A variant passes only if it passes that gate on the unseen test period (2025-01-02–2026-11-06) AND overall. R4 is the first variant in the series to do both.** R3 passes the overall gate in full and fails only test consistency; R1/R2 pass return and consistency on test but fail drawdown and Sharpe overall.

**Caveats, stated up front (§4 has the detail):** R4's drawdown leg passes by **0.7pp** in both periods (−23.1% vs the −23.8% limit) — inside noise. And R4's tune period fails **all 3 legs** (tune total +64.8% misses SPY's +65.1% by 0.3pp; tune maxDD −18.9% vs SPY −10.0%; tune Sharpe 1.06 vs 1.61). The pass is not corroborated by the tune period — it is a test-period result. The recommendation is therefore **not** "trade R4 live now" but "R4 is the first candidate worth a robustness check" — see §6.

## 1. Benchmarks per period

| Period | SPY total | SPY Sharpe | SPY maxDD | QQQ total | QQQ Sharpe | QQQ maxDD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Overall 2022-10-03–2026-11-06 | +111.2% | 1.24 | −18.8% | +145.6% | 1.14 | −22.8% |
| Tune 2022-10-03–2024-12-31 | +65.1% | 1.61 | −10.0% | +89.8% | 1.54 | −13.6% |
| Test 2025-01-02–2026-11-06 (unseen) | +28.2% | 0.88 | −18.8% | +29.7% | 0.73 | −22.8% |
| G1 2022-10-03–2023-12-29 | +32.2% | 1.49 | −10.0% | +51.1% | 1.67 | −11.2% |
| G2 2024-01-02–2025-10-24 | +46.4% | 1.34 | −18.8% | +54.8% | 1.25 | −22.8% |
| 2025 Jan–Oct 2025-01-02–2025-10-24 | +16.9% | 1.03 | −18.8% | +21.4% | 1.09 | −22.8% |
| G3 2025-10-27–2026-11-06 | +8.5% | 0.65 | −8.9% | +5.0% | 0.33 | −14.8% |

## 2. Regimes — and why the regime gate could not fix the drawdown

Regime days in the window (1,029 days): **UP 873 (84.8%), DOWN 141 (13.7%), MIXED 15 (1.5%)**. First valid 200-day SMA is 2022-10-18, so the first 11 window days have no valid SMA200 and are treated as DOWN (not-above) — a stated edge effect, 11 of 141 DOWN days. **Regime on 2026-11-06: MIXED** — SPY $735.29 above its 200-day SMA ($730.38), QQQ $656.10 below its 200-day SMA ($680.89).

The key decomposition — C02's worst drawdown did **not** happen in a DOWN or MIXED regime:

| C02 maxDD window | Peak → trough | Decline | Regime mix in the window |
|---|---|---:|---|
| 2026-06-25 → 2026-08-07 (30 days) | $144,706 → $69,799 | **−51.8%** | UP 30 days (−51.8% compounded), DOWN 0 days, MIXED 0 days |

What actually happened in that window: SNDK (entered Feb 18, 2026 at $600.40) peaked, then gave back a large part of its run before exiting Jul 17 at $1,354.82 (still +125.5% on the trade), and CIFR (entered Jul 20 at $20.54) fell to $17.18 by Aug 7 (−16.4%). The market was "UP" the whole time — SPY and QQQ both above their 200-day SMAs — while two single names blew up. A regime defined on SPY/QQQ vs their 200-day SMAs **cannot, by construction, catch a single-name blowup in an UP market**.

Corroboration across the whole window (C02 log returns by regime): UP days +2.149, DOWN days −0.038, MIXED days −0.021 (total +2.09). DOWN/MIXED days contributed almost nothing to C02's return *or* its losses. The max drawdown of the C02 curve restricted to DOWN/MIXED days only is −25.9% (indicative subseries measure, gaps ignored) vs −51.8% on UP days. The regime gate was aiming at the wrong risk: the drawdown was idiosyncratic, not market-regime, risk.

That is why R1/R2 barely dent the drawdown (−44.6% vs C02's −51.8%): the 6 regime exits changed *which* names were held (R1/R2 hold APLD Jun–Nov 2025 +107.7% and COHR Nov 2025–Mar 2026 +66.8% instead of SNDK/CIFR), so they dodged that particular blowup by changing the path, not by exiting ahead of it. Their own maxDD (−44.6%, in the test period) is the same kind of single-name give-back on a different path. R2's cash parking in DOWN regimes cost return (+357.4% vs R1's +531.0%) without cutting the drawdown at all — cash in a DOWN regime does not help when the loss happens in an UP regime. R1 and R2 also fail Sharpe overall (1.10 and 0.96 vs SPY 1.24).

## 3. Results — overall detail

| Variant | Total | Final $10k | Ann. | Sharpe | Max DD | Calmar | Trades | Win % | Avg win | Avg loss | Avg hold (days) | % time invested | Avg exposure | Frictionless | Friction drag | MaxDD $ on $523k |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R1 | +531.0% | $63,103 | +56.8% | 1.10 | −44.6% | 1.28 | 17 | 64.7% | +24.1% | −7.2% | 49.8 | 82.3% | 1.00 | +554.7% | 23.6pp | −$233,023 |
| R2 | +357.4% | $45,740 | +45.0% | 0.96 | −44.6% | 1.01 | 17 | 64.7% | +24.1% | −7.2% | 49.8 | 82.3% | 1.00 | +378.5% | 21.1pp | −$233,023 |
| R3 | +316.8% | $41,681 | +41.7% | 1.55 | −18.6% | 2.24 | 11 | 63.6% | +44.7% | −7.4% | 86.4 | 98.5% | 0.57 | +329.7% | 12.9pp | −$97,444 |
| R4 | +321.4% | $42,142 | +42.1% | 1.31 | −23.1% | 1.82 | 17 | 64.7% | +24.1% | −7.2% | 49.8 | 82.3% | 0.51 | +339.7% | 18.3pp | −$120,986 |
| R5 | +126.2% | $22,623 | +22.1% | 1.43 | −17.5% | 1.26 | 11 (sleeve) | 63.6% | +44.7% | −7.4% | 86.4 | 98.5% sleeve | 0.57 | +127.3% | 1.1pp | −$91,482 |
| SPY | +111.2% | $21,124 | +20.0% | 1.24 | −18.8% | 1.07 | — | — | — | — | — | 100% | — | — | — | −$98,090 |
| QQQ | +145.6% | $24,561 | +24.5% | 1.14 | −22.8% | 1.08 | — | — | — | — | — | 100% | — | — | — | −$119,078 |

### Gate sub-periods (total return, continuous run)

| | G1 | G2 | G3 | Beats BOTH in |
|---|---:|---:|---:|---|
| R1 | +23.1% | +317.4% | +20.0% | G2, G3 (G1 misses both) |
| R2 | −1.7% | +294.9% | +15.1% | G2, G3 |
| R3 | +49.3% | +77.7% | +57.5% | G2, G3 (G1 misses QQQ +51.1% by 1.8pp) |
| R4 | +23.6% | +179.3% | +20.7% | G2, G3 (G1 misses QQQ) |
| R5 | +30.8% | +48.4% | +16.0% | G2 only (G1 misses QQQ, G3 misses SPY) |
| **SPY** | **+32.2%** | **+46.4%** | **+8.5%** | — |
| **QQQ** | **+51.1%** | **+54.8%** | **+5.0%** | — |

### Test-period detail (unseen 2025-01-02–2026-11-06)

| Variant | Test total | Test Sharpe | Test maxDD | Test sub-slices beaten |
|---|---:|---:|---:|---|
| R1 | +313.4% | 1.41 | −44.6% | 2 of 2 (Jan–Oct +235.3%, G3 +20.0% — both beat both) |
| R2 | +275.2% | 1.35 | −44.6% | 2 of 2 (Jan–Oct +217.1%, G3 +15.1%) |
| R3 | +82.7% | 1.34 | −18.6% | 1 of 2 (Jan–Oct +14.1% beats SPY +16.9%? **No** — +14.1% misses SPY by 2.8pp and QQQ +21.4% by 7.3pp; G3 +57.5% beats both) |
| R4 | +156.3% | 1.58 | −23.1% | 2 of 2 (Jan–Oct +109.1%, G3 +20.7% — both beat both) |
| R5 | +35.8% | 1.13 | −17.5% | 1 of 2 (Jan–Oct +15.7% misses QQQ +21.4% by 5.7pp; G3 +16.0% beats both) |
| SPY | +28.2% | 0.88 | −18.8% | — |
| QQQ | +29.7% | 0.73 | −22.8% | — |

Correction on R3's Jan–Oct sub-slice: +14.1% misses **both** benchmarks (SPY +16.9%, QQQ +21.4%), not just QQQ. R3's test-consistency failure is 7.3pp vs QQQ and 2.8pp vs SPY in that sub-slice.

### What vol scaling did

R3 is the same 11 C02 trades, only with exposure scaled: average exposure 0.57 (i.e. on average 57% in the rotation name, 43% in SPY). It cut the maxDD from −51.8% to **−18.6%** — better than SPY's −18.8% — and produced the best Sharpe in the whole series (**1.55** overall, 1.76 in tune, 1.34 on test) and the best tune period of any variant (3/3 legs, +125.3%). The mechanism is exactly what the papers predict: when a holding's 20-day realised vol spikes (the blowup), exposure falls toward the 25% floor, so the loss is taken on a quarter of the capital. CLS was held at 25% exposure for most of its run; SNDK at 25% too — which also means the big wins were taken at reduced size (SNDK +125.3% and CLS +115.5% at ~25% exposure), so total return fell from +708.7% to +316.8%. Vol scaling trades return for drawdown, and here the trade was favourable on risk but not quite enough on consistency: R3 fails only the test-consistency leg.

R5 (80% SPY / 20% R3 sleeve, R3 picked on tune only) is +126.2% overall, Sharpe 1.43, maxDD −17.5% — it fails total return (misses QQQ +145.6% by 19.4pp) and consistency (gates 1/3; test Jan–Oct +15.7% misses QQQ by 5.7pp). Diluting a good sleeve with 80% SPY does not fix its consistency problem.

## 4. R4 — the pass, and exactly how thin it is

R4 (regime gate + vol scaling, 17 trades, average exposure 0.51) passes **every leg of both gates**:

- **Overall:** total +321.4% beats SPY +111.2% and QQQ +145.6%; gates 2/3 (G2 +179.3%, G3 +20.7% beat both; G1 +23.6% misses QQQ +51.1%); maxDD −23.1% vs SPY −18.8% — **passes the drawdown leg by 0.7pp** (limit −23.8%); Sharpe 1.31 vs SPY 1.24 — passes by 0.07.
- **Test (unseen):** total +156.3% beats both; both sub-slices beat both (Jan–Oct +109.1%, G3 +20.7%); test maxDD −23.1% vs SPY test −18.8% — **passes by 0.7pp again**; test Sharpe 1.58 vs SPY 0.88 — passes comfortably.
- R4's maxDD window is **2025-01-22 → 2025-04-08** (−23.1%, peak $18,062 → trough $13,884 on $10k) — a test-period drawdown, not the C02 Jun–Aug 2026 blowup. Its top trades are APLD +107.7% (121 days, Jun–Nov 2025), COHR +66.8% (79 days), ORCL +25.2%; 6 regime exits fired.

The thin parts, not hidden:

1. **The drawdown leg passes by 0.7pp in both periods.** A slightly different drawdown definition (e.g. intraday rather than close-to-close) or a slightly different regime/vol parameter could flip it. This is within noise.
2. **The tune period contradicts the pass: 0/3 legs.** Tune total +64.8% misses SPY's +65.1% by 0.3pp; tune maxDD −18.9% vs SPY −10.0% (fails by 8.9pp); tune Sharpe 1.06 vs SPY 1.61. R4 was not picked on tune — it ranked #2 on tune legs-then-total behind R3 — so this is not a tune-overfitting story, but it is a "the rule looked bad for two years, then good for two years" story. A rule whose tune and test disagree that sharply is not yet a trusted rule.
3. **17 trades, two of which carry the return.** APLD +107.7% and COHR +66.8% are most of the edge; without them the variant does not pass. Same concentration caveat as C07's PLTR trade, though less extreme (two trades, not one, and the Sharpe/drawdown legs do not rest on them alone).
4. **The regime leg adds almost nothing over vol scaling alone.** R4 vs R3: same return band (+321% vs +317%), worse drawdown (−23.1% vs −18.6%), worse Sharpe (1.31 vs 1.55). The regime gate's contribution is a different trade path (17 trades vs 11), not a demonstrated risk improvement — §2 shows why: the risk it gates was never the risk that caused the drawdown.

## 5. What this does and does not show

- **Does show:** (1) Vol scaling is the first mechanism in this series that actually fixes the drawdown (R3: −51.8% → −18.6%, Sharpe 1.55, tune 3/3) — the papers' prediction holds on this data. (2) A market-regime gate defined on SPY/QQQ vs 200-day SMAs does not fix the drawdown, because the drawdown was idiosyncratic single-name risk in an UP market. (3) The combination (R4) passes the agreed gate on both periods — the first pass in the series. (4) Parking in cash in DOWN regimes (R2) costs return and fixes nothing here.
- **Does not show:** that R4 is safe to trade live. The pass is by 0.7pp on drawdown, the tune period fails all 3 legs, and the return rests on 17 trades with two big winners. It also does not show that 15% target vol / 25% floor are the right parameters — they were fixed in advance and never varied, so there is no evidence the pass survives nearby parameter choices. That is the next test, not a conclusion.
- **Regime note:** gate periods were pre-defined; sub-period labels are descriptive, not a separate test. Signals are the same recomputed proxy as the sweep (trendline gate omitted, as documented in the decisive test). Single-position total returns remain implementation-fragile; the drawdown, walk-forward and regime-decomposition findings are the robust parts.

## 6. Method — fixed in advance

- **Regime:** UP = SPY close above its 200-day SMA AND QQQ close above its 200-day SMA; DOWN = SPY below its 200-day SMA; MIXED = otherwise. Computed from closes known at the signal date, no look-ahead. First valid SMA200 2022-10-18; the 11 window days before it are treated as DOWN (not-above).
- **Vol scaling:** exposure e = min(1.0, 0.15 / 20-day realised vol), floor 0.25, recomputed at Friday closes only, from the current holding's daily returns. While holding, the portfolio is e in the name + (1−e) in SPY (daily return blend at the week's e; within-week drift not tracked, stated approximation). While flat, 100% SPY park and e = 1.0 — the park leg is NOT vol-scaled (a different, untested variant). Entry/exit costs apply to the rotation leg only (e × value × 7.5 bps); weekly rebalancing pays 7.5 bps on |Δe| × value. Per-trade risk is NOT 1% risk / 2× ATR here — this test varies portfolio exposure, not per-trade risk.
- **Variants:** R1 regime-gated C02 (no new buys outside UP; exit existing at next Friday close; park SPY); R2 same, DOWN parks cash, MIXED parks SPY; R3 vol-scaled C02 in all regimes; R4 R1 + R3; R5 best of R1–R4 on tune legs-then-total (R3) as 80% SPY / 20% sleeve (sleeve run with park=None, i.e. cash when flat, remainder leg cash). All: Balanced Buy trigger, weekly-21 EMA exit, park SPY unless stated, single position, tie-break fixed highest 20-day momentum.
- **Walk-forward:** tune 2022-10-03–2024-12-31 (rank by gate legs passed, tie-break tune total return); test 2025-01-02–2026-11-06 (unseen). Pass requires the gate on test AND overall. Test gate: test total beats both benchmarks' test totals; beats both in both test sub-slices; test maxDD no worse than SPY's test maxDD by more than 5pp; test Sharpe ≥ SPY's test Sharpe.
- **Costs, window, benchmarks:** $10k, 7.5 bps/side, no slippage/tax, no look-ahead, entry/exit at signal close. Benchmarks are Adj Close total return.
- **No variants added or dropped after seeing results; the regime definition and target vol were not changed after seeing results.**
- **Correction made during this run (stated, not hidden):** the first R5 computation applied the window-slice twice (the blend output is already window-length, and the evaluator sliced it again), giving +88.0% with a 39.4pp friction drag — both wrong. The evaluator was fixed to accept already-windowed blend output, and R5 was recomputed: +126.2%, friction drag 1.1pp (consistent with the sleeve's own 6.9pp drag at 20% weight). R1–R4 were unaffected (full-calendar inputs) and were not re-run; their numbers are unchanged from the first run.

## 7. Recommendation

**R4 passes the agreed gate — the first variant in the series to do so. Do not trade it live yet.**

The pass is real under the rules we agreed, but it is thin (0.7pp on drawdown) and contradicted by its own tune period (0/3 legs). The honest next step is a **robustness check before any live consideration**: vary the target vol (10% / 20%), the floor (0% / 50%), and the regime definition (e.g. 100-day SMA, QQQ-only), and re-split the walk-forward (e.g. tune 2023–2025 / test 2022 + 2026) — if R4's pass survives nearby parameters and a different split, it is a candidate to paper-trade forward; if it collapses, it was a lucky pass and the default stays 100% SPY/QQQ. Vol scaling itself (R3) is the finding worth keeping regardless: it is the only mechanism so far that fixed the drawdown, with the best Sharpe in the series, and it is worth remembering as a sizing rule for positions already owned.

Keep the guardrails for holdings already owned — catalyst guard, QQQ-below-200-day wait, level alerts, 8pm/8am notes as a decision aid — not as a rotation engine. The weekly-21 EMA exit remains worth remembering as a holding rule for existing positions.

*End of report. Backtest only — no trades were placed, no orders, no positions changed.*
