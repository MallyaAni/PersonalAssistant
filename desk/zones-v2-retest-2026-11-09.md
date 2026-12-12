# Test #39 — Rebuilt zones (v2) vs the same placebo bar

**Date:** 2026-11-09 · **Verdict: FAIL — the bar is not met. Zones stay demoted.**
**Pre-registration:** experiment-register.md, "Pre-registration — #39" (written before the builder).
**Scripts/data:** `zones-v2-retest-2026-11-09.py` (protocol), `build_zones_v2.py` (construction),
`zones_v2_retest_results.json` (full results incl. every event), `zones_v2_candidate.json` (candidate build),
daily bars cached in `data/zones_v2/` (23 tickers, through 2026-11-06).

## The bar (unchanged from the v1 validation)

Pooled tracked REAL reaction rate beats tracked PLACEBO by **≥ +10pp** AND real > placebo in a
**majority of tickers with ≥3 events on both arms**.

## Result

| Arm | Events | Success | Fail | No-reaction | Reaction rate |
|---|---|---|---|---|---|
| Real (v2 zones) | 1,290 | 551 | 577 | 162 | **42.7%** |
| Placebo (shifted, virgin) | 120 | 48 | 62 | 10 | **40.0%** |

- **Pooled edge: +2.7pp** (SE ±4.7pp) — misses the +10pp bar by 7.3pp, and is statistically
  indistinguishable from zero. **Edge leg: FAIL.**
- **Majority: 9 of 17 qualifying tickers** (real wins IREN, CIFR, WULF, NVDA, WDC, STX, AVGO, PLTR,
  CLS; placebo wins QQQ, MSFT, MU, AMD, ETN, CRDO, COHR, ANET). Majority leg: met, narrowly —
  but both legs are required. **Overall: FAIL.**

For comparison, v1 (zones-validation-2026-11-09.md): real 44.8% (117/261) vs placebo 38.7% (12/31),
edge +6.1pp. The v2 rebuild — more history, weekly structure, provisional pivots, wider
0.75×ATR clustering — did **not** improve the edge; on a much larger sample (1,290 real events,
4× the v1 placebo events) the edge shrank to +2.7pp. The real-arm reaction rate itself barely
moved (44.8% → 42.7%); the placebo rate is what rose (38.7% → 40.0%). Two constructions have
now failed the same pre-stated bar. The honest statement remains the v1 verdict's: **no
demonstrated edge** — swing zones as constructed react about as often as virgin price territory
shifted 2×ATR away.

## Construction as run (as registered)

- Extremes pooled point-in-time at each knowledge date: daily fractal pivots (5-bar) over the
  trailing 252 sessions + weekly fractal pivots (5-bar, usable only after their 5-week
  confirmation elapsed, extreme date older than the trailing window) + provisional
  asymmetric-confirmation pivots from the last 5 bars (flagged).
- Full available daily history per ticker (cap ~5y; IREN from its Nov 2021 listing, 1,248 bars);
  knowledge dates from bar 252 of each series; bars through 2026-11-06.
- Greedy seed clustering at 0.75 × ATR(14); zone = [min, max] of members; v1 keep rule
  (nearest 3 per side + inside).
- Protocol verbatim from `zones-validation-2026-11-09.py`: tracked bands (entered / gapped /
  60 sessions), re-arm rule, entry = close inside from outside, reaction = +1×ATR within
  5 sessions before a close 0.25×ATR past the far edge (failure first on ties), placebo shifted
  2×ATR → 3× → 4× until virgin against the build's swing extremes. The walk code is that file's
  `run_walk_tracked` with only the builder call swapped; `_reaction`/`summarize`/`bucketize`
  are imported from it unchanged.

## Per-ticker (tracked walk)

| Ticker | Real ev | Real rate | Placebo ev | Placebo rate | Qualifies | Winner |
|---|---|---|---|---|---|---|
| IREN | 92 | 47.8% | 8 | 37.5% | yes | real |
| QQQ | 49 | 44.9% | 6 | 50.0% | yes | placebo |
| CRWV | 22 | 36.4% | 0 | — | no | — |
| NBIS | 10 | 30.0% | 1 | 0.0% | no | — |
| APLD | 68 | 36.8% | 2 | 50.0% | no | — |
| CIFR | 100 | 42.0% | 3 | 0.0% | yes | real |
| WULF | 79 | 50.6% | 9 | 33.3% | yes | real |
| CORZ | 53 | 35.8% | 2 | 50.0% | no | — |
| NVDA | 71 | 52.1% | 6 | 33.3% | yes | real |
| MSFT | 64 | 39.1% | 10 | 40.0% | yes | placebo |
| MU | 69 | 44.9% | 6 | 50.0% | yes | placebo |
| WDC | 51 | 31.4% | 6 | 16.7% | yes | real |
| STX | 51 | 41.2% | 10 | 20.0% | yes | real |
| SNDK | 6 | 33.3% | 1 | 0.0% | no | — |
| AMD | 49 | 49.0% | 6 | 50.0% | yes | placebo |
| AVGO | 46 | 50.0% | 3 | 0.0% | yes | real |
| PLTR | 48 | 45.8% | 6 | 33.3% | yes | real
...[truncated 2823 chars] |
| AAPL | 53 | 39.6% | 2 | 0.0% | no | — |
| ETN | 75 | 44.0% | 7 | 71.4% | yes | placebo |
| CRDO | 53 | 32.1% | 5 | 80.0% | yes | placebo |
| COHR | 59 | 39.0% | 7 | 57.1% | yes | placebo |
| ANET | 58 | 43.1% | 7 | 71.4% | yes | placebo |
| CLS | 64 | 43.8% | 7 | 28.6% | yes | real |

