# Test #101 live monitor — NEW (adopted) grade vs OLD (control)

Logging only. The adopted #101 repair (NEW) vs the pre-adoption
live rule (OLD), identical sim mechanics, $10,000 notional each,
inception Dec 9, 2026 close, first session Dec 10, 2026.

Sessions logged: **2**
Adoption live in snapshot: **True** (first live: 2026-12-09)
Revert status: **none**
Watch status: **none**

## Running paired spread (NEW - OLD)

- Cumulative total return: NEW **-2.01%** vs OLD **-2.01%** — gap **+0.00pp**
- Paired daily spread: mean n/a (n < 10)
- NW t (lag 10): n/a (n < 10)
- Bootstrap 95% CI (daily spread): n/a (n < 10)
- Sharpe: NEW nan vs OLD nan
- Max drawdown: NEW -3.23% vs OLD -3.23%

## Read schedule (frozen)

- First read: 30 sessions, Mon 2027-01-25 — STATUS ONLY, no verdict.
- Revert-eligible read: 60 sessions, Tue 2027-03-09.
- Full read: 120 sessions, Thu 2027-06-03.

## Revert condition (frozen)

At >= 60 sessions, REVERT RECOMMENDED iff either: (a) cumulative total-return gap (NEW - OLD) <= -10pp, or (b) paired daily spread NW t (lag 10) <= -2.0. A trigger is a recommendation only — the revert itself is Ani's decision; this monitor never changes live grade logic. Before 60 sessions there is no verdict: a gap <= -5pp or a NEW MaxDD >= 5pp worse than OLD only raises WATCH.

## Power caveat (honest)

At the backtest's observed paired spread (+0.0139%/day, NW SE 0.0227%/day, n=1,050), a t of 2 needs ~11,000 sessions. The revert bar is therefore deliberately a LARGE-failure bar: it fires only on a clear live breakdown, not on noise. A small negative drift over 60 sessions is a warning that extends the read, not a revert. The signal legs (20d conviction-quartile spread, pool quality) are logged in signal101_log.csv for the read; they are not part of the revert trigger.

Last run: 2026-12-11T22:16:40.349604-05:00
Last processed date: 2026-12-11
Data status: ok
