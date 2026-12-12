# Guard-augmented H3 test — catalyst guard on entries only

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `guard-augmented-h3-test-2026-11-08.py`
(results JSON: `guard_augmented_h3_results.json`; trade log: `trades_guard_GH3.csv`;
blocked entries: `blocked_entries_GH3.csv`; earnings dates: `data/earnings_dates.json`)

## Verdict

| Variant | Overall | Gates | Max DD | Sharpe | Test | Verdict |
|---|---:|---:|---:|---:|---:|---|
| **Flat H3 (baseline)** | **+185.9%** | 2/3 | −21.1% | 1.57 | +73.3% | **PASS** |
| **G-H3 (guard on entries)** | **+161.5%** | 2/3 | **−21.1%** | 1.47 | **+73.3%** | **PASSES the gate but is NOT an improvement** |

Benchmarks: SPY +111.2%, Sharpe 1.24, maxDD −18.8%; QQQ +145.6%, Sharpe 1.14, maxDD −22.8%.
Test benchmarks: SPY +28.2%, Sharpe 0.88, maxDD −18.8%; QQQ +29.7%, Sharpe 0.73, maxDD −22.8%.

**G-H3 passes the pre-registered gate, but it is not an improvement over flat
H3 — and it fails the improvement bar on every leg of it.** Overall return is
24.4pp LOWER than flat H3 (+161.5% vs +185.9%); max drawdown is IDENTICAL
(−21.1% vs −21.1%, +0.0pp, so no 2pp improvement); and it is MORE
single-trade dependent, not less (without MU it falls to +96.3%, vs +114.6%
for flat H3). The guard cost return, added nothing on drawdown, and left the
fragility untouched. **Do not add the guard to the paper trade.**

## 1. What was tested

G-H3 = H3 exactly as tested (80% SPY / 20% H2 sleeve, single top-conviction
A name, flat sizing, reset every 20 sessions on the 2022-10-03 anchor, park
SPY when flat) PLUS the catalyst guard on **entries only**:

- A buy is blocked if its date falls within **[C − 5 trading days, C + 1
  trading day]** of a major catalyst date C (the dashboard guard, confirmed
  by Ani).
- **Macro catalysts block ALL entries at that reset:** FOMC decision dates
  (40), CPI release dates (58), Employment Situation / jobs release dates
  (58), US federal elections (3) — 159 events total. Calendar in §4.
- **Own-earnings catalysts block THAT candidate only:** each candidate
  name's own earnings date (yfinance, 2,213 dates across 51 names; the
  other 5 — QQQ, VIXY, SPY, SCHD, XLE — are ETFs / index with no
  earnings). A
  candidate whose own earnings fall in the guard window is removed from
  the candidate list; the highest-conviction remaining A name is bought.
  If no A candidate remains, stay parked.
- The guard **never** blocks an exit: a holding grading below A is still
  sold at the reset.
- The engine is a line-for-line copy of `run_grade` with the entry step
  gated. With the guard off it reproduces S1 exactly (asserted: +185.9%,
  Sharpe 1.57, maxDD −21.1%, identical trade list), and the splice
  sensitivity method reproduces the known H3 without-MU figure (+114.6%,
  FAIL) before being applied to G-H3.

## 2. Results in detail

| | Flat H3 | G-H3 |
|---|---:|---:|
| Overall total | +185.9% | **+161.5%** |
| Overall ann. | +37.0% | +33.3% |
| Overall Sharpe | 1.57 | 1.47 |
| Overall maxDD | −21.1% | −21.1% |
| Overall Calmar | 1.75 | 1.58 |
| Gates beaten | 2/3 | 2/3 |
| Tune total | +64.3% | +50.3% |
| Tune Sharpe / maxDD | 2.02 / −11.5% | 1.79 / −11.5% |
| Test total | +73.3% | +73.3% |
| Test Sharpe / maxDD | 1.34 / −21.1% | 1.34 / −21.1% |
| Test sub-slices beaten | 2/2 | 2/2 |
| Closed trades | 6 | 6 |
| Win rate | 100% | 83% (5/6) |
| Avg win / avg loss | +40.0% / — | +27.8% / −2.5% |
| Avg hold / median | 127 d / 100 d | 103 d / 90 d |
| Friction drag | 0.43pp | 0.47pp |
| MaxDD on $523k | −$110,452 | −$110,452 |
| Final on $523k | $1,495,014 | $1,368,012 |
| Open position at end | MU (+269.3%) | MU (+269.3%) |

