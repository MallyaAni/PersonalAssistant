# Test #107 — pre-registration FROZEN 2026-12-13, before results
Strength-conversion risk analyst, #104 flaws fixed. Ani: proactively work on
it; no live adoption without Ani regardless of result. (#105/#106 taken.)

## One question
At strength states (dist-to-support ≥10%, ret5 ≥5%), does converting a 15%
sleeve to short puts struck at support — IV/skew/earnings/VIX/liquidity
gated, held to expiry with assignment/rebuy re-entry — beat Cash on recovery
utility/return/P(account break-even), beat Hold on drawdown/Calmar, and beat
a like-for-like matched random-date placebo on utility?

## Events / gate (identical to #104 for comparability)
29 chain-cache names; first close dist≥10% (PIT fractal zones) AND ret5≥5%,
cooldown 60/name, 2023-06-01+, forward 60 available, chain cached at trigger.
Gate ≥50 events, ≥15 names, ≥25 put-found. Fail = stop, report, no loosening.

## Arms (1,000-share norm, sleeve 150 = 1.5 contracts)
- Hold / Cash: as #104.
- Analyst: gates as #104 (no earnings in life, VIX<30 not spiking ≥20%/5s,
  IVpct≥50 or skew≥+3; put strike ≤support-top, ≥3% OTM, 21–45 DTE nearest
  35, bid>0, volume>0, spread ≤25% mid). Else Hold sleeve.
  EXIT/RE-ENTRY (new): hold to expiry. Profit-take only if real cached ask
  (≤7d old) ≤10% of premium → buy back + immediately rebuy sleeve shares.
  Expiry ITM → assignment, shares held to horizon. Expiry OTM → rebuy
  sleeve shares at expiry close. No 21-DTE exit, no gamma guard, no BS fills.
- ConvertAlways: no IV/earnings/VIX gates, same exit/re-entry.
- Placebo (new, like-for-like): per event, 20 draws (seed 107) of random
  dates, same symbol, chain cached, non-strength state, same gates/exit/
  horizon; placebo arm = mean over draws. Draws with no contract = Hold.
- Delayed: Analyst rules applied at trigger+10 sessions (own PIT ctx/chain;
  no chain/gate fail = Hold). Timing-within-episode control.
- Cover arm dropped (#104 artefact; never-cover stands untested here).

## Metrics
As #104: ret60, maxDD-from-entry, Calmar, CPT utility (λ2.25 α0.88) vs
account break-even reference (R from prior-60 DD, floor 10% cap 124%),
P(reach break-even), CVaR5, assigned count, rebuy count, premium,
chain-vs-BS mark share. DD sensitivity: intrinsic-only option marks.

## Bars (all must pass; any fail = FAIL, no live change)
1. Analyst utility > Cash, bootstrap 95% CI excludes 0.
2. Analyst mean ret60 > Cash, CI excludes 0.
3. Analyst mean maxDD ≥1.0pp shallower than Hold AND Calmar ≥ Hold;
   DD sign must also hold under intrinsic-only marks.
4. P(break-even) Analyst ≥ Cash.
5. Analyst utility > Placebo (paired mean >0, CI reported).
6. Robustness sign (Analyst−Cash return): dist≥15%, ret5≥10%, sub-periods
   ≥2/3 positive, without-top-5 >0.
7. Implementability: convert ≥40% of gated events; assignment+rebuy
   mechanics exercised (assigned+rebuys >0 across Analyst events).

## Fills/validation
Real cached chains only; sell bid, buyback ask (real quote only), $0.65/
contract, stock 7.5bps. Premium ledger identity, fill hand-checks 5,
crossed-quote count. Cache-only limit stated (no ThetaData key).

## Outcome (2026-12-13, cache-only run)
VERDICT: FAIL (bars 3 and 5). Gate PASS: 59 events/22 names/put-found 41.
Arms ret60/DD/Calmar/P(BE): Hold +18.12%/-21.91%/0.827/0.64; Cash +15.39%/-19.14%/0.804/0.59;
Analyst +17.79%/-21.50%/0.827/0.64 (convert 29, assigned 2, rebuys 27, profit-takes 0);
ConvertAlways +17.52%/-21.36%/0.820/0.63; Delayed(+10s) +14.02%/-22.61%/0.620/0.58 (assigned 6);
Placebo(matched random) +21.39%/-20.17%/1.060/0.65 (convert rate 39%).
Bars: 1 utility PASS (+0.0170, CI [+0.0020,+0.0321]); 2 return PASS (+2.40pp vs Cash,
CI [+1.03,+3.92]); 3 DD/Calmar FAIL (DD only 0.41pp shallower than Hold vs 1.0pp bar,
Calmar tie 0.827; intrinsic-marks DD -21.51% vs Hold -21.91%, sign holds);
4 P(BE) PASS (0.64>=0.59); 5 placebo FAIL (utility -0.0499, CI [-0.165,+0.061] includes 0);
6 robustness PASS (dist15 +1.76, ret10 +2.17, sub-periods +2.62/+4.77/-0.32, without-top5 +1.13);
7 implementable PASS (convert 76% gated; assignment+rebuy exercised).
Honest reads: (a) Hold-to-expiry killed most of #104's DD edge (1.56pp -> 0.41pp):
that edge was largely the early 21-DTE exit into cash, not conversion itself.
Re-entry cost is real: converted subset Analyst +10.15% vs Hold +10.82% vs Cash +9.19%.
(b) Placebo still confounded: random entry dates in a bull sample earn the market
return and mostly hold shares, so raw utility compares entry dates, not conversion
timing; CI includes 0. Correct estimand for a future registration: conversion
excess over Hold at the same dates, Analyst vs placebo. Not computed here (post-hoc).
(c) Delayed conversion was much worse (assigned 6 vs 2): acting at the spike beats
acting 10 sessions later — timing within the episode does matter directionally.
(d) Daily marks still all BS (chain_marks 0; cached chains too sparse for daily
quotes); entry fills real bid, terminal payoff exact, profit-take never fired.
No live adoption. Current state (Dec 11 closes, zones_trendlines.json as_of 2026-12-11):
IREN $12.06, support $11.21-11.34 (dist +6.3% to top), resistance $12.40-13.62,
ret5 negative -> HOLD, no convert, no cover. SNDK $85.59 inside $80.85-86.15 zone,
support below $64.62-69.82 -> HOLD, no convert, no cover.
