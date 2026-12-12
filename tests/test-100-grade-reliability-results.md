# Test #100 — Grade reliability audit + candidate fix backtest: RESULTS

Registered 2026-12-10. Pre-registration: `files/test-100-grade-reliability-registration.md`.
Scripts: `files/test-100-grade-reliability-audit.py` (Part 1),
`files/test-100-grade-reliability-audit-part2.py` (Part 2),
`files/test-100-grade-fix/candidate_grades.py` + `files/test-100-grade-fix/backtest.py` (Part 3).
Data: `files/test-100-grade-reliability-results.json`.
RESEARCH ONLY — nothing live changed. Adoption is Ani's decision.

## Verdicts

**Reliability audit: FAIL.** The grade does not clear its pre-stated bar at 20
sessions: A/A+ minus C market-adjusted spread +1.26pp with Newey–West t = 1.30
(p ≈ 0.19, needs t ≈ 2); win rate 57.2% (bar > 55%, passes); spread positive in
only 1 of 3 sub-periods (bar ≥ 2). The grade has a real but weak and
unstable signal at its own horizon.

**Candidate fix: DOES NOT EARN A PROPOSAL.** Removing the technical analyst
improves the paired portfolio total by +52pp at 10 bps and cuts turnover ~27%,
consistently across split halves and in 2 of 3 sub-periods — but the paired
spread is not significant (NW t = 0.55, p = 0.58, bootstrap CI includes 0)
and the 20-session bucket spread does not improve (+1.24pp vs +1.32pp
current). It clears 2 of the 4 pre-registered legs. **Recommendation: KEEP the
live rule; do not adopt.**

## Part 1 — Forward audit (published daily grades, 1,051 sessions, 54 names)

Forward market-adjusted returns (name minus QQQ over the same window):

| Horizon | A/A+ | C | Spread (pooled) | Per-date t | Win rate |
|---|---|---|---|---|---|
| 5d | +0.72% | +0.44% | +0.27pp | +1.08 | 51.3% |
| 10d | +1.49% | +0.88% | +0.60pp | +1.32 | 55.3% |
| 20d | +3.14% | +1.88% | +1.26pp | +1.30 | 57.2% |

Bucket means at 20d (market-adj): **A+ +4.83%, A +2.38%, B +1.18%, C +1.88%**.
The B bucket underperforms C at EVERY horizon (5d +0.32% vs +0.44%; 10d +0.58%
vs +0.88%; 20d +1.18% vs +1.88%) — the letter thresholds mis-order the middle
of the distribution.

Sub-periods, 20d spread: P1 (2022-10–2023) **−1.13pp**, P2 (2024) **−1.16pp**,
P3 (2025–2026-12-09) **+3.94pp** (t = 2.19). The grade's edge exists only in
the recent regime; in 2022–24 the A names UNDERPERFORMED the C names.

Conviction (continuous) vs letter: conviction IC at 20d is significant
(pooled Spearman 0.051, mean per-date 0.062, NW t = 2.98); top-quartile minus
bottom-quartile spread +0.97pp (t = 1.10). The continuous conviction carries
real signal; the letter buckets dilute it.

## Part 2 — Per-analyst, regime, groups

**Per-analyst, 20d market-adj forward by stance (+1 / 0 / −1) and IC:**

| Analyst | +1 | 0 | −1 | IC (pooled) | IC per-date t | FM coef (t) |
|---|---|---|---|---|---|---|
| Fundamental | +2.07% | +2.29% | +1.09% | +0.010 | +0.50 | +0.0073 (+1.66) |
| Technical | +1.44% | +2.12% | +2.26% | −0.003 | +0.01 | −0.0078 (−1.82) |
| Value | +3.97% | +1.22% | +3.29% | +0.065 | +2.48 | +0.0054 (+0.79) |
| Rotation | +0.29% | +2.09% | +1.41% | +0.023 | +0.56 | +0.0064 (+1.45) |
| Sentiment | +2.65% | +2.18% | +0.87% | +0.038 | +2.01 | +0.0100 (+2.83) |

