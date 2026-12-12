# Test #92 — Technical-analyst veto: does it earn its keep? RESULTS

Run 2026-12-09, against the frozen pre-registration
(`test-92-technical-veto-registration.md`). Script:
`test-92-technical-veto.py`. Events: `test-92-technical-veto-events.csv`
(66 lone-veto downgrade events). Nothing live was changed.

## Verdicts (frozen bars)

- **Primary — the veto as a grade component: INCONCLUSIVE.** On the
  registered span, lone-technical-veto downgrades (n=39 events) underperformed
  the live A/A+ pool by 1.32pp over 10 sessions (vetoed −1.67% vs pool
  −0.34%, t=−0.57, p=0.568) — inside the ±2pp materiality band, and not
  significant. The direction leans helpful (vetoed names fell more than the
  pool at 10 and 20 sessions) but the evidence is weak: n is adequate
  (≥30 floor met) and the bar is not.
- **Destination-conditional — the veto as a rotate signal: INSUFFICIENT
  SAMPLE for the rotation leg, and the bucket split itself is the finding.**
  Only 3 of 39 primary events (8%) had a qualifying destination at the
  downgrade close; 36 of 39 (92%) had none. The registered next-open
  rotation could not be simulated for those 3 (see § Bucket (i) below), and
  n=3 is below the n≥15 floor either way.
- **Gating implication — NOT supported.** In bucket (ii) the downgraded
  sources kept falling (10-session mean −1.08%, 20-session −3.21%), so
  exiting to cash would have BEATEN holding. Gating downgrade exits on a
  destination existing would have kept Ani in falling names.
- **Recommendation: KEEP the veto (no change).** No evidence supports
  softening it — the soft veto would have kept all 39 downgraded names at
  A, and those names then underperformed the live pool by 1.32pp over 10
  sessions. No evidence supports dropping it — the direction at downgrade
  transitions leans helpful, and the entry-pool cost of the veto is small
  (+0.29pp at 20 sessions). Revisit when the event sample grows; at the
  observed rate (~39 events in 4 years) that is slow, and the natural next
  read is the forward track, not another backtest tweak.

## Gates (all passed)

- Control gates: `stance_check` True, CTRL reproduces `build_panels`' own
  no-sentiment grades. Arm A == production C5-V3 grades exactly.
- Fidelity gate: arm-A grades match `grade_actions_daily.json`
  56,538/56,538 on the archived span (2022-10-03 → 2026-12-03, 54 names),
  and the reset history `grades_completed_history_deepseek.json`
  2,862/2,862 at all 53 resets.
- **Gate finding (recorded in the registration before any results):** the
  panel must be built on the FROZEN 54-name universe. The live universe
  grew to 56 on Dec 4 (AMZN/NFLX), and cross-sectional percentile ranks
  depend on universe composition: a 56-name panel mismatched the archive
  on 1,737/56,538 cells (3.07%, diffuse across years and tickers, both
  directions) and the reset history on 84/2,862. The 54-name panel matches
  both exactly. Methodological note: adding names to the grading universe
  re-grades every name's history — a property of the cross-sectional rank
  design, not a data error.
- SNDK sanity check reproduced exactly: Dec 4 A+ (technical 0) → Dec 8 B
  (technical −1), arm-B grade still A+, conviction 2.57 (live Dec 8 run
  reported 2.59; the 0.02 gap is the 54- vs 56-name universe effect on
  convictions). Fundamental +1, value +1 at the downgrade, as reported.

## Primary — lone-technical-veto downgrades vs the live A/A+ pool

Event: arm-A grade A/A+ → B at close t, arm-B grade still A/A+ at t,
exactly one veto analyst bearish at t, and it is technical. Forward returns
close_t → close_{t+h} (Adj Close). Registered span
2022-10-03 → 2026-12-09: n=39 events (15 names; COHR 8, CRWV 6, AVGO 5,
MU 5, WDC 4, CLS 3, ETN 3, KLAC 2, NVDA 2, AMAT/LRCX/META/ORCL/SNDK/STX 1
each). Mean conviction at the downgrade 1.81 (median 1.92).

