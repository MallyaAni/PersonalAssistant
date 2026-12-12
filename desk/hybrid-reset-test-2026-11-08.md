# Hybrid reset test — H3 + event-driven triggers (backtest only)

**Date:** 2026-11-08. **Status: COMPLETE. Both variants FAIL the gate. Paper trade unchanged (flat H3).**

## Question

Ani's challenge (voice, 2026-11-08): the hard-coded 20-session reset can miss an entry/exit price as the stock rebounds before the reset. The lead's hypothesis: the cadence is not the active ingredient (robustness check: resets 10/20/40/60 gave +167% to +186%), the grade ranking is — but a hybrid (scheduled resets + event-driven triggers) might capture moves the reset misses. Ani approved testing it. Ani was separately skeptical the 2-close-below-21-EMA trigger would work — a name can stay below longer or whipsaw on it. **She was right.**

## Pre-registered spec (fixed before running)

- **Base:** H3 exactly as tested — 80% SPY / 20% H2 sleeve, single top-conviction A name, exit below A at resets, reset every 20 sessions on the backtest anchor 2022-10-03, park in SPY when flat. H2 = equal-weight, no-sentiment grading (sentiment missing, A+ never fires). 56-name universe, yfinance prices, EDGAR facts, window 2022-10-03–2026-11-06, $10k, 7.5 bps/side.
- **T1 (price trigger, exit only):** a HELD name that closes below its 21 EMA (daily close, Adj Close) for **2 consecutive** sessions is exited at the second close. No entry trigger from price.
- **T2 (fundamental trigger):** on a new 10-Q/10-K filing or earnings release for a name (EDGAR filed dates / yfinance earnings dates, point-in-time only), re-grade THAT name immediately. Held name below A on the re-grade → exit at that close. Sleeve flat + name newly grades A on the re-grade → enter at that close (highest conviction if several).
- **E1 = H3 + T1 only. E2 = H3 + T1 + T2.** Scheduled resets stay in every variant; triggers are additional, checked daily. Order within a session: T1 exit, then T2 (exits then entries), then scheduled reset rule. One exit per session even if several triggers fire; a reset following a trigger exit the same session may enter a new name at the same close.
- **Walk-forward:** tune 2022-10-03–2024-12-31, test 2025-01-02–2026-11-06 unseen. Pass only if it passes the gate on the test period AND overall. Sub-periods G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24, G3 2025-10-27–2026-11-06.
- **Gate (same as before):** beat BOTH SPY (+111.2% overall, Sharpe 1.24, maxDD -18.8%) and QQQ (+145.6%, Sharpe 1.14, maxDD -22.8%) total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY. Test-period benchmarks computed separately: SPY +28.2%, QQQ +29.7%.
- **Verdict rule (fixed in advance):** a variant qualifies as an improvement over flat H3 ONLY if it passes the gate AND survives single-trade sensitivity AND (beats flat H3 on overall return OR improves maxDD by at least 2pp without losing overall return vs flat H3). Otherwise "passes, not an improvement" or "FAILS". Either way it does NOT change the paper trade.
- **Evidence rule:** only the repo's grading logic was trusted. No repo sizing/Sharpe/CAGR claim used as evidence.

## Validation (before reporting variants)

- **Triggers-OFF runner reproduces flat H3 exactly:** +185.9% overall, Sharpe 1.57, maxDD -21.1%, test +73.3%, 6 trades, open MU. Engine validated.
- **Splice sensitivity method validated:** without MU (entered 2025-10-14, +269.3%) H3 falls to +114.6%, FAIL — reproduces the grading-test figure exactly.
- **Event data:** 680 quarter-filings in-window across 45 names (no quarters for QQQ, CIFR, NBIS, TSM, ASML, SCHD, UNH, SLB, XLE); 814 earnings dates across 51 names (no earnings dates for QQQ, SCHD, XLE); 595 event sessions; 191 ticker-sessions are both a filing and an earnings date. EMA21: held names sat below their 21 EMA on 38.5% of window sessions — the trigger had plenty of chances to fire.

