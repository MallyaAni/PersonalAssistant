# Test #148 result: tone masking

929/929 releases masked (company/product/executive names, dates, quarters)
and rescored with DeepSeek, same rubric/temperature as #46. 0 failures.

- Masked vs unmasked tone correlation: 0.955
- Event-level Spearman IC vs 20-session forward return (n=929):
  unmasked -0.097 (t -2.95), masked -0.110 (t -3.37)
- Guidance-only IC: unmasked -0.059, masked -0.059

Verdict: masking changes nothing — hindsight recognition of company/period
is not driving tone scores. BUT the event-level edge is negative in both
arms (bullish release tone -> worse next 20 sessions; priced-in/reversal),
so there is no positive edge on this metric for masking to remove.
This does NOT validate #46's panel IC (+0.031), which used a different
construction (daily cross-section with tone in force). Reconciling the two
constructions is required before tone carries weight in any backtest.
Rows: rows.csv for independent recompute.
