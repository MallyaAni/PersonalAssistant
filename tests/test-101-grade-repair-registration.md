# Test #101 — Grade repair: conviction-ranked, group-valid, technical-free selection

Registered 2026-12-10, at Ani's direction in chat ("yes it needs immediate
repair") after test #100's verdict: the grade FAILS the reliability bar and
the one-analyst fix (remove technical) does NOT earn a proposal. This test
designs, implements as a CANDIDATE ONLY, and backtests the repair.

## Diagnosis it must address (from #100 + #101 pre-registration diagnostics)

#100 (frozen 54-name point-in-time panel, 1,051 sessions 2022-10-03 →
2026-12-09): 20d A/A+ vs C market-adj spread +1.26pp, NW p ≈ 0.19 (FAIL);
edge exists only in 2025–26 (+3.94pp), negative in 2022–24; technical analyst
the only anti-predictive component; removing it lifts the backtest +52pp but
not significantly (t = 0.55) and mostly via lower turnover; Builders −5.19pp
and Neoclouds −7.58pp stay anti-predictive; B mis-orders vs C at every
horizon; raw conviction predicts 20d returns (IC t ≈ 3.0) while the letter is
lossy.

#101 diagnostics (`files/test-101-grade-repair/diagnose.py`, run BEFORE this
registration was frozen; output `diagnose.json`):
- **Regime is itself time-dependent.** Brake-on days (91/1,051) are
  concentrated in 2025–26 (79 of 91). 8 brake episodes; 7 scorable, 6 of 7
  positive, one 13-day episode negative (−0.71%), one 12-day episode
  +16.47% — the brake-on edge is episode-driven, not uniform. Sub-period ×
  regime: P1 brake-on +6.58% (t +10.25, n = 11) vs brake-off −1.02%;
  P3 brake-on +4.72% (t +1.95) vs brake-off **+3.81% (t +1.93)**. In
  2022–24 the grade worked ONLY on brake-on days; in 2025–26 it works on
  brake-off days too. A brake-on-only activation gate would discard P3's
  brake-off edge — it is NOT the repair.
- **Conviction is the regime-robust component.** Fama–MacBeth h20:
  conviction coefficient is positive and significant in BOTH regimes
  (brake-on +0.0244, t +2.35; brake-off +0.0072, t +2.76), while the
  letter's brake-off spread is +1.06pp (t +0.99). Sentiment carries the
  stress edge (+0.0214, t +2.18 brake-on; +0.0033 brake-off). Technical is
  anti-predictive in both regimes (−0.0253 brake-on, −0.0111 brake-off,
  t −2.33). Candidate (technical-removed) conviction quartile spread h20:
  brake-on +4.32% (t +1.85), brake-off +1.48% (t +1.62) — positive in both,
  vs current conviction +3.63% / +0.71% (t +0.79 brake-off).
- **Groups × regime.** Builders anti-predictive in BOTH regimes (−2.42%
  brake-on, −5.34% brake-off). Neoclouds flip by regime (+8.49% brake-on,
  −8.55% brake-off) — but the sim parks in QQQ on brake-on days, so on the
  sim's invested (brake-off) days the neocloud signal is −8.55%: the group
  gate is coherent with the sim. Memory strong in both (+19.46% / +6.28%);
  Chips flat in both (+0.57% / +0.18%); Other +5.45% / −0.72%.
- **Pool calibration.** CUR A/A+ pool averages 8.8 names (p10 7, p50 9,
  p90 11), never empty. Top-10 by candidate conviction among eligible names
  is full on 100% of days; the conviction > 0 floor never binds at K ≤ 12.
  Pool mix: Chips 3,739 / Other 4,365 / Memory 2,406 name-days — Memory is
  23% of the pool vs 9% of eligible names, i.e. the rank overweights where
  the signal lives. K = 10 is frozen because it matches the live pool's size
  (8.8), so the paired spread measures selection quality, not concentration.
- **Noted, NOT acted on.** Value's stance coefficient is −0.0537 (t −2.32)
  on brake-on days (value weight is 3 in V3), but value's stance is U-shaped
  overall and the brake-on sample is 91 days — too low-power and too
  confounded to justify a regime-conditional value weight. Recorded as an
  open question for a future test, not part of this design.

## The repair (one coherent design — "use the grade only where it has demonstrated predictive power, at its own horizon, in its own units")

Implemented in `files/test-101-grade-repair/candidate_grades.py`.
Nothing live is touched.

