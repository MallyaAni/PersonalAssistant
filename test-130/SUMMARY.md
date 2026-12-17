# Test #130 summary — congestion zones vs swing-low zones (2026-12-17)

## Verdict: FAIL (this formulation)

Registered before running in `../test-130-registration.md`. No live levels,
dashboard, or desk changed; no commit. Adoption is the coordinator's/Ani's
call with this evidence, and the bars do not support adopting congestion
bands as stronger support than the swing-low zone.

## Reproduction check (passed exactly)

SNDK 2026-12-16, close $92.01, ATR14 $9.41: replicated control first support
**$64.62–$69.82** (24.1% below close) — identical to the live zones file.
Congestion band **$84.69–$89.39** (14 of trailing 60 sessions traded through
it), top 2.9% below close. The gap reproduces and the band captures the
$85–$92 congestion Ani pointed at.

## Sample

131 board tickers (132 minus VIX), Yahoo daily bars cached in `cache/`,
0 fetch failures. Weekly evaluation grid 2023-01-03..2026-11-06,
point-in-time constructions, 20-session non-overlap suppression.
**n = 980 gap events** (first swing support >10% below close AND congestion
band exists), 108 tickers contributing; by year 2023: 144, 2024: 277,
2025: 252, 2026: 307. Short history: DRAM (180 bars), IRE (292), Q (288).

## Primary results (same 980 events, all arms)

| Arm | Median distance | Entry rate (20d) | Entries | Hold rate* | Break rate* | Entered & held / all events |
|---|---|---|---|---|---|---|
| Congestion band | 3.6% | 67.7% | 663 | 70.9% | 26.7% | 48.0% |
| Control swing-low zone | 13.7% | 29.9% | 293 | 74.4% | 24.2% | 22.2% |
| Dumb −10% level | 10.0% | 44.2% | 433 | 76.7% | 22.2% | 33.9% |
| Dumb 20-day low | 17.1% | 27.5% | 269 | 78.4% | 19.7% | 21.5% |

\* conditional on entry (low touched zone top within 20 sessions; hold =
close back above top within 5 sessions before any close >2% below bottom).

False-air: in **10.4%** of gap events price fell >5% (close basis) within
20 sessions yet never closed below the congestion band bottom (18.2% of the
560 events that fell >5%; 57.1% of events fell >5% at all). Strict variant
(never closed below band top): 6.9%.

## Bars

1. n ≥ 100 events/entries both arms: **PASS** (980 / 663 / 293).
2. Congestion hold ≥ control + 5pp: **FAIL** (70.9% vs 74.4%, spread −3.5pp;
   approx. SE of spread ~3.1pp, so also not significantly worse — just
   nowhere near +5pp better).
3. Break rate no worse: **FAIL** (26.7% vs 24.2%).
4. Median distance ≥5pp nearer: **PASS** (3.6% vs 13.7%, 10.0pp nearer).
5. Beat both dumb baselines on hold rate: **FAIL** (70.9% vs 76.7% / 78.4%).
6. Spread positive in both halves: **FAIL** (−2.7pp in 2023-01..2025-05,
   −4.3pp in 2025-05..2026-11).

## Sensitivity (cannot rescue the primary fail)

| Variant | n | Cong hold | Ctrl hold | Spread |
|---|---|---|---|---|
| Bin 0.35×ATR | 973 | 70.0% | 74.0% | −4.0pp |
| Bin 0.75×ATR | 992 | 71.1% | 72.1% | −0.9pp |
| Threshold ≥5 sessions | 1,056 | 68.6% | 75.5% | −6.9pp |
| Threshold ≥12 sessions | 844 | 72.3% | 70.5% | +1.8pp |
| Overlapping weekly | 2,583 | 73.3% | 74.7% | −1.4pp |

No variant reaches +5pp. Stricter congestion (≥12 sessions, median distance
5.5%) is the least-bad formulation but still fails bar 2 and bar 5's spirit;
testing it as primary would need a new registration, not a post-hoc swap.

## Honest reading

- The congestion band is real as a *nearer reference*: median 3.6% below
  close vs 13.7% for the swing zone, it gets tested in 68% of gap events
  and holds in 48% of all gap events (vs 22% for the far zone, mostly
  because the far zone is rarely reached). The SNDK framing complaint —
  "air down to $69" ignores a band price just traded in — is supported by
  the distance and false-air numbers.
- It is **not** stronger support once touched: conditional hold rate is
  slightly *below* the swing zone and below both dumb levels. Entry into a
  far zone means a capitulation-size fall has already happened, which
  bounces more often; entry into a near band is an ordinary dip that keeps
  going ~27% of the time. That distance confound was named in the
  registration and cuts both ways: it also means this test cannot prove the
  band is useless for framing, only that "holds better than swing support"
  is false for this formulation.
- What this evidence supports, if anything, is the framing-guard option
  (cite the band as the nearer reference, swing zone as deeper floor)
  rather than replacing/adding zones in the builder as equal-strength
  support. That decision is Ani's/coordinator's; nothing was changed live.

Files: `run.py`, `results.json` (all 980 events), `cache/` (Yahoo bars).
