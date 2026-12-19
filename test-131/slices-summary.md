# Test #131 slices summary — 2026-12-18 (pre-registered, in-sample)

Slices fixed in slices-registration.md before running. Same Yahoo 5m/60d.
In-sample slice = hypothesis for forward shadow, NOT a live rule.
Date-clustering warning: qqq_day / regime slices select whole dates;
events on same date are not independent, n overstates evidence.

## B flush+reclaim: formulation is the problem
B1 strict n=2. B2 flush<=-1.5% n=1 (earlier flush start breaks higher-low
sequence). B3 VWAP-only n=3 (+6.73% +5, anecdote). B4 any-grade n=8
(-0.01/+62.5% +1, -4.46% +5). B5 no-basket n=5 (-2.21% +1) worse than
B1/B3: basket confirmation helps directionally, sample too small to rank.
Separating condition found: none with n>=15. Shadow must log B3 and B1
separately; do not ping B as buy until forward n>=30.

## C catch-up: no separating condition saves it
All n>=15 slices negative at +5 (best -4.82% ext 0-1%). Catalyst-proxy,
pace>1.5, RS>1% all WORSE (-7.6 to -9.6% +5). All events below 21EMA.
Hypothesis: catch-up only when prior close ABOVE 21EMA or close above
ceiling (not prior-day high) — untested, zero events here. Shadow-log
that variant; ping C only as "hold core, do not add" for held names.

## F gap-down reclaim: support distance + prior washout separate
Base -0.88/42.4/n436 +1. Within 5% of prior-20 low: +0.01/55.2/n172 +1,
+5.04/64.5/n155 +5. Ret5 <-5%: +6.33/65.8/n111 +5 (but -0.80 +1).
Catalyst-proxy yes: +3.41% +5/n140 vs no -2.38/n274. Pace<1 disastrous
(-5.18% +5). Above 21EMA worse (-3.31% +5) than below (+0.66%).
QQQ-down-day slice +2.21/+1.76 is date-clustered regime, discount it.
Shadow hypothesis F*: gap-down reclaim AND within 5% of 20d low AND
pace>=1. (Combo not pre-registered as one slice; forward-test it.)

## N climax-low: no slice passes
Base -0.45/-3.15. No n>=20 slice passes hypothesis bar. Do not buy
climax reclaim; shadow silent.

## R quiet drift: RS vs QQQ separates, weakly
Base -0.29/-1.67. RS vs QQQ <-1% (lagging QQQ, drifting up anyway):
+0.51/64.2/n67 +1, +0.56/n51 +5, beats QQQ +0.11. Only passing slice.
Shadow hypothesis R*: quiet drift + lagging QQQ = catch-up fuel.
All other R slices fail; do not ping generic R.

## E gap-up fade (trim): grade + flat-QQQ separate
Base trim benefit -0.02/+0.19. Grade B: +0.21/62.2/n37, +0.43 +5.
QQQ flat day: +0.21/66.2/n65, +0.98 +5 (date-clustered, discount).
Catalyst-proxy yes = trim WRONG (-0.36% +5): gap-up on real volume
continues; fade only non-catalyst gap-ups. Ret5 0..5%: +0.98% +5/n17.
Shadow E*: B-grade or non-catalyst gap-up fade, trim partial.

## I divergence: strength mean-reverts except grade A
Strength base -0.62/-1.21. Grade A strength: +0.19/57.1/n42, +1.88 +5.
Ext>=2% strength: -3.28/-7.57 = trim, not hold. Weakness trim base
-0.08; passes only when ret5>5% (+0.13/+0.90, trim winner fading) or
>15% above support. Weakness in washout (ret5<-5%) trim is wrong.
Shadow I*: hold A-grade strength; trim extended strength; trim weakness
only after run-up, never into washout.

## O support loss: reclaim alone is not safety; extension is
Reclaimed base -0.11/-1.79. Reclaimed AND ext>=2% at close:
+2.81/72.7/n33 +1, +9.86 +5 — strong reclaim = real buying.
Not-reclaimed trim passes in many slices, best: above 21EMA
(+0.12/+0.20, win 67.5/n197), ret5>5% (+0.27/+0.69/n99),
basket+above21 combo (+0.17/+0.29, win 79.7/n64).
Shadow O*: trim support-loss-not-reclaimed when above 21EMA or after
run-up; hold only strong reclaim (ext>=2%).

## Ping policy (design, not live until Ani approves)
Ping held names only, labeled SHADOW with in-sample record, max 2/day/name:
- A/G/H trim (already live alerts; keep).
- E* non-catalyst/B gap-up fade trim; I* extended-strength trim;
  O* support-loss trim (above21/run-up) and strong-reclaim hold.
  Rationale: trim-side, lower false-positive cost (partial trim).
Silent shadow-log only (buy-side, failed/unsampled, high FP cost):
- B all variants, C catch-up add, F generic, N-low, R generic,
  K/L/M/P/Q context. F* and R* log with hypothesis tag, no ping
  until forward n>=30 and bars pass.
Every ping logs prompt origin; if Ani prompts first, system-first fails
for that event honestly.
