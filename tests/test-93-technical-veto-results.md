# Test #93 — Technical-analyst veto: the decisive paired simulation. RESULTS

Run 2026-12-10. Pre-registration: `test-93-technical-veto-registration.md`.
Script: `test-93-technical-veto-simulation.py`. Machine-readable results:
`test-93-technical-veto-results.json`. NOTHING live was changed.

## Verdict (against the frozen bars)

**NO EVIDENCE the veto helps as a portfolio rule — and it does not meet the
HURTS bar either. Pre-registered recommendation: KEEP the veto (as a
default, not a vindication).**

- **Veto HELPS** required: paired spread (veto-on − veto-off) at 10 bps
  with Newey–West t ≥ 2, bootstrap 95% CI excluding 0, same sign in both
  split-sample halves, and net Sharpe(veto-on) ≥ net Sharpe(veto-off).
  Actual: t = −0.82 (wrong sign), CI includes 0, split signs opposite
  (+3.38pp/yr in 2022–24 vs −11.01pp/yr in 2025–26), Sharpe 1.15 < 1.28.
  Fails all four conditions.
- **Veto HURTS** required the symmetric conditions with t ≤ −2. Actual
  t = −0.82, CI includes 0, split signs opposite. Fails three of four
  (only the Sharpe condition holds). So the veto is not proven harmful
  either.
- **Soft veto** vs veto-on: +3.05pp/yr, t = +0.77, CI includes 0, split
  signs opposite — does not pass the HELPS bars. Soft vs veto-off:
  −0.23pp/yr, t = −0.55 — no difference. The soft veto is statistically
  indistinguishable from no veto at portfolio level (a lone-bearish cap
  at A still keeps the name in the pool; only the ≥2-bearish cap bites).

Per the frozen rule, a live rule is not changed without evidence, so the
recommendation is KEEP. **But read the directional evidence below before
treating KEEP as a vindication** — every measurement points the same way
(against the veto) even though none of them clears the significance bars.
Adoption of any change is Ani's separate decision.

## Gates — all pass

- Control gates: stance_check True, ctrl_match True.
- Arm A == production C5-V3 grades (exact).
- Fidelity: arm-A grades match `grade_actions_daily.json` on the archived
  span, **56,538/56,538 cells, 0 mismatches**.
- SNDK Dec 8 reproduces: arm A A+ → B, technical 0 → −1, arm-B still A+,
  conviction 2.57.
- Open-data gate: 54,354 aligned opens, 0 fetch failures, 6 validation
  violations (all fall back to close t+1 execution for trades on those
  dates — see Data fix).

## Primary — paired full-system simulation

Grade-gated equal-weight rotation portfolio, frozen 54-name panel,
2022-10-03 → 2026-12-09 (1,051 sessions), max 20%/name, remainder in
QQQ, rebalance only on pool-membership or brake-state change, next
adjusted open, live brake (QQQ below 200-day SMA or VIX ≥ 30 — on for
162/1,051 sessions, 15.4%). Only the veto differs between arms.

### Per-arm results at 10 bps (primary cost)

| Arm | Total | CAGR | Sharpe | Sortino | MaxDD | Calmar | Vol | Turnover/yr | Trades | Rebal | Mean % in stocks |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A veto-on | +384.0% | 46.0% | 1.150 | 1.107 | −57.5% | 0.80 | 39.9% | 34.1 | 2,848 | 371 | 83.2% |
| B veto-off | +469.3% | 51.8% | 1.282 | 1.243 | −52.1% | 0.99 | 38.3% | 28.4 | 3,629 | 375 | 84.6% |
| C soft veto | +463.3% | 51.4% | 1.274 | 1.237 | −52.7% | 0.98 | 38.4% | 28.9 | 3,643 | 378 | 84.6% |

Benchmarks (same span): QQQ +144.7% (Sharpe 1.092, maxDD −22.8%), SPY
+108.2% (Sharpe 1.177, maxDD −18.8%). All three arms beat both
benchmarks on total return; all three have far deeper drawdowns (the
grade portfolio is concentrated in high-beta names).

Veto-on is worst on **every** metric: total return (−85pp vs veto-off),
CAGR, Sharpe, Sortino, maxDD, Calmar, and turnover (34.1 vs 28.4 — the
smaller pool means larger positions per name, so each rebalance moves
more weight). Veto-off has 50 veto-driven exits in arm A (names sold
because the veto capped them at B while conviction said A/A+).

### Paired spreads (10 bps, Newey–West lag 10 + 10-day block bootstrap, 2,000 reps)

| Spread | Mean (pp/yr) | NW t | p (2-sided) | p (Holm) | Bootstrap 95% CI | Split 2022–24 | Split 2025–26 | Spread Sharpe | Deflated Sharpe* |
|---|---|---|---|---|---|---|---|---|---|
| A−B veto-on − veto-off | −3.28 | −0.82 | 0.411 | 1.000 | [−10.1, +5.0] pp/yr | +3.38 | −11.01 | −0.364 | 0.00 |
| C−A soft − veto-on | +3.05 | +0.77 | 0.439 | 0.878 | [−5.0, +10.1] pp/yr | −3.40 | +10.54 | +0.340 | 1.00 |
| C−B soft − veto-off | −0.23 | −0.55 | 0.586 | 0.586 | [−0.0, +0.0] pp/yr | −0.02 | −0.47 | −0.272 | 0.00 |