Weakest component: **the technical analyst — the only one whose stance is
anti-predictive.** Its +1 names do worst and its −1 names do best (inverted
ordering); its conviction IC is ~0; its Fama–MacBeth coefficient is −0.0078
(t −1.82) on stances alone and **−0.0121 (t −2.64) controlling for total
conviction**. Sentiment is the best-behaved analyst (clean monotone stance
ordering, +1/−1 spread t = +2.52); value has the best conviction IC (+0.065,
t +2.48) but a U-shaped stance (+1 and −1 both beat 0). With conviction in the
FM regression, total conviction is +0.0084 (t +3.26) — the continuous score
is the reliable object, not any single stance.

**Regime (brake on/off at the signal date; brake-on = 91/1,051 days).**
20d A−C spread: brake-on **+5.32pp (t +2.55)** vs brake-off +1.06pp (t +0.99).
10d: brake-on +3.71pp (t +3.35) vs brake-off +0.40pp (t +0.77). The grade's
edge concentrates in stress/risk-off days and is ~absent otherwise.

**Groups, 20d A−C spread (published letters):** Memory **+7.32pp** (top +9.17%
vs bottom +1.85%), Chips −0.22pp, Other −0.31pp, Builders **−5.19pp** (top
+1.98% vs bottom +7.17%), Neoclouds **−7.58pp** (top −0.33% vs bottom +7.25%).
The grade works in Memory and is ANTI-predictive in Builders/neoclouds, where
beaten-down C names rebound (+7.2% forward) and A names stall. The overall
+1.26pp spread is a strong Memory signal averaged against a growth anti-signal.

## Part 3 — Candidate fix and paired backtest

**Fix (one change only): remove the technical analyst from the grade.**
Implemented in `files/test-100-grade-fix/candidate_grades.py`: technical stance
neutralised (0), conviction zeroed, weight 0.0, technical leaves the veto set;
soft veto over (fundamental, sentiment, value); every other weight, threshold,
and rule byte-identical to live (value 3, rotation 0.5). The
`both_bullish` A-path closes as a consequence (it requires technical bullish).
Vote scale unchanged (weights renormalise; all-bullish vote still 4.5).
Candidate changes 11,913/56,754 grade cells (21.0%); A/A+ cells 8,337 vs 9,166
current — a more selective pool.

**Harness validation:** hard-veto control reproduces #93 exactly: +383.99% at
10 bps vs #93's +384.0% (diff −0.01pp).

**Paired simulation totals (costed, 2022-10-03 → 2026-12-09):**

| Arm | 0 bps | 5 bps | 10 bps | 25 bps | Sharpe (10bps) | MaxDD |
|---|---|---|---|---|---|---|
| HARD (control) | +458.0% | +419.7% | +384.0% | +291.0% | 1.150 | −57.5% |
| CUR (live, soft veto) | +535.3% | +498.2% | +463.3% | +370.3% | 1.274 | −52.7% |
| CAND (no technical) | +572.1% | +543.1% | +515.4% | +439.2% | 1.334 | −50.9% |
| DIAG (technical inverted) | +683.7% | +630.1% | +580.1% | +449.8% | 1.440 | −47.1% |

Benchmarks: QQQ +144.7% (Sharpe 1.092), SPY +108.2% (1.177). Close-t+1
execution preserves the ordering (CUR +420.7%, CAND +497.3%, DIAG +560.5%).

**Paired spreads at 10 bps:**
- CAND − CUR: **+52.09pp total, +2.07%/yr, NW t = +0.55, p = 0.58,
  bootstrap 95% CI includes 0**; split-sample same sign (+1.89%/yr 2022–24,
  +2.27%/yr 2025–26). Sub-periods: loses P1 (+40.86% vs +43.71%), wins P2
  (+39.45% vs +33.95%) and P3 (+214.89% vs +194.41%) — 2 of 3.
