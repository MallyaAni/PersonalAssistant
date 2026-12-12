# Test #92 — Technical-analyst veto: does it earn its keep? PRE-REGISTRATION

Registered 2026-12-09, BEFORE any results were computed. At Ani's direction
in chat (2026-12-09): "yep register the test and run backtest". This document
freezes the formulation, the arms, the event definitions, the metrics, and the
pass bars. The results file (`test-92-technical-veto-results.md`) may only be
written against the definitions below; any deviation discovered during the run
is reported as a limitation, never silently absorbed.

## Problem

Ani's grading engine is C5-V3: five analysts (fundamental, technical, value,
rotation, DeepSeek sentiment), value weight 3. A veto rule caps a name's
grade at B if ANY of fundamental/technical/sentiment/value is bearish (-1).
On the Dec 8, 2026 close, SNDK swung A+ → B from a single technical-analyst
flip (0 → -1) while fundamental and value stayed +1 and conviction barely
moved (2.65 → 2.59, still above META's A+ at 2.33). Ani asked whether the
technical analyst is flawed and wants the fix measured, not guessed.

Ani's refinement (same evening): a downgrade only creates value if there is
something better to rotate into. When SNDK turned B on the Dec 8 close,
nothing turned A — so a downgrade-driven exit would have meant taking the
loss with nowhere better to go. A veto-driven downgrade is not useful as a
sell/rotate signal when no qualifying destination exists. So the veto's value
is measured CONDITIONAL on destination availability (see § Destination
conditional below). If the veto only earns its keep when a destination
exists, the finding is that downgrade exits should be gated on a destination
existing — not that the veto itself is wrong in all cases.

## Scope — what this test is NOT

- No live grade logic, threshold, veto rule, cron, dashboard, alert, or
  zones file is changed by this test, whatever the verdict. Research only.
- No Desk grade gate, no regime gate, no trend filter beyond the veto arms
  below. The three arms differ ONLY in the veto treatment; weights,
  analysts, and vote thresholds are identical.
- Backtest / event study only. Nothing here places a trade.

## Arms (frozen)

All three arms use the same C5-V3 weights (fundamental 1, technical 1,
sentiment 1, value 3, rotation 0.5), the same per-analyst stances and
convictions from the production panel machinery, and the same vote
thresholds in `grade_stances_gen` (B at votes ≥ 0.5; A at votes ≥ 2, or
release-bullish & votes ≥ 1, or both-bullish & votes ≥ 1.5; A+ at
release-bullish & votes ≥ 2). The ONLY difference is the veto:

- **(a) Veto-on (arm A, live rule):** veto over
  (fundamental, technical, sentiment, value); any bearish (-1) veto analyst
  caps the grade at B.
- **(b) Conviction-graded (arm B):** no veto at all. Grade follows the vote
  thresholds only. ("A/A+ by conviction" in the problem statement is
  operationalized as grade A/A+ under this arm; the summed conviction is
  reported alongside for every event.)
- **(c) Soft veto (arm C):** exactly ONE bearish veto analyst caps the grade
  at A instead of B; TWO OR MORE bearish veto analysts cap at B. This is
  the single frozen soft-veto definition for this test ("requires two
  bearish analysts to cap at B"); no other softening is tested.

## Data (frozen inputs, point-in-time)

- **Grades:** recomputed with the production panel path — `h3_paper_update
  .build_panels(upto)` + `completed_grades.completed_from_panels` over the
  live DeepSeek tone layer (`tone_layer_deepseek/`), exactly as
  `build_daily_actions.py` does. The script calls `build_panels` directly
  and does NOT call `fetch_new_bars` or `refresh_edgar`: all price/EDGAR
  inputs come from the frozen local caches (`data/prices/` through
  2026-11-06 + `h3-paper-trading/data/prices_fwd/` through 2026-12-09;
  EDGAR caches in `h3-paper-trading/data/edgar/`). No network, no fresh
  downloads, no invented data.
- **Session span:** 2022-10-03 → 2026-12-09 (the full panel). Events need
  grades at t−1 and t; forward horizons need closes through 2026-12-09.
- **Universe:** the 54 names in `h3-paper-trading/grade_actions_daily.json`.
  AMZN and NFLX are EXCLUDED: they joined the live universe Dec 4, 2026
  and have no grade history (the pending A/B decision). No leveraged
  product is in the graded universe (IRE is zones-universe only).
- **Panel-universe amendment (gate finding, 2026-12-09, before any results
  were computed):** the panel itself is built on the FROZEN 54-name
  universe, not the live 56-name universe. The live `UNIVERSE` grew to 56
  on Dec 4 (AMZN/NFLX), and the panel's cross-sectional percentile ranks
  depend on universe composition — so a 56-name panel re-grades history.
  Verified at the fidelity gate: the 56-name panel mismatched the archived
  daily file on 1,737/56,538 cells (3.07%, diffuse across years and
  tickers, both directions) and the reset history on 84/2,862 cells; the
  54-name panel matches the archive 56,538/56,538 and the reset history
  2,862/2,862. The script therefore sets `h.UNIVERSE` to the 54 archived
  names before calling `build_panels`. (Methodological note for the record:
  adding names to the grading universe re-grades every name's history —
  a property of the cross-sectional rank design, not a data error.)
- **Prices for forwards/correlations/RS/brake:** Adj Close (returns) and
  Close/High/Low/Volume from the same frozen caches above. VIX closes from
  `challenger-paper-trading/data/vix.csv` (through 2026-12-09;
  `data/vix_close.csv` is stale at 2026-11-06 and is NOT used).
- **Earnings dates:** `data/earnings_dates.json`. A name with no usable
  entry is ineligible as a destination (fail closed, per the live spec).
- **Zones (destination legs only):** production `build_zones` from
  `h3-paper-trading/build_zones_trendlines.py`, called on bars through t
  ONLY, exactly as production's daily build does (fractal pivots,
  PIVOT_WINDOW = 5; wick extremes clustered within 0.5 × ATR(14);
  touches = episode recounts). No parameter retuned. Cap: 2,000 zone builds
  for the whole run; if exceeded, the destination split is reported on the
  completed events and marked INCOMPLETE.

## Gates (run before any verdict is computed)

1. **Control gates** (same as `build_daily_actions.py`): `stance_check`
   must pass and CTRL must reproduce `build_panels`' own no-sentiment
   grades. Otherwise STOP, report blocked.
2. **Fidelity gate:** arm-A grades must match `grade_actions_daily.json`
   on the archived span (2022-10-03 → 2026-12-03, 54 names). If
   mismatches exist, investigate: proceed ONLY if mismatches are < 0.1%
   of cells AND every mismatch is attributable to a documented post-Dec-4
   data addition (a tone record or EDGAR filing with a reaction/filed date
   inside the archived span that entered the cache after the Dec 4 build).
   Otherwise STOP and report blocked.
3. **Motivating-case sanity check:** the recomputation must reproduce
   SNDK on 2026-12-08: arm A A+ → B, technical stance 0 → -1, arm-B grade
   still A/A+, conviction ≈ 2.59. If not reproduced, STOP and report —
   the motivating case must be in the data.

## Events (frozen definitions)

- **Primary cohort — lone-technical-veto downgrade:** a name-date t where
  arm-A grade(t−1) ∈ {A, A+} AND arm-A grade(t) = B AND arm-B grade(t) ∈
  {A, A+} AND exactly one veto analyst is bearish at t AND that analyst
  is technical. (Arm-B grade A/A+ already implies the veto is the cause
  of the downgrade; the lone-technical condition isolates the motivating
  mechanism.)
- **Secondary cohort — any lone veto:** same, except the lone bearish veto
  analyst may be any of fundamental / technical / sentiment / value.
- **Arm-C rescued set:** primary-cohort events where arm-C grade(t) ∈
  {A, A+} (the soft veto would have kept the name at A).
- Events are transitions (first session of a veto-biting B spell after an
  A/A+ session), not every session the veto bites. A name-date counts once.

## Measurements

### Primary — did the veto keep Ani out of losers or winners?

For each primary-cohort event, forward return of the downgraded name
(close_t → close_{t+h}, Adj Close), h ∈ {5, 10, 20} sessions; an event
contributes to horizon h only if t+h ≤ 2026-12-09 (matured window).
Comparison group: names graded A/A+ under arm A (the live entry pool) on
the same event dates, same horizons, same close→close window.
Report per horizon: mean and median forward return for vetoed names and
for the live pool, the difference (vetoed − pool), n_events, n_pool, and
the two-sample t-statistic (descriptive only, not the decider). The arm-B
A/A+ pool's mean is reported as an extra reference column.

### Secondary — entry rule under each arm

For each arm, all (name, date) with grade A/A+; forward 5/10/20-session
returns close→close. Report per arm per horizon: mean, median, win rate
(return > 0), n. Descriptive only — no pass/fail.

### Secondary — arm-C rescued names

Primary-cohort events where arm C kept the grade at A: forward 5/10/20
returns of the rescued names (close→close). Report mean/median/n per
horizon. Descriptive: if rescued names' forwards are positive, the soft
veto preserves winners; if negative, it lets losers through.

### Destination-conditional (Ani's refinement)

For every primary-cohort event, evaluate destination availability at
close t under the live risk-transfer destination spec, verbatim constants:

- Eligible destination: in the 54-name universe; not the source; not in
  the leveraged blocklist; arm-A grade A/A+ at t; price inside or above
  its operative support zone (production zone build on bars through t;
  operative-support selection per the spec: the support-side zone
  containing the price, else the nearest below, else the nearest above
  = broken); not extended: close_t ≤ EMA21_t + 1.0 × ATR14_t (both from
  bars through t); no earnings within 5 trading days after t (QQQ
  calendar sessions strictly after t up to and including the earnings
  date; fail closed on a missing/error entry); trailing-20-session RS vs
  QQQ in the top decile of universe names with computable RS; room ≥
  1.5 × ATR14 from close to the nearest resistance zone's near edge
  (same zone build; passes if no resistance zone above the price);
  operative support zone's lower edge ≥ 0.5 × ATR14 below the close.
- Selection: rank eligible by RS descending, tie-break by room in ATR
  descending; walk the ranking and take the first name whose 60-session
  daily-log-return correlation with the source (through t) is < 0.80.
  If none passes correlation, there is no destination.
- Drawdown brake: QQQ close_t below its 200-day SMA (bars through t) OR
  VIX close_t ≥ 30 → no rotation regardless of destinations.

**Bucket (i)** — at least one destination passes everything including
correlation, brake OFF. **Bucket (ii)** — no qualifying destination OR
brake ON.

- Bucket (i) rotation simulation: exit the source at open_{t+1}, enter
  the best destination at open_{t+1}, equal notional; hold h sessions.
  Rotation return is net of 7.5 bps/side on both legs (15 bps total on
  the rotated notional). Hold leg = the source from open_{t+1} to
  close_{t+h} (no cost). Cash leg = 0. Report per horizon: mean/median
  of (rotation − hold), win rate (rotation > hold), n. Also report
  rotation − cash for reference.
- Bucket (ii): report the source's forward returns (close→close, 5/10/20)
  and the fraction with forward return > 0 (holding beat cash). No
  rotation is simulated — there is nowhere to rotate to.

## Verdict bars (frozen)

- **Primary (veto as a grade component):** HELPS iff mean 10-session
  forward return of vetoed names minus the live A/A+ pool mean is
  < −2pp AND n_events ≥ 30. HURTS iff the difference is > +2pp AND
  n_events ≥ 30. Otherwise INCONCLUSIVE. If n_events < 30 the verdict is
  INSUFFICIENT SAMPLE, regardless of the difference (same rule as #91).
  The ±2pp band is the pre-registered materiality band for a 10-session
  mean difference; the t-statistic is reported but does not decide.
- **Destination-conditional (veto as a rotate signal):** ROTATION EARNS
  ITS KEEP iff mean 10-session (rotation − hold) in bucket (i) is
  > +2pp with n ≥ 15. ROTATION HURTS iff < −2pp with n ≥ 15. Otherwise
  INCONCLUSIVE; n < 15 → INSUFFICIENT SAMPLE.
- **Gating implication (supporting finding, descriptive):** if bucket (ii)
  sources' mean 10-session forward return is > +2pp, the downgrade exit
  without a destination destroys value on average — evidence that
  downgrade exits should be gated on a destination existing. Reported as
  a finding, not a separate pass/fail.
- **Overall verdict:** the veto HELPS / HURTS / INCONCLUSIVE as a grade
  component (primary) AND separately as a rotate signal
  (destination-conditional). The recommendation (keep veto / soften to
  the tested soft version / drop it) follows from those two verdicts
  plus the arm-C rescued-names evidence; any adoption is Ani's separate
  decision — this test changes nothing live.

## Known limitations (registered in advance)

- Close-based only: intraday moves that do not survive to the close are
  invisible to the grade arms.
- Next-open fills assume execution at the printed open; the only friction
  modelled is 7.5 bps/side. Gap risk is real and unmodelled beyond that.
- The bars are final revised Yahoo bars — the same caveat carried by every
  backtest in this book; nothing in the run may use information from after
  the simulated date.
- The panel machinery's point-in-time discipline is inherited from #41/#46
  (validated at resets; daily fidelity checked by gate 2 above).
- tone_expiry HARD is NOT applied (as in #41/#46 — a recorded deviation
  carried into live use).
- SNDK's price history starts 2025-02-13; names contribute events only
  where their data exists.
- The soft-veto arm is ONE specific definition (lone → A, ≥2 → B), not
  the only possible softening. A pass for arm C is evidence for this
  definition, not for softening in general.
- Event counts are unknown until the run; small n is a possible honest
  outcome (INSUFFICIENT SAMPLE), not a failure of the run.

## Run artifacts

- Script: `files/test-92-technical-veto.py`
- Pre-registration: `files/test-92-technical-veto-registration.md` (this file)
- Results: `files/test-92-technical-veto-results.md`
- Event table: `files/test-92-technical-veto-events.csv`
- Register entry: `files/experiment-register.md`, `### #92` section
