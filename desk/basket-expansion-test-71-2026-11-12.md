# Test #71 — #33 basket expansion (2026-11-12)

**Question (Ani's direction, voice 2026-11-12: "Can you expand the eight to cover a lot more?"):** does widening the #33 risk-on basket beyond the 8 pure-play builders improve the system? Everything else frozen exactly as #33: same regime rules (QQQ adjusted open gap ≥ 0.00%; VIX prior close < 25.0 with 1-day change ≤ +10%; QQQ prior close above its 21 EMA), risk-off = 100% QQQ, equal weight within the basket, window 2022-10-03 → 2026-11-04, costs 7.5 bps × Σ|Δ| at each open rebalance (#58 segment accounting: overnight segment at prior weights, cost, then intraday at new weights). Registration: experiment-register.md, section #71.

**Machinery:** final-engine-backtest-2026-11-12.py imported; its Chassis33 used verbatim for the controls. Variants run on a generalised copy of #58's `run_weights`; before any variant figure was read, the generalised runner was proven byte-identical to the verbatim harness on the control basket (max |Δdaily return| = 0.00e+00). Prices: data/hybrid_ohlc (QQQ/SPY/control 8) and final-engine-audit/engine_ohlc (other 24 panel names), same AdjOpen convention. Listed-history convention inherited from #58: applied weights renormalise over names with a valid bar that session, so not-yet-listed names (e.g. CRWV, ARM, SNDK) enter when their bars exist. Script: basket-expansion-test-71-2026-11-12.py; results: basket-expansion-test-71-2026-11-12-results.json.

## Baskets

- **CTRL (8):** IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR.
- **X32 (32) — the full Desk-overlap panel:** AAPL, AMAT, AMD, ANET, APLD, ARM, ASML, AVGO, CDNS, CIFR, COHR, CORZ, CRDO, CRWV, ETN, GOOGL, IREN, KLAC, LRCX, META, MSFT, MU, NBIS, NVDA, ORCL, PLTR, SNDK, SNPS, STX, TSM, WDC, WULF.
- **X16 (16) = CTRL + 8 nearest-theme names, chosen by theme only, fixed before running:** NVDA, AMD (accelerators), MU (HBM/memory), ANET, AVGO, CRDO (AI-datacentre networking/interconnect), ETN (datacentre power), TSM (foundry) — the direct physical inputs to AI data-centre buildout, nearest to the neocloud/builder theme of the control eight.

## Control (mandatory — reproduced before any variant was read)

| Control | Got | Pinned reference | Status |
|---|---|---|---|
| Price-only, published window (→2026-11-06) | **+1,017.8%**, Sh 1.43, DD −36.2% | +1,017.8% / 1.43 / −36.2% | ✓ |
| Price-only, engine window (→2026-11-04) | **+1,078.9%**, Sh 1.46, DD −36.2% | +1,078.9% / 1.46 / −36.2% (#58 in-run) | ✓ |
| Costed, engine window | **+618.17%**, Sh 1.22, DD −38.0% | +618.17% (C2) | ✓ |

Benchmarks recomputed in-run (engine window): SPY +120.3% (Sh 1.32, DD −18.8%); QQQ +159.0% (Sh 1.22, DD −22.8%). Risk-on days: 374 of 1,026 for every variant (identical signal).

## Results (engine window 2022-10-03 → 2026-11-04)

| Variant | Costed total | Sharpe | Max DD | Price-only total | G1 | G2 | G3 | Avg breadth (risk-on) |
|---|---|---|---|---|---|---|---|---|
| **CTRL 8** | **+618.2%** | 1.22 | −38.0% | +1,078.9% | +107.9% | +338.3% | −21.2% | 6.63 / 8 |
| **X16** | +299.5% | 1.18 | −35.2% | +555.7% | +66.3% | +164.9% | −9.3% | 14.63 / 16 |
| **X32** | +199.8% | 1.11 | −28.5% | +392.0% | +50.4% | +100.4% | −0.6% | 29.87 / 32 |
| SPY B&H | +120.3% | 1.32 | −18.8% | — | +32.2% | +45.6% | +14.4% | — |
| QQQ B&H | +159.0% | 1.22 | −22.8% | — | +51.1% | +52.2% | +12.7% | — |

(Sub-period columns are costed for the variants/control.) Total cost drag is 0.4951 of equity-turnover units for all three baskets — turnover is dominated by regime switches, not breadth.

**Attribution (arithmetic, segments summed, costs excluded):** no bad apple. In X16 every one of the 16 names contributed positively; the smallest was NVDA (+0.024). In X32 the worst was ASML (−0.004, effectively zero). The largest contributor in both is IREN (+0.215 in X16, +0.105 in X32 — its weight, and its contribution, dilute as breadth grows). The return loss from expansion is broad dilution toward index-like exposure, exactly the open question the registration named.

## Bars (costed; a variant is a replacement candidate only if ALL hold)

| Bar | X16 | X32 |
|---|---|---|
| 1. Total return > #33 control (+618.2%) | ✗ (+299.5%) | ✗ (+199.8%) |
| 2. Total return > QQQ (+159.0%) and > SPY (+120.3%) | ✓ | ✓ |
| 3. Beats SPY and QQQ in ≥2 of 3 sub-periods | ✓ (2/3) | ✗ (1/3 — G1 lost to QQQ by 0.7pp, G3 lost) |
| 4. Sharpe ≥ SPY (1.32) | ✗ (1.18) | ✗ (1.11) |
| 5. Drawdown under the relative rule | ✓ (−35.2%, inside −40%) | ✓ (−28.5%, inside −40%) |
| **Verdict** | **FAIL** | **FAIL** |

## Reading

Expansion does buy drawdown relief — X16 −35.2% and X32 −28.5% vs the control's −38.0% — but at a steep exchange rate: X16 gives up 318.7pp of return for 2.8pp of drawdown; X32 gives up 418.4pp for 9.5pp. The dilution is already fully visible price-only (+1,078.9% → +555.7% → +392.0%), so it is not a cost artifact: the 8 pure-play builders are where the regime signal's excess return lives, and each ring of nearer-to-index names pulls the basket toward the benchmark it is supposed to beat. This is the mirror image of #58 — narrowing by grade filter destroyed the basket through lost breadth; widening destroys it through lost concentration. The 8-name basket sits at the tested optimum of the two directions actually tried.

One honesty footnote: judged by bar 4 alone, the costed control's own Sharpe (1.22) also sits below SPY's (1.32) — the guardrail binds on total-return-first systems under Ani's evaluation hierarchy, where Sharpe is a guardrail, never the headline. The variants' decisive failures are bars 1 (both, by 319–418pp) and 3 (X32), not the guardrail.

**VERDICT — #71: FAIL for both variants. Neither X16 nor X32 is a replacement candidate. #33's 8-name basket stands unchanged; the live paper track was not altered.**
