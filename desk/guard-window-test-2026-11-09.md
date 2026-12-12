# #37 — Catalyst guard window-length sweep (W0 / W3 / W5 / W7)

**Date:** 2026-11-09 · **Paper only — no trades placed.** This test touches nothing live: no cron, hook, dashboard, grades, calendar, or paper-trade file was changed.

## Design (PRE-REGISTERED in experiment-register.md before running)

- **Question:** does the catalyst guard window length change H3-engine outcomes?
- **Variants:** W0 / W3 / W5 / W7 — block a sleeve entry whose reset/entry date falls within N trading days before a guard event, on the event day, or the day after (window [C−N, C+1] in trading days on the price-data NYSE session calendar; the day-after is held at +1 for all variants).
- **Guard event set — FINAL design only** (Ani, 2026-11-09): elections/midterms + major policy events and FOMC meetings (market-wide; FOMC + elections lists in `h3-paper-trading/catalyst_calendar.json`, `guard_events` = elections/fomc/earnings) plus own-name earnings (`data/earnings_dates.json`, scoped to the reporting name). **CPI, jobs, PPI and all other recurring monthly data are explicitly EXCLUDED** — the script asserts they sit only in the calendar's `context_only_events` and never block.
- **Blocking semantics — identical to test #21**, only the event set and window length change: a macro event blocks ALL entries at that reset (sleeve stays parked in SPY until the next reset evaluation); own earnings remove only that candidate (highest-conviction remaining A is bought; if none remains, stay parked — a blocked entry; if the top candidate is removed but a lower A name is entered, a fall-through); exits are NEVER blocked.
- **Control:** no-guard flat H3 — 80% SPY / 20% single-name H2-grade sleeve, 20-session resets anchored 2022-10-03, same panels/engine as tests #15/#34.
- **Evaluation:** price-only (no trading costs), per Ani's 2026-11-09 convention. Window 2022-10-03–2026-11-06; sub-periods G1 2022-10-03–2023-12-29 / G2 2024-01-02–2025-10-24 / G3 2025-10-27–2026-11-06. Corrected evaluation (test #27): `norm_curve` only — `slice_norm` is never re-applied to the already window-aligned blended curve, and the script asserts the blended curve starts at exactly $10,000 on 2022-10-03 before any number is reported.
- **Metrics:** total return, Sharpe, max drawdown — overall and per sub-period — plus blocked-entry count per variant.
- **Verdict bar (fixed in advance):** report deltas vs the no-guard control and vs W5 (the live window). **NO live change regardless of outcome** — the 5-day window stays until Ani decides. This test does not adopt or reject a window length by the rotation gate.

**Harness:** `guard-window-test-2026-11-09.py` reuses #21's blocking logic (its `run_guard_sleeve`, copied and parameterised by window length and blocked-session sets) on test #34's validated panels (grading-test prefix, line 802) and #34's corrected evaluation. #21's own evaluation was not reused: it was costed and carried the #27 window bug (its +161.5% headline was measured from 2023-07-06; true-window +229.9%). Results: `guard_window_results.json`.

## Control reproduction (correctness checks — all passed before variants ran)

