# Test #116 — Leading convex snapback re-entry
# (registered 2026-12-13, before results; memo test-116-research-memo.md)

Ani: system must lead the snapback, not lag it. #115 fired
median session 39 (lag 20 after arming hist) because binary
votes included lagging trend-repair and vol-collapse; spread
180d ATM/+30% was expensive at post-dip IV; full stage-2
restoration re-imported MC drawdown. #116: thrust-weighted
continuous alignment trigger, 60d ATM/entry-wing spread,
partial stage two.

## Setup (frozen, as #115 unless stated)
39 historical episodes >=200 forward sessions, 252 horizon,
50% sleeve, modeled mid fills (Ani fills at mid), primary put
180d/-30%, robustness 365d/-20%. MC sigma 0.60/1.00, 6000
paths, same generator/seed as #112-#115. Control HOLD_EXP.
Snapback subset and whipsaw as #112/#115 (trough<=90 in 60
sessions and later close>=100; whipsaw: trigger then close
>=10% below trigger price within 20 sessions). Tier 4 margin
given; taxes/early-assignment-as-factor ignored (engine's
mechanical assignment rule retained as in #112-#115 for
comparability). Daily-close granularity only; no intraday
history for episodes, labeled.

## Trigger (frozen; components/weights in memo)
Armed: close <=90 after conversion. Within 40 sessions of
first arming: close > EMA9 AND thrust component > 0 AND
alignment >= 0.20, alignment = weighted mean of clipped
[-1,1] components: thrust ret5/(2*ATR%*sqrt5) w2.0;
(P-VWAP5)/ATR/1.5 w1.5; (P-EMA9)/ATR/2 w1.5;
(EMA9-EMA9_5)/ATR/1.5 w1.0; volume log-ratio/log1.5 signed
by up-close w1.0 (0 if flat/absent, MC); (EMA9-EMA21)/ATR/3
w0.5; ((P-support)/ATR-1)/2 w0.5, support=100/(1+dist) hist,
100/1.15 MC; IV collapse (peak-IV)/(0.12*peak) w0.5 if peak
>=1.05x entry IV else 0. ATR = ATR14 hist, 14d mean abs move
MC (engine proxy, labeled). Once per episode.

## Primary arm (integration candidate)
LEAD_CONVEX: at trigger buy 60d call spread, long ATM call /
short call struck at entry level 100, on sleeve shares,
modeled mid (call IV = path IV, short wing IV -0.03 skew).
If trigger close >=100, short strike = 1.05x trigger close
(degenerate-wing guard, frozen). Stage 2a: first later close
>=100 while spread alive: sell spread at mid, buy back half
the remaining put, rebuy half the sleeve shares. Stage 2b:
first close >=110 after stage 2a, before put expiry:
reconvert the rest. Jump straight >=110 while spread alive:
sell spread, reconvert all. No stage 2a: spread cash-settles
at expiry, put held to expiry/restore. Once per episode.

## Benchmark / isolation / sensitivity arms (not candidates)
BENCH115: exact #115 CONVEX_STAGE (trigger >=4/6, 180d
ATM/+30 spread, full stage 2 at entry).
ISO_TRIGGER: #116 trigger + #115 spread + full stage 2.
ISO_SPREAD: #115 trigger + 60d entry-wing spread + full 2.
ISO_PARTIAL: #115 trigger + #115 spread + partial stage 2.
LEAD_FULL2: #116 trigger + 60d entry-wing + full stage 2.
LEAD_SPREAD_ONLY: #116 trigger + 60d entry-wing, no stage 2.
LEAD_THR10 / LEAD_THR30: alignment threshold 0.10 / 0.30.
LEAD_EXP45 / LEAD_EXP90: spread expiry 45d / 90d.
LEAD_WING20: 60d ATM/+20% wing instead of entry wing.
LEAD_ARM95: arming close <=95 instead of <=90.
LEAD_WIN20: trigger window 20 sessions instead of 40.
DEEP_EMA9 (#114 benchmark) and FIXED20_STAGED (dumb
baseline) as #115.

## Metrics
Per arm x structure x dataset: trigger rate, median trigger
session, median lag from arming, median trigger price,
median trough-to-trigger %, mean spread debit (pts/100),
stage-2a/2b rate, mean/median ret, mean DD, paired diffs vs
HOLD_EXP + bootstrap CI, snapback-subset ret diff and median
wealth diff, whipsaw rate and whipsaw-episode ret diff, mean
log wealth diff, P(wealth>=200) and diff vs control
(recovery objective).

## Bars (frozen; #115 bars 1-4 unchanged + timing bar 5)
Primary LEAD_CONVEX must pass ALL:
1. Historical primary: snapback ret diff >= +3pp; overall ret
   diff >= 0; DD diff >= -2pp; whipsaw-episode ret diff >= -4pp.
2. Robustness 365/-20 historical: snapback diff >= +2pp,
   DD diff >= -2pp.
3. MC both sigmas: snapback median wealth diff >= +2pts;
   overall mean ret diff >= -1pp; DD diff >= -2pp;
   mean log wealth diff >= 0.
4. Beats dumb baseline: snapback capture > FIXED20_STAGED
   (historical) and DD diff better than DEEP_EMA9
   (historical and both MC).
