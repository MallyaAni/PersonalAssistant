# Conviction-within-A diagnostic — does the top-conviction A pick beat the other A names?

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `conviction-within-a-diagnostic-2026-11-08.py`
(results JSON: `conviction_within_a_results.json`; row-level data:
`conviction_within_a_H2.csv`, `conviction_within_a_H1.csv`; run log:
`conviction-within-a-run.log`)

## Verdict

**FAIL — no reliable within-A ranking, in either weighting.**

| Variant | Overall rank1 − rank2 | Test rank1 − rank2 | Rank2 − rank3 overall / test | Verdict |
|---|---:|---:|---:|---|
| H2 (equal weights — the system under test) | −0.44pp | −3.48pp | +4.56pp / +9.81pp | **FAIL** |
| H1 (value 3 — secondary check) | +1.65pp | +4.16pp | −1.67pp / −2.87pp | **FAIL** |

Per the pre-registered rule, conviction ranks returns within A only if rank-1
mean excess exceeds rank-2 by ≥1pp AND rank-2 exceeds rank-3 on BOTH the
overall window and the test period alone. Neither variant does. The two
failures are different in kind, which is itself informative (see §3).

**What this means for H3:** H3's edge is the A-vs-B/C ranking, not the top
pick. The grades rank returns across grades (A +3.60% mean 20-session excess
vs SPY, vs B +1.23% and C +2.79% in H2), but *within* A, the highest-conviction
name is not demonstrably better than the second-highest. H3's pass leans even
more on single-trade luck than the robustness check alone suggested: not only
does the pass collapse without MU, the choice of MU over the other A names
available at its entry reset was not, on the evidence, a skill the system
reliably has. Only forward paper-trading can test whether it finds the next
one — and the paper trade is the instrument for that, unchanged by this result.

## 1. Method (fixed in advance)

- Same replication as the grading test (H2 equal-weight no-sentiment grading,
  56-name universe, yfinance prices, EDGAR facts, window 2022-10-03–2026-11-06,
  resets every 20 sessions on the anchor 2022-10-03), by importing the
  sizing-rules module, which re-runs the panel build. The import re-ran S1–S5
  and reproduced them exactly (S1 +185.9% PASS, S4 +183.3%, S2 +100.7%,
  S3 +148.2%, S5 +131.7%), so the panels used here are the same ones the
  sizing verdicts rest on.
- At each of the 51 resets in the window, the names grading A were ranked by
  summed conviction (1 = highest; no ties occurred in any A set). Forward
  return = fixed 20-session forward excess vs SPY from the reset close,
  regardless of grade changes — this tests the ranking, not the holding rule.
  The final reset (2026-10-27) is excluded: its 20-session window runs past
  the data end.
- Test period alone = resets on or after 2025-01-02 (22 resets).
- A+ never fires (no sentiment analyst), so "A" here is grade A only.

## 2. Rank tables

### H2 — equal weights (the system under test)

| Rank | Overall n | Mean excess | Median | Win | Test n | Mean excess | Median | Win |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 51 | +5.50% | +2.44% | 63% | 22 | +9.24% | +8.81% | 73% |
| 2 | 50 | **+5.93%** | +2.65% | 66% | 21 | **+12.72%** | +7.53% | 76% |
| 3 | 47 | +1.37% | −1.00% | 47% | 19 | +2.91% | −1.73% | 42% |
| 4+ pooled | 99 | +2.49% | +2.06% | 58% | 36 | +3.77% | +2.30% | 56% |
| All A | 247 | +3.60% | +1.95% | 58% | 98 | +6.75% | +3.03% | 61% |

Rank 2 beats rank 1 on mean, median and win rate in both windows. Rank 1 is
not the best A name — it is the second-best, and the gap is the wrong way.

### H1 — value 3 (secondary check, both reported, neither picked after the fact)

