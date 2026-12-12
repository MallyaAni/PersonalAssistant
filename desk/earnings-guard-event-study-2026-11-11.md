# Test #51 — Earnings-Guard Event Study (2026-11-11)

**Question (Ani's challenge):** the catalyst guard blocks entries around a name's own earnings — before the print, on print day, and the day after. CRWV printed after the close on Tue 2026-11-10 and rose ~+15% on the next session while the system kept her out ("why block earnings day? makes no sense"). For own-name earnings in the live book, how do entries actually perform on each side of the print?

## Verdict (against the pre-registered bars)

- **Day-after block: WRONGLY BLOCKING — bar MET.** Informed entries at +1 session after the print (close of the second session after the print, k = +1) show **mean +5-session return +1.26% and median +0.85%, n = 782** — positive mean AND positive median with n ≥ 40, as the bar requires.
- **Pre-print block: NOT justified by the return bar — bar NOT met.** Blind entries at the last pre-print close (k = −1) show **mean +5 of +1.51%** (not negative) and a **left-tail share of 12.0%** (below the 25% bar). On returns alone, blind entries were not losers in this window — but they carried ~2.5× the left tail of ordinary entries (see context below).
- **Overall: the day-after leg of the earnings guard is the part the evidence condemns; the pre-print leg survives on risk shape, not on returns.** A verdict only proposes — **no live rule changed.** The narrowing this evidence supports, if Ani adopts it: drop the day-after block on own-name earnings; keep or drop the pre-print block as a risk decision, knowing it is not a return decision on this evidence.

## Sample and dating rule

- **Events: 798** own-name earnings events across 51 of the 54 live names (QQQ, SCHD, XLE are ETFs with no EDGAR earnings releases — zero events by construction).
- **Dating rule:** the EDGAR reaction date stored in `tone_layer_deepseek/<TICKER>.json` (repo rule: 8-K item 2.02 / qualifying 6-K acceptance date in America/New_York, +1 calendar day if accepted at/after 16:00 ET). **Reaction session S0** = first panel session on/after the reaction date — the first session that can trade on the print. Event kept iff S0 ∈ [2022-10-03, 2026-11-06]; deduped per (ticker, S0) — 2 duplicates dropped (STX filed two releases with the same reaction date, twice).
- **Cross-check:** 775 of 798 EDGAR events (97.1%) match a yfinance announcement date at the reaction date or one calendar day before it (the after-close convention). The 23 disagreements concentrate in irregular reporters (WULF update releases, IREN's non-US reporting cycle).
- **Coverage gaps, disclosed:** XOM contributes only **2 events** — its SEC CIK changed in 2025 and the EDGAR layer covers it partially (15 yfinance dates unmatched; known since #41). CLS is undercounted the other way (9 yfinance dates the EDGAR layer lacks — its pre-8-K-era 6-K releases are outside the repo's 6-K admission rule). WULF contributes 22 events — the harvest admits every item-2.02 release, including update releases a week apart in late 2022, not just quarterly prints. These gaps thin specific names; they do not move the pooled cells (n ≈ 780 per cell).
- **Fidelity gate: PASS.** The daily C5-V3 grade panel used for conditioning reproduces `grades_completed_history_deepseek.json` exactly at all 52 resets (54/54 per reset), as in #48.
- **Prices:** the grading system's own adjusted-close panels; forward returns at +1/+5/+20 sessions from each entry close, price-only, no costs (standing convention). An observation drops out of a horizon's stats if the horizon runs past the panel (hence n₅ < n₁ in late-window cells).

## The reaction itself (entry at k = −1, +1 horizon = the print's move)

| Reaction session return | value |
|---|---|
| n | 798 |
| mean | +0.67% |
| median | −0.02% |
| % positive | 49.4% |
| % worse than −10% on the day | 8.0% |

The median print is a coin flip; the mean is carried by the right tail. Roughly 1 print in 12 gaps down more than 10% on the reaction day alone.

## Blind side — entries before the print is tradeable

(k = −1: last close before the print was public — for after-close reporters this is the print-day close. k = −2: one session earlier.)

| entry | n₅ | mean +1 | mean +5 | median +5 | hit +5 | tail +5 | mean +20 |
|---|---|---|---|---|---|---|---|
| k = −2 | 789 | +0.20% | +1.33% | +0.05% | 50.3% | 11.0% | +4.91% |
| k = −1 | 786 | +0.67% | +1.51% | +0.54% | 52.4% | 12.0% | +4.76% |

By grade on the entry date (k = −1): A/A+ (n=104) mean +5 **+2.19%**, median +1.88%, tail 13.5% · B (n=195) +1.16% / +0.44% / 12.8% · C (n=487) +1.51% / +0.11% / 11.3%.

## Informed side — entries after the print is public

(k = 0: close of the first session after the print. k = +1: the close the guard's day-after block still forbids — the bar's cell.)

| entry | n₅ | mean +1 | mean +5 | median +5 | hit +5 | tail +5 | mean +20 |
|---|---|---|---|---|---|---|---|
| k = 0 | 785 | +0.12% | +0.90% | +0.48% | 54.5% | 5.1% | +4.20% |
| **k = +1** | **782** | **+0.20%** | **+1.26%** | **+0.85%** | **58.6%** | **4.7%** | **+4.05%** |
| k = +2 | 776 | +0.03% | +1.13% | +0.91% | 58.5% | 4.6% | +4.26% |
| k = +3 | 775 | +0.46% | +1.31% | +0.97% | 58.7% | 4.1% | +4.47% |
| k = +4 | 772 | +0.10% | +0.90% | +0.83% | 58.2% | 4.1% | +4.00% |

By grade at k = +1: A/A+ (n=102) mean +5 **+0.82%**, median +0.41%, tail 9.8% · B (n=191) +0.44% / +1.16% / 3.1% · C (n=489) +1.67% / +0.84% / 4.3%. The day-after edge is broad, not an A-band effect — C-band names do best, which is mostly post-print drift in beaten-down names, not grade information.

By reaction sign at k = +1: after an **up** reaction (n=389) mean +5 +1.05%, median +0.90% · after a **down** reaction (n=393) mean +5 **+1.47%**, median +0.67%. Buying the day after a down print did at least as well as after an up print at every informed offset — there is no "the reaction told you the direction" effect to harvest by waiting, and no penalty for entering after a red print.

## Matched control — same names, same grades, no print within ±10 sessions

| band | n₅ | mean +5 | median +5 | hit +5 | tail +5 | mean +20 |
|---|---|---|---|---|---|---|
| A/A+ | 4,618 | +1.16% | +0.72% | 56.6% | 5.3% | +5.61% |
| B | 8,636 | +0.83% | +0.68% | 57.2% | 3.3% | +3.77% |
| C | 23,460 | +0.89% | +0.52% | 55.3% | 5.2% | +3.74% |
| all | 36,714 | +0.91% | +0.58% | 55.9% | 4.8% | +3.99% |

## Reading the bars against the control (context — the bars were not defined on it)

- The day-after cell beats the generic control only modestly (+1.26% vs +0.91% mean; +0.85% vs +0.58% median). The bar required positivity, not control-beating, and it is met — but most of the +1.26% is ordinary equity drift in a window where SPY returned +111%. What the block demonstrably does NOT do is protect against bad entries: informed entries' tail (4.7%) is identical to ordinary entries' (4.8%). By the time the day-after block binds, the binary event is over and the entry looks statistically like any other day.
- The blind side is the mirror image: mean +5 modestly ABOVE control (+1.51% vs +0.91%) — in aggregate the print gamble paid in this window — but the median is at control level (+0.54% vs +0.58%) and the left tail is 12.0% vs 4.8%. The pre-print block is a tail-insurance policy that cost a little mean return in a bull window; whether that trade is worth it is a risk-preference call, and the registered return bar (negative mean or ≥25% tail) is not met.
- What this study does not measure: portfolio-level effect on any sleeve (test #37 already showed the guard rarely binds the 20-session reset engine at all; the bite is at the daily notes/alert layer, which is exactly the layer this event study measures). Nor does it revisit the guard's other legs (FOMC, elections/policy) — own-name earnings only, as registered.

## Proposal (Ani decides; nothing live changed)

1. **Remove the day-after (+1) block on own-name earnings** — it blocks entries that are statistically indistinguishable from ordinary entries and positive on both mean and median at n = 782.
2. **Keep the pre-print block only as an explicit risk choice**, repriced honestly: it is tail insurance (~12% of blind entries are down >10% within 5 sessions vs ~5% normally; 8% of prints gap down >10% on day one), not a return rule.

## Reproducibility

- Script: `earnings-guard-event-study-2026-11-11.py`; run log: `earnings_guard_event_study_run.log`; results: `earnings_guard_event_study_results.json`; per-observation data: `earnings_guard_events.csv` (5,555 event-entry rows; the control's 36,801 entries are summarised in the results JSON).
- Pre-registration: experiment register, #51 section (written before the run; verdict bars applied exactly as registered).
- CRWV's Nov 10, 2026 print is not in the sample (its reaction session, 2026-11-11, is outside the window) and is nowhere reported separately — it motivated the question; it is not evidence in the answer.
