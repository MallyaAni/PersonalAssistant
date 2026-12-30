# Claude's check of #147, #149 and #150 (2026-12-29)

**#147: the numbers are right, the PASS is not. Treat the level entry as not proven.**

Recomputed from `rows.csv`: +1.17 points against the open, t 3.7, 51% filled. Three problems:

| Fix | Level entry |
|---|---|
| As registered: against all the money at the open | +1.17, t 3.7 |
| Allow for five-day windows that overlap | t 2.6 |
| **Against the same share of money (51%) at the open** | **+0.28, t 0.9** |

- The board lost 1.83 points per five sessions in those weeks. The rule sat in cash half the time,
  and that is most of the gain.
- When the board rose (19 dates) the level entry cost 0.86. When it fell (35) it saved 2.28.
- On seven years and 900 ungraded companies a day the same rule earns +0.02 a trade (#152).

**#150: FAIL confirmed for all four conjunctions, but level alone does not stand either.** Against the
same share of money at the open: level + trend +0.05, + VWAP +0.15, + grade -0.02, all -0.06, none
above t 0.9. Test #152 replaces both.

**#149: CLOSED confirmed.** Recomputed from `rows-stage-1.csv.gz`: 23 cohorts, 549 flagged, -1.29 points
per 60 sessions, t -1.74, halves -0.54 and -1.97.

**For any later entry test:** compare with the same average share of money at the open, every day;
correct t for overlap; let board names and recent weeks kill a rule but never pass one.
