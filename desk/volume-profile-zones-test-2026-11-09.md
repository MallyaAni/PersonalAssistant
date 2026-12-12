# Test #40 — Volume-profile shelves vs the same placebo bar

**Date:** 2026-11-09 · **Verdict: FAIL — the bar is not met, on both legs. Per the
pre-agreement, the zones line closes: zones stay context/display only, permanently,
absent a new instruction from Ani.**
**Pre-registration:** experiment-register.md, "Pre-registration — #40" (written before the builder).
**Scripts/data:** `volume-profile-zones-test-2026-11-09.py` (protocol),
`build_zones_vp.py` (construction), `zones_vp_retest_results.json` (full results incl. every
event), `zones_vp_candidate.json` (candidate build), daily bars = the #39 cache in
`data/zones_v2/` (23 tickers, through 2026-11-06 — same series, same knowledge-date cadence).

## The bar (unchanged from the v1 validation and #39)

Pooled tracked REAL reaction rate beats tracked PLACEBO by **≥ +10pp** AND real > placebo in a
**majority of tickers with ≥3 events on both arms**.

## Result

| Arm | Events | Success | Fail | No-reaction | Reaction rate |
|---|---|---|---|---|---|
| Real (VP shelves) | 1,259 | 581 | 397 | 281 | **46.1%** |
| Placebo (shifted, virgin) | 263 | 136 | 112 | 15 | **51.7%** |

- **Pooled edge: −5.6pp** (SE ±3.4pp) — the placebo bands reacted *more* often than the real
  shelves. The edge misses the +10pp bar by 15.6pp and sits ~1.6 SE *below zero*. **Edge leg: FAIL.**
