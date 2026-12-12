# Multi-Name Sleeve Test — Diversification vs H3's Single-Trade Dependence (2026-11-08)

**Verdict: NO multi-name variant qualifies. Stay with flat H3 (80/20, single-position sleeve) in the paper trade. Diversification as tested does NOT fix the dependence — it cuts it, but it cuts the return more.**

- D0 (baseline H3, single position) reproduces exactly: **+185.9% overall, Sharpe 1.57, maxDD −21.1% — PASS**.
- D1 (up to 3 names, equal): +139.2% — **FAIL** overall (misses QQQ by 6.4pp) and test consistency (misses by 0.2pp).
- D2 (up to 5 names, equal): +122.7% — **FAIL** overall (misses QQQ by 22.9pp).
- D3 (up to 3 names, conviction-weighted): +142.4% — **FAIL** overall (misses QQQ by 3.2pp).
- MU's share of total return falls from 38.4% (D0) to 15.8% / 10.3% / 15.9% — diversification DID reduce single-trade dependence by more than half. But the without-MU totals (+117.2% / +110.0% / +119.8%) still fail vs QQQ (+145.6%). Dependence was a symptom, not the disease.

Paper only. No trades placed. Report + script:
`~/workspace/goals/daily-end-of-day-stock-analysis/files/multi-name-sleeve-test-2026-11-08.md`
`~/workspace/goals/daily-end-of-day-stock-analysis/files/multi-name-sleeve-test-2026-11-08.py`
Results JSON: `multi_name_sleeve_results.json`. Trade logs: `trades_multi_D0.csv` … `trades_multi_D3.csv`. Run log: `multi-name-sleeve-run.log`.

## Question

Ani asked why SNDK — graded A at the Oct 27 reset (conviction 2.11) — has no Buy on the dashboard: because the H3 sleeve holds ONE name at a time and MU (A, 2.275) occupies it. SNDK was never bought in the 4-year backtest for the same reason. This test asks whether holding several A-graded names at once fixes H3's single-trade dependence (MU +269% carries the pass). It tests DIVERSIFICATION, not sizing — the sizing-rules and ML-sizing tests already closed with no sizing rule and no ML variant beating flat H3.

**Evidence rule (Ani, 2026-11-08):** trust ONLY the repo's grading logic. Nothing else the repo says is used as evidence.

## Method (pre-registered, fixed before running)

- **Selection fixed for all variants:** H2 grade system — entry at A/A+ only, exit anything below A at resets, reset every 20 sessions on the backtest anchor grid (2022-10-03), park SPY when flat. No-sentiment replication (A+ never fires). 56-name universe (54 tradeable), yfinance prices, EDGAR facts, window 2022-10-03–2026-11-06, $10k, 7.5 bps/side. Panels and evaluation reused verbatim by importing the sizing-rules script as a module.
- **Variants (all full portfolios: 80% SPY + 20% sleeve):**
  - D0: Baseline H3 — single position, flat sizing. Reproduce exactly.
  - D1: up to 3 names, EQUAL weight (each 1/3 of sleeve = 6.67% of account).
  - D2: up to 5 names, EQUAL weight (each 1/5 of sleeve = 4% of account).
  - D3: up to 3 names, CONVICTION-weighted (weight ∝ conviction at entry/reset, no cap beyond the sleeve total).
