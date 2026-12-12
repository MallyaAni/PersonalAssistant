# Sentiment-augmented grades test — register row #29

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `sentiment-augmented-grades-test-2026-11-08.py`
(results JSON: `sentiment_augmented_results.json`; trade logs: `trades_sentiment_aug_T0.csv`, `trades_sentiment_aug_T1.csv`)

## 0. Pre-registered spec (fixed before running — nothing below was changed after seeing results)

**Question (Ani, 2026-11-08):** the repo's grades were better than our no-sentiment replication. Evidence: (1) IREN graded A and A+ in Jan 2026 in the repo (veto commit ca127345) but our replication grades IREN B x3, C x49 across 52 resets, never A. (2) CRWV's three 2026 Buy signals in our replication all lost money (May 6 2026 $137.98 -> Jul 6 $86.46, -37.3%; Jun 4 $108.03 -> Jul 6 $86.46, -20.0%; Sep 29 $85.93 -> Oct 27 $59.57, -30.7%). The missing piece is the sentiment analyst (per-company release tone). Can a proxy for it restore IREN and improve H3?

**Proxy (primary):** "release-bullish" = the most recent earnings release BEFORE the reset had a positive 2-day price reaction > +3%. Reaction = Adj Close 2 sessions after the release date / Adj Close on the release date - 1. Point-in-time only: the reaction must be fully observable by the reset (release date + 2 sessions <= reset); if the most recent release's reaction is not yet observable, fall back to the previous release whose reaction is observable. Sentiment stance = +1 (bullish) if the proxy fires, else 0 (neutral). NO bearish sentiment stance is invented from the proxy. Earnings dates from `data/earnings_dates.json` (51 of 56 tickers have dates; the 5 without — QQQ, VIXY, SPY, SCHD, XLE — are ETFs/index with no earnings, stance 0 always).

**Sentiment conviction (tie-break):** = the stance itself (+1 where bullish, 0 where neutral). Documented choice, not pre-registered by the task: the proxy is binary, so the minimal assumption is used. The GRADE does not depend on it — only the ordering among A names at a reset. A pick-comparison diagnostic reports whether any sleeve pick differs between T0 and T1 and whether the difference is grade-driven or tie-break-driven.

**Grades:** the full grade panel recomputed with the sentiment analyst added — same 5-analyst structure, repo weights (H2 equal: fundamental 1, technical 1, sentiment 1, value 1, rotation 0.5; rescaled to the equal total, which leaves them unchanged), veto (any bearish core analyst — fundamental, technical, sentiment, value — caps the grade at B; sentiment is never bearish under the proxy, so the veto is effectively fundamental/technical/value), A+/A/B/C rules exactly as repo `grading.py` `grade_stances` (A+ = release-bullish AND votes >= 2; A = votes >= 2, OR release-bullish AND votes >= 1, OR fundamental+technical both bullish AND votes >= 1.5; B = votes >= 0.5; else C). All other analysts unchanged — the grading-test panels are reused by exec'ing `grading-system-test-2026-11-08.py` up to (not including) its run section. A+ can now fire.

**Variants:** T0 = flat H3 no-sentiment control (must reproduce +270.3% true window, Sharpe 1.60, maxDD -21.1%, and the H2 trade list exactly). T1 = sentiment-augmented H3 (same 80/20, same resets, same costs) with the +3% proxy.

