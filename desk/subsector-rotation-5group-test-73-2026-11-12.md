# Test #73 — Wider rotation universe: five groups (2026-11-12)

**Question (Ani, voice 2026-11-12: "why don't you add more sectors then?"):** #72 rotated among 3 groups (Builders/Chips/Memory) and passed. Does widening the CHOICE SET to 5 groups — still holding only ONE group at a time — help or hurt? This is a different axis from #71: widening a *held* basket diluted it (FAIL); widening the *menu* keeps concentration but gives the trailing-strength rule more chances to crown a noise leader. Registration: experiment-register.md, section #73.

**Machinery:** #72 frozen exactly (generalised copy of `subsector-rotation-test-72-2026-11-12.py`, itself on the final-engine harness's verbatim Chassis33): same regime gate (QQQ adjusted open gap ≥ 0.00%; VIX prior close < 25.0 with 1-day change ≤ +10%; QQQ prior close above its 21 EMA), risk-off = 100% QQQ, leader = highest trailing 20-session equal-weight group return at the prior close, ties → Builders, window 2022-10-03 → 2026-11-04, costs 7.5 bps × Σ|Δ| at each open rebalance (#58 segment accounting). Script: `subsector-rotation-5group-test-73-2026-11-12.py`; results: `subsector-rotation-5group-test-73-2026-11-12-results.json`.

## Groups (31 of the 32 panel names; ETN excluded by registration — a lone power name is not a group)