## Results — PASS/FAIL table

| Variant | Overall | Sharpe | MaxDD | Calmar | Tune | Test | G1 / G2 / G3 | Gates | Trades | Win | Avg win / loss | Avg hold | Friction | Test gate | Overall gate | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Flat H3 (D0/S1, baseline)** | **+185.9%** | 1.57 | -21.1% | 1.75 | +64.3% | +73.3% | 11.7 / 81.5 / 40.7 | 2/3 | 6 | 100% | +40.0% / — | 126.7d | 0.43pp | PASS | PASS | **baseline** |
| **E1 = H3 + T1** | +142.5% | 1.58 | **-15.6%** | 1.94 | +42.8% | +69.2% | 6.7 / 77.4 / 28.5 | 2/3 | 36 | 50% | +25.9% / -6.2% | 16.9d | 2.15pp | PASS | **FAIL** | **FAILS the gate** |
| **E2 = H3 + T1 + T2** | +128.7% | 1.43 | -18.7% | 1.50 | +37.3% | +66.0% | 6.7 / 63.0 / 31.9 | 2/3 | 58 | 46.6% | +21.2% / -6.5% | 12.9d | 3.40pp | PASS | **FAIL** | **FAILS the gate** |

Benchmarks: SPY overall +111.2% (Sharpe 1.24, maxDD -18.8%), QQQ overall +145.6% (Sharpe 1.14, maxDD -22.8%); test SPY +28.2%, QQQ +29.7%.

**Why E1 fails:** it passes every leg except the one that matters most — overall total return. +142.5% misses QQQ's +145.6% by **3.1pp**. It beats both benchmarks on the test period (+69.2% vs SPY +28.2% / QQQ +29.7%), passes drawdown and Sharpe, and beats both in 2 of 3 sub-periods — but the gate requires overall too. It also fails single-trade sensitivity (below).

