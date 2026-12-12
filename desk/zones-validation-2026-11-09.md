# Zones Validation — 2026-11-09

**Question (Ani):** are the support/resistance zones properly done, and do they
mean anything where they're used in decisions (watchlist hook triggers, the
notes' Buy/exit conditions, the watchlist ranking, the ensemble's
zone/trendline leg)? Usage was already confirmed. This report tests the
construction itself. Offline only — nothing live was modified.

**Method under test** (from `h3-paper-trading/build_zones_trendlines.py`):
fractal swing pivots (5 bars each side) on ~1y Yahoo daily bars; swing
extremes clustered within 0.5×ATR(14) into bands with touch counts; nearest
3 support below / 3 resistance above the last close.

Data: Yahoo daily bars, 2 years (2024-11-11 → 2026-11-06, 499 bars; CRWV 406
from IPO, SNDK 436), all 23 tickers in `zones_trendlines.json`. Part 2 window
builds for IREN/QQQ use the same data plus full history (IREN 1,248 bars
since its 2021 listing; QQQ capped at 5y, 1,253 bars). Where a one-shot build
on my data (as of the Nov 6 close) can be compared with the live file (as of
Nov 9), it matches — the 1y IREN build reproduces the live file exactly
(no support zones; resistance 28.88 / 42.24–43.72 / 45.35–45.54), and QQQ's
clusters match the live file's.

---

## Bottom line

**The zones FAIL the pre-stated dumb-baseline bar.** Pooled across 23
tickers, real zones reacted 44.8% of the time vs 38.7% for placebo bands —
a +6.1pp edge against a pre-stated bar of +10pp, with a standard error of
~±9pp (95% CI roughly −12pp to +24pp: statistically indistinguishable), and
real beat placebo in only 1 of the 4 tickers that had enough placebo events
to compare. At 4 of 5 alternative parameter settings, the placebo point
estimate is **equal to or higher than** the real zones'. Separately, the
construction has three quantified gaps: the freshest swing extreme is
invisible for 5 sessions (right now that hides the two most important
levels on the board — IREN's and QQQ's Nov 5 lows); the 1y window hides
older structure that demonstrably acted (IREN's $17.16 is an August 2025
swing low, 6 cents from the Nov 5 low, invisible in the live file); and
many "zones" are zero-width single prices that a daily close can barely
ever land in.

**Recommendation:** zones *as constructed* have not earned decision weight.
They should come out of the decision logic (hook triggers, Buy/exit
conditions, ranking, ensemble leg) — or be demoted to context/display —
until a rebuilt method passes this same placebo bar. A rebuild has clear
directions from Part 2: longer history (2y/full), provisional pivots for
the unconfirmed tail, and touch-based (intraday) testing rather than
close-landing.

---

## Part 1 — Do the zones act as support/resistance?

### Design (fixed before running; one correction disclosed)

- **Walk-forward, point-in-time.** Zones rebuilt from data up to each
  knowledge date only. Build window: trailing 252 bars (mirrors the live
  1y fetch); an expanding-window walk (all bars to date, min 252) supports
  the age analysis.
- **Reaction.** Entry = a close inside the band, approached from outside.
  Over the next 5 sessions, with the entry close as reference and ATR at
  the entry session: support *succeeds* if a high reaches entry + 1×ATR
  before any close below band low − 0.25×ATR; *fails* if the failure close
  comes first; *no-reaction* if neither (counts as not reacted). Resistance
  symmetric.
- **Placebo (one fixed method).** Each kept real band shifted away from
  price by 2×ATR (support down, resistance up); the shifted band must be
  virgin — no swing extreme within the band extended by one cluster width
  on both sides — else 3×ATR, then 4×ATR, else dropped (10,840 of 28,409
  offered bands, 38%, never placed).
- **Primary comparison — tracked bands.** Real and placebo bands are
  defined at a knowledge date and then tracked forward under *identical*
  rules: live until entered, closed through ("gapped"), or 60 sessions
  old; territory can't be redefined until price closes back outside it
  (re-arm). Only the price location differs: swing history vs none.
- **Correction disclosure.** The first implementation re-defined placebo
  bands daily and checked entry only the next session, which required a
  >2×ATR one-day landing inside a narrow band — mechanically unreachable
  (0 events from ~17,000 placed bands). It was replaced by the tracked
  design, applied to both arms, before any verdict was drawn.
