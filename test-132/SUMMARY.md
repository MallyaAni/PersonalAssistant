# Test #132 summary — VWAP x trend as one system (2026-12-19)

Registration: ../test-132-registration.md (pre-registered before running;
one code-bug correction noted there). Same Yahoo 5m/60d + daily 1y, 65
tickers, +1/+5 close, trim benefit on 12.5% sleeve, buys net 0.10%.
Trend = prior close vs 9/21EMA, weekly vs 10wEMA, trendline regression
proxy, zone prior-20 high/low proxy, basket trend/day, grade lookahead
proxy (all labeled; historical zones/trendlines/grades not archived).
Controls: QQQ matched excess, 11:00 same ticker-day dumb baseline.
One mostly-downtrend regime: FULL_SYSTEM_UP cells are tiny n everywhere,
cannot rank. Date-clustered events, n overstates independence.
Format below: mean%/win%/n at +1, then +5.

## Plain verdict
Trend conditioning matters, mostly on the TRIM side. Trim signals that
fire in an uptrend work; trimming weakness in a downtrend (washout) is
wrong. Buy-the-reclaim does NOT get saved by above-21EMA + basket-up in
this window — it gets worse: reclaim after breaking down from strength
kept falling, while below-21EMA washed-out reclaims bounced more at +5.
That reverses the Dec 18 hypothesis; shadow must test both cells, not
assume trend-up = buy.

## Trim side: trend separates
- A extended trim: ALL +0.50/68.8/n16, +1.31/91.7/n12. UP +0.67/84.6/n13,
  +1.38/90/n10. DOWN -0.23/0/n3 (anecdote). Trim stretch in uptrend = cell.
- G bull trap: UP +0.13/63.8/n138, +0.30/64.5/n124. DOWN n9, +5 negative.
  ABOVE21+BASKET_DOWN best win 69.3/n75 (basket not confirming = trap real).
- H ceiling rejection: UP +0.27/71.4/n21, +0.50/66.7/n15. TL_UP +0.56/80/n10.
- O support-loss-not-reclaimed trim: UP +0.13/69.7/n155, +0.20/60.9/n151;
  ABOVE21+BASKET_DOWN +0.17/71.4/n126, +0.26/65.8/n120. DOWN -0.03/50.2/n542,
  -0.38/43.5/n464 — trimming washout loses. Trend gate is the whole edge.
- I weakness trim: UP +0.11/53.5/n86, +0.34/61.3/n80. DOWN negative both.
- E gap-up fade: almost all DOWN trend (n243), ~zero. No uptrend sample.
- N climax-high fade: UP +5 +0.79/75/n8 (small), DOWN +5 ~0. Weak.

## Buy side: trend-up does NOT save reclaim (this window)
- F gap-down reclaim: ABOVE21+BASKET_UP -0.72/50.9/n53, -0.06/48/n50;
  ABOVE21+BASKET_DOWN -1.53/28.6/n63, -5.78/17.5/n63 (worst cell);
  BELOW21 -0.71/44/n316, +0.78/48.8/n297. Washout > strength-breakdown.
- O reclaimed hold: UP -0.70/37/n92, -3.55/25.3/n91; DOWN +0.06/50.4/n282,
  -1.12/42.7/n246. Reclaim in uptrend = failed support, kept falling.
- R quiet drift: UP -0.39/38.5/n109, -1.83/32/n100. Trend does not save R.
- N climax-low: UP and DOWN both negative at +5. Silent.
- B strict n=2, both DOWN. B2 VWAP-only reclaim n83, 81 below21:
  +1.39/50.6, +0.43/45.5, worst decile -7.9/-20.6, and 11:00 dumb
  baseline on same ticker-days +3.05/+1 — B2 does NOT beat dumb baseline.
  No above-21 sample (n2). Unsamplable in this regime, shadow only.
- I strength hold: UP worst (-2.78 +5/n105). Strength in uptrend extended
  = mean reversion, consistent with trim A/G/H.

## Catch-up / rotation
- C catch-up: all 24 events BELOW21/DOWN/WEEK_DOWN/TL_DOWN:
  -2.46/50/n24, -7.49/15/n20. There is no above-21 catch-up sample.
- C2 ceiling-break catch-up: ZERO events. Formulation never fired.
- D rotation n8, J n1, all destination BELOW21. Tiny, unrankable.

## Shadow hypotheses (in-sample, NOT live rules)
1. Trim gate: A/G/H/O-not/I-weak trims only when trend UP or above21;
   never trim weakness/support-loss in DOWN trend (washout).
2. Buy reclaim: log ABOVE21+BASKET_UP and BELOW21-washout as rival cells;
   Dec 18 assumption (trend-up saves it) failed here.
3. Catch-up: only log above21 / ceiling-break variant forward; generic
   below-21 catch-up is a do-not-add signal.
Bars unchanged: forward n>=30/scenario or 60 days, mean>0, win>=55%,
worst decile no worse than holding, system-first >=80%. No live change.
K/L/M/P/Q remain shadow-only (no honest backtest data).