**Why E2 fails:** same leg, wider miss — +128.7% misses QQQ by 16.9pp, and Sharpe falls to 1.43 (below flat H3's 1.57). Adding T2 on top of T1 made everything worse: more trades (58 vs 36), shorter holds (12.9d vs 16.9d), more friction (3.40pp vs 2.15pp).

**Both variants lose to flat H3 in every sub-period:** E1 G1 6.7 / G2 77.4 / G3 28.5 and E2 G1 6.7 / G2 63.0 / G3 31.9 vs H3 11.7 / 81.5 / 40.7. This is not a one-period accident — the triggers cost return in tune and test alike.

## T1 — the 2-close-below-21-EMA exit: mostly whipsaw

| | E1 | E2 |
|---|---|---|
| T1 early exits | 34 | 50 |
| Recovered above exit price within 20 sessions (whipsaw) | **30 (88%)** | **41 (82%)** |
| No recovery (good exit) | 4 (12%) | 8 (16%) |
| No 20-session horizon (window end) | 0 | 1 (COP, 2026-11-06) |
| Mean 20-session forward return from exit close | **+4.2%** | **+3.8%** |
| Still grade A at next reset | 27 of 34 (79%) | 35 of 50 (70%) |

Read it plainly: **88% of the time the trigger sold a name that was higher 20 sessions later, and 79% of the time the name still graded A at the next reset.** The average early exit left +4.2% on the table over the next 20 sessions. The 2-close rule did not fix the whipsaw problem the 9/21 family already showed — it reproduced it at the exit. Ani's skepticism was correct: a name can stay below the 21 EMA and then come back, and two closes is not enough to tell a real break from a dip.

The four E1 exits that were genuinely good: KLAC 2025-02-26 (-4.5% forward, grade B at next reset), META 2025-03-27 (-9.2%, still A), SNDK 2026-10-07 (-38.7%, still A), MU 2026-10-30 (-22.0%, no next reset — window end). Two of the four were still A at the next reset, so even the "good" exits are partly luck of the 20-session window.

## The MU story — what the trigger actually cost

Flat H3's whole pass rides on one trade: MU entered 2025-10-14 at $186.85, open at window end, +269.3% unrealised. **E1 never held that trade.** At the 2025-10-14 reset E1 was holding WDC (entered 2025-08-18, exited at the 2025-11-11 reset, +122.9%) while H3 bought MU — the trigger had already changed the holdings path by then. E1's six MU trades after that were churn: entered 2025-12-10 → T1 exit 2025-12-16 (-11.9%); 2026-01-09 → T1 exit 2026-03-04 (+16.0%); 2026-07-06 → T1 exit 2026-07-07 (-4.8%); 2026-08-03 → T1 exit 2026-08-04 (+7.5%); 2026-08-31 → T1 exit 2026-09-15 (-3.3%); 2026-10-27 → T1 exit 2026-10-30 (-4.8%). Six trades, net roughly nothing, where H3 had one trade at +269.3%.

E1's largest trade is SNDK 2026-04-08 → 2026-07-06, +123.2% (T1 exit); its second is the WDC trade above, +122.9%. Both are real wins — but they don't replace MU. E1 ended the window with **no open position** (all 36 trades closed); H3 ends holding MU.

E2's MU path is the same churn plus one T2 re-entry: MU entered on an earnings/filing event 2025-12-17 at $225.26 → T1 exit 2026-03-04, +77.6% — E2's third-best trade, and the only T2 entry that mattered. It still doesn't replace the H3 MU trade.

## T2 — the fundamental trigger: 30 events, 1 clean exit, and an implementation flaw to disclose

T2 fired 30 times in E2: **29 entries, 1 exit**.

- The single T2 exit: **AVGO, 2023-06-01** — grade fell below A (B) on an earnings re-grade, exited at $75.65. This is the only clean fundamental-trigger event in the whole test, and it is one data point.
- The 29 entries include MU 2025-03-20, MU 2025-12-17, MU 2026-10-09, SNDK 2026-10-30, COP 2026-11-05, META 2026-10-21 and 2026-10-22, and others (full list in `trigger_events_E2.csv`).

**Disclosure — the T2 entry leg did not test what it was meant to test.** The pre-registered intent was "enter a name that *newly* grades A on the re-grade" — i.e. a grade change on new information. Auditing the 29 entries against the grade at the most recent reset (from `conviction_within_a_H2.csv`): **20 of 29 entries were names that were already grade A at the last reset.** Only 9 were genuinely newly A. The mechanism: after a T1 exit empties the sleeve, a filing/earnings event for a name that graded A at the last reset — but wasn't top conviction, so the reset rule passed it over — re-enters it between resets. So as implemented, T2 entries mostly tested "re-enter a known-A name after a T1 exit", not "enter on new information". The 9 genuinely-newly-A entries are too few and too mixed with the other 20 to support any conclusion about the clean version of the idea. The T2 result as a whole (E2 worse than E1 on every headline) is therefore a result about the implemented rule, not about the pure idea — but there is no evidence here that the pure idea would help either, and the burden is on a corrected test to show it, not on this one to be re-run on a hope.

## Single-trade sensitivity (largest trade replaced by parking in SPY from entry)

| Variant | Largest trade | Without it | Pass? |
|---|---|---|---|
| Flat H3 | MU 2025-10-14, open, +269.3% | +114.6% (was +185.9%) | FAIL |
| E1 | SNDK 2026-04-08 → 2026-07-06, +123.2% (25.4% share) | +106.3% (was +142.5%), test +43.9% | FAIL |
| E2 | SNDK 2026-04-08 → 2026-07-06, +123.2% (26.6% share) | +94.5% (was +128.7%), test +41.1% | FAIL |

Neither variant survives single-trade sensitivity — but neither passes the gate in the first place, so the verdict rule's second leg is moot. Note the pattern: the triggers *reduced* single-trade dependence (largest trade 25–27% share vs H3's MU carrying the whole pass) while also reducing total return below the bar. Less dependence, less return — the trade-off didn't pay.