- DIAG − CUR: +116.82pp, +3.89%/yr, t = +0.52, p = 0.60; split-sample signs
  OPPOSITE (+10.27%/yr vs −3.51%/yr) — the inversion's edge lives entirely in
  2022–24 and reverses recently. Diagnostic only; it confirms the negative
  technical coefficient is regime-dependent, not a stable backwards signal.
- CAND − HARD: +5.12%/yr, t = +0.98.

**Bucket spreads, candidate vs current (20d):** CAND pooled +1.24pp (per-date
t +1.52) vs CUR +1.32pp (t +1.24); DIAG +1.35pp (t +1.97). The candidate does
not improve the bucket spread.

**Turnover:** CAND trades 1,976 vs CUR 3,643; rebalances 229 vs 378;
turnover 21.14/yr vs 28.85/yr. Most of the candidate's +52pp comes from lower
churn (its edge widens with costs: +36.8pp at 0 bps → +68.9pp at 25 bps), not
from a better signal.

**Groups, candidate vs current (20d spread):** Builders −5.38pp (CUR −4.50pp),
Neoclouds −7.27pp (CUR −7.44pp), Chips +0.03pp, Memory +7.11pp. **The fix does
NOT repair the Builders/neoclouds anti-signal** — it survives the technical
analyst's removal, so that problem is broader than one analyst (mean-reversion
in beaten-down high-beta names dominates the other analysts there too).

**Candidate bar (pre-registered):** (a) total beats current by ≥ 10pp: +52.09pp
✓; (b) paired spread NW t ≥ 2: t = 0.55 ✗; (c) beats current in ≥ 2 of 3
sub-periods: 2 of 3 ✓; (d) 20d bucket spread improves and p < 0.05: pooled
worse, t = 1.52 (p ≈ 0.13) ✗. **2 of 4 legs — no proposal.**

## Data-integrity findings (found during the run, before results were read)

1. **The daily-grade archive was restated wholesale.** `grade_actions_daily.json`
   was rebuilt Dec 10, 00:14 with the current soft-veto code: archive SNDK Dec 8
   now reads A, not the published B. The as-published hard-veto history no
   longer exists in that file — contrary to the assumption that only the Dec 9
   row was restated (that held for `grades.json` only). Part 1's letters are
   therefore soft-veto letters; the verdicts above are on that basis.
2. **Panel vintage drift.** Even the soft-veto recomputation mismatches the
   archive in 1,811/56,754 cells (3.19%), spread across all years with symmetric
   letter transitions — the panel is not byte-reproducible across rebuilds.
   The pre-registered archive-fidelity gate was amended accordingly (see
   registration); the replacement production-consistency gate passes exactly
   (recomputed soft veto == production C5-V3, 0 mismatches), and the paired
   backtest is unaffected (both arms from the same panel build).

## What the grade should and should not be used for

- **Use it for:** 10–20 session relative ranking, primarily in Memory-type names
  and on brake-on (stress) days, where the spread is large (+5 to +7pp) and
  significant. Prefer the **raw conviction** over the letter for ranking within
  A (conviction IC t ≈ 3.0 at 20d; FM t = 3.26) — the letter is a lossy bucket
  that additionally mis-orders B vs C.
- **Do not use it for:** single-day moves (Dec 10 — IREN flat while CRWV −2.7%
  and SNDK −4.8% — is exactly what a 1-day horizon looks like: noise + beta,
  and the grade has no 1-day signal); Builders/neoclouds names, where it is
  anti-predictive; the B bucket as "better than C"; or any entry without price
  confirmation at a close (unchanged rule).
- **The deeper conclusion:** the reliability problem is bigger than one analyst.
  Removing the worst analyst helps the portfolio mostly through lower turnover,
  not a better signal, and the Builders/neoclouds anti-signal survives it. The
  signal itself is regime-dependent (works in 2025–26 and on stress days,
  fails/anti-works in 2022–24). A real fix would need to address the
  regime/group dependence — a bigger redesign, not a one-analyst tweak — and
  would need its own registration.
