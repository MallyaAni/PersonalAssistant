# Test #97 — Stress-gated risk-off destination: park in the leading defensive basket instead of QQQ on stress days

**STATUS: REGISTERED 2026-12-10 — pre-registration filed before any simulation.**

Registered 2026-12-10, at Ani's direction on the Dec 9, 2026 voice call
(Ani approved running it in parallel with the lookback test #96: "Yeah,
you can do that in parallel" / "Don't have to wait"). One test only, one
question only (Ani's rule, same call: create only useful tests, one test
per question; no variant arms).

## Question

Test #94 widened #72's menu standing and FAILED both arms (+499% /
+498% vs #72's +707% costed). Test #95 tried admitting Energy +
Cybersecurity to the menu only when VIX ≥ 30 and was INFEASIBLE: all 26
in-window VIX ≥ 30 days are risk-off days (the regime gate requires VIX
prior close < 25 to be invested), so the gate could never fire on an
invested day. Ani's war-pattern idea — oil up, out of tech while tech
falls — can therefore ONLY be tested by changing what the system holds
on risk-off stress days. On stress days, does parking in the leading
defensive basket instead of QQQ beat parking in QQQ?

## Design (frozen, as agreed with Ani)

- **Base machinery:** live #72 exactly as in tests #94/#95 — same regime
  gate, same 20-session ruler (leader = highest trailing 20-session
  equal-weight basket return at the prior close, ties → first in order),
  same 3 risk-on baskets (Builders IREN, CRWV, NBIS, APLD, CIFR, WULF,
  CORZ, COHR; Chips NVDA, AMD, AVGO, ARM, TSM, ASML, AMAT, KLAC, LRCX,
  ANET, CRDO; Memory MU, SNDK, WDC, STX), window 2022-10-03 →
  2026-11-04, costs 7.5 bps × Σ|Δ| at each open rebalance. Live #72
  untouched; research-only.
- **ONLY the risk-off destination changes.** Stress = VIX prior close
  ≥ 30, same timing as the regime gate's VIX leg (VIX close as of the
  prior session, `Chassis33.vix_full`, `data/vix_close.csv`). On stress
  days, park in the LEADING DEFENSIVE BASKET instead of QQQ; on all
  other risk-off days, park in QQQ as normal; risk-on days unchanged.
- **Defensive menu (3 baskets), chosen by the same 20-session
  trailing-strength ruler at the prior close:** Energy XOM, CVX, COP,
  EOG, SLB; Cybersecurity PANW, CRWD, FTNT, NET, ZS; Consumer Staples
  KO, PG, WMT, COST. Tie-break order: Energy, Cybersecurity, Staples
  (first wins ties; ties in continuous returns are measure-zero).
  Staples is in because Ani named Coca-Cola / consumer retail as the
  kind of defensive idea to include. No other baskets — no Industrials,
  no Healthcare, no variants.
- **Data:** reuse `test-93-opens-aligned.csv` (54-name panel) and
  `test-94-opens-cyber-aligned.csv` (cyber opens). No new data source.
- **One arm only.** No variants (no energy-only or staples-only parking
  arms — attribution comes from the per-episode breakdown, not extra
  arms).

## Bars (frozen, identical to #94)

The arm passes only if ALL hold: (1a) costed total > #72 (+706.85%)
AND > #33 (+618.17%); (1b) price-only total > #72 (+1,291.37%);
(2) costed total > QQQ (+159.03%) and > SPY (+120.30%); (3) beats #72
in ≥2 of 3 sub-periods (costed); (4) Sharpe ≥ SPY 1.32 (guardrail);
(5) drawdown under the relative rule (within −40%, else excess return
over #72 ≥ 5× excess DD beyond −40%).

## Prior (pre-registered)

NEUTRAL, with an explicit thin-sample warning. Only 26 stress days
carry the effect, so the test is powered for a large effect only; a
small total gap is not a verdict on the idea. The mechanism is
plausible in the direction Ani named (defensives held up while tech
fell in the Apr 2025 tariff shock and the Oct 2022 bear stretch), but
the defensive baskets' own standalone window totals are far below the
#72 groups' (Energy +41.57%, Staples +83.41%, Cyber +217.96% vs
Memory +981.10%), so the parking has to earn its keep in 26 days
against QQQ's own stress-day behaviour — QQQ also fell on those days,
and the gap between "fell less" and "fell more" is the whole test.

## Controls (all must pass before the variant is read)

(a) verbatim harness reproduces #33: +1,017.8% price-only (published
window), +1,078.9% price-only (engine window), +618.17% costed (engine
window); (b) QQQ-always risk-off mode reproduces #72 exactly
(+706.85% costed / +1,291.37% price-only, 70 switches) against #72's
saved results JSON; (c) the AdjOpen construction reproduces
engine_ohlc AdjOpen for NVDA to the cent (max |Δ| < $0.02) over the
window; (d) defensive-basket construction check: each defensive
basket's standalone return series must match the #94 standalone
totals (Energy +41.57%, Cybersecurity +217.96%, Staples +83.41% over
the window); (e) gate-logic unit check: threshold −∞ (stress always
on, risk-off days always defensive) and +∞ (stress never on) must
match the corresponding fixed-destination runs exactly.

## FEASIBILITY CHECK — PASSED (run before any simulation, 2026-12-10)

Method: `test-97-feasibility.py` — stress(d) = VIX close as of the
prior session ≥ 30, via `Chassis33.vix_full`, exactly the regime
gate's timing; risk-on = #72's regime signal on the same day.
Results written to `test-97-feasibility.json`.

| | Days |
|---|---|
| Window days | 1,026 |
| Risk-on days | 374 |
| Stress days (VIX prior close ≥ 30), total | 26 |
| **Stress AND risk-on days** | **0** |
| Stress AND risk-off days | 26 |

By sub-period: G1 11 stress / 0 risk-on; G2 13 / 0; G3 2 / 0.
Identical to #95's count in every cell — no material difference.

Strict consecutive-run episodes (6): Oct 4, 2022 (1 day); Oct 7–20,
2022 (10 days); Aug 6, 2024 (1); Apr 4–17, 2025 (10); Apr 22–23,
2025 (2); Mar 30–31, 2026 (2). Note: #95 listed the Oct 2022 span as
one 11-day episode; strictly, Oct 5–6, 2022 were non-stress days, so
the span is two runs totalling the same 11 days. The system spent all
26 stress days parked in QQQ under live #72.

## Scope

RESEARCH ONLY — live #72 untouched; the #72 May 3, 2027 judgment stays
clean. Nothing was changed: no basket set, gate, grading, dashboard, or
cron change. Runs in parallel with test #96 (lookback sensitivity,
different subagent); this test does not touch #96's files and #96 does
not touch this test's files.
