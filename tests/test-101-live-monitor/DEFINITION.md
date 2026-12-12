# Test #101 live monitor — NEW (adopted) grade vs OLD (control)

**Status: LOGGING, from Dec 10, 2026. Logging only — it changes nothing live.**

## What happened

Test #101's verdict (2026-12-10) was **DO NOT ADOPT**: the repair beat the
live rule by +134.86pp at 10 bps in the paired backtest, but the paired
spread was not significant (NW t = +0.61, p = 0.54) and pool quality did
not improve (+3.00% vs +3.03% forward 20d). On 2026-12-10 Ani overruled
the verdict and adopted the #101 repair **live**. This monitor is the
forward check on that decision: it runs the adopted repair (NEW) and the
pre-adoption rule (OLD) as two paper arms on identical mechanics and logs
the paired spread daily, so a live failure can be caught and reverted on
evidence instead of on a hunch. The monitor never changes live grade
logic, the dashboard, or any alert — a revert recommendation is Ani's
decision to act on.

## The arms (identical sim — the paired spread measures the GRADE RULE ONLY)

- **NEW — the adopted #101 repair.** Pool = top 10 eligible names by
  candidate (technical-removed) conviction at the signal close, conviction
  > 0. Builders excluded (IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ,
  COHR). Eligible = 45 names on the live 56-name universe (43 on the
  backtest's 54-name panel; AMZN/NFLX are eligible — they pass the group
  gate, which is defined by group, not by a frozen name list).
- **OLD — the pre-adoption live rule (control).** Soft veto, all five
  analysts, A/A+ pool + top-20 conviction guard. Frozen in
  `files/test-101-grade-repair/candidate_grades.py` `current_grades()`.