| Rank | Overall n | Mean excess | Median | Win | Test n | Mean excess | Median | Win |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 49 | +5.39% | +2.86% | 65% | 20 | +10.33% | +7.90% | 75% |
| 2 | 43 | +3.74% | +2.51% | 58% | 17 | +6.17% | +2.93% | 59% |
| 3 | 27 | +5.41% | +5.05% | 63% | 10 | +9.04% | +6.33% | 60% |
| 4+ pooled | 23 | +0.07% | −1.00% | 48% | 6 | +0.98% | −0.40% | 50% |
| All A | 142 | +4.03% | +2.68% | 60% | 53 | +7.69% | +4.52% | 64% |

Here rank 1 does beat rank 2 (by 1.65pp overall, 4.16pp on test), but rank 3
beats rank 2 in both windows (by 1.67pp overall, 2.87pp on test) and ties
rank 1 overall. There is no monotone ordering: 1 > 2 < 3.

## 3. Why each variant fails

- **H2 fails on the first leg.** Rank 1 does not beat rank 2 — it loses to it
  by 0.44pp overall and 3.48pp on test. The mean conviction gap between rank
  1 and rank 2 is 0.40 overall (0.45 on test) — a substantial gap that buys
  no return difference at all.
- **H1 fails on the second leg.** Rank 1 beats rank 2, but rank 2 does not
  beat rank 3. A ranking that goes 1 > 2 < 3 is not a ranking.
- Neither failure is a borderline artifact: H2's rank-1 deficit is present in
  both windows, and H1's rank-3 inversion is present in both windows.

## 4. What the numbers do show (exploratory — not the pre-registered verdict)

**Conviction separates the top two from the rest, but not 1 from 2.**

| | Top-2 pooled | Rest (rank 3+) | Gap |
|---|---:|---:|---:|
| H2 overall | +5.71% (n=101) | +2.13% (n=146) | +3.58pp |
| H2 test | +10.94% (n=43) | +3.48% (n=55) | +7.46pp |
| H1 overall | +4.62% (n=92) | +2.95% (n=50) | +1.67pp |
| H1 test | +8.42% (n=37) | +6.02% (n=16) | +2.40pp |

Rank 1 also beats the pooled rest of A by 2.40pp overall (3.21pp on test) in
H2. So the top pick is better than the *average* A name, just not better than
the second pick. This is consistent with the multi-name sleeve result: holding
the top 3 diluted the edge (D1 +139.2% vs D0 +185.9%), because ranks 3+
are genuinely worse — but the top-2 middle ground was not tested, and this
diagnostic does not test it either. It is an observation, not a recommendation:
a top-2 sleeve would need its own pre-registered backtest, and the multi-name
evidence points the other way for wider sleeves.

**Spearman nuance.** The rank correlation between conviction and forward
excess across all A name-sessions is weak overall in H2 (rho = 0.10, p = 0.11,
not significant) but significant on the test period alone (rho = 0.32,
p = 0.0014); H1 is 0.08 (p = 0.33) overall and 0.24 (p = 0.086) on test.
Spearman is a global monotone measure: it is driven here by the bottom of the
A set (ranks 3+) being worse, not by rank 1 beating rank 2. It does not
rescue the verdict, because the decision-relevant comparison is rank 1 vs
rank 2 — the pick vs the alternative the system passed over — and there the
answer is no.

## 5. The story in two resets

- **MU's entry reset, 2025-10-14.** Four A names: MU rank 1 (conviction 2.82,
  forward excess +25.8% over the next 20 sessions), WDC rank 2 (2.64,
  **+47.1%**), GE rank 3 (+0.4%), CAT rank 4 (+4.8%). The system picked MU —
  and MU went on to +269% over the full hold — but over the ranking horizon
  the name it passed over beat it by 21pp. The top pick was not the best
  A name available that day.