- **Production reference.** A daily-rebuild walk (bands rebuilt every
  session, as the live system does) gives the real zones' production-
  faithful rate: **41.3% (133/322)**.
- **Verdict bar (pre-stated).** Decision-grade requires pooled real −
  placebo ≥ +10pp **and** real > placebo in a majority of tickers with
  ≥3 events on both arms.

### Results — pooled

| Arm | Events | Success | Fail | No-reaction | Reaction rate |
|---|---|---|---|---|---|
| Real zones (tracked) | 261 | 117 | 129 | 15 | **44.8%** |
| Placebo bands (tracked) | 31 | 12 | 18 | 1 | **38.7%** |
| Real zones (daily rebuild, production reference) | 322 | 133 | 163 | 26 | 41.3% |

Edge: **+6.1pp** (bar: +10pp — **not met**). Per-ticker: only 4 tickers
have ≥3 events on both arms (MSFT, ETN, AMD, ANET); real wins 1 of 4
(AMD 75.0% vs 66.7%; MSFT 11.1% vs 50.0%; ETN 32.0% vs 50.0%; ANET 25.0%
vs 66.7%) — majority test **not met**.

**The placebo arm is underpowered, and that is itself a finding.** Of
10,186 tracked placebo bands, only 31 (0.3%) produced a close-entry within
60 sessions: 53% expired untouched, 28% were closed through without a
close ever landing inside. Real bands: 261 of 2,223 defined (11.7%)
entered; 62% were closed through, 18% expired. Bands placed 2–4×ATR into
virgin territory are usually blown through or never reached — and many
bands in *both* arms are zero-width single prices (e.g. QQQ's live support
"zones" at 661.14 and 610.15), which a daily close can essentially never
land in. Mean time from definition to entry: real 9.4 sessions, placebo
30.8. So read the verdict precisely: **the zones did not beat placebo by
the required margin, on a placebo sample too small to prove a negative
either** — but the burden of proof sits on the zones, and they didn't
carry it. The sensitivity table below makes it worse, not better.

### Zone age — how far back is far enough? (evidence, not intuition)

