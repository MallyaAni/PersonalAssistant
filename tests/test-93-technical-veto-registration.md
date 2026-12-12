# Test #93 — Technical-analyst veto: the decisive paired simulation. PRE-REGISTRATION

Registered 2026-12-10, BEFORE any simulation results are computed. At Ani's
direction in chat (2026-12-09): "no. be smarter and find a way to backtest" /
"search the best way to handle this". Design follows
`~/workspace/research_notes/veto-rule-backtest-methodology-20261210-0049/report.md`
(Option 1 primary, Option 5 data fix first, Option 2 diagnostic). The
results file (`test-93-technical-veto-results.md`) may only be written
against the definitions below; any deviation discovered during the run is
reported as a limitation, never silently absorbed.

## Problem

Test #92 (event study, 39 lone-technical-veto downgrades) came back
INCONCLUSIVE on its primary (vetoed names −1.67% vs A-pool −0.34% at 10
sessions, diff −1.32pp, p=0.568) and INSUFFICIENT SAMPLE on rotation
(only 3/39 had a qualifying destination). The methodology report shows
#92 cannot be made decisive: implied SE ≈ 2.3pp, 80%-power MDE ≈ 6.5pp
over 10 sessions; doubling N only cuts it to ≈ 4.5pp. A 1–2pp true effect
is below the event study's resolution. The event study also has an
identification problem: the veto is a deterministic function of analyst
stances, so it confounds "the cap helped" with "the bearish analyst was
right". This test replaces the event study with a paired full-system
simulation, in which the analyst history is identical in both arms and
only the portfolio rule changes.

## Scope — what this test is NOT

- No live grade logic, threshold, veto rule, cron, dashboard, alert, or
  zones file is changed by this test, whatever the verdict. Research only.
- No parameter is tuned after seeing results. Arms, costs, bars, and the
  split-sample plan are frozen here.
- Backtest only. Nothing here places a trade.

## The simulated system (frozen)

The veto is tested as a grade rule inside a grade-driven portfolio — the
minimal faithful system in which the veto changes decisions. This is a
disclosed simplification: it is NOT a literal replay of the live
Desk + #72 + risk-transfer stack (which was never backtested as a whole,
and whose Nov 12 final-engine formulation failed because the grade gate +
price-confirmation coupling starved the funnel to 0 entries — a system
that never trades gives the veto nothing to bite on). The identification
requirement is what matters: identical rules in every arm, ONLY the veto
differs.

