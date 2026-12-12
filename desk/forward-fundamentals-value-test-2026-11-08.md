# Forward-fundamentals value test — register row #31

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `forward-fundamentals-value-test-2026-11-08.py`
(results JSON: `forward_value_results.json`; trade logs: `trades_forward_value_F0.csv`, `trades_forward_value_F1.csv`)

## 0. Pre-registered spec (fixed before running — nothing below was changed after seeing results)

**Question (Ani, 2026-11-08):** the per-name signals for IREN and CRWV are bad — IREN never grades A in our no-sentiment replication (B x3, C x49 across 52 resets) while the repo graded it A/A+ in Jan 2026, and CRWV's three 2026 Buy signals all lost money (-37.3%, -20.0%, -30.7%). She directed: figure out a way to get better signals for these names by evaluating price vs forward guidance or growth, forward PE, and relative value to peers — that is the fundamental part of the system.

### 0a. STEP 1 — Data sourcing investigation (done FIRST, before pre-registering the signal)

What forward-guidance / forward-growth / forward-PE / peer-multiple data is sourceable POINT-IN-TIME for each 20-session reset (window 2022-10-03–2026-11-06) for the 56-name universe, with priority on IREN and CRWV? HARD RULE applied throughout: never use as-of-today estimates for historical resets — that is lookahead.

