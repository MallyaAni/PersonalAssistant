# Test #149 stage 1: insider cluster buying CLOSED

Run once 2026-12-29 after registration lock (commit 1c305660; an earlier
misnumbered #147 commit 570cb86e was superseded, #147 restored).
23 non-overlapping 60-session cohorts, Aug 2011-Nov 2016 (Feb 2017 cohort
has no ret60 in #145 rows), ~914 ungraded names/cohort, 23.9 flagged/cohort.

**Result: -1.29 points per 60 sessions after 0.20 cost, t -1.74,
90% range -2.51 to -0.07. Outcome CLOSED (registered stop: t < 0.5).**
Halves -0.54 / -1.97. Size+momentum matched -1.01. Without best -1.58.
Raw (unmatched) recheck: -1.41, t -1.61 — same read, separate code path.

Plain read: in this liquid ungraded universe, stocks with 2+ insiders
buying in the prior 30 days did worse, not better, over 60 sessions.
Flagged counts spiked after selloffs (65-66 in Aug 2011 / Sep 2015):
insiders buy dips that kept dipping here. This does not test the
published opportunistic-vs-routine split, small caps, or dollar-weighted
buys — those need new dates and a new number.

Per registration, no stage-2 data pull (2006-2011 / 2017-2022 SEC files
exist and are free — verified 2006q1 and 2022q3 reachable — but a closed
idea does not get stage 2). No insider input to the grade. Nothing live.

Data: SEC Insider Transactions Data Sets 2011q3-2017q1 (23 quarters,
176,514 Form 4 code-P acquired transactions before dedupe by owner),
joined by trading symbol to #145 stage-1 rows. Row-level cohort file:
rows-stage-1.csv.gz (22,005 rows). Scorer repair before the scored run:
skip cohorts with no ret60 and precompute residuals for the noise sim —
same math, no signal change; the first attempt crashed on the empty
Feb 2017 cohort before producing a result.