Sub-periods (G-H3 vs benchmarks):

| Period | G-H3 | SPY | QQQ | Beats both |
|---|---:|---:|---:|---|
| G1 2022-10-03–2023-12-29 | +11.7% | +32.2% | +51.1% | No |
| G2 2024-01-02–2025-10-24 | +66.0% | +46.4% | +54.8% | Yes |
| G3 2025-10-27–2026-11-06 | +40.7% | +8.5% | +5.0% | Yes |
| Test Jan–Oct 2025 | +21.9% | +16.9% | +21.4% | Yes (+0.5pp over QQQ) |

G1 is the failed sub-period for both H3 and G-H3. The test period is
**identical** to flat H3 (+73.3%, same trades, same drawdown) — the guard
changed nothing after January 2025. All of the guard's effect is in the
tune period.

### Trades

G-H3 (6 closed): KLAC −2.5% (80 d), AVGO +33.4%, ANET +39.3%, NVDA +33.2%
(220 d), META +1.4%, KLAC +31.9%. Open: MU entered 2025-10-14, +269.3%.

Compare flat H3: KLAC +13.7% (140 d), AVGO +33.4%, ANET +39.3%, NVDA
**+120.1%** (300 d), META +1.4%, KLAC +31.9%, open MU. The guard changed
two trades, both for the worse — see §3.

## 3. The guard's hit rate: 0 for 7 — it saved nothing and cost the two biggest winners

The guard blocked **7 entries, all macro, none earnings**. Every single one
would have won:

| Blocked reset | Top candidate | Reason | Would-be outcome |
|---|---|---|---|
| 2022-10-03 | KLAC (conv 2.15) | Macro (FOMC Sep 21 / CPI Oct 13 window) | **+13.6% WIN**, exit 2023-04-25 |
| 2022-10-31 | KLAC (conv 2.12) | Macro | **+13.6% WIN**, exit 2023-04-25 |
| 2022-11-29 | LRCX (conv 2.30) | Macro | **+30.5% WIN**, exit 2023-05-23 |
| 2024-01-11 | NVDA (conv 2.32) | Macro | **+119.9% WIN**, exit 2025-03-25 |
| 2024-02-09 | AVGO (conv 2.45) | Macro | **+35.6% WIN**, exit 2024-09-30 |
| 2024-03-11 | NVDA (conv 2.67) | Macro | **+40.5% WIN**, exit 2025-03-25 |
| 2024-04-09 | AVGO (conv 2.35) | Macro | **+29.9% WIN**, exit 2024-09-30 |

**0 would have lost (saved), 7 would have won (cost).** Would-be outcomes
are simulated from the grade panel (enter at the reset close, exit at the
first later reset where the name grades below A, or hold to window end),
not assumed. Two of them match known H2 trades almost exactly (NVDA entered
2024-01-11, +120.1% in H2; KLAC +13.7%), which validates the simulation.

Caveat on counting: consecutive blocked entries for the same name are the
same forgone trade, not independent events — KLAC Oct 3 + Oct 31, NVDA Jan
11 + Mar 11, AVGO Feb 9 + Apr 9. The 7 blocked entries collapse to **4
distinct forgone trades** (KLAC, LRCX, NVDA, AVGO), all winners. The clean
measure of the guard's cost is the total-return gap: −24.4pp overall.

The guard did not just skip winners — the replacement entries were worse:

- **KLAC:** blocked Oct 3, 2022 (+13.7% in H3). G-H3 finally entered KLAC
  Dec 28, 2022 and lost **−2.5%** — the only losing trade in either system.
