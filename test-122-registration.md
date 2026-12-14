# Test #122 — State-conditional restoration fraction
# (registered 2026-12-13, before results; memo test-122-research-memo.md)

Ani: lead not lag, system as a whole, money only, mid
fills, Tier 4 margin, do not stop between formulations.
#121 next mechanism: restoration fraction conditional on
state at reclaim. Binding constraint across #115-#121:
MC snapback median wealth diff (bar +2pts) and MC DD
(bar -2pp). Validated components frozen: thrust trigger
(#116), 90d entry-wing spread 2x, self-financing roll
at >=110 (#119), small restoration (#121).

## Setup/trigger/bars/metrics (frozen = #117-#121)
39 historical episodes, 252 horizon, 50% sleeve, modeled
mid, primary put 180d/-30%, robustness 365d/-20%. MC
sigma 0.60/1.00, 6000 paths, same generator/seed.
Control HOLD_EXP (put-only). Trigger: armed <=90, within
40 sessions close>EMA9, thrust>0, alignment>=0.20.
Bars 1-5 identical to #117, primary STATE_COND:
1. Hist: snap ret diff >=+3pp; overall ret diff >=0;
   DD diff >=-2pp; whipsaw ret diff >=-4pp.
2. Robust 365/-20: snap >=+2pp, DD >=-2pp.
3. MC both sigmas: snap median wealth diff >=+2pts;
   mean ret diff >=-1pp; DD diff >=-2pp; log wealth >=0.
4. Snap capture > FIXED20_STAGED (hist); DD better than
   DEEP_EMA9 (hist + MC).
5. Leading: median lag >=5 sessions earlier than #115
   BENCH (hist + MC), median trigger price no higher.
Bars are NOT moved in this test. Bar-coherence analysis
is diagnostic only (see memo): distribution of snapback
wealth diffs, mean vs median, fraction of snapback paths
where +2pts median is arithmetically reachable given
debit/restoration costs. Reported regardless of verdict.

## Primary arm STATE_COND
Base = #121 HYBRID_QTR: trigger buys 90d entry-wing
call spread 2x sleeve; first close >=110, spread+put
alive: self-financing roll (sell spread, buy ATM/+25%
90d spread, qty = proceeds/unit, capped at prior qty).
Restoration fraction of sleeve shares at that same close
chosen by state AT RECLAIM (thresholds from score
construction, memo, not fitted):
- alignment score s (weighted avg of clipped comps in
  [-1,1]; 0.25 = mild net confirmation, 0.50 = average
  component halfway to max = strong confirmation);
- vol regime r = IV(reclaim)/IV(conversion): r<0.90
  fear premium largely gone; r>1.10 still stressed.
Fraction: 50% if s>=0.50 and r<=1.10; 25% if s>=0.25
and r<=1.10, or s>=0.50 with r>1.10; else 0%.
Rationale: restore most only when trend/thrust/VWAP/EMA
state is strongly aligned AND vol no longer pricing
distress; restore nothing when reclaim is price-only
(weak alignment or vol still elevated = relief rally
signature). #117 showed s>=0.20 gate never binds at
reclaim, so thresholds sit above that floor by design.

## Sensitivity / isolation arms (not candidates)
HYBRID_QTR (#121 primary, fixed 25%), SELF_FIN_2X (0%),
HYBRID_HALF (fixed 50%), STATE_ALIGN (alignment only,
ignore vol), STATE_VOL (vol only: 50% r<0.90, 25%
r<=1.10, else 0), STATE_AGG (thresholds 0.35/0.20),
BENCH117, SPREAD_ONLY_1X, BENCH115, DEEP_EMA9,
FIXED20_STAGED.

## Integration / failure path
All bars pass -> wire alert-only RECONVERT state-
conditional restoration into delta hook + dashboard/
desk parity rendered both + notes, commit/push via
scripts/gh-ssh.sh. Fail -> mechanism, bar-coherence
evidence, next formulation, continue same run if
feasible. Replay IREN Nov 30 / SNDK Dec 3 unchanged
trigger; neither fired by Dec 11 expected.

## Outcome (2026-12-13)
Bars 1 PASS, 2 PASS, 3 FAIL, 4 PASS, 5 PASS. Overall
FAIL; nothing integrated. STATE_COND hist snap +4.63pp
(best yet; robust +6.27), ret +0.99, DD -0.57. MC DD
-2.77/-3.73pp (bar -2), snapMed -0.17/-0.06 (bar +2),
logW -0.023/+0.087.
Mechanism: state at >=110 reclaim does not separate.
Alignment >=0.50 in ~99% of MC reclaims (1912/1934
sigma .6 restored 50%); vol ratio never exited
[0.90,1.10] (STATE_VOL always 25%). STATE_COND =
STATE_ALIGN = HYBRID_HALF numerically; vol leg inert
in modeled IV. Same saturation #117 found at 0.20,
now shown at 0.50: reclaim to 110 after a dip implies
the whole alignment stack. Conditioning must use
information not implied by price reclaim: path shape,
intraday thrust, or trigger-time state.
Bar coherence: MC snapback diff mean +1.43/+2.44pts
but median diff -2.69/-3.59, P(diff>0) 36/35%, debit
4.3-4.5pts. Snapback subset = dip<=90 in 60d and
recover>=100 anytime in 252d (2904-3310 of 6000 MC
paths): median member recovers late/modestly, spread
often expired, debit unrecovered. No arm in #115-#122
exceeded snapMed +0.85 (SELF_FIN_2X sigma 1.0); bar +2
demands median-path capture the payoff cannot deliver
while mean/tail capture is real. Evidence bar design
(subset definition + median) is part of the binding
constraint; bars not moved here. Ani decision if
re-registering: mean capture + P(beat) + DD, or
snapback subset restricted to trigger-eligible paths.
Next same run: #123 reclaim-speed fraction.
