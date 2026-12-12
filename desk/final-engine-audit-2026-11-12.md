# FINAL ENGINE — Phase-1 Pre-Run Audit (2026-11-12)

**Scope.** Certify, before any E1/E2 computation, that the implementation of the
final-engine pre-registration (experiment-register.md, "FINAL ENGINE —
PRE-REGISTRATION (FINAL, 2026-11-12)") is complete and faithful — Ani's 100%
standard; the #61 lesson is that an implementation gap must never masquerade as
a strategy verdict. **No E1/E2 result has been computed.** The engine script
(`final-engine-backtest-2026-11-12.py`) runs its mandatory controls only;
the verdict run is gated behind an explicit go that has not been given.

**Correction applied.** The registration governs over the original audit brief:
the universe is the **32-name overlap of #55/#57–#61**, trendlines are the
**#54/#57 point-in-time machinery** (not the dashboard's current-vintage zones
file), and #59 scores are the out-of-fold probabilities exactly as in #61 (no
pool extension). Work done under the original brief that the correction
superseded (trendline-snapshot regeneration to 96 names; a 94-name #59 feature
extension) is retained on disk under `final-engine-audit/`, is documented
below, and is **not** an engine input.

**Audit outcome: the implementation is certified faithful to the registration,
subject to five interpretation points (F1–F5, §E) that are flagged — not
silently resolved — for the go-decision. All mandatory controls pass.**

---

## A. Trendline coverage — VERIFIED (corrected scope: point-in-time machinery, 32 names)

The registered input is `trendline_state` (the #54/#57 machinery carried
verbatim through #59/#61): trailing 252 bars ending at t−1, 5-bar fractal
swing highs, major swings ≥20 sessions apart, calendar-day slope, broken iff a
later close exceeds the line.

- **Independent re-derivation** (separately coded from the construction spec —
  rolling-window fractal detection, vectorised break scan) vs the programme
  implementation on **1,714 sampled (name, session) pairs** (all #59 setup
  dates for the 32 names + every 25th window session + seeded randoms):
  **1,714/1,714 agree on state, both anchors, slope (to 1e-9), and the derived
  entry signal. Zero mismatches.**
- **No look-ahead:** on 256 sampled pairs, `trendline_state` output is
  byte-identical when the bar arrays are truncated to the first idx bars —
  the function provably sees only bars ≤ idx−1. **256/256 identical.**
- **Coverage:** every one of the 32 names has an ACTIVE descending trendline on
  at least some window sessions (range 33 sessions for NBIS, listing-bound, to
  285 for CIFR); **no name is structurally unusable.** State counts per name
  are in `final-engine-audit/pit_trendline_verification.json`. (25 of the 172
  streak starts have an active line on the start session itself; confirmations
  are evaluated across the whole 20-session window, per rule 2/3.)
- Superseded item from the original brief: the dashboard snapshot
  `zones_trendlines.json` was regenerated to 96 tickers and independently
  verified (188/188 anchors, 94/94 slopes/statuses/touches). It remains a
  dashboard artefact only — the registration explicitly excludes it as an
  engine input.

## B. Price coverage — VERIFIED (32 names)

- Every registered name has a bar on **100% of its in-window graded sessions**
  (32/32 names, zero gaps; `item_B_price_coverage_32` in the verification
  JSON). Pre-listing window sessions have no bars and no grades (ARM, CORZ,
  CRWV, NBIS, SNDK list mid-window) — not gaps.
- The price store itself was completed earlier in this audit (62 panel names
  filled from Yahoo after an Adj Close parity test: Close/High/Low identical
  to machine precision, Adj Close ≤4.7e-07 relative, on the overlapping
  span). For the 32 registered names the store is complete over the window.

## C. #59 scoring pool — VERIFIED (control C3, registered universe; no extension)

- Fold AUCs recomputed from the saved dataset
  (`ml-likelihood-desk/ml_likelihood_dataset.csv`): fold1 **0.857143** (n=25),
  fold2 **0.707386** (n=43), verdict fold **0.803409** (n=79) — exact matches
  to the published values, and re-verified a third time inside the engine
  script's control run.
- Frozen-model identity: refitting #59's exact fold configuration (RF 500,
  seed 59, train-median imputation) on the original labelled rows reproduces
  the saved out-of-fold probabilities with **max |Δ| = 0.0** on every scored
  row; features and labels re-derived independently match on all 160 labelled
  rows (0 mismatches). The score join in the engine is #61's verbatim join
  (asserted in-code: all 172 streaks matched on end date and length).
