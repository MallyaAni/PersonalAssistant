# Test #150: conjunction entry — level alone vs level + trend / VWAP reclaim / grade

Registered 2026-12-29 (ET), before run. Paper only, nothing live changes.
Ani's correction to #147: a level touch alone, without trend/context
conjunction, is not an intelligent entry rule. This tests whether adding
confirmation/selection conjunctions beats level alone.

## Question
Same stock, same date, decision at prior close: does requiring confirmation
after a prior-day-low touch (or an A/A+ grade gate) beat buying the touch
itself, after missed fills are counted?

## Sample / method (identical to #147)
Exactly the #147 stock-dates (rows.csv: 3,510 stock-dates, 65 tickers,
54 dates), anchored to its open/pdl/+5-session horizon close. Yahoo 5m
bars refetched and filtered to those stock-dates; finished bars only;
fill = next finished bar's open; no trigger by 15:50 ET = missed fill,
cash return 0 to horizon (opportunity cost counted, never dropped).
Return entry->close +5 sessions minus 0.05% cost per filled arm.
Count dates, not rows.

## Arms
- A OPEN: #147 open arm (reference).
- B LEVEL: #147 level arm — first finished 5m bar low <= prior-day low,
  fill next bar open. Baseline every conjunction must beat.
- C LEVEL+TREND: level touch first; then first finished 15m bar after the
  touch bar with 9EMA>21EMA and both rising vs prior 15m bar (Ani's
  trend-change definition, EMAs on session 15m closes as in #147 arm C);
  fill next 5m open after that 15m close. No confirmation by 15:50 = missed.
- D LEVEL+VWAP: level touch first; then first finished 5m bar after the
  touch bar closing above session VWAP through that bar (reclaim);
  fill next bar open. No reclaim by 15:50 = missed.
- E LEVEL+GRADE: level touch, but only if uniform current-formula grade
  (with-tone backfill, latest reset strictly before entry date) is A or A+.
  Non-A/A+ or missing grade = no entry, cash (counted on full sample).
  Conditional A/A+ subset also reported, not the bar.
- F LEVEL+ALL: grade gate (E) + touch + both trend-change (C) and VWAP
  reclaim (D) confirmed after touch, either order; fill next 5m open
  after the later confirmation.

## Outcome / bar
Primary per conjunction arm: paired diff vs LEVEL (B), date-clustered
mean/t. BEATS LEVEL only if diff > +0.20pp AND t >= 2 AND both date
halves positive. Also report diff vs OPEN, fill rate, entry improvement
vs open (filled), filled-only diff vs level.
Kill: any arm missing the bar is not promoted; level-alone result stands.
Limits: ~54 sessions, one market phase, board names; grade backfill has
tone-hindsight/survivorship contamination (selection arm indicative only);
confirmation arms buy later/higher by construction — they must earn it
through avoided bad fills. Row-level rows.csv for independent recompute.