- **NVDA:** blocked Jan 11, 2024 (+120.1% in H3). G-H3 entered NVDA May 7,
  2024 and made **+33.2%** — same name, same exit, four months late,
  87pp less.

The pattern: the guard systematically buys late into the same names. In
this window the feared catalyst drawdowns did not materialise around the
blocked entries — the 2022–2024 recovery ran straight through FOMC, CPI
and jobs prints — so the guard paid the cost of waiting and collected none
of the benefit. That is a property of this window, not proof the guard can
never help; but on four years of data, including the 2022 bear market and
the 2025–2026 drawdown, it helped zero times out of seven.

## 4. The guard is far more restrictive than it looks — and still did not help

- **159 macro catalysts** (FOMC 40, CPI 58, Jobs 58, Elections 3) block
  **802 of 1,217 sessions (66%)** and **33 of 52 resets (63%)**. With
  three monthly catalysts and a 7-session window each, only about a third
  of days are eligible for a new buy. A guard this broad has to earn its
  keep by avoiding real damage — here it avoided none.
- **The earnings guard had zero effect.** No earnings-blocked entries, no
  fall-through buys of a lower-conviction name. 2,213 earnings dates
  across 51 names; only QQQ, VIXY, SPY, SCHD and XLE have none (ETFs /
  index — expected, no earnings). IREN's dates include a rescheduled pair (2023-02-14 and
  2023-02-15) — harmless, both windows overlap.
- **Max drawdown did not move at all** (−21.1% both). The drawdown is
  market-wide, not entry-timing-driven: G-H3's worst drawdown is the same
  2025–2026 episode, in the test period, where the guard blocked nothing.
  A guard that only gates entries cannot fix a drawdown that happens
  while holding.

## 5. Single-trade sensitivity — G-H3 is MORE dependent than H3

| | G-H3 as run | G-H3 without the MU trade |
|---|---:|---:|
| Overall total | +161.5% | **+96.3%** |
| Overall Sharpe | 1.47 | — |
| Test total | +73.3% | +30.1% |
| **PASS** | **True** | **False** |

Without MU, G-H3 falls to +96.3% — below SPY (+111.2%) as well as QQQ —
and fails. MU's share of total return is **40.4%** in G-H3 vs 38.4% in
flat H3. The guard made the dependence worse: by skipping the early
winners (NVDA, AVGO, KLAC, LRCX), it left MU carrying an even larger
share of a smaller total.

## 6. Catalyst calendar (point-in-time)

Actual release dates are used; a release that never occurred has no
catalyst date (Oct 2025 CPI and the Nov 7, 2025 jobs report, both
cancelled by the 2025 federal shutdown). Delayed releases use their
actual dates, which BLS announced in advance (Sep 2025 CPI Oct 24, 2025;
Nov 2025 jobs Dec 16, 2025; Jan 2026 jobs Feb 11, 2026; Jan 2026 CPI Feb
13, 2026). Sources: Federal Reserve FOMC meeting calendar; BLS schedule
of releases for the CPI and the Employment Situation, verified 2026-11-08.
Earnings dates: yfinance, fetched 2026-11-08 (historical facts; a
company's earnings date is normally announced 2–4 weeks ahead, so the
actual date is the standard point-in-time approximation; before-open vs
after-close is not distinguished in the source, so the guard window is
computed from the date — next session on/after it — a stated one-session
approximation).

- **FOMC decision dates (40):** 2022 Jan 26, Mar 16, May 4, Jun 15, Jul 27,
  Sep 21, Nov 2, Dec 14; 2023 Feb 1, Mar 22, May 3, Jun 14, Jul 26, Sep 20,
  Nov 1, Dec 13; 2024 Jan 31, Mar 20, May 1, Jun 12, Jul 31, Sep 18, Nov 7,
  Dec 18; 2025 Jan 29, Mar 19, May 7, Jun 18, Jul 30, Sep 17, Oct 29, Dec 10;
  2026 Jan 28, Mar 18, Apr 29, Jun 17, Jul 29, Sep 16, Oct 28, Dec 9.