| Check | Expected | Got |
|---|---|---|
| Costed flat H3, corrected window | +270.3%, Sharpe 1.60, maxDD −21.1% | **+270.3%, 1.60, −21.1%** ✓ |
| Costed flat H3, as-published (old-window evaluate) | +185.9% | **+185.9%** ✓ |
| Costed trade list vs `trades_grading_H2.csv` | identical | **identical** ✓ |
| **Price-only control C0 (comparison of record)** | **+271.0%** (test #34) | **+271.0%, Sharpe 1.60, maxDD −21.1%** ✓ |
| Guard-OFF runner vs plain `run_grade` at cost 0 | identical trades/curve | **identical** ✓ |
| Blended curve start | $10,000 at 2022-10-03 | asserted in-run for every evaluation ✓ |

Benchmarks (same window): SPY +111.2% (Sharpe 1.24, maxDD −18.8%), QQQ +145.6% (Sharpe 1.14, maxDD −22.8%).

## Verdict table (price-only)

Returns (total, %) and blocked entries:

| Variant | Overall | G1 | G2 | G3 | Blocked entries | Δ vs control | Δ vs W5 |
|---|---|---|---|---|---|---|---|
| **Control (no guard)** | **+271.0** | +44.7 | +81.7 | +40.7 | — | — | −0.0 |
| W0 ([C, C+1]) | +271.0 | +44.7 | +81.7 | +40.7 | 0 | +0.0pp | +0.0pp |
| W3 ([C−3, C+1]) | +271.0 | +44.7 | +81.7 | +40.7 | 0 | +0.0pp | +0.0pp |
| **W5 ([C−5, C+1], live window)** | **+271.0** | +44.7 | +81.7 | +40.7 | **0** | **+0.0pp** | — |
| W7 ([C−7, C+1]) | +263.2 | +41.7 | +81.7 | +40.7 | 1 | −7.7pp | −7.7pp |

Sharpe / max drawdown:

| Variant | Sharpe overall | Sharpe G1 / G2 / G3 | maxDD overall | maxDD G1 / G2 / G3 |
|---|---|---|---|---|
| Control | 1.60 | 1.70 / 1.63 / 1.49 | −21.1% | −10.5% / −21.1% / −13.4% |
| W0 | 1.60 | 1.70 / 1.63 / 1.49 | −21.1% | −10.5% / −21.1% / −13.4% |
| W3 | 1.60 | 1.70 / 1.63 / 1.49 | −21.1% | −10.5% / −21.1% / −13.4% |
| W5 | 1.60 | 1.70 / 1.63 / 1.49 | −21.1% | −10.5% / −21.1% / −13.4% |
| W7 | 1.59 | 1.64 / 1.63 / 1.49 | −21.1% | −9.3% / −21.1% / −13.4% |

All four variants pass the standard gate (as does the control — they are the same system to within one trade), and all fail the without-top-trade sensitivity exactly as flat H3 does (control and W0/W3/W5: +178.5% without MU; W7: +172.7%) — the guard changes nothing about the system's single-trade dependence.

## What actually happened, variant by variant

- **W0, W3, W5 are byte-identical to the control.** Not similar — identical trade lists, identical curves. Zero blocked entries, zero fall-throughs.
  - This is not because the windows never cover a reset: at W5, **11 of the 52 resets** fall inside a macro guard window (2 at W0, 10 at W3, 16 at W7). But the guard only acts at an *entry decision*, and the sleeve was **holding through all 11** of those W5 resets — an entry block has nothing to bite on when no entry is being made.
  - The control makes only **7 entry decisions in 4 years** (KLAC 2022-10-03, AVGO 2023-04-25, ANET 2023-08-18, NVDA 2024-01-11, META 2025-03-25, KLAC 2025-05-21, MU 2025-10-14). None of the seven falls within [C−5, C+1] of an FOMC meeting or an election. The closest calls: META was entered 2025-03-25, four sessions *after* the Mar 19 FOMC — outside the window on the after-side, which ends at C+1; KLAC was entered 2022-10-03, eight sessions after the Sep 21, 2022 FOMC.
  - The **earnings guard never came close on the control path**: the nearest own-earnings date to any control entry is 14 sessions away (ANET). Zero earnings blocks at every window length on the un-diverted path.
- **W7 differs by exactly one decision.** The Apr 25, 2023 reset sits 6 trading days before the May 3, 2023 FOMC — inside [C−7, C+1], outside [C−5, C+1]. W7 blocks the AVGO entry (conviction 2.70, 6 A candidates that reset); the would-be trade made **+33.5%** (exit Aug 18, 2023), so the block *cost*, it did not save. The sleeve parked, then at the next reset (May 23, 2023) AVGO was itself earnings-blocked (AVGO reported May 25) and W7 fell through to ORCL (conviction 1.57, +18.6% to the same Aug 18 exit) — recovering part of the missed move. Net effect: **−7.7pp overall, all of it in G1** (G1 +44.7% → +41.7%; G1 maxDD actually improves slightly, −10.5% → −9.3%, because the parked/ORCL path dodged part of a dip). G2 and G3 are identical to the control — after Aug 18, 2023 the paths re-converge and never separate again.
- **Contrast with #21.** #21's old flat guard (W5, CPI/jobs included) blocked 7 entries and cost ~40pp on the true window (+229.9% vs +270.3%). Every one of those 7 blocks was driven by a CPI and/or jobs date — under the final event set none of them exists. #21's cascade was also path-dependent: its first block (KLAC, Oct 3, 2022, jobs-driven) left the sleeve flat for the Oct 31, 2022 reset, which then got blocked by the Nov 2 FOMC. Remove the monthly-data blocks and the cascade never starts.

## Honest read

1. **Does window length matter at all? On this engine, essentially no.** Between 0 and 5 days before the event, the answer is exactly zero — not "small", but zero blocked entries and zero return difference, because the guard almost never meets an entry decision. The reset grid gives the guard only 7 chances in 1,029 sessions, and the final-set events (39 in-window FOMC meetings + 3 elections, 283 blocked sessions at W5) happen not to intersect any of them at W0–W5.
2. **Is 5 distinguishable from 3 or 7? From 3: no** — W3 and W5 are the same run. **From 7: only by a single trade.** W7's entire −7.7pp is one blocked entry (AVGO) that would have won. One observation cannot rank 5 against 7; it says only that the one time a longer window reached an entry, reaching it hurt. A different history could flip the sign.
3. **What does the guard cost vs the control under the final event set? At the live W5 window: 0.0pp** — no return cost, no drawdown benefit, no Sharpe change. The ~40pp cost measured in #21 was entirely the cost of guarding against CPI and jobs reports, which the final design already removed. What remains (FOMC + elections + own earnings at 5 days) is, on this backtest, a guard that never fires.
4. **Power caveat, stated plainly:** this is close to a non-test of the window length. With 7 entry decisions, the sweep can only detect an effect if a guard event happens to land within days of one of those 7 resets — a coincidence, not a sample. The result should be read as "the window length is not a lever on the H3 reset engine", **not** as evidence about the guard's value where it actually operates day-to-day (the dashboard/alert layer, where entries are considered on any day, not just at 20-session resets). The backtest cannot speak to that layer.
5. **No recommendation.** Per the pre-registered bar, nothing here argues for or against changing the live 5-day window: at W5 the guard is costless and benefit-less *inside the H3 engine*, and the one longer-window observation (W7) is a single trade. **The 5-day window stays as it is until Ani decides.**

## Method notes

- Macro blocked sessions per variant (full price calendar, 1,217 sessions): W0 84, W3 205, W5 283, W7 361. Resets inside a macro window: 2 / 10 / 11 / 16 of 52.
- Events beyond the data end whose true window cannot reach any in-window reset (FOMC Dec 9, 2026; Jan 27 and Mar 17, 2027; 51 post-window earnings dates) were skipped and logged in `guard_window_results.json`, not silently clamped into the tail — clamping would have falsely blocked the final sessions of the window.
- Earnings coverage: 2,213 dates across the universe; QQQ, SCHD, XLE have no earnings dates (ETFs) — their earnings guard is skipped, as in #21.
- Blocked-entry accounting follows #21's definitions exactly; would-be outcomes for blocked entries are computed price-only (enter at the reset close, exit at the first later reset grading below A), consistent with the #37 evaluation convention.
- Reproducibility: `python3 guard-window-test-2026-11-09.py` re-runs the whole test (panel build + control validation asserts + all variants) and rewrites `guard_window_results.json`; the control asserts stop the run before any variant number is produced if flat H3 fails to reproduce.
