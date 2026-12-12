# Test #53 — Entry-persistence filter on the displayed daily-grade signals

**Date:** 2026-11-11 · **Pre-registered** in `experiment-register.md` (#53) before running · **Follow-up to test #52**

## Verdict — FAIL: no variant passes the bar. The entry-persistence line is CLOSED.

Delaying entry until an A/A+ streak has survived 2, 3 or 5 sessions does not fix the timing problem Ani saw on CRWV's chart. The win rate — the leg that most directly measures "buys and sells at the wrong time" — barely moves at any delay: **49.8% → 49.8% → 49.4% → 50.2%**, against a 55% bar. Half the trades lose no matter how long you wait inside the streak. And the pathology the filter was built to cure is untouched: the share of episodes that never trade +1% above entry and close negative is 29% at baseline and still 28–30% at every k. The first A session is not the problem; the streak itself is the late signal.

What persistence actually does is redistribute: it shrinks the losses of exactly the names Ani flagged (the eight #52 aggregate losers improve by +80.2pp of summed episode returns at k=5; CRWV's compounded signal return improves from −62.6% to −35.1%) while costing the rest of the book more (−287.9pp at k=5), because entering 4 sessions later into the genuine trend rides gives back more than the top-dodging saves. Every variant's total summed return is *below* baseline. CRWV, the name that motivated the test, still loses on **every** entered episode at every k (win rate 14.3% / 14.3% / 0.0% / 0.0%) — waiting doesn't separate its real streaks from its fake ones.

## Design (frozen at registration)

Identical to #52 in everything except entry timing: same source (`h3-paper-trading/grade_actions_daily.json`, the displayed daily completed C5-V3 grades), same `close_adj` prices, same window (2022-10-03 → 2026-11-10, 1,031 sessions), same exit (first close below A), price-only, no costs. **BASELINE** enters at the close of streak session 1 (= #52). **PERSIST-k** (k ∈ {2, 3, 5}) enters at the close of the k-th consecutive A/A+ session if the streak survives to k; shorter streaks are skipped and counted. Open episodes marked at the last close, reported separately. Machinery: the actions stream is transformed per variant and episodes are built by the head-to-head runner's `audit_name`/`aggregate`; **the baseline run reproduces #52's published results exactly** (273 Buys / 269 closed / 4 open; win 49.8%, mean +7.84%, median −0.14%; CRWV and ORCL compounded to the digit) — verified by assertion in the script before any variant was judged.

## Headline results vs the pre-registered bar

| Variant | Closed | Open | Skipped streaks | Win rate | Mean | Median | Sum of episode returns |
|---|---|---|---|---|---|---|---|
| BASELINE (= #52) | 269 | 4 | 0 | 49.8% | +7.84% | −0.14% | +2,110.0pp |
| PERSIST-2 | 261 | 4 | 8 (8 closed / 0 open) | 49.8% | +7.89% | −0.03% | +2,058.4pp |
| PERSIST-3 | 253 | 3 | 17 (16 closed / 1 open) | 49.4% | +7.81% | −0.12% | +1,976.0pp |
| PERSIST-5 | 209 | 3 | 61 (60 closed / 1 open) | 50.2% | +9.10% | +0.02% | +1,902.2pp |

| Bar leg (ALL required) | PERSIST-2 | PERSIST-3 | PERSIST-5 |
|---|---|---|---|
| (i) Median > 0 (baseline −0.14%) | −0.03% ✗ | −0.12% ✗ | +0.02% ✓ |
| (ii) Mean ≥ baseline +7.84% | +7.89% ✓ | +7.81% ✗ | +9.10% ✓ |
| (iii) Win rate ≥ 55% | 49.8% ✗ | 49.4% ✗ | 50.2% ✗ |
| (iv) ≥ 100 closed episodes | 261 ✓ | 253 ✓ | 209 ✓ |
| **PASS** | **✗** | **✗** | **✗** |

One honesty note on PERSIST-5's two green legs: its mean (+9.10%) and median (+0.02%) pass on the letter, but its **sum of episode returns is the lowest of any variant** (+1,902.2pp vs baseline +2,110.0pp). The averages rise because 60 episodes — a mix of short losers and short winners — leave the denominator, not because the surviving trades got better. That is precisely the "winning by deletion" pattern leg (ii) was written to catch; it catches it in spirit even where the mean's letter slips through.

## CRWV in full — every variant

The name Ani flagged. Persistence does not dodge CRWV's tops: in the Feb-2026 episode the price kept rising for two more sessions after the A print, so delayed entries are *higher* and the losses *worse* (baseline −18.92% → k=2 −22.70% → k=3 −24.05%). Only k=5 shrinks the damage, by truncating exposure and skipping two streaks — and it still loses all five episodes it takes.

| Variant | Entered | Skipped | Win rate | Mean | Compounded |
|---|---|---|---|---|---|
| BASELINE | 7 | 0 | 14.3% | −12.86% | −62.6% |
| PERSIST-2 | 7 | 0 | 14.3% | −13.06% | −63.5% |
| PERSIST-3 | 7 | 0 | 0.0% | −10.78% | −56.0% |
| PERSIST-5 | 5 | 2 | 0.0% | −8.08% | −35.1% |

**BASELINE** (entry = streak session 1):

| Streak start | Entry | Entry px | Exit | Exit px | Return | Sessions |
|---|---|---|---|---|---|---|
| 2026-02-17 | 2026-02-17 | 91.00 | 2026-03-03 | 73.78 | −18.92% | 10 |
| 2026-04-14 | 2026-04-14 | 117.20 | 2026-04-28 | 105.53 | −9.96% | 10 |
| 2026-05-05 | 2026-05-05 | 127.89 | 2026-05-12 | 107.75 | −15.75% | 5 |
| 2026-06-04 | 2026-06-04 | 108.03 | 2026-06-10 | 95.61 | −11.50% | 4 |
| 2026-06-18 | 2026-06-18 | 117.95 | 2026-06-29 | 95.51 | −19.03% | 6 |
| 2026-08-14 | 2026-08-14 | 105.26 | 2026-08-21 | 87.85 | −16.54% | 5 |
| 2026-09-29 | 2026-09-29 | 85.93 | 2026-10-05 | 87.39 | +1.70% | 4 |

**PERSIST-2** (entry = streak session 2):

| Streak start | Entry | Entry px | Exit | Exit px | Return | Sessions |
|---|---|---|---|---|---|---|
| 2026-02-17 | 2026-02-18 | 95.45 | 2026-03-03 | 73.78 | −22.70% | 9 |
| 2026-04-14 | 2026-04-15 | 118.69 | 2026-04-28 | 105.53 | −11.09% | 9 |
| 2026-05-05 | 2026-05-06 | 137.98 | 2026-05-12 | 107.75 | −21.91% | 4 |
| 2026-06-04 | 2026-06-05 | 100.39 | 2026-06-10 | 95.61 | −4.76% | 3 |
| 2026-06-18 | 2026-06-22 | 111.29 | 2026-06-29 | 95.51 | −14.18% | 5 |
| 2026-08-14 | 2026-08-17 | 106.00 | 2026-08-21 | 87.85 | −17.12% | 4 |
| 2026-09-29 | 2026-09-30 | 87.12 | 2026-10-05 | 87.39 | +0.31% | 3 |

**PERSIST-3** (entry = streak session 3):

| Streak start | Entry | Entry px | Exit | Exit px | Return | Sessions |
|---|---|---|---|---|---|---|
| 2026-02-17 | 2026-02-19 | 97.14 | 2026-03-03 | 73.78 | −24.05% | 8 |
| 2026-04-14 | 2026-04-16 | 119.56 | 2026-04-28 | 105.53 | −11.73% | 8 |
| 2026-05-05 | 2026-05-07 | 128.84 | 2026-05-12 | 107.75 | −16.37% | 3 |
| 2026-06-04 | 2026-06-08 | 102.37 | 2026-06-10 | 95.61 | −6.60% | 2 |
| 2026-06-18 | 2026-06-23 | 105.72 | 2026-06-29 | 95.51 | −9.66% | 4 |
| 2026-08-14 | 2026-08-18 | 93.17 | 2026-08-21 | 87.85 | −5.71% | 3 |
| 2026-09-29 | 2026-10-01 | 88.57 | 2026-10-05 | 87.39 | −1.33% | 2 |

**PERSIST-5** (entry = streak session 5; 2 streaks skipped — ended at session 4):

| Streak start | Entry | Entry px | Exit | Exit px | Return | Sessions |
|---|---|---|---|---|---|---|
| 2026-02-17 | 2026-02-23 | 90.84 | 2026-03-03 | 73.78 | −18.78% | 6 |
| 2026-04-14 | 2026-04-20 | 117.43 | 2026-04-28 | 105.53 | −10.13% | 6 |
| 2026-05-05 | 2026-05-11 | 114.70 | 2026-05-12 | 107.75 | −6.06% | 1 |
| 2026-06-18 | 2026-06-25 | 98.76 | 2026-06-29 | 95.51 | −3.29% | 2 |
| 2026-08-14 | 2026-08-20 | 89.76 | 2026-08-21 | 87.85 | −2.13% | 1 |
| 2026-06-04 | SKIPPED (streak = 4 sessions) | 108.03 | 2026-06-10 | 95.61 | (−11.50% at baseline) | — |
| 2026-09-29 | SKIPPED (streak = 4 sessions) | 85.93 | 2026-10-05 | 87.39 | (+1.70% at baseline) | — |

## ORCL in full — every variant

ORCL is roughly unchanged by the filter (compounded +77.6% / +78.4% / +61.9% / +81.9%): its two big trend rides survive any k, and its top-entries (Jul-2024, Feb-2025) lose a little less with delay but still lose.

**BASELINE:**

| Streak start | Entry | Entry px | Exit | Exit px | Return | Sessions |
|---|---|---|---|---|---|---|
| 2023-04-20 | 2023-04-20 | 90.88 | 2023-08-03 | 110.17 | +21.22% | 72 |
| 2023-08-11 | 2023-08-11 | 108.74 | 2023-09-14 | 109.31 | +0.53% | 23 |
| 2024-07-12 | 2024-07-12 | 141.13 | 2024-08-08 | 125.72 | −10.92% | 19 |
| 2025-02-20 | 2025-02-20 | 172.39 | 2025-02-27 | 161.38 | −6.39% | 5 |
| 2025-03-10 | 2025-03-10 | 145.74 | 2025-03-13 | 144.63 | −0.76% | 3 |
| 2025-05-30 | 2025-05-30 | 162.72 | 2025-06-12 | 196.46 | +20.74% | 9 |
| 2025-06-23 | 2025-06-23 | 203.52 | 2025-09-12 | 287.82 | +41.42% | 57 |
| 2026-05-12 | 2026-05-12 | 185.50 | 2026-06-15 | 191.26 | +3.11% | 23 |

**PERSIST-2:**

| Streak start | Entry | Entry px | Exit | Exit px | Return | Sessions |
|---|---|---|---|---|---|---|
| 2023-04-20 | 2023-04-21 | 91.19 | 2023-08-03 | 110.17 | +20.81% | 71 |
| 2023-08-11 | 2023-08-14 | 111.15 | 2023-09-14 | 109.31 | −1.65% | 22 |
| 2024-07-12 | 2024-07-15 | 139.48 | 2024-08-08 | 125.72 | −9.86% | 18 |
| 2025-02-20 | 2025-02-21 | 164.37 | 2025-02-27 | 161.38 | −1.82% | 4 |
| 2025-03-10 | 2025-03-11 | 141.22 | 2025-03-13 | 144.63 | +2.41% | 2 |
| 2025-05-30 | 2025-06-02 | 163.74 | 2025-06-12 | 196.46 | +19.99% | 8 |
| 2025-06-23 | 2025-06-24 | 211.61 | 2025-09-12 | 287.82 | +36.02% | 56 |
| 2026-05-12 | 2026-05-13 | 188.41 | 2026-06-15 | 191.26 | +1.52% | 22 |

**PERSIST-3:**

| Streak start | Entry | Entry px | Exit | Exit px | Return | Sessions |
|---|---|---|---|---|---|---|
| 2023-04-20 | 2023-04-24 | 91.47 | 2023-08-03 | 110.17 | +20.44% | 70 |
| 2023-08-11 | 2023-08-15 | 112.80 | 2023-09-14 | 109.31 | −3.09% | 21 |
| 2024-07-12 | 2024-07-16 | 139.03 | 2024-08-08 | 125.72 | −9.57% | 17 |
| 2025-02-20 | 2025-02-24 | 166.47 | 2025-02-27 | 161.38 | −3.06% | 3 |
| 2025-03-10 | 2025-03-12 | 147.79 | 2025-03-13 | 144.63 | −2.14% | 1 |
| 2025-05-30 | 2025-06-03 | 166.26 | 2025-06-12 | 196.46 | +18.16% | 7 |
| 2025-06-23 | 2025-06-25 | 207.14 | 2025-09-12 | 287.82 | +38.95% | 55 |
| 2026-05-12 | 2026-05-14 | 194.21 | 2026-06-15 | 191.26 | −1.52% | 21 |

**PERSIST-5** (1 streak skipped — ended at session 3):

| Streak start | Entry | Entry px | Exit | Exit px | Return | Sessions |
|---|---|---|---|---|---|---|
| 2023-04-20 | 2023-04-26 | 89.81 | 2023-08-03 | 110.17 | +22.67% | 68 |
| 2023-08-11 | 2023-08-17 | 110.49 | 2023-09-14 | 109.31 | −1.06% | 19 |
| 2024-07-12 | 2024-07-18 | 134.56 | 2024-08-08 | 125.72 | −6.57% | 15 |
| 2025-02-20 | 2025-02-26 | 168.93 | 2025-02-27 | 161.38 | −4.47% | 1 |
| 2025-05-30 | 2025-06-05 | 168.23 | 2025-06-12 | 196.46 | +16.78% | 5 |
| 2025-06-23 | 2025-06-27 | 206.67 | 2025-09-12 | 287.82 | +39.27% | 53 |
| 2026-05-12 | 2026-05-18 | 185.28 | 2026-06-15 | 191.26 | +3.23% | 19 |
| 2025-03-10 | SKIPPED (streak = 3 sessions) | 145.74 | 2025-03-13 | 144.63 | (−0.76% at baseline) | — |

## Where the change comes from (descriptive — not part of the bar)

Change in the **sum of closed-episode returns** vs baseline, split by the eight #52 aggregate losers (CRWV, NEE, ANET, UNH, ASML, SNPS, NBIS, KO) vs the other 25 traded names:

| Variant | Δ total | Δ losers-8 | of which CRWV | Δ rest of book |
|---|---|---|---|---|
| PERSIST-2 | −51.6pp | +11.2pp | −1.5pp | −62.7pp |
| PERSIST-3 | −134.0pp | +30.0pp | +14.5pp | −164.0pp |
| PERSIST-5 | −207.7pp | +80.2pp | +49.6pp | −287.9pp |

The pattern is consistent and one-directional: every session of delay transfers return *from* the book's winners *to* its losers. The losers' fake streaks deflate a little when entered later (their collapses are already under way), but the winners' real streaks are mid-run by session 5 and the filter simply books less of them (largest compounded hits at k=5: WDC +176.3% → +93.7%, CLS +112.9% → +46.0%, KLAC +62.9% → +31.3%, TSM +69.1% → +40.5% with 15 → 8 episodes). MU is the exception that proves the noise: its compounded return *rises* (+593.6% → +815.1%) because skipping its short early streaks happens to help — one name's luck, against the book-wide direction. Persistence also *creates* aggregate losers: the count of names whose signals lose money in aggregate grows from 8 (baseline) to 10 / 9 / 11 across k = 2 / 3 / 5 (CAT, COHR, GOOGL join at k=2; LIN and SLB by k=5).

## Diagnosis — why waiting doesn't work

#52 framed the problem as "entries are late": the A vote confirms strength after the run. This test shows the lateness is not a fixed lag that a waiting rule can arbitrage. Within an A streak, the names that will collapse (CRWV) and the names that will run (MU, NVDA) look the same for the first several sessions — the streak's early sessions rise in both. Delaying entry therefore buys the same coin-flip slightly later: it truncates both tails a little (fewer catastrophic entries, fewer full rides) and leaves the median trade a coin-flip. The discriminating information is not *inside* the streak's first week; per #52's other half of the diagnosis, the exit side (mean give-back from in-trade peak ~8pp at every variant: 7.98 / 7.84 / 7.65 / 8.13) is at least as large a leak, and it is untouched by any entry rule.

## Bottom line

No entry-persistence variant passes the pre-registered bar; the smallest-passing-k clause never engages. **The entry-persistence line is closed.** The displayed signals' problem is not fixable by waiting inside the streak — which strengthens the case that the fix, if there is one on this signal family, has to come from outside the streak (the repo-grade head-to-head, or exit-side work), not from entry timing.

**Artefacts:** script `entry-persistence-test-2026-11-11.py` · trades `entry_persistence_trades.csv` · results `entry_persistence_results.json` · register `experiment-register.md` #53. Read-only on all live artefacts; nothing shipped, no live rule changed.

<!-- PER-NAME TABLES APPENDED BELOW -->
## Per-name results — every variant

Closed episodes only for win rate / mean / median / sum / compounded. Compounded = per-name compounding of its closed episode returns, as in #52.

### BASELINE

| Name | Closed | Open | Win rate | Mean | Median | Sum | Compounded |
|---|---|---|---|---|---|---|---|
| MU | 11 | 1 | 27.3% | +67.5% | -5.2% | +742.4pp | +593.6% |
| NVDA | 6 | 0 | 33.3% | +64.1% | -3.9% | +384.3pp | +315.6% |
| AVGO | 4 | 0 | 100.0% | +48.0% | +18.9% | +192.1pp | +268.5% |
| WDC | 12 | 1 | 50.0% | +12.2% | +1.5% | +146.5pp | +176.3% |
| GE | 12 | 0 | 75.0% | +8.0% | +2.2% | +95.8pp | +127.6% |
| CLS | 7 | 0 | 57.1% | +20.3% | +2.2% | +142.4pp | +112.9% |
| STX | 11 | 1 | 54.5% | +9.3% | +3.9% | +102.0pp | +94.9% |
| ORCL | 8 | 0 | 62.5% | +8.6% | +1.8% | +69.0pp | +77.6% |
| TSM | 15 | 0 | 66.7% | +3.8% | +2.8% | +57.3pp | +69.1% |
| LRCX | 6 | 0 | 33.3% | +10.9% | -2.6% | +65.7pp | +68.5% |
| KLAC | 7 | 0 | 42.9% | +8.0% | -0.2% | +56.2pp | +62.9% |
| AMD | 3 | 0 | 66.7% | +16.1% | +11.7% | +48.4pp | +49.4% |
| ETN | 18 | 0 | 55.6% | +2.1% | +0.5% | +37.9pp | +29.8% |
| LLY | 10 | 0 | 60.0% | +2.4% | +4.1% | +23.7pp | +23.6% |
| META | 9 | 0 | 55.6% | +1.9% | +0.2% | +17.1pp | +17.1% |
| AMAT | 4 | 0 | 50.0% | +4.0% | +3.4% | +16.0pp | +16.2% |
| SLB | 3 | 0 | 33.3% | +5.5% | -5.0% | +16.5pp | +12.8% |
| LIN | 12 | 0 | 50.0% | +1.0% | +0.0% | +12.0pp | +11.9% |
| COHR | 15 | 0 | 46.7% | +2.3% | -1.0% | +34.1pp | +11.8% |
| JNJ | 3 | 0 | 33.3% | +4.2% | -1.4% | +12.5pp | +11.6% |
| WMT | 7 | 0 | 71.4% | +1.1% | +1.0% | +7.5pp | +7.7% |
| CORZ | 2 | 0 | 100.0% | +3.2% | +3.2% | +6.4pp | +6.4% |
| PG | 2 | 0 | 50.0% | +2.1% | +2.1% | +4.1pp | +3.8% |
| CAT | 5 | 0 | 80.0% | +0.4% | +1.1% | +2.2pp | +1.4% |
| GOOGL | 7 | 0 | 57.1% | +0.5% | +0.3% | +3.3pp | +1.3% |
| KO | 12 | 0 | 41.7% | -0.2% | -0.7% | -2.8pp | -3.1% |
| NBIS | 1 | 0 | 0.0% | -3.4% | -3.4% | -3.4pp | -3.4% |
| SNPS | 2 | 0 | 50.0% | -2.0% | -2.0% | -4.0pp | -4.0% |
| ASML | 9 | 0 | 44.4% | -0.3% | -1.7% | -2.6pp | -4.2% |
| UNH | 7 | 0 | 42.9% | -2.6% | -3.8% | -18.4pp | -17.4% |
| ANET | 15 | 0 | 40.0% | -1.8% | -0.9% | -27.3pp | -28.7% |
| NEE | 17 | 0 | 23.5% | -2.2% | -1.8% | -37.1pp | -32.0% |
| CRWV | 7 | 0 | 14.3% | -12.9% | -15.7% | -90.0pp | -62.6% |
| SNDK | 0 | 1 | — | — | — | — | — |

### PERSIST-2

| Name | Closed | Open | Win rate | Mean | Median | Sum | Compounded |
|---|---|---|---|---|---|---|---|
| MU | 11 | 1 | 36.4% | +68.6% | -4.7% | +754.6pp | +700.8% |
| NVDA | 6 | 0 | 33.3% | +61.3% | -3.6% | +367.8pp | +293.3% |
| AVGO | 4 | 0 | 100.0% | +46.2% | +15.7% | +184.6pp | +247.9% |
| WDC | 12 | 1 | 50.0% | +11.8% | +2.4% | +141.9pp | +168.6% |
| GE | 11 | 0 | 72.7% | +9.1% | +3.2% | +100.3pp | +136.7% |
| STX | 10 | 1 | 60.0% | +10.6% | +9.2% | +106.2pp | +108.7% |
| CLS | 7 | 0 | 57.1% | +20.5% | +3.5% | +143.3pp | +106.9% |
| ORCL | 8 | 0 | 62.5% | +8.4% | +2.0% | +67.4pp | +78.4% |
| LRCX | 6 | 0 | 50.0% | +10.3% | +0.9% | +61.6pp | +65.2% |
| TSM | 15 | 0 | 66.7% | +3.2% | +2.2% | +48.2pp | +56.3% |
| KLAC | 6 | 0 | 66.7% | +7.4% | +7.5% | +44.1pp | +48.3% |
| AMD | 3 | 0 | 66.7% | +14.8% | +11.8% | +44.3pp | +45.5% |
| AMAT | 4 | 0 | 75.0% | +6.2% | +5.9% | +24.8pp | +26.6% |
| ETN | 18 | 0 | 44.4% | +1.9% | -0.9% | +33.4pp | +22.3% |
| LLY | 10 | 0 | 60.0% | +1.9% | +3.2% | +18.6pp | +17.6% |
| META | 8 | 0 | 37.5% | +2.2% | -1.3% | +17.4pp | +16.7% |
| SLB | 3 | 0 | 33.3% | +5.5% | -0.3% | +16.6pp | +13.6% |
| CORZ | 1 | 0 | 100.0% | +12.9% | +12.9% | +12.9pp | +12.9% |
| JNJ | 3 | 0 | 33.3% | +3.7% | -1.6% | +11.0pp | +9.9% |
| WMT | 6 | 0 | 100.0% | +1.3% | +1.1% | +8.1pp | +8.3% |
| ASML | 9 | 0 | 55.6% | +0.8% | +0.4% | +7.3pp | +5.9% |
| PG | 2 | 0 | 50.0% | +2.7% | +2.7% | +5.4pp | +5.3% |
| LIN | 12 | 0 | 41.7% | +0.3% | -0.3% | +4.2pp | +3.7% |
| CAT | 5 | 0 | 60.0% | +0.1% | +0.8% | +0.5pp | -0.3% |
| GOOGL | 7 | 0 | 57.1% | +0.1% | +0.5% | +0.4pp | -1.8% |
| SNPS | 2 | 0 | 50.0% | -1.4% | -1.4% | -2.8pp | -2.9% |
| NBIS | 1 | 0 | 0.0% | -3.2% | -3.2% | -3.2pp | -3.2% |
| KO | 11 | 0 | 45.5% | -0.3% | -0.3% | -3.1pp | -3.4% |
| COHR | 15 | 0 | 53.3% | +1.0% | +0.2% | +15.0pp | -6.2% |
| UNH | 7 | 0 | 42.9% | -2.6% | -2.3% | -18.3pp | -17.3% |
| ANET | 15 | 0 | 33.3% | -1.6% | -1.9% | -24.6pp | -26.6% |
| NEE | 16 | 0 | 12.5% | -2.4% | -2.5% | -38.3pp | -32.7% |
| CRWV | 7 | 0 | 14.3% | -13.1% | -14.2% | -91.5pp | -63.5% |
| SNDK | 0 | 1 | — | — | — | — | — |

### PERSIST-3

| Name | Closed | Open | Win rate | Mean | Median | Sum | Compounded |
|---|---|---|---|---|---|---|---|
| MU | 11 | 1 | 36.4% | +67.1% | -0.7% | +737.7pp | +848.3% |
| NVDA | 5 | 0 | 40.0% | +71.9% | -2.3% | +359.3pp | +296.8% |
| AVGO | 4 | 0 | 100.0% | +45.1% | +15.1% | +180.4pp | +235.7% |
| WDC | 12 | 0 | 58.3% | +10.9% | +1.8% | +131.0pp | +152.1% |
| GE | 10 | 0 | 70.0% | +9.1% | +2.3% | +91.4pp | +119.6% |
| STX | 10 | 1 | 60.0% | +11.2% | +7.4% | +112.5pp | +113.4% |
| LRCX | 5 | 0 | 60.0% | +12.0% | +5.8% | +59.8pp | +64.9% |
| CLS | 7 | 0 | 57.1% | +17.3% | +1.1% | +120.9pp | +62.2% |
| ORCL | 8 | 0 | 37.5% | +7.3% | -1.8% | +58.2pp | +61.9% |
| AMD | 3 | 0 | 66.7% | +17.1% | +9.1% | +51.3pp | +54.8% |
| TSM | 14 | 0 | 64.3% | +3.2% | +1.9% | +45.4pp | +52.5% |
| KLAC | 6 | 0 | 50.0% | +5.4% | +5.6% | +32.6pp | +33.3% |
| AMAT | 4 | 0 | 100.0% | +6.2% | +5.6% | +24.6pp | +26.5% |
| ETN | 18 | 0 | 38.9% | +2.0% | -0.5% | +35.6pp | +25.3% |
| CORZ | 1 | 0 | 100.0% | +18.0% | +18.0% | +18.0pp | +18.0% |
| ASML | 9 | 0 | 55.6% | +1.9% | +0.5% | +17.1pp | +17.3% |
| META | 7 | 0 | 42.9% | +2.4% | -0.4% | +17.0pp | +16.4% |
| JNJ | 3 | 0 | 33.3% | +2.9% | -2.2% | +8.8pp | +7.9% |
| LLY | 10 | 0 | 60.0% | +1.0% | +3.0% | +9.6pp | +7.4% |
| SLB | 3 | 0 | 66.7% | +3.1% | +0.5% | +9.4pp | +7.1% |
| LIN | 11 | 0 | 63.6% | +0.6% | +0.4% | +6.3pp | +6.1% |
| WMT | 6 | 0 | 83.3% | +0.8% | +0.7% | +5.0pp | +5.1% |
| PG | 2 | 0 | 50.0% | +2.3% | +2.3% | +4.7pp | +4.5% |
| SNPS | 2 | 0 | 50.0% | +1.2% | +1.2% | +2.3pp | +2.1% |
| COHR | 14 | 0 | 42.9% | +1.3% | -0.9% | +18.0pp | -2.4% |
| KO | 10 | 0 | 40.0% | -0.2% | -0.4% | -2.2pp | -2.6% |
| CAT | 5 | 0 | 60.0% | -0.7% | +0.3% | -3.6pp | -4.5% |
| GOOGL | 7 | 0 | 42.9% | -0.4% | -0.7% | -2.6pp | -4.5% |
| NBIS | 1 | 0 | 0.0% | -5.4% | -5.4% | -5.4pp | -5.4% |
| UNH | 7 | 0 | 28.6% | -2.7% | -2.2% | -18.9pp | -17.8% |
| NEE | 16 | 0 | 31.2% | -2.1% | -2.4% | -33.4pp | -29.4% |
| ANET | 15 | 0 | 33.3% | -2.6% | -5.4% | -39.4pp | -37.7% |
| CRWV | 7 | 0 | 0.0% | -10.8% | -9.7% | -75.5pp | -56.0% |
| SNDK | 0 | 1 | — | — | — | — | — |

### PERSIST-5

| Name | Closed | Open | Win rate | Mean | Median | Sum | Compounded |
|---|---|---|---|---|---|---|---|
| MU | 7 | 1 | 42.9% | +99.0% | -0.6% | +693.1pp | +815.1% |
| NVDA | 5 | 0 | 40.0% | +76.7% | -2.5% | +383.3pp | +359.8% |
| AVGO | 4 | 0 | 100.0% | +44.8% | +18.8% | +179.4pp | +244.5% |
| STX | 9 | 1 | 44.4% | +12.2% | -0.9% | +109.8pp | +116.4% |
| GE | 9 | 0 | 77.8% | +9.7% | +2.4% | +87.3pp | +111.1% |
| WDC | 11 | 0 | 54.5% | +9.4% | +2.5% | +103.2pp | +93.7% |
| ORCL | 7 | 0 | 57.1% | +10.0% | +3.2% | +69.8pp | +81.9% |
| LRCX | 4 | 0 | 75.0% | +16.1% | +10.2% | +64.3pp | +73.4% |
| CLS | 7 | 0 | 57.1% | +12.8% | +0.3% | +89.7pp | +46.0% |
| TSM | 8 | 0 | 75.0% | +4.5% | +5.9% | +36.3pp | +40.5% |
| KLAC | 6 | 0 | 50.0% | +5.3% | +2.8% | +31.8pp | +31.3% |
| AMAT | 4 | 0 | 75.0% | +6.4% | +7.5% | +25.5pp | +27.6% |
| ETN | 15 | 0 | 46.7% | +2.2% | -0.1% | +33.0pp | +24.2% |
| COHR | 12 | 0 | 41.7% | +3.1% | -1.1% | +37.3pp | +22.4% |
| AMD | 2 | 0 | 100.0% | +9.5% | +9.5% | +19.0pp | +19.9% |
| JNJ | 3 | 0 | 66.7% | +5.0% | +1.4% | +15.0pp | +15.1% |
| META | 7 | 0 | 42.9% | +2.1% | -0.8% | +14.8pp | +14.5% |
| ASML | 6 | 0 | 50.0% | +1.7% | -1.0% | +10.2pp | +8.8% |
| LLY | 10 | 0 | 60.0% | +0.9% | +1.6% | +8.8pp | +6.5% |
| PG | 1 | 0 | 100.0% | +6.0% | +6.0% | +6.0pp | +6.0% |
| CORZ | 1 | 0 | 100.0% | +4.8% | +4.8% | +4.8pp | +4.8% |
| WMT | 5 | 0 | 80.0% | +0.4% | +0.6% | +2.2pp | +2.2% |
| KO | 7 | 0 | 42.9% | +0.1% | -0.2% | +0.5pp | -0.2% |
| LIN | 9 | 0 | 44.4% | -0.1% | -0.5% | -1.3pp | -1.6% |
| GOOGL | 5 | 0 | 40.0% | -0.3% | -0.2% | -1.3pp | -3.1% |
| CAT | 3 | 0 | 33.3% | -0.9% | -0.9% | -2.7pp | -3.6% |
| SLB | 3 | 0 | 33.3% | -0.5% | -4.4% | -1.5pp | -4.1% |
| SNPS | 1 | 0 | 0.0% | -4.4% | -4.4% | -4.4pp | -4.4% |
| NBIS | 1 | 0 | 0.0% | -9.8% | -9.8% | -9.8pp | -9.8% |
| UNH | 7 | 0 | 28.6% | -1.8% | -1.8% | -12.7pp | -12.4% |
| NEE | 12 | 0 | 33.3% | -2.0% | -0.4% | -24.4pp | -22.5% |
| ANET | 13 | 0 | 38.5% | -1.9% | -6.8% | -24.3pp | -27.7% |
| CRWV | 5 | 0 | 0.0% | -8.1% | -6.1% | -40.4pp | -35.1% |
| SNDK | 0 | 1 | — | — | — | — | — |
