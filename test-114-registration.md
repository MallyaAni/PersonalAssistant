# Test #114 — Deep-dip-armed snapback re-entry
# (registered 2026-12-13, after #112/#113 results, before #114 results)

Why a new formulation: #112 triggers fired median session
8-16 in 90-100% of episodes — a close below EMA9 is noise, so
RECONVERT simply undid the conversion and surrendered the
drawdown protection in MC (DD diff -7 to -10pp, snapback
median wealth diff negative). Formulation failed, not the
idea: Ani's snapback is a V-recovery after a real drop.
#113: covered-call gate protected recovery (rally give-up
-0.19pp) but DD gain only +0.45pp (bar 1pp FAIL); both/collar
+0.11pp vs put (FAIL); uncover rally gain +0.25pp (FAIL);
call selector ranked 3yr/+10% best even in upside-expected
state (FAIL, would cap recovery). No call-side piece ships
on #113 evidence.

## Hypothesis
Requiring a material drawdown first (close <= -10% vs
conversion price) before a reclaim trigger can fire keeps
the conversion on through straight rallies and noise, and
restores share delta only on a confirmed V-recovery, capturing
snapback without surrendering protection.

## Arms (frozen; setup/metrics/subsets as #112)
1. DEEP_EMA9: armed close <= 90, then close > EMA9.
2. DEEP_VWAP2: armed close <= 90, then 2 closes > VWAP5 proxy.
3. DEEP_TRENDUP: armed close <= 90, then EMA stack 3/3.
4. DEEP_ENTRY: armed close <= 90, then close >= 100.
5. DEEP_EMA9_21: armed close <= 90, then close > EMA9 and
   EMA9 > EMA21.
6. HALF_EMA9: armed close <= 95, then close > EMA9
   (arming-depth sensitivity).
Control HOLD_EXP and FIXED20 as #112. Structures primary
180d/-30%, robustness 365d/-20%, 50% sleeve, 39 episodes,
252 sessions, MC sigma 0.60/1.00 6000 paths.

## Bars (frozen, same as #112)
1. Best arm primary: ret diff >= +2pp vs HOLD_EXP, DD diff
   >= -1pp, median ret diff > 0, beats FIXED20, robustness
   ret diff >= -1pp.
2. MC: snapback-path median wealth diff >= +1pt and overall
   DD diff >= -1pp at both sigmas.
3. Whipsaw rate <= 40% of triggers (historical).
Integration only if all pass for one named arm. If #114 also
fails, snapback accounting stays selector opportunity-cost
term only, reported plainly; no RECONVERT alert ships.

## Outcome (2026-12-13)
Deep arms triggered 15-28% historical, median session 23-52.
Snapback subset capture real: DEEP_EMA9 +6.63pp, DEEP_ENTRY
+4.54pp vs hold-to-expiry; overall ret +0.6 to +1.1pp,
DD -0.25 to -1.54pp, median diff 0, whipsaw 30-45%.
Bar 1 FAIL (ret < +2pp, does not beat FIXED20 in rally sample).
MC: snapback ret +1.6 to +5.3pp but overall ret negative
(primary) and DD diff -2.9 to -7.3pp — bar 2 FAIL.
Fundamental tradeoff: restoring share delta restores both
directions; no tested trigger separates V-recovery from
relief rally well enough. No RECONVERT alert ships.
Snapback remains accounted for in selector rally
opportunity-cost term + structure choice. Detail:
test-114/summary.json.
