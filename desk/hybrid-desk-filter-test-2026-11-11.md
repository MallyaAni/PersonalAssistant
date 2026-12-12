# Test #58 — #33 plain hybrid + Desk-grade basket filter (2026-11-11)

**Caveat (read first):** the Desk grades used here are the desk's *recalculated* point-in-time replay — the exported history panel (`repo-grade-ingestion/incoming/repo_panel_panel.json`, vintage asof 2026-11-04, policy `graded-equal-weight/5`) regenerated past grades under the desk's current rules; they are **not** the grades as published on each historical day. Every number below is therefore design evidence about the filter idea, one notch below true out-of-sample proof. A pass would have been a proposal to Ani, not an adoption; the live #33 paper track is untouched by this test.

## Verdict

**F1 FAIL. F2 FAIL.** Letting the Desk grades choose the risk-on basket does not improve #33 — it severely degrades it on return, Sharpe, and drawdown, under both the price-only and the costed convention. The control passes the amended gate (price-only); neither filtered arm comes close. No proposal arises.

## Instrument check (mandatory control reproduction)

The #33 machinery (frozen regime rule, leg accounting, `data/hybrid_ohlc` cache, reused verbatim from the #35 script) was re-run on #33's published window (2022-10-03 → 2026-11-06, price-only):

| | Total | Sharpe | maxDD |
|---|---|---|---|
| Published #33 | +1,017.8% | 1.43 | −36.2% |
| Reproduced in-run | +1,017.8% | 1.43 | −36.2% |

Exact. The generalised weights engine used for the arms was cross-checked against the verbatim leg engine on the capped window: max absolute daily-return difference 2.2e-16 — the arms differ from the control only by the grade filter, nothing else. The <3-valid-names basket fallback never binds in the window (minimum 5 valid basket names per segment).

## Convention note — a discrepancy in the test spec, resolved openly

