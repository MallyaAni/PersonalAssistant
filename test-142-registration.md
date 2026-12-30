# Test #142 registration: confirmed-close support trim vs holding (2026-12-29)

Written before any return was computed. Number to be confirmed by Buddy
(register is at #141). TEST ONLY. No live rule, alert, grade, level or
dashboard change.

Why now: commit 42b80eee made the confirmed-close trim trigger able to
fire for the first time (first possible live date: Wed 2026-12-30). The
rule is written doctrine but has never been in force and never been
tested on real zones. Tests #131, #132, #133 and #140 used stand-ins
(prior-day low) because "historical zones not archived". This test
rebuilds the zones point in time instead.

Question: after a daily close below a support zone that was intact at
the previous close, does selling 15% at the next close beat holding it?

## What was already seen (so not evidence here)
#132: support-loss trims, +5 sessions, 12.5% sleeve: +0.20pp in
uptrends (n=151), -0.38pp in downtrends (n=464).
#140 arm D: 12,096 weakness-trim events, 15% sleeve, +5: -0.129pp vs
holding.
Prediction on record: arm A loses to holding. Arm B is about zero.

## Arms (two, no others)
A. The trigger exactly as committed: `risk_transfer.broken_prior_support`
   on the previous session's zones (support_zones + inside_zone, close
   below lo, previous close at or above lo).
B. The same trigger, only when the previous close was at or above its
   own 21-day EMA (the trend gate #132 suggested).

## Timing and measure
Signal at the close of session D. Sale at the close of D+1 (the 15:45
job's execution point). Benefit in pp of the slice sold =
-100 x (close[D+21] / close[D+1] - 1) - 0.10 cost. Multiply by 0.15 for
the effect on the position. Primary horizon 20 sessions. Proceeds earn 0.

## Zones
House code: `pivot_flags`, `cluster`, `atr_series` imported unchanged
from desk/zones-validation-2026-11-09.py (that copy matched the live
builder in November). Updated to the construction stated in the nightly
file today: all history up to the date, clusters within 0.5 x ATR(14),
single-extreme zones widened by 0.25 x ATR(14), nearest 3 supports from
swing lows, inside zones from both sides. Rebuilt every session from
bars up to that session only. At least 252 prior bars.

## Samples
Stage 1 (run by Claude): public S&P 500 daily file, 2013-02-08 to
2018-02-07, sha256 6aea253cd19de60b... (full hash in results). Every
ticker in the house zones file or in later house test outputs is
excluded. Names need complete history. No house test used these names in
this period.
Stage 2 (run by Buddy, only if an arm passes stage 1): production
builder, S&P 500 + Nasdaq-100 names never used in a house test,
2018-03-01 to 2026-12-28. House names are reported apart and marked
"seen". Fidelity gate first: the builder on bars cut at 2026-12-04 and
2026-12-11 must reproduce both archived zone files.
Stage 3: live shadow log from 2026-12-30.

## Baselines
1. Hold (zero by construction).
2. Shifted calendar: the same trades moved by k sessions, all names
   together, wrapping round, for every k from 21 to N-21. This keeps how
   often each name trades and how trades bunch in selloffs, and removes
   only the link to support.
3. One-line rule: close below the lowest close of the previous 20
   sessions when the previous close was not. For arm B it gets the same
   EMA gate.

## Bar, per arm (all four)
1. Mean benefit above 0 after costs.
2. Higher than at least 97.5% of shifted calendars (two arms share 5%).
3. Higher than the one-line rule.
4. Above 0 in both halves of the period.
Fewer than 300 events or 100 distinct dates: inconclusive, not a pass.

## Kill criteria
An arm that misses any leg may not issue an instruction. It stays as
information on the page. No re-cut on this sample. A new idea gets a new
test number. If arm A fails, the trigger in risk-transfer-spec.md goes to
Ani as "unsupported" for her decision.

## Reported, but cannot pass anything
+5 horizon; benefit in ATR units; names with ATR of 3% or more of price
(closest to Ani's names); market above or below its 200-day average
(equal-weight index of the file); selling 15% of what is left at every
trigger: end value, worst drawdown, against holding and against simply
owning the same average amount throughout; how often the trigger fires.

## Known limits
Members as of 2018, so survivors: this flatters holding (leg 1), not the
shifted calendar (leg 2). Calmer stocks than Ani's. One correction only
(2015-16). Prices exclude dividends, which flatters trimming by roughly
0.15pp per 20 sessions. Zones come from a copy of the builder, because
the live builder is not in the repo.
