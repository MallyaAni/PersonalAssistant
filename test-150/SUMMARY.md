# Test #150 results — conjunction entry vs level alone

Registration locked before run (8fd7284c). Same #147 dataset/method:
3,510 stock-dates, 65 tickers, 54 dates, missed fills = cash counted,
0.05% cost, +5-session horizon. Level baseline replicates #147:
+1.173pp vs open, t 3.69, fill 51.1%.

Bar to beat level: diff vs level > +0.20pp AND date-clustered t >= 2
AND both halves positive. **No conjunction arm passes.**

| Arm | Fill % | Diff vs level pp | t | Half1 | Half2 | Filled-only vs level | Verdict |
|---|---|---|---|---|---|---|---|
| Level+15m trend-change | 32.5 | +0.113 | 0.65 | +0.304 | -0.078 | -0.837 | FAIL |
| Level+VWAP reclaim | 41.5 | +0.047 | 0.45 | +0.262 | -0.167 | -0.330 | FAIL |
| Level+grade A/A+ | 9.9 | +0.454 | 1.18 | +0.915 | -0.008 | 0.000 | FAIL |
| Level+all | 6.2 | +0.479 | 1.15 | +1.012 | -0.055 | -1.030 | FAIL |

Read: confirmations buy later/higher (filled-only diffs negative) and
their small full-sample gain is avoided exposure in a falling window,
concentrated in half 1; half 2 is zero/negative for every arm. Grade
gate gain is likewise selection-into-cash, not better entries (same
fill price by construction; A/A+ subset n=685, fill 50.8%), and grade
backfill carries tone/survivorship contamination.

Conclusion: on this dataset level-alone is not beaten by trend, VWAP
reclaim, grade, or all conjunctions. That does not prove level-alone
is intelligent/sufficient — one phase, board names, ~54 dates. It
means these conjunctions, as defined, add no proven value; any live
entry rule still needs shadow/unseen confirmation. Rows: rows.csv.
