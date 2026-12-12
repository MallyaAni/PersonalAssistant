# Test #101 — Grade repair: conviction-ranked, group-valid, technical-free selection: RESULTS

Registered 2026-12-10, at Ani's direction ("yes it needs immediate repair")
after test #100's verdict. Pre-registration:
`files/test-101-grade-repair-registration.md`. Diagnostics:
`files/test-101-grade-repair/diagnose.py` (+ `diagnose.json`).
Fix + backtest: `files/test-101-grade-repair/candidate_grades.py` +
`files/test-101-grade-repair/backtest.py`.
Data: `files/test-101-grade-repair-results.json`.
RESEARCH ONLY — nothing live changed. Adoption is Ani's decision.

## Verdict

**DO NOT ADOPT. The candidate does NOT earn a proposal. Keep the live rule.**

4 of the 6 pre-registered legs pass. The repair is a large improvement on
every total and on the signal itself — +134.86pp vs live at 10 bps, Sharpe
1.552 vs 1.274, MaxDD −40.7% vs −52.7%, and the repaired signal is
significant where the live one is not (20d conviction-quartile spread
+2.40%, t = +2.65, p = 0.008, positive in both brake regimes). But the leg
that decides a proposal — the paired portfolio spread — is not significant
(NW t = +0.61, p = 0.54, bootstrap CI includes 0), and the static pool
quality does not improve (+3.00% vs +3.03% forward 20d). Same failure mode
as #100's candidate, at a larger total. The bar was frozen before the run
and is not softened after it.

## The repair (candidate only)

Top-10 eligible names by candidate (technical-removed) conviction at close t,
conviction > 0 required; Builders (IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ,
COHR) excluded from the pool — eligible = Memory, Chips, Other, 43 names; no
letter enters the selection path; no regime activation gate (the diagnostics
showed a brake-on-only gate would discard P3's +3.81% brake-off edge, and
that candidate conviction is the regime-robust component); the sim's brake
is unchanged. Full design rationale in the registration.

## Harness validation

- Gates: `stance_check` + `ctrl_match` pass; production-consistency
  (live recomputed vs C5-V3) 0 mismatches.
- HARD control reproduces #93 exactly: **+383.99% at 10 bps vs +384.0%**
  (diff −0.01pp).
- CUR reproduces #100 exactly (+463.29% vs +463.3%); DIAG (technical
  removed, letter pool) reproduces #100's CAND exactly (+515.38% vs
  +515.4%). The pool-matrix refactor changed nothing for the letter arms.

## Paired simulation totals (costed, 2022-10-03 → 2026-12-09)

| Arm | 0 bps | 5 bps | 10 bps | 25 bps | Sharpe (10bps) | MaxDD | Turnover/yr |
|---|---|---|---|---|---|---|---|
| HARD (control) | +458.0% | +419.7% | +384.0% | +291.0% | 1.150 | −57.5% | 34.13 |
| CUR (live) | +535.3% | +498.2% | +463.3% | +370.3% | 1.274 | −52.7% | 28.85 |
| DIAG (tech-only) | +572.1% | +543.1% | +515.4% | +439.2% | 1.334 | −50.9% | 21.14 |
| CAND (repair) | +684.1% | +639.9% | **+598.2%** | +486.6% | **1.552** | **−40.7%** | 27.84 |

Benchmarks: QQQ +144.7% (Sharpe 1.092), SPY +108.2% (1.177). Close-t+1
execution preserves the ordering (CUR +420.7%, CAND +526.3%, DIAG +497.3%).

**Paired spreads at 10 bps:**
- CAND − CUR: **+134.86pp total, +3.49%/yr, NW t = +0.61, p = 0.54,
  bootstrap 95% CI [−0.0003, +0.0006] includes 0**; split-sample same sign
  (+4.19%/yr 2022–24 vs +2.68%/yr 2025–26).
- CAND − DIAG: +82.77pp, +1.42%/yr, t = +0.29 — the new selection/group
  elements add +83pp over technical-removal alone, also not significant.
- CAND − HARD: +6.54%/yr, t = +1.02; split-sample lopsided (+0.79%/yr vs
  +13.22%/yr) — most of the edge vs hard veto is recent.
- DIAG − CUR reproduces #100 (+52.09pp, t = +0.55).

**Sub-periods (costed, 10 bps):**

| Arm | P1 2022–23 | P2 2024 | P3 2025–26 |
|---|---|---|---|
| CUR | +43.71% | +33.95% | +194.41% |
| DIAG | +40.86% | +39.45% | +214.89% |
| CAND | **+61.52%** | +30.81% | **+232.40%** |

CAND wins P1 and P3, loses P2 (−3.14pp) — 2 of 3. Notably CAND wins P1,
the sub-period where the live grade's spread was negative: the repair works
in 2022–23, where the live rule failed.

## Signal quality (leg d) and regime (leg e)

20d conviction top-quartile minus bottom-quartile market-adj spread:

