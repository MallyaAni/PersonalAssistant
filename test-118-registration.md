# Test #118 — Options-only delta ramp + larger spread
# (registered 2026-12-13, before results; memo test-118-research-memo.md)

Ani: lead not lag, nail being in shares on snapback,
system as whole, money only, fills at mid, Tier 4 margin,
do not stop between formulations. #117: convex spread
works hist (+4.28pp), MC fails on share restoration;
gate never binds; spread-only DD -0.7pp, capture +0.5pp.

## Setup (frozen, as #117)
39 historical episodes >=200 forward sessions, 252 horizon,
50% sleeve, modeled mid fills, primary put 180d/-30%,
robustness 365d/-20%. MC sigma 0.60/1.00, 6000 paths,
same generator/seed. Control HOLD_EXP (put-only).
Snapback/whipsaw subsets as #116/#117. Daily-close
granularity: intraday episode history unavailable for
episode dates (stated data limit); trigger frozen.

## Trigger (frozen = #116/#117)
Armed close <=90 after conversion; within 40 sessions:
close > EMA9 AND thrust > 0 AND alignment >= 0.20.
Once per episode.

## Primary arm (integration candidate)
RAMP_2X: at trigger buy 90d call spread, long ATM /
short entry-level 100 (guard 1.05x trigger), quantity
2.0x sleeve shares, modeled mid (short wing IV -0.03).
Rolls, each once, while put alive: first close >=100,
then >=110, then >=125: sell current spread at mid, buy
90d spread long ATM / short 1.25x spot, same quantity.
Time roll: spread <=21d to expiry AND close > long strike
AND put alive: sell, buy 90d ATM/+25% same quantity
(repeatable, max 4 time rolls). Shares NEVER restored;
put held to expiry/assignment. Spread settles at expiry
if no roll; no re-entry after spread expiry except time
roll before expiry.

## Benchmark / sensitivity arms (not candidates)
RAMP_1X / RAMP_15X / RAMP_3X: size sensitivity.
RAMP_2X_NOROLL: 2x entry-wing, no rolls (isolates roll).
RAMP_2X_WIDE: first spread ATM/+25% instead of entry wing.
BENCH117: #117 LEAD90_GATED (share restoration).
SPREAD_ONLY_1X: #117 LEAD90_SPREAD_ONLY.
DEEP_EMA9, FIXED20_STAGED dumb baselines as before.
BENCH115 for leading bar.

## Metrics
As #117 plus: roll count by type, total net debit pts,
max net debit at risk. Paired diffs vs HOLD_EXP + CI in
stats(); snapback/whipsaw subsets; log wealth; P>=200.

## Bars (frozen; identical to #117 bars 1-5)
Primary RAMP_2X must pass ALL:
1. Historical primary: snapback ret diff >= +3pp; overall
   ret diff >= 0; DD diff >= -2pp; whipsaw ret diff >= -4pp.
2. Robustness 365/-20: snapback >= +2pp, DD >= -2pp.
3. MC both sigmas: snapback median wealth diff >= +2pts;
   overall mean ret diff >= -1pp; DD diff >= -2pp;
   mean log wealth diff >= 0.
4. Beats dumb baseline: snap capture > FIXED20_STAGED
   (hist) and DD diff better than DEEP_EMA9 (hist + MC).
5. Leading: median lag >=5 sessions earlier than #115
   BENCH (hist + MC), median trigger price no higher.
Integration only if all pass: RECONVERT/RAMP alert in
delta hook + dashboard/desk parity rendered both + notes
+ README, commit/push via scripts/gh-ssh.sh. Else
mechanism report + next formulation in same run if
feasible; no live change on a fail.

## Last-week replay (registered with the test)
IREN Nov 30 $14.65 May 21 2027 $10 put x42; SNDK Dec 3
$95.83 May 21 2027 $67.50 put x3; through Dec 11 closes
$12.06 / $85.59. Arm/trigger state, exact contracts/
premiums if fired (2x sizing), P&L vs put-only/#117.

## Outcome (2026-12-13)
Bars: 1 FAIL, 2 FAIL, 3 FAIL, 4 FAIL, 5 PASS. Overall
FAIL; nothing integrated. RAMP_2X hist snap +2.30pp
(bar +3), robust +1.04pp (bar +2), DD -1.05/-1.58pp;
MC snap median wealth -1.60/-1.37pts (bar +2), DD
-3.23/-3.40pp (bar -2), log wealth negative.
Mechanism: rolls are debit stacking. Each roll buys fresh
ATM convexity at a higher price; theta bleed plus
rollover-after-roll collapses spread value, so MC DD
worsens vs no-roll (-3.23 vs -1.45pp sigma .6) while
capture barely rises (snap +1.31 vs +0.90). Options-only
bounded loss is per-structure, not per-episode: repeated
rolls re-spend the bound. No-roll 2x has best MC profile
(snapMed +0.50/+1.73, DD -1.45/-1.52) but hist snap
-0.05pp: entry wing caps and 90d expires before hist
recoveries complete. Next formulation (#119, same run):
self-financing single roll (net debit zero at roll,
quantity shrinks to proceeds) and/or longer-dated
entry-wing without rolls. Replay: neither fired by
Dec 11, P&L = put-only (see test-117 replay; trigger
unchanged).