- The 94-name extension computed under the original brief (540 streaks, 497
  labelled, 473 scored) is **superseded by the correction** and is not used.
  Its certification work is what the paragraph above rests on.

## D. Historical guard calendar — VERIFIED

The implementation reads `h3-paper-trading/catalyst_calendar.json` (FOMC list
sourced from the Federal Reserve FOMC meeting calendar; elections list) and
applies **only** FOMC + elections (rule 8's amended scope).

- **External verification:** every in-window FOMC date was matched against the
  official calendar at federalreserve.gov/monetarypolicy/fomccalendars.htm
  (fetched 2026-11-12; decision day = second day of each meeting): the file's
  33 in-window FOMC dates agree with the official calendar **date for date**,
  and the 8-per-year cadence holds. The 3 elections (2022-11-08, 2024-11-05,
  2026-11-03) are the federal election Tuesdays (weekday-verified).
- **The 36 in-window guard dates the run will apply** (blocked = [5 trading
  days before, day of, 1 after] each, on the panel session grid):
  2022-11-02, 2022-11-08, 2022-12-14, 2023-02-01, 2023-03-22, 2023-05-03,
  2023-06-14, 2023-07-26, 2023-09-20, 2023-11-01, 2023-12-13, 2024-01-31,
  2024-03-20, 2024-05-01, 2024-06-12, 2024-07-31, 2024-09-18, 2024-11-05,
  2024-11-07, 2024-12-18, 2025-01-29, 2025-03-19, 2025-05-07, 2025-06-18,
  2025-07-30, 2025-09-17, 2025-10-29, 2025-12-10, 2026-01-28, 2026-03-18,
  2026-04-29, 2026-06-17, 2026-07-29, 2026-09-16, 2026-10-28, 2026-11-03
  (33 FOMC + 3 elections).
- **Flag (documentation only, not edited — live-system file):** the calendar
  file's own `guard_events` field and note still describe the pre-amendment
  scope including "earnings". Registration rule 8 governs; the engine reads
  only the `fomc` and `elections` fields, and earnings never block.

## E. Registration fidelity — IMPLEMENTED; controls pass; 5 flags for the go-decision

The implementation is `final-engine-backtest-2026-11-12.py`. Its portfolio
core is **new code** (no prior test ran this exact chassis — disclosed, not
hidden): every component inside it is either verbatim programme machinery
(#33 signal/accounting from #58; gate/streaks/score-join/trendlines/exits
from #61/#57; confluence/weekly/QQQ-gate semantics from
decisive-rotation-test-2026-11-07; #62 reconstruction as proven in #69; #66's
fold scheme from test-66), and the mandatory controls below validate every
piece that has a published reference.

### Rule-by-rule implementation map

| Rule | Where enforced | Machinery |
|---|---|---|
| 1 Regime at open; master switch; risk-off closes sleeve at that open | `simulate()` open step; `regime_e1` via Chassis33.build_signal; `regime_probs62()` | #33 rule verbatim (#58); E2 = stack69.reconstruct_regime_probs (reproduced #62's fold AUCs exactly in #69), ≥0.5, pre-2023-01-01 fallback to E1 (flag F5) |
| 2 Gate + 20-session window; downgrade doesn't close; one open window/name; lapse at 20 | `gate_streaks()` + `build_windows()` | streaks verbatim #61 (172 asserted); window layer new, follows the text literally |
| 3 Price entry at close; ALL standing conditions | `entry_conditions()` | TL_SIG verbatim #61 (trendline + volume legs); confluence ≥2, weekly-not-downtrend, QQQ gate per decisive-rotation (flags F1, F4); guard via rule 8 |
| 4 Max 5 × 20%; #59 ranks unblended, NO threshold; one/name; no re-entry in same streak | `simulate()` close step (entries before exits — #61's slot order) | scores = #61 join verbatim; re-entry per flag F3 |
| 5 Uncommitted capital in QQQ | target construction in `simulate()` | residual weight is always QQQ; the 8-name basket appears nowhere |
| 6 Standing price exits only; grade drops never exit; no 15% trim | `price_exit_hit` logic in `simulate()` close step | pivot_exit verbatim #61 + entry-line failure (flag F2); no grade-based exit exists in the file |
| 7 #63 overlay (reporting only) + trailing-vol earnings flag | `overlay63()`, `earnings_flag()` | reads ml-programme/daily-risk-series.csv (30,267 rows cover the 32 names in-window; gaps are pre-listing sessions; missing logs as null); earnings dates from data/earnings_dates.json (extended to all names in this audit), vol = trailing 20-session realised |
| 8 Catalyst guard (amended scope) | `guard_blocked()` | §D calendar; FOMC/elections only; blocked confirmations do not carry (a later session must re-satisfy rule 3 in full); blocked counts reported in the funnel |
| 9 #66 exit score (information only) | `score66()` + `day_features66()` | test-66's scheme replicated: FEATURES14, per-fold pruning |ρ|>0.9, logistic (its pre-stated selected class), folds F2023/F2024/F2025; score <0.40 days counted as shadow exits; machinery verified from saved artefacts (below) |
| 10 Costs 7.5 bps × Σ|Δweights| | `simulate()` open step + Chassis33.run_weights (C2) | #58 segment-accounting placement: cost factor between the overnight and intraday segments of the session where new weights first apply |

### Mandatory controls — ALL PASS (engine's own run, `final-engine-controls-2026-11-12.json`)

| Control | Got | Reference | Result |
|---|---|---|---|
| C1 #33 price-only, published window →2026-11-06 | **+1,017.81% / Sharpe 1.4330 / DD −36.21%** | +1,017.8% / 1.43 / −36.2% | PASS |
| C1 #33 price-only, engine window →2026-11-04 | **+1,078.89% / 1.4628 / −36.21%** | #58 in-run +1,078.9% / 1.46 / −36.2% | PASS |
| C2 costed #33, engine window (bar-2 comparator) | **+618.17% / Sharpe 1.2165 / DD −38.01%** (Σ session cost fractions 0.4953) | — (computed in-run, as registered) | COMPUTED |
| C3 #59 fold AUCs | **0.857143 / 0.707386 / 0.803409** | published, identical | PASS |
| Benchmarks, engine window | SPY +120.3% / QQQ +159.0% | #58 in-run reference | PASS |

Machinery extras verified in the same run: #66's saved walk-forward verdict
AUC recomputes to **0.77184** (published 0.772; static comparator 0.691 also
reproduced); #59 frozen-refit probability identity 0.0 (§C).

### Data-layer fix inside E (coverage only, no rule change)

Rule 1's regime exits execute **at the open**, but open prices existed only
for the 8 basket names + QQQ/SPY (`data/hybrid_ohlc`). Fetched the other 24
registered names from Yahoo into `final-engine-audit/engine_ohlc/` in the
cache's exact format (AdjOpen = Open × Adj Close / Close): Close parity vs
the price store is exact (≤2.2e-16 relative); pipeline probes reproduce the
stored AdjOpen for QQQ (≤5.4e-07) and IREN (≤3.3e-16). **Note:** ETN's Adj
Close vintage differs from the store's by up to 3.1e-03 relative on some
dates (a dividend restatement between fetches); segment returns are computed
within each name's own self-consistent series, and episode prices remain
close_adj per the registration, so the effect is confined to ETN
regime-exit execution prices at the ≤0.31% level on affected dates.

### Interpretation flags — flagged, not improvised (defaults = audit recommendations)

- **F1 — Rule 3 "QQQ above pivot/200-day".** The standing Buy definition
  (decisive-rotation, balanced_buy) gates QQQ on the **prior-day floor pivot
  only**; the 200-day leg appears only in that file's STRICT variant.
  Default `QQQ_GATE_MODE="standing"` (pivot). The literal reading (pivot AND
  QQQ > SMA200) is one switch away. **Needs the go-decision's confirmation.**
- **F2 — Rule 6 "with volume confirmation".** The standing exit machinery
  (#57/#61 `pivot_exit`, used by #60's comparisons) has **no volume leg**.
  Implemented as the machinery stands. Adding a volume condition would be an
  untested rule change wearing an audit's clothes — not done.
- **F3 — Rule 4 "no re-entry within the same grade streak"** is implemented
  as **one entry per window** (the #61 coupling unit the window replaces);
  a later streak's fresh window may re-enter the name.
- **F4 — "Volume > 20-day average"** uses the **prior 20 sessions excluding
  the current bar** (the #57/#61 TL_SIG convention), in both the standalone
  leg and the confluence leg. (Decisive-rotation's rolling mean includes the
  current bar; the difference is second-order but is recorded.)
- **F5 — E2 series alignment:** #62 probabilities are applied per session
  date exactly as in #62's own `wf_signal` (features are prior-close only,
  so the date-d probability is the open-of-d regime call). Pre-2023 fallback
  to E1 is as registered; any post-2023 missing date would also fall back
  and be counted (`e2_fallback_days` in the funnel) — none is expected, the
  reconstruction covers 2023-01-01 → 2026-11-04.

### Documentation inconsistencies in the register text (noted, not edited)

- The FINAL pre-registration section still contains the line "Status: DRAFT —
  the backtest runs only on Ani's go-ahead" beneath its FINAL header; the
  header and the adoption-call resolution block govern.
- The Excluded-by-name section calls TimesFM-3 "untested / still unrun"; it
  has since run and failed in substance (verdict logged 2026-11-12). It is
  excluded either way; no engine slot depends on it.

## F. Carried caveats (verbatim, per the registration)

- Desk grades are point-in-time recalculated replays, not as-published.
- The gate pool is the current Desk panel applied historically (survivorship
  caveat, shared with #57/#58/#61, so comparability holds).

---

## Final coverage numbers

- Universe: **32 names** (registered overlap) — trendline machinery verified
  on all 32; prices complete on 100% of graded sessions; #59 OOF scores
  joined for all **172 streaks** (147 rankable with scores, per #61's fold
  structure — setups in folds with no fittable model are unranked and
  ineligible, as registered); guard calendar: **36 in-window events**;
  open prices: 33/33 engine assets (QQQ + 32).
- Controls: **C1 PASS (both windows), C2 computed (+618.17%), C3 PASS.**

## What stands between here and the verdict run

1. The go-decision confirms (or flips) flags **F1–F5** — defaults above are
   the audit's recommendations.
2. The parent agent's explicit go. The engine then runs E1/E2 under the
   registration's bars with K1–K4 in force; the forward track additionally
   waits on the Desk nightly restart (K3 — grades are still frozen at
   2026-11-04).

## Artefacts

- `final-engine-backtest-2026-11-12.py` — the implementation (controls-only
  by default; E1/E2 gated).
- `final-engine-controls-2026-11-12.json` — the control run's full output.
- `final-engine-audit/` — `verify_trendlines.py` +
  `trendline_verification.json` (snapshot file, superseded scope),
  `verify_pit_trendlines.py` + `pit_trendline_verification.json` (item A/B),
  `fetch_prices.py` + `price_fetch_log.json` (item B store fill),
  `extend_ml59.py` + `ml59_extension_results.json` +
  `ml_likelihood_dataset_extended.csv` (item C certification; extension
  superseded), `fetch_engine_ohlc.py` + `ohlc_fetch_log.json` +
  `engine_ohlc/` (item E open prices), backups of the zones file and
  earnings dates as fetched.
