# Test #127 results — per-ticker valuation metric

Window: 52 resets 2022-10-03..2026-10-27 (halves 26/26), 56 names (53 non-ETF), 2912 reset cells. Sleeve: EW A/A+, 7.5bp/side, fwd 20 sessions.
Control = old live C5-V3 from snapshot code (log TTM P/S vs sides+size, value weight 3). Candidate = registered trailing per-ticker metric, 0.80/1.25x group-median stance, JPM/NEE+ETFs neutral.

- Control: total +750.72%, maxDD -46.75%, period mean +4.91%, halves +4.43%/+5.40%, grades {'C': 2039, 'B': 449, 'A': 319, 'A+': 105}, A+ excess n=105 +5.23%, A/A+ excess n=424 +2.37%.
- Candidate: total +625.99%, maxDD -40.24%, period mean +4.46%, halves +5.86%/+3.06%, grades {'C': 1936, 'B': 474, 'A': 375, 'A+': 127}, A+ excess n=127 +4.45%, A/A+ excess n=502 +2.27%.
- Dumb baseline (universe EW): total +463.22%.
- Paired spread candidate-control: mean -0.46%/period, t=-0.454 (n=52); half1 mean +1.43% t=1.391 (n=26); half2 mean -2.35% t=-1.400 (n=26).
- Churn: 792 grade-diff cells of 2912, 426 A-status flips, 162 A+-status flips, 0 unattributed (counterfactual reproduces control exactly).
- Coverage: 1905/2756 = 69.12% finite (71.83% excl. JPM/NEE). Missing reasons: {'no_cap_shares_or_close': 310, 'no_net_debt_usd': 83, 'no_ttm_rev_usd': 33, 'ttm_ni_nonpositive': 145, 'no_ttm_ni_usd': 68, 'neutral_jpm_nee': 104, 'no_ttm_ebitda_usd': 108}.

## Bars
1. Return candidate > control: FAIL (+625.99% vs +750.72%).
2. MaxDD no worse by >2pp: PASS (-40.24% vs -46.75%, diff +6.51%).
3. Spread t > 0 both halves: FAIL (t1=1.391, t2=-1.400).
4. Churn attributable to value only: PASS (0 unattributed of 792).
5. Coverage >= 90%: FAIL (69.12% headline, 71.83% excl. JPM/NEE).

VERDICT: FAIL (formulation as registered; adoption is Ani's decision).

Per-ticker coverage and churn detail: summary.json.
