# Test #153, stage 2: neither idea passes on later dates

Run once by Buddy on 2026-12-30, per the registration locked 2026-12-29. Prices April 2017 to
November 2026 (122 dates, last 2026-11-17), 786 names kept of 908 pulled, companies the system
never graded. Points per 20 sessions.

## Idea A: size by risk (the #146 rule, repeated on later dates)

**FAIL.** Worst stretches were 7% smaller (-14.42 to -13.43, ratio 0.931), short of the 8% bar.
Average return +1.03 holding vs +0.95 sized. The extra over selling a slice of everything was
-0.008 with a range touching zero, and it was not positive in both halves.

Per the registration: the equal-risk display stays information only, marked not confirmed after
2017. No trim rule is designed from it.

## Idea B: linked stocks count as one bet

**CLOSED.** Worst stretches only 2.5% smaller than equal-risk sizing (-14.58 to -14.21, ratio
0.975), short of the 5% bar. Extra -0.032, negative in both halves. Two linked groups did
nothing (ratio 1.002).

Per the registration: linked holdings are only pointed out in words, not counted as one in the
display.

## Notes

- 248 one-day moves beyond 40% are listed in `big-moves.csv`. The largest counts are penny-priced
  names (EGRX 37, OPTT 18) and known squeezes (GME, AMC); none was identified as a data error, so
  no correction or rerun.
- Yahoo drops companies that no longer trade, which the registration said works against both
  rules: a pass would have counted, a failure is "not proven".
- `later-prices.npz` is committed for Claude's recompute.
