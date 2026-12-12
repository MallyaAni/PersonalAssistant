# Test #95 — Stress-gated rotation: extra baskets admitted only when stress fires

**STATUS: INFEASIBLE AS SPECIFIED — feasibility check failed before any simulation. No simulation was run. No results files exist. No live change.**

Registered 2026-12-10, at Ani's direction on the Dec 9, 2026 voice call.
One test only, one question only (Ani's rule, same call: create only useful
tests, one test per question; no variant arms, no energy-only or cyber-only
splits).

## Question

Test #94 widened #72's menu to 6/8 groups standing and FAILED both arms
(+499% / +498% vs #72's +707% costed). Ani's point: #94 never isolated
war/stress episodes, where oil tends to rise and being out of tech helps.
The system should learn that pattern from market observables, not from war
dates. Does admitting Energy + Cybersecurity to the menu ONLY when a stress
signal fires rescue the widening — i.e., does timing fix the #94 dilution?

## Design (frozen, as agreed with Ani)

- **Base machinery:** live #72 exactly as in test #94 — same regime gate,
  20-session ruler (leader = highest trailing 20-session equal-weight
  basket return at the prior close, ties → Builders), QQQ risk-off, window
  2022-10-03 → 2026-11-04, costs 7.5 bps × Σ|Δ| at each open rebalance.
  Live #72 untouched; research-only.
- **Stress signal:** VIX prior close ≥ 30 (the system's own drawdown-brake
  level). Point-in-time only, observable at the close, same timing as the
  regime gate's VIX leg (VIX close as of the prior session). NO war dates,
  no event calendar, no other hindsight input.
- **Gate:** on days the signal is ON, the rotation menu is 5 groups —
  Builders, Chips, Memory + Energy + Cybersecurity. On days it is OFF, the
  menu is the live 3 groups. Risk-off destination stays QQQ (the "QQQ is
  tech" question is a separate future test, NOT this one).
- **Baskets (reuse #94 memberships):** Builders IREN, CRWV, NBIS, APLD,
  CIFR, WULF, CORZ, COHR; Chips NVDA, AMD, AVGO, ARM, TSM, ASML, AMAT,
  KLAC, LRCX, ANET, CRDO; Memory MU, SNDK, WDC, STX; Energy XOM, CVX, COP,
  EOG, SLB; Cybersecurity PANW, CRWD, FTNT, NET, ZS.
- **Data:** reuse `test-93-opens-aligned.csv` (54-name panel) and
  `test-94-opens-cyber-aligned.csv` (cyber opens). VIX closes from
  `data/vix_close.csv`, the same file #72's regime gate already uses — no
  new data source.
- **One arm only.** No energy-only or cyber-only splits.

## Bars (frozen, identical to #94)

The gated arm passes only if ALL hold: (1a) costed total > #72 (+706.85%)
AND > #33 (+618.17%); (1b) price-only total > #72 (+1,291.37%);
(2) costed total > QQQ (+159.03%) and > SPY (+120.30%); (3) beats #72 in
≥2 of 3 sub-periods (costed); (4) Sharpe ≥ SPY 1.32 (guardrail);
(5) drawdown under the relative rule (within −40%, else excess return over
#72 ≥ 5× excess DD beyond −40%).

## Prior (pre-registered)

AGAINST the variant. Menu-widening failed three times on this window (#71,
#73, #94); only timing could rescue it. The prior is that the gate fires
too rarely and too late to overcome the dilution — the stress days are, by
construction, mostly days the regime gate already parks in QQQ.

## Controls (planned, never reached)

(a) verbatim harness reproduces #33; (b) 3-group mode reproduces #72
exactly (+706.85% costed / +1,291.37% price-only, 70 switches); (c) AdjOpen
data control as in #94 (NVDA to the cent, bar < $0.02); (d) gate-logic unit
check: threshold −inf (always on) and +inf (always off) must match the
corresponding fixed-menu runs exactly.

## FEASIBILITY CHECK — FAILED (run before any simulation, 2026-12-10)

Method: for each day d in the window (cal[1:], 1,026 days), stress = VIX
close as of the prior session ≥ 30, using `data/vix_close.csv` via the
chassis (`Chassis33.vix_full`), exactly the regime gate's timing.
Risk-on = #72's regime signal on the same day.

| | Days |
|---|---|
| Window days | 1,026 |
| Risk-on days | 374 |
| Stress days (VIX prior close ≥ 30), total | 26 |
| **Stress AND risk-on days** | **0** |
| Stress AND risk-off days | 26 |

By sub-period: G1 11 stress / 0 risk-on; G2 13 / 0; G3 2 / 0.

**Why: a mechanical collision, not a data gap.** #72's regime gate
requires VIX prior close < 25.0 (`v1 < 25.0` in
`final-engine-backtest-2026-11-12.py`, `build_signal`) for a risk-on day.
Any stress threshold ≥ 25 can therefore NEVER coincide with a risk-on day.
Prior VIX on risk-on days maxes at 24.84 (mean 16.07, p95 20.69). Threshold
sensitivity on risk-on days: ≥20 → 32 days; ≥22 → 13; ≥24 → 5; ≥25 → 0.
A threshold low enough to fire on risk-on days (≤ ~20) is not a stress
level — it is the 95th percentile of ordinary risk-on days — and yields
only 32 days, none in G3.

The 6 stress episodes in-window: Oct 4–20, 2022 (11 days), Aug 6, 2024
(1), Apr 4–17, 2025 (10), Apr 22–23, 2025 (2), Mar 30–31, 2026 (2). The
system spent ALL 26 of them parked in QQQ — the risk-off destination.

**Consequence.** The gated arm as specified is byte-identical to #72: the
gate can never admit the extra baskets on a day the system is invested.
Running it would produce a meaningless PASS-by-identity (it would
"reproduce #72" and clear no bar by merit). Per the registration's stop
rule (under ~20 risk-on stress days), the test was STOPPED here. No runner
was built, no simulation was run, no verdict was read, no results files
were written.

## Repair options — for Ani's decision, NOT adopted

1. **Stress-gated risk-off destination (the real form of Ani's idea).**
   On stress days the system is parked in QQQ — which IS tech. Admitting
   the defensive baskets as the risk-off destination instead of QQQ (hold
   the leading defensive basket while stress is on, QQQ otherwise) is the
   only design that can touch the 26 stress days at all. This is the
   deferred "QQQ is tech" question; it needs its own registration, one
   test, and its own bars. It changes the risk-off leg, not the menu.
2. **Lower the threshold to ~20.** Rejected as a repair: 20 is not stress
   (p95 of risk-on prior VIX), it yields 32 thin days with none in G3, and
   it changes the question from "war/stress" to "mildly elevated vol".
3. **Stress override of the regime gate.** On stress days, go risk-on into
   the defensive baskets even though the gate says risk-off. A different
   system (gate override, not menu gate); needs its own registration.

## Scope

RESEARCH ONLY — live #72 untouched; the #72 May 3, 2027 judgment stays
clean. Nothing was changed: no basket set, gate, grading, dashboard, or
cron change. The feasibility scripts were run from the Python REPL only;
no test-95 runner or results file exists.
