# Test #126 — Destination filter stack: which gates earn their place?
# (registered 2026-12-14 evening, before results; Ani directed fix)

Context: risk-transfer destination filters (Dec 6 spec, Buddy
defaults, never tested as a stack): grade A/A+, RS top decile
(20d vs QQQ), room >=1.5 ATR to resistance, safety >=0.5 ATR
above support low, earnings >5 trading days (fail-closed if
missing), extension <=EMA21+1 ATR, correlation <0.80, cap 35%.
Dec 14: GOOGL fails only RS (30/55), CRWV fails safety +
earnings-missing + RS (49/55); nothing eligible. Ani: will not
hold cash, same volatility okay. Brake already removed Dec 14.

Data bug found before registration: earnings_dates.json stale;
CRWV next earnings 2027-02-25 (Yahoo calendar), MU 2026-12-17
(file said 12-23). Fetcher fixed to merge calendar date; file
refetched. Missing-date fail-closed is a data bug, not a filter.

Question: does the full stack pick better destinations than
simpler grade+location rules, or does it just pick nothing?

Machinery: PIT grades at 20-session resets (grade_actions_
history, anchor 2022-10-03), local price CSVs, earnings dates
(actual dates; announced 2-4wk ahead = standard PIT approx).
52 resets with forward window. One destination pick per reset
(cash if none), forward 20 sessions, 15bp round-trip cost per
pick. Location/room/safety use trailing-60-session swing
extremes as zone PROXY (live zones are fractal clusters; proxy
stated, not identical): at-support = close within 1.0 ATR above
60d low; breakout = close above prior-60d high; room =
(60d high-close)/ATR; safety = (close-60d low)/ATR.
Correlation/cap are source-specific, excluded from picker test
(audited separately; cap is sizing, corr is diversification).

Variants (pick 1 from A/A+, cash if none):
V0 current stack: RS top decile + room>=1.5 + safety>=0.5 +
   earnings>5td (fail-closed) + extension; rank RS desc.
V1 grade+location+room: (at-support OR breakout) + room>=1.5
   (room waived on breakout); rank room desc.
V2 V1 + earnings>5td (missing = pass, data fixed).
V3 grade+room>=1.5, RS as ranking only (pick max RS).
V4 grade only, pick max RS.
V5 V2 ranked by RS desc (RS tiebreak, not gate).
Baselines (dumb): cash (0), random A/A+ (mean of A/A+ fwd20),
hold-source proxy (mean of below-A fwd20), QQQ fwd20.

Bars for a variant to be adoptable:
1. Mean fwd20 (net) > cash AND > random-A AND > hold proxy.
2. Both halves: mean > random-A in each half.
3. Compounded reset series maxDD no >5pp worse than random-A.
4. Usability: picks in >=30% of resets (Ani will not hold cash;
   a filter that picks nothing fails its purpose).
Winner = highest mean among passing; tie -> simpler.
If none pass: implement least-bad Ani-consistent version
(grade+location+room+earnings, RS ranking) labeled Ani's
explicit choice, NOT validated. Adoption of validated winner
is pre-authorized by Ani's Dec 14 "fix it properly" direction;
report verdict either way. n reported everywhere.

## Outcome (2026-12-14)
51 resets. Baselines mean fwd20: cash 0, random-A +4.34%
(maxDD -29.4%), hold-below-A +3.97%, QQQ +2.08%.
V0 current stack: picks 6/51 (12%), mean ~0.00%, total -2.7% —
fails usability and every beat bar. The stack picks nothing.
V1 grade+loc+room: picks 59%, mean +2.55%. V2 +earnings:
55%, +3.38%. V3 grade+room/RS-rank: 98%, +7.35%, both halves
beat random-A, but maxDD -48.8% fails DD bar. V4 grade/RS:
+2.90%, DD -57.2%. V5 V2 RS-ranked: 55%, +5.18%, total
+751.6%, maxDD -22.9% (better than random-A), beats cash/
random-A/hold on mean; fails both-halves (H1 +2.85% vs
random-A +3.73%; H2 +7.41% vs +4.93%).
VERDICT: no variant passes all bars. Per registration,
implement Ani-consistent grade+location+room+earnings,
ranked by room (snapback; Ani Dec 14 same-volatility-ok,
will not hold cash) — labeled Ani's explicit choice, not
validated. RS/safety/extension/correlation demoted to
info/ranking. V3 is a future-test candidate, not adopted
on hindsight. Earnings data bug fixed (calendar merge;
CRWV 2027-02-25, MU 2026-12-17); recently-reported names
with no next date scheduled pass earnings gate.
Live Dec 14: CRWV + GOOGL eligible; IREN->CRWV 612 sh
(15% step 1,800 sh), corr 0.84 noted not gated.