\* Deflated Sharpe uses Bailey & López de Prado's iid-based variance of
the Sharpe, which understates the standard error here: the daily spread
is zero on most days and jumps on rebalance days (highly non-normal and
autocorrelated), so the DSR values (0.00 / 1.00 / 0.00) are inconsistent
with the Newey–West t-statistics and are reported only for completeness.
The NW t and the block-bootstrap CI govern; neither supports a verdict.

### Cost grid — A−B spread (veto-on minus veto-off)

| Cost (one-way) | Mean (pp/yr) | NW t | Bootstrap 95% CI |
|---|---|---|---|
| 0 bps | −2.71 | −0.68 | includes 0 |
| 5 bps | −3.00 | −0.75 | includes 0 |
| 10 bps | −3.28 | −0.82 | includes 0 |
| 25 bps | −4.13 | −1.03 | includes 0 |

Same sign, same conclusion at every cost — no flip point. The veto-on
disadvantage widens slightly with costs.

### Close-t+1 execution sensitivity (10 bps)

| Arm | Total (close t+1) | Total (next open) |
|---|---|---|
| A veto-on | +340.6% | +384.0% |
| B veto-off | +424.3% | +469.3% |
| C soft veto | +420.7% | +463.3% |

Same ordering under both execution modes — the verdict does not move
with the execution assumption. (Next-open execution is worth ~40pp over
close-t+1 for every arm, i.e. the overnight gap is positive on average
for this portfolio; that is a property of the system, not of the veto.)

## Veto-exit counterfactual (Ani's destination question, portfolio level)

50 veto-driven exits in the arm-A simulation (a held name sold because
the veto capped it at B while conviction said A/A+). Over the 20 sessions
after the exit open: the exited names fell −1.43% on average (holding
would have lost), the reinvested proceeds earned +0.12% — a mean
advantage of **+1.55pp** for exiting. But the median is **−0.39pp** and
the win rate is **48%** — the average exit did not help; the mean is
carried by a few avoided losers. Descriptive only (no significance bar
was frozen for this): it says veto exits, reinvested per the rule, were
about a coin flip, slightly better on average — consistent with #92's
direction (vetoed names fell) but weak, and it does not rescue the
portfolio-level result.

## Panel regression diagnostic (Option 2)

All name-days, 51 single stocks, 2022-10-03 → 2026-12-09. Dependent:
forward market-adjusted return (name minus QQQ) over h sessions.
Regressors: veto-binding dummy (arm-A grade B while arm-B grade A/A+),
conviction, analyst stance dummies, trailing-20d momentum and volatility.
Fama–MacBeth (headline) + pooled OLS with two-way clustering (ticker +
date) — the two estimators agree at every horizon.

| Horizon | n | FM veto coef | FM t | Pooled veto coef | Pooled t |
|---|---|---|---|---|---|
| 1d | 50,233 | +0.07pp | +1.15 | +0.04pp | +0.66 |
| 5d | 50,029 | +0.29pp | +1.28 | +0.33pp | +1.23 |
| 10d | 49,774 | +0.48pp | +1.11 | +0.61pp | +1.16 |
| 20d | 49,264 | +0.89pp | +1.28 | +0.57pp | +0.51 |

The veto coefficient is **positive at every horizon with both
estimators** — veto-bound names subsequently OUTPERFORMED comparable
names by ~0.5pp at 10 sessions after controlling for conviction and
analyst stances. That is the opposite of what the veto is supposed to
do: the cap removes names that then do better. But none of the
coefficients is significant (t ≈ 1.1–1.3), so this is directional
evidence only, not a finding.

Two contrasts worth noting:

- **Conviction itself works.** The conviction coefficient is positive
  and significant (h10 t = 2.72, h20 t = 3.03). The continuous score
  predicts returns; the binary cap on top of it does not add value.
- **Heterogeneity (h10, FM):** no dissenting analyst's veto helps
  significantly — technical lone veto +0.37pp (t = 0.81), fundamental
  +0.30pp (t = 0.98), sentiment −0.07pp (t = −0.41), value −0.00pp
  (t = −0.61), multi-bearish −0.06pp (t = −0.65). By conviction
  tercile: low −0.01pp (t = −1.01), mid +0.02pp (t = 0.57), high
  +0.46pp (t = 1.07) — the veto costs most exactly where conviction
  is highest, which is the SNDK pattern (conviction 2.57, capped at B).
  Again, none significant.

## Data fix (Option 5) — what was built

- No Tiingo token is on file in the trading workspace (Tiingo was only
  ever discussed as a $39/mo option Ani has not approved), so Opens come
  from the Nasdaq.com unofficial historical endpoint (no account, no
  sign-up). 54 tickers, one request each, 2022-10-03 → latest.
