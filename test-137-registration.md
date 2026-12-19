# Test #137 registration — bull-exit early warning: EMA curvature + VIX structure (2026-12-19)
Written BEFORE running. Ani: "what about exiting in bull before correction?
emas curving signal it with vix?"

## Question
In a bull regime, do EMA flattening/curving (9/21/50 slope + curvature,
price vs EMA) combined with VIX structure deterioration (contango
flattening, backwardation flip, VIX ROC) and breadth deterioration
predict a correction early enough to exit/trim, after false-positive cost
of leaving a bull early?

## Data / universe
Yahoo daily bars, range=10y (probe: range=max returns MONTHLY bars,
334 points QQQ — discarded; 10y = 2,514 daily bars 2016-12-19..2026-12-18),
expanded universe = same 129
tickers as #135/#136 (grades + earnings log + QQQ), plus ^VIX, ^VIX3M,
^VIX9D if available. Survivorship: today's universe, names contribute
only when listed; flagged. Signal at close t uses data <= t only.
Outcomes t+1..t+10 and t+1..t+20 trading days.

## Bull gate (prior definitions, no tuning after seeing outcomes)
Market bull day: QQQ close > EMA50 and > EMA200 and drawdown from
prior-60d high > -5% (test-136 BULL, plus EMA200).
Pooled-name bull: same market bull day AND ticker close > its EMA50.
QQQ-only timing reported separately (cleanest, no cross-sectional pooling).

## Pre-registered signals (each alone, then combos)
EMA (QQQ and pooled ticker):
- E1 flatten: EMA21 5d slope >0 but < half its 20d-ago slope (curving down)
- E2 curve-neg: EMA9 slope5 <0 while price > EMA50 (short trend rolls first)
- E3 stack-break: EMA9 < EMA21 (was above 5d ago), price still > EMA50
- E4 dist-compress: price/EMA21-1 in [0,1%] after being >3% within prior 20d
- E5 slope50-flat: EMA50 slope10 <=0 while price > EMA50
VIX structure:
- V1 contango-flat: VIX/VIX3M in [0.95,1.0)
- V2 flip: VIX>=VIX3M today, was < 5d ago
- V3 vix-roc: VIX ROC5 >= +20% or ROC10 >= +30%
- V4 vix-ema: VIX > its EMA21 and VIX ROC5 >0
- V5 front-steepen: VIX9D/VIX >=1 if data exists (else declared missing)
Breadth (universe % > EMA50, % > EMA21):
- B1 breadth-fall: %>EMA50 down >=10pp in 10d
- B2 breadth-low: %>EMA50 <55% while QQQ bull
Combos (primary hypothesis):
- C1 = (E1|E2|E3) AND (V1|V2|V3)
- C2 = (E1|E2|E3) AND (V1|V2|V3) AND (B1|B2)
- C3 = E3 AND V2 (hard flip)
- C4 = any EMA signal AND any VIX signal AND breadth signal (broad)
Controls/baselines: all bull days (base rate); random bull days matched
count; EMA-only; VIX-only; price<EMA21 simple exit (late control).

## Episodes / declustering
First signal day per episode; cooldown 20 trading days per series
(QQQ or ticker) before next episode, so overlapping windows do not
inflate n. Raw signal-day counts also reported.

## Outcomes / success definition
Primary: correction = min close in next 10d <= -5% from signal close;
severe = <= -10% in next 20d. Also forward return +10/+20d,
max drawdown 10/20d, days to -5%.
False-positive cost: if no -5% in 10d, forgone return = forward +10d
return (exit to cash) and +20d; reported mean/median, and net benefit
of exit-vs-hold = -(forward return) averaged over ALL episodes
(costs 0.05% one leg). Trim 25% benefit = quarter of exit benefit.
A signal is useful only if: correction rate materially above bull base
rate AND mean exit-vs-hold >0 after costs AND n episodes >=20 (QQQ)
or >=100 pooled with day-clustering noted. Precision/recall vs all
correction episodes in bull.
Walk-forward split by year; no threshold tuning after outcomes.
No live change from this test alone; Ani decides adoption.
