# Test #127 summary — per-ticker valuation metric (2026-12-15)

Registration: `../test-127-registration.md`. Audit:
`valuation-metric-audit-2026-12-15.md` (goal files). Code/results:
`run.py`, `summary.json`, `RESULTS.md` in this folder. Not committed
(parent handles commit). Dashboard/desk code untouched by this test.

## Verdict: FAIL (formulation as registered)

Window: 52 resets, 2022-10-03..2026-10-27, halves 26/26, 56 names
(53 non-ETF), 2,912 reset cells. Sleeve (house machinery, tests
#125/#126): equal-weight A/A+ at reset close, hold fwd 20 sessions,
7.5bp/side on turnover, cash if no A/A+.

| | Control (old live) | Candidate (registered) |
|---|---|---|
| Sleeve total (costed) | +750.72% | +625.99% |
| Max drawdown | -46.75% | -40.24% |
| Period mean | +4.91% | +4.46% |
| Half means | +4.43% / +5.40% | +5.86% / +3.06% |
| Grade cells C/B/A/A+ | 2039/449/319/105 | 1936/474/375/127 |
| A+ excess (n) | +5.23% (105) | +4.45% (127) |
| A/A+ excess (n) | +2.37% (424) | +2.27% (502) |

Dumb baseline (universe equal-weight, same periods): +463.22%.
Both arms beat it; candidate does not beat control.

## Bars

1. **Return — FAIL.** Candidate +625.99% vs control +750.72% costed.
2. **Drawdown — PASS.** Candidate -40.24% vs control -46.75%
   (6.51pp shallower, inside the 2pp allowance).
3. **Paired spread t both halves — FAIL.** Spread mean -0.46%/period,
   t=-0.454 (n=52); half 1 +1.43%/period t=+1.391 (n=26);
   half 2 -2.35%/period t=-1.400 (n=26). Sign flips by half.
4. **Churn attribution — PASS.** 792/2,912 grade-diff cells,
   426 A-status flips, 162 A+-status flips, 0 unattributed.
   Counterfactual check: candidate machinery with the control value
   stance reproduces control grades exactly; only the value stance
   differs between arms.
5. **Coverage — FAIL.** 1,905/2,756 = 69.12% of non-ETF name-resets
   have a finite candidate multiple (71.83% excluding JPM/NEE).
   JPM/NEE neutral in both arms (no external peers), counted as
   missing in the headline figure per the stricter reading.

## Why coverage fails (evidence, per-ticker detail in summary.json)

Missing 851 cells: neutral JPM/NEE 104; no cap (shares/close) 310;
TTM net income non-positive 145; no TTM EBITDA 108; no net debt 83;
no TTM net income (USD) 68; no TTM revenue (USD) 33.

- Trailing P/E is undefined for loss-makers: memory cycle
  (WDC 31/52, MU 16, STX 15 non-positive), COHR 22, CRDO 28,
  PLTR 14 (early). The audit proposed *forward* P/E; the registered
  trailing equivalent cannot score these name-resets. This is a
  formulation limit, not an extraction bug.
- EDGAR cache gaps: XOM file is the wrong entity ("ExxonMobil
  Holdings Corporation", facts only from 2026-08; cap missing 48/52);
  COP/CVX tag no OperatingIncomeLoss (EBITDA 0/52 each; energy group
  effectively SLB/EOG only, EOG grade differs in 52/52 resets);
  TSM shares only in dei EntityCommonStockSharesOutstanding (cap
  0/52; the house build_shares does not read dei); CLS/IREN EDGAR
  files start 2025 (cap missing 43/52 and 37/52); ASML net income
  EUR-only (0/52 under the USD-only rule; no PIT FX archive);
  NBIS 0/52 (cap 33 + TTM revenue 19 missing); CIFR net debt
  missing 43/52; CRWV/SNDK/ARM pre-IPO resets count as missing.
- Even excluding JPM/NEE and every extraction gap above, the
  non-positive-NI cells alone keep coverage under 90%. Bar 5 as
  registered is not reachable with trailing P/E + current EDGAR
  extraction; reaching it needs a new registration (e.g. forward
  paper track, EV/EBITDA fallback for loss-makers, dei shares,
  COP/CVX EBITDA definition, XOM CIK fix), not a post-hoc edit here.

## Control integrity / contamination

- Ani adopted the per-ticker metric live the same evening; the live
  `h3_paper_update.py` value analyst was edited at 23:29:22 UTC.
  Control code was snapshotted into this folder at 23:29:02 UTC,
  before that edit: `control_h3_paper_update_snapshot.py` (old log
  TTM P/S vs AI/software sides + size blend),
  `control_completed_grades_snapshot.py` (C5-V3, value weight 3,
  soft veto f/s/v, technical removed),
  `control_build_edgar_gate_snapshot.py`,
  `control_build_grades_snapshot_snapshot.py`, plus vendored tone
  modules under `vendor/`. `run.py` pre-seeds these in sys.modules
  and never imports the live value analyst; only data caches
  (prices, EDGAR, tone) are read live.
- Control reproduced exactly: CTRL match + stance check pass, and
  control sleeve/grades match test #125's published control
  (+750.8%, maxDD -46.7%, A+ n=105).
- **Live-vs-registered mismatch (flag for parent):** the live
  adoption I saw in the diff is not identical to the registered
  candidate: live uses split groups with anchors (staples/retail,
  payer anchored to pharma, ANET/CLS/ETN singletons anchored to the
  trio) and a rank-based stance (score -log(multiple/leave-one-out
  median) through opinion() top/bottom-30% + persist), whereas the
  registration specifies audit-table groups and absolute
  0.80x/1.25x median stance thresholds, which is what this test ran.
  This verdict therefore judges the registered formulation, not the
  exact live code. Live grades were not changed by this test;
  adoption/revert is Ani's decision.
- Note for commit: snapshot files are verbatim copies of goal-folder
  code (the h3 snapshot contains the house EDGAR User-Agent email
  string already used in that code). No holdings, site files, or
  keys are in this folder. Secret-scan before committing as usual.

## Interpretation limits

Universe is today's 56 names backfilled (survivorship inherited from
house machinery; AMZN/NFLX/CRWV/SNDK included pre-join/pre-IPO where
data exists). Candidate stance has no persistence smoothing (not
registered). Memory P/E at cycle extremes is the audit's known
caveat. Fail = this trailing formulation fails bars 1/3/5; it does
not prove the forward-metric version (paper/forward-only from
registration) would fail.
