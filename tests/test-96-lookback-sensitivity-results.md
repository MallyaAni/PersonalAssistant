# Test #96 — Rotation lookback sensitivity: is the 20-session ruler the right length?

**RESULT: 40-session PASSES (narrowly); 60-session FAILS. Ani's hypothesis is
half right — longer helps up to a point, then the lag dominates.**

Registered 2026-12-10 (pre-registration filed before any simulation).
Window 2022-10-03 → 2026-11-04. Costs 7.5 bps × Σ|Δ| at each open rebalance.
Live #72 untouched throughout; research-only variant.

## Verdict

| | Costed total | Price-only total | Sharpe (costed) | MaxDD (costed) | Sub-periods vs #72 | Bars |
|---|---|---|---|---|---|---|
| **#72 (live, 20-session)** | **+706.85%** | **+1,291.37%** | 1.370 | −33.60% | — | — |
| #33 (paper) | +618.17% | — | 1.216 | −38.01% | — | — |
| **40-session** | **+726.99%** | **+1,296.80%** | 1.348 | −40.77% | 2 of 3 | **6 of 6 — PASS** |
| **60-session** | **+463.31%** | **+841.25%** | 1.155 | −45.77% | 2 of 3 | **2 of 6 — FAIL** |
| QQQ | +159.03% | — | 1.217 | −22.77% | — | — |
| SPY | +120.30% | — | 1.320 | −18.76% | — | — |

Sub-periods (G1 2022-10-03→2023-12-29, G2 2024-01-02→2025-10-24,
G3 2025-10-27→2026-11-04), costed:

| Arm | G1 | G2 | G3 |
|---|---|---|---|
| #72 (20d) | +87.09% | +289.28% | +10.79% |
| 40d | +130.69% | +187.11% | +24.86% |
| 60d | +92.21% | +161.96% | +11.88% |

Bars (frozen in the registration):

| Bar | 40d | 60d |
|---|---|---|
| 1a. Costed > #72 (+706.85%) AND > #33 (+618.17%) | ✓ (+726.99%) | ✗ (+463.31%) |
| 1b. Price-only > #72 (+1,291.37%) | ✓ (+1,296.80%) | ✗ (+841.25%) |
| 2. Costed > QQQ (+159.03%) and SPY (+120.30%) | ✓ | ✓ |
| 3. Beats #72 in ≥2 of 3 sub-periods (costed) | ✓ (2 of 3: G1, G3) | ✓ (2 of 3: G1, G3) |
| 4. Sharpe ≥ SPY 1.32 | ✓ (1.348) | ✗ (1.155) |
| 5. Drawdown rule (within −40%, else 5:1 excess) | ✓ (beyond −40%: excess return over #72 +0.2015 vs 5× excess DD 0.0384) | ✗ (excess return −2.4354 vs 5× excess DD 0.2885) |
| **PASS** | **YES** | **NO** |

## How narrow the 40-session pass is — read before adopting

The 40d arm passes all six pre-registered bars, but the margin is thin
and the risk profile worsens:

- **The edge is +20.15pp costed on a +706.85% base (+2.8% relative).**
  The price-only edge is only **+5.43pp** — the longer ruler's leadership
  picks are barely better than the 20-day's. Nearly three-quarters of the
  costed edge is turnover savings: 39 switches vs 70 (−44%), total cost
  0.5237 vs 0.5445. Same baskets, nearly the same days (Builders 193 vs
  197, Chips 76 vs 75, Memory 105 vs 102) — smoothing cut whipsaw, it did
  not find better leaders.
- **MaxDD deepens to −40.77% vs #72's −33.60%.** Bar 5 passes only via the
  5:1 excess-return clause, not by staying within −40%. Sharpe is also
  lower than #72's (1.348 vs 1.370) while still clearing the SPY guardrail.
- **G2 is a large loss: +187.11% vs #72's +289.28% (−102.2pp).** The win
  comes from G1 (+43.6pp) and G3 (+14.1pp). Two of three sub-periods is
  the minimum pass, and the one loss is the biggest sub-period.
- **Two arms were tried against the same bars.** The winner's margin is
  +20pp costed. That is a pass under the pre-registered rules, not a
  landslide, and it should be weighed as such in the adoption decision.

## Mechanism: smoothing beats responsiveness at 40, lag wins at 60

- **Switches:** 20d 70 → 40d 39 → 60d 27. Average leadership spell:
  5.27 → 9.35 → 13.36 risk-on days.
- **Persistence (20-day horizon):** 20d 49.7% → 40d 61.8% → 60d 67.4%.
  The longer rulers' leaders persist more — but persistence is not
  return: at 60d the leader persists because it is stale, not because it
  is right.
- **60d fails on leadership, not costs.** Its price-only gap (−450.1pp)
  dwarfs its cost saving (total cost 0.5130 vs 0.5445). It holds stale
  leaders through flips: G2, where leadership rotated fastest, is where
  it loses −127.3pp vs #72.
- **The relationship is non-monotonic.** 40 > 20 > 60 by a wide margin at
  the long end. There is a sweet spot near 40 on this window; the test
  does not establish that 40 is optimal (30, 50 untested — and per Ani's
  one-useful-test rule, chasing the exact optimum with further arms is
  not recommended without a separate decision).

## Stress-episode edges — Ani's news-flip concern, measured

Episodes are the 6 from the #95 feasibility check (all days the system sat
parked in QQQ). The Oct 2022 episode has no pre-episode risk-on day
in-window, so its edge is not measurable. The two April 2025 episodes
share one re-entry (Apr 28), so there are 3 distinct re-entry events.

