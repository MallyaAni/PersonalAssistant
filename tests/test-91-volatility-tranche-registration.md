# Test #91 — Volatility tranche (close-based zone-to-zone): PRE-REGISTRATION

Registered 2026-12-08, BEFORE any results were computed. At Ani's direction
in chat (2026-12-08): "Set up the volatility tranche test" / "can you do it
on backtest? not forward." This document freezes the formulation, the
baselines, and the pass bar. The results file
(`test-91-volatility-tranche-results.md`) may only be written against the
definitions below; any deviation discovered during the run is reported as a
limitation, never silently absorbed.

## Problem

Ani holds IREN through wide swings and wants to know whether a bounded
tranche of the position — sold into strength at resistance zones, rebought
lower at support zones — actually adds return over simply holding that
tranche, after costs, when run mechanically on closes with point-in-time
zones. The live system already sanctions trim-into-strength on closes; this
test asks whether the mechanical zone-to-zone cycle itself carries edge, or
whether the tranche is better left alone (or traded on a dumber rule).

## Scope — what this test is NOT

- The VWAP intraday timing layer (DIP BUY / TAKE PROFIT windows) is NOT
  tested here and cannot be: there is no 1-minute bar archive, so that
  layer stays forward-judged (#87/#90). This test covers the close-based
  zone-to-zone core only.
- No Desk grade gate, no regime gate, no trend filter. The tranche rule
  below is the whole strategy.
- Backtest only. No live rule, hook, grade, level, or dashboard file is
  changed by this test, whatever the verdict.

## Data

- Instrument: IREN daily bars.
- Source: `files/data/hybrid_ohlc/IREN.csv` (the local cache the hybrid
  tests use; chosen over `data/prices/` because it carries an Open column,
  which the next-open fills require).
- Span: 1,249 sessions, 2021-11-17 → 2026-11-09 (full file).
- Integrity (checked at registration): no missing OHLC values; Close ==
  Adj Close on every row (max deviation 0.0); no splits or dividends in
  the file, so the raw OHLC series is the adjusted series; dates strictly
  increasing, no duplicates; all opens > 0.
- Point-in-time discipline: the zone construction for any session uses
  only bars strictly before that session (below). The bars themselves are
  final revised Yahoo bars — the same caveat carried by every backtest in
  this book; nothing in the run may use information from after the
  simulated date.

## Point-in-time zones (production method, reused — not reinvented)

For each session t, the zones in force are built from bars[0 .. t−1] ONLY,
by importing the production functions from
`h3-paper-trading/build_zones_trendlines.py` (the episode-method build
fixed 2026-12-07) and calling, exactly as production's daily build does:

    build_zones(bars_through_t-1, close_{t-1},
                recount_bars=bars_through_t-1,
                recount_atr=atr14(bars_through_t-1))

i.e. fractal swing pivots (PIVOT_WINDOW = 5), wick extremes clustered
within 0.5 × ATR(14) (CLUSTER_ATR_FRAC), single-extreme clusters widened
to ±0.25 × ATR(14), touches = EPISODE recounts over the same truncated
bars (EPISODE_TOL_FRAC = 0.25, EPISODE_SEP = 10), nearest KEEP_ZONES = 3
zones kept per side. No parameter is retuned for this test.

- Nearest resistance at t = `resistance[0]` of that build (the zone with
  the lowest lo above close_{t−1}).
- Nearest support at t = `support[0]` (the zone with the highest hi below
  close_{t−1}), subject to the rebuy filter below.

## Warmup and endowment

- The first 60 sessions are zone-construction warmup (production
  `build_ticker` refuses fewer than 60 bars). No signals before session
  index 60.
- At the close of session index 59, every arm (strategy, HOLD, DUMB) is
  endowed with $15,000 of IREN shares at that close (the tranche = 15% of
  a $100,000 notional position), fractional shares, no endowment cost —
  identical for all three arms, so the endowment cancels in every
  comparison.
- Tradable span: sessions index 60 … 1248 (1,189 sessions). A signal on
  the final session cannot fill (there is no next open) and is ignored.

## The strategy (tranche rule)

State machine with states IN (holding the tranche shares) and OUT (cash).
One cycle at a time.

- SELL — state IN, and close_t lies inside the nearest resistance zone in
  force at t ([res.lo, res.hi], inclusive): sell the entire tranche at
  the OPEN of session t+1. A close above res.hi does NOT trigger (the
  close must land inside the band — strength straight through the zone is
  not sold; this is the close-based analogue of the live "price must
  actually enter the zone" rule).
- REBUY — state OUT, with sell fill price S: candidate supports are the
  production support list in force at t filtered to zones with
  zone.hi < S; the nearest candidate is the first such zone in production
  order (highest hi). If close_t lies inside that zone ([sup.lo, sup.hi],
  inclusive): rebuy with all cash at the OPEN of session t+1.
- While OUT, sell signals are ignored. While IN, rebuy logic is inert.
- RUNAWAY — an OUT episode is classified a runaway if any close while the
  tranche is out exceeds (trigger-zone hi + 0.5 × ATR14_pit), where
  ATR14_pit is the atr14 of bars through the sell-signal session's t−1 —
  the same ATR that built the zones in force at the sell signal. The
  strategy never chases by construction (it can only re-enter on a
  support-zone close); the runaway label is accounting, not a separate
  state. Opportunity cost of a runaway episode =
  max(0, rebuy_fill − sell_fill) × shares_sold, expressed in % of the
  $15,000 endowment; for an episode still open at the end of the test the
  final close stands in for rebuy_fill. Total runaway opportunity cost =
  the sum over runaway episodes.
- Costs: 7.5 bps (0.075%) per side on traded notional (the house standard
  from #33), deducted from sell proceeds and from the rebuy share count.

## Baselines

- HOLD: the endowed shares are never traded. Equity marked at every close.
- DUMB (zone-free, same mechanics, same costs, same fills): state IN and
  close_t / close_{t−1} − 1 ≥ +10% → sell at open_{t+1}; state OUT and
  close_t / close_{t−1} − 1 ≤ −10% → rebuy at open_{t+1}.

## Marking and metrics

- Daily equity for every arm, marked at closes: IN → shares × close_t;
  OUT → cash on hand.
- Sub-periods: the tradable span split into 3 contiguous chunks as equal
  as possible by session count (397 / 396 / 396 sessions). A sub-period
  return = equity at its last session ÷ equity at the boundary close
  before its first session − 1. Incremental return = strategy − HOLD, in
  percentage points, per sub-period and over the full span.
- Round trip = a completed sell→rebuy pair. Round-trip return =
  shares after rebuy ÷ shares before sell − 1 (net of both sides'
  costs). Reported: round-trip count, win rate (return > 0), median
  round-trip gain, worst round trip.
- An episode still open at the end is excluded from the round-trip
  statistics and reported separately, marked at the final close with a
  hypothetical rebuy cost applied. End of test: strategy equity = cash if
  OUT, shares × final close if IN; HOLD = endowed shares × final close.
  No forced trades at the end.

## PASS BAR (frozen, verbatim)

PASS (SUPPORTED) iff ALL of:
1. the strategy's return beats HOLD's return after costs in at least 2 of
   the 3 sub-periods, AND
2. the strategy's full-span return beats DUMB's full-span return, AND
3. the strategy completes at least 10 round trips over the full span.

If round trips < 10 the verdict is INSUFFICIENT SAMPLE, regardless of
returns. If the sample floor is met and condition 1 or 2 fails, the
verdict is FAILED — reported as "this formulation failed," which is a
verdict on this formulation (close-based, close-inside-band triggers,
next-open fills, production zones), not on the broader idea of tranche
trading or on the untested VWAP timing layer.

## Known limitations (registered in advance)

- Close-based only: intraday zone touches that do not close inside the
  band are invisible to this formulation.
- Next-open fills assume execution at the printed open; the only friction
  modelled is the 7.5 bps/side cost. Gap risk is real and unmodelled
  beyond that.
- The point-in-time zone build is the computational bottleneck: one full
  production zone build per session over an expanding history. If it
  proves infeasible in reasonable time, the run stops and reports that —
  full-history (look-ahead) zones are NOT an acceptable substitute.
- Single name (IREN), single span, one market regime mix. A pass is
  evidence for this name and span, not a general law.

## Run artifacts

- Script: `files/test-91-volatility-tranche.py`
- Trade log: `files/test-91-volatility-tranche-trades.csv`
- Results: `files/test-91-volatility-tranche-results.md`