The pre-registration text (following the forward paper track's definition) describes the control with "costs 7.5 bps × Σ|Δweights|", yet also demands the control reproduce +1,017.8% within small tolerance. Those two clauses conflict: **the published #33 backtest is price-only** (Ani's standing direction for backtests, 2026-11-09: "dont include trading costs just the stock price"; the 7.5 bps convention belongs to the forward paper track, which exists precisely to price the friction the backtest omits). A costed control cannot reproduce +1,017.8% — and does not (+618.2%, below). Resolution: headline results are **price-only**, the convention of the entire hybrid family (#33/#35/#36/#44) and the only one under which the register's own reproduction test is satisfiable; the costed variant is run on **all** arms, control included, and fully reported as a sensitivity. The verdict is the same under both conventions.

## Results — window 2022-10-03 → 2026-11-04 (Desk panel end)

Benchmarks recomputed in-run on this capped window: **SPY +120.3% (Sh 1.32, DD −18.8%)**, **QQQ +159.0% (Sh 1.22, DD −22.8%)** — vs the published full-window (→2026-11-06) SPY +111.2% / QQQ +145.6%; Nov 5–6 were down days, which is also why the capped-window control (+1,078.9%) sits above the full-window published figure (+1,017.8%). Sub-period benchmarks: G1 SPY +32.2% / QQQ +51.1%; G2 SPY +45.6% / QQQ +52.2%; G3 SPY +14.4% / QQQ +12.7%.

### Price-only (headline)

| Arm | Total | Sharpe | maxDD | G1 | G2 | G3 | Gate |
|---|---|---|---|---|---|---|---|
| Control (#33) | **+1,078.9%** | **1.46** | **−36.2%** | +139.4% | +453.2% | −11.0% | **PASS** (beats both overall, 2/3 subs, Sh ✓, DD ✓) |
| F1 (A/A+ only) | +229.2% | 0.85 | −44.5% | +38.3% | +247.0% | −31.4% | FAIL (1/3 subs, Sh ✗, DD ✗) |
| F2 (≥ B) | +244.8% | 0.87 | −49.5% | +42.3% | +274.0% | −35.2% | FAIL (1/3 subs, Sh ✗, DD ✗) |

### Costed sensitivity (7.5 bps × Σ|Δ applied weights| at each open)

| Arm | Total | Sharpe | maxDD | G1 | G2 | G3 | Gate |
|---|---|---|---|---|---|---|---|
| Control (#33) | +618.2% | 1.22 | −38.0% | +107.9% | +338.3% | −21.2% | FAIL (Sharpe leg only: 1.22 < SPY 1.32) |
| F1 | +136.8% | 0.68 | −49.0% | +30.4% | +188.1% | −36.9% | FAIL (every leg) |
| F2 | +107.6% | 0.61 | −54.4% | +23.1% | +194.6% | −42.7% | FAIL (every leg) |

Cost drag (total-return points surrendered to friction): control 460.7pp (growth factor ×0.642 — 330 regime switches at Σ|Δ| = 2.0 each dominate), F1 92.4pp, F2 137.2pp. Total turnover Σ|Δw| over the window: control 660.3 (mean 0.644/day), F1 439.0 (0.428/day), F2 675.8 (0.659/day) — F2 actually trades *more* than the control despite holding fewer names: churn across the B boundary adds switches on top of the regime switches. The costed control's Sharpe-leg failure is a property of #33 itself under friction (already known from the forward track's design brief), not something the filter causes or cures.

## Qualifier statistics (374 risk-on days of 1,026 simulated sessions)

**F1 (A/A+):** mean **1.03** names held per risk-on day; distribution of qualifier counts: 0 on **130 days (34.8%)** — on a third of risk-on days *no* basket name carried an A/A+ and the arm sat in 100% QQQ, missing the basket day entirely — 1 on 128 days, 2 on 93, 3 on 22, 4 on 1. Per-name share of risk-on days qualified: COHR 30.7%, CRWV 18.4%, APLD 15.2%, CORZ 11.2%, IREN 10.7%, WULF 7.8%, NBIS 4.8%, CIFR 3.7%.

**F2 (≥ B):** mean **3.12** names held; never zero qualifiers (min 1, max 7). Per-name share qualified: COHR 87.4%, APLD 58.8%, CRWV 36.4%, WULF 36.1%, CIFR 28.3%, CORZ 24.1%, IREN 20.9%, NBIS 19.8%.

(Held frequency equals qualified frequency for every name in both arms — whenever a qualifier had no price data it was pre-listing, and its panel span starts at listing, so it never qualified before it could be held.)

## Reading

The filter attacks exactly what makes #33 work. The regime engine's edge is breadth on good days: the equal-weight 8-name basket harvests the basket's average move on the 374 risk-on days. The Desk filter (i) removes that breadth — F1 holds ~1 name, F2 ~3 — converting a diversified basket day into concentrated single-name bets, which shows up directly as deeper drawdowns (−44.5% / −49.5% vs −36.2%) at lower Sharpe; (ii) is systematically late — grades are close-of-day analyst aggregates, so names are excluded during the early part of their runs and admitted after (the same staleness pattern as #55's finding that recalculated Desk grades chop trend rides: MU +6.7% across 11 episodes vs +593.6% held); and (iii) in F1's case forfeits a third of all risk-on days outright. Both arms still beat both benchmarks overall (price-only) on the strength of G2, but that is the regime engine's residue, not the filter's contribution — the control beats them by ~830pp on the identical signal. Sub-period G3, the most recent regime, is where the filtered arms bleed most (−31% / −35% vs control −11% vs QQQ +12.7%).

**Conclusion:** the Desk-grade basket filter is rejected as a modification of #33. This closes test #58 as registered; it says nothing against the Desk grades' separate use as the dashboard's grade source or as the gate in test #56/#57's per-name swing design, where the grade never has to carry a whole basket day.

## Files

- Script: `hybrid-desk-filter/hybrid-desk-filter-test-2026-11-11.py`
- Results: `hybrid-desk-filter/hybrid_desk_filter_results.json` (all arms × both conventions, benchmarks, gate legs, qualifier stats, control-reproduction record)
- Daily series: `hybrid-desk-filter/hybrid_desk_filter_daily.csv`
