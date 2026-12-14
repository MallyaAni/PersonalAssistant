# Test #117 memo — gated stage two, 90d convexity
# (2026-12-13, before results)

## Where #112-#116 left it
- #112 simple reconvert triggers: whipsaw, undid conversion.
- #114 deep-dip armed: capture real, MC drawdown cost real.
- #115 convex 180d ATM/+30 spread + full stage 2 at entry
  reclaim: hist snap +4.64pp, whipsaw -0.25pp, MC FAIL
  (late trigger median session 39, debit 4.07pts, stage-2
  full restoration re-imports drawdown).
- #116 thrust-weighted alignment trigger + 60d entry-wing
  spread + partial stage 2: leading bar PASS (lag 9 vs 20
  sessions, debit 1.75pts, whipsaw bounded better) but 60d
  too short for real snapbacks (stage-2a 30% of triggers,
  hist snap -0.78pp; 90d sensitivity snap +4.28pp, stage-2a
  60%). MC DD still fails: stage-2 restoration on price-only
  reclaim is capture and drawdown in one.

## Reasoning for #117 design (not fitted)
1. Spread expiry 90d: monotone expiry sensitivity in #116
   (45d -1.79, 60d -0.78, 90d +4.28 hist snap) says real
   dip-to-entry recoveries need ~90d of convexity life.
   180d (#115) lives long enough but debit at post-dip IV
   eats capture; entry wing (short call at entry level)
   keeps debit low because upside above entry is what
   stage-2 shares restore anyway — selling it twice is waste.
2. Stage 2 gated by state, not price alone: reclaiming
   entry on a weak tape (below EMA9/VWAP, no thrust,
   alignment negative) is the reclaim-then-rollover path
   that re-imports MC drawdown. Ani doctrine: VWAP
   extension, trend, 9 EMA, levels work together. So
   stage-2a requires the same alignment state that fired
   the trigger (score >= 0.20, close > EMA9, thrust > 0)
   at/after entry reclaim, rechecked daily while spread
   alive. If state never confirms, spread settles and put
   runs to expiry: protection kept, capture bounded by
   spread payoff. That is leading with confirmation, not
   lagging price.
3. Partial restoration (half at gated reclaim, rest at
   +10% gated): delta ramp, not binary. Whipsaw cost
   scales with restored fraction; snapback capture beyond
   spread needs some shares back. Quarter-step sensitivity
   tests smaller ramp.
4. No ML: 39 episodes cannot label a policy; simulation
   prices structures across paths conditioned on state.

## Risks / honest expectations
MC snapback subset is where every formulation has failed;
gate may simply delay stage 2 past spread expiry in MC
(90d = ~62 sessions) and convert capture into spread-only
(+0.4pp in #116). Bars unchanged from #115/#116 so a pass
means something. Money risks only; fills at mid; Tier 4
margin given.