- **Majority: 9 of 21 qualifying tickers** (real wins CIFR, WULF, NVDA, MSFT, MU, AMD, AAPL,
  COHR, CLS; placebo wins IREN, QQQ, APLD, CORZ, WDC, STX, SNDK, AVGO, PLTR, ETN, CRDO, ANET).
  **Majority leg: FAIL** (in #39 it had narrowly passed; here both legs fail).
- The placebo arm is the best-powered of the three tests (263 events vs #39's 120 and v1's 31),
  because VP shelves are wide and their shifted copies are correspondingly landable. The
  "underpowered placebo" caveat that softened the v1 verdict does not apply here.

Three constructions have now faced the same pre-stated bar: swing pivots 1y (**+6.1pp**),
swing pivots full-history/weekly/provisional (**+2.7pp**), volume-profile shelves (**−5.6pp**).
The volume construction — the genuinely different information source — produced the *worst*
separation of the three: not a smaller edge, a negative one.

## Construction as run (as registered)

- At each knowledge date: trailing 252 sessions; price bins of 0.25 × ATR(14) anchored at the
  window's lowest low; each session's volume distributed across the bins its [low, high] range
  overlaps, in proportion to overlap length (zero-range sessions assign full volume to the
  close's bin); median over bins that received any volume; a SHELF is a maximal contiguous run
  of bins each ≥ 1.5 × that median; band = [lowest bin low, highest bin high]; v2 keep rule
  (nearest 3 entirely below / entirely above the close, plus any shelf containing the close).
- **Approximation, as registered:** daily bars smear volume uniformly across the day's range;
  true intraday volume-at-price is unavailable historically. A shelf means "levels the trailing
  year's ranges overlapped with heavy total volume," not "levels where volume verifiably
  transacted." This approximation is a real limitation of the construction — but it is the
  construction that was registered, and the placebo arm faced the same daily-bar data.
- Protocol verbatim from `zones-validation-2026-11-09.py` via the #39 script: tracked bands
  (entered / gapped / 60 sessions), re-arm rule, entry = close inside from outside, reaction =
  +1×ATR within 5 sessions before a close 0.25×ATR past the far edge (failure first on ties),
  placebo shifted 2×ATR → 3× → 4× until virgin against the build's trailing-252 fractal swing
  extremes (band extended by one bin width each side). The only additive change: each band
  carries its source shelf's strength for the registered tercile report.

## Registered secondary reports

**Reaction by shelf strength** (terciles of source-shelf volume multiple; cuts 1.69 / 2.00,
computed on the pooled real events; placebo inherits its source shelf's strength):

| Tercile | Real ev | Real rate | Placebo ev | Placebo rate |
|---|---|---|---|---|
| T1 (weakest) | 419 | 41.1% | 174 | 48.3% |
| T2 | 420 | 46.7% | 77 | 58.4% |
| T3 (strongest) | 420 | 50.7% | 12 | 58.3% |

There IS a strength gradient inside the real arm (41.1% → 46.7% → 50.7%) — stronger shelves
react more. It does not rescue the construction: at every tercile the placebo rate is at or
above the real rate. Strength is apparently proxying for properties of the source region
(band width, local volatility) that the shifted placebo copy inherits, not for volume-specific
support/resistance. (Placebo tercile counts are lopsided — 174/77/12 — because placement and
entry select on the source shelf's surroundings.)

**Age buckets** (age = sessions from definition to the shelf's youngest contributing session;
the trailing-252 build structurally caps this at 252, so >12mo is empty by construction,
as registered):

| Bucket | Real ev | Real rate | Placebo ev | Placebo rate |
|---|---|---|---|---|
| <3mo (<63) | 1,228 | 46.0% | 235 | 51.9% |
| 3–12mo (63–252) | 31 | 51.6% | 28 | 50.0% |
| >12mo (>252) | 0 | — | 0 | — |

Nearly all VP events come from shelves price traded in recently — the volume profile is
dominated by the current regime's ranges — and in that dominant bucket placebo beats real by
5.9pp. The thin 3–12mo bucket is a wash.

**Side split (context):**

| Side | Real ev | Real rate | Placebo ev | Placebo rate |
|---|---|---|---|---|
| Support | 670 | 50.4% | 93 | 65.6% |
| Resistance | 589 | 41.3% | 170 | 44.1% |

Unlike #39 (placebo support n=15, dismissed as noise), the placebo support arm here has 93
events and beats real support by 15.2pp. Shifted-down virgin bands below price "acted as
support" two times in three — consistent with the reaction geometry rewarding any wide band
sitting under a drifting price, volume or no volume.

## Per-ticker (tracked walk)

| Ticker | Real ev | Real rate | Placebo ev | Placebo rate | Qualifies | Winner |
|---|---|---|---|---|---|---|
| IREN | 69 | 39.1% | 16 | 75.0% | yes | placebo |
| QQQ | 61 | 52.5% | 20 | 65.0% | yes | placebo |
| CRWV | 19 | 36.8% | 2 | 50.0% | no | — |
| NBIS | 20 | 25.0% | 2 | 100% | no | — |
| APLD | 67 | 43.3% | 9 | 66.7% | yes | placebo |
| CIFR | 70 | 60.0% | 8 | 50.0% | yes | real |
| WULF | 43 | 58.1% | 8 | 25.0% | yes | real |
| CORZ | 33 | 48.5% | 6 | 66.7% | yes | placebo |
| NVDA | 55 | 41.8% | 12 | 41.7% | yes | real |
| MSFT | 65 | 50.8% | 18 | 50.0% | yes | real |
| MU | 62 | 45.2% | 11 | 18.2% | yes | real |
| WDC | 50 | 42.0% | 17 | 52.9% | yes | placebo |
| STX | 58 | 32.8% | 18 | 61.1% | yes | placebo |
| SNDK | 16 | 50.0% | 3 | 100% | yes | placebo |
| AMD | 73 | 53.4% | 14 | 50.0% | yes | real |
| AVGO | 59 | 54.2% | 6 | 83.3% | yes | placebo |
| PLTR | 74 | 48.6% | 8 | 50.0% | yes | placebo |
| AAPL | 67 | 38.8% | 12 | 16.7% | yes | real |
| ETN | 86 | 53.5% | 16 | 62.5% | yes | placebo |
| CRDO | 63 | 30.2% | 18 | 44.4% | yes | placebo |
| COHR | 65 | 46.2% | 7 | 14.3% | yes | real |
| ANET | 34 | 38.2% | 14 | 57.1% | yes | placebo |
| CLS | 50 | 50.0% | 18 | 44.4% | yes | real |

IREN — the name the system leans on most — is the starkest single result: its shelves reacted
39.1% (69 events) while its shifted placebos reacted 75.0% (16 events).

## Placement / tracking stats (pooled)

- Bands defined over the walk: real 2,939 · placebo 2,212. Entered: real 1,259 (42.8% of
  defined — VP shelves are wide, so closes land in them often) · placebo 263 (11.9%).
- Placebo offered 48,484 times; dropped as never-virgin at 2×/3×/4×ATR in 27,223 cases (56%).

## Construction sanity checks (candidate build, `zones_vp_candidate.json`, as of 2026-11-06)

Both registered checks PASS:

- **(a) QQQ overhead shelf near $709–726: PASS.** The VP build's nearest resistance shelf is
  **[705.13–725.90]** (strength 2.95× median, 20.7% of the trailing year's volume, 82 sessions
  contributing, last touched 2026-10-29) — it overlaps the validation's closes-based congestion
  shelf $709.35–725.97 almost exactly. Two unrelated methods (close counts vs volume-at-price)
  put QQQ's supply shelf in the same place. QQQ's other shelves: supports [592.98–630.36]
  (strength 3.49 — the strongest shelf in QQQ's profile, 44.2% of volume, contains the $608
  bear level) and [584.67–588.83] (1.51); resistance [738.36–742.51] (1.69).
- **(b) IREN overhead shelf near $39–46: PASS.** IREN's profile has exactly ONE shelf:
  **[34.91–49.11]** overhead (strength 2.70, 56.8% of the trailing year's volume, 181 sessions,
  last touched 2026-10-12), overlapping the registered reference span [39.34, 45.73]. It is
  wide — it is the whole 2025–26 distribution IREN fell out of. **IREN has NO support shelf at
  all**: below the $21.64 close, no bin accumulated 1.5× the median volume — price fell through
  the lower range too fast to build one, the same finding as the validation's congestion
  prototype ("congestion adds no downside zone in a breakdown"), now from volume itself.

The sanity checks say the build finds the shelves a human would draw. The placebo bar says
those shelves do not make price react any more than identical bands placed in virgin
territory do. Both can be true: the shelves describe where volume *was*, not where price
will turn.

## Standing after this test

- **FAIL, both legs, with the best-powered placebo arm of the three tests.** Per the
  pre-agreement recorded in the #40 pre-registration, **the zones line closes**: v1, v2 and
  the volume-profile construction have all failed the same pre-stated bar, and the third
  failure is a negative edge, not a near miss.
- **No promotion (registered clause):** zones remain CONTEXT ONLY everywhere — charts
  display, hook payload context, note context. Nothing live was touched by this task. Any
  future re-promotion requires a new instruction from Ani.
- As with #39, this verdict is about *zones as a decision input*, not about the levels Ani
  actually watches: her saved levels ($17.16, $15.23, $23.34, pivots) and the ACTIVE
  trendlines are separate sources and are untouched by it.