**Validation bar, in order:**
1. **IREN CHECK (gating):** does T1 grade IREN A or A+ at the Jan 2026 resets? If NO, the proxy fails its primary purpose — report that plainly as the headline result and do NOT claim an improvement. (Still report T1's gate numbers for completeness.)
2. **GATE:** does T1 pass the standard decision gate (beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, maxDD no worse than SPY by > 5pp, Sharpe at least as good as SPY; pass on test AND overall) AND survive without-top-trade sensitivity AND beat flat H3 on overall return (or improve maxDD by at least 2pp without losing return)? Only then is it a candidate.
3. **CRWV CHECK:** what happens to CRWV's three 2026 Buy signals under T1 — do they disappear, change dates/prices, or improve? Report the per-name CRWV signal outcomes under T0 vs T1.
4. **ROBUSTNESS (only if T1 passes):** nearby proxy thresholds (+2%, +5% 2-day reaction) — does the verdict survive?

**Method:** window 2022-10-03–2026-11-06, 56-name universe (54 tradeable), $10,000, 7.5 bps/side, 20-session resets anchored 2022-10-03, 80% SPY / 20% sleeve. Walk-forward tune/test as before. CORRECTED evaluation (`norm_curve` from sentiment-gate-test-2026-11-08.py — do NOT use the old `evaluate()`); report both corrected and as-published figures for comparability.

**Scope:** backtest only. Do NOT touch the dashboard, the paper trade, `grades.json`, `grade_markers.json`, or `grade_actions_history.json` — those are the LIVE no-sentiment grades. The paper trade starts Mon Nov 9 on no-sentiment grades and is NOT changed by this test; if T1 wins, adopting it is a separate decision by Ani (adoption would change the grade basis of the paper trade and may require restarting it).

## 1. IREN trigger identification (pre-run finding — established before the run)

- The repo's veto commit ca127345 (2026-09-06, verified via GitHub API): "The losing case it removes is a bullish release and tape over bearish filings (IREN, January 2026: A and A+ grades followed by -22% and -26%)."
- There was **NO IREN earnings release in January 2026** (earnings dates: 2025-11-06 -> 2026-02-05). The Microsoft $9.7B contract was announced BEFORE the Nov 6, 2025 earnings (that earnings was the first detailed update following the announcement), not in January 2026. IREN's January 2026 price run ($39.41 on Dec 29 -> $62.94 on Jan 28) was a steady climb with no single announcement spike.
- Therefore the repo's January 2026 IREN A/A+ grades could only have come from the sentiment analyst reading the **Nov 6, 2025 earnings release's TONE** (guidance/demand around the Microsoft deal) as bullish, with that tone persisting as the "last release" into January, when the tape turned bullish. The repo grades DAILY; our replication grades only at 20-session resets (Jan 9 is the only January reset). The -22%/-26% after the January grades matches the fall from the late-January highs (~$60-63) to ~$46 (Feb 9) / ~$40 (Feb 5).
- The 2-day price reaction to that Nov 6, 2025 release was **-10.1%** by the pre-registered definition (Nov 6 close $66.96 -> Nov 10 close $60.17, the 2 sessions after the release date). **Tone and price reaction DIVERGE here:** the release's tone was (apparently) bullish while the market's reaction was strongly negative.
- **Consequence for the proxy, stated before the run:** the proxy CANNOT fire for IREN at the Jan 9, 2026 reset (most recent earnings Nov 6, 2025, reaction -10.1% < +3%). By construction, the proxy is expected to FAIL the IREN check. This is a finding about the proxy, not a reason to widen it after seeing results: a price-reaction proxy is the wrong proxy for release tone, because tone is what the company said and the market's reaction can go the other way. (The run will confirm or refute this; if T1 somehow grades IREN A at Jan 9, the deduction is wrong and the run's evidence governs.)
- Second, independent obstacle: the veto (added Sep 2026, AFTER the Jan 2026 grades) caps the grade at B if any core analyst is bearish — and the commit itself says the filings were bearish ("a bullish release and tape over bearish filings"). The run will report IREN's analyst stances at the Jan 9 reset; if fundamental is bearish there, then even a perfect sentiment restoration would not make IREN A at that reset under the CURRENT grade rule with the veto on. The IREN check as stated therefore tests the proxy AND the veto jointly.

## 2. Verdict

**FAIL as a candidate — the proxy does not restore IREN's January 2026 grades, so T1 is NOT adopted, even though it passes the gate.** The IREN check was pre-registered as gating, and it fails. Do not claim an improvement from this test, and do not change the paper trade.

| Variant | Overall | Sharpe | MaxDD | Gates | Test | Verdict |
|---|---:|---:|---:|---:|---:|---|
| T0 flat H3 (control) | +270.3% | 1.60 | −21.1% | 2/3 | +73.3% | Control — reproduced exactly |
| T1 sentiment-augmented (+3% proxy) | +292.4% | 1.57 | −22.2% | 2/3 | +98.2% | **PASSES gate, survives sensitivity, beats flat H3 — but IREN check FAILS, so NOT a candidate** |