- **Signal:** daily C5-V3 grades under each arm, computed on the frozen
  54-name panel with the production panel machinery (same as #92).
- **Pool:** names graded A/A+ at close t, EXCLUDING the index/ETF panel
  members {QQQ, SCHD, XLE} (they are panel members for ranking, not
  stock picks; QQQ is the park/buffer asset). Pool = 51 single stocks.
- **Target:** equal-weight across the current A/A+ pool, max 20% per name
  (the live max-20% convention), remainder in QQQ. If the pool is empty,
  100% QQQ.
- **Rebalance:** only on pool-membership change or brake-state change;
  trade at next open (open t+1). Between rebalances, positions are held
  and weights drift. This isolates veto-driven turnover.
- **Exit:** a name leaving A/A+ (downgrade below A, including veto-driven
  B) is sold at next open; proceeds are reinvested into the remaining
  pool / QQQ at the same open. The rotation is endogenous: every exit
  has a destination (the remaining A/A+ pool) or QQQ — which answers
  Ani's destination question at portfolio level instead of conditioning
  on the rare cases where a standalone rotation destination qualified.
- **Brake (live rule, identical in all arms):** if QQQ close_t is below
  its 200-day SMA or VIX close_t ≥ 30 → risk-off: sell all names at
  open t+1, park 100% in QQQ. When the brake clears at close t, re-enter
  the A/A+ pool at open t+1. Brake inputs missing (SMA200 not yet
  computable at the very start) → fail closed (risk-off).
- **Excluded by design:** no zone/trendline/EMA entry legs, no #59
  ranking, no catalyst guard, no earnings filter, no Desk gate beyond
  the grade itself. Zones are not used anywhere in #93 (this removes the
  zone-build bottleneck that capped #92's destination evaluation).
- **Execution prices:** adjusted opens. adj_open(t) = Open_raw(t) ×
  (AdjClose(t) / Close_raw(t)), with Open_raw from the reconciled Open
  series (Nasdaq pre-2026-11-06 + live fwd-file Opens from 2026-11-06)
  and AdjClose/Close_raw from the frozen archive. All prices are thus on
  one adjusted basis from one vendor pair whose closes reconcile to the
  cent (see Data fix). Returns are computed on the adjusted series;
  dividends are treated as reinvested (standard).
- **Costs:** per one-way trade on traded notional. Grid 0 / 5 / 10 /
  25 bps. PRIMARY cost = 10 bps one-way (≈20 bps round-trip — slightly
  conservative vs the 5–15 bps large-cap round-trip guide, appropriate
  for a pool that includes mid-cap miners). If the verdict flips anywhere
  in the grid, the flip point is reported, not hidden behind the primary.
- **Span:** panel sessions 2022-10-03 → 2026-12-09. Portfolio starts
  100% QQQ at the first session; first trades at open 2022-10-04.
  Universe membership is point-in-time (the frozen 54-name panel; no
  name enters before its data exists — e.g. SNDK from 2025-02-13).

## Arms (frozen)

All three arms use the same C5-V3 weights (fundamental 1, technical 1,
sentiment 1, value 3, rotation 0.5), the same per-analyst stances and
convictions from the production panel machinery, and the same vote
thresholds in `grade_stances_gen`. The ONLY difference is the veto:

- **(a) Veto-on (arm A, live rule):** veto over (fundamental, technical,
  sentiment, value); any bearish (-1) veto analyst caps the grade at B.
- **(b) Veto-off (arm B):** no veto at all. Grade follows the vote
  thresholds only.
- **(c) Soft veto (arm C):** exactly ONE bearish veto analyst caps the
  grade at A instead of B; TWO OR MORE bearish veto analysts cap at B.
  Same single frozen definition as #92. No post-hoc penalty tuning, no
  sweep.

## Data fix (Option 5) — done first, gated

The frozen price archive (`data/prices/*.csv`) has NO Open column at all;
the live fwd files (`h3-paper-trading/data/prices_fwd/`) carry Open only
from 2026-11-06. No Tiingo token is on file in the trading workspace
(Tiingo was only ever discussed as a $39/mo option Ani has not approved),
so per the brief the Nasdaq.com unofficial historical endpoint
(api.nasdaq.com) is the Open source — no account, no sign-up, no paid
service. Script: `files/test-93-fetch-opens.py`.

- Pull: one request per ticker, 2022-10-03 → latest, for the 54 frozen
  names. Open series assembled as Nasdaq Opens through 2026-11-05 +
  fwd-file Opens from 2026-11-06.
- Reconciliation gate: every Nasdaq Close must match the frozen archive
  Close to the cent on ~100% of overlap days; any name with a mismatch
  > 0.1% is investigated before its Open is used. Pre-specified
  exclusions: a name failing reconciliation is excluded from
  open-execution (its trades fall back to close t+1 execution) and is
  listed; if > 3 names fail, STOP and report blocked.
- Overlap validation: Nasdaq Opens vs fwd-file Opens on the Nov 6–8
  overlap must agree within 0.1% (pilot NVDA: closes 1029/1029 to the
  cent, Opens 19/22 to the cent with the rest sub-cent rounding).
- Raw Open + raw Close from the SAME vendor (Nasdaq) for execution;
  adjusted series only for return computation (see Execution prices).
- **Amendment (2026-12-10, data-validation stage, before any simulation
  result): basis alignment.** The full 54-name pull found Nasdaq's
  closes do NOT match the archive's raw closes for 6 names, because
  Nasdaq's series is adjusted for corporate actions the archive leaves
  raw: SNDK (Nasdaq close = archive × 0.125 exactly, constant — the
  archive's prices are the real traded prices, $36 on 2025-02-13);
  WDC (×1.0130 constant Oct 2022 → Feb 21 2025, the SNDK spin-off,
  then 1.0000); GE (×1.004 → ×1.035 drifting Oct 2022 → Apr 1 2024,
  the Vernova spin-off, then 1.0000); WULF (0.992–1.0075 on 88 scattered
  days); CLS (3 isolated days, 1.008–1.034); JNJ (1 day, 2023-08-23,
  Kenvue exchange offer, 0.9919). The QQQ/SCHD/XLE fetches failed on
  the stocks endpoint (ETFs return nothing there) and succeed on the
  etf endpoint with 0 close mismatches. Method (mechanical, no per-name
  judgment): for every name and date, basis ratio b(t) =
  archive_Close(t) / Nasdaq_Close(t); the archive-basis open is
  Nasdaq_Open(t) × b(t). This puts the vendor Open on exactly the
  archive's Close basis by construction. b(t) is a corporate-action
  basis ratio (public ex-date information), not a price signal; on
  constant-ratio stretches b(t) = b(t−1). Validation: the aligned open
  must lie inside the archive's [Low, High] for that date (±1%
  tolerance); violations fall back to close t+1 execution for trades on
  that date and are listed. Script: `files/test-93-align-opens.py`;
  output: `files/test-93-opens-aligned.csv` +
  `files/test-93-opens-alignment-report.json`. The raw Nasdaq Opens
  remain in `files/test-93-opens-nasdaq.csv` as the audit trail.

## Gates (run before any verdict is computed)

1. **Control gates** (same as #92): `stance_check` must pass and CTRL
   must reproduce `build_panels`' own no-sentiment grades. Otherwise
   STOP, report blocked.
2. **Fidelity gate:** arm-A grades must match `grade_actions_daily.json`
   on the archived span (2022-10-03 → 2026-12-03, 54 names). Proceed
   ONLY if mismatches are < 0.1% of cells AND every mismatch is
   attributable to a documented post-Dec-4 data addition. Otherwise STOP
   and report blocked.
3. **Motivating-case sanity check:** the recomputation must reproduce
   SNDK on 2026-12-08: arm A A+ → B, technical stance 0 → -1, arm-B
   grade still A/A+, conviction ≈ 2.59. If not reproduced, STOP.
4. **Open-data gate** (see Data fix above): reconciliation per name;
   > 3 failing names → STOP.

## Measurements

### Primary — paired full-system simulation (Option 1)

For each arm, simulate the portfolio above over the full span at each
cost level (0/5/10/25 bps). Report per arm per cost: total return, CAGR,
net Sharpe, Sortino, max drawdown, Calmar, volatility, exposure
(time-in-market, % of days with any stock position; and mean % invested
in stocks), turnover (Σ|Δweights| per year and round trips/year), number
of trades, number of veto-driven exits (arm A only: exits where the veto
bound, i.e. arm-A grade B while arm-B grade A/A+).

**Primary comparison:** paired daily return spread, veto-on minus
veto-off, net of 10 bps costs. Report the mean spread (annualized),
Newey–West SE (lag 10, frozen), t-statistic, and a block-bootstrap 95%
CI (10-day blocks, 2,000 replications, frozen). Secondary pairwise
spreads: soft − veto-on, soft − veto-off, same statistics. Deflated
Sharpe of each spread (trials = 3 arm comparisons). Holm correction
across the three pairwise comparisons for the headline t-tests.

**Benchmarks (in-run, same span):** QQQ buy-and-hold and SPY
buy-and-hold, total return / Sharpe / maxDD. These are references, not
comparators for the veto verdict.

**Split-sample stability:** 2022-10-03–2024-12-31 vs
2025-01-01–2026-12-09. Report the paired spread mean and sign in each
half. A verdict requires the same sign in both halves.

**Close-t+1 execution sensitivity:** on the Nov–Dec 2026 overlap where
both Open and Close execution exist, re-run the primary comparison with
close t+1 fills and report how much the verdict moves. (The full-span
close-t+1 run is also reported as a secondary sensitivity.)

### Veto-exit counterfactual (Ani's destination question, portfolio level)

Log every veto-driven exit in the arm-A simulation (a name sold because
the veto capped it at B while its conviction grade was A/A+). For each,
compute over the 20 sessions after the exit open: the exited name's
forward return (what holding would have done, open t+1 → close t+20)
vs the return the portfolio actually earned on that notional over the
same window (proceeds reinvested per the rule). Report mean/median of
(reinvestment − hold), win rate, n. This is descriptive evidence for
whether veto exits, reinvested per the rule, beat holding — the
portfolio-level answer to the destination question.

### Panel regression diagnostic (Option 2)

Sample: all name-days, 2022-10-03 → 2026-12-09, the 51 single stocks
(excl. QQQ/SCHD/XLE). Dependent: forward market-adjusted return over
h ∈ {1, 5, 10, 20} sessions (name Adj Close return minus QQQ return
over the same window; SPY-adjusted as second spec). Regressors:
veto-binding dummy (arm-A grade B while arm-B grade A/A+), conviction
(arm-B conviction), analyst stance dummies (fundamental/technical/
sentiment/value −1 indicators), controls (trailing 20-session return,
trailing 20-session volatility). Estimators: Fama–MacBeth (daily
cross-sectional OLS, Newey–West SE on the slope time series with h−1
lags) as headline; pooled OLS with two-way clustering (ticker + date,
Cameron–Gelbach–Miller) as second spec; flag any disagreement.
Heterogeneity: veto effect by dissenting analyst (interactions with the
lone-bearish source) and by conviction tercile. Primary horizon = 10d;
other horizons descriptive with Holm across the 4 horizons. Identification
note (registered): the veto dummy is collinear with "any −1" — the
stance dummies + conviction are what separate the cap from the analyst's
information; the reported veto coefficient is the cap effect net of the
analyst's stance.

## Verdict bars (frozen)

- **Veto HELPS** iff, at 10 bps: paired spread (veto-on − veto-off)
  has Newey–West t ≥ 2 AND the block-bootstrap 95% CI excludes 0 AND
  the spread has the same sign in both split-sample halves AND net
  Sharpe(veto-on) ≥ net Sharpe(veto-off).
- **Veto HURTS** iff the symmetric conditions hold with t ≤ −2 and
  Sharpe(veto-on) < Sharpe(veto-off).
- **Otherwise NO EVIDENCE** the veto helps as a portfolio rule. This is
  the honest conclusion when the paired spread is indistinguishable from
  zero after costs — NOT "inconclusive, test more events". The event
  study's power problem does not transfer: ~1,000 paired days is the
  measurement, and a null there means the veto's portfolio effect is
  below the resolution of the best available design.
- **Soft veto:** HELPS vs veto-on iff spread(soft − veto-on) passes the
  same bars; HELPS vs veto-off iff spread(soft − veto-off) passes them.
- **Recommendation:** keep the veto / soften to the tested soft version /
  drop it, following the three pairwise verdicts. If veto-on vs veto-off
  is NO EVIDENCE and soft vs veto-on is NO EVIDENCE, the recommendation
  is KEEP — a live rule is not changed without evidence, and "keep" is
  recorded as a default, not a vindication. Any adoption is Ani's
  separate decision — this test changes nothing live.

## Known limitations (registered in advance)

- The simulated system is grade-gated only (see Scope): it omits the
  live zone/trendline entry legs, #59 ranking, catalyst guard, and the
  standalone risk-transfer destination spec. The verdict is about the
  veto as a grade rule inside a grade-driven portfolio, not about the
  veto inside the full live stack.
- Next-open fills assume execution at the printed (adjusted) open; the
  only friction modelled is the cost grid. Gap risk beyond the open is
  unmodelled; the close-t+1 sensitivity bounds the execution assumption.
- The bars are final revised Yahoo bars (archive) + Nasdaq historical
  bars (opens) — the same caveat carried by every backtest in this book;
  nothing in the run may use information from after the simulated date.
- The panel machinery's point-in-time discipline is inherited from
  #41/#46 (validated at resets; daily fidelity checked by gate 2).
- tone_expiry HARD is NOT applied (as in #41/#46 — a recorded deviation
  carried into live use).
- SNDK's price history starts 2025-02-13; names contribute only where
  their data exists.
- The soft-veto arm is ONE specific definition (lone → A, ≥2 → B), not
  the only possible softening. A pass for arm C is evidence for this
  definition, not for softening in general.
- The panel regression's effective N is closer to the number of days
  than to the number of name-days (same-date correlation); two-way
  clustering and Fama–MacBeth are the guards, not cures.
- The Nasdaq.com endpoint is unofficial and can change or rate-limit
  without notice; the reconciled Open series is frozen in
  `files/test-93-opens-nasdaq.csv` so the run is reproducible from local
  files.

## Run artifacts

- Script: `files/test-93-technical-veto-simulation.py`
- Open fetch: `files/test-93-fetch-opens.py`
- Open series: `files/test-93-opens-nasdaq.csv`
- Open reconciliation: `files/test-93-opens-reconciliation.json`
- Pre-registration: `files/test-93-technical-veto-registration.md` (this file)
- Results: `files/test-93-technical-veto-results.md`
- Results (machine-readable): `files/test-93-technical-veto-results.json`
- Register entry: `files/experiment-register.md`, `### #93` section
