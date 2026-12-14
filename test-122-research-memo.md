# Test #122 research memo — state-conditional restoration

## Why this mechanism
#115-#121 isolated the problem: trigger timing, cheap
entry-wing convexity, self-financing roll, and small
restoration all work; what fails is MC reclaim-then-
rollover paths where restored share delta re-imports
drawdown, plus median snapback wealth eaten by debit.
Fixed fraction (#121 25%) restores the same in a true
snapback and a relief rally. #117's binary gate failed
because alignment>=0.20 at reclaim is implied by the
reclaim itself. A graded fraction with thresholds above
that floor is the untested version: size restoration by
how confirmed the state is, which is how a trader
actually scales back in (lead with convexity, add shares
as confirmation builds), rather than all-or-nothing.

## Threshold reasoning (not fitted)
Alignment score = weighted mean of components clipped
to [-1,1] (thrust 2, VWAP 1.5, EMA 1.5, slope 1, vol 1,
trend/level/IV 0.5). s=0.25 means the average signal is
a quarter of the way to its max: mild confirmation.
s=0.50 means halfway: most of VWAP/EMA/thrust/trend
simultaneously stretched in the recovery direction,
which a one-day relief bounce rarely produces at a
>=110 reclaim after a >=10% dip. Vol ratio r vs
conversion IV: IV is the market's distress price; r<0.90
means fear premium has substantially left, r>1.10 means
options still price stress despite price reclaim, the
classic bear-market-rally tell. Fraction ladder 0/25/50
matches #121's validated small-restoration scale; 50%
cap because HYBRID_HALF historically over-restored.

## Bar-coherence question (diagnostic, bars frozen)
MC snapback median wealth bar (+2pts) has failed every
formulation #115-#121 while mean snapback capture is
often +2 to +4pp. Hypothesis: MC snapback subset median
path is a modest recovery where debit (~2-4pts) plus
restoration cost mechanically exceed median capture, so
the bar demands median-path performance that the payoff
structure cannot deliver even when mean/tail capture is
real; i.e. bar may be measuring generator subset
composition, not strategy quality. Test: report snapback
wealth-diff distribution (deciles), mean vs median,
share of snapback paths with diff>0, and debit as % of
median snapback segment gain, for STATE_COND and
SELF_FIN_2X. If median diff is bounded near zero by
arithmetic while mean capture and P(diff>0) are strong,
that is evidence for Ani to consider re-registering the
bar (e.g. mean capture + P(beat) + DD) in a future test.
This test does not move bars to pass.