The gate numbers are real and are reported honestly below: T1 passes the standard gate on overall AND test, survives without-top-trade (+190.9%, PASS — unlike T0, which collapses to +178.0% and FAILS without MU), beats flat H3 by +22.1pp overall, and the pass survives nearby thresholds (+2%: +278.2%; +5%: +286.6%, both passing gate and sensitivity). But the improvement is NOT the improvement this test was designed to find (restoring the sentiment analyst for IREN), and it carries a major caveat: **15 of the 22 pick differences from T0 are tie-break-driven** — they depend on the binary-conviction assumption (+1 where the proxy fires), which the task did not pre-register. The sentiment analyst's value is suggested, not proven, by this proxy. And on CRWV the proxy makes things worse (adds three losing signals, upgrades a loser to A+). The paper trade stays on flat H3.

## 3. Results in detail

**T0 control — reproduced exactly.** Overall +270.3%, Sharpe 1.60, maxDD −21.1%, tune +112.9%, test +73.3%, gates 2/3, PASS. The as-published window (2023-07-06 start) reproduces +185.9%, Sharpe 1.57, maxDD −21.1%. The trade list matches `trades_grading_H2.csv` exactly (6 closed trades), open position MU. This validates the engine and the panel reuse.

**T1 (+3% proxy).** Overall +292.4% (+22.1pp over flat H3), Sharpe 1.57, maxDD −22.2% (1.1pp worse than T0), tune +97.2% (WORSE than T0's +112.9%), test +98.2% (better than T0's +73.3%, test Sharpe 1.49 vs 1.34), gates 2/3 — misses G1 only (+44.6% vs QQQ +51.1%); G2 +74.8%, G3 +55.6%. As-published window: +202.9%. 8 closed trades, 88% win (7 wins, 1 loss: STX −11.3%), open SNDK (+207.5% unrealised, entered 2025-11-11). The improvement is test-period-driven, not tune-driven — the variant was not selected on tune, so this is not tune-overfitting, but the edge is concentrated in the test window.

**Sleeve trades.**

| | T0 | T1 |
|---|---|---|
| Closed | KLAC +13.7%, AVGO +33.4%, ANET +39.3%, NVDA +120.1%, META +1.4%, KLAC +31.9% | KLAC +13.7%, AVGO +33.4%, ANET +50.0%, NVDA +40.6%, STX −11.3%, META +37.0%, LRCX +36.1%, WDC +50.1% |
| Open | MU (+269.3%, entered 2025-10-14) | SNDK (+207.5%, entered 2025-11-11) |

T1 does NOT catch MU. At the Oct 14, 2025 reset it picks WDC (+50.1% in 20 days) instead of MU — a tie-break-driven difference — then SNDK at Nov 11, 2025. T1's +22.1pp edge comes from a different path (WDC + SNDK) rather than a better MU. Its largest trade is the open SNDK, not MU.

**Sentiment coverage.** Bullish at 691 of 2,808 name-resets (24.6%); 45 of 54 names are ever bullish at a reset. Grade distribution at resets: A+ 8.1% (new — T0 has none), A 8.3% (T0: 9.0%), B 23.0%, C 60.5%. A/A+ total 16.4% vs T0's 9.0% — the sentiment analyst nearly doubles the A-rate, so the system becomes substantially less selective.

**Calibration — do T1 grades still rank returns?** 20-session forward excess vs SPY, by grade at resets: A+ n=223 mean +3.99%, median +1.55%, win 57%; A n=226 mean +3.65%, median +2.35%, win 59%; B n=635 mean +1.18%, median −0.13%, win 49%; C n=1,553 mean +2.64%, median +0.77%, win 54%. Grades still rank returns under T1, and A+ ranks best — but only slightly above A (+3.99% vs +3.65%), and the A sample is split across two buckets (A n falls from 247 in T0 to 226 in T1 as 223 name-resets move to A+).

**Pick comparison (the tie-break caveat).** The top-conviction A name differs between T0 and T1 at 22 of 52 resets. Of those, **15 are tie-break-driven** (both names were A in both variants; the order flipped because the binary +1 sentiment conviction boosted the pick) and only **7 are grade-driven** (a name entered or left the A set). The binary-conviction assumption — documented, but not pre-registered by the task — is doing most of the pick-changing work. The improvement's dependence on it is untested here (see §8 for the follow-up that would separate the grade effect from the tie-break effect).

## 4. IREN check

**FAIL.** T1 does not grade IREN A or A+ at the Jan 2026 reset, and the run shows why — two independent blockers, either of which alone is enough.

