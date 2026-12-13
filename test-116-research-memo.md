# Snapback re-entry memo 2 (2026-12-13, before Test #116)

Ani: after converting shares to sold puts on strength, the system
must lead the market back into upside on a snapback, not lag it.
#115 bounded whipsaw (hist -0.25pp vs -7.99pp full reconversion)
but fired median session 39 and failed the MC bar. This memo
diagnoses why, from #115's own trigger components, before #116
is registered. No #116 outcome has been run.

## Why #115 fired late (component diagnosis, #115 data)
Arming (close <=90) itself is late by construction: median
session 27 hist / 16 MC sigma .6 / 9 MC sigma 1.0. On top of
that, median trigger lag after arming was 20 hist / 19 / 14 MC
sessions. Component first-true lag after arming (median):
- VWAP5 reclaim: 4.5 hist / 4 / 4 sessions. Leading.
- EMA9 reclaim: 6 / 7 / 7. Leading.
- ret5 >= +8% thrust: 8 / 11 / 9. Mid.
- Volume thrust: 6.5 hist; never in MC (flat volume = dead vote).
- Trend repair (EMA9>EMA21 or stack>=2): 18 / 19 / 17. Lagging
  by construction: EMA21 only turns after the recovery is old.
- Vol collapse (IV <=0.88x peak): 17 / 25 / 18, and true in only
  12.5% of armed hist episodes inside the window. In modeled IV
  it is partly mechanical (price up -> IV down), so it confirms
  a recovery that already happened.
Score >=4/6 with one dead vote in MC (volume) and one rare vote
hist (vol collapse) meant effectively nearly every vote,
including the two lagging ones. Result: at trigger, price was
already a median +15.5% above trough hist, +23.8%/+28.0% MC.
The spread was bought after much of the snapback, ATM there,
180d, +30% wing: debit ~9.8% of spot at IV 1.0 (sleeve cost
~4.9 pts per 100), so capture net of debit was thin, and
stage-2 full share restoration at entry re-imported drawdown
on reclaim-then-rollover MC paths (spread-only DD diff -1.4pp
both sigmas vs -2.97/-5.15pp with full stage 2).

## Mechanism for leading instead of lagging
1. Continuous alignment state, not binary votes. Ani: system
   works as a whole. Each input enters as a signed, ATR- or
   state-normalized component in [-1,1]; lagging inputs (trend
   distance, IV collapse) get small weight and count partially
   while closing, instead of vetoing until they cross. Missing
   input (MC volume) is neutral 0, not a false vote.
   Components (all causal, daily close):
   - thrust (w2.0): ret5 / (2 * ATR% * sqrt5), clipped. A 5-day
     move of 2 sigma5 saturates; scale-free across names/vol.
   - VWAP (w1.5): (P-VWAP5)/ATR/1.5 (#111 scaling).
   - EMA reclaim (w1.5): (P-EMA9)/ATR/2 (#111 scaling).
   - EMA9 slope (w1.0): (EMA9-EMA9_5)/ATR/1.5. Slope turns
     before EMA9 crosses EMA21; this is the leading trend input.
   - volume thrust (w1.0): log(vol/20d mean)/log(1.5), signed
     by up/down close; 0 when volume is flat/absent (MC).
   - trend distance (w0.5): (EMA9-EMA21)/ATR/3. Gap closing
     counts before the cross; small weight because it lags.
   - level (w0.5): ((P-support)/ATR - 1)/2 clipped, support =
     conversion-entry support level (100/(1+dist) hist,
     100/1.15 MC state). Reclaiming support with room to entry
     is the zone state; entry itself is the stage-2 level.
   - IV state (w0.5): (peak IV since arming - IV)/(0.12*peak),
     clipped, only if peak >=1.05x entry IV (continuous form
     of #115's 0.88x vote). Small weight: partly mechanical.
   Trigger: armed close <=90 (frozen snapback definition from
   #112-#115, kept for comparability; arming-depth sensitivity
   arm included), then within 40 sessions: close > EMA9 AND
   thrust component > 0 AND weighted alignment >= 0.20.
   0.20 = net alignment one fifth of saturation across the
   whole state; not outcome-tuned. Timing-only diagnostic
   (no outcomes): median lag after arming 8.5 hist / 9 / 9 MC
   vs #115's 20/19/14; median trigger price 92.6 hist /
   91.4 / 92.2 vs #115's ~94.8/98.5/95.7. Fire rate is high
   (41% hist, 85-91% MC: most deep dips bounce within 40
   sessions). Leading means firing on the bounce; selectivity
   is deliberately traded for timeliness, and the payoff shape
   (below) is what must make false positives cheap. Threshold
   sensitivity arms at 0.10/0.30 are registered.
2. Cheaper, level-anchored convexity. Short wing at the entry
   level (100), not +30% from trigger: the spread buys exactly
   the dip-to-entry segment Ani wants back, and debit falls as
   trigger price rises toward entry. At trigger 92, IV 1.0,
   60d: debit 3.5% of spot (sleeve ~1.8 pts) vs #115's ~9.8%
   (~4.9 pts). Expiry 60d covers the 40-session snapback
   window; at post-dip IV, shorter expiry alone barely cuts
   debit (45d +30% wing still 9.2% at IV 1.0) — the wing
   anchor is the cheapening, expiry mainly raises gamma /
   responsiveness and forces the stage-2 decision inside the
   snapback window. 45d/90d and +20%-wing sensitivities
   registered. Long strike ATM at trigger (delta expands into
   the snapback; max loss = debit).
3. Partial stage two. At entry reclaim (close >=100) while the
   spread is alive: sell spread, reconvert only half the
   sleeve. Rest reconverts at close >=110 (resistance/entry
   +10% proof) before put expiry. Reclaim-then-rollover then
   carries half linear delta, not full; a true snapback that
   extends restores fully. #115's decomposition says full
   stage 2 is where MC drawdown came back.

## Givens (Ani, Dec 13)
Far-out puts fill at mid (no fill penalty), Tier 4 Schwab
margin (margin not a blocker), taxes and uncommon scenarios
(early assignment as a decision factor) ignored. Money-moving
risks only. Modeled mid fills throughout, as #112-#115.

## What would falsify this
If earlier firing just buys more worthless spreads (debit drag
on bounce-then-fail paths exceeds snapback capture), or partial
stage 2 still re-imports drawdown, #116 fails its frozen bars
and nothing ships. Isolation arms attribute trigger vs spread
vs partial-stage-2 so a fail still says which leg is wrong.
