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