| Reset | T1 grade | T0 grade | Votes T1 (T0) | Stances F / T / S / V / R | Vetoed |
|---|---|---|---|---|---|
| 2025-12-10 | C | C | −1.0 (−1.0) | 0 / 0 / 0 / −1 / 0 | Yes (value bearish) |
| **2026-01-09** | **C** | **C** | **−1.0 (−1.0)** | **0 / 0 / 0 / −1 / 0** | **Yes** |
| 2026-02-09 | C | C | 0.0 (−1.0) | 0 / 0 / +1 / −1 / 0 | Yes (value bearish) |

1. **The proxy does not fire at Jan 9.** The most recent IREN earnings before that reset is Nov 6, 2025, whose 2-day reaction was −10.1% (Nov 6 close $66.96 → Nov 10 close $60.17), far below the +3% bar. Sentiment stance is 0. This confirms the pre-run deduction exactly: tone and price reaction diverge on this release, and a price-reaction proxy cannot reproduce a tone reading when they go opposite ways.
2. **Even if it had fired, IREN could not grade A at Jan 9.** With sentiment +1, votes would be 0.0 (value −1 cancels it, fundamental and technical neutral) — still C, since A via the release-bullish branch needs votes ≥ 1 and B needs ≥ 0.5. And the veto (value bearish) would cap the grade at B regardless. The other analysts at the Jan 9 reset simply do not support an A. The repo's daily A/A+ grades in January must have had a bullish tape (technical +1) on the days they fired; our system only acts at 20-session resets, so those daily grades never enter. **This is a second, independent gap — daily-vs-reset granularity — not just the missing sentiment analyst.**
3. **The proxy fires one reset late.** At Feb 9, 2026 the most recent earnings is Feb 5, 2026, whose reaction was +16.0% — so sentiment is +1 and votes rise to 0.0 — but the grade is still C (value still bearish, votes too low). The proxy "restores" a bullish release for IREN a month after the repo's January grades, and it still does not make IREN A.

**The proxy does restore IREN A grades in general — just not the January 2026 case.** IREN grades A/A+ at 12 resets under T1 (2024-06-05, 2024-07-05, 2024-08-02, 2024-10-28, 2024-11-25, 2024-12-24, 2025-01-27, 2025-06-20, 2025-07-21, 2025-08-18, 2025-09-16, 2025-10-14) vs none under T0. So the sentiment analyst (as proxied) is not useless for IREN — it misses the specific case that motivated the test, because that case's trigger was a tone-bullish release the market sold off, followed by a month in which the other analysts did not support an A at the reset.

## 5. CRWV check

**The proxy makes CRWV worse, not better.** It adds losing signals and upgrades a loser to A+.

| Buy signal | T0 | T1 |
|---|---|---|
| 2025-05-21 $107.39 → 2025-08-18 $96.80 | — (no signal) | A, −9.9% |
| 2025-06-20 $183.58 → 2025-08-18 $96.80 | — (no signal) | A, −47.3% |
| 2025-07-21 $124.91 → 2025-08-18 $96.80 | — (no signal) | A, −22.5% |
| 2026-05-06 $137.98 → 2026-07-06 $86.46 | A, −37.3% | A, −37.3% (unchanged) |
| 2026-06-04 $108.03 → 2026-07-06 $86.46 | A, −20.0% | A, −20.0% (unchanged) |
| 2026-09-29 $85.93 → 2026-10-27 $59.57 | A, −30.7% | **A+, −30.7%** (upgraded, same loss) |

- The three 2026 signals are unchanged in date, price and outcome — the proxy does not fire for CRWV at the May 6 or Jun 4 resets (most recent earnings Feb 26, 2026, reaction −20.1%; May 7, 2026, reaction −11.0%), and at Sep 29 it fires (Aug 11, 2026 earnings, reaction +17.7%) and upgrades the signal to A+ without changing the −30.7% loss.
- The three NEW 2025 signals all lose, and they all come from one release: the May 14, 2025 earnings (+19.0% reaction) makes CRWV release-bullish from May 21 through the Aug 18 reset, so the proxy keeps it A while the price collapses from $183.58 to $96.80. A positive earnings reaction is not a reliable bullish-release signal for CRWV either — the reaction was to one release, and the proxy's persistence (until the next earnings) carries it across months of decline.
- Per-name position trades: T0 has 2 (May 6 → Jul 6 −37.4%; Sep 29 → Oct 27 −30.8%); T1 has 3 (adds May 21 → Aug 18 −10.0%). The sleeve never held CRWV in either variant, so none of this touches the sleeve P&L — but on the chart, which is what Ani was looking at, CRWV goes from 3 losing Buy arrows to 6, one of them an A+.