1. **Technical analyst removed** (same as #100 CAND): stance neutralised,
   conviction zeroed, weight 0.0, leaves the veto set; soft veto over
   (fundamental, sentiment, value); every other weight/threshold identical
   to live (value 3, rotation 0.5). Fixes the anti-predictive analyst.
2. **Selection by conviction rank, not letter buckets.** Pool = the top 10
   eligible names by candidate conviction at close t, conviction > 0
   required. No letter enters the selection path — this kills the B-vs-C
   mis-ordering (no buckets) and uses the continuous signal the evidence
   supports (IC t ≈ 3.0; regime-robust per the diagnostics above).
3. **Group-validity gate.** Builders are OUT of the pool: IREN, CRWV, NBIS,
   APLD, CIFR, WULF, CORZ, COHR (i.e. all neoclouds + COHR). Eligible =
   Memory, Chips, Other — 43 of 51 non-ETF names. The grade anti-predicts
   in Builders in both regimes on the sim's invested days; the pool stops
   holding names where the grade misleads.
4. **Regime: no activation gate; the repair is in the signal.** The
   diagnostics show a brake-on-only gate would discard the P3 brake-off
   edge, and that candidate conviction is the component whose edge survives
   across regimes. The sim's brake (park in QQQ when QQQ < 200-day SMA or
   VIX ≥ 30) is UNCHANGED. Regime robustness is measured by pass-bar leg
   (e) below, not by a gate.

The repaired grade's letters are still computed (technical removed, soft
veto) for display and for the bucket-spread diagnostics; the sim's pool uses
conviction rank only.

## Backtest (paired, same frozen history, same #93-style sim)

Same 54-name panel, same dates, same costs as #100. Simulation follows #93
exactly: grade-gated equal-weight rotation, max 20%/name, remainder in QQQ,
rebalance only on pool-membership or brake-state change at next adjusted
open (opens from `test-93-opens-aligned.csv`), live brake, costs 0/5/10/25
bps one-way, primary 10 bps. Close-t+1 execution sensitivity for CUR/CAND/
DIAG at 10 bps.

Arms:
- **HARD** — pre-Dec-9 hard veto, A/A+ pool + top-20 conviction guard.
  HARNESS CONTROL: #93's arm A returned +384.0% at 10 bps; this run must
  reproduce it within 1pp or nothing is trusted.
- **CUR** — the live rule: soft veto, all five analysts, A/A+ pool + top-20
  conviction guard. The baseline.
- **CAND** — the repair: top-10 by candidate conviction among eligible
  (group-valid) names, conviction > 0. THE proposal.
- **DIAG** — diagnostic only: #100 CAND (technical removed, letter A/A+
  pool + top-20 guard). Attribution: isolates how much of CAND's
  improvement over CUR comes from the new selection/group elements vs the
  technical removal alone. NOT a proposal.

## Candidate bar (frozen before the run)

The candidate earns a PROPOSAL to Ani iff ALL hold:
(a) paired-sim total return at 10 bps beats CUR by ≥ 10pp;
(b) paired daily spread (CAND − CUR) Newey–West t ≥ 2 (lag 10), bootstrap
    95% CI excludes 0;
(c) CAND beats CUR in ≥ 2 of 3 sub-periods (costed, 10 bps);
(d) signal quality: CAND's 20d conviction top-quartile minus bottom-quartile
    market-adj spread (eligible universe) exceeds CUR's 20d A−C bucket
    spread computed in the same backtest, with per-date NW p < 0.05;
(e) regime robustness: CAND's 20d conviction-quartile spread (eligible
    universe) is positive (pooled) in BOTH brake-on and brake-off regimes;
(f) pool quality: CAND pool's 20d forward market-adj mean return (its held
    names, pooled) exceeds CUR pool's.

Anything less is reported as numbers with a recommend-against / keep verdict.
A pass is necessary, not sufficient: the design elements were selected from
the #100 audit and the #101 diagnostics on this same frozen history, so the
backtest is in-sample for the design choice. Adoption remains Ani's separate
decision and would still want forward validation.

## Gates (before any result is read)

Panel `stance_check` + `ctrl_match` pass; recomputed soft-veto grades match
production `C5-V3` from the same panel build exactly (production-consistency
gate, 0 mismatches — same amendment as #100, for the same restated-archive
reason); harness check HARD 10 bps within 1pp of +384.0%.

## Scope

RESEARCH ONLY. No live grade logic, veto, cron, dashboard, or alert changes,
whatever the verdict. Adoption is Ani's separate decision.

## Scripts

Diagnostics: `files/test-101-grade-repair/diagnose.py` (+ `diagnose.json`).
Fix + backtest: `files/test-101-grade-repair/candidate_grades.py` +
`files/test-101-grade-repair/backtest.py`.
Results: `files/test-101-grade-repair-results.json` +
`files/test-101-grade-repair-results.md`.