- **Reconciliation finding (diagnosed before any simulation):** Nasdaq's
  closes do NOT match the frozen archive's raw closes for 6 names,
  because Nasdaq's series is adjusted for corporate actions the archive
  leaves raw: SNDK (Nasdaq close = archive × 0.125 exactly — the
  archive's prices are the real traded prices, $36 on 2025-02-13);
  WDC (×1.0130 constant Oct 2022 → Feb 21 2025, the SNDK spin-off, then
  1.0000); GE (×1.004 → ×1.035 drifting Oct 2022 → Apr 1 2024, the
  Vernova spin-off, then 1.0000); WULF (0.992–1.0075 on 88 scattered
  days); CLS (3 isolated days, 1.008–1.034); JNJ (1 day, 2023-08-23,
  Kenvue exchange offer, 0.9919). QQQ/SCHD/XLE return nothing on the
  stocks endpoint and succeed on the etf endpoint with 0 close
  mismatches.
- **Method (mechanical, no per-name judgment):** basis ratio b(t) =
  archive_Close(t) / Nasdaq_Close(t); the archive-basis open is
  Nasdaq_Open(t) × b(t). 54,354 aligned opens, 0 fetch failures.
  Validation: the aligned open must lie inside the archive's [Low, High]
  for that date (±1% tolerance) — 6 violations total (WULF 2023-01-03;
  PLTR, JNJ, LLY on 2023-01-24 — the NYSE opening-auction glitch day;
  CLS 2024-05-17; JNJ 2023-08-23). Those 6 dates fall back to close t+1
  execution. The raw Nasdaq Opens remain in
  `test-93-opens-nasdaq.csv` as the audit trail.
- Adjusted opens for execution: adj_open(t) = archive-basis open ×
  (AdjClose(t)/Close(t)), so all prices sit on one adjusted basis.

## Reading the verdict honestly

The pre-registered bars were set to require strong evidence before
changing a live rule, and they were not cleared — so the formal verdict
is NO EVIDENCE and the recommendation is KEEP as a default. That is the
disciplined answer, and it is what the registration demands.

The directional evidence, however, is unanimous and worth stating
plainly:

1. Veto-on is worst on every portfolio metric at every cost.
2. The paired spread is negative at every cost (−2.71 to −4.13pp/yr).
3. The panel point estimates are positive (veto-bound names outperform)
   at every horizon with both estimators.
4. The soft veto — which removes exactly the pathology Ani complained
   about (a lone technical flip moving the grade a full letter) while
   keeping a cap for ≥2 bearish analysts — matches veto-off's
   performance (+463% vs +469% total, Sharpe 1.274 vs 1.282) and is
   statistically indistinguishable from it.

None of those four is significant on its own. Together they are the
pattern you would expect if the veto is a small drag rather than a
safety feature. The test cannot prove that — the paired spread's t is
−0.82 and the split-sample signs disagree, so the honest statement is
that the veto's portfolio effect is below this design's resolution and
leans negative. If Ani wants to change the rule, the evidence supports
softening (the tested soft definition) over dropping it outright,
because soft ≈ veto-off in outcomes while keeping the multi-bearish
guardrail — but that would be a judgment call, not a verdict of this
test.

## Known limitations (as registered)

- The simulated system is grade-gated only: it omits the live
  zone/trendline entry legs, #59 ranking, catalyst guard, and the
  standalone risk-transfer destination spec. The verdict is about the
  veto as a grade rule inside a grade-driven portfolio, not about the
  veto inside the full live stack.
- Next-open fills assume execution at the printed (adjusted) open; the
  only friction modelled is the cost grid. The close-t+1 sensitivity
  shows the verdict does not depend on the execution mode.
- The bars are final revised Yahoo bars (archive) + Nasdaq historical
  bars (opens); nothing in the run used information from after the
  simulated date.
- The panel machinery's point-in-time discipline is inherited from
  #41/#46; tone_expiry HARD is NOT applied (recorded deviation).
- The soft-veto arm is ONE specific definition (lone → A, ≥2 → B), not
  the only possible softening.
- The panel regression's effective N is closer to the number of days
  than to the number of name-days; two-way clustering and Fama–MacBeth
  are the guards, not cures.
- The Nasdaq.com endpoint is unofficial and can change or rate-limit
  without notice; the reconciled Open series is frozen in
  `test-93-opens-aligned.csv` so the run is reproducible from local files.
- The Deflated Sharpe values are computed with Bailey & López de
  Prado's iid-based variance and are inconsistent with the Newey–West
  inference for this spread (see the table note); they do not drive the
  verdict.

## Files

- `test-93-technical-veto-registration.md` (pre-registration)
- `test-93-technical-veto-simulation.py` (implementation)
- `test-93-technical-veto-results.json` (machine-readable results)
- `test-93-technical-veto-results.md` (this file)
- `test-93-fetch-opens.py`, `test-93-opens-nasdaq.csv` (raw Open pull)
- `test-93-align-opens.py`, `test-93-opens-aligned.csv`,
  `test-93-opens-alignment-report.json` (basis-aligned execution series)
- `test-93-diagnose-mismatch.py`, `test-93-nasdaq-diagnosis.json`
  (reconciliation diagnosis)
- Register entry: `experiment-register.md`, `### #93` section