## Placement / tracking stats (pooled)

- Bands defined over the walk: real 9,375 · placebo 23,382 (placebo bands rarely overlap
  live/spent territory, so fewer are blocked at definition).
- Placebo offered 103,989 times; dropped as never-virgin at 2×/3×/4×ATR in 61,644 cases (59%).
- Entered: real 1,290 of 9,375 defined (13.8%) · placebo 120 of 23,382 (0.5%) — the placebo arm
  remains the power bottleneck (bands sit 2×ATR away in virgin territory), though at 120 events
  it is ~4× the v1 placebo sample.

## Age buckets (sessions from definition to the zone's youngest member extreme)

| Bucket | Real ev | Real rate | Placebo ev | Placebo rate |
|---|---|---|---|---|
| <3mo (<63) | 854 | 42.3% | 95 | 37.9% |
| 3–12mo (63–252) | 423 | 44.0% | 24 | 50.0% |
| >12mo (>252) | 13 | 30.8% | 1 | 0.0% |

Consistent with the v1 finding, reaction does not decay with zone age — but only 13 real events
have a youngest member older than 12 months: in the v2 build the weekly extremes mostly cluster
with (and are rejuvenated by) newer daily extremes near the same prices, so genuinely old zones
are rare in the kept set. The >12mo row is thin in both tests and supports no conclusion either way.

## Side split (pooled, context)

| Side | Real ev | Real rate | Placebo ev | Placebo rate |
|---|---|---|---|---|
| Support | 524 | 47.1% | 15 | 73.3% |
| Resistance | 766 | 39.7% | 105 | 35.2% |

Placebo support is only 15 events (shifted support bands sit far below price and are almost
never entered) — its 73.3% is noise, noted for completeness, not evidence.

## Construction checks (candidate build, `zones_v2_candidate.json`, as of 2026-11-06)

Both registered checks PASS — via the provisional-pivot mechanism:

- **(a) IREN support at/near $17.16–17.22: PASS.** Nearest support zone is [17.16–17.16],
  provisional, 1 touch, last touch 2026-11-05: $17.16 scores "zone" (distance 0), $17.22 scores
  "near" (0.06 away, inside the 2.13 cluster width). The delivering mechanism is the
  *provisional* Nov 5 low itself — the lag hole the v2 design set out to close.
  **Nuance, stated plainly:** the weekly leg does *not* independently reproduce a $17.22
  support band. IREN rose almost monotonically through 2025, so there is no weekly fractal
  *low* between Apr 2025 (5.12) and Dec 2025 (33.34); the validation's weekly [15.75–17.97]
  band was built from weekly *highs* under side-agnostic scoring — a polarity shelf this
  construction (like v1) does not convert into support. The weekly leg does contribute IREN's
  deeper kept supports ([8.55], [5.12–6.03], both weekly-sourced).
- **(b) QQQ provisional support at/near $647.05: PASS.** Support zone [647.05–647.05],
  provisional, 1 touch, last touch 2026-11-05, nearest below the 656.10 close; scores
  "zone"/"near" under both the all-bands and the provisional-support readings.
- Candidate IREN supports: [17.16] provisional · [8.55] weekly · [5.12–6.03] weekly; resistances
  [28.88] daily · [42.24–45.54] daily · [47.25–49.37] daily. QQQ supports: [647.05] provisional ·
  [593.34–610.15] daily (contains the $608 bear level) · [580.74–591.33] daily; resistances
  [721.89–728.54] · [734.58] · [737.62–748.65], all daily.

## Standing after this test

- The FAIL is a property of the *zones as a decision input*, not of the levels Ani actually
  watches: her saved levels ($17.16, $15.23, $23.34, pivots) and the ACTIVE trendlines are
  separate sources and are untouched by this verdict.
- **No promotion (registered clause):** zones remain CONTEXT ONLY everywhere — charts display,
  hook payload context, note context. The demotion from Part 1 of Ani's 2026-11-09 decision
  stays in force. Whether to try a third construction (e.g. polarity shelves, volume-profile
  shelves) or close the zones line of inquiry is Ani's call, on this verdict.
