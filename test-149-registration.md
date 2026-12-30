# Test #149: insider cluster buying on ungraded companies

Registered 2026-12-29 (ET), before any insider signal was joined to a
return. Scorer and self-test locked with this page. Idea 7 of the grade
brainstorm (Claude, 2026-12-29). #146 sizing, #147 intraday timing, #148 tone masking.
Paper only; a result changes nothing live.

## Question
On US companies the system has never graded, do stocks where two or more
insiders bought on the open market within 30 days beat similar stocks over
the next 60 sessions, by enough to use?

## Two stages, one scorer
| | Stage 1 | Stage 2 |
|---|---|---|
| Entry dates | every 60 sessions, Aug 2011-Feb 2017 (from #145 rows) | 2006-2011 and Apr 2017-Sep 2022 |
| Data | SEC insider data sets + #145 stage-1 rows on hand | SEC insider data sets + price file keeping delisted companies |
| Can do | close the idea | pass or fail it |

Stage 1: t below 0.5 after cost = CLOSED, no stage-2 pull. Nothing is
bought without Ani's yes. Final verdict uses all dates together.

## Sample (frozen)
- Same universe as #145 stage 1: US-listed 10-Q/10-K filers, price $5+,
  median dollar volume $20M+, graded/shown names out
  (`test-145/graded_names.txt`). About 920 a date.
- Entry cohorts every 60 sessions (every third #145 date, from the first),
  so 60-session windows never overlap. Count dates, not rows.
- Buy at close of t, sell at close of t+60. Dividends count (rows ret60).
  A stock that stops trading keeps its last price and stays in.

## Signal (frozen)
From SEC Insider Transactions Data Sets (quarterly, from Jan 2006):
- Form 4 only (amendments 4/A dropped), non-derivative transactions,
  transaction code P (open-market purchase), acquired (A).
- Filing acceptance date in the 30 calendar days before entry date t
  (known at t-1 close; transaction date also before t).
- Flagged = 2 or more distinct reporting owners for that issuer in that
  window. Issuer matched to ticker by the filing's trading symbol.
- One flag per company per cohort; dollar size does not enter.

## Primary number
Per cohort: 60-session returns capped at +200%, residualised on beta and
volatility (same matching as #145), flagged mean minus whole-list mean,
in points per 60 sessions. Cost 0.20 points per cohort (0.10 in, 0.10
out). Primary = mean over cohorts after cost; t from cohorts.
Dumb baseline: holding the whole list (zero by construction), plus 1,000
worthless flags with the same flagged count per cohort.

## Bars (PASS = all, both stages together)
1. t at least 2.4.
2. At least 0.90 points per 60 sessions after cost (0.30 per 20).
3. Positive in each half and each stage alone.
4. At least 10 flagged names per cohort on average.
5. Positive also matched on size and momentum.
6. Positive with the single best flagged stock-cohort removed.
Otherwise FAIL: no useful edge if the 90% range tops out below 0.90,
else FAIL: not proven. Reported without a bar: 2.5x cost, rising/falling
market, flagged count distribution. None can rescue a failure.

## Kill rules
One run. No other insider definition, window, or horizon on these dates.
A closed/failed idea needs new dates and a new number. Routine vs
opportunistic insider splits are NOT tested here (that was the published
edge's form; this tests the plain cluster rule Ani asked for).

## What each result leads to
- Pass: proposal to Ani for an insider-cluster flag as a grade input or
  watchlist marker, shadow first.
- Closed/fail: no insider input; work stays on sizing and timing.

## Prediction on record
+1.2 points per 60 sessions after cost; 20% chance of a final pass.
Published opportunistic-insider edge was ~0.8 points/month (1986-2007);
halved for publication decay and diluted by routine buys, ~0.4/month.

## Known limits
Stage-1 universe misses companies gone before Mar 2015 (as #145).
Ticker-symbol matching can miss renamed issuers; misses only shrink the
flagged set, they cannot create a false flag from a different company
unless symbols were reused inside the 30-day window.
