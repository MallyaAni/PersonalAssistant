# Test #123 — Restoration fraction by reclaim speed
# (registered 2026-12-13, before results; follows #122 same run)
#122 mechanism: alignment/vol state AT >=110 reclaim does
not separate: alignment >=0.50 in ~99% of MC reclaims,
vol ratio never exits [0.90,1.10] band in modeled IV;
STATE_COND collapsed to fixed HYBRID_HALF. Hist snap
+4.63pp (best yet) but MC DD -2.77/-3.73pp, snapMed
-0.17/-0.06. Bars 1,2,4,5 PASS, 3 FAIL.
#123: condition on path shape instead: sessions from
trigger to >=110 reclaim. Reasoning: V-snapback reclaims
fast with thrust intact; relief rally grinds. Fast
(<=20 sessions, ~1 month) restore 50%; medium (21-40)
25%; slow (>40, spread near expiry, momentum spent)
0%. Thresholds are calendar reasoning, not fitted.
Setup/trigger/bars/metrics frozen = #117-#122, primary
SPEED_COND. Sensitivities: SPEED_AGG (<=30/<=60),
HYBRID_QTR, HYBRID_HALF, SELF_FIN_2X, STATE_COND,
BENCH117, SPREAD_ONLY_1X, BENCH115, baselines.
Bar-coherence diagnostic repeated. Pass -> wire live
alert-only + parity + notes, push gh-ssh.sh. Fail ->
mechanism + next, no bar moving.

## Outcome (2026-12-13)
FAIL. SPEED_COND hist snap +2.90pp (bar1 fail: hist
reclaims were slow, fraction 0, = SELF_FIN_2X), robust
snap +2.90. MC DD -2.52/-3.49pp, snapMed -0.06/+0.33,
logW -0.021/+0.079. Speed does not separate either:
fast MC reclaims are rollover-prone, slow hist
reclaims were the real snapbacks. Path-shape timing
at daily granularity carries no separation in either
direction. Remaining mechanisms: intraday thrust data
(unavailable), trigger-time state conditioning, or
bar/subset re-registration decision for Ani (see #122
coherence evidence). Put conversion remains live;
snapback alert not shipped. Replay unchanged, neither
fired by Dec 11, P&L put-only IREN -11.7% vs hold
-17.7%, SNDK -7.0% vs -10.7%.
