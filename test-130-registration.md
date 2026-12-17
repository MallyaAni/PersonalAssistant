# Test #130 registration — congestion (time-at-price) zones vs swing-low zones (2026-12-17)

Trigger: SNDK Dec 16, 2026 — close $92.01, 14 of prior 20 sessions traded
through $85–$92, yet first daily swing-low support $64.62–$69.82 (24.1%
below). Ani authorized a reliable fix Dec 17, 2026; adoption only if bars
pass. This test changes NO live levels, dashboard, or desk. Coordinator
decides with evidence regardless of verdict.
Source note: ~/workspace/proactivity/sndk-support-gap-2026-12-17.md.

Question: on gap dates (first daily swing support >10% below close), does a
trailing congestion band identify nearer support that actually holds better
than the swing-low zone and dumb levels?

## Definitions (fixed before running)

Universe: 132 board tickers in zones_trendlines.json (as_of Dec 16, 2026)
minus VIX (context only per builder source string) = 131 names. Yahoo daily
OHLC, range=10y, cached in test-130/cache/. Tickers with insufficient
history contribute only dates they have; fetch failures reported, not imputed.

Evaluation dates: weekly grid — every 5th session per ticker starting at the
first session >= 2023-01-01, requiring >=260 prior sessions (full-history
swing clustering needs history; ATR/congestion need less) and >=25 forward
sessions. All constructions point-in-time at evaluation close k using bars
<= k only; a swing pivot at bar i is used only if i+5 <= k.

Control (current live construction, replicated from builder source string
in zones_trendlines.json + build_zones_v2.py primitives):
- Fractal swing lows: low_i <= low_j for all j in [i-5, i+5], over ALL
  available history up to k-5.
- Greedy seed clustering in chronological order: a pivot joins the first
  cluster whose seed is within 0.5 x ATR14 of it, else seeds a new cluster.
  Zone = [min, max] of members; single-member zone widened to
  extreme +/- 0.25 x ATR14. ATR14 = mean of last 14 true ranges at k.
- First daily support = support cluster (hi < close_k) with largest hi.
  (Inside zones, hi >= close, do not count as first support — as live.)

Congestion band (candidate):
- Trailing 60 sessions (k-59..k). Price bins of width 0.5 x ATR14 anchored
  at multiples of the width from 0: [m*w, (m+1)*w).
- A session counts for a bin if its [low, high] range intersects the bin.
- Qualifying bin: count >= 8 sessions, bin top <= close_k, bin top within
  15% below close_k (top >= 0.85 x close_k). Band = qualifying bin with the
  largest top (nearest below close); band = [bin bottom, bin top], no
  merging of adjacent bins in the primary formulation.

Dumb baselines (same band width 0.5 x ATR14, top = level):
- D1: level = 0.90 x close_k (-10% level).
- D2: level = min low of trailing 20 sessions (k-19..k).

Gap condition (event inclusion): control first support exists with
(close_k - support_hi)/close_k > 10% AND a congestion band exists.
Non-overlap: per ticker, an included event suppresses further events for
the next 20 sessions. Overlapping all-weekly version reported as sensitivity.

## Outcomes (per arm: congestion, control, D1, D2; same events)

- Entry: first session e in k+1..k+20 with low_e <= zone top.
- Classification scanning closes e..e+5 in order: first close > zone top =
  HOLD (bounce); first close < 0.98 x zone bottom = BREAK; neither within
  e..e+5 = UNRESOLVED. (Entry-day close above top = immediate hold.)
- (a) Hold rate = holds / entries. (b) Break rate = breaks / entries.
  Entry rate = entries / events also reported (arms sit at different
  distances, so conditional rates alone can mislead; unconditional
  hold-and-entered / events reported alongside).
- (c) Distance calibration: median (close_k - zone top)/close_k per arm.
- (d) False-air rate: share of events where some close in k+1..k+20 is
  <= 0.95 x close_k (fell >5%) AND no close in k+1..k+20 is below the
  congestion band bottom — price fell materially yet never lost the band
  the daily zone said wasn't there. Strict variant (no close below band
  top) reported as diagnostic.

## Bars (ALL must pass to recommend adoption; fail = formulation fails)

1. n: >= 100 events AND >= 100 congestion entries AND >= 100 control
   entries (conditional-rate comparison needs both denominators).
2. Congestion hold rate >= control hold rate + 5pp.
3. Congestion break rate <= control break rate (no worse).
4. Congestion median distance at least 5pp nearer than control median.
5. Beat dumb: congestion hold rate > D1 hold rate AND > D2 hold rate.
6. Sign of (congestion - control) hold-rate spread positive in both
   chronological halves of events (by evaluation date).

## Controls / reproduction checks (must report)

- SNDK at 2026-12-16: control first support must reproduce the live gap
  (zone approx $64.62–$69.82, >10% below $92.01 close; exact match not
  required if Yahoo history vintage differs, gap must reproduce) and a
  congestion band must exist nearer. If this fails, results are void.
- Report fetch failures, events per year, tickers contributing events.

## Sensitivity (reported, cannot rescue a primary fail)

- Bin width 0.35x / 0.75x ATR14; session threshold 5 / 12 (vs 8 primary).
  Each re-runs event selection + outcomes with that one change.
- Overlapping weekly events (no 20-session suppression).

Known limits named up front: arms sit at different distances by
construction (congestion within 15%, control >10% below), so entry is a
smaller adverse move for congestion — conditional hold rates are not a
pure like-for-like; entry/unconditional rates and dumb baselines bound
this. Survivorship: today's board applied to 2023 dates. Bin anchor at 0
is arbitrary; width sensitivity partially probes it.

No threshold edits after seeing results; any edit = new registration.
No live adoption from this test alone.