| Data type | Source checked | Point-in-time? | Coverage / finding | Verdict |
|---|---|---|---|---|
| Analyst forward PE / consensus forward EPS | yfinance `info` (`forwardPE`, `forwardEps`, `pegRatio`) — verified live 2026-11-08: NVDA `forwardPE` 11.73, `forwardEps` 15.91, retrieved as-of-today only; yfinance has NO historical estimates endpoint. `get_earnings_dates` returns Estimated EPS only for the quarter just reported (a forecast of the quarter about to be announced, not of the NEXT quarter). IBES / FMP consensus: no key, not available. | NO | None retrievable PIT | **NOT sourceable PIT.** Using today's forward PE for 2022–2026 resets would be lookahead. |
| Company-issued guidance (revenue / EPS) | Earnings press releases (8-K Ex-99.1) via EDGAR — fetchable, verified: IREN Nov 6, 2025 release (`q1fy26resultspressreleas.htm`) and CRWV Aug 11, 2026 release (`coreweave2q26earningspress.htm`) both retrieved from sec.gov. | In principle yes, in practice NO (not uniform) | IREN's release contains NO "guidance"/"outlook" section — it guides via ARR targets ("Targeting $3.4bn in AI Cloud ARR by end of 2026", "$1.9bn expected ARR contribution" from Microsoft). CRWV's release contains NO numeric guidance at all — it states guidance is given on the earnings CALL (audio webcast), not in the filing. Formats differ per company (ARR targets, revenue ranges, EPS ranges, call-only, nothing). | **NOT uniformly sourceable.** A full-universe guidance parser (56 names x ~16 quarters, per-company patterns) is a separate project; not attempted here. IREN's ARR target is extractable, CRWV's guidance is not in any filing. |
| EV/Sales (EV = mktcap + debt − cash) | EDGAR company facts (`data/edgar/`, cached) PIT by filed date + prices + shares. Debt concepts exist with filed dates (us-gaap `LongTermDebt`, `LongTermDebtAndCapitalLeaseObligations`, `ShortTermBorrowings`; ifrs-full `Borrowings`; cash `CashAndCashEquivalentsAtCarryingValue`). Coverage check (all 53 cached EDGAR files): PIT debt series for 49/53 names (missing: ARM, CRDO, TSM, VIXY); PIT cash series for 52/53 (missing: TSM). IREN: ifrs-full `Borrowings` n=6, last filed 2023-09-13 (stale) BUT us-gaap `LongTermDebt` n=4 recent points — usable. CRWV: `LongTermDebt` n=10. | YES | 49/53 debt, 52/53 cash; missing debt treated as 0 (as the repo's own `opine_v2` does: `debt = nan_to_num(..., nan=0.0)`) | **Sourceable.** |
| P/S vs growth (PEG-like) | EDGAR TTM revenue (PIT, already in the grading panels) + trailing TTM revenue YoY growth (PIT, from the same quarters). This is the repo's own `price_sales_growth` = log P/S − log(1+g). | YES | Full universe wherever TTM revenue + growth exist | **Sourceable.** |
| Trailing P/E (where earnings positive) | EDGAR TTM net income (PIT, from the same quarters) + market cap. | YES | Profitable names only (NaN where TTM NI ≤ 0 — a loss-maker has no P/E leg, per the repo) | **Sourceable (trailing, not forward).** |

**Headline sourcing finding:** analyst forward PE and uniform company guidance CANNOT be reconstructed point-in-time for the bulk of the window from any free source available here. The repo itself says so in `backend/market/valuation.py`: "Forward multiples would need analyst consensus estimates, which are not free here; the trailing multiple and the growth rate together are the honest substitute for 'cheap for what it grows'." The test is therefore scoped to what IS sourceable: the repo's own v2-style growth-adjusted value — EV/Sales, P/S-to-growth, and trailing P/E, each vs its peer-group median — all PIT from cached EDGAR facts + prices. That is the honest substitute for "price vs forward guidance/growth, forward PE, relative value to peers", and it is exactly the repo's `opine_v2` legs (`cheap_ev_sales`, `cheap_for_growth`, `cheap_earnings`).

**What is NOT in this test (stated, not hidden):** no analyst consensus forward PE (not sourceable PIT); no company-issued guidance numbers (not uniformly sourceable — IREN guides ARR, CRWV guides on the call); no EV/ARR (IREN's ARR target is a single forward statement, not a PIT series). If Ani wants guidance parsed, that is a separate data project, starting with IREN's ARR targets.

### 0b. The signal (pre-registered)

**Forward-value analyst, REPLACING the value analyst at weight 1.** All inputs point-in-time, from the cached EDGAR facts + prices already in the grading panels (no new data fetched at run time except the EDGAR facts cache itself, which was fetched before this test):

- Market cap `CAP` = shares outstanding × close (grading panel, PIT by filed date).
- TTM revenue `TTM_REV` (grading panel, PIT by filed date).
- TTM net income `TTM_NI` (built from the same quarters, same PIT logic as `TTM_REV`).
- Total debt `DEBT` (PIT latest-filed by filed date): long-term component = first available of [us-gaap `LongTermDebtAndCapitalLeaseObligations`, us-gaap `LongTermDebt`, us-gaap `LongTermDebtNoncurrent`, ifrs-full `Borrowings`, ifrs-full `LongTermBorrowings`]; short-term component = first available of [us-gaap `ShortTermBorrowings`, us-gaap `DebtCurrent`, us-gaap `OtherShortTermBorrowings`]; debt = LT + ST, missing → 0 (repo's rule). Cash `CASH` (PIT latest-filed): us-gaap `CashAndCashEquivalentsAtCarryingValue`, else ifrs-full `CashAndCashEquivalents`; missing → 0.
- `EV = CAP + DEBT − CASH` (NaN where EV ≤ 0).
- Growth `g` = TTM revenue YoY rate = TTM revenue / TTM revenue 4 quarters earlier − 1 (from the quarters; clipped to [-0.9, 5.0] exactly as the repo's `multiples()` does).

**Legs** (each a cheapness vs the peer-group median, i.e. `-relative_to_group(log multiple, peer groups)`, min 3 peers with a finite value on the session — the repo's `relative_to_group` and `cheapness` definitions, applied to the finer peer groups below instead of the AI/software sides):

1. `cheap_ev_sales`: log(EV / TTM_REV) vs peer median. The loss-makers' leg (IREN, CRWV and the other neoclouds have no P/E leg).
2. `cheap_for_growth`: log P/S − log1p(clip(g, -0.9, 5.0)) vs peer median — the repo's `price_sales_growth`, exactly.
3. `cheap_earnings`: log(CAP / TTM_NI) vs peer median, only where TTM_NI > 0 — trailing P/E, the honest substitute for forward PE (see §0a).

**Score** = `rank_blend` of the available legs (mean of the percentile ranks of the legs with finite values on that session; NaN if no leg is finite) — the same blend the repo's `opine_v2` uses over its legs, and the same `rank_blend` the grading script uses elsewhere.

**Stances / conviction (pre-registered — the #30 lesson):** the SAME `opinion()` machinery as every other analyst: percentile rank of the score → stances (top 30% bullish, bottom 30% bearish, persisted 3 sessions) → `conviction_from_ranks` (sharpness 2). No new conviction mapping is invented; the forward-value analyst's conviction enters the summed conviction exactly as the current value analyst's does.

**Peer groups (pre-registered, fixed in advance):**
- neocloud (7): IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ
- semis (12): NVDA, AMD, AVGO, MU, WDC, STX, SNDK, TSM, ASML, LRCX, AMAT, KLAC
- software/AI (13): MSFT, GOOGL, META, AAPL, ORCL, PLTR, SNPS, CDNS, ARM, ANET, CLS, CRDO, COHR
- energy (6): XOM, CVX, COP, EOG, SLB, XLE
- defensives (9): JNJ, UNH, LLY, PG, KO, WMT, COST, HD, SCHD
- industrials / financials / utilities (6): JPM, GE, CAT, NEE, LIN, ETN
- no group (3): QQQ, SPY, VIXY — no forward-value score (ETFs/index, as the current value analyst gives no score to names with no side).

**Eligibility (pre-registered deviation from the repo, stated):** a name gets a forward-value score iff it has a peer group AND at least one leg finite. The repo's v2 restricts eligibility to names with a side (AI/software, 33 names); this test extends it to the grouped names (53 names) because the task's peer groups cover the remaining names. The coverage (finite-score share) is reported against the current value analyst's 45.8% so the change is visible.

**Variants:** F0 = flat H3 no-sentiment control (must reproduce +270.3% true window, Sharpe 1.60, maxDD -21.1%, and the H2 trade list exactly). F1 = forward-value H3 (same 80/20, same resets, same costs): the grade panel with the forward-value analyst replacing the value analyst (weight 1; H2 equal weights — fundamental 1, technical 1, forward-value 1, rotation 0.5; veto on, any bearish core analyst including forward-value caps the grade at B). Sentiment stays ABSENT, as in the replication — this test is about the value analyst only; combining sentiment + forward-value would be a separate test.

**Validation bar, in order:**
1. **IREN CHECK (primary signal question):** does F1 grade IREN A at any reset (especially Jan 2026)? Report the full IREN grade sequence under F0 vs F1.
2. **CRWV CHECK:** does the CRWV per-name signal sequence improve under F1 (fewer losing Buys, better outcomes)? Report the CRWV sequence under F0 vs F1 with the same per-trade math as #29.
3. **GATE:** does F1 pass the standard decision gate (beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, maxDD no worse than SPY by > 5pp, Sharpe at least as good as SPY; pass on test AND overall) AND survive without-top-trade sensitivity AND beat flat H3 on overall return (or improve maxDD by at least 2pp without losing return)? Only then is it a candidate.
4. **ROBUSTNESS (only if F1 passes):** nearby stance fractions (0.25 / 0.35 instead of 0.30) — does the verdict survive?

**Method:** window 2022-10-03–2026-11-06, 56-name universe (54 tradeable), $10,000, 7.5 bps/side, 20-session resets anchored 2022-10-03, 80% SPY / 20% sleeve. Walk-forward tune/test as before. CORRECTED evaluation (`norm_curve` from test #29 — do NOT use the old `evaluate()`); report both corrected and as-published figures for comparability.

**Scope:** backtest only. Do NOT touch the dashboard, the paper trade, `grades.json`, `grade_markers.json`, or `grade_actions_history.json` — those are the LIVE no-sentiment grades. The paper trade starts Mon Nov 9 on no-sentiment grades and is NOT changed by this test; if F1 wins, adopting it is a separate decision by Ani (adoption would change the grade basis of the paper trade and may require restarting it).

## 1. Verdict

**FAIL — not a candidate. Do NOT adopt F1. The paper trade stays on flat H3.**

| Variant | Overall | Sharpe | MaxDD | Gates | Tune | Test | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| F0 flat H3 (control) | +270.3% | 1.60 | −21.1% | 2/3 | +112.9% | +73.3% | Control — reproduced exactly |
| F1 forward-value H3 | +208.6% | 1.39 | −21.1% | 2/3 | +81.8% | +69.0% | **FAIL — worse than flat H3 by 61.7pp** |

F1 fails three ways at once: (1) it fails the gate on test consistency only — Jan–Oct 2025 +19.6% vs QQQ +21.4%, misses by 1.8pp (the overall gate passes; the test gate needs both test sub-slices, and only G3 passes); (2) it is worse than flat H3 on overall return by 61.7pp, so it fails the improvement bar outright; (3) it fails without-top-trade sensitivity (+147.3%). The IREN check also FAILS (0 A resets under F1) and CRWV gets WORSE (5 losing signals vs 3). Nothing here earns adoption.

One run note, stated honestly: the first script run crashed at the sensitivity print (`KeyError: 'net'` — the #29 `largest_trade` helper returns its return under the key `"ret"`, not `"net"`). The print was fixed to `['ret']` and the script re-ran; the re-run reproduced the first run's numbers exactly (F1 +208.6%, same trade list), and a third exec re-run reproduced the gate detail identically. No result below depends on the crashed run.

## 2. Results in detail

**F0 control — reproduced exactly.** Overall +270.3%, Sharpe 1.60, maxDD −21.1%, tune +112.9%, test +73.3%, gates 2/3, PASS. As-published window +185.9%. Trade list matches `trades_grading_H2.csv` exactly (6 closed trades), open MU. This validates the engine and the panel reuse.

**F1 (forward-value H3).** Overall +208.6% (−61.7pp vs flat H3), Sharpe 1.39, maxDD −21.1% (identical to F0), tune +81.8% (much worse than F0's +112.9%), test +69.0% (worse than F0's +73.3%), gates 2/3 — misses G1 only (+38.2% vs QQQ +51.1%); G2 +59.2%, G3 +40.6%. As-published window: +149.3%. 13 closed trades (vs 6), 4 losers. Open: MU (entered 2025-12-10, +161.9% unrealised). The shortfall is broad — tune and test both worse — not a single-trade artefact.

**Gate detail.** Overall gate PASSES (beats both overall, 2/3 sub-periods, drawdown and Sharpe ok). Test gate FAILS: test_subs_beaten = 1 of 2 — Jan–Oct 2025 +19.6% vs QQQ +21.4% (misses by 1.8pp); G3 +40.6% passes. F0's Jan–Oct 2025 was +21.85% — it beats QQQ by 0.45pp, so F0 passes where F1 fails by a small margin. (The same Jan–Oct 2025 bar sank V2/V3/V4 in test #28.)

**Sleeve trades.**

| | F0 | F1 |
|---|---|---|
| Closed | KLAC +13.7%, AVGO +33.4%, ANET +39.3%, NVDA +120.1%, META +1.4%, KLAC +31.9% (6 trades, 100% wins) | ANET +8.8%, CAT −17.0%, AVGO +33.4%, ANET +39.3%, META +26.5%, AVGO +0.7%, META −3.2%, WDC +7.9%, NVDA −4.1%, META +13.8%, KLAC +9.5%, WDC +50.1%, SNDK −14.3% (13 trades, 4 losses) |
| Open | MU (+269.3%, entered 2025-10-14) | MU (+161.9%, entered 2025-12-10) |

**Mechanism — three ways F1 loses the 61.7pp.** (1) **MU two months late.** At the Oct 14, 2025 reset F1 picks WDC (+50.1% in 20 days) instead of MU — then SNDK at Nov 11, which it sells Dec 10 at −14.3% (the whipsaw F0 never took), and only then enters MU at Dec 10. Same pattern as the VIX gate in #28: a rule that delays the MU entry costs more than anything it saves. (2) **Churn.** 13 closed trades vs 6; the extra trades include CAT −17.0% (Jan–Apr 2023), NVDA −4.1% (held Jul 2024–Mar 2025 while F0's NVDA made +120.1%), and META −3.2%. F0's 6 trades were all wins; F1's win rate is 9/13. (3) **Tune-period drag.** F1's tune is +81.8% vs F0's +112.9% — the forward-value analyst changes picks from the very first reset (Oct 3, 2022: ANET instead of KLAC) and the changes mostly lose.

**Calibration — do F1 grades still rank returns?** 20-session forward excess vs SPY, by grade at resets: A n=227 mean +3.05%, median +2.05%, win 58%; B n=678 +1.64%, median +0.18%, win 51%; C n=1,732 +2.74%, median +0.79%, win 53%; A+ n=0. Grades still rank (A > C > B), but the A mean is LOWER than F0's (+3.60%, n=247, median +1.95%, win 58%) while the A median is slightly higher — the forward-value analyst dilutes the A bucket's big winners rather than sharpening it. A rate 8.8% vs F0's 9.0% — the system is no more selective.

**Coverage.** Forward-value score finite on 72.3% of name-sessions vs the current value analyst's 45.8% — the broader peer-group eligibility works as designed (legs: EV/Sales 72.3%, P/S-to-growth 71.0%, P/E 63.5% finite). Debt panel finite 75.5% (no debt series: QQQ, TSM, CRDO, SCHD, XLE, ARM — the first three of those are ETFs/index; TSM/CRDO/ARM simply lack a usable debt concept in the cached facts); cash finite 86.7% (missing only the ETFs QQQ, SCHD, XLE). Stance shares: bull 21.9% / neutral 56.2% / bear 21.9% — near-symmetric, as the rank-based rule intends. The extra coverage did not help: more names with a value view meant more value-driven picks, and those picks mostly lost.

**Pick comparison.** The top-conviction A name differs between F1 and F0 at 24 of 52 resets — nearly half. The forward-value analyst is not a small perturbation of the value analyst; it re-orders the A set at almost every other reset.

## 3. IREN check

**FAIL.** F1 grades IREN A at ZERO resets — the same as F0. The forward-value analyst does not restore IREN at all. (Full 52-reset sequence in `forward_value_results.json`, `iren_check.sequence`.)

| Reset | F0 grade | F1 grade | Votes F0 → F1 | Stances F / T / V0 / FV / R |
|---|---|---|---|---|
| 2025-04-23 | B | B | 1.0 → 1.0 | 0 / 1 / 0 / 0 / 0 |
| 2025-09-16 | B | B | 1.0 → 1.0 | 0 / 1 / 0 / 0 / 0 |
| 2025-10-14 | B | B | 1.0 → 1.0 | 0 / 1 / 0 / 0 / 0 |
| 2025-11-11 | C | B | 0.0 → 1.0 | 0 / 1 / −1 / 0 / 0 |
| 2025-12-10 | C | C | −1.0 → 0.0 | 0 / 0 / −1 / 0 / 0 |
| **2026-01-09** | **C** | **C** | **−1.0 → 0.0** | **0 / 0 / −1 / 0 / 0** |
| 2026-02-09 | C | C | −1.0 → 0.0 | 0 / 0 / −1 / 0 / 0 |

What the forward-value analyst actually does for IREN: it removes the old value analyst's bearish vote (V0 = −1 at Nov 2025–Feb 2026) — FV is neutral there, so votes rise by +1.0 (from −1.0 to 0.0 at Jan 9). But that only lifts IREN from C to… still C. At Jan 9 no analyst is bullish (fundamental 0, technical 0, forward-value 0, rotation 0) — votes 0.0, below the 0.5 needed for B, let alone the 2.0 needed for A. The forward-value analyst IS bullish for IREN at four 2026 resets (Mar 10, Apr 8, May 6, Jul 6 — FV = +1), but at those resets the fundamental and/or technical analysts are bearish (e.g. Apr 8: F = −1, T = −1, FV = +1, votes −1.0; Jul 6: F = −1, T = −1, FV = +1, votes −1.0), so the grade stays C. The mechanism is visible and simple: **by January 2026 IREN's price had already run to ~$60, so a value-based signal — even growth-adjusted — does not call it cheap vs its neocloud peers.** The repo's A/A+ came from a bullish release (sentiment) plus a bullish tape, not from value. No value analyst, however forward-looking, can reproduce grades that were driven by release tone and price momentum.

## 4. CRWV check

**F1 makes CRWV worse, not better — it adds losing signals.** The three 2026 signals are unchanged; two new 2025 signals both lose.

| Buy signal | F0 | F1 |
|---|---|---|
| 2025-09-16 $118.75 → 2025-11-11 $88.39 | — (no signal) | A, −25.6% |
| 2025-10-14 $134.06 → 2025-11-11 $88.39 | — (no signal) | A, −34.1% |
| 2026-05-06 $137.98 → 2026-07-06 $86.46 | A, −37.3% | A, −37.3% (unchanged) |
| 2026-06-04 $108.03 → 2026-07-06 $86.46 | A, −20.0% | A, −20.0% (unchanged) |
| 2026-09-29 $85.93 → 2026-10-27 $59.57 | A, −30.7% | A, −30.7% (unchanged) |

- Per-name position trades: F0 has 2 (May 6 → Jul 6 −37.4%; Sep 29 → Oct 27 −30.8%); F1 has 3 (adds Sep 16 → Nov 11 −25.7%). The sleeve never held CRWV in either variant, so none of this touches the sleeve P&L — but on the chart, which is what Ani was looking at, CRWV goes from 3 losing Buy arrows to 5.
- Mechanism: CRWV's price fell from ~$183 (Jun 2025) to ~$119 (Sep 2025) while its trailing revenue kept growing — so the growth-adjusted multiple (P/S-to-growth and EV/Sales vs neocloud peers) looked increasingly cheap, the forward-value analyst voted bullish, and the grade went A. The price then kept falling to $88. **Value on a falling name keeps getting cheaper: cheapness is not a floor.** The same failure mode as the sentiment proxy in #29 (which added three losing 2025 CRWV signals) — a different analyst, the same trap: an input that fires while the price is collapsing will manufacture Buy arrows on the way down.

## 5. Without-top-trade sensitivity

- **F1 without MU** (entered 2025-12-10, +161.9% unrealised): +147.3%, PASS=False. Fails.
- **F0 without MU** (entered 2025-10-14, +269.3% unrealised): +178.0%, PASS=False. Fails (the known single-trade dependence of flat H3).
- F1 is single-trade dependent too — and its top trade is smaller (+161.9% vs +269.3%), which is part of why its total is lower. Removing the top trade costs F1 61.3pp and F0 92.3pp; both fail without it.

## 6. Robustness

SKIPPED, by the pre-registered rule: robustness (stance fractions 0.25 / 0.35) runs only if F1 passes the gate, the sensitivity check and the improvement bar. F1 passes none of the three, so there is nothing to robustify. (A variant that fails by 61.7pp does not become interesting at a nearby threshold.)

## 7. What this means for the live system

- **Do NOT adopt F1. The paper trade stays on flat H3 (no-sentiment, current value analyst) as defined.** The dashboard, `grades.json`, `grade_markers.json`, and `grade_actions_history.json` are untouched — this test wrote only its own report, script, results JSON and trade logs. The paper trade starts Mon Nov 9 on no-sentiment grades and is NOT changed by this test.
- **The IREN/CRWV signal problem is NOT fixed by value — forward-looking or otherwise.** IREN's January 2026 A/A+ grades came from a bullish release (sentiment) plus a bullish tape; by the time the price had run, no value measure calls it cheap, and the forward-value analyst's four bullish votes in 2026 are all cancelled by bearish fundamental/technical votes. CRWV's problem is the opposite: the growth-adjusted multiple calls it cheap precisely while it is collapsing, adding losing Buy arrows. Value — trailing or growth-adjusted — is the wrong tool for these two names' signal problem.
- **The value analyst as installed (P/S vs side) stays.** Replacing it with the repo's v2-style growth-adjusted value makes the system worse on this universe: more churn (13 trades vs 6), four losing trades vs none, MU caught two months late, the SNDK whipsaw taken, and a 61.7pp worse total. The broader peer-group eligibility (72.3% coverage vs 45.8%) is real engineering that works as built — it just does not buy return.
- **What would actually fix IREN:** the repo's tone layer (the DeepSeek reader over earnings releases) — not sourceable point-in-time here — or the repo's own grade record from Ani's machine (the desk data store, not reachable from here). Neither is accessible from this workspace. Test #29 showed a price-reaction proxy is the wrong substitute for tone; this test shows growth-adjusted value is the wrong substitute too.
- **Sourcing, for the record:** analyst forward PE and uniform company guidance cannot be reconstructed point-in-time for this window from free sources (verified: yfinance current-only; IREN guides ARR, CRWV guides on the call). Any future attempt at a genuine forward-value signal needs a guidance/estimates dataset first — that is a data project, not a modelling tweak.
- **Decisions for Ani (no action without her go-ahead):** (1) leave the live system as-is (flat H3) — the paper trade continues unchanged; (2) the IREN chart showing no Buy signals and CRWV's losing arrows remain known discrepancies of the no-sentiment replication, flagged as such — the replication's record is not the repo's record.