- **Reset rules (identical for D1–D3):** hold any sleeve name still grading A; SELL any sleeve name grading below A (full exit of that name); fill empty slots with the highest-conviction A names not already held, until slots are full or no A names remain; a held A name that falls out of the top-N by conviction is HELD anyway (no rotation between A names — only below-A triggers a sale); rebalance to target weights at each reset; costs 7.5 bps/side on every sleeve trade that changes share counts; park unfilled sleeve cash in SPY; if no name grades A, the whole sleeve parks in SPY.
- **Weight definition (stated explicitly):** target weights sum to k/N of the sleeve, where k is the number of names actually held after fills and N the slot cap — empty slots park in SPY, for D1, D2 AND D3 (the task's "park unfilled sleeve cash in SPY" applies to all three). Within the held names D1/D2 split the k/N equally (1/N each); D3 splits it in proportion to conviction (w_i = (k/N) × max(conv_i, 0.05) / Σ max(conv, 0.05) over held names). "No cap beyond the sleeve total" in D3 means one name may take more than 1/N of the sleeve when its conviction dominates; the sleeve total itself is the only cap.
- **Cost convention (mirrors run_sleeve):** targets are source-dollar allocations; a buy funded from cash yields shares worth (1−cost) of the cash used, a buy funded from a park sale yields (1−cost)² (park-sale leg + buy leg). Sells realise (1−cost) of the dollars sold. Parking leftover cash pays (1−cost). Trade nets reported are price-based (out/in)×(1−cost)² − 1, same as prior tests; portfolio totals come from the value series.
- **Walk-forward:** tune 2022-10-03–2024-12-31, test 2025-01-02–2026-11-06 unseen. A variant passes only if it passes the gate on the test period AND overall. Sub-periods G1/G2/G3 as in prior tests.
- **Gate (same as before):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY. Test-period benchmarks computed separately.
- **Verdict rule (fixed in advance):** a multi-name variant becomes the candidate to replace flat H3 in the paper trade ONLY if it passes the gate AND survives single-trade sensitivity (pass intact without its largest trade). Beating flat H3 on return alone is not enough, and passing the gate while still single-trade dependent is not an improvement. If none qualifies: stay with flat H3.
- **Single-trade sensitivity (re-run method):** the simulation is re-run with the largest trade excluded — the ticker is barred from fills over the trade's [entry, exit) window and one slot stays blocked (parked in SPY) for that window; everything else runs identically. For D0 this must reproduce H3's known without-MU figure (+114.6%, FAIL); that agreement validates the method.

## Benchmarks

| Period | SPY total | SPY Sharpe | SPY maxDD | QQQ total | QQQ Sharpe | QQQ maxDD |
|---|---|---|---|---|---|---|
| Overall 2022-10-03–2026-11-06 | +111.2% | 1.24 | −18.8% | +145.6% | 1.14 | −22.8% |
| Tune 2022-10-03–2024-12-31 | +65.1% | — | — | +89.8% | — | — |
| Test 2025-01-02–2026-11-06 | +28.2% | 0.88 | −18.8% | +29.7% | 0.73 | −22.8% |
| G1 2022-10-03–2023-12-29 | +32.2% | — | — | +51.1% | — | — |
| G2 2024-01-02–2025-10-24 | +46.4% | — | — | +54.8% | — | — |
| G3 2025-10-27–2026-11-06 | +8.5% | — | — | +5.0% | — | — |
| Test sub Jan–Oct 2025 | +16.9% | — | — | +21.4% | — | — |

## Results

### Headline table (full portfolio: 80% SPY + sleeve)

| Variant | Overall | Sharpe | maxDD | Calmar | Tune | Test | Gates | Test subs | Trades | Win | Avg win / loss | Avg hold | Avg names | Avg inv frac | Friction | maxDD on $523k | PASS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **D0 Baseline H3 (flat)** | **+185.9%** | 1.57 | −21.1% | 1.75 | +64.3% | +73.3% | 2/3 | 2/2 | 6 | 100% | +39.9% / — | 126.7 d | 1.00 | 1.00 | 0.43pp | $110,452 | **PASS** |
| D1 Up to 3, equal | +139.2% | 1.42 | −21.9% | 1.36 | +46.5% | +62.5% | 2/3 | 1/2 | 36 | 69% | +27.9% / −9.0% | 67.8 d | 2.90 | 0.97 | 0.90pp | $114,435 | **FAIL** |
| D2 Up to 5, equal | +122.7% | 1.42 | −20.4% | 1.33 | +38.9% | +59.8% | 2/3 | 2/2 | 68 | 62% | +25.0% / −8.0% | 55.0 d | 4.22 | 0.85 | 1.03pp | $106,722 | **FAIL** |
| D3 Up to 3, conviction | +142.4% | 1.43 | −22.0% | 1.38 | +44.8% | +66.6% | 2/3 | 2/2 | 36 | 69% | +27.9% / −9.0% | 67.8 d | 2.90 | 0.97 | 1.01pp | $114,821 | **FAIL** |

Final value on $523k: D0 $1,495,014; D3 $1,267,801; D1 $1,251,120; D2 $1,164,470.

### Where each gate leg fails

- **D1 — FAIL.** Overall +139.2% misses QQQ (+145.6%) by 6.4pp, and the test gate fails on consistency: Jan–Oct 2025 +21.2% vs QQQ +21.4% (miss 0.2pp). G1 is the failed sub-period (+10.1% vs QQQ +51.1%); G2 (+63.5% vs +54.8%) and G3 (+32.8% vs +5.0%) are beaten. Drawdown (−21.9% vs the −23.8% limit) and Sharpe (1.42 vs 1.24) pass.
- **D2 — FAIL.** Passes the test gate (both test subs beaten: Jan–Oct 2025 +22.9%, G3 +28.6%) but overall +122.7% misses QQQ by 22.9pp. G1 +9.4% is the failed sub-period. Drawdown (−20.4%) and Sharpe (1.42) pass.
- **D3 — FAIL.** Passes the test gate (Jan–Oct 2025 +22.6%, G3 +34.6%) but overall +142.4% misses QQQ by 3.2pp — the closest of the three, and still short. G1 +9.6% is the failed sub-period. Drawdown (−22.0%) and Sharpe (1.43) pass.

Every variant fails on total return, not on drawdown or Sharpe. G1 (2022–2023) is the failed sub-period for all four, D0 included.

### Single-trade sensitivity — diversification cut the dependence, not the failure

Largest trade for every variant: **MU, entered 2025-10-14 at $186.85, +269.3% unrealised, still open.**

| Variant | Overall | Without MU | MU's share of total | Without-MU test | Pass survives? |
|---|---:|---:|---:|---:|---|
| D0 Baseline H3 | +185.9% | +114.6% | **38.4%** | +30.1% | **No — FAIL** |
| D1 Up to 3, equal | +139.2% | +117.2% | **15.8%** | +47.6% | **No — FAIL** |
| D2 Up to 5, equal | +122.7% | +110.0% | **10.3%** | +50.7% | **No — FAIL** |
| D3 Up to 3, conviction | +142.4% | +119.8% | **15.9%** | +51.1% | **No — FAIL** |

Diversification did what it was supposed to do to the dependence: MU's share of the total falls from 38.4% to 15.8% / 10.3% / 15.9% — more than halved. But the without-MU totals (+117.2% / +110.0% / +119.8%) still fail vs QQQ (+145.6%), and D2 without MU even misses SPY (+111.2%). Two nuances worth stating plainly: (a) D1 and D3 without MU (+117.2%, +119.8%) actually beat D0 without MU (+114.6%) — the diversified sleeve is better when the star trade is removed; (b) that is still not good enough, because the bar is QQQ, not D0-without-MU. The dependence was a symptom, not the disease: the system's return comes from a few huge winners, and spreading across more A names spreads across more ordinary ones.

### Why diversification lowered the return

1. **The grade system's edge is concentrated in the TOP-conviction A name, not in A names generally.** D0 holds only the top-1 A name and goes 6 for 6 (100% win, avg win +39.9%, avg hold 127 days). D1/D3 hold the top-3 and go 36 trades at 69% win, avg win +27.9% / avg loss −9.0%, avg hold 68 days. The 2nd and 3rd A names add losers the top-1 never touched (WDC −20.1%, ANET −19.1%, COHR −18.6%). D2 (top-5) is worse still: 68 trades, 62% win. The pattern is monotonic in diversification: more names → lower return. D3 beats D1 (+142.4% vs +139.2%) on the identical trade list, because conviction-weighting tilts back toward the top name — consistent with conviction mattering *within* A, not just the A/B/C letter.
2. **The winners are diluted, not just the losers.** MU at 1/3 of the sleeve (D1/D3) or 1/5 (D2) instead of the full sleeve (D0) is the dominant effect: the same +269.3% trade contributes roughly a third / a fifth as much. The open SNDK (+121.3%, § below) is likewise held at 1/3 or 1/5.
3. **Drawdown barely moved** (−21.9% / −20.4% / −22.0% vs −21.1%) — diversification did not insure the drawdown, because the drawdown is a market-wide event (all names fall together), the same lesson as the sizing test. Every variant passes the drawdown leg; the gate is lost on total return.
4. **Friction rose** (0.90–1.03pp vs 0.43pp, from 36–68 trades instead of 6) but does not explain the gap: D1 frictionless would be ≈ +140.1%, still failing.

### SNDK — finally bought, and the first trade lost

SNDK gets bought in all three multi-name variants (it never got bought in D0/H2):

| Entry | Price | Conviction | Weight (D1 / D2 / D3) | Outcome |
|---|---:|---:|---|---|
| 2025-11-11 | $271.58 | 2.79 (highest-conviction A that reset) | 1/3 / 1/5 / 0.41 of sleeve | Exited 2025-12-10 at $232.86, **−14.4% in 20 days** |
| 2026-01-09 | $377.41 | 2.31 | 1/3 / 1/5 / 0.41 of sleeve | Still open at window end, **+121.3% unrealised** |

So the answer to Ani's question is two-sided. Yes, the multi-name sleeve finally buys SNDK — and its first trade lost 14.4% in 20 days. The single-position system "missing" SNDK in November 2025 was, in hindsight, lucky; the January 2026 entry is the one that pays. The system cannot know in advance which SNDK entry is which — that is the point of the test, and the test says holding SNDK alongside MU still leaves you worse off overall than holding MU alone.

One related note: the dashboard grades view now shows Buy for any A name regardless of sleeve occupancy (Ani's correction, 2026-11-08) — so SNDK shows Buy there while the paper trade holds only MU. This test is the evidence for keeping those two things separate: the per-name Buy is a signal; the system's position is the single highest-conviction name. Buying every A name is a different system, and it tested worse.

### Open positions at window end

- D0: MU +269.3% (entered 2025-10-14 @ $186.85, full sleeve).
- D1/D3: MU +269.3%, SNDK +121.3% (entered 2026-01-09 @ $377.41), EOG +1.7% (entered 2026-08-03 @ $144.71).
- D2: the same three, plus COP +8.6% and CVX +4.0% (both entered 2026-09-29).
- The sleeve is essentially always invested (99.9% of sessions in every variant; park_days 0). Avg names held: D1/D3 2.90 of 3 slots, D2 4.22 of 5 slots — A names are plentiful, so the sleeve is rarely short of candidates (D2's 0.85 invested fraction is the slots that stay empty when fewer than 5 names grade A).

## Verdict

**Stay with flat H3. No multi-name variant qualifies under the pre-registered rule (pass the gate AND survive single-trade sensitivity).**

- None of D1–D3 passes the gate, so none is a candidate to replace flat H3 in the paper trade — and the sensitivity confirms it would not have helped: even with MU removed, no variant passes.
- Diversification reduced single-trade dependence (38.4% → 10–16%) but lowered total return by more (−43 to −63pp vs D0). The trade went the wrong way.
- **The paper trade is unchanged** — flat 80/20 H3, first forward reset Mon Nov 24, 2026. Changing it needs Ani's explicit go-ahead, and there is no basis for one here.
- This closes the diversification family the same way the sizing and ML families closed: no sizing rule, no ML sizing variant, and no multi-name sleeve beats flat H3. What the three families jointly show is that the edge lives in the top-conviction pick itself — the next question worth asking, if any, is about selection quality (does conviction rank returns *within* A?), not another portfolio-construction knob.

## Caveats and checks

- **D0 reproduces H3 exactly** (+185.9%, Sharpe 1.57, maxDD −21.1%; trade list identical to run_grade S1 — asserted in the script), which validates the new multi-name engine end-to-end. **D0's sensitivity reproduces H3 without-MU exactly** (+114.6%, FAIL — asserted), which validates the re-run sensitivity method.
- **A dropped approach, stated honestly:** the first version of this script used a return-splice sensitivity (replace the largest trade's daily holding value with SPY parking). It produced NaN for D0 — the holding values were recorded pre-trade, so the entry session's value was 0 and the counterfactual sleeve collapsed to ~0. The D0 assertion caught it before any result was reported. The sensitivity was rewritten as a re-run (exclude the trade, block its slot) and the full test re-run from scratch; headline results were identical across both runs.
- **SNDK entry counting:** the first run double-counted SNDK entries (3 listed) because close rows for the same trade were counted alongside entry rows. Fixed to entry rows only (2 genuine entries) and re-run.
- **D1 and D3 have identical trade lists** (36 trades, same tickers/dates/exits) — conviction-weighting changes only the weights, not the selection, because fills are by conviction in both and holds are identical. D3's edge over D1 (+3.2pp) is purely the weighting tilt toward higher-conviction names.
- **D1's test-gate failure is 0.2pp** (Jan–Oct 2025 +21.2% vs QQQ +21.4%) — but its overall gate also fails by 6.4pp, so the verdict does not turn on the thin leg.
- Friction is small in all variants (0.43–1.03pp). No variants were added or dropped after seeing results; no reset rule or weight formula was changed; no repo-reported numbers were used as evidence.
