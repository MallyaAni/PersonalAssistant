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
