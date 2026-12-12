# Test #72 — Subsector rotation: builders vs chips vs memory (2026-11-12)

**Question (Ani's direction, voice 2026-11-12):** #33 only ever buys data-center builders. "Why can't you do the same for the other subsectors like chips and memory names?" and "how will you know if you gotta go from data center stocks to chip stocks in a certain day — how would you figure out that money flow or rotation?" Design: #33's chassis frozen (same regime rules — QQQ adjusted open gap ≥ 0.00%; VIX prior close < 25.0 with 1-day change ≤ +10%; QQQ prior close above its 21 EMA; risk-off = 100% QQQ; costs 7.5 bps × Σ|Δ| at each open rebalance, #58 segment accounting; window 2022-10-03 → 2026-11-04). On each risk-on day, hold the ONE subsector basket with the highest trailing 20-session equal-weight return computed at the prior close (point-in-time). Ties or insufficient data → Builders. One rule, one lookback (20 = the programme's horizon constant, not tuned). Registration: experiment-register.md, section #72.

**Machinery:** final-engine-backtest-2026-11-12.py imported; its Chassis33 used verbatim for the controls (as #71). The rotation runner is a generalised copy of #58's `run_weights` with a per-day basket chooser; with the chooser forced to Builders it is byte-identical to the verbatim costed control (max |Δdaily return| = 0.00e+00). Leadership signal: each basket's standalone daily return series is computed over the full QQQ calendar (history from 2021-06-01) with the same segment machinery — a continuously-held basket, costs excluded, since it is a signal, not a portfolio; the trailing-20 leader for a decision day uses only the 20 sessions ending at the prior close. Listed-history convention inherited from #58: applied weights renormalise over names with a valid bar that session (CRWV, ARM, SNDK enter when their bars exist). Script: subsector-rotation-test-72-2026-11-12.py; results: subsector-rotation-test-72-2026-11-12-results.json.

## Baskets (membership fixed by subsector, never by performance)

- **Builders (8):** IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR.
- **Chips (11):** NVDA, AMD, AVGO, ARM, TSM, ASML, AMAT, KLAC, LRCX, ANET, CRDO.
- **Memory (4):** MU, SNDK, WDC, STX.

## Control (mandatory — reproduced before any variant was read)

| Control | Got | Pinned reference | Status |
|---|---|---|---|
| Price-only, published window (→2026-11-06) | **+1,017.8%**, Sh 1.43, DD −36.2% | +1,017.8% / 1.43 / −36.2% | ✓ |
| Price-only, engine window (→2026-11-04) | **+1,078.9%**, Sh 1.46, DD −36.2% | +1,078.9% / 1.46 / −36.2% (#58 in-run) | ✓ |
| Costed, engine window | **+618.17%**, Sh 1.22, DD −38.0% | +618.17% (C2) | ✓ |

Benchmarks recomputed in-run (engine window): SPY +120.3% (Sh 1.32, DD −18.8%); QQQ +159.0% (Sh 1.22, DD −22.8%). Risk-on days: 374 of 1,026 (identical signal for control and variant).

## Results (engine window 2022-10-03 → 2026-11-04)

| Variant | Costed total | Sharpe | Max DD | Price-only total | G1 | G2 | G3 |
|---|---|---|---|---|---|---|---|
| **CTRL — always Builders** | +618.2% | 1.22 | −38.0% | +1,078.9% | +107.9% | +338.3% | −21.2% |
| **ROT — trailing-20 leader** | **+706.9%** | **1.37** | **−33.6%** | +1,291.4% | +87.1% | +289.3% | +10.8% |
| SPY B&H | +120.3% | 1.32 | −18.8% | — | +32.2% | +45.6% | +14.4% |
| QQQ B&H | +159.0% | 1.22 | −22.8% | — | +51.1% | +52.2% | +12.7% |

(Sub-period columns are costed for the strategy rows.) Rotation beats the control by **+88.7pp costed** (+212.5pp price-only), with a *shallower* drawdown (−33.6% vs −38.0%) and a higher Sharpe (1.37 vs 1.22) — it is the first basket-composition variant in the programme to beat the #33 control on the headline bar (#58 narrowing and #71 widening both failed it).

## Rotation diagnostics (mandatory — the whipsaw/turnover accounting)

| Diagnostic | Value |
|---|---|
| Days in Builders | 197 of 374 risk-on days (52.7%) |
| Days in Chips | 75 (20.1%) |
| Days in Memory | 102 (27.3%) |
| Leadership switches (between consecutive risk-on days) | **70** — 2022: 0, 2023: 19, 2024: 15, 2025: 25, 2026: 11 |
| Leadership spells | 71; average spell 5.3 risk-on days |
| Total turnover Σ\|Δ\| | 726.0 (control 660.3, +10.0%) |
| Total cost paid (Σ daily cost) | 0.5445 (control 0.4952, +0.0493) |
| Leader persistence (leader still leader 20 sessions later) | **49.7%** (186 of 374 risk-on days) |

Per-subperiod leadership (risk-on days): **G1** (98 days) — Builders 64, Chips 25, Memory 9. **G2** (201 days) — Builders 122, Chips 41, Memory 38. **G3** (75 days) — Builders 11, Chips 9, **Memory 55**.

**Did the known failure mode happen?** Half of it. The leadership signal itself *is* whipsaw-prone: 70 switches, a 5.3-day average spell, and a leader that is still the leader 20 sessions later only ~half the time (well above the 1-in-3 of chance, far from durable). But the cost bleed that usually kills rotation rules did **not** materialise: the baskets are disjoint, a full switch is only ~2 units of Σ|Δ|, and many leadership changes landed across risk-off stretches where the turnover was already being paid — so rotation paid just 0.049 more in total cost than the control (+10% turnover) for +88.7pp of return. The win did not come from predicting durable leadership. It came from G3: in the final sub-period the builders bled (control −21.2%) while the trailing-strength rule sat in Memory for 55 of 75 risk-on days and finished the period positive (+10.8%). Rotation *gave back* return in G1 (+87.1% vs +107.9%) and G2 (+289.3% vs +338.3%) and made it all up, with the margin, in G3.

## Bars (costed; a variant is a replacement candidate only if ALL hold)

| Bar | ROT |
|---|---|
| 1. Total return > #33 control (+618.2%) | ✓ (+706.9%) |
| 2. Total return > QQQ (+159.0%) and > SPY (+120.3%) | ✓ |
| 3. Beats SPY and QQQ in ≥2 of 3 sub-periods | ✓ (2/3 — G1, G2; G3 +10.8% lost to SPY +14.4% and QQQ +12.7%) |
| 4. Sharpe ≥ SPY (1.32) | ✓ (1.37 — note the control itself, at 1.22, does not clear this guardrail) |
| 5. Drawdown under the relative rule | ✓ (−33.6%, inside the −40% reference) |
| **Verdict** | **PASS** |

## Reading

This is a genuine pass under the registered bars — pre-registered, one rule, one lookback fixed at the programme constant, control reproduced byte-exact before the variant was read, no knob search. It is also a narrower pass than the headline suggests, and the report says so plainly: (i) the entire margin over the control is manufactured in one sub-period (G3) by one rotation (into Memory); excluding G3, rotation trails the control in both earlier periods; (ii) the leadership signal's 20-session persistence is 49.7% — the rule is riding short-lived strength, not identifying durable money flow, and in a window where the G3 memory trade does not repeat, the same whipsaw that cost ~20–49pp in G1/G2 is what remains; (iii) this is the third basket-structure test run on this window (#58, #71, #72) — the registration discipline limits, but does not erase, selection effects across the programme. Under Ani's evaluation hierarchy the headline is total return vs the benchmarks and the control, and on that headline rotation wins with a better drawdown and Sharpe profile. Whether that earns it a place next to — or instead of — #33 is Ani's adoption decision, as always; if adopted in any form, the confirmatory leg is a forward paper track, as with every system in this programme. The live #33 paper track was not altered.

**VERDICT — #72: PASS. The trailing-20 subsector rotation beats the #33 control costed (+706.9% vs +618.2%), beats QQQ and SPY overall and in 2 of 3 sub-periods, clears the Sharpe guardrail the control itself misses, and draws down less (−33.6% vs −38.0%) — at ~10% more turnover. Margin concentrated in G3's memory rotation; leadership persistence only 49.7%. Adoption remains Ani's decision; the live #33 track is untouched.**