## The one real silver lining (and why it doesn't change the verdict)

E1 genuinely improves drawdown: **-15.6% vs flat H3's -21.1% (+5.5pp), Calmar 1.94 vs 1.75, Sharpe 1.58 vs 1.57** — with a test-period maxDD of -15.6% against SPY's test -18.8%. A price-based exit does what a stop-loss is supposed to do: it cuts the worst falls. But it cuts the winners by the same mechanism, and the net is -43.4pp of return vs flat H3. The verdict rule requires passing the gate first; E1 doesn't. A drawdown-reduction overlay on *real holdings* (a different question from this rotation system) is not tested here and is not recommended on this evidence — it would need its own pre-registered test, and the whipsaw rate (88%) says the cost would be steep.

## Verdicts

- **E1: FAILS the gate.** Passes the test gate, passes drawdown and Sharpe, improves maxDD by 5.5pp — but overall +142.5% misses QQQ +145.6% by 3.1pp, loses to flat H3 in every sub-period, and fails single-trade sensitivity. **Not an improvement.**
- **E2: FAILS the gate.** Worse than E1 on every headline (+128.7%, Sharpe 1.43, maxDD -18.7%), misses QQQ by 16.9pp, fails single-trade sensitivity. **Not an improvement.**
- **Paper trade: UNCHANGED — flat H3.** No switch. The 20-session reset is not the problem: the grade ranking needs time to work, and the event triggers mostly interrupt it. Ani's instinct — that waiting for the reset is not obviously worse than reacting to every level break — is supported by this test.
- **Research status:** the hybrid-reset family is now closed, alongside reclaim tweaks, sizing rules, ML sizing, multi-name sleeves, conviction-within-A, and guard-augmented H3. None beats flat H3. Next step remains forward paper-trading, not more backtests. (The NN research phase is a separate, still-open thread.)

## Files

- Script: `hybrid-reset-test-2026-11-08.py` (imports the sizing-rules module for the panel build and S1–S5; engine in `run_hybrid()`; validation asserts triggers-OFF reproduces S1 and splice reproduces +114.6% before reporting variants)
- Results: `hybrid_reset_results.json` (E1, E2, baseline summary, benchmarks, single-trade sensitivity, verdicts)
- Trades: `trades_hybrid_E1.csv` (36 trades), `trades_hybrid_E2.csv` (58 trades)
- Trigger events: `trigger_events_E1.csv` (36 rows: 34 T1 exits + 2 reset exits — ANET 2024-01-11, WDC 2025-11-11), `trigger_events_E2.csv` (87 rows: 50 T1 exits + 29 T2 entries + 1 T2 exit + 7 reset exits)
- Run log: `hybrid-reset-run.log`
- This report: `hybrid-reset-test-2026-11-08.md`

## Method notes / limitations

- T1 uses the daily close vs the 21 EMA computed on Adj Close (same convention as the grading test). A name that closes below the 21 EMA for 2 consecutive sessions exits at the second close, at that close, with 7.5 bps/side costs.
- T2 re-grades use the daily panel grade `G2` on the event session — the panel is already point-in-time by filed date, so the grade on the event day reflects filings available that day. Earnings dates come from yfinance (`data/earnings_dates.json`); filing dates from EDGAR quarterly facts (`sz.QUARTERS`), one event per quarter, Q4 carrying the 10-K filed date. Names with no EDGAR quarters (9 names) or no earnings dates (3 names) simply never fire T2.
- `entry_grade` is blank in the trade CSVs (pre-existing `attach_entry_grades` quirk from the sizing test, cosmetic — entry trigger and dates are recorded).
- The "newly A" audit above used `conviction_within_a_H2.csv` (A names at each of the 51 resets) to check each T2 entry against the most recent reset. 20 of 29 entries were already A at that reset.
- E2's final T1 exit (COP, 2026-11-06, the last session of the window) has no 20-session forward horizon and is excluded from the whipsaw/good split, not counted as either.
