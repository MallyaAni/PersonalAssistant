# Test #57 — Backtest of the #56 design (Desk-grade gate + price entry) on the exported Desk grade history

**Data honesty, first, as registered:** the Desk grade history used here is the desk's **"Recalculated grade" point-in-time replay under its current rules** (history vintage asof 2026-11-04) — it is **not** the grades as published at the time. Everything below is therefore evidence about the *design* (Desk gate + our price rules) running on recalculated inputs: one notch below true out-of-sample evidence. The forward test **#56 remains the confirmatory leg**; #57 does not replace it, and a PASS here would have been a proposal to Ani, not an adoption.

**Verdict: FAIL — no arm passes the registered bars.** Arm A (the design's core) fails 0/3 legs. Arm C (dip entry) fails 2/3, passing both per-episode quality legs on only 8 episodes. Arm D (zone entry) fails 0/3. Arm B (ML risk veto) was **not run — forward-only**, for the reason stated below. The descriptive grade-drop-exit comparison produced the one genuinely new signal in the test and is reported in its own section, unbarred, exactly as registered.

## Method (as pre-registered)

- **Window / prices:** 2022-10-03 → 2026-11-04; local `close_adj` prices, price-only, no costs. Episodes open at the cap are marked OPEN at that close and excluded from closed-episode statistics (none occurred — every arm closed out by the cap).
- **Panel validation:** `repo_panel_panel.json` — 94 names, 2,978 sessions 2015-01-02 → 2026-11-04, grade values ⊆ {A+, A, B, C}, policy `graded-equal-weight/5`, history asof 2026-11-04; 91,909 grade cells inside the window across the 32-name universe.
- **Universes:** Baseline/Arm A = 32 names with Desk grades + local prices (the #55 overlap). Arms C/D = the 21 of those 32 in the zones data cache (`build_zones_v2` tickers) — Arm C needs an Open column, which only that cache carries (data/prices has none); Arm D reuses the #39 zones machinery built on that cache.
- **Baseline:** #54's registered base signal verbatim — point-in-time active descending trendline (state from bars ≤ t−1; trailing 252; fractal pivots; major highs ≥20 sessions apart), entry at a close beyond the line with volume > the 20-session mean; exits at a floor-pivot support break or entry-line failure. (This baseline, on 32 names capped at 2026-11-04, is not numerically comparable to #54's 54-name V0 — only within-test comparisons are meaningful.)
- **Arm A:** baseline entries taken only when the Desk grade on the entry session is A/A+. **Arm C:** on a gated name, enter at the close of a session that opens down ≥5% vs the prior close and closes back above the prior close. **Arm D:** #39's v2 zone construction (daily pivots trailing 252 + weekly pivots for older structure + provisional pivots; 0.75×ATR clustering) inside the zones-validation tracked-band walk — a trade entry fires at the walk's own entry event (a close inside a live tracked support band approached from above) while the gate is open.
- **Bars (per arm vs baseline):** win rate ≥ baseline + 5pp; median episode > baseline median AND > 0; aggregate (sum of episode returns) ≥ baseline. C and D are judged against the baseline restricted to their own 21 names (the engine is per-name independent, so the restriction is exact); their legs against the full 32-name baseline were also computed and are identical in outcome.
- **Controls, both PASS:** (1) trendline-driver fidelity vs the builder's own code path — 23/23 tickers match (anchor dates exact; prices/slope within the builder's output rounding), as in #54; (2) identity — the Arm A engine with an always-true gate reproduces the baseline episode-for-episode. Arm A's 23 entries are an exact subset of the baseline's 234 entry dates: the gate acted as a pure filter on the same signal stream, so every comparison below is a clean subtraction.

**Operationalisations (stated, not hidden):** bars capped at 2026-11-04 for entries *and* exits in all arms; arms without an entry trendline (C, D) exit on the pivot leg alone — the trendline-failure leg has no referent there (in #54 the pivot leg was involved in 92% of exits); Arm D's walk records band entries without the reaction protocol's forward-window condition, which exists to score reactions, not to define entries; gate streaks are computed on the panel's global session grid, a missing grade breaking a streak.

## Headline results (closed episodes)

| Arm | Episodes | Win rate | Median | Mean | Sum (pp) | Bar |
|---|---|---|---|---|---|---|
| Baseline (32 names, ungated) | 234 | 46.2% | −0.53% | +1.90% | +445.6 | — |
| **A: gate + trendline entry** | 23 | 43.5% | −2.07% | +4.02% | +92.4 | **FAIL 0/3** |
| Baseline (matched 21 names) | 155 | 44.5% | −0.95% | +2.42% | +374.9 | — |
| **C: gate + dip entry** | 8 | 62.5% | +4.47% | +4.61% | +36.8 | **FAIL 2/3** |
| **D: gate + zone entry** | 38 | 28.9% | −2.52% | −0.89% | −33.8 | **FAIL 0/3** |
| B: gate + trendline + risk veto | — | — | — | — | — | **NOT RUN** |

## Arm by arm

**Arm A — FAIL, 0/3 legs.** Of 234 baseline signals, the gate blocked 211 and admitted 23 (14 names). The admitted set is *worse* per typical episode than the stream it filtered: win rate 43.5% vs 46.2% (bar: ≥51.2%), median −2.07% vs −0.53% (bar: above baseline and positive). Its mean is higher (+4.02% vs +1.90%) only because three right-tail episodes survived the gate (WULF +65.7%, ORCL +29.1%, STX +27.7%) — the same right-tail-carried shape as the baseline, with a worse middle. Aggregate +92.4pp vs +445.6pp fails on count alone and on quality. This is #54's mechanism repeating with the *Desk's* grades instead of the local ones: at the moment a descending trendline breaks, an A grade coincides with the *later*, more extended breaks, not the better ones — gating breaks by grade, from either grade source, selects against the early reversals that make the ungated stream work.

**Gate accounting (registered deliverable).** Across the 32 names there were **172 distinct A/A+ streaks** (gate-open episodes) in the window. **19 streaks (11%) ever produced an entry** — 23 entries total. **153 streaks were gated out: 150 ended with the grade dropping below A before price ever confirmed, and 3 were still open at the window end with no confirmation.** The gate is open far more often than the price rule confirms; the binding constraint in this design is the price entry, not the grade.

**Arm B — NOT RUN, forward-only (as the registration conditioned).** The veto needs a point-in-time *daily* P(drawdown worse than 15%) series. None exists: risk predictions live only at the 52 reset dates (`risk_model_rows.csv`) from models that `h3-paper-trading/risk_models_fitted.json` itself describes as "tune-trained only (forward window ends ≤ 2024-12-31)… No re-fit". Applying that frozen model to entries in Oct 2022 – Dec 2024 would judge them with a model trained on those same periods' outcomes — lookahead, exactly what the registration excludes — and its feature vector is sampled on the reset grid. Building a walk-forward daily refit model is a separate, unspecified test (the same basis on which #54 dropped its V3). In #56 the veto is instead handled by logging risk values forward at each gate event.

**Arm C — FAIL, 2/3 legs, on 8 episodes.** Dip signals fired 57 times while flat across the 21 names; the gate blocked 49; 8 entries resulted. Those 8 are the best per-episode set in the test — win 62.5% (bar ≥49.5% ✓), median +4.47% (bar: >−0.95% and >0 ✓), mean +4.61% — but their sum, +36.8pp, cannot reach the 155-episode baseline's +374.9pp, so the aggregate leg fails by construction of the registered bar (a *sum*, against an arm with ~19× fewer episodes). Honest reading: the gated dip entry's per-episode quality is genuinely promising and is the only arm whose typical episode makes money — but 8 episodes over four years is a small, fragile sample (STX +34.9% is one of them; IREN −15.2% and NBIS −12.2% were one-day pivot exits), and under the bars as registered it does not pass. The forward test #56 logs this exact entry form live, which is where a sample can accumulate without recalculated-grade doubt.

**Arm D — FAIL, 0/3 legs.** The tracked-band walk defined 3,708 support bands and produced 473 in-window band-entry events across the 21 names; the gate blocked 435, leaving 38 entries. They lost money: win 28.9%, median −2.52%, mean −0.89%, sum −33.8pp. The #39/#40 constructions failed their placebo bars as *reaction* predictors; used here as *trade entries* under the Desk gate they fail again, outright — closing into a support band, even in an A-graded name, was a losing entry in this window. The zones line stays closed.

## Descriptive: grade-drop exit vs price exit (Arm A's 23 entries, same entries both ways)

| Exit rule | Closed | Win rate | Median | Mean | Sum (pp) | Still open |
|---|---|---|---|---|---|---|
| Standing price exits (pivot / trendline) | 23 | 43.5% | −2.07% | +4.02% | +92.4 | 0 |
| Pure grade-drop exit (first close after Desk grade < A) | 21 | 52.4% | +2.10% | +10.65% | +223.7 | 2, marked −62.1 combined |

On closed episodes the grade-drop exit is better on every statistic — it holds through the hair-trigger pivot exits (mean hold 4.7 sessions under price exits) and lets the right tail run. The cost is visible in the two episodes it never closed: MU (entered 2026-09-04) and SNDK (entered 2026-09-04) never saw a grade drop through the cap and sat at **−21.8% and −40.4%** marks — the grade-drop exit has no stop, and an A that persists through a collapse is a trap. Counting the opens at their marks, the grade-drop total is +161.6pp vs the price exits' +92.4pp. This comparison was registered as descriptive only — **no bar was set for it, 23 entries is a small sample, and it is not a verdict** — but it is the one result in #57 that argues for a follow-up question (a grade-drop exit *with* a catastrophic price floor is a different rule from either tested here, and would need its own registration).

## Per-name callouts

- **ORCL:** baseline 6 episodes (win 16.7%, sum +19.3pp); Arm A kept 3 (win 33.3%, mean +7.75%, sum +23.3pp — including the +29.09% Sep-2025 runner). Not in the 21-name zones universe → no C/D episodes by construction.
- **CRWV:** baseline 3 episodes (sum +16.2pp, as in #54). Arm A: **zero entries** — none of its breaks landed on a Desk-A session. Arm C: none. Arm D: 3 episodes, sum **−16.5pp**. Neither grade source's timing traded CRWV well anywhere in this programme (#55: Desk −48.8%, local −62.6% as pure grade timers); here the ungated price signal was its only profitable treatment.
- **IREN:** baseline 11 episodes (win 36.4%, sum +40.2pp). Arm A: **zero entries** — the Desk graded IREN A for stretches of the window (#55 counted 78 A sessions), yet none of its 11 trendline breaks fell on an A day; the gate and the signal simply never coincided. Arm C: 1 episode, **−15.2%** (gated dip 2025-12-01, pivot exit the next session). Arm D: 2 episodes, sum −9.7pp.
- **MU:** baseline 5 (sum +11.2pp); Arm A 2 (win 50%, sum +10.2pp); Arm D 7 (win 14.3%, sum −25.1pp). Also one of the two grade-drop-exit traps (−21.8% open mark).
- **NVDA:** baseline 5 (sum +2.1pp); Arm A 2 (sum +0.04pp); Arm D 9 (win 44.4%, sum +28.4pp — the only callout name where the zone arm made money).

## What this does and does not settle

#57 settles the *backtest* form of the #56 design on recalculated Desk grades: gating this trendline-break entry by an A/A+ grade — the desk's or ours — does not improve it, and zone entries under the gate lose. It does not touch the Desk grades' demonstrated competence elsewhere (ranking at resets, #46; the better typical standalone trade, #55), and it does not pre-judge #56 forward, whose inputs are true point-in-time grades rather than a replay. The two live threads worth carrying forward are both already registered there: Arm C's dip entry (promising per-episode, starved of sample) and the risk-veto logging. The grade-drop-exit observation is new and unregistered as a rule — it goes to Ani as a question, not a change.

## Artefacts

- Script: `desk-gate-backtest-2026-11-11.py` (controls: builder fidelity 23/23 PASS; always-true-gate identity PASS; panel validation PASS).
- Outputs: `desk-gate-backtest/` — `results.json`, `baseline_episodes.csv` (234), `armA_episodes.csv` (23), `armC_episodes.csv` (8), `armD_episodes.csv` (38), `armA_gradedrop_episodes.csv` (23), `gate_streaks.csv` (172).
