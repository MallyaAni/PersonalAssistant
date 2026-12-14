# Test #125 — Sentiment weight + broader sentiment inputs
# (registered 2026-12-14, before results; Ani approved same day)

Question: sentiment analyst weight is 1 (value 3,
fundamental 1, rotation 0.5, technical removed Dec 10
test #101; soft veto f/s/v; sentiment bullish also
gates A+). Analyst reads EDGAR earnings-release tone
only (DeepSeek). Ani: sentiment moving market now
(ORCL beat-and-fade Dec 14, IREN lagging green peers),
weight may be too low and inputs too narrow.

Machinery: completed_grades.py verbatim (live code
path). build_panels PIT panels + tone layer.
Control = live C5-V3 exactly; CTRL reproduction
check must pass or stop. Universe = live 56 names.
Evaluation at 20-session resets (2022-10-03 anchor
grid), grade at reset close, hold to next reset.
Portfolio: equal-weight A/A+ names (cash if none),
7.5bp/side on turnover. Benchmark: universe
equal-weight same periods (dumb baseline).
Metrics: portfolio total return, max drawdown,
mean/std of 20d periods; pooled A+ and A/A+ forward
20d mean/median/hit/excess vs universe median that
reset; A/A+ minus B/C spread; grade counts.
Regimes: SPY trailing-60d up/down at reset;
first/second half of resets. n reported everywhere.
Overlapping daily pooling NOT used for verdicts.

Part 1 (one change): sentiment raw weight
1 -> 1.5 / 2 / 3, everything else live-identical
(normalisation and vote thresholds as live code).
Bars for a weight to pass, vs control:
1. Portfolio total return higher AND maxDD no more
   than 2pp worse.
2. A/A+ pooled fwd20 excess mean higher.
3. Regime halves: better portfolio period-mean in
   at least one half, worse by >0.3pp/period in
   neither.
4. A+ count between 0.5x and 2x control (no
   collapse/explosion of the buy list).
Pass -> candidate for Ani adoption (smallest passing
weight preferred). Fail all -> keep weight 1.

Part 2 (broader inputs, honestly PIT only):
Standalone candidates from local data:
a. Peer-flow: trailing 5d log return minus universe
   median (relative flow; rotation analyst is AI-vs-
   software 60d spread, not this).
b. Volume surge: 5d mean dollar volume / 60d mean,
   log.
c. Earnings reaction: 1d return on latest tone
   reaction_date, carried 20 sessions (post-earnings
   drift direction; fade is the opposite sign and
   would need its own registration if this fails
   signed-negative).
d. Short interest: days_to_cover level, PIT by
   publication_date (group7_short_interest.csv;
   coverage subset stated; sign: high DTC = bearish
   positioning, score = -DTC).
Standalone gate at resets: top-vs-bottom quintile
fwd20 spread > 0 AND Spearman IC > 0 in both
halves. Only gated candidates enter Part 2b:
sentiment score = rank_blend(tone, candidate),
weight 1, all else live; judged by Part 1 bars.
Not backtestable locally (no PIT archive): news
headline tone, options IV/skew, analyst revisions.
No hindsight proxies for these; forward collection
only if Ani wants.
Adoption is Ani's. Live grades unchanged by test.

## Outcome (2026-12-14)
Window: 52 resets, 2022-10-03..2026-10-27, 56 names.
Control reproduced exactly (CTRL match, variant(1)
== live C5-V3). Control: port +750.8% (bench EW
+463.2%), maxDD -46.7%, period mean +4.91%/20d,
A+ n=105 excess +5.23% hit 62%, A/A+ excess +2.37%.
Part 1 FAIL all weights: w1.5 +554.1%, w2 +534.7%,
w3 +593.9%; A/A+ excess falls to ~+1.9% each; both
halves worse. Mechanism: higher sentiment weight
lets tone-bullish names into A (319->511 at w1.5)
and A+ (105->227 at w2, excess +5.23%->+2.99%):
dilution, not sharpening. Drawdown improves
(-46.7%->-39.5% at w3) but return cost is larger.
Keep sentiment weight 1.
Part 2 standalone gates: peer-flow FAIL (h1 spread
-0.94pp, IC -0.015; h2 strong +4.33pp — recent
regime only, exactly Ani's observation, not stable);
earnings reaction FAIL (17/52 resets covered, h1
spread -0.33pp); short interest FAIL (h1 spread
-0.40pp). Volume surge PASS both halves (spread
+2.42/+2.86pp, IC +0.022/+0.026).
Part 2b blend tone+vol-surge, weight 1: PASS all
bars. Port +861.3%, maxDD -43.1%, period +5.05%,
halves 4.60/5.50 vs control 4.43/5.40, A+ n=112
excess +5.27% hit 60%, A/A+ excess +2.48%, spread
+1.28%. Cost sensitivity 0/15bp preserves ranking.
Caveats: period-mean gain modest (+0.14pp/20d),
down-regime periods worse (8.47 vs 9.71, n=9),
universe is today's 56 names (survivorship,
inherited), vol surge is attention/flow not news
sentiment. News tone / IV-skew / revisions: no PIT
archive, not backtestable, forward-collect only.
Verdict: do NOT raise sentiment weight. Candidate
for Ani adoption: blend volume-surge into sentiment
score at weight 1 (forward paper track first is the
conservative route). Live grades unchanged.