| Horizon | Vetoed names (n) | Mean | Median | Win | Live A/A+ pool (n) | Mean | Diff (pp) | t | p |
|---|---|---|---|---|---|---|---|---|---|
| 5 sessions | 38 | +0.08% | +0.22% | 50% | 235 | −0.42% | +0.51 | 0.31 | 0.759 |
| 10 sessions | 37 | −1.67% | −1.35% | 43% | 230 | −0.34% | **−1.32** | −0.57 | 0.568 |
| 20 sessions | 37 | −4.30% | −2.75% | 41% | 230 | −2.42% | −1.87 | −0.68 | 0.499 |

Frozen bar was the 10-session difference vs ±2pp with n≥30: −1.32pp does
not clear it. The 20-session difference (−1.87pp) is also inside the band.

Sensitivity — full recomputed panel (2022-01-03 → 2026-12-09, n=44 events,
including 5 pre-registered-span events from Jul–Sep 2022): 10-session diff
−1.48pp, 20-session diff −2.25pp. The 5 pre-span events were unusually
negative (10-session mean −6.36%, 20-session −11.53%) and pull the
full-panel numbers; the registered-span verdict above is the one that
counts.

Secondary cohort — any lone veto analyst (fundamental 15, technical 44,
sentiment 7, value 0; 66 events full panel, 59 on the registered span):
registered-span forwards +1.32% (h5, n=59), −0.19% (h10, n=58), −1.47%
(h20, n=58). No lone-VALUE-veto downgrade exists in the whole span — the
value analyst (weight 3) never single-handedly caps a name.

## Entry rule per arm (all A/A+ name-days, descriptive)

Enter every name graded A/A+ at the close; forward close→close returns.
Overlapping name-days, not independent events — descriptive only.

| Arm | h5: n / mean / win | h10: n / mean / win | h20: n / mean / win |
|---|---|---|---|
| (a) Veto-on | 7,860 / +0.90% / 55% | 7,833 / +1.81% / 57% | 7,784 / +3.84% / 58% |
| (b) No veto | 10,270 / +0.98% / 55% | 10,234 / +1.96% / 57% | 10,155 / +4.13% / 59% |
| (c) Soft veto | 10,154 / +0.98% / 55% | 10,118 / +1.97% / 57% | 10,039 / +4.12% / 59% |

The veto removes ~2,400 A/A+ name-days from the entry pool, and the
removed names' forwards were slightly ABOVE the kept pool's mean (arm B
beats arm A by 0.08pp / 0.15pp / 0.29pp at 5/10/20 sessions). On the
standing pool, the veto trims slightly-better names — a small point
against it, and the opposite sign from the downgrade-transition result
above. Read together: the veto's value, if any, is at fresh downgrades,
not in the names that sit capped for weeks.

## Arm-C rescued names

The soft veto kept ALL 44 primary events at A (39/39 on the registered
span) — by construction, a lone veto caps at A under arm C. Those rescued
names' forwards are the primary numbers above (−1.67% at 10 sessions vs
the pool's −0.34%). Softening would have kept Ani in names that then
underperformed the pool. No evidence softening helps.

## Destination-conditional (Ani's refinement)

At each primary event, destination availability was evaluated at the
downgrade close under the live risk-transfer spec (verbatim constants:
grade A/A+, inside/above support, close ≤ EMA21 + 1.0×ATR14, no earnings
within 5 trading days, RS top decile, room ≥ 1.5×ATR, support lower edge
≥ 0.5×ATR below close, 60-session correlation < 0.80, brake QQQ below
200-day SMA or VIX ≥ 30; zones from production `build_zones` on bars
through t only; 7 zone builds used).

| Bucket | n (registered span) | Meaning |
|---|---|---|
| (i) destination exists, brake off | 3 / 39 (8%) | CRWV→MU 2026-06-10, CRWV→WDC 2026-06-29, NVDA→CLS 2025-02-26 |
| (ii) no destination or brake on | 36 / 39 (92%) | 29 no destination (brake off), 6 brake on (QQQ below 200-day), 1 fail-closed (SMA200 not yet computable, Oct 2022) |

Ani's SNDK observation generalizes: at veto-downgrade closes there is
almost never anywhere to rotate to. SNDK Dec 8 itself is bucket (ii),
brake on (QQQ below its 200-day SMA) — even a destination would not have
armed a rotation that day.