- **Builders** = IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR (as #72)
- **Chips** = NVDA, AMD, AVGO, ARM, TSM, ASML, AMAT, KLAC, LRCX, ANET, CRDO (as #72)
- **Memory** = MU, SNDK, WDC, STX (as #72)
- **Platforms** = AAPL, MSFT, GOOGL, META (new)
- **Software** = ORCL, PLTR, CDNS, SNPS (new)

## Controls (mandatory — all reproduced before the variant was read)

| Control | Got | Reference | Status |
|---|---|---|---|
| #33 price-only, published window (→2026-11-06) | +1,017.8%, Sh 1.43, DD −36.2% | +1,017.8% / 1.43 / −36.2% | ✓ |
| #33 price-only, engine window | +1,078.9%, Sh 1.46, DD −36.2% | +1,078.9% / 1.46 / −36.2% | ✓ |
| #33 costed, engine window | +618.17% | +618.17% | ✓ |
| Generalised runner, 3-group mode, forced Builders vs verbatim harness | max \|Δret\| = 0.00e+00 | < 1e-12 | ✓ |
| **#72 reproduced in 3-group mode** | **+706.9% costed / +1,291.4% price-only, 70 switches** | #72 saved results | ✓ |

Benchmarks recomputed in-run (engine window): SPY +120.3% (Sh 1.32, DD −18.8%); QQQ +159.0% (Sh 1.22, DD −22.8%). Risk-on days: 374 of 1,026 for every run (identical signal).

## Results (engine window 2022-10-03 → 2026-11-04; sub-period columns are costed)

| Variant | Costed total | Sharpe | Max DD | Price-only total | Price-only Sh / DD | G1 | G2 | G3 |
|---|---|---|---|---|---|---|---|---|
| **#73 — 5-group rotation** | **+639.6%** | 1.36 | −32.6% | +1,190.8% | 1.68 / −30.1% | +69.4% | +238.5% | +29.0% |
| #72 — 3-group rotation | +706.9% | 1.37 | −33.6% | +1,291.4% | 1.67 / −30.6% | +87.1% | +289.3% | +10.8% |
| #33 control (Builders only) | +618.2% | 1.22 | −38.0% | +1,078.9% | 1.46 / −36.2% | +107.9% | +338.3% | −21.2% |
| SPY B&H | +120.3% | 1.32 | −18.8% | — | — | +32.2% | +45.6% | +14.4% |
| QQQ B&H | +159.0% | 1.22 | −22.8% | — | — | +51.1% | +52.2% | +12.7% |

The 5-group menu gives back **−67.3pp costed** and **−100.6pp price-only** against #72. The shortfall is already fully visible price-only, so — as in #71 — it is not a cost artifact.

**Days held (of 374 risk-on days):** Builders 173 (46.3%), Memory 87 (23.3%), Software 52 (13.9%), Chips 37 (9.9%), Platforms 25 (6.7%). The two new groups took 77 days (20.6% of risk-on time) that #72 spent in its own groups — mostly out of Chips (75 → 37 days) and Builders (197 → 173). By period: G1 Builders-led (56/98, Software 14); G2 Builders-led (109/201, Software 34, Memory 32); G3 Memory-led (50/75).

**Whipsaw accounting (mandatory):** 93 leadership switches vs #72's 70 (+33%): 2023: 26, 2024: 29, 2025: 25, 2026: 13 (vs 19/15/25/11). Average leadership spell shortened from 5.3 to 4.0 risk-on days. Total cost 0.5565 vs #72's 0.5445 (+2.2%); total turnover Σ|Δ| 742.0 vs 726.0. As in #72, the cost bleed is small — the damage is not friction, it is *which days got spent where*: a fifth of risk-on time sat in the two low-beta mega-cap groups, whose trailing-20d "leadership" was typically a defensive lull in a falling tape rather than momentum, and those days were taken from the high-beta groups where the regime signal's excess return lives.

**Persistence diagnostic:** the trailing-20d leader was still the leader 20 sessions later on 148 of 374 risk-on days = **39.6%**, against a five-way chance level of 20% — above chance, but down from #72's 49.7% (against a 33% three-way chance level). The wider menu crowns leaders that last *less* often in absolute terms, and flips between them a third more frequently.

## Bars (variant must beat #72, not merely #33)

| Bar | Result |
|---|---|
| 1a. Costed total > #72 (+706.9%) | ✗ (+639.6%) |
| 1b. Price-only total > #72 (+1,291.4%) | ✗ (+1,190.8%) |
| 2. Total return > QQQ (+159.0%) and > SPY (+120.3%) | ✓ |
| 3. Beats #72 in ≥2 of 3 sub-periods | ✗ (1/3 — G3 only; G1 −17.7pp and G2 −50.8pp vs #72) |
| 4. Sharpe ≥ SPY (1.32) | ✓ (1.36) |
| 5. Drawdown under the relative rule | ✓ (−32.6%, inside −40%) |
| **Verdict** | **FAIL** |

## Reading

Widening the menu hurt through the exact channel the registration named as the alternative hypothesis: more groups → more chances to crown a noise leader. Switches rose a third, spells shortened, persistence fell, and 77 risk-on days migrated into Platforms/Software — groups that "lead" on trailing strength mainly when everything else is falling, which is precisely when the regime gate is about to switch off anyway. It is #71's dilution finding on the menu axis: #71 diluted the *holdings*, #73 dilutes the *leadership*. The 3-group menu sits at the tested optimum of the directions actually tried (narrower by grade filter, #58, failed; wider holdings, #71, failed; wider menu, #73, failed).

For the record, the 5-group variant is not a bad system in absolute terms — it beats #33, QQQ and SPY, clears the Sharpe guardrail the #33 control itself misses, and draws down least of the three rotation/control variants. It is simply worse than the 3-group menu it had to beat, on both costed and price-only numbers and in two of three sub-periods. Its one win, G3 (+29.0% vs #72's +10.8%), is the most recent sub-period and the smallest sample — the same concentration caveat that attached to #72's own pass, and no basis for adoption against three failed bars.

Multiple-comparison note (per registration): this is the fourth basket-structure test on the same window. The FAIL is not marginal — bars 1a, 1b and 3 fail simultaneously with a price-only gap of −100.6pp — so the multiple-comparison discount does not rescue it; conversely, a marginal pass here would have been weak evidence.

**VERDICT — #73: FAIL. The live rotation universe stays at #72's three groups (Builders/Chips/Memory). Expanding the menu to Platforms and Software is not adopted; no live track, dashboard, or cron was altered by this test.**
