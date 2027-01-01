# Test #177 amendment, January 1, 2027 — before any return on these companies is joined to any score

Ani directed Buddy to run this instead of waiting for Claude. Claude's two planned fixes
(Dec 31, before the limit) are adopted unchanged, plus the combo Ani asked for.
No price return of the 679 companies has been read against any score yet; the price
pull was still incomplete (417/679) when this was written.

## 1. The combo is added as one fixed version, with its own bar

The registered test tests per-share, a chart score, and avoiding a weekly downtrend
each alone. The combination Ani asked for is in no registration, so it is added now,
before data:

- **Combo = plain average of the two passing pieces' places that day:**
  piece 1 per-share **level** (exact figures, `test-171/per_share.py` measures) and
  piece 4 business **level** (exact figures, `test-172/business.py` measures:
  sales growth, margin, cash return, sales on assets, return on equity).
  Note: piece 4's *trend* told nothing (#172); its *level* met the bar weakly and
  then failed the smaller-company repeat (#174). The combo therefore uses the level,
  and this test is also piece 4's second repeat. Equal weight, no fitted weight,
  both pieces must be known for a company to be scored.
- Periods: 20 and 60 sessions. These are two more tries; the luck bar counts
  **all eight tries** (six registered + two combo).
- Bars, all needed for the same try, as registered: knows (order above zero,
  luck does as well in at most 2.5% counting all eight tries), knows in both
  halves, pays (best fifth beats worst fifth before costs in both halves;
  best fifth beats its list after 0.25% a side over the whole time).
- Shown, no bar: against QQQ, growth of best fifth / list / QQQ, each piece alone
  on this set (piece 1 alone is already registered try 1; piece 4 level alone is
  shown for reading the combo, not a ninth try and cannot pass).

## 2. Band rule fix

As registered, a company stays only while it trades $2–20M a day at $5 or more.
About half leave the band within a few years, which would end the test early
(Claude, Dec 31). Fix, before data: eligibility is judged **each formation date**
on the trailing 20 sessions' median dollar volume ($2–20M) and that day's
unadjusted close ($5 or more). A company that leaves can re-enter if it qualifies
again. At least 200 companies a week are needed, or the test stops there
(registered rule unchanged).

## 3. Mechanics fixed now

- Weekly formation dates, first on/after April 1, 2017, last with a full
  60-session forward window in the pulled prices. Score at close of formation
  day from filings public by then (known date rule of `figures.py`); bought at
  next session's close, as in #171/#172 (`after h` = sessions i+1 to i+1+h).
- Order: rank correlation of score place with forward return divided by trailing
  swing (60-session daily-return stdev), after sector/size/swing/beta cleaning
  as in `grade_model.clean` where inputs exist; t counts 13 weeks as one reading;
  luck by the sign-flip family method of `space.best_by_luck` over all eight tries.
- Money: overlapping weekly books of the best/worst fifth held h sessions,
  equal weight, renewed weekly; costs 0.25% a side on turnover for the
  after-costs bar (registered), also shown at 0.10% a side. List = all scored
  companies that week. QQQ from Yahoo adjusted close, same dates.
- Survivorship tilt as registered: Yahoo holds only companies that still trade;
  a miss close to the bar is reported as open.
- One run. No second setting. Nothing live; any live use needs Ani's yes.

## What follows

- Combo passes: first confirmed combination. It may be shown as information if
  Ani says yes; money follows only after it also beats QQQ in a further
  registered combination test (registered rule).
- Combo misses: pieces stay uncombined; no live change.