**Bucket (i) rotation — UNMEASURED as registered, verdict INSUFFICIENT
SAMPLE.** The registered simulation needs next-open fills, and the frozen
price archive carries no Open column before Nov 6, 2026: all 119
`data/prices/*.csv` files lack Open (the forward cache has Open only from
Nov 6). All 3 bucket-(i) events predate Nov 6, so their opens do not
exist in the frozen inputs, and no network fetch was permitted by the
registration. n=3 is below the n≥15 floor either way, so the rotation
verdict is INSUFFICIENT SAMPLE regardless of the fills.

Labeled sensitivity (NOT the registered metric — close→close forwards,
no fills, no costs, n=3, for color only): destination minus source
h5 −5.76pp, h10 +9.18pp, h20 +3.11pp. CRWV→MU dominates the h10/h20
numbers (+32.77pp / +16.86pp); NVDA→CLS lost at every horizon
(−7.91pp / −7.96pp / −8.17pp). Nothing can be concluded from n=3.

**Bucket (ii) — the downgrade exit without a destination:**

| Horizon | Source forward (n) | Mean | Median | Win (beat cash) |
|---|---|---|---|---|
| 5 sessions | 35 | +0.17% | +0.49% | 51% |
| 10 sessions | 34 | −1.08% | −1.29% | 44% |
| 20 sessions | 34 | −3.21% | −1.40% | 44% |

The frozen gating-implication condition (bucket-(ii) mean 10-session
forward > +2pp, which would mean the exit destroys value) is NOT met —
it is −1.08%. Exiting the downgraded name to cash would have beaten
holding it by ~1.1pp over 10 sessions and ~3.2pp over 20 (before the
7.5 bps exit cost). The downgrade signal carries value even with nowhere
to rotate to, because the source itself keeps falling.

## What this does and does not say

- It does NOT say the technical analyst is "flawed" as a scorer. The
  analyst is reactive by design (it grades the trend that just happened);
  the test measures the veto that turns its flip into a whole-letter grade
  move. The veto's bite at fresh downgrades leans helpful but is
  statistically weak (p ≈ 0.5–0.6 throughout).
- It does NOT say downgrade exits should be gated on a destination. The
  evidence points the other way: in bucket (ii) the sources fell, so the
  exit-to-cash leg won.
- It does NOT say the soft veto is better. The soft veto rescues every
  lone-veto downgrade, and the rescued names underperformed.
- The 20-session numbers lean further in the veto's favour than the
  10-session numbers (−1.87pp registered span, −2.25pp full panel), but
  neither clears significance; do not over-read the longer horizon.

## Known limitations (as registered, plus run findings)

- Close-based only; next-open fills assumed the printed open (and could
  not be measured for the 3 bucket-(i) events — no Open column in the
  frozen pre-Nov-6 price archive).
- The recomputed panel spans 2022-01-03 → 2026-12-09; the registered span
  starts 2022-10-03. Five pre-span events (Jul–Sep 2022) were excluded
  from the verdict and reported as a sensitivity.
- The panel machinery's point-in-time discipline is inherited from #41/#46;
  daily fidelity was verified exactly (56,538/56,538 cells, 2,862/2,862
  resets) on the 54-name universe.
- tone_expiry HARD is NOT applied (as in #41/#46).
- SNDK's price history starts 2025-02-13; names contribute events only
  where their data exists.
- Entry-rule name-days overlap; their means are descriptive, not
  independent-event statistics.
- The soft-veto arm is ONE definition (lone → A, ≥2 → B).
- Event counts are small for the rotation leg (n=3); the rotation verdict
  is INSUFFICIENT SAMPLE by construction.

## Run artifacts

- Pre-registration: `files/test-92-technical-veto-registration.md`
- Script: `files/test-92-technical-veto.py`
- Results (this file): `files/test-92-technical-veto-results.md`
- Event table (66 lone-veto downgrades): `files/test-92-technical-veto-events.csv`
- Machine-readable results: `files/test-92-technical-veto-results.json`
- Diagnostic (fidelity investigation): `files/test-92-fidelity-diagnostic.py`
- Register entry: `files/experiment-register.md`, `### #92` section