| Signal | Pooled | Per-date | NW t | p | Brake-on | Brake-off |
|---|---|---|---|---|---|---|
| CUR conviction, full universe | +0.93% | +0.84% | +0.97 | 0.331 | +3.68% | +0.71% |
| CAND conviction, eligible universe | **+2.40%** | **+2.40%** | **+2.65** | **0.008** | **+3.57%** | **+2.31%** |

CUR's 20d A−C bucket spread in the same backtest: +1.32% (t +1.24).
CAND's quartile spread (+2.40%) exceeds it and is significant (p = 0.008).
Both regimes positive for CAND (+3.57% / +2.31%) vs CUR's brake-off
+0.71% (t +0.68) — the repaired signal works on calm days, where the live
letter does not. Legs (d) and (e) PASS. For reference, the repaired
letters' own bucket spread is +1.24pp (t +1.52), no better than CUR's —
the improvement lives in the conviction rank, not the letters.

## Pool quality (leg f) — FAILS by a dead heat

20d forward market-adj mean return of the pool's held names: CAND +3.00%
vs CUR +3.03% over 1,031 dates. The bar requires CAND to exceed CUR; it
does not, by 0.03pp. DIAG's pool is +3.33% — the letter pool of the
technical-removed grade holds better 20d names than either, yet its
portfolio total (+515%) trails CAND's (+598%).

## Mechanism diagnostic (post-backtest, explanatory only)

`files/test-101-grade-repair/diagnose2.py`. The portfolio gain does not
come from static 20d pool quality — it comes from **entry timing**:
names on their pool-entry day (in the pool today, out yesterday) forward
market-adj returns, CAND vs the pool average: 5d +0.99% vs +0.72%, 10d
+1.65% vs +1.45% (20d +1.96% vs +3.00% — the entry edge decays by 20d).
For CUR, entries UNDERPERFORM the pool average at every horizon (5d
+0.13% vs +0.67%; 10d +0.32% vs +1.43%; 20d +1.68% vs +3.03%).
CAND's pool also churns faster (0.088/day vs 0.065) with ~75% more entry
events (408 vs 235). The sim, which rebalances daily and holds from entry,
harvests a 5–10d conviction-entry edge that the static 20d pool metric
cannot see. That is a real mechanism — but it is a shorter-horizon
mechanism than the 10–20d signal the bar was built around, and it is the
reason leg (f) fails while the portfolio total wins.

## Candidate bar (frozen) — 4 of 6

| Leg | Bar | Result | |
|---|---|---|---|
| (a) Total | CAND beats CUR by ≥ 10pp at 10 bps | **+134.86pp** | ✓ |
| (b) Paired significance | NW t ≥ 2, bootstrap CI excludes 0 | t = +0.61, p = 0.54, CI includes 0 | ✗ |
| (c) Sub-periods | Beats CUR in ≥ 2 of 3 | P1 ✓, P2 ✗, P3 ✓ | ✓ |
| (d) Signal quality | Quartile spread > CUR bucket (+1.32%), p < 0.05 | +2.40%, t +2.65, p = 0.008 | ✓ |
| (e) Regime robustness | Quartile spread positive in both regimes | +3.57% / +2.31% | ✓ |
| (f) Pool quality | Pool 20d fwd beats CUR pool | +3.00% vs +3.03% | ✗ |

## What this means

- The repair fixes the grade *as a signal*: the conviction rank is
  significant (p = 0.008) where the letter is not (p = 0.19 in #100), it
  works in both brake regimes, and it works in P1 where the live grade
  failed. The group gate and the conviction rank are doing real work —
  CAND adds +83pp over technical-removal alone.
- It does NOT fix the grade *as a portfolio*: the paired daily spread is
  +3.49%/yr with t = 0.61. A 10-stock daily-rebalanced portfolio is noisy
  enough that a +135pp total over 4.2 years is still statistically
  indistinguishable from luck at the pre-registered bar. Same verdict class
  as #100, at a larger total.
- The design was selected from the #100 audit and the #101 diagnostics on
  this same frozen history, so the backtest is in-sample for the design
  choice. A pass would have been necessary, not sufficient, for adoption.
  The (b) failure means it does not even clear "necessary".
- Honest next step, not taken here: run the repair as a **paper track**
  (like #33) forward, out-of-sample, and re-evaluate the paired spread when
  there is enough live data. Do not re-register with a softer bar to force
  a pass.

## Caveats (disclosed)

- Same panel-vintage caveat as #100: the daily-grade archive was restated
  wholesale with soft veto on Dec 10, 00:14; the paired backtest is
  unaffected (both arms from the same panel build); production-consistency
  gate passes exactly (0 mismatches); harness reproduces #93 exactly.
- The deflated Sharpe of the CAND−CUR spread is 1.000 (multiple-testing
  adjusted); it is recorded in the JSON but was not part of the frozen bar
  and does not change the verdict — the bar is the Newey–West t.
- The value analyst's stance is −0.0537 (t −2.32) on brake-on days
  (diagnostics); deliberately NOT acted on — 91 days, U-shaped stance
  overall, too low-power for a regime-conditional weight. Open question.
