# Final Engine backtest — E1 vs E2 (run 2026-11-12, under the FINAL pre-registration)

**VERDICT: ENGINE FAILS (K2) — neither variant passes bars 1–5. No variant is selected; no forward track starts; #33 plain hybrid remains system of record. No parameter was re-tuned.**

Window: 2022-10-03 → 2026-11-04 (engine window, 1,026 sessions). Universe: the 32-name overlap of #55/#57–#61, as registered. Headline figures are COSTED (7.5 bps × Σ|Δweights|); price-only alongside.

**Caveat (carried, as in #57–#61):** the Desk grades are the desk's "Recalculated grade" point-in-time replay under current rules, NOT as-published — results are design evidence one notch below true out-of-sample.

## Implementation map — the five confirmed defaults (Buddy as lead) + disclosures

- **F1** Rule 3's "QQQ above pivot/200-day" = the standing Buy definition: prior-day floor pivot only (`QQQ_GATE_MODE = "standing"`; the SMA200 leg exists only in the code's unselected "literal" mode).
- **F2** Rule 6 exits carry NO volume-confirmation leg — the standing #57/#61 exit machinery (`pivot_exit` + entry-trendline failure) has none; adding one would be an untested rule change.
- **F3** "No re-entry within the same streak" = one entry per window (the #61 coupling unit); a later streak's fresh window may re-enter.
- **F4** Volume average = prior 20 sessions EXCLUDING the current bar (#57/#61 convention), in both the trendline-signal leg and the confluence leg.
- **F5** #62 probabilities applied per session date exactly as in #62's own `wf_signal` (prior-close features); pre-2023-01-01 E2 falls back to the #33 rule regime.
- Rules 1–10 otherwise as registered: regime = master switch (risk-off closes the sleeve at that open); 20-session window from each A/A+ streak start, surviving downgrades; #59 out-of-fold scores rank unblended with NO threshold; max 5 × 20%; uncommitted capital in QQQ; grade drops never exit; #63/#66 overlays logged only; catalyst guard = FOMC + elections only, [−5, 0, +1] sessions.
- **Run disclosure:** the first invocation passed all controls, then crashed in the E2 adapter (`regime_probs62()` mishandled `stack69.reconstruct_regime_probs()`'s `(Series, verification)` tuple return). The adapter was repaired to unpack the tuple and ASSERT the #62 fold-AUC verification (repaired run: F23 0.479771 / VAL 0.530535 / VERDICT 0.521046, abs_diff 0.0). No rule, threshold, or bar was touched, and the repaired run re-ran and re-passed every control in-run before any engine figure was produced. All figures below are from the repaired run.

## Controls (mandatory — all PASS in-run)

| Control | Result |
|---|---|
| C1 #33 price-only, published window (→2026-11-06) | **+1,017.81% / Sharpe 1.4330 / maxDD −36.21%** vs published +1,017.8% / 1.43 / −36.2% ✓ |
| C1 #33 price-only, engine window | **+1,078.89% / 1.4628 / −36.21%** vs #58 in-run +1,078.9% / 1.46 / −36.2% ✓ |
| C2 costed #33, engine window (bar-2 comparator) | **+618.17% / Sharpe 1.2165 / maxDD −38.01%** (cost drag 49.5pp of return factor) |
| C3 #59 fold AUCs | test2023 **0.857143**, test2024 **0.707386**, test2025+ **0.803409** — exact reproduction ✓ |
| Benchmarks (engine window, in-run) | SPY **+120.30%** (Sharpe 1.3204, DD −18.76%), QQQ **+159.03%** (Sharpe 1.2166, DD −22.77%) — match #58 references ✓ |
| E2 input certification | #62 walk-forward reconstruction reproduces its published fold AUCs exactly (abs_diff 0.0, all folds) ✓ |

## Headline results (costed; price-only in parentheses)

| Variant | Total return | Sharpe | Max DD | vs QQQ +159.03% | vs SPY +120.30% | vs costed #33 +618.17% |
|---|---|---|---|---|---|---|
| **E1** (#33 rules regime) | **+159.03%** (+159.03%) | 1.2166 | −22.77% | +0.00pp | +38.7pp | **−459.1pp** |
| **E2** (#62 model regime @0.5) | **+158.53%** (+158.84%) | 1.2131 | −22.77% | −0.5pp | +38.2pp | **−459.6pp** |

E2's cost drag was 0.31pp; E1's was 0.00pp — because **E1 never held a single position** (see funnel). E1's equity curve is QQQ's own (price-only totals agree to 13 significant figures); its nominal bar-1 "pass" is an arithmetic identity (a 1e-7 rounding difference in the strict-> comparison), not performance, and is recorded as such.

## Sub-periods (costed total return; benchmarks in-run)

| Period | E1 | E2 | SPY | QQQ | E1 beats both | E2 beats both |
|---|---|---|---|---|---|---|
| G1 2022-10-03–2023-12-29 | +51.11% | +51.11% | +32.22% | +51.11% | No (= QQQ) | No (= QQQ) |
| G2 2024-01-02–2025-10-24 | +52.16% | +50.18% | +45.58% | +52.16% | Yes (ties QQQ at print precision; strictly above in-run) | No |
| G3 2025-10-27–2026-11-04 | +12.66% | +13.92% | +14.45% | +12.66% | No | No |

## Bars (per variant)

| Bar | E1 | E2 |
|---|---|---|
| 1 Headline (> QQQ and > SPY) | nominal pass — identity artifact (never traded) | **FAIL** (+158.53% < QQQ) |
| 2 Justifies existing (> costed #33 +618.17%) | **FAIL** (−459.1pp) | **FAIL** (−459.6pp) |
| 3 Consistency (≥2 of 3 sub-periods beat both) | **FAIL** (1 of 3, G2 only, on a tie) | **FAIL** (0 of 3) |
| 4 Sharpe guardrail (≥ SPY 1.3204) | **FAIL** (1.2166) | **FAIL** (1.2131) |
| 5 Drawdown (Ani's relative rule) | PASS (−22.77% ≥ −40%) | PASS (−22.77% ≥ −40%) |
| **Overall** | **FAIL** | **FAIL** |

Variant selection per the registered rule: neither passes → no candidate. **Engine FAILS under K2.**

## Funnel (bar 6 — mandatory reporting)

| Stage | E1 | E2 |
|---|---|---|
| Desk A/A+ streaks | 172 | 172 |
| Windows opened (one per streak, no stacking) | 140 | 140 |
| Rankable windows (#59 OOF score present) | 119 | 119 |
| Confirmations (rule-3 price conditions met in-window, regime on) | **0** | **3** |
| Guard-blocked first confirmations | 1 | 0 |
| Windows lapsed unconfirmed | 140 | 137 |
| Episodes closed | 0 | 3 |
| Win rate / median / mean per closed episode | — | 66.7% / +0.73% / +3.03% (n=3 — no evidential weight) |
| Exit mix | — | 3 of 3 regime exits (100%); 0 price exits |
| Time in market | 0.0% | 0.68% |
| Max concurrent positions | 0 | 2 |
| #66 shadow-exit days | 0 | 0 |
| E2 fallback days (post-2023, prob missing) | — | 0 |

E2's three episodes: GOOGL 2025-04-24 → 2025-05-01 (+0.7%, regime), ETN 2026-07-31 → 2026-08-04 (+8.4%, regime), CORZ 2026-08-03 → 2026-08-04 (−0.0%, regime) — each admitted on a day #62's model was risk-on while #33's rules were risk-off, and each closed by the next regime flip. Net E2 sleeve contribution ≈ −0.5pp vs sitting in QQQ.

## Attribution — why the funnel starved (diagnostic, read-only; changed nothing)

The zero-entry outcome was NOT taken at face value. Three checks (script: `final-engine-diagnostic-2026-11-12.py`, details in the results JSON):

1. **Known-signal recovery:** the engine's trendline leg (TL_SIG) is TRUE on 16 of #61's 19 published episode entry days — the machinery sees the signals it is supposed to see. TL_SIG's base rate is 265 of 35,556 (ticker, bar) pairs.
2. **Leg decomposition** over the 2,380 rankable window-days: trendline leg fires 15 days; confluence ≥2 on 1,674; weekly-ok on 2,101; QQQ gate on 1,406; all price legs jointly on 10 days; jointly + E1 regime-on on **1 day** — which was catalyst-guard-blocked (the funnel's single guard block). E1's zero is arithmetic, not a crash.
3. **The lag is the story:** 131 of 147 rankable streaks eventually see a full price-rule day, but the **median lag from streak start is 111 sessions**; only **9.9%** confirm within the registered 20-session window (29.8% within 60). #61's own entries show the same distribution (10 of 19 within 20 sessions; the rest at lags 21–298). The window fixed #61's coupling only for the fastest decile of confirmations. Of #61's 10 in-window entries, 6 more fell on #33-regime risk-off days and were removed by the master switch; one more (ORCL 2025-09-08) died on the weekly-not-downtrend leg with the regime on.

So the engine failed the way #57 and #61 failed, one level up: the grade gate and price confirmation live on different clocks (grades lead by weeks-to-months; the median confirmation arrives ~5 months after the streak opens), and every registered coupling tried — grade-open-at-confirmation (#57/#61), a 20-session window (this registration) — starves the funnel before the regime switch is even consulted. This formulation is closed by K2; any re-coupling (e.g., a window anchored to something other than streak start, or no regime master switch over sleeve positions) is a NEW pre-registered formulation, not a repair of this one.

## Consequences (per the registration)

- #33 plain hybrid remains system of record; #59 keeps its ranking role inside #56 forward; #63/#66 remain display overlays.
- No forward paper track (it required a backtest PASS **and** Ani's adoption).
- Components return to their standalone roles. The Desk-nightly restart (K3) remains independently worth doing for the dashboard/#56, but no longer gates an engine forward track.

Files: `final-engine-backtest-2026-11-12.py` (implementation + the disclosed adapter repair), `final-engine-backtest-2026-11-12-results.json` (full results incl. diagnostics block), `final-engine-diagnostic-2026-11-12.py` (attribution), `final-engine-audit-2026-11-12.md` (pre-run audit), `final-engine-controls-2026-11-12.json` (controls).
