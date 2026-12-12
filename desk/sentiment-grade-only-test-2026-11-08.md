# Sentiment grade-only test — register row #30

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `sentiment-grade-only-test-2026-11-08.py`
(results JSON: `sentiment_grade_only_results.json`; trade logs: `trades_grade_only_T0.csv`, `trades_grade_only_T1go.csv`)

## 0. Pre-registered spec (fixed before running — nothing below was changed after seeing results)

**Question (Ani, 2026-11-08):** test #29's T1 (sentiment-augmented H3, +3% 2-day earnings-reaction proxy for the missing sentiment analyst) passed the gate (+292.4% vs flat H3 +270.3%, survives without-top-trade +190.9%) but FAILED its gating IREN check (the proxy does not restore IREN's Jan 2026 A/A+) and was NOT adopted. The improvement carries a major caveat: 15 of the 22 pick differences from T0 are tie-break-driven (the binary +1 sentiment conviction boosting picks), only 7 grade-driven. This test isolates which one does the work.

**Variant (primary):** T1-grade-only (T1go) = the SAME sentiment-augmented grade panel as #29's T1 (same +3% earnings-reaction proxy, same repo grade rules with the release-bullish branches able to fire, same grades for every name at every reset) BUT the sentiment analyst's conviction contribution is set to 0 — sentiment can change the GRADE (via the A+/A branches and its vote) but adds nothing to the conviction used for the highest-conviction sleeve pick. All other analysts, weights, veto, resets, costs, window, universe identical to #29.

**Controls:** T0 = flat H3 no-sentiment (must reproduce +270.3% corrected, Sharpe 1.60, maxDD −21.1%, and the H2 trade list exactly). T1 from #29 (+292.4%) as the comparison point (reproduce, do not re-derive the grade panel — reuse #29's grade computation, changing only the conviction term).

**The only question:** does the grade-only variant still beat flat H3 and survive without-top-trade sensitivity? If YES, the grades are doing the work. If it collapses to ~T0, the tie-break was the edge.

**Why this isolates the effect cleanly (stated before the run):** in #29's `grade_panel_sent`, the summed conviction is the sum of the per-analyst weighted convictions, with the sentiment term = w_sentiment × stance (+1/0). The per-analyst weights are identical between the 4-analyst (T0) and 5-analyst (T1) weightings (scale = 1.0 in both: fundamental 1, technical 1, value 1, rotation 0.5, sentiment 1). So T1go's conviction = T1's conviction − sentiment term = T0's conviction, exactly. The script asserts this (np.allclose). Consequence: any pick difference T1go vs T0 is grade-driven BY CONSTRUCTION (same conviction, different grade sets); any pick difference T1 vs T1go is tie-break-driven BY CONSTRUCTION (same grades, different conviction). The 15/7 split from #29 should decompose exactly along those lines.

**Validation bar:** same standard decision gate (beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, maxDD no worse than SPY by > 5pp, Sharpe at least as good as SPY; pass on test AND overall) AND without-top-trade sensitivity. Report whether grade-only beats flat H3 on overall return (or improves maxDD by at least 2pp without losing return), and how it compares to T1's +292.4%.