- **SNDK, 2025-11-11 vs 2026-01-09.** Rank 1 on 2025-11-11 (conviction 2.79)
  and lost −14.9% forward — the entry the multi-name test took, and lost on.
  Rank 2 on 2026-01-09 (conviction 2.31) and gained +54.6% forward.
  Rank 1 is also the worst single observation in the window: SNDK at the last
  usable reset, 2026-09-29, −25.3% forward. The best rank-1 observation is
  also SNDK, 2026-04-08, +72.0%. Rank 1's range is the widest in the table —
  it is not a reliably better pick, it is a more variable one.

## 6. Context: how many A names, and how big the gaps are

| | H2 overall | H2 test | H1 overall | H1 test |
|---|---:|---:|---:|---:|
| Resets | 51 | 22 | 51 | 22 |
| Mean A names per reset | 4.84 | 4.45 | 2.78 | 2.41 |
| Resets with 0 A names | 0 | 0 | 2 | 2 |
| Resets with 1 A name | 1 | 1 | 6 | 3 |
| Resets with 2 A names | 3 | 2 | 16 | 7 |
| Resets with 3+ A names | 47 | 19 | 27 | 10 |
| Max A names at one reset | 8 | 7 | 6 | 4 |
| Mean conviction gap rank1 − rank2 | 0.40 | 0.45 | 0.46 | 0.58 |

H2 almost always has 3+ A names to choose from (47 of 51 resets), so the
rank-1-vs-rank-2 comparison is well populated (51 vs 50 observations overall)
— the failure is not a thin-sample artifact. H1 has fewer A names (mean 2.78)
and two resets with no A name at all.

## 7. Implications

1. **H3's edge is the grade, not the pick.** Grades rank returns across
   grades (A > B/C) on our universe, in both weightings, overall and on test.
   Within A, conviction does not order returns. The system knows *which*
   names are A; it does not reliably know *which A name* is best.
2. **The single-trade dependence is worse than it looked.** The robustness
   check showed the pass is not a parameter/split accident. This diagnostic
   adds the other half: the specific pick that carries the pass (MU over WDC
   on 2025-10-14) was not a demonstrably skilled choice. The paper trade —
   already running, first forward reset Nov 24, 2026 — is the only instrument
   that can test whether the system finds the next one. Nothing in this
   diagnostic changes the paper trade, its rules, or its May 3, 2027
   evaluation.
3. **Do not "fix" this by sizing on conviction.** The sizing-rules test and
   the ML sizing test both already found conviction carries no sizing signal
   (conviction-scaled +183.3% vs flat +185.9%; ML conviction coefficient
   ~0). This diagnostic is the third independent angle saying the same thing:
   conviction does not separate the best from the second-best.
4. **The untested middle ground is a top-2 sleeve** (§4). It is the only
   variant this diagnostic gestures at, and it would need its own
   pre-registered test — it is not adopted on the strength of this observation.

## 8. Method notes and caveats

- Forward window is the fixed 20 sessions from the reset close, matching the
  grading test's own calibration (§3 of that report) and the reset cadence;
  consecutive reset windows do not overlap. It measures the ranking, not the
  realised hold: MU's +25.8% here is the first 20 sessions of a trade that
  went on to +269% unrealised, because the system holds through resets while
  the name stays A.
- All A name-sessions are included, whether or not the system held the name —
  the diagnostic is about the ranking, not about the system's realised trades.
- The test period (2025-01-02–2026-11-06) is the walk-forward test window
  from the grading test; the diagnostic's verdict requires the pattern on
  both the overall window and test alone, so neither window's result is
  cherry-picked after the fact.
- Conviction is the repo's summed conviction (weighted sum of per-analyst
  conviction-from-ranks, sharpness 2), exactly as the grading rule's entry
  tie-break uses it. No sentiment analyst (missing, unsourceable) — the same
  limitation as every grading test in this series; if sentiment changed the
  ranking, this diagnostic would not see it.
- Costs are irrelevant here (no trades simulated) and none were applied.
- One design choice worth stating: rank ties were broken by ticker for
  determinism, but no exact conviction ties occurred in any A set, so the
  tie-break never fired.