- **CPI (58):** 2022 Jan 12, Feb 10, Mar 10, Apr 12, May 11, Jun 10, Jul 13,
  Aug 10, Sep 13, Oct 13, Nov 10, Dec 13; 2023 Jan 12, Feb 14, Mar 14, Apr 12,
  May 10, Jun 13, Jul 12, Aug 10, Sep 13, Oct 12, Nov 14, Dec 12; 2024 Jan 11,
  Feb 13, Mar 12, Apr 10, May 15, Jun 12, Jul 11, Aug 14, Sep 11, Oct 10,
  Nov 13, Dec 11; 2025 Jan 15, Feb 12, Mar 12, Apr 10, May 13, Jun 11, Jul 15,
  Aug 12, Sep 11, Oct 24, Dec 18; 2026 Jan 13, Feb 13, Mar 11, Apr 10, May 12,
  Jun 10, Jul 14, Aug 12, Sep 11, Oct 14, Nov 10.
- **Jobs (58):** 2022 Jan 7, Feb 4, Mar 4, Apr 1, May 6, Jun 3, Jul 8, Aug 5,
  Sep 2, Oct 7, Nov 4, Dec 2; 2023 Jan 6, Feb 3, Mar 10, Apr 7, May 5, Jun 2,
  Jul 7, Aug 4, Sep 1, Oct 6, Nov 3, Dec 8; 2024 Jan 5, Feb 2, Mar 8, Apr 5,
  May 3, Jun 7, Jul 5, Aug 2, Sep 6, Oct 4, Nov 1, Dec 6; 2025 Jan 10, Feb 7,
  Mar 7, Apr 4, May 2, Jun 6, Jul 3, Aug 1, Sep 5, Oct 3, Dec 16; 2026 Jan 9,
  Feb 11, Mar 6, Apr 3 (Good Friday, market closed — maps to next session
  Apr 6), May 8, Jun 5, Jul 2, Aug 7, Sep 4, Oct 2, Nov 6.
- **Elections (3):** Nov 8, 2022 (midterms); Nov 5, 2024 (general);
  Nov 3, 2026 (midterms).

## 7. Method notes and honest caveats

- **Mid-run bug fix (stated, not hidden):** the first run's fall-through
  counter reported 2. Both were mislabelled: the recorded "blocked top"
  was the highest-conviction *dropped* candidate, not the top candidate —
  in both cases the entered name had the higher conviction and was the
  legitimate top pick (MU 2.82 over GE 1.78 on 2025-10-14; AVGO 2.70 over
  META 1.00 on 2023-04-25). The condition was fixed to record a
  fall-through only when the top candidate itself is earnings-blocked,
  and the run was repeated. Headlines were identical across runs
  (overall +161.5% both times); the fall-through count corrected 2 → 0.
- **Guard window edges:** catalyst dates falling on non-trading days map
  to the next session (e.g. Jobs Apr 3, 2026, Good Friday → Apr 6).
  Catalysts just beyond the window end are included where their 5-day
  look-back overlaps the window (e.g. CPI Nov 10, 2026 blocks Nov 3–6).
- **What this test does NOT say:** it does not say the catalyst guard is
  useless for real holdings. The guard exists to protect against a
  specific, rare event — a sharp sell-off into a catalyst — and four
  years of backtest contain few such events for these names (the Nov 5,
  2026 IREN −17% day was an earnings/policy shock, not a scheduled
  CPI/FOMC/jobs print). A guard can be the right risk control and still
  lose a backtest that contains no event it was built for. What this test
  does say is narrower and firmer: **adding the guard to H3's entry rule
  does not improve H3 on this gate, on this window** — it costs 24.4pp
  of return, changes nothing on drawdown, and deepens the single-trade
  dependence. The guard stays where it belongs: on the dashboard and in
  the alerts, governing discretionary decisions on real holdings — not
  inside the mechanical entry rule of the paper trade.

## 8. Recommendation