Reaction rate by the age of the zone's youngest swing extreme at
definition (tracked walk; placebo inherits its source zone's age):

| Bucket | Real (trailing-252 build) | Real (expanding build) | Placebo (expanding) |
|---|---|---|---|
| <3 months | 41.5% (n=147) | 41.7% (n=156) | 47.6% (n=21) |
| 3–12 months | 49.1% (n=114) | 51.4% (n=144) | 30.0% (n=10) |
| >12 months | — (structurally impossible) | 58.3% (n=12) | — (n=0) |

Real-zone reaction does **not** decay with age in this sample — it rises.
Old zones, when price finally returns to them, act at least as often as
fresh ones. Caveats: the >12mo bucket is thin (n=12, and it only exists
under an expanding build the live system doesn't use), placebo age cells
are too small to pair against, and old-zone events are a selected set
(price returning after a long excursion). But there is **no evidence here
for expiring zones by age** — the binding constraint on old structure is
not that it stops working; it's that the 1y window and the nearest-3 keep
rule make it invisible (Part 2b). "How far back" should be decided by
coverage of levels that acted — and on that measure 1y is too short.

### Per-ticker (tracked walk; daily-rebuild reference alongside)

| Ticker | Real ev | Real rate | Placebo ev | Placebo rate | Daily-ref rate (ev) |
|---|---|---|---|---|---|
| IREN | 16 | 56.2% | 2 | 50.0% | 47.4% (19) |
| QQQ | 6 | 33.3% | 0 | — | 54.5% (11) |
| CRWV | 16 | 31.2% | 0 | — | 17.6% (17) |
| NBIS | 5 | 0.0% | 2 | 0.0% | 0.0% (5) |
| APLD | 10 | 60.0% | 0 | — | 41.7% (12) |
| CIFR | 21 | 47.6% | 1 | 0.0% | 46.4% (28) |
| WULF | 21 | 71.4% | 1 | 100% | 68.0% (25) |
| CORZ | 22 | 40.9% | 2 | 0.0% | 32.0% (25) |
| NVDA | 15 | 40.0% | 2 | 0.0% | 38.1% (21) |
| MSFT | 9 | 11.1% | 4 | 50.0% | 16.7% (12) |
| MU | 3 | 66.7% | 1 | 100% | 50.0% (2) |
| WDC | 1 | 0.0% | 0 | — | 20.0% (5) |
| STX | 5 | 80.0% | 0 | — | 75.0% (8) |
| SNDK | 3 | 33.3% | 2 | 0.0% | 0.0% (3) |
| AMD | 12 | 75.0% | 3 | 66.7% | 84.6% (13) |
| AVGO | 9 | 44.4% | 0 | — | 50.0% (14) |
| PLTR | 16 | 62.5% | 0 | — | 53.3% (15) |
| AAPL | 1 | 100% | 1 | 0.0% | 57.1% (7) |
| ETN | 25 | 32.0% | 4 | 50.0% | 37.0% (27) |
| CRDO | 6 | 33.3% | 1 | 0.0% | 11.1% (9) |
| COHR | 4 | 50.0% | 1 | 100% | 50.0% (4) |
| ANET | 12 | 25.0% | 3 | 66.7% | 21.4% (14) |
| CLS | 23 | 34.8% | 1 | 0.0% | 30.8% (26) |

Dispersion is wide (0% to 80% on the real arm) with no consistency story —
the names where zones "work" (WULF, STX, AMD) are not the names where the
system leans on them most.

---

## Part 2 — Construction gaps, quantified

### (a) Confirmation lag — the freshest level is invisible for 5 sessions

The 5-bar fractal cannot confirm a swing extreme until 5 sessions after
it prints. Adding asymmetric-confirmation *provisional* pivots (extremes
in the last 5 bars that are the max/min over their visible window) as of
the Nov 6 close:

- **IREN:** exactly one provisional pivot exists — the **Nov 5 low,
  $17.16**. Confirmed support today: **none at all**. With the provisional
  pivot, a support zone [17.16, 17.16] appears — the only support the
  method can offer, at the level that just stopped a 17% fall.
- **QQQ:** one provisional pivot — the **Nov 5 low, $647.05**. With it,
  [647.05, 647.05] becomes the *nearest* support (confirmed-only nearest
  is 610.15 in the Nov 6 build; 661.14 in the Nov 9 live file because
  price moved above it).

The Nov 5 extremes first become confirmable in the build after the
Nov 12 close — a full week in which the system's zone map has a hole
exactly where price just turned. Any rebuild should carry provisional
(unconfirmed) pivots as flagged, lower-weight zones.

### (b) History window — "are you looking far back enough?" No.

One-shot builds with the identical method, only the history changes
(as of Nov 6 close; scores against Ani's known levels: **zone** = level
inside a cluster band; **near** = within one cluster width of a band).

**IREN** (levels: 17.16, 15.23, 23.34, 24.50, 27.59, 30.68)

| Window | Support kept | 17.16 | 15.23 | 23.34 | 24.50 | 27.59 | 30.68 |
|---|---|---|---|---|---|---|---|
| 1y (live) | *none* | absent | absent | absent | absent | near (28.88) | near (30.76) |
| 2y | 17.22, 14.72, 8.28–9.97 | **near (17.22, 0.06 away)** | near (14.72, 0.51) | absent | absent | near | near |
| Full daily (since 2021 listing) | 17.22, 14.72, 11.21–13.56 | near (17.22) | **zone ([14.95–16.09], 6 touches)** | absent | absent | near | near |
| Weekly pivots, full history | 5.12–8.55, 1.02–4.15 | **zone ([15.75–17.97], 3 touches)** | near (0.52 below band) | absent | absent | near (28.93) | near ([30.76–33.34]) |

The headline: **$17.16 is the August 20, 2025 swing low ($17.22)**. The
Nov 5, 2026 fall stopped 6 cents from a level printed 15 months earlier —
a level the 1y window structurally cannot contain. A 2y fetch surfaces it
immediately (as a single-touch point, 0.06 away); full daily history
additionally puts $15.23 inside a genuine 6-touch cluster; weekly pivots
over full history put $17.16 inside a 3-touch weekly band. By contrast,
**$23.34 and $24.50 appear in no window at any setting** — they are
floor-pivot/short-term levels, not swing structure, and no history length
will make them zones. $27.59 and $30.68 sit near single-touch swing
points (28.88 — the Oct 28 high; 30.76) in every window.

**QQQ** (levels: 608, 647.05, 658.21, 662.41)

| Window | 608 | 647.05 | 658.21 | 662.41 |
|---|---|---|---|
| 1y (live) | near (band tops 607.05; 0.95 away) | absent | near (661.14) | near (661.14) |
| 2y | near (band tops 607.05) | absent | near (661.14) | near (661.14) |
| Full daily (5y) | near (band tops 607.05) | absent | near (661.14) | near (661.14) |
| Weekly, full | absent | near (636.6–637.01) | near (661.14) | near (661.14) |

QQQ's older levels are already near-covered by the 1y build (the 608
shelf is the top edge of the 4-touch 593.34–607.05 band in every daily
window) — for QQQ the window is *not* the binding gap; the confirmation
lag is (647.05 absent everywhere because it is the unconfirmed Nov 5 low
itself). Note the scoring asymmetry: several of Ani's levels score "near"
rather than "zone" only because the method emits zero-width point zones —
661.14 *is* the level her 658.21/662.41 shelf brackets.

### (c) Congestion shelves — a complement, not a rescue

Prototype: densest contiguous 1×ATR-wide band by close count over the
trailing 120 sessions. As of Nov 6:

- **IREN:** $39.34–42.18 (26 closes, 21.7% of sessions) and $42.89–45.73
  (14, 11.7%) — both *overhead*, adjacent to the swing resistance cluster
  42.24–43.72. **Nothing near the current $21.64**: price has spent
  almost no time at these levels in 120 sessions — it fell through them
  in days. Congestion adds no downside zone in a breakdown.
- **QQQ:** $709.35–725.97 (52 closes, 43.3%!) and $734.27–750.89
  (23, 19.2%) — the Sep–Oct distribution top. These overlap the swing
  resistance zones (721.89–728.54; 734.58–737.62) and refine one edge:
  the QQQ supply shelf starts nearer $709 than $722.

Congestion corroborates where trapped supply sits and slightly sharpens
resistance edges; it does not manufacture support where price has never
lingered. Worth including in a rebuild as a second zone source for
resistance/supply, not as a support finder.

### (d) Parameter sensitivity — 0.5×ATR / 5-bar is an arbitrary point

Pooled reaction rates (tracked comparison; daily-rebuild real rate in
parentheses):

| Setting | Real | Placebo | Edge |
|---|---|---|---|
| **Base: cluster 0.5×ATR, fractal 5** | 44.8% (41.3%) | 38.7% (n=31) | +6.1pp |
| Cluster 0.35×ATR | 36.9% (39.6%) | 52.2% (n=23) | −15.3pp |
| Cluster 0.75×ATR | 46.6% (45.0%) | 50.0% (n=18) | −3.4pp |
| Fractal 3 | 41.6% (42.7%) | 46.9% (n=32) | −5.3pp |
| Fractal 8 | 42.1% (37.3%) | 52.4% (n=21) | −10.3pp |

On the real arm alone, cluster width 0.75 modestly beats 0.5 (wider bands
are landable), and fractal width is a wash between 3 and 5 (8 produces
far fewer, slightly worse events). But **no setting separates real zones
from placebo** — at every alternative setting the placebo point estimate
is higher. Tuning these two knobs will not rescue the method; the
problems are structural (window, confirmation lag, point-width bands,
close-landing measurement), not parametric.

---

## Caveats

- **Close-based entries.** The live hook fires on intraday touches; this
  test requires a *close* inside the band, which is stricter and
  mechanically penalizes narrow bands in both arms. A touch-based variant
  would raise all rates; it would not obviously change the real-vs-placebo
  gap, which is the quantity that matters — but it has not been run.
- **Placebo power.** n=31 pooled placebo events (18–32 per sensitivity
  setting) is thin; the honest statement is "no demonstrated edge," not
  "proven no edge." The direction of the sensitivity results (placebo ≥
  real at 4 of 5 settings) is what keeps this from being a coin-flip
  shrug.
- **Same-session ordering.** When success and failure both trigger within
  one reaction session, failure is scored first (conservative).
- **As-of dates.** Walks use bars through 2026-11-06; the live zones file
  is as of Nov 9. One-shot builds were cross-checked against the live
  file's clusters and agree (differences are the extra bar and price
  moving above QQQ's 661.14 shelf).
- **Reaction asymmetry.** The success target (+1×ATR) is farther than the
  failure buffer (0.25×ATR past the far edge); absolute rates (~40–45%)
  should not be read against 50%. Only the real-vs-placebo difference is
  interpretable.

## Files

- Script: `zones-validation-2026-11-09.py` (this directory)
- Results: `zones_validation_results.json`, `zones_validation_supplement.json`
- Cached bars: `data/zones_validation/` (23 tickers, 2y; IREN/QQQ 5y + 1y)
