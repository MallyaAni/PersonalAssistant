# Test #91 — Volatility tranche (close-based zone-to-zone): RESULTS

**VERDICT: INSUFFICIENT SAMPLE** — the strategy completed **5 round trips**
against the pre-registered floor of 10, so the frozen pass bar returns
INSUFFICIENT SAMPLE regardless of returns
(`test-91-volatility-tranche-registration.md`, registered 2026-12-08
before any results were computed).

Read the verdict honestly, in both directions:

- The low count is not missing data — it IS the finding. The formulation
  stranded its own tranche: after a sell at **$2.68 on 2023-03-13**, the
  registered rebuy rule (a close inside a support zone whose top is below
  the sell fill) could never fire again, because IREN never closed at or
  below $2.68 for the remaining 3 years 8 months of the sample. The
  tranche sat in cash while IREN went $2.68 → $21.56.
- Even if the sample floor were waived, the bar would still not pass:
  the strategy beat HOLD in only **1 of 3** sub-periods (bar: ≥ 2). It
  did beat DUMB over the full span (−66.5% vs −97.1%).
- While it cycled, the cycling itself worked: 5 round trips, **80% win
  rate, median round-trip gain +13.5%, worst round trip −2.4%**. What
  failed is this formulation's re-entry anchor, not the zone-to-zone
  cycling while both bands kept being revisited — and not the broader
  idea of tranche trading, and not the VWAP timing layer, which this
  test does not touch. "This formulation failed to produce a testable
  sample, and its descriptive record shows why" is the correct sentence;
  "tranche trading fails" is not supported.

## Headline numbers (tranche capital $15,000 endowed 2022-02-11 at $14.78)

| Arm | Full-span return | Final equity | Round trips |
|---|---|---|---|
| Strategy (zone-to-zone) | **−66.52%** | $5,022.34 (all cash) | 5 |
| HOLD (baseline) | **+45.84%** | $21,875.85 | — |
| DUMB (±10% rule) | **−97.13%** | $431.12 | 33 |

## Sub-periods (tradable span split in thirds by session count)

| # | Span | Sessions | Strategy | HOLD | DUMB | Strategy − HOLD |
|---|---|---|---|---|---|---|
| 1 | 2022-02-14 → 2023-09-12 | 396 | −66.52% | −70.23% | −82.61% | **+3.71 pp** |
| 2 | 2023-09-13 → 2025-04-10 | 396 | 0.00% | +24.77% | −68.83% | **−24.77 pp** |
| 3 | 2025-04-11 → 2026-11-09 | 397 | 0.00% | +292.62% | −46.96% | **−292.62 pp** |

The strategy's 0.00% in periods 2–3 is literal: it held only cash from
2023-03-13 to the end of the sample. Its period-1 "win" over HOLD is
also real but modest — the cycling softened the 2022 collapse by
+3.71 pp; it did not dodge it (the tranche rode most of the fall while
IN between cycles).

## Strategy detail

Round trips (all costs in, 7.5 bps/side, next-open fills):

| Sell | @ | Rebuy | @ | Round-trip return | Runaway? |
|---|---|---|---|---|---|
| 2022-03-03 | $15.47 | 2022-03-25 | $14.01 | +10.26% | yes (cost 0.00 pp — price retraced before rebuy) |
| 2022-03-30 | $15.75 | 2022-04-11 | $13.66 | +15.13% | no |
| 2022-08-08 | $4.77 | 2022-08-30 | $4.88 | −2.40% | yes (cost 0.94 pp) |
| 2022-09-12 | $4.83 | 2022-09-26 | $3.67 | +31.41% | yes (cost 0.00 pp) |
| 2022-09-29 | $3.74 | 2022-10-20 | $3.29 | +13.51% | yes (cost 0.00 pp) |
| **2023-03-13** | **$2.68** | **never** | — | **−87.59% marked at final close** | **yes — still open** |

- Win rate 4/5 = 80.0%; median round-trip gain +13.51%; worst completed
  round trip −2.40%.
- Runaway episodes: 5 of 6 episodes (4 completed + the open one) saw a
  close above the trigger threshold while the tranche was out — but in
  the completed episodes price retraced before the rebuy, so their
  realised opportunity cost was only **0.94 pp** of endowment in total.
- **Total runaway opportunity cost including the open episode:
  236.93% of the $15,000 endowment (≈ $35,540)** — 0.94 pp from completed
  episodes + 235.99 pp from the still-open 2023-03-13 episode, marked at
  the final close of $21.56 as registered. One unrecovered runaway cost
  more than twice the entire tranche capital in foregone value. That
  asymmetry — many small cycling wins, one unbounded stranding loss —
  is the formulation's real risk profile on this name.

## DUMB baseline detail

The zone-free ±10% rule traded constantly (33 round trips, 54.5% win
rate, median +5.61%) and still destroyed the tranche (−97.13%): its
worst round trip was −91.24% (sold into a melt-up, no −10% day arrived
until price was ~11× the sell). It also ended the sample OUT (sold
2026-11-09 at $21.39). The strategy beat DUMB by 30.6 pp over the full
span — beating this baseline is necessary under the bar and was met,
but it is a low bar: DUMB is what undisciplined volatility-chasing does
to a tranche on a name like IREN.

## Why the sample starved — the structural finding

The rebuy anchor is the defect. Anchoring re-entry to "a support zone
whose top is below the sell fill, with the close inside the band" means
a tranche sold near a low can only re-enter near that low. On a name
that bottoms and trends, the first sell after the bottom is permanent.
Five of the strategy's six sells were followed by closes above the
runaway threshold; the formulation has no recovery path from any of
them except a full round trip back to the sell neighbourhood. A future
formulation would need a different re-entry rule (e.g. re-entry on a
close back above the trigger zone, or a time/strength-based re-entry) —
that is a NEW registration, not a patch to this one, and this test makes
no claim about whether such a rule would pass.

## Limitations

- **Close-based only, as registered.** Closes had to land inside the
  band; intraday touches and closes through the band did not trigger.
  The VWAP intraday timing layer (DIP BUY / TAKE PROFIT) is untested by
  this test — it has no 1-minute archive and remains forward-judged
  (#87/#90).
- **Next-open fills** at the printed open with 7.5 bps/side as the only
  friction; gap/slippage beyond that is unmodelled.
- **Point-in-time discipline held**: every zone/ATR used bars strictly
  before the signal session, built by the production episode method
  (imported, unmodified). Full-history zones were not used anywhere.
  The bars are final revised Yahoo bars (the standing caveat for this
  book). Zone rebuild cost was a non-issue: ~0.01 s per full build,
  ~5 s for the whole run.
- **Data**: `data/hybrid_ohlc/IREN.csv`, 1,249 sessions 2021-11-17 →
  2026-11-09; tradable span 2022-02-14 → 2026-11-09 (1,189 sessions
  after the 60-session warmup). The sample ends 2026-11-09 because that
  is where the local cache ends — the Dec 2026 tape is not in this test.
- Trivial deviation from the registration text: the "as equal as
  possible" split landed 396/396/397 sessions rather than 397/396/396 —
  same total, extra session in period 3 instead of period 1. No
  definition changed.
- Single name, single span. IREN's 2022 collapse and 2023–2026 run
  dominate every number here.

## Artifacts

- Registration: `test-91-volatility-tranche-registration.md`
- Script: `test-91-volatility-tranche.py`
- Trade log: `test-91-volatility-tranche-trades.csv`
- Episodes: `test-91-volatility-tranche-episodes.json`

No live rule, hook, grade, level, or dashboard file was changed.
