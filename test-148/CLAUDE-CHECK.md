# Claude's check of #148 (2026-12-29)

**The numbers are right: masking changes nothing, and tone has no positive edge. It is not a reversal signal either.**

Recomputed from `rows.csv`, 929 releases, 51 companies:

| Link between tone and the next 20 sessions | Original | Masked |
|---|---|---|
| All releases together, as reported | -0.10 | -0.11 |
| Inside each quarter (20 quarters) | -0.08, t -1.7 | -0.10, t -2.4 |
| Inside each month (40 months) | -0.03, t -0.6 | -0.04, t -1.2 |

- The reported t of -3 treats 929 releases as independent. They bunch in earnings seasons. Compared with other
  releases of the same month, most of the negative link is gone.
- So do not buy on good tone, and do not sell on it.
- The reader may still recognise a company from its figures. It no longer matters: there is no edge to explain.
- My amendment arrived after the run and is withdrawn.

**Consequence:** tone stays out of every backtest. With value (#145) and grade changes (#151) this leaves no part of
the grade with evidence behind it. As a proposal to Ani for the next formula version: zero weight for tone too.
