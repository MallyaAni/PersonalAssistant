# Test #137 summary — bull-exit early warning: EMA curvature + VIX structure (2026-12-19)
Registration: ../test-137-registration.md (before running; range=max
monthly-bar bug caught and discarded, rerun range=10y daily).
Data: Yahoo daily 2016-12-19..2026-12-18, 127/129 tickers loaded
(DRAM, Q failed), QQQ bull days 1,464. Episodes declustered 20d.
Bull: QQQ >EMA50 & >EMA200, drawdown60 >-5%. Pooled: + ticker >EMA50.

## Plain verdict
NO — EMA curving + VIX structure does NOT signal exit in bull.
The combo is worse than doing nothing: in a bull, EMA flattening +
VIX contango flattening/ROC spike marks a dip that bounces, not a
correction start. Exiting on it loses money vs holding, every cell,
QQQ and pooled, 10d and 20d. Holding strong in bull (test-136)
extends to exit timing: early-warning exits are false positives
~87-96% of the time at QQQ level.

## QQQ (cleanest; base = all bull days)
Base: n=1,464d, -5% in 10d 10.5%, -10% in 20d 4.9%, ret10 +0.62%,
ret20 +1.17%. Exit benefit base -0.67pp/10d (holding wins).
- C1 EMA+VIX combo: n=24, corr5/10 4.2% (BELOW base), corr10/20 0%,
  ret10 +1.25%, exit benefit -1.30pp, FP 95.8%, forgone +1.51%/10d.
- C2 +breadth: n=18, corr 5.6%, exit -1.05pp, FP 94.4%.
- C4 broad any-EMA+any-VIX+any-breadth: n=38, corr 5.3%, exit -1.25pp.
- EMA only: n=54, corr 13.0%, ret10 +1.36%, exit -1.41pp, FP 87%.
- VIX only: n=35, corr 5.7%, ret10 +1.83%, exit -1.88pp, FP 94.3%.
  VIX spike in bull = buyable dip, strongest anti-signal.
- Best single: E4 distance-compress (price back to EMA21 after >3%
  extension): n=35, corr5/10 20.0% (~2x base), but ret10 still
  +0.77%, exit -0.82pp, FP 80%. Risk rises, exit still loses.
- E3 stack-break 9<21: n=13, corr 7.7%, ret10 +0.15%, exit -0.20pp
  (least-bad), FP 92.3%. Trim25 cost only -0.05pp/10d.
- V4 VIX>EMA21+ROC>0: n=59, corr 13.6%, exit -0.45pp.
- Breadth fall/low: corr ~10%, exit -0.47..-1.19pp. No lift.
- C3 hard flip (9<21 + backwardation flip): n=0 in bull gate —
  by the time both flip, QQQ has already left the bull gate.
Walk-forward C1 by year: corr5/10 hit only 2018 (1/4); 2019-2026
episodes 0% correction in 10d, exit benefit negative 6 of 8 years.

## Pooled names (127 tickers, day-clustered — n overstates independence)
Base: -5%/10d 27.5%, ret10 +1.10%, exit -1.15pp.
- C1: n=1,625/128d, corr 24.4% (below base), ret10 +2.44%,
  exit -2.49pp, FP 75.6%. Combo names bounce hardest.
- C2: corr 26.2%, exit -2.29pp. C4: corr 33.2%, exit -1.09pp.
- Breadth-only / E5 slope50-flat: corr 31-32%, exit ~-1.0..-1.5pp.
- E3 stack-break: corr 29.9%, ret10 +0.41%, exit -0.46pp (least-bad).
- V2 backwardation flip pooled: ret10 +4.16% — dip-buy, not exit.

## Interpretation / limits
1. Bull gate itself is the filter: once drawdown exceeds -5% or
   EMA50 breaks, regime is correction (test-136 rules), not bull-exit.
   Early signals inside bull mostly fire on noise dips.
2. Horizon 10/20d pre-registered. Some episodes preceded larger
   falls after 20d (e.g. C1 2025-02-03: +4.1%/10d, -4.4%/20d) —
   signal may be early, but exit-and-wait cost over 10-20d is real
   and re-entry rule was not part of this test.
3. Survivorship: today's 129 names; pooled breadth is today's
   universe backfilled. QQQ result does not depend on that.
4. Correction definition -5% close-to-close min; intraday lows
   would raise all rates including base.

## Recommendation (Ani decides, nothing live changed)
Do NOT adopt bull-exit on EMA curvature + VIX structure.
Use as context only: E4/E3 = risk slightly up, tighten trim
discipline / no new adds; VIX spike in bull = do not panic-exit.
Actual exit trigger remains regime change itself: close below
EMA50 / drawdown beyond -5% / backwardation persisting — then
correction rules apply. If Ani wants, next test: exit + re-entry
pair (exit on E3, re-enter reclaim EMA21) and 60d horizon,
pre-registered separately.
Files: run.py, results.json.
