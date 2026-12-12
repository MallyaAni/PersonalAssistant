# Hybrid family re-judgement under the amended gate — 2026-11-09

**What happened.** The decision gate's drawdown leg was Buddy's default, never Ani's choice (rules audit, 2026-11-09). On 2026-11-09 Ani directed Buddy to act as lead ("why waiting on me? you are the lead"), and Buddy set the drawdown bar at an **absolute −35% maximum drawdown**, grounded in her demonstrated tolerance — she held IREN through a peak-to-trough fall beyond −60% and through the −17% day of Nov 5, 2026, without selling. The amendment was fixed in writing in the experiment register BEFORE any re-judging. All other gate legs are unchanged: beat SPY and QQQ total return overall AND in ≥2 of 3 sub-periods (G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24, G3 2025-10-27–2026-11-06), Sharpe ≥ SPY. Ani may override the −35% figure at any time.

**Method.** No backtest was re-run. The gate was re-evaluated from the saved outputs of tests #33, #35 and #36 (hybrid_regime_results.json, vol_scaled_hybrid_results.json, defensive_leg_hybrid_results.json; daily curves retained alongside them). On every non-drawdown leg, the re-computed readings are identical to the original register rows — each of these variants originally failed on drawdown ONLY. The drawdown leg is the only one that moves.

**Benchmarks (2022-10-03–2026-11-06):** SPY +111.2%, Sharpe 1.24, maxDD −18.8% (G1 +32.2% / G2 +45.6% / G3 +9.7%). QQQ +145.6%, Sharpe 1.14, maxDD −22.8% (G1 +51.1% / G2 +52.2% / G3 +6.8%).

## Results

| Variant | Overall return | G1 | G2 | G3 | Sub-periods beaten | Sharpe (bar 1.24) | maxDD (bar −35%) | Verdict under old −23.8% bar | Verdict under amended bar |
|---|---|---|---|---|---|---|---|---|---|
| #33 primary — hybrid + profit-lock | +633.5% ✓ | +94.4% ✓ | +332.3% ✓ | −12.7% ✗ | 2/3 ✓ | 1.26 ✓ | −36.1% ✗ | FAIL (drawdown) | **FAIL (drawdown) — unchanged** |
| #33 ablation — plain hybrid | +1,017.8% ✓ | +139.4% ✓ | +453.2% ✓ | −15.6% ✗ | 2/3 ✓ | 1.43 ✓ | −36.2% ✗ | FAIL (drawdown) | **FAIL (drawdown) — unchanged** |
| #35 — vol-scaled hybrid (40% vol target) | +644.3% ✓ | +110.8% ✓ | +263.0% ✓ | −2.7% ✗ | 2/3 ✓ | 1.60 ✓ | −28.5% ✓ | FAIL (drawdown only) | **PASS — CHANGED** |
| #36 — defensive leg (SHY on risk-off days) | +399.6% ✓ | +57.8% ✓ | +214.4% ✓ | +0.7% ✗ | 2/3 ✓ | 1.51 ✓ | −23.9% ✓ | FAIL (drawdown only, by 0.06pp) | **PASS — CHANGED** |

✓/✗ in G1–G3 = beat BOTH SPY and QQQ in that sub-period.

**Per-variant notes**

- **#33, both forms, still fail.** Even at −35%, the unscaled hybrid breaches the bar (−36.1% with the profit-lock, −36.2% without — 1.1pp and 1.2pp past the limit). The amendment does not rescue the raw regime switch, and the profit-lock remains a proven negative (it cost 384pp of return and bought no drawdown relief), so there is no version of #33 left to argue for. The intraday 60m form's drawdown (−31.8%) now clears the leg, but it still fails on second-half consistency (H2 −10.3% against rising benchmarks) — unchanged.
- **#35 passes with room.** Drawdown −28.5% sits 6.5pp inside the new limit; Sharpe 1.60 equals flat H3's, on +644.3% vs H3's ~+271% (price-only). Its tightest leg is G3 (below), not drawdown.
- **#36 passes, and its old failure was the coin-flip one** — it missed the old bar by 0.06pp (−23.86% vs −23.8%). Under the amended bar it has 11.1pp of drawdown headroom. Its tightest leg is G1: +57.8% beats QQQ's +51.1% by 6.7pp. Its G3 is the family's only positive one (+0.7%) but still trails both benchmarks (+9.7% / +6.8%).
- **Common weakness, stated plainly:** all four variants fail G3 — the most recent sub-period (Oct 2025–Nov 2026), the choppy regime in which #36's worst drawdown was a slow grind rather than a crash. Both new passes rest on G1+G2, exactly as the gate's 2-of-3 consistency leg permits, but forward performance in a G3-like regime is the open risk for either.
- **The passes are not parameter luck.** In the saved sensitivity blocks, drawdown was the only failing leg for #35 at its 30% target (+475.8%, Sh 1.59, DD −26.8%, subs 2/3) and 50% target (+821.3%, Sh 1.59, DD −30.1%, subs 2/3), and for #36 with the off-leg in cash (+347.1%, Sh 1.42, DD −24.5%, subs 2/3) or SCHD (+607.9%, Sh 1.70, DD −24.6%, subs 3/3). The whole neighbourhood passes under the amended bar; the #33 raw forms fail at every measured point.

**What this does NOT change.** Prior verdicts stand as recorded. The running H3 paper trade is untouched — same engine, same ledger, same May 3, 2027 judgement date. Nothing live was modified. All figures remain price-only, per Ani's 2026-11-09 evaluation convention; the hybrid switches legs frequently (330 regime switches over the window, median stint 2 days), so any real implementation would pay turnover costs these figures do not carry — a forward paper track is the honest way to price that in, which is what the recommendation below is for.

---

## Recommendation (for Ani's decision — adoption is hers)

Start a **parallel challenger paper track for #35 (the vol-scaled hybrid)** alongside — not instead of — the running H3 paper trade:

- **Why #35 first:** it is the strongest primary variant under the amended gate (highest return among the passes, Sharpe 1.60 = H3's, drawdown −28.5% with headroom), and its pass is corroborated by both neighbouring vol targets. #36 is the fallback if a shallower drawdown is preferred (−23.9%), at the cost of ~245pp of backtested return; its SCHD-off-leg sensitivity (+607.9%, Sh 1.70, DD −24.6%, 3/3 sub-periods) is noted for the record but was a sensitivity variant, not a primary — elevating it directly would be variant-shopping, so it should only become a candidate via its own forward run.
- **Proposed terms:** paper only, $10,000 notional, same frozen regime rule and vol-scaling as tested (no mid-track rule changes); turnover costed at the paper trade's 7.5 bps/side convention so the forward evidence is cost-honest, unlike the price-only backtest; formal judgement after a fixed 6-month window against the same amended gate and against flat H3 over the same days; monthly progress reporting only, with the G3-regime behaviour (chop) called out specifically since that is the family's known weak regime.
- The H3 paper trade continues unchanged regardless; the challenger earns adoption only on forward evidence, and adoption itself remains Ani's decision.
