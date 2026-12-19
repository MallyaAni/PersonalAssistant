# Test #131 slices — pre-registered 2026-12-18 before running

Purpose: find separating conditions in failing buy-side B/C/F/N-low/R and
weak E/I/O. Same Yahoo 5m/60d + daily 1y, same universe/grades proxy,
same +1/+5 outcomes, costs, controls (QQQ matched per slice).
A slice found in-sample is a HYPOTHESIS for forward shadow, never a live
rule. Bars unchanged. Report every slice run, including failures.
Minimum reportable slice n>=15 at +1 (flag n<15 as anecdote, do not rank).

## Event variants (fixed now)
B1 original strict (A/A+, flush<=-2% ext, VWAP+9EMA reclaim, higher low,
   basket_ext>=0). B2 relaxed flush<=-1.5%. B3 VWAP reclaim only (no 9EMA).
B4 any grade, flush<=-2%, VWAP+9EMA reclaim, basket>=0.
B5 A/A+, flush<=-2%, VWAP+9EMA, NO basket requirement (tests basket value).
Others: original C/F/N-low/R/E/I-strength/I-weakness/O-reclaimed/
O-not-reclaimed definitions from run.py, unchanged.

## Slices applied to every scenario above (fixed buckets)
1. Time: <10:30, 10:30-14:00, >=14:00 ET.
2. VWAP ext at trigger: <0, 0-1%, 1-2%, >=2% (sign-aware for trims).
3. Volume pace at trigger: <1.0, 1.0-1.5, >1.5 (cumvol vs 20d avg pro-rata).
4. Basket confirmation: basket_ext <0, 0-0.5%, >0.5%; basket dayret sign.
5. Relative strength day: name dayret minus basket dayret <-1%, -1..1%, >1%;
   and name minus QQQ dayret same buckets.
6. Grade proxy: A+, A, B, C (where scenario allows).
7. Prior trend: prior close above vs below daily 21 EMA.
8. Distance to ceiling (prior-20 high): price within 2%, 2-5% below, >5% below.
9. Distance to support (prior-20 low): within 5% above, 5-15%, >15%.
10. Catalyst/news proxy: volume pace >1.5 AND |dayret at trigger| >2%
    (=catalyst-proxy day) vs not. Labeled proxy, not news.
11. Prior 5-session return: <-5%, -5..0%, 0..5%, >5%.
12. Gap at open: <-2%, -2..0%, 0..2%, >2%.
13. Flush depth (B/F/N-low only): min ext that day <-3%, -3..-2%, >-2%.
14. QQQ dayret at trigger: <-0.5%, -0.5..0.5%, >0.5% (regime).
15. Two-condition combos ONLY these, fixed now:
    (a) basket_ext>0 AND above 21EMA; (b) vol pace>1.5 AND basket_ext>0;
    (c) catalyst-proxy AND basket_ext>0; (d) RS vs basket >1% AND vol>1.2;
    (e) time>=14:00 AND basket_ext>0; (f) above 21EMA AND ext 0-1%.
Short interest: NOT available point-in-time; no proxy invented. Shadow only.

## Decision rule for hypotheses
A slice becomes a shadow hypothesis only if n>=20, +1 and +5 mean >0,
win>=55% at +1, and mean beats QQQ-matched slice at +1. Otherwise report
as failed/weak. No live change regardless.
