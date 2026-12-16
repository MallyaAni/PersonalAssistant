# Test #128 registration — A/A+ breakout buy vs wait-for-dip (2026-12-16)

Trigger: Ani pattern complaint Dec 16, 2026 — Buddy said no-buy CLS (A+, ~$203
Dec 15, near resistance) like SNDK Dec 15; CLS closed Dec 16 $230.11, +13.1%.
Question: for A/A+ names, does buying a confirmed breakout beat waiting for a
dip, or is "don't chase, wait for support" the better live rule?

## Definitions (fixed before running)
- Universe: daily completed grades universe (grade_actions_daily.json),
  sessions 2022-10-03..2026-12-16. ETFs QQQ/SCHD/XLE excluded as events.
- Event day t: grade at t-1 is A or A+ (known before t), close_t above the
  highest close of prior 20 sessions (resistance-zone-top proxy; historical
  zones are not archived point-in-time, so this proxy is named as a limit),
  volume_t > 1.2x mean volume of prior 20 sessions.
- Non-overlap: per ticker, skip events within 20 sessions of a prior event.
- Arm 1 BREAKOUT: buy close_t. Arm 2 WAIT-DIP: within t+1..t+10, first close
  at or below the breakout level (prior-20 high) fills at that close; no fill
  = cash, 0% (paired, same events). Also report dip arm conditional on fill.
- Outcome: return to close at t+20 (both arms, paired), plus t+5/t+10 for
  breakout arm; worst close-to-entry drawdown within t+1..t+20.
- Costs: 0.10% subtracted from each filled entry.
- Dumb baselines: QQQ return t..t+20 on same event dates; all A/A+ grade days
  (t-1 grade A/A+, non-event) 20-session forward return.

## Bars (all must pass to recommend a live rule change)
1. n events >= 50.
2. Breakout mean 20d return > wait-dip paired mean AND > QQQ same-date mean.
3. Breakout median 20d > 0 and win rate > 50%.
4. Breakout mean worst drawdown no worse than wait-dip by > 2pp.
5. Sign of (breakout - wait-dip) mean spread positive in both time halves.

Fail = this formulation fails; live rule unchanged, Ani decides adoption.
No threshold edits after seeing results; any edit = new registration.