**IREN check:** report it (expected to be identical to #29 — same grade panel, IREN still C at the Jan 9, 2026 reset, proxy never fires). Do not re-litigate it; this test is about attribution, not about restoring IREN. The IREN failure stands regardless of this test's outcome.

**CRWV check:** report the per-name CRWV sequence under grade-only vs T0 vs T1. The CRWV signal set is grade-determined, so under the same grade panel as T1 it is expected to be identical to T1's (6 signals, Sep 2026 loser upgraded to A+) — compute and report it, do not just assert it.

**ROBUSTNESS (only if grade-only passes the gate):** nearby proxy thresholds (+2%, +5%) with conviction 0 — does the verdict survive?

**Method:** window 2022-10-03–2026-11-06, 56-name universe (54 tradeable), $10,000, 7.5 bps/side, 20-session resets anchored 2022-10-03, 80% SPY / 20% sleeve. Walk-forward tune/test as before. CORRECTED evaluation (`norm_curve` from #29 — do NOT use the old `evaluate()`); report both corrected and as-published figures for comparability.

**Scope:** backtest only. Do NOT touch the dashboard, the paper trade, `grades.json`, `grade_markers.json`, or `grade_actions_history.json` — those are the LIVE no-sentiment grades. The paper trade starts Mon Nov 9 on no-sentiment grades and is NOT changed by this test; adopting any sentiment variant is a separate decision by Ani (adoption would change the grade basis of the paper trade and may require restarting it).

## 1. Verdict

**The tie-break was the edge. The grades alone do not beat flat H3 — they are worse, so there is nothing to adopt.**

| Variant | Overall | Sharpe | MaxDD | Gates | Test | Verdict |
|---|---:|---:|---:|---:|---:|---|
| T0 flat H3 (control) | +270.3% | 1.60 | −21.1% | 2/3 | +73.3% | Control — reproduced exactly |
| T1 sentiment-augmented (+3% proxy) | +292.4% | 1.57 | −22.2% | 2/3 | +98.2% | Passes gate, survives sensitivity — but IREN check FAILS, NOT adopted (#29) |
| **T1go grade-only (+3% proxy grades, sentiment conviction 0)** | **+250.8%** | **1.46** | **−21.1%** | **2/3** | **+77.2%** | **FAILS the gate (test consistency) and does NOT beat flat H3** |

The attribution is clean and decisive:

- **Grade effect: −19.5pp.** T1go (+250.8%) vs T0 (+270.3%). The sentiment-augmented grades, with the pick ordering held exactly as in T0, are *worse* than flat H3 — not just neutral.
- **Tie-break effect: +41.5pp.** T1 (+292.4%) vs T1go (+250.8%). The binary +1 sentiment conviction — the assumption #29 documented but did not pre-register — is worth +41.5pp overall.
- **T1's +22.1pp edge over flat = +41.5pp tie-break minus 19.5pp grade drag.** The whole of #29's improvement, and more, came from the tie-break.
- **Gate:** T1go's overall gate passes (beats both overall, 2/3 sub-periods, drawdown and Sharpe OK) but the **test gate FAILS** — Jan–Oct 2025 +19.8% misses QQQ +21.4% by 1.6pp (1 of 2 test sub-periods beaten). It also **fails without-top-trade** (+160.1% without the open SNDK, vs T1's +190.9% PASS).

**IREN check: FAIL, as expected — the failure stands regardless of this test's outcome.** Same grade panel as #29, IREN still C at the Jan 9, 2026 reset. This test was about attribution, not about restoring IREN, and it answers that question: the sentiment proxy's grades do not carry the improvement. Do not adopt any sentiment variant on this evidence, and do not change the paper trade.

## 2. Results in detail

**T0 control — reproduced exactly.** Overall +270.3%, Sharpe 1.60, maxDD −21.1%, tune +112.9%, test +73.3%, gates 2/3, PASS. As-published window +185.9%. Trade list matches `trades_grading_H2.csv` exactly (6 closed trades), open MU.

**T1 — reproduced exactly from #29.** Overall +292.4%, Sharpe 1.57, maxDD −22.2%, tune +97.2%, test +98.2%, gates 2/3, PASS. Open SNDK. This validates that the grade panel reused here is identical to #29's.

**T1go (grade-only).** Overall +250.8% (−19.5pp vs T0, −41.5pp vs T1), Sharpe 1.46, maxDD −21.1% (identical to T0), tune +97.2% (identical to T1's tune), test +77.2% (beats T0's +73.3% but fails test consistency — see below), gates 2/3 — misses G1 only (+44.6% vs QQQ +51.1%); G2 +65.2%, G3 +45.8%. As-published window: +170.8%. 6 closed trades, 100% win (no losing closed trade), open SNDK (+207.5% unrealised, entered 2025-11-11 — same open position as T1).

**Where the −19.5pp grade drag comes from (sleeve paths).** The tune-window paths of T1 and T1go are identical (+97.2% both, vs T0 +112.9%): the grade changes hurt in tune, and the tie-break did not change the tune path at all (the sleeve was holding at every reset where the top pick differed). The test window is where the tie-break acts (+98.2% T1 vs +77.2% T1go).

| | T0 | T1 | T1go |
|---|---|---|---|
| Closed | KLAC +13.7%, AVGO +33.4%, ANET +39.3%, NVDA +120.1%, META +1.4%, KLAC +31.9% | KLAC +13.7%, AVGO +33.4%, ANET +50.0%, NVDA +40.6%, STX −11.3%, META +37.0%, LRCX +36.1%, WDC +50.1% | KLAC +13.7%, AVGO +33.4%, ANET +50.0%, NVDA +40.6%, META +13.8%, KLAC +27.2% |
| Open | MU (+269.3%, entered 2025-10-14) | SNDK (+207.5%, entered 2025-11-11) | SNDK (+207.5%, entered 2025-11-11) |

The grade effect shows up mainly in **exit timing**, not in picks (see §5): under T1's grades ANET stays A two months longer (sold Mar 11, 2024, +50.0%, vs Jan 11, 2024, +39.3% in T0), so NVDA is entered two months late (Mar 11, 2024, +40.6% vs Jan 11, 2024, +120.1% in T0) — that one late entry is most of the grade drag. And KLAC stays A longer under T1's grades (sold Nov 11, 2025 vs Oct 14, 2025 in T0), so T1go is still holding KLAC at the Oct 14, 2025 reset and **misses the MU entry entirely**, buying SNDK on Nov 11 instead — the same open position as T1, but reached without the tie-break. The grades kept the sleeve in the right names longer in two cases (ANET, KLAC) and it cost return both times: longer holds are not better holds here.

**Calibration — identical to T1 by construction (same grades).** A+ n=223 mean +3.99%, A n=226 +3.65%, B n=635 +1.18%, C n=1,553 +2.64% (T0: A n=247 +3.60%, B +1.23%, C +2.79%). The grades still rank returns — the ranking is real, but ranking does not translate into a better sleeve once the pick ordering is held fixed. The grade signal is real; the portfolio edge was not in the grades.

## 3. IREN check

**FAIL — stands exactly as in #29.** Same grade panel, same rows (verified against #29's recorded rows, identical).

| Reset | T1go grade | T0 grade | Votes T1 (T0) | Stances F / T / S / V / R | Vetoed |
|---|---|---|---|---|---|
| 2025-12-10 | C | C | −1.0 (−1.0) | 0 / 0 / 0 / −1 / 0 | Yes (value bearish) |
| **2026-01-09** | **C** | **C** | **−1.0 (−1.0)** | **0 / 0 / 0 / −1 / 0** | **Yes** |
| 2026-02-09 | C | C | 0.0 (−1.0) | 0 / 0 / +1 / −1 / 0 | Yes (value bearish) |

IREN grades A/A+ at 12 resets under T1go (identical list to #29's T1) vs none under T0 — but not at the Jan 2026 reset. The proxy never fires for IREN at Jan 9 (Nov 6, 2025 earnings reaction −10.1%), and even with sentiment restored the votes would be 0.0 (still C). Nothing in this test changes #29's conclusion: the price-reaction proxy is the wrong proxy for release tone, and daily-vs-reset granularity is a second, independent gap. The IREN chart gap remains a known discrepancy.

## 4. CRWV check

**Identical to T1 — verified, not just asserted.** The CRWV signal set is grade-determined and the grade panel is T1's, so the signals match #29's T1 exactly (asserted against `sentiment_augmented_results.json` in the run).

| Buy signal | T0 | T1go (= T1) |
|---|---|---|
| 2025-05-21 $107.39 → 2025-08-18 $96.80 | — (no signal) | A, −9.9% |
| 2025-06-20 $183.58 → 2025-08-18 $96.80 | — (no signal) | A, −47.3% |
| 2025-07-21 $124.91 → 2025-08-18 $96.80 | — (no signal) | A, −22.5% |
| 2026-05-06 $137.98 → 2026-07-06 $86.46 | A, −37.3% | A, −37.3% (unchanged) |
| 2026-06-04 $108.03 → 2026-07-06 $86.46 | A, −20.0% | A, −20.0% (unchanged) |
| 2026-09-29 $85.93 → 2026-10-27 $59.57 | A, −30.7% | **A+, −30.7%** (upgraded, same loss) |

Per-name position trades: T0 has 2 (May 6 → Jul 6 −37.4%; Sep 29 → Oct 27 −30.8%); T1go has 3 (adds May 21 → Aug 18 −10.0%), same as T1. The sleeve never held CRWV in any variant, so none of this touches the sleeve P&L — but on the chart CRWV goes from 3 losing Buy arrows to 6, one of them an A+, under the sentiment grades. The grade-only test does not rescue CRWV: the grades themselves add the losing signals; the tie-break only decides which A name the sleeve picks.

## 5. Pick attribution (grade-driven vs tie-break-driven)

**The isolation held exactly as designed — and the pre-registered decomposition prediction was wrong, which is itself the finding.**

The script asserted that T1go's conviction equals T0's conviction exactly (max abs diff 8.88e-16). So, by construction: any top-pick difference T1go vs T0 is grade-driven; any top-pick difference T1 vs T1go is tie-break-driven. The counts:

| Comparison | Top-pick diffs | Grade-driven | Tie-break-driven |
|---|---|---|---|
| T1go vs T0 (same conviction, different grades) | **1** | 1 | 0 |
| T1 vs T1go (same grades, different conviction) | **21** | 0 | 21 |
| T1 vs T0 (reproduces #29) | 22 | 7 | 15 |

**The predicted decomposition did NOT hold.** The pre-registration said the T1go-vs-T0 diffs should equal #29's 7 grade-driven diffs and the T1-vs-T1go diffs should equal #29's 15 tie-break diffs. The actual counts are 1 and 21. The reason is that #29's classification rule is not causal: it labels a T1-vs-T0 diff "grade-driven" if either pick changed A-status between the grade panels — but a name can become A (a grade change) yet still not win the pick under equal conviction. The grade change made the name *eligible*; the +1 sentiment conviction is what made it *win*. Only 1 of #29's 7 "grade-driven" diffs actually flips the pick when conviction is held equal (2024-01-11: T1go AVGO vs T0 NVDA). The other 6 are grade-enabled but tie-break-decided.

**The causal decomposition is therefore 1 pure grade-effect pick diff vs 21 pure tie-break pick diffs.** The sentiment conviction flips the top pick at 21 of 52 resets — the binary +1 is large relative to the spread of convictions among A names. The 21 tie-break diffs (T1 pick vs T1go pick): 2023-06-22 NVDA/AVGO, 2023-07-21 ORCL/AVGO, 2023-10-16 GOOGL/NVDA, 2024-04-09 META/AVGO, 2024-06-05 NVDA/WDC, 2024-08-30 ANET/NVDA, 2024-10-28 COHR/NVDA, 2024-11-25 COHR/NVDA, 2024-12-24 COHR/NVDA, 2025-01-27 COHR/ANET, 2025-02-25 STX/KLAC, 2025-03-25 STX/META, 2025-05-21 LRCX/KLAC, 2025-06-20 LRCX/KLAC, 2025-07-21 LRCX/KLAC, 2025-10-14 WDC/MU, 2025-12-10 SNDK/MU, 2026-05-06 SNDK/WDC, 2026-06-04 STX/WDC, 2026-09-29 MU/SNDK, 2026-10-27 COP/MU. The single most expensive tie-break diff is 2025-10-14: T1 picks WDC (+50.1% in 20 days) while T1go picks MU (+269.3% open) — the tie-break *cost* T1 the MU trade, and T1 still finished ahead overall because of the other 20 flips (notably the SNDK chain). The tie-break is a large, noisy lever, not a precision instrument: it wins on net here (+41.5pp) but it also throws away the single best trade in the window.

**Correction to #29's caveat:** #29 said "15 of 22 pick differences are tie-break-driven, only 7 grade-driven." The causal reading from this test is stronger: **21 of 22 pick differences are tie-break-driven, 1 is grade-driven.** The sentiment analyst's grade contribution barely moves the sleeve's picks at all; its conviction contribution moves them constantly.

## 6. Without-top-trade sensitivity

- **T0 without MU** (entered 2025-10-14, +269.3% unrealised): +178.0%, PASS=False. Reproduces the known single-trade dependence of flat H3.
- **T1 without SNDK** (entered 2025-11-11, +207.5% unrealised): +190.9%, PASS=True. Reproduces #29.
- **T1go without SNDK** (entered 2025-11-11, +207.5% unrealised): **+160.1%, PASS=False.** Grade-only fails the sensitivity check that T1 passed — removing the open SNDK leaves it below both benchmarks' gate bar. The grade-only variant is *more* single-trade-dependent than flat H3 on this measure, not less: without its largest trade it falls to +160.1% (vs T0's +178.0% without MU). The tie-break, not the grades, is what made T1 survive the sensitivity check.

## 7. Robustness

**Skipped, as pre-registered.** T1go does not pass the gate, the sensitivity check, or the improvement bar, so the nearby-threshold (+2%, +5% with conviction 0) runs were not done. There is nothing to robustify: the grade-only variant fails on its primary numbers, and a threshold change cannot fix a −19.5pp grade drag or a failed test-consistency leg.

## 8. What this means for the live system

- **Do NOT adopt any sentiment variant. The paper trade stays on flat H3 (no-sentiment) as defined.** The dashboard, `grades.json`, `grade_markers.json`, and `grade_actions_history.json` are untouched — this test wrote only its own report, script, results JSON and trade logs. The paper trade starts Mon Nov 9 on no-sentiment grades and is NOT changed by this test.
- **#29's gate pass is now explained, and it is not evidence for a sentiment analyst.** T1's +22.1pp edge over flat H3 decomposes as +41.5pp from the binary +1 sentiment conviction (an un-pre-registered assumption about how much a bullish release should boost a pick) minus 19.5pp from the sentiment grades themselves. A sentiment *grade* input, as proxied, makes the system worse; a sentiment *conviction boost* makes it better by a large, noisy amount. Neither is the repo's sentiment analyst — the repo's reader scores tone on a continuous scale, not a binary +1 — and the proxy fails the IREN check that would have tied it to the repo. There is no version of this proxy to adopt.
- **The binary +1 is doing far more work than anyone assumed.** It flips the top pick at 21 of 52 resets. Any future sentiment design must pre-register the conviction mapping (continuous score? capped? scaled to the conviction spread?) before running, because the result is extremely sensitive to it — the whole +41.5pp turns on a single untested constant.
- **The grades do rank returns (A+ +3.99%, A +3.65% vs B +1.18%), and still do not help the sleeve.** Ranking and portfolio edge are different things here: the sentiment grades add A names that are, on average, fine, but they change exit timing in ways that cost return (ANET held two months longer, NVDA entered two months late, MU missed entirely). This is the same lesson as the conviction-within-A diagnostic (#20) and the risk-adjusted selection test (#26): within-A picking and holding decisions do not improve by adding inputs — the edge lives in the A-vs-B/C cut and the single top pick, and extra inputs mostly add noise.
- **The IREN chart gap remains a known discrepancy, flagged as such.** The replication's record is not the repo's record. What would actually close it: the repo's tone layer (DeepSeek reader over earnings releases — not sourceable point-in-time here) or the repo's own grade record from Ani's machine (the desk data store, not reachable from here). Neither is accessible from this workspace. A price-reaction proxy is the wrong substitute, and this test closes that line of inquiry: the proxy's grades are worse than no sentiment at all.
- **Decisions for Ani (no action without her go-ahead):** (1) leave the live system as-is (flat H3, no sentiment) — the paper trade continues unchanged; (2) the sentiment route is closed on the proxy evidence — do not run further proxy variants without a different, pre-registered sentiment source; (3) the bigger issue she named — "the repo grade was definitely much better" — is confirmed as real in the IREN case, but the only ways to close it are the repo's tone layer or its grade record, both outside this workspace.
