# Test #115 — Convex staged snapback re-entry
# (registered 2026-12-13, before results; memo test-115-research-memo.md)

Ani: "we need to nail being in shares on the snapback when we
convert to puts." #112/#114 restored linear delta all-at-once;
capture and whipsaw are symmetric there. #115 changes payoff
shape: bounded-debit convexity first, shares only after entry
reclaim proves the snapback.

## Setup (frozen, as #112/#114 unless stated)
39 historical episodes >=200 forward sessions, 252 horizon,
50% sleeve, modeled mid fills (Ani fills at mid), primary put
180d/-30%, robustness 365d/-20%. MC sigma 0.60/1.00, 6000 paths,
same generator. Control HOLD_EXP (hold cash+short put to expiry,
restore shares). Subsets/whipsaw as #112 (snapback: trough<=90
in 60 sessions and later close>=100; whipsaw: trigger then close
>=10% below trigger price within 20 sessions).

## Trigger (frozen)
Armed: close <=90 after conversion. Within 40 sessions of first
arming, reversal score >=4 of 6 including (a):
(a) close > EMA9; (b) close > VWAP5 proxy; (c) ret5 >= +8%
(thrust); (d) volume thrust: volume >=1.5x prior-20d mean and
up close (historical only; MC volume flat, component false,
labeled); (e) EMA9 > EMA21 or stack >=2 (grade-upgrade proxy,
no PIT grade history); (f) vol collapse: modeled IV <=0.88x
peak IV since arming and peak >=1.05x entry IV.
Intraday confirmation untestable (no intraday episode history);
daily proxy only, labeled.

## Primary arm (integration candidate)
CONVEX_STAGE: at trigger buy 180d call spread, long ATM call /
short +30% call, on sleeve shares, modeled mid (call IV = path
IV, short wing IV -0.03 skew). Stage 2: first later close >=100
before spread expiry: sell spread at mid, buy back put, rebuy
sleeve shares, hold shares. No stage 2: spread cash-settles at
expiry, put held to expiry/restore. Once per episode.

## Diagnostic arms (not integration candidates)
REV_FULL (same trigger, full reconvert), STAGED50 (half sleeve
at trigger, half at >=100), STAGED25 (quarters at trigger,
+7.5% vs trigger, >=100, >=110), CALL_ATM (180d ATM long call
+ stage 2 as primary), SPREAD_ONLY (no stage 2), DELTA_BAND75
(maintain total delta 0.75+-0.05 with overlay margin shares
from conversion to put expiry; Tier 4 margin given, interest
ignored, labeled), DEEP_EMA9 (#114 benchmark), FIXED20_STAGED
(dumb baseline: STAGED50 timing at session 20 / entry).

## Metrics
Per arm x structure: trigger/stage2 rate, median sessions,
mean/median ret, mean DD, paired diffs vs HOLD_EXP + bootstrap
CI, snapback-subset ret diff, whipsaw rate and whipsaw-episode
ret diff, mean log wealth diff, P(wealth>=200) (recovery
objective). MC: same + snapback median wealth diff.

## Bars (frozen; Ani objective = break-even recovery)
Primary CONVEX_STAGE must pass ALL:
1. Historical primary: snapback ret diff >= +3pp; overall ret
   diff >= 0; DD diff >= -2pp; whipsaw-episode ret diff >= -4pp.
2. Robustness 365/-20 historical: snapback diff >= +2pp,
   DD diff >= -2pp.
3. MC both sigmas: snapback median wealth diff >= +2pts;
   overall mean ret diff >= -1pp; DD diff >= -2pp;
   mean log wealth diff >= 0.
4. Beats dumb baseline: snapback capture > FIXED20_STAGED
   (historical) and DD diff better than DEEP_EMA9 full
   reconvert (historical and both MC).
Integration only if all pass: RECONVERT (convex stage) alert in
delta hook with converted-episode state, dashboard/desk analyst
line, README. Else report mechanism with numbers, no live change.
