# Combined-engine backtest — PREP (2026-12-07)

**Status: PREP ONLY.** Prepared at Ani's direction (voice, 2026-12-07: combine all proven components into the strongest single system; run a BACKTEST, not walk-forward; if a backtest cannot be run, he wants to go live immediately — that branch is Ani's decision and nothing in this document acts on it). No backtest has been run under this prep. No live rule, grade logic, decision level, or alert has been changed.

---

## 1. The existing final-engine pre-registration (document of record)

- **Location:** `files/experiment-register.md`, section "FINAL ENGINE — PRE-REGISTRATION (FINAL, 2026-11-12)", lines 682–743 (roadmap at lines 676–680). **No standalone draft file exists** — the draft's text was incorporated into the FINAL registration unchanged ("All three match the draft as written, so no rule text changes"), so the register section is the draft of record.
- **Pre-run audit:** `files/final-engine-audit-2026-11-12.md` (implementation certified faithful; controls C1–C3 PASS before any engine figure).
- **Backtest report:** `files/final-engine-backtest-2026-11-12.md`; results `files/final-engine-backtest-2026-11-12-results.json`; harness `files/final-engine-backtest-2026-11-12.py`.

**Engine spec as drafted (one paragraph).** ONE engine from PASSING components only. Pool/gate: Desk grades — a 20-session entry window opens at the first session of each Desk A/A+ streak and survives a downgrade inside the window (**the #61 fix**, rule 2). Entry: standing price Buy conditions only (close beyond the name's ACTIVE descending trendline + volume + ≥2 confirmations + weekly not downtrend + QQQ gate + catalyst guard), evaluated while a window is open and the regime is risk-on. Ranking/slots: max 5 concurrent positions × 20% of $10,000 notional, filled by **test #59's out-of-fold score, unblended, no threshold** (ranking only — #69 proved blending dilutes it). Uncommitted capital in QQQ. Exits: standing price rules only (floor-pivot/support break or entry-trendline failure) plus the regime exit; grade drops never exit. #63 daily risk series and #66 daily exit score are logged overlays only — no veto, no sizing, no trigger. Catalyst guard: FOMC/elections/major policy events only, [−5, 0, +1] sessions. Costs 7.5 bps × Σ|Δweights|; headline figures costed.

**The two arms (the only difference is who calls the regime):**
- **E1:** #33's three frozen rules call the regime — risk-on iff QQQ adjusted open gap ≥ 0.00% AND VIX prior close < 25.0 with 1-day change ≤ +10% AND QQQ prior close above its 21 EMA.
- **E2:** #62's gradient-boosting regime model calls it, at its registered 0.5 probability threshold (walk-forward probability series; sessions before 2023-01-01 fall back to E1's rules).

Variant selection was fixed in advance: a variant is a candidate only if it passes bars 1–5; if both pass, the higher total return wins (within 10pp, E1); if neither passes, the engine FAILS (K2).

---

## 2. The three flagged calls — exact wording as written

The registration's bar 5 and resolution note refer to "the draft." The three calls, verbatim from the register:

**(a) Risk-off sleeve handling.** Draft rule 1: *"On a risk-off day the engine holds 100% QQQ, takes no entries, and any open sleeve positions are closed at that open (regime exit — the regime is the master switch, as in #33's chassis; regime exits are counted separately in the report so truncation, if it binds, is attributable)."* Resolution note: *"(1) Regime is the master switch — a risk-off day closes open sleeve positions at that open (NOT at technical zones or EMAs; the standing price exits govern non-regime exits only)."*
Options as framed: close open sleeve positions **at that open** (regime = master switch) vs let the standing price exits govern (no regime exit).

**(b) Arm C exclusion.** Resolution note: *"(2) Arm C dip entries are EXCLUDED — price-confirmed setups only; #56 forward remains their route back."* Excluded-by-name entry: *"Dip entries (#57 Arm C failed the aggregate leg at n=8; #64's flush-recovery model is a verified idea-failure — Arm C's forward evidence accrues in #56 and a future registration may revisit it on that evidence, not before)."*
Options as framed: exclude dip entries (price-confirmed setups only) vs include Arm C.

**(c) "Far outweighing" fixed at 5:1.** Ani's original words (gate amendment, 2026-11-11): extra drawdown beyond the old bar is acceptable *"as long as the return or the gains are far outweighing the change in the drawdown."* Draft bar 5 operationalisation: *"maxDD ≥ −40% passes outright (−40% is the reference point, not a wall). Beyond −40%, the leg passes only if the variant's excess total return over costed #33 (C2) is at least 5× the drawdown excess beyond 40pp — the draft's fixed reading of 'gains far outweighing the change in the drawdown' (Ani's own first application, #62, accepted +249pp for +10.9pp, ≈23×; 5× is set well inside her demonstrated acceptance, and it is stated here so the run cannot renegotiate it)."*
Options as framed: fix the multiple at **5:1** vs leave "far outweighing" qualitative.

**⚠️ Record discrepancy — read before relying on any "pending rulings" framing.** The register does NOT leave these three calls open. Its adoption-call resolution (2026-11-12, voice) records: *"the three flagged calls were put to Ani twice; she deferred them to Buddy under the lead mandate ('as the lead you gotta make your best decision on this'; 'Again, it's your call'). Buddy's decisions, now part of the registration: (1)… (2)… (3)… All three match the draft as written."* The backtest then ran under that FINAL registration and FAILED (see §4). The three calls are reproduced verbatim above so Ani can rule on them himself for any NEW combined formulation — but as a matter of record they were decided on 2026-11-12, and the Nov 12 engine is closed under its own K2 ("Any re-coupling is a NEW pre-registered formulation"). A combined engine built to Ani's 2026-12-07 direction is therefore a new registration, not a re-run of this one.

---

## 3. Data inventory — point-in-time status

Standard window in all prior engine work: **2022-10-03 → 2026-11-04** (the Desk panel end).

| Input | Source on disk | Coverage | Point-in-time status |
|---|---|---|---|
| Desk grade panel (Nov 12 engine's gate input) | `files/repo-grade-ingestion/incoming/` panel ("Recalculated grade" replay) | Window to 2026-11-04; **frozen** — Desk nightly export halted (registration K3) | Clean as used in Nov 12: a point-in-time replay under current rules — design evidence "one notch below true out-of-sample" (carried caveat, #57–#61). NOT as-published grades. |
| Completed-grades history (local C5-V3/DeepSeek) | `files/grades_completed_history_deepseek.json` | 53 resets, 2022-10-03 → 2026-11-24, 54 names; append-extended by the PM snapshot pickup | History-stamped per reset; tone aligned point-in-time by filed/published dates (completed_grades.py). Clean for reset-grid use. |
| Daily grades history | `files/h3-paper-trading/grade_actions_daily.json` | 1,047 sessions, 2022-10-03 → 2026-12-03 (stale since the Dec 4 AMZN/NFLX fidelity-gate stop) | Point-in-time BY CONSTRUCTION (file asserts per-session information cutoffs) but **recomputed wholesale each run, not append-only frozen** — history could shift if panels/tone are ever revised. Usable; flag the recomputation risk. |
| #59 out-of-fold scores | `files/ml-likelihood-desk/ml_likelihood_dataset.csv` | 160 labelled setups, folds as published | Clean — walk-forward, each setup scored by a model trained only on earlier data; fold AUCs reproduce exactly (C3). |
| #63 daily risk series | `files/ml-programme/daily-risk-series.csv` | 52,861 rows, 54 names, walk-forward | Clean (point-in-time by construction). Overlay/logging role only. |
| #62 regime probability series | Reconstructed in-run by the harness via #69's machinery | From 2023-01-01 (E1 fallback before) | Clean — reconstruction reproduces #62's published fold AUCs exactly (abs_diff 0.0). |
| #33/#72 regime inputs (QQQ OHLC, VIX) | `files/data/hybrid_ohlc/` (the #33 cache, incl. opens), `files/data/vix_close.csv` | Prices 2022-01-03 → 2026-11-06 | Clean — regime is a deterministic function of prior-close/open data; this is exactly how the #33/#71/#72 backtests already ran. |
| Daily bars (universe) | `files/data/prices/` (119 tickers, close_adj) | 2022-01-03 → 2026-11-06 | Clean for close-based rules. |
| Trendline / pivot machinery | In-harness (#54/#57 `trendline_state`, bars ≤ t−1) | Whole window | Clean — independently re-derived 1,714/1,714 and proven look-ahead-free 256/256 in the Nov 12 audit. This is the as-of price-structure input the Nov 12 engine used **instead of** the zones file. |
| **Zones (dashboard file)** | `files/zones_trendlines.json` | **Current vintage only** (rebuilt daily; Dec 7 episode-method rebuild) | **LOOK-AHEAD if used for past dates.** The builder has **no as-of mode** (its only date stamp is `bars[-1]`), and per-session vintages were never snapshotted (two stray backups only: 2026-11-12 and the Dec 7 pre-fix file). A combined backtest needing zones must either rebuild zones as-of each session from truncated bars (new engineering, needs its own verification) or do without zones, as Nov 12 did. |
| **Trend state (#84)** | `files/trend-state/trend_state_history.csv` | **2026-11-27 → 2026-12-07 only** (logging era) | The CSV does NOT cover the backtest window. BUT trend state is a deterministic function of daily bars (close vs SMA200 + Kaufman ER20), so it is **recomputable point-in-time for the whole window** from `data/prices`. Clean if recomputed; the CSV alone is not a backtest input. |
| **VWAP 1m bars** | Yahoo chart API via #81's `fetch_1m` (paged 6-day windows) | **~30 days back from fetch date only** — no local 1m archive exists (only derived event logs: #77/#78/#81/#87/#90 CSVs) | **Cannot support a full-window backtest.** The VWAP timing layer (TAKE PROFIT / DIP BUY) is backtestable only over roughly the last month, or not at all for 2022–2026. Over the standard window it must be excluded from the backtest and judged forward-only, or the window must shrink — a registration decision, not a data fix. |
| Catalyst guard calendar | `files/h3-paper-trading/catalyst_calendar.json` + audit-matched FOMC calendar | Window | Clean (matched the official FOMC calendar date-for-date in the Nov 12 audit). |

**Net:** every close-based input the Nov 12 engine used still exists, frozen or recomputable, point-in-time clean in the same sense as the Nov 12 run. The two inputs that are NOT clean as-is are the dashboard zones file (current-vintage only) and 1m bars (no archive beyond ~30 days).

---

## 4. The Nov 12 harness — what it computed, why it failed, what is reusable

**Harness:** `files/final-engine-backtest-2026-11-12.py` (1,082 lines). It computed, in-run and in order: controls C1 (#33 plain hybrid reproduced price-only on both windows: +1,017.81% published / +1,078.89% engine window), C2 (costed #33 twin: **+618.17%**, Sharpe 1.2165, DD −38.01%), C3 (#59 fold AUCs 0.857143 / 0.707386 / 0.803409, exact), in-run SPY/QQQ benchmarks (SPY +120.30%, QQQ +159.03%), the E2 input certification (#62 reconstruction, abs_diff 0.0), then E1 and E2 over 1,026 sessions with the full funnel report (bar 6).

**Verdict: ENGINE FAILS (K2) — neither variant passed bars 1–5.** E1 +159.03% costed (Sharpe 1.2166, DD −22.77%); E2 +158.53% (1.2131, −22.77%) vs costed #33 +618.17%. E1 **never held a position** (0 confirmations — its equity curve is QQQ's to 13 significant figures; its nominal bar-1 pass is an arithmetic identity). E2 took 3 episodes (GOOGL +0.7%, ETN +8.4%, CORZ −0.0%; all regime exits; n=3 carries no evidential weight).

**Why it failed — a funnel failure, verified not assumed** (diagnostic: `files/final-engine-diagnostic-2026-11-12.py`): 172 streaks → 140 windows → 119 rankable → E1 0 / E2 3 confirmations. The trendline leg reproduces #61's entry signal on 16 of its 19 published entry days (the machinery sees real signals), but over 2,380 rankable window-days the price legs jointly fire on only 10 days, and jointly with E1-regime-on on exactly 1 (guard-blocked). Structural cause: **the median lag from streak start to a full price-rule day is 111 sessions — only 9.9% of rankable streaks confirm inside the registered 20-session window** (29.8% within 60) — and 6 of #61's 10 in-window entries fell on #33-regime risk-off days and were removed by the master switch. The grade gate and price confirmation live on different clocks. Per K2 the formulation is closed; no parameter was re-tuned.

**Reusable for a combined version:**
- The whole control block (C1–C3 + benchmarks) — unchanged, and mandatory: a failed control stops any new run.
- The #33 chassis (regime from `data/hybrid_ohlc` + `vix_close.csv`, weight application, cost convention, sub-period stats).
- The gate-streak → 20-session window builder (the #61 fix), `trendline_state` point-in-time machinery, entry-condition and pivot-exit code, catalyst-guard calendar check, funnel reporting.
- The E2 adapter (#62 walk-forward reconstruction with its fold-AUC assertion).
- The #63/#66 overlay logging code (reporting only).

**Not in the harness (new work for a combined version):** the #72 subsector-rotation regime (its runner lives in the #72 test scripts, not here); risk-transfer rules (live since Dec 6; no backtest implementation exists); VWAP timing (no 1m data path — see §3); dashboard zones (deliberately excluded in Nov 12 in favour of the trendline machinery).

---

## 5. PROPOSED pass bar for a combined-engine backtest — **PROPOSED, NOT ADOPTED**

Mirroring the Nov 12 bars 1–5, extended so the combined engine must justify existing next to BOTH of its parents (the Nov 12 engine only had to beat #33; the combined engine's parents are #33 and the live #72 system of record):

1. **Headline (dumb baselines):** costed total return > QQQ buy-and-hold AND > SPY buy-and-hold over the window, benchmarks recomputed in-run.
2. **Justifies existing (both parents):** costed total return > costed #33 (C2 twin) AND > costed #72, each reproduced in-run on the same window.
3. **Consistency:** beats SPY AND QQQ in ≥ 2 of the 3 standing sub-periods (G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24, G3 2025-10-27–2026-11-04).
4. **Sharpe guardrail:** Sharpe ≥ SPY's in-run Sharpe (guardrail, never the headline).
5. **Drawdown (Ani's relative rule, at the 5:1 fixing):** maxDD ≥ −40% passes outright; beyond −40%, the leg passes only if excess total return over the stronger parent is at least 5× the drawdown excess beyond 40pp.
6. **Funnel honesty (reporting requirement):** full funnel with counts at every stage, per-episode stats, time-in-market, regime-exit share — a pass or fail must be attributable, as Nov 12's was.
7. **Controls kill (K1 mirror):** any control failure (#33 reproduction, #72 reproduction, #59 fold reproduction, benchmark match) stops the run with no verdict.

This bar is a proposal for the new registration. It adopts nothing; Ani (or Buddy as lead, at Ani's direction) fixes it when the combined formulation is registered.

---

## 6. Feasibility verdict

**A point-in-time-clean backtest of a combined engine IS feasible** over the standard window (2022-10-03 → 2026-11-04) for every close-based layer — regime (#33 rules, #62 model, or #72 rotation), grade gate, #59 ranking, price-structure entries/exits, #63/#66 overlays — reusing the Nov 12 harness and its controls, with two hard limits:

1. **The VWAP intraday timing layer cannot be backtested over the window.** Yahoo serves ~30 days of 1m bars and no local archive exists. Options, all registration decisions: exclude VWAP timing from the backtest (it stays a live execution-timing overlay, judged on its forward logs #80/#87/#90), or run a separate short-window intraday study. Feeding today's VWAP-derived state into past dates is not possible and must not be simulated.
2. **Dashboard zones cannot be used as-is.** Current-vintage only, no as-of mode, no stored vintages. Either rebuild zones as-of from truncated daily bars (new engineering requiring Nov 12-style verification before any figure is read) or keep the Nov 12 solution — point-in-time trendline/pivot machinery, no zones file.

Two further conditions, from the record rather than the data: (i) any combined coupling that differs from the Nov 12 rules — a #72 regime caller, risk-transfer rules inside the engine, a longer entry window, Arm C in or out on new terms — is a **new pre-registered formulation**; the Nov 12 registration is closed under K2 and cannot be re-run with tweaks. (ii) The three calls in §2 are reproduced verbatim for Ani to rule on for the new formulation; the new registration should record his rulings (or his delegation) before it runs, so the run cannot renegotiate them.

**The go-live-immediately branch is Ani's decision and is not acted on in this prep.**
