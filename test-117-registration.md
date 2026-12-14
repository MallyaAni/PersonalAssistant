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

## Outcome (2026-12-13)
Bars: 1 PASS, 2 PASS, 3 FAIL, 4 FAIL, 5 PASS. Overall
FAIL; nothing integrated live. Detail test-117/summary.json;
replay test-117/replay-last-week.json.

Historical primary (39 eps, snapback n=9): LEAD90_GATED
snap +4.28pp, overall ret +0.95pp, DD -0.31pp, whipsaw
ret diff positive; robustness snap +3.97pp, DD -1.28pp.
90d expiry confirmed: BENCH116 (60d) hist snap -3.49pp
robustness / negative primary, stage-2a 37.5% vs 60-62.5%
at 90d. Debit 1.86pts hist vs #115 4.07.

Gate mechanism verdict: the alignment gate never binds.
LEAD90_GATED is numerically identical to BENCH90_UNGATED
in every dataset; median gate delay 0 sessions. Reclaiming
entry after a >=10% dip already implies alignment >=0.20,
close > EMA9, thrust > 0 on that same close — price reclaim
and state confirmation are the same event at daily-close
granularity. Gating stage 2 by state adds nothing over
gating by price. Quarter-step ramp: DD -2.85/-5.00pp MC vs
half-step -2.96/-5.10, snap slightly lower; ramp size is
second-order.

MC still fails: snapback median wealth +0.09/-0.66pts
(bar +2), DD -2.96/-5.10pp (bar -2), log wealth
-0.023/+0.012. Spread-only DD -0.69/-0.73pp but snap
mean only +0.45/+0.70pp. Bar 4 fails on hist snap capture
vs FIXED20_STAGED (4.28 vs 4.60pp), DD leg passes.

Formulation vs idea: earlier trigger, cheap entry-wing
convexity, and 90d life are all validated components.
What remains unsolved is share restoration: any restored
delta re-imports drawdown in MC reclaim-then-rollover
paths, and no daily-close state gate separates true
snapback from relief rally because the state at reclaim
is identical in both. Next mechanism candidates, new
registration: (a) intraday thrust confirmation (VWAP/EMA9
reclaim intraday, volume thrust) — daily closes may be
the granularity limit, needs intraday episode data;
(b) restore via longer-dated convexity only (no shares,
roll spread up/out on confirmation — delta ramp through
options, bounded whipsaw by construction); (c) accept
spread-only capture and size sleeve/spread larger.
No RECONVERT alert ships on #117.

Replay: neither name fired by Dec 11 (IREN armed Dec 11
$12.06 alignment -0.34; SNDK armed Dec 10, Dec 11 $85.59
alignment -0.19). P&L = put-only: IREN -11.7% vs hold
-17.7%; SNDK -7.0% vs hold -10.7%. Hypothetical 90d
entry-wing spread at Dec 11 close (illustration): IREN
$12.06/$14.65 x42 debit $0.86/sh; SNDK $85.59/$95.83 x3
debit $3.98/sh, modeled mid.