## 6. Without-top-trade sensitivity

- **T0 without MU** (entered 2025-10-14, +269.3% unrealised): +178.0%, PASS=False. Reproduces the known single-trade dependence of flat H3.
- **T1 without SNDK** (entered 2025-11-11, +207.5% unrealised): +190.9%, PASS=True. T1 survives without-top-trade — it is less single-trade-dependent than T0. Without its largest trade it still beats both benchmarks (+190.9% vs QQQ +145.6%, SPY +111.2%) and passes the gate, whereas T0 without MU fails.
- Caveat, stated plainly: T1's largest trade is also an open unrealised trade (SNDK), so the same kind of caveat applies as for T0's MU — the pass rests partly on an open trade. It is less severe (the without-top variant still passes), but it is not eliminated. Only forward paper-trading can test finding the next winner.

## 7. Robustness (only if T1 passes)

Ran because T1 passed the gate, the sensitivity check and the improvement bar (the code's condition — the IREN check is separate and failed, so this robustness does **not** make T1 a candidate).

| Threshold | Overall | Sharpe | MaxDD | Gate | Without-top | Beats flat |
|---|---:|---:|---:|---:|---:|---:|
| +3% (primary, T1) | +292.4% | 1.57 | −22.2% | PASS | +190.9% PASS | Yes |
| +2% (T1b) | +278.2% | 1.55 | −20.9% | PASS | +180.4% PASS | Yes |
| +5% (T1c) | +286.6% | 1.57 | −22.2% | PASS | +186.6% PASS | Yes |

The gate pass survives nearby thresholds (2/2): no threshold fragility. The +2% variant has a slightly better maxDD (−20.9%) at a lower return; the +5% variant is close to +3%. Robustness on the threshold axis is not the problem — the problem is the IREN check and the tie-break caveat, which no threshold fixes.

## 8. What this means for the live system

- **Do NOT adopt T1. The paper trade stays on flat H3 (no-sentiment) as defined.** The dashboard, `grades.json`, `grade_markers.json`, and `grade_actions_history.json` are untouched — this test wrote only its own report, script, results JSON and trade logs. The paper trade starts Mon Nov 9 on no-sentiment grades and is NOT changed by this test.
- **The IREN chart showing no Buy signals is a real limitation of the no-sentiment replication, and this test shows a price-reaction proxy does NOT fix it.** Two blockers: (a) tone ≠ price reaction — IREN's Nov 2025 release was tone-bullish but the market sold it off (−10.1%); (b) at the Jan 9 reset the other analysts do not support an A even with sentiment restored (value bearish, fundamental/technical neutral), and the repo's daily grades are not reachable at 20-session reset granularity. The IREN chart gap remains a known discrepancy, flagged as such — the replication's record is not the repo's record.
- **What would actually fix IREN:** the repo's tone layer (the DeepSeek reader over earnings releases) — not sourceable point-in-time here — or the repo's own grade record from Ani's machine (the desk data store at `/home/animallya96/deploy/anios/data/...`, not reachable from here). Neither is accessible from this workspace. A price-reaction proxy is the wrong substitute.
- **The gate pass is real but not clean.** T1 beats flat H3 by +22.1pp, survives without-top-trade, and is robust to the threshold — but 15 of 22 pick differences are tie-break-driven, so the improvement depends on the binary-conviction assumption. A natural follow-up, NOT run here because it was not pre-registered: **sentiment conviction = 0 (grade-only effect)** — if the improvement survives with conviction 0, the grades are doing the work; if it collapses, the tie-break is. That test would separate the two effects before anyone treats T1's edge as evidence for a sentiment analyst.
- **The CRWV result is a warning in the other direction:** a sentiment input that adds losing signals (and upgrades one to A+) is not obviously an improvement, even if the sleeve's total rises — the sleeve's total is driven by WDC + SNDK, not by CRWV, which the sleeve never held.
- **Decisions for Ani (no action without her go-ahead):** (1) leave the live system as-is (flat H3, no sentiment) — the paper trade continues unchanged; (2) run the conviction=0 follow-up to isolate the grade effect; (3) close the sentiment gap properly via the repo's tone layer or grade record if she can share it. The bigger issue she named — "the repo grade was definitely much better" — is confirmed as real, but this proxy is not the way to close it.