Sim, both arms (the #101 backtest's `simulate()`, per session):
equal-weight rotation, max 20%/name, remainder QQQ, rebalance only on
pool-membership or brake-state change at the NEXT adjusted open; live
brake (QQQ raw close below its 200-day SMA or VIX close ≥ 30 at the
signal close → park in QQQ); costs 10 bps one-way (the backtest's
primary); $10,000 notional per arm; inception at the Dec 9, 2026 close
(both arms in QQQ); first session Dec 10, 2026. No close-reset — shares
persist across sessions, exactly as the backtest holds them.

## What it logs (in this folder)

- `ledger.csv` — one row per session: signal date, brake, both pools,
  both arms' values and day returns, the paired spread (NEW − OLD),
  running cumulative returns and the spread in pp, drawdowns, costs,
  QQQ/SPY cumulative benchmarks, actions, notes.
- `monitor101_state.md` — regenerated every run: running paired-spread
  statistics (mean, Newey–West t lag 10, block-bootstrap 95% CI),
  per-arm totals / Sharpe / MaxDD, revert and watch status, read dates.
- `signal101_log.csv` — one row per signal date once 20 sessions have
  matured: the per-date 20d forward market-adj spreads — NEW
  conviction-quartile spread (eligible universe) and OLD A/A+ minus C
  bucket spread — plus each pool's 20d forward mean return (legs d/e/f
  of the #101 bar, forward). First matured signal date: Dec 9, 2026 →
  Jan 8, 2027. Rows are frozen at maturity.
- `status.json` — machine state (holdings per arm, pending target,
  adoption flag, revert/watch flags, data status).
- `log.md` — append-only run log.

## Fidelity gates (a mismatch is a data flag, never silently reconciled)

1. **Adoption check.** The recomputed NEW (candidate) letters for the
   snapshot's latest close must match `grades.json` `daily_grades`
   exactly (0 letter mismatches, max |conviction| diff ≤ 0.001) AND the
   snapshot must be final for that close (generated after 16:00 ET on
   the close date). Until it passes, `adoption_live` stays false and NO
   session is processed — the monitor waits for the adoption to be
   reflected in the live snapshot. (A midday snapshot built from a
   partial bar must never confirm adoption or process a session:
   `grades.json` was generated 09:34 ET on 2026-12-10 from a partial
   bar — the Dec 10 QQQ bar then had volume ~5.0M vs a full session's
   ~40M. That is a live-snapshot issue, not a monitor issue; the
   monitor's finality guard exists because of it.)
2. **Stored-vs-fresh pending pools.** The pending target (set at the end
   of the previous run) is re-derived from the fresh rebuild; on a
   mismatch the STORED pools are used (point-in-time discipline) and the
   break is logged prominently. (Tone-layer restatements are the known
   cause: the Dec 9 pools stored at initialisation were computed from
   the tone layer as of Dec 10 midday; a Dec 9-reaction release scored
   after Dec 9's snapshot would restate them.)
3. **Control gates.** `completed_from_panels` `stance_check` and
   `ctrl_match` must both pass, else the run aborts with no writes.

## Read schedule (frozen)

- **First read: 30 sessions, Mon 2027-01-25 — STATUS ONLY, no verdict.**
  Running totals, paired spread, signal legs on matured dates.
- **Revert-eligible read: 60 sessions, Tue 2027-03-09.**
- **Full read: 120 sessions, Thu 2027-06-03.**

## Revert condition (frozen)

At **≥ 60 sessions**, the monitor flags **REVERT RECOMMENDED** iff
either leg holds:

- (a) the cumulative total-return gap (NEW − OLD) is **≤ −10pp**, or
- (b) the paired daily spread Newey–West t (lag 10) is **≤ −2**.

A trigger is a recommendation only — it is recorded in `status.json`,
`monitor101_state.md`, and the nightly improvement log, and surfaced in
the chat summary. The revert itself is Ani's decision; this monitor
never executes it and never changes live grade logic. The monitor keeps
logging after a trigger (the record continues).

Before 60 sessions there is **no verdict**. An early warning (WATCH) is
raised at ≥ 10 sessions if the gap is ≤ −5pp or NEW's MaxDD is ≥ 5pp
worse than OLD's — a warning that extends the read, never a revert.

## Power caveat (read this before judging the monitor)

At the backtest's observed paired spread (+0.0139%/day, NW SE
0.0227%/day, n = 1,050), a t of 2 needs ~11,000 sessions. The revert
bar is therefore deliberately a **large-failure bar**: it fires only on
a clear live breakdown (a −10pp gap over 60 sessions is ≈ −0.17%/day,
roughly 12× the backtest's positive mean in the other direction), not
on noise. A small negative drift over 60 sessions is a warning, not a
revert. Likewise the signal legs need ~590 matured dates for p < 0.05
at the backtest's effect size — the 60- and 120-session reads report
their direction and magnitude, not a significance verdict. The monitor
is a falsification check for a large live failure, not a significance
test. If Ani wants a significance verdict on the live data, the only
honest paths are a much longer horizon or accepting that the backtest's
insignificance stands.

## What it never does

- Never writes outside this folder. Never touches `completed_grades.py`,
  `grades.json`, the dashboard, any cron body (other than the one
  logging-duty line that schedules this script), any live signal, alert,
  or trading rule. Never places a trade or moves money. Never re-opens
  the #101 bar: a forward pass would be a proposal to Ani, not an
  adoption, and a forward failure does not retroactively change the
  backtest verdict.

## Verification (2026-12-10, at build)

- Grade path: panel rebuild + `completed_from_panels` under plain
  `python3` in ~10s; control gates pass; recomputed OLD (CUR) matches
  `grades.json` with 0 letter mismatches (max |conv| diff 0.0005).
- Dec 9 signal pools (stored as pending): NEW 10 (AMAT, CLS, ETN,
  GOOGL, META, MU, ORCL, SNDK, STX, WDC), OLD 8 (CLS, CRWV, KO, META,
  MU, NVDA, ORCL, SNDK); brake ON (QQQ $653.69 < 200-day $685.88) — so
  the Dec 10 session parks both arms in QQQ and its paired spread is 0
  by construction.
- Session step: `process_arm` verified against an independent hand
  computation on two historical sessions (REBALANCE Nov 13, HOLD
  Nov 16) — day returns, costs and values match to < 1e-9.
- Signal fill: smoke-tested on historical signal dates Nov 9/10 — rows
  compute (quartile spreads +2.0%/+1.0%, bucket spreads +2.8%/+6.2%).
- Initialisation (Dec 10, 12:39 ET): inception row written, both arms
  15.2978 shares QQQ ($10,000 at the Dec 9 close). Adoption NOT yet
  reflected in the live snapshot (15 letter mismatches vs the candidate
  — the snapshot still carries the old rule; max |conv| diff 1.2437) and
  the snapshot is not final for Dec 10, so the Dec 10 session correctly
  deferred. First live session processes in the nightly improvement run
  once the 16:10 snapshot reflects the adoption.

## Run

Wired into the daily-system-improvement job's logging duties (step 5):
`python3 files/test-101-live-monitor/monitor101_update.py` (from the
goal workspace). `--dry-run` verifies the grade path and fidelity
checks without writing anything.
