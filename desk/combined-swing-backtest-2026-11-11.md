# Test #61 — the combined swing layer as ONE portfolio backtest (2026-11-11)

The Desk grade history used here is the desk's "Recalculated grade" point-in-time replay under its current rules (history vintage asof 2026-11-04), NOT as-published-at-the-time grades. This test is therefore evidence about the ASSEMBLED DESIGN on recalculated inputs, one notch below true out-of-sample; #56 forward remains the confirmatory leg. This caveat is part of the verdict, not a footnote.

**Verdict: FAIL — both exit variants.** The assembled swing layer (Desk grade builds the pool → #59's model ranks → price confirms the entry → portfolio limits) makes money with very small drawdown, but it fails two of the three registered bars decisively: it does not come close to QQQ buy-and-hold over the window, and its per-episode quality is below the bars. Per the registration, a FAIL is not a proposal; nothing changes live.

## Headline numbers (window 2022-10-03 → 2026-11-04, 1,027 sessions, price-only)

| | Variant X (price exits) | Variant Y (first of grade-drop, price) |
|---|---|---|
| Sleeve total return | **+20.29%** | **+13.79%** |
| Sharpe (daily, #58 convention) | 0.78 | 0.63 |
| Max drawdown | −6.02% | −6.16% |
| Episodes | 19 (all closed) | 19 (all closed) |
| Win rate | 47.4% | 47.4% |
| Median episode | −1.66% | −1.66% |
| Mean episode | +5.34% | +3.63% |
| Sum of episode returns | +101.5pp | +69.0pp |
| Time in market | 7.5% of sessions | 5.2% of sessions |
| Mean gross exposure | 1.8% of notional | 1.1% of notional |
| Max concurrent positions | 2 (of 5 allowed) | 2 (of 5 allowed) |

### Bars (registered, per variant)

| Bar | X | Y |
|---|---|---|
| (1) Sleeve total > QQQ total (+159.03%) | ✗ (+20.29%) | ✗ (+13.79%) |
| (2) maxDD ≥ −40% | ✓ (−6.02%) | ✓ (−6.16%) |
| (3) Median episode > 0 AND win rate ≥ 51.2% | ✗ (−1.66%, 47.4%) | ✗ (−1.66%, 47.4%) |

All 19 episodes closed before the window cap in both variants (no marked opens), so the headline episode statistics and the closed-only statistics are identical — bar (3) fails under either treatment.

## Comparators

- **QQQ buy-and-hold: +159.03%; SPY buy-and-hold: +120.30%** (data/prices Adj Close, 2022-10-03 → 2026-11-04 — identical to #58's in-run capped-window benchmarks, +159.0% / +120.3%).
- **#57 Arm A** (gate + trendline entry, no portfolio constraint, every gated entry taken): 23 episodes, win 43.5%, median −2.07%, sum +92.4pp.
- **#57 ungated baseline** (trendline entries, no gate): 234 episodes, win 46.2%, median −0.53%, sum +445.6pp.

The sleeve's small drawdown is not defensive skill — it is absence: the sleeve held a position on only 7.5% (X) / 5.2% (Y) of sessions, at most 2 names at once, mean gross exposure under 2% of notional. A mostly-cash sleeve cannot lose much, and cannot keep up with an index that returned +159%.

## The funnel — where the assembled design actually binds

| Stage | Count |
|---|---|
| Desk A/A+ streaks (gate opens), window | 172 |
| Rankable setups (has #59 out-of-fold score) | 147 |
| Rankable streaks that ever price-confirmed while the gate was open | 19 |
| Candidates taken into the portfolio (both variants) | 19 |
| Skipped for slots / name held | 0 / 0 |

Rankable setups by setup year (streaks / rankable): 2022: 13 / **0** (every 2022 setup was in #59's first training fold — no out-of-fold score exists, so all are ineligible by the registered rule); 2023: 26 / 25; 2024: 48 / 43; 2025: 55 / 53; 2026: 30 / 26.

**Slot competition: zero.** On no day did eligible confirmations exceed free slots; the portfolio never held more than 2 of the 5 permitted positions. The #59 ranking layer therefore never decided a single slot in this window — its registered role in this test (tie-breaking scarcity) was never exercised, because scarcity never occurred. The binding constraint is upstream and is the same mechanism #57 isolated: **128 of 147 rankable streaks (87%) ended — the grade dropped below A — before any price confirmation fired.** The gate and the price signal almost never coincide, assembled or not.

## Y vs X — the grade-drop exit inside the portfolio

Four episodes exited earlier under Y (reason `grade_drop`); the other 15 are identical. One helped slightly (ANET +5.64% vs +4.61%); three cut winners: MU +3.41% vs +14.09%, STX +15.59% vs +34.86%, WULF +62.15% vs +65.74%. Net: −32.5pp of episode sum, sleeve total +13.79% vs +20.29%, mean hold 2.9 vs 4.3 sessions. This is #60's mechanism reproducing inside the portfolio on a different population: a grade-aware exit improves some typical trades and trims the right tail that carries the totals. (Y is not #60's verdict — #60 judges exits on its own fixed populations — but the two agree in direction.)

## Controls and reconciliation with #57

- **Panel validation:** identical to #57 (94 names, 2,978 sessions 2015-01-02 → 2026-11-04, 91,909 in-window grade cells, grades ⊆ {A+, A, B, C}).
- **Trendline builder fidelity:** 23/23 (the copied #54/#57 trendline machinery reproduces the live builder's lines exactly).
- **Score join:** all 172 streaks matched the #59 dataset on (ticker, streak start) with streak end and session count identical — 0 missing, 0 mismatches. Scores are #59's RF out-of-fold probabilities (assigned only to walk-forward test-fold rows; verified in #59's script).
- **Candidate fidelity:** all 19 candidates are exact #57 entries — the 14 trendline candidates match #57 Arm A episodes (ticker + entry date) 14/14, and the 5 dip candidates match #57 Arm C episodes 5/5. No definition drift.
- **Arm A reconciliation:** #57's 23 Arm A entries = 14 that are #61 candidates + 7 in streaks where #61's one-entry-per-streak rule took an earlier confirmation (a dip or an earlier break; #57's stateful engine could enter later in the streak or re-enter after an exit) + 2 in unranked streaks (ineligible under the ranking rule).
- **Accounting identity:** sleeve total = 0.20 × sum of episode returns, exactly, in both variants (X: 0.20 × +101.5pp = +20.29%; Y: 0.20 × +69.0pp = +13.79%) — the % sleeve accounting is internally consistent (all episodes are closed, so no mark ambiguity).

## Exclusions (registered, restated)

- **ML risk veto: not applied.** No point-in-time daily risk series exists (#57 Arm B finding: risk predictions live only at the 52 reset dates from tune-trained models; applying them in-window would grade entries with a model trained on those periods' outcomes). The risk layer remains display/forward.
- **Catalyst guard: not applied.** #37 showed the macro guard has no backtest bite (identical results at 0/3/5-day windows); its effect lives at the notes/alert layer.

## Operationalisations (stated, per programme convention)

- Slot occupancy judged at the **start** of a session: a position exiting on day *d* still occupies its slot and name for entries confirming on *d* (freed from *d*+1) — mirrors #57's bar-by-bar sequencing. (No case arose: zero skips.)
- An unpricable confirmation day (no close_adj) would not count as the streak's confirmation, scanning continuing within the streak (mirrors #57). Zero unpricable signal days occurred.
- A candidate finding no free slot or its name held on its confirmation day would be skipped permanently (no queue). Zero occurred.
- The dip leg can only fire for the **21 names with zones_v2 raw bars** (the only local cache with an Open column — #57 Arm C's universe limitation). The other 11 names (AMAT, ARM, ASML, CDNS, GOOGL, KLAC, LRCX, META, ORCL, SNPS, TSM) rely on the trendline leg alone. 14 candidates were trendline entries, 5 dip, 0 both.
- Position sizing is the registered fixed ticket: 20% of the $10,000 notional sleeve per position, sleeve tracked in % terms (no cash account; gross exposure ≤ 100% of notional by the 5 × 20% construction).
- Ranking score = #59's RF out-of-fold probability (RF was #59's verdict model; the logistic was its comparator). Same-day score ties broken by ticker A→Z (no tie affected an outcome — there were no contested days).

## Episodes (all 19; returns under X / Y where they differ)

| Ticker | Entry | Type | Score | Exit (X) | Ret X | Ret Y |
|---|---|---|---|---|---|---|
| WULF | 2024-06-04 | trendline | 0.376 | 2024-06-21 | +65.74% | +62.15% |
| STX | 2026-04-02 | dip | 0.922 | 2026-04-28 | +34.86% | +15.59% |
| ORCL | 2025-09-08 | trendline | 0.826 | 2025-09-11 | +29.09% | +29.09% |
| MU | 2024-09-20 | trendline | 0.690 | 2024-09-30 | +14.09% | +3.41% |
| COHR | 2024-09-18 | trendline | 0.986 | 2024-09-27 | +10.93% | +10.93% |
| CRDO | 2025-02-03 | dip | 0.982 | 2025-02-07 | +7.62% | +7.62% |
| ANET | 2023-10-31 | trendline | 0.562 | 2023-11-08 | +4.61% | +5.64% |
| NVDA | 2024-10-07 | trendline | 0.754 | 2024-10-15 | +3.04% | +3.04% |
| WDC | 2024-05-14 | trendline | 0.726 | 2024-05-16 | +0.76% | +0.76% |
| ORCL | 2023-08-15 | trendline | 0.582 | 2023-08-16 | −1.66% | −1.66% |
| TSM | 2024-12-23 | trendline | 0.974 | 2024-12-26 | −2.07% | −2.07% |
| NVDA | 2025-01-03 | trendline | 0.984 | 2025-01-07 | −3.00% | −3.00% |
| MU | 2026-09-04 | trendline | 0.398 | 2026-09-10 | −3.85% | −3.85% |
| CORZ | 2026-08-03 | trendline | 0.644 | 2026-08-05 | −4.64% | −4.64% |
| ASML | 2026-03-24 | trendline | 0.950 | 2026-03-26 | −5.00% | −5.00% |
| SNDK | 2026-03-19 | dip | 0.946 | 2026-03-20 | −8.08% | −8.08% |
| NBIS | 2025-03-27 | dip | 0.730 | 2025-03-28 | −12.20% | −12.20% |
| WULF | 2023-10-06 | trendline | 0.424 | 2023-10-12 | −13.56% | −13.56% |
| IREN | 2025-12-01 | dip | 0.932 | 2025-12-02 | −15.20% | −15.20% |

Note the scores do not separate these winners from losers in-sample (the top-scored setups include −3.00% and −2.07%; the biggest winner scored 0.376) — consistent with #59's own honesty check that ranking the zone race did not identify more profitable trades under standing exits. The ranking's registered role was slot competition, which never occurred; nothing in this test upgrades or downgrades #59's verdict.

## Reading

Assembling the components does not rescue them. The gate-plus-confirmation funnel produces 19 trades in four years; the median trade loses; the total is carried by the same right tail (WULF, STX, ORCL) that carried #57's Arm A; the ranking layer had nothing to rank; and the grade-aware exit subtracts value exactly as it did in #60's standalone test. The drawdown bar passes only because the sleeve was barely invested. Against the registered bars the assembled swing layer FAILS in both variants and is not proposed. #33 remains the system of record (it is not part of this sleeve, per the registration), and the components that earned forward roles from their own tests (#59's ranking layer as a logged score, the dip entry's quality signal) continue to be judged by #56 forward on as-published data.

## Artefacts

- Script: `files/combined-swing-backtest/combined-swing-backtest-2026-11-11.py`
- Results: `files/combined-swing-backtest/results.json`
- Episodes: `files/combined-swing-backtest/episodes_X.csv`, `episodes_Y.csv`
- Daily equity: `files/combined-swing-backtest/equity_X.csv`, `equity_Y.csv`
- Full candidate funnel: `files/combined-swing-backtest/candidates.csv` (all 172 streaks with rankability, scores, confirmations, outcomes)