**Stay with flat H3 in the paper trade. Do not add the catalyst guard to
it.** G-H3 passes the gate (+161.5%, Sharpe 1.47, maxDD −21.1%) but fails
every leg of the pre-registered improvement bar: lower return, identical
drawdown, worse single-trade sensitivity. The paper trade is unchanged.
This closes the guard question the same way sizing, ML and diversification
closed: no tested change beats flat H3. The remaining open question is the
sibling diagnostic — whether conviction ranks returns *within* A — which
determines how much of H3's edge is selection skill at all.

## Addendum — window inconsistency in the shared evaluation (found during verification)

**What was found.** After the run, a verification check found that the
"overall" / "tune" / "G1" figures reported for every *blended* variant in
this series are measured from **2023-07-05, not 2022-10-03**. Cause:
`blend_curve` returns a 1,029-session curve already starting 2022-10-03,
but `evaluate()` re-applies `slice_norm`, which chops the first `start_idx`
= 188 sessions off it (`bd[188]` = 2023-07-05). The benchmarks (SPY
+111.2%, QQQ +145.6%) are measured from 2022-10-03. The **test period
(2025-01-02 onward) is unaffected** (it starts after the chop point), and
the non-blended full-sleeve variants (H1, H2) are unaffected (their
`evaluate` receives the full 1,217-session series, so the chop is correct
there).

**Effect on this test.** The headline table above uses the shared `evaluate`
numbers, so it is directly comparable with every prior report in the series
(H3 +185.9% is the canonical figure). Recomputed on the true 2022-10-03
window (same `stats()`, script `verify_true_window.py`, results under
`true_window` in the JSON):

| | overall (true) | tune (true) | G1 (true) | G2 | G3 | Sharpe | maxDD |
|---|---|---|---|---|---|---|---|
| Flat H3 | **+270.3%** | +112.9% | +44.6% | +81.5% | +40.7% | 1.60 | −21.1% |
| G-H3 | **+229.9%** | +89.6% | +40.9% | +66.0% | +40.7% | 1.50 | −21.1% |
| SPY | +111.2% | | +32.2% | +54.6% | +7.0% | 1.24 | −18.8% |
| QQQ | +145.6% | | +51.1% | +67.9% | +7.0% | 1.14 | −22.8% |

**The verdict is unchanged on the true window.** G-H3 still passes the gate
(beats both benchmarks overall and in 2 of 3 sub-periods — G1 still fails
QQQ for both variants; Sharpe and drawdown legs pass), and it is still NOT
an improvement over flat H3: −40.4pp overall on the true window (−24.4pp on
the reported window), maxDD identical, Sharpe lower (1.50 vs 1.60).
Single-trade sensitivity also still fails for both on the true window: H3
without MU +178.0% overall (passes the total leg) but only 1 of 3
sub-periods (G3 without MU ≈ +6.8% vs SPY/QQQ +7.0%, fails by 0.2pp);
G-H3 without MU +147.6% overall but 0 of 3 sub-periods.

**Implication for the series.** All prior blended-variant headline totals
(H3, S1–S5, D0–D3, R-blends, F5) are Jul-2023-based, while their benchmark
comparisons are Oct-2022-based — i.e. the variants were judged against a
*higher* bar than a same-window comparison (Oct 2022–Jul 2023 was a strong
recovery: SPY +28%). H3's pass therefore stands — it cleared a stricter bar
than intended. The prior reports' pass/fail verdicts are not overturned by
this, but their "overall" magnitudes should be read as Jul-2023-based until
re-stated. No prior report was edited here; this is flagged for the record.
The guard conclusion does not depend on the window: on either window the
guard costs return, does not improve drawdown, and the pass does not survive
without the MU trade.

## Files
- `guard-augmented-h3-test-2026-11-08.md` (this report)
- `guard-augmented-h3-test-2026-11-08.py` (script)
- `guard_augmented_h3_results.json` (results, incl. `true_window` correction)
- `trades_guard_GH3.csv` (trade log)
- `blocked_entries_GH3.csv` (7 blocked entries)
- `data/earnings_dates.json` (2,213 earnings dates)
- `verify_true_window.py` (window-correction verification script)
