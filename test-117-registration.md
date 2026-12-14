# Test #117 — Gated stage-two convex snapback
# (registered 2026-12-13, before results; memo test-117-research-memo.md)

Ani: lead the market, nail being in shares on snapback,
system as a whole. #116 fixed trigger timing/debit but 60d
spread too short and price-only stage-2 reclaim re-imports
MC drawdown. #117: 90d entry-wing spread + stage 2 gated
by alignment state at reclaim.

## Setup (frozen, as #116 unless stated)
39 historical episodes >=200 forward sessions, 252 horizon,
50% sleeve, modeled mid fills (Ani fills at mid), primary
put 180d/-30%, robustness 365d/-20%. MC sigma 0.60/1.00,
6000 paths, same generator/seed as #112-#116. Control
HOLD_EXP (put-only). Snapback/whipsaw subsets as #116.
Tier 4 margin given; taxes/early-assignment-as-factor
ignored (mechanical assignment retained for comparability).
Daily-close granularity; no intraday episode history, labeled.

## Trigger (frozen = #116)
Armed close <=90 after conversion; within 40 sessions:
close > EMA9 AND thrust > 0 AND alignment >= 0.20
(thrust-weighted continuous score, components/weights as
#116 memo/registration). Once per episode.

## Primary arm (integration candidate)
LEAD90_GATED: at trigger buy 90d call spread, long ATM /
short entry-level 100 (degenerate guard 1.05x trigger if
trigger >=100), sleeve shares, modeled mid (short wing
IV -0.03). Stage 2a: first close >=100 while spread alive
AND alignment >=0.20 AND close > EMA9 AND thrust > 0:
sell spread at mid, buy back half remaining put, rebuy
half sleeve shares. Rechecked daily; no confirmation by
spread expiry = spread settles, put to expiry. Stage 2b:
first close >=110 after 2a, before put expiry, same gate:
reconvert rest. Jump >=110 while spread alive with gate
met: sell spread, reconvert all. Once per episode.

## Benchmark / isolation / sensitivity arms (not candidates)
BENCH116: #116 LEAD_CONVEX (60d, partial, ungated).
BENCH90_UNGATED: 90d entry-wing, partial, ungated
(= #116 LEAD_EXP90; isolates the gate).
ISO_GATE60: 60d entry-wing, partial, gated (gate alone).
LEAD90_GATED_QTR: gated, quarter steps (25% at reclaim,
25% at +5%, rest at +10%, each gated).
LEAD90_SPREAD_ONLY: 90d entry-wing, no stage 2.
LEAD120_GATED: 120d entry-wing, partial, gated.
GATE_THR10 / GATE_THR30: gate alignment 0.10 / 0.30.
DEEP_EMA9 and FIXED20_STAGED dumb baselines as #116.

## Metrics
As #116: trigger rate/session/lag/price, debit, stage-2a/2b
rate, mean/median ret, DD, paired diffs vs HOLD_EXP + CI,
snapback ret + median wealth diff, whipsaw rate/ret diff,
log wealth diff, P(wealth>=200) diff. Plus gate delay:
sessions from first entry reclaim to gated stage-2a.

## Bars (frozen; identical to #116 bars 1-5)
Primary LEAD90_GATED must pass ALL:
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
Integration only if all pass: RECONVERT alert in delta
hook + dashboard/desk parity rendered both + notes + README.
Else mechanism report, no live change.

## Last-week replay (registered with the test)
IREN Nov 30 $14.65 May 21 2027 $10 put x42; SNDK Dec 3
$95.83 May 21 2027 $67.50 put x3; through Dec 11 closes
$12.06 / $85.59. Arm/trigger/gate state each close, exact
contracts/premiums if fired, P&L vs put-only and vs #116.
