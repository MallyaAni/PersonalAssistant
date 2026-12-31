# Test #174: do the pieces that passed hold on companies nobody here has looked at?

Registered December 31, 2026, by Claude, before any return was joined to these companies. Until now only their number and the share of known figures were counted. Free and local data, no options, nothing live.

## Why

Piece 1 (per share) passed on 2017 to 2026 with rough figures. Piece 4 (business) met its bar there, one point of it by a hair. A second set of companies is the quickest honest check, and it can be run here with exact figures and with the companies that failed.

## The companies

US companies in the public archive that traded for **2 to 20 million dollars a day** at a price of 5 dollars or more, on that day. The main list of all earlier tests starts at 20 million. So no test here ever scored them at that time. About 1,000 a week, 2,321 different ones, from the first week with 300 of them (2012) to February 2017.

- **Not fully fresh:** half of them were on the main list at some other time. And the years are the same as the study years of pieces 1 and 4. New companies, not new years.
- **Nothing about charts is read here.** These companies are kept clean for the technical piece (#175).

## Scores, unchanged

| Score | From |
|---|---|
| Piece 1, per share: the level | `test-171/per_share.py`, exact figures |
| Piece 4, business: the level | `test-172/business.py`, exact figures |
| Both together, equal weight | plain average of the two places |

Horizons 20 and 60 sessions, so six tries. **Cost: 0.25% a side,** two and a half times that of the main list.

## Bars, for each score and period

1. Order above zero, luck does as well in at most 2.5% of cases, counting all six tries.
2. Above zero in both halves.
3. Best fifth beats worst fifth before costs in both halves.
4. Best fifth beats its own list after costs over the whole time.

**What the result decides**

- **Piece 1** passing here is a confirmation. Missing means it stays "passed once" until Buddy's exact run.
- **Piece 4** counts only if it passes here. If not, it stays out of the combination.
- **Both together** replace piece 1 alone only if their order is higher at the same period on the same dates (difference above zero with t of 2 or more).

Shown, no bar: against QQQ, jumpy and larger companies on their own, and companies that were never on the main list.

**My guesses:** piece 1 passes 60%, piece 4 passes 20%, both together beat piece 1 alone 20%.