5. Leading: median lag from arming at least 5 sessions
   earlier than BENCH115 in historical primary and both MC,
   and median trigger price no higher than BENCH115 in each.
Integration only if all pass: RECONVERT (leading convex)
alert in delta hook with converted-episode state,
dashboard/desk analyst line with parity verified rendered
on both, README. Else report mechanism with numbers, no
live change.

## Last-week replay (registered with the test)
IREN conversion Nov 30 $14.65, May 21 2027 $10 put; SNDK
Dec 3 $95.83, May 21 2027 $67.50 put; through Fri Dec 11
closes IREN $12.06 / SNDK $85.59. Daily OHLCV + indicators;
alignment/arm/trigger state each close; contracts/premiums
the formulation would choose if it fired; P&L vs hold-to-
expiry and vs #115 formulation. Granularity stated honestly:
conversion fire times from prior replay (5m/1m), trigger
evaluation daily-close as tested.

## Outcome (2026-12-13)
Bars: 1 FAIL, 2 FAIL, 3 FAIL, 4 FAIL, 5 (leading) PASS.
Overall FAIL; nothing integrated live. Detail
test-116/summary.json; replay test-116/replay-last-week.json.
BENCH115 reproduced #115 exactly (hist snap +4.64pp, median
session 39; MC sigma .6 snap +1.81pp, median 36), so the
comparison is clean.

Leading worked as designed: LEAD_CONVEX median trigger
session 28 hist vs 39 BENCH115, median lag from arming
9 vs 20 sessions hist, 9 vs 18 MC sigma .6, 9 vs 14 MC
sigma 1.0; median trigger price 92.5 vs 94.2 hist,
91.4 vs 98.6 / 92.3 vs 95.8 MC; trough-to-trigger +7.7%
vs +13.9% hist. Mean spread debit 1.75 pts/100 hist vs
4.07 BENCH115 (entry-wing cheapening real). Whipsaw-episode
ret diff +0.01pp hist, -1.97/-3.26pp MC vs BENCH115
-0.25 / -3.99/-4.08: earlier + cheaper did bound whipsaw
better.

What failed: 60d expiry is too short for real snapbacks.
Hist stage-2a reached in only 30% of triggers (BENCH115
57%); snapback capture -0.78pp hist (bar +3), -3.49pp
robustness, overall ret -0.22pp hist. LEAD_EXP90 (same
trigger/spread, 90d) stage-2a 60%, snap +4.28pp hist,
+3.97pp robustness, ret +0.95pp; LEAD_EXP45 snap -1.79pp.
Expiry sensitivity is monotone: real dip-to-entry recoveries
take longer than 60d (~42 sessions) often enough to kill
capture. ISO_TRIGGER (early trigger + #115 180d/+30 spread
+ full stage 2) snap +5.65pp hist, +2.68/+4.00pp MC mean —
the early trigger itself adds capture when the spread lives
long enough.

MC bar still fails for every arm: LEAD_CONVEX snapback
median wealth diff -0.32/-1.01pts (bar +2), DD diff
-2.84/-4.97pp (bar -2), log wealth -0.0227/+0.0005,
P(wealth>=200) diff +0.008/+0.009. Decomposition unchanged
from #115: LEAD_SPREAD_ONLY DD diff only -0.59/-0.68pp but
snap capture only +0.38/+0.51pp mean; stage-2 share
restoration is both the capture beyond the spread and the
drawdown re-import on reclaim-then-rollover paths. Partial
stage 2 helped vs full (DD -2.84/-4.97 vs LEAD_FULL2
-3.30/-5.37) but not enough. Threshold/window/wing
sensitivities (THR10/30, WIN20, WING20, ARM95) do not
change the verdict; ARM95 fires more and DD worsens.

Last-week replay (daily-close evaluation; conversion fire
times Nov 30 09:30 ET 5m IREN / Dec 3 09:30 ET 1m SNDK from
prior replay): neither formulation fired by Dec 11. IREN
armed Dec 11 close $12.06 (arm level $13.19, alignment
-0.34); SNDK armed Dec 10 $85.43 (arm level $86.25),
Dec 11 $85.59 alignment -0.19, no thrust. P&L to Dec 11
identical under #116, #115 and hold-to-expiry: IREN -11.7%
vs hold -17.7%; SNDK -7.0% vs hold -10.7% (modeled mid,
leverage IV path). Hypothetical 60d entry-wing spread at
Dec 11 close (illustration, not a trigger): IREN long
$12.06 ATM / short $14.65 entry call x42, modeled debit
$0.89/sh ($3,733); SNDK long $85.59 / short $95.83 x3,
debit $4.05/sh ($1,216). Listed strikes would round to
$12.00/$14.50-15.00 and $85.00-87.50/$95.00-97.50; chain
not verified, no quote source.

Mechanism verdict: trigger timing and debit are fixed
(leading, half the debit, whipsaw bounded better), but
(a) spread expiry must be >=90d for real snapback duration
and (b) stage-2 share restoration on price-only entry
reclaim still re-imports MC drawdown. Next formulation
evidence points to: 90d entry-wing spread + stage 2 gated
by alignment/trend state at reclaim (not price alone), or
smaller stage-2a fraction — a new registration (#117), not
a tweak. No RECONVERT alert ships on #116.
