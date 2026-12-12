# Price-triggered grades test — register row #34

**Date:** 2026-11-09 · **Paper only, no trades.** Script: `price-triggered-grades-test-2026-11-09.py`
(results JSON: `price_triggered_results.json`; trade log: `trades_triggered_T1.csv`)

## 0. Pre-registered spec (fixed before running — nothing below was changed after seeing results)

**Question (Ani, 2026-11-09):** "it needs to be price triggered not number of sessions." The live H3
system acts only at 20-session resets (last Oct 27, 2026; next Nov 24), so it flagged none of
Monday Nov 9's winners on Friday and cannot act between resets. There is direct evidence that
session-sampling loses real signals: the repo's full system graded IREN A and A+ on individual
days in Jan 2026 (veto commit ca127345), while our replication's reset sampling graded IREN C at
the Jan 9, 2026 reset and never A at any reset (B×3, C×49). This test asks: do the SAME grades
produce a better system when they are evaluated and acted on at price triggers instead of on the
reset calendar?

**Grades:** the H2 equal-weight no-sentiment replication panel, reused exactly as in tests
#15/#27/#29/#30 (grading-test panels rebuilt by exec'ing `grading-system-test-2026-11-08.py` up
to its run section — fundamental 1, technical 1, value 1, rotation 0.5 after repo rescaling;
veto on; A+ unreachable without the sentiment analyst). Every panel input is point-in-time per
session (EDGAR legs by filed date; all price windows trailing; cross-sectional percentile ranks
are same-session; stance persistence is trailing 3 sessions), so the grade read on a trigger day
is the grade computable from data available that day. The simulation consults grades ONLY on
trigger days while the sleeve is empty (and, for the §4 diagnostic, on IREN's Jan 2026 trigger
days) — no decision uses a grade from any other day, which is exactly the information set an
on-demand grade computation on trigger days would have.

**CONTROL:** flat H3 exactly as validated — H2 sleeve (single name, highest summed conviction
among A/A+ at 20-session resets anchored 2022-10-03, exit at a reset when the held grade < A,
park SPY when flat) blended 80% SPY / 20% sleeve.
- **C-cost (validation):** the control at its published 7.5 bps/side. Must reproduce the known
  figures — corrected true window **+270.3% overall, Sharpe 1.60, maxDD −21.1%**, as-published
  (old-window) **+185.9%**, and the `trades_grading_H2.csv` trade list exactly. If it does not
  reproduce, the run is invalid and stops.
- **C0 (comparison of record):** the same control at **zero cost** (price-only, per the
  evaluation rule below). T1 is judged against C0, not against the costed control.

