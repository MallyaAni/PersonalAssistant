# Snapback re-entry research memo (2026-12-13, before Test #115)

Ani rejected #112/#114 FAILs as unconvincing: "we need to nail
being in shares on the snapback when we convert to puts."
Formulation failed, not idea. This memo records why the prior
formulations were structurally weak and what mechanism could
actually separate snapback capture from whipsaw cost.

## Why #112/#114 could not work well
Both restored *linear* share delta all-at-once on a daily-close
reclaim. Restoring delta restores both directions symmetrically:
every V-recovery captured is paid for by relief rallies that roll
over with full exposure restored and the put bought back. A
better trigger only shifts the mix; it cannot change the payoff
shape. #114 numbers show the trade exactly: snapback subset
+6.6pp, MC drawdown cost -3 to -7pp.

## Candidate mechanisms, evaluated
1. Partial/staged reconversion (25/50% steps): scales benefit
   and cost roughly linearly. Useful as a sizing dial and as
   confirmation ladder (more delta as price proves more), but
   alone it does not improve capture-per-unit-whipsaw.
2. Delta-target rebalancing: maintain total delta in a band by
   trading overlay shares. For a short put this is short-gamma
   hedging: buy as price rises (put delta decays), sell as it
   falls. Textbook gamma cost: hedging a short option buys high
   and sells low by construction, compensated only by theta.
   It guarantees snapback participation but bleeds in chop.
   Worth testing as an arm; mechanism predicts chop bleed.
3. Synthetic re-entry via long calls: convexity changes payoff
   shape. Long call delta expands in the snapback, max loss is
   the debit if the relief rally fails. This is the only
   mechanism that bounds whipsaw cost ex ante while keeping
   expanding delta. Costs: theta and vega; after a dip IV is
   elevated, so outright ATM calls are expensive. A call spread
   (long ATM, short +30%) sells the expensive far wing, cuts
   debit and vega, caps capture at +30% from trigger — roughly
   the snapback segment Ani wants (dip to entry/resistance),
   after which a second stage can restore shares outright.
   Deep-ITM calls are cheaper time value per unit delta but
   carry near-share downside; wrong shape for whipsaw bounding.
4. Intraday confirmation (VWAP reclaim+hold, intraday 9EMA,
   gap-and-go): plausible timing improvement, but no intraday
   history exists for the 39 episodes, so untestable here.
   Live-only refinement if a daily formulation passes; not a
   substitute for payoff shape.
5. Combined reversal score (whole-system logic): washout then
   thrust is the documented capitulation-reversal shape
   (Zweig breadth thrust: breadth washout <0.40 to >0.615
   within 10 sessions; Whaley volume thrust). Single-name
   analog: deep dip armed, then rapid thrust — EMA9 reclaim,
   VWAP reclaim, 5-day thrust return, volume thrust, trend
   repair, volatility collapse from peak (VIX-spike literature:
   extreme vol spikes precede positive forward returns;
   vol mean-reversion marks seller exhaustion). Require several
   together, within a time window after the dip: snapbacks are
   fast; a slow grind back is a different regime.
6. Grade upgrade: no PIT grade history for episodes; EMA stack
   repair is the labeled proxy, as in #112.
7. Volatility collapse: IV falling materially from its dip peak
   while price reclaims = hedging demand exhausting. Modeled IV
   here is leverage-effect path, so this component is partly
   mechanical (price up -> IV down); keep as one vote of six,
   never a sole trigger.
8. Time window: trigger only within 40 sessions of dip arming.
   Late reclaims are trend resumption, handled by expiry
   re-decide, not snapback logic.

## Chosen formulation (primary, Test #115)
CONVEX_STAGE: deep dip (<=90) armed; reversal score >=4/6
including EMA9 reclaim, within 40 sessions; stage 1 buy 180d
ATM/+30% call spread on the sleeve (bounded debit, expanding
delta); stage 2 if close reclaims conversion entry (100), sell
spread, buy back put, rebuy sleeve shares — in shares for the
rest of the snapback, only after it has proven itself to entry.
Whipsaw before entry costs at most spread debit minus resale.
Diagnostics: full reconvert on same trigger, staged 50/25%
ladders, outright ATM call, spread without stage 2, delta-band
0.75, DEEP_EMA9 (#114) and fixed-day staged dumb baseline.

## Objective
Ani's objective is account break-even (~+124%), not drawdown
minimization. Bars therefore weight snapback capture and
log-wealth/recovery probability, with bounded (not zero)
drawdown/whipsaw cost. Fills at mid and Schwab Tier 4 margin
are given (Ani, Dec 13): margin/fill concerns downgraded in
audit; overlay-share arms are feasible on margin.