| Episode (re-entry) | Arm | Pre → first → settled | Switches in first 20 risk-on | Days to settle |
|---|---|---|---|---|
| Aug 2024 (Aug 14) | 20d | Builders → Chips → Builders | 1 | 7 |
| | 40d | Builders → Chips → Builders | 1 | 11 |
| | 60d | Builders → Builders → Builders | 2 | 0 |
| Apr 2025 (Apr 28) | 20d | Memory → Builders → Builders | 3 | 0 |
| | 40d | Memory → Chips → Builders | 3 | 3 |
| | 60d | Memory → Memory → Builders | 2 | 10 |
| Mar 2026 (Apr 10) | 20d | Memory → Memory → Memory | 2 | 0 |
| | 40d | Memory → Memory → Memory | 2 | 0 |
| | 60d | Memory → Memory → Memory | 0 | 0 |

Two readings, both consistent with the totals:

1. **The longer ruler is slower to abandon a stale leader after a flip.**
   In Apr 2025 the 20d flipped Memory → Builders on re-entry day and was
   settled immediately; the 60d held Memory for 10 risk-on sessions before
   settling on Builders. That lag is the news-flip cost Ani worried about,
   and it is where the 60d arm bleeds.
2. **The longer ruler also flips less when the flip would have been wrong.**
   In Aug 2024 the 60d never left Builders (settled leader) while the 20d
   and 40d flipped to Chips and back, taking 7 and 11 sessions to settle.
   Smoothing saves whipsaw; lag costs flips. At 40d the two roughly
   balance in the 20d arm's favour on picks but the cost saving tips the
   total; at 60d the lag dominates.

## Controls — all pass (no verdict was read before they did)

- (a) Verbatim harness reproduces #33: +1,017.8% price-only (published),
  +1,078.9% (engine), +618.17% costed.
- (b) Runner forced to Builders byte-identical to the verbatim costed
  control (max |Δret| = 0.00e+00).
- (c) 20-session arm reproduces #72 exactly: +706.85% costed /
  +1,291.37% price-only, 70 switches.
- (d) Data control: the AdjOpen construction reproduces `engine_ohlc`
  AdjOpen for NVDA to the cent — max |Δ| $0.0050 over 1,367 days.
- Warm-up: all three rulers genuine from the first window day (basket
  series pre-date the window; window-start position in the full calendar
  is 339), so no arm held Builders by fallback inside the window.

## Recommendation: PASS for 40-session, adoption is Ani's decision

- **40-session passes the pre-registered bars.** It is a candidate to
  replace the 20-session ruler in live #72 — but the margin is thin
  (+20pp costed, mostly turnover savings), MaxDD deepens to −40.77%, G2
  loses −102pp, and Sharpe is below #72's. Adopting it changes live #72's
  ruler and the May 3, 2027 judgment basis; that is Ani's call, not this
  test's. Nothing is changed by the test itself.
- **60-session fails and is dropped.** The lag cost is decisive
  (−450pp price-only, MaxDD −45.77%).
- **No further lookback arms are run under this test.** If Ani wants the
  exact optimum probed (e.g. 30, 50), that is a separate decision, not
  an extension of #96.

## Files

- Pre-registration: `files/test-96-lookback-sensitivity-registration.md`
- Register entry: `experiment-register.md`, `### #96`
- Script: `files/test-96-lookback-sensitivity.py`
- Results: `files/test-96-lookback-sensitivity-results.json`
- This report: `files/test-96-lookback-sensitivity-results.md`