**TRIGGER (primary, one only — Ani's stated entry rule, "enter only on pullback to 21 EMA +
reclaim"):** name j triggers on session t if (a) its Adj Close closes **above** its 21-session
EMA that day, and (b) it closed **below** that EMA at least once within the prior 5 sessions
(sessions t−5…t−1). EMA on Adj Close, `ewm(span=21, adjust=False)` over the full cached history
from 2022-01-03 (same `ema_arr` as the engine) — split/dividend-adjusted so corporate actions
cannot fake a reclaim. All inputs finite or no trigger.

**GRADE AT TRIGGER / ENTRY:** on a trigger day, the name's point-in-time grade is checked.
Grade ≥ A makes it a Buy candidate; below A is ignored. If the sleeve is empty and one or more
names trigger with grade A on the same day, enter the highest summed-conviction one (the repo's
tie-break, identical to the control). Entry at the trigger day's Adj Close. No new entry while
the sleeve is occupied (single-position discipline, as H3).

**EXIT (primary, fixed here):** the first session after entry on which the held name closes
**below** its 21 EMA (strictly) — exit at that close. Symmetric price-triggered exit.
**No maximum hold** (a session cap would smuggle the reset calendar back into a test whose
whole premise is removing it; the 21 EMA exit is the only exit). No grade-based exit.
Exit is processed before the entry check at the same close, mirroring the control's
same-reset exit-then-entry order.

**SLEEVE / BLEND:** identical construction to the control — sleeve account parks in SPY when
flat; portfolio = 80% SPY / 20% sleeve, daily-rebalanced blend (`blend_curve`), $10,000 start.

**EVALUATION — PRICE ONLY** (Ani's standing direction, 2026-11-09: no trading costs):
T1 and C0 carry zero costs. Corrected evaluation only (`norm_curve` from test #27 — never the
old `evaluate()` on a blended curve; that was the window bug). Window 2022-10-03–2026-11-06,
56-name universe (54 tradeable). Walk-forward tune 2022-10-03–2024-12-31 / test
2025-01-02–2026-11-06. Benchmarks: SPY +111.2% (Sharpe 1.24, maxDD −18.8%), QQQ +145.6%
(Sharpe 1.14, maxDD −22.8%).

**VERDICT BAR, in order:**
1. **Control validation** (above). Failure = invalid run, no verdict.
2. **Standard gate:** beat BOTH SPY and QQQ total return overall AND in ≥2 of 3 sub-periods
   (G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24, G3 2025-10-27–2026-11-06), maxDD no
   worse than SPY by > 5pp, Sharpe ≥ SPY — on overall AND on the test period (the house
   `evaluate()` PASS).
3. **Improvement bar:** T1 overall total return ≥ C0 overall total return. A timing change
   that loses to the session-based control is not a candidate, even if it passes SPY/QQQ.
4. **Without-top-trade sensitivity:** splice method (the largest sleeve trade, open positions
   included, replaced by SPY over its holding span, re-blended). Per the standing rule from
   test #27, a variant passing the gate but failing without its top trade is NOT a candidate.
5. **Robustness (reported either way; fragility is named in the verdict):** 9 EMA reclaim
   (lookback 5); 21 EMA reclaim with lookback 3; 21 EMA reclaim with lookback 10 — each run
   through the same gate + improvement bar. Each variant's exit is symmetric with its own
   entry trigger: first close below the SAME EMA that summoned the entry (the 9 EMA variant
   exits on a close below the 9 EMA; the lookback variants keep the 21 EMA exit).
6. **IREN DIAGNOSTIC (pre-registered, gating for the granularity question, reported either
   way):** in Jan 2026, on IREN's trigger days (if any), what grades does the replication
   produce? Does triggered evaluation produce ANY IREN A day in that window, where reset
   sampling produced none? Diagnostic-only companion: IREN's grade on every Jan 2026 session
   (count of A days, best-votes day, stances) — read for the diagnostic only, never used by
   the strategy. If triggered grading still never grades IREN A in Jan 2026, the report must
   say plainly that the missing sentiment analyst, not the calendar, is the binding constraint.

**EXPOSURE REPORTING (required):** total trigger name-days; A-grade trigger name-days; entries
taken; sleeve % time invested for T1 vs C0 — a triggered system that is simply invested more or
less than the control is a different exposure, not better timing, and the report must say which.

**Multiple comparisons:** 33 tests precede this one. A marginal pass is not a pass — T1 must
clear the gate, the improvement bar and the sensitivity check together to be called a candidate.

**Scope:** backtest only. Do NOT touch the dashboard, the paper trade, `grades.json`,
`grade_markers.json`, `grade_actions_history.json`, or any live hook. The paper trade stays
flat H3; if T1 passes, changing the live system's decision timing is a separate decision by Ani.

**Evidence rule (Ani, 2026-11-08):** trust ONLY the repo's grading logic. Nothing else the
repo says is used as evidence.

---

## 1. Verdict

**FAIL — price-triggered grade actions are NOT a candidate. T1 loses to the session-based
control by 109.2pp on the comparison of record, fails the standard gate, and fails
without-top-trade. The live system keeps its 20-session reset timing; the paper trade stays
flat H3.**

| Variant | Overall | Sharpe | MaxDD | Gates | Tune | Test | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| C-cost — flat H3 at 7.5 bps (validation) | +270.3% | 1.60 | −21.1% | 2/3 | +112.9% | +73.3% | PASS (control) |
| **C0 — flat H3, price-only (comparison of record)** | **+271.0%** | 1.60 | −21.1% | 2/3 | +113.1% | +73.4% | PASS |
| **T1 — price-triggered (21 EMA reclaim, lb 5)** | **+161.8%** | 1.36 | −19.8% | 1/3 | +85.8% | +41.3% | **FAIL** |
| T1 without its top trade | +119.2% | 1.18 | −19.8% | 0/3 | +85.8% | +18.3% | FAIL |

Bar by bar, as pre-registered:
1. **Control validation — PASSED exactly** (§2). The run is valid.
2. **Standard gate — FAILED.** T1 beats both benchmarks overall (+161.8% vs SPY +111.2%,
   QQQ +145.6%) and its drawdown (−19.8%) and Sharpe (1.36 ≥ 1.24) legs pass, but sub-period
   consistency fails: only G3 is beaten (+20.2% vs SPY +8.5% / QQQ +5.0%). G1 misses QQQ
   (+49.6% vs +51.1%) and G2 misses both (+44.4% vs SPY +46.4% / QQQ +54.8%). The test-period
   gate fails the same way (test +41.3% beats both test totals, but Jan–Oct 2025 is
   +15.7% vs SPY +16.9% / QQQ +21.4% — it misses both, so test consistency is 1/2).
3. **Improvement bar — FAILED decisively.** T1 +161.8% vs C0 +271.0%: the timing change
   costs 109.2pp. It loses on tune (+85.8% vs +113.1%) and on test (+41.3% vs +73.4%) —
   it is not a walk-forward artefact; it loses in both halves.
4. **Without-top-trade — FAILED.** Removing T1's largest trade (MU, §5) leaves +119.2%,
   gates 0/3.
5. **Robustness — no variant is a candidate** (§6). R9 (9 EMA) passes the SPY/QQQ gate but
   fails the improvement bar by 76.8pp and fails without-top; R3/R10 fail the gate outright.
6. **IREN diagnostic — the granularity hypothesis FAILS for IREN** (§4). Triggered grading
   produces zero IREN A days in Jan 2026 — and zero A-trigger days for IREN in the entire
   window. The missing sentiment analyst, not the calendar, is the binding constraint.

## 2. Control validation

The costed control reproduces the validated flat H3 exactly: corrected true window
**+270.3% overall, Sharpe 1.60, maxDD −21.1%**; as-published (old-window) **+185.9%**;
closed-trade list identical to `trades_grading_H2.csv` (KLAC +13.7%, AVGO +33.4%,
ANET +39.3%, NVDA +120.1%, META +1.4%, KLAC +31.9%; open MU +269.3%). The engine, panels
and blend are the validated ones. Removing the 7.5 bps costs (C0) changes almost nothing —
+271.0%, same trades, same PASS — because the control trades only 7 times in four years.
Costs were never H3's issue; they are not T1's excuse either (T1 is price-only too).

## 3. Results in detail — what the trigger does to the system

**The trigger fires constantly; the grade filter is the only selectivity left.** Over the
1,030-session window there are 10,960 trigger name-days (some name triggers on 1,021 of
1,030 days), of which 864 grade A (on 479 days). At resets, H3 made 7 entries in four
years. T1 makes **73 entries** (all closed by window end; sleeve flat at the end).

| | C0 (reset timing) | T1 (price-triggered) |
|---|---:|---:|
| Positions taken | 7 | 73 |
| Win rate | 100% (6 closed) | 35.6% |
| Avg win / avg loss | +40.1% / — | +14.4% / −3.4% |
| Avg / median hold | 127 d / 100 d | 11.7 d / 5 d |
| % time sleeve invested | 99.9% | 82.8% |
| Overall / Sharpe / maxDD | +271.0% / 1.60 / −21.1% | +161.8% / 1.36 / −19.8% |

**Why it loses — the horizon mismatch.** The grade's measured edge is a 20-session-horizon
signal (test #15 calibration: A names average +3.60% excess over the next 20 sessions).
The control harvests it by holding through everything until the next reset — its winners
are long holds (NVDA +120.1% over 300 days; MU +269.3% and counting). The 21 EMA exit
truncates that horizon to a median of 5 sessions: the first dip below the line ends the
trade, and the system re-buys reclaims (LRCX three times in March 2023: −1.4%, −3.8%,
−2.2%). T1's best trades are real catches — MU +142.0% (Apr 13 – Jul 1, 2026, 55 sessions)
and NVDA +64.2% (Apr – Aug 2023, 67 sessions) — but only 2 of its 73 trades exceed +50%,
against the control's 100% win rate on holds averaging 127 days, and after the MU exit the
sleeve sits out the rest of that name's run. This is the whipsaw signature of tests #1–#10 reappearing inside the
grade system: price-triggered exits cut the long holds that carry H3, and no amount of
entry precision compensates. Test #22 found the complementary half of this (price exits
bolted onto reset entries also lost: E1 +142.5%, E2 +128.7% vs flat H3).

**Exposure is not the story.** T1 is invested LESS than the control (82.8% vs 99.9% of
sessions) and its drawdown is only 1.3pp better (−19.8% vs −21.1%) in exchange for 109.2pp
of return and a worse Sharpe (1.36 vs 1.60). The triggered system is not a higher-octane
version of H3; it is a lower-exposure, lower-return, lower-Sharpe one.

## 4. IREN diagnostic — the calendar is not the binding constraint

**FAIL, plainly: triggered evaluation does not produce a single IREN A day in Jan 2026.**
And the reason is not sampling — even at full daily granularity the grades are never there.

- Jan 2026 has 20 sessions. IREN triggers on 5 of them — Jan 2, 5, 6, 7, 8, the first week,
  as the run off the Dec 29 low ($39.41) reclaims the 21 EMA. **All five grade C**
  (votes 0.00, 0.00, −1.00, −1.00, −1.00).
- The diagnostic companion (every Jan session, read for the diagnostic only): **grade C on
  all 20 sessions.** Votes range from −1.00 to 0.00 — the best day (Jan 2) reaches 0.00,
  against the 2.00 needed for A (or 1.50 with fundamental + technical both bullish).
- The analysts in Jan 2026: fundamental neutral on all 20 days; technical neutral on all
  20 days; rotation neutral on all 20 days; **value bearish on 18 of 20 days** (veto active
  18 of 20 days). There is no bullish analyst for IREN at any point in the month in this
  replication. After Jan 8 IREN never dips below its 21 EMA again that month, so the
  trigger does not even fire during the late-January run to $62.94 — but it would not have
  mattered: the grade was C on those days too.
- Full window: IREN triggers on **204 days** and grades A on **none of them**. Reset
  sampling was not hiding a single triggered A.

**Conclusion:** the repo's Jan 2026 IREN A/A+ grades cannot be recovered by changing WHEN
the replication grades — only by changing WHAT it grades with. The repo's own commit says
the case was "a bullish release and tape over bearish filings": the bullish release is the
sentiment analyst this replication does not have (test #29), and the veto that now caps a
name with bearish filings at B was added later, in Sep 2026, partly because of this very
case. For IREN, the missing sentiment analyst is the binding constraint; the calendar is
not. (And for the portfolio as a whole, §3 shows the calendar is not costing performance
either — reset timing is part of H3's edge, not a leak in it.)

## 5. Without-top-trade sensitivity

- **T1 without MU** (entered 2026-04-13 at the reclaim, exited 2026-07-01, +142.0% — the
  triggered system's one big catch): **+119.2% overall, Sharpe 1.18, gates 0/3, test
  +18.3% — FAIL.** T1 fails even with the trade in; without it, it misses QQQ overall by
  26.4pp.
- **C0 without MU** (+269.3%, still open): +178.5%, FAIL — the control's known single-trade
  dependence (test #15, §5) is unchanged in the price-only run. This is reported for
  symmetry: the control is a PASS with a known fragility, already under forward
  paper-trading since Nov 9; T1 is a FAIL with and without its top trade. The sensitivity
  check is not what separates them — the 109.2pp improvement-bar gap is.

## 6. Robustness — every trigger variant loses to the reset calendar

| Variant | Overall | Sharpe | MaxDD | Gates | Std gate | Improvement vs C0 | Without-top |
|---|---:|---:|---:|---:|---|---|---|
| R9 — 9 EMA reclaim (lb 5), 9 EMA exit | +194.2% | 1.51 | −21.6% | 2/3 | PASS | **FAIL** (−76.8pp) | +153.5% FAIL |
| R3 — 21 EMA reclaim (lb 3) | +128.1% | 1.20 | −19.8% | 1/3 | FAIL | FAIL (−142.9pp) | +107.0% FAIL |
| R10 — 21 EMA reclaim (lb 10) | +182.6% | 1.45 | −23.3% | 1/3 | FAIL | FAIL (−88.4pp) | +136.6% FAIL |

The 9 EMA variant is the strongest triggered form — it passes the SPY/QQQ gate outright
(123 trades, 84.1% invested) — and it still gives back 76.8pp against doing nothing but
waiting for resets, and still collapses without its top trade. Tightening the lookback
(R3) churns more and earns less; loosening it (R10) admits more stale reclaims and the
worst drawdown of the set (−23.3%). The failure is monotone in design space, not a
threshold accident: **no point in the trigger neighbourhood beats the control.** This is
a robust fail, not a fragile pass.

## 7. What this means for the live system

- **Do NOT change the live system's decision timing.** The 20-session reset is not a
  sampling defect; on this evidence it is load-bearing — it is what lets the sleeve hold
  A names through the dips that a 21 EMA exit sells. Ani's instinct that the system should
  react to price is answered by the data: reacting to price, with these grades, destroys
  109pp of the edge the grades create.
- **The Friday-flagging gap is real but it is not a timing gap.** Monday Nov 9's winners
  were not flagged on Friday for the reasons already established — none of them graded A
  at the last reset, and the catalyst guard was active. This test shows that adding a
  daily price trigger would not have fixed that either: triggers summon the same grades,
  and the grades are the binding input. What would change Friday's picture is different
  grades (the repo's sentiment layer / grade record — tests #29–#31), not a different
  clock.
- **The IREN chart gap is a data gap, full stop.** 204 triggered grade checks across four
  years, zero A's; a full month of daily checks in Jan 2026, zero A's, votes never above
  0.00. No evaluation schedule recovers a signal the analysts never produce. Closing it
  requires the repo's tone layer or its own grade record from Ani's machine — the standing
  recommendation from tests #29/#31, unchanged.
- **Paper trade stays flat H3, unchanged.** If Ani still wants a price-reactive sleeve,
  the honest remaining form is asymmetric — reset-timed entries with price exits, or
  triggered entries with reset-timed exits — but test #22 already failed the first of
  those, and this test's mechanism (exit truncation) predicts the second would fail too.
  Neither is run here: they were not pre-registered, and the burden of evidence after
  34 tests is on the new idea, not on H3.
