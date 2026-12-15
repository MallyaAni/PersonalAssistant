# Test #127 registration — per-ticker valuation metric (2026-12-15)

Question: does replacing the live value analyst (log trailing P/S vs AI/software
"sides", 23/56 names neutral) with an economically-matched metric per ticker
improve grades vs the live baseline, with no hindsight?

Audit: valuation-metric-audit-2026-12-15.md (goal files). Live grades/rules
unchanged until verdict + Ani adoption.

## Arms (one change only: value analyst)
- Control: live C5-V3 exactly (value = log TTM P/S vs sides + size blend, weight 3).
- Candidate: value stance from proposed metric vs proposed peer-group median
  (audit table), stance +1 <=0.80x median, -1 >=1.25x, else 0; same weight 3,
  same veto, same other analysts.
- Historical leg uses trailing equivalents only (P/E TTM, EV/TTM EBITDA,
  EV/TTM sales for neoclouds) from EDGAR filed-date facts — forward consensus
  has no point-in-time archive and must not be backfilled from today.
- Forward-metric version runs paper/forward-only from registration date.

## Universe / sample
All 56 graded tickers; ETFs neutral both arms. Report n names, n resets,
n grade-change cells per arm; split halves by time; no name dropped for
missing EBITDA without logging coverage per ticker.

## Bars (pre-registered, all must pass)
1. Candidate sleeve return > control (costed, same reset cadence/sizing).
2. Candidate max drawdown no worse than control by >2pp.
3. Paired per-reset spread t > 0 in both halves (sign consistency).
4. Grade churn explained: every A/A+ change attributable to value stance only.
5. Coverage: >=90% of non-ETF name-resets have a finite candidate multiple;
   JPM/NEE external peers fixed in advance or neutral in both arms.

## Failure handling
Fail = formulation fails, not "right metric is wrong"; report which leg bound.
No threshold/peer/group edits after seeing results; any edit = new registration.
