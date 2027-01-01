# Test #177: nothing passes on the never-looked-at companies

January 1, 2027, Buddy (Ani: do it instead of waiting for Claude).
Registration Dec 31, 2026 + amendment Jan 1, 2027 (committed before any return
was joined: combo added, band rule fixed). One run, nothing live.

## Plain words

- **The combo does not pass.** Per-share level + business level, equal weight:
  its best fifth grew 16.3%/yr (60 sessions, after 0.25%/side costs) against
  its list's 13.1% — but QQQ grew 20.0%, the ranking itself is ~zero
  (order +0.001, t 0.1), and the first half points the wrong way. Money
  without ranking, in one half only, is not evidence.
- **Piece 1 alone does not repeat here either** (order +0.002, t 0.2–0.3,
  first half negative). It passed once (#171 main list), not twice.
- **Piece 4 level alone** (shown, no bar): order +0.009, t 1.0/0.7. Weak.
- **Chart score** ranks best here (order +0.021 at 20 sessions, t 2.6, both
  halves) but luck does as well in 4.1% of cases counting all eight tries
  (bar 2.5%) and it does not pay after 0.25%/side costs. Not passed.
- **Avoid weekly downtrend (jumpy):** nothing (t 0.5 / -0.2).

## Sample, honestly

679 registered companies; Yahoo still has prices for only 417, usable 381
(262 delisted/not on Yahoo — the registered survivorship tilt, which works
against piece 1). 394 weekly formation dates, 2017-04-03 to 2025-06-12,
median 258 companies/week in the $2–20M/day, $5+ band; after mid-2025 fewer
than 200/week qualify, so the test stops there per its rule. Exact SEC
figures, filings public by formation day, bought next session.

## Numbers (order t, luck counting 8 tries; money pts/yr)

| Try | Order (t) | Luck | Halves | Best-worst | Best vs list after 0.25%/side | Best vs QQQ | Growth best/list/QQQ |
|---|---|---|---|---|---|---|---|
| Piece 1, 20 | +0.002 (0.3) | 83% | -0.010/+0.014 | +0.1 | -0.8 | -6.5 | 11.1/12.0/19.8 |
| Piece 1, 60 | +0.002 (0.2) | 84% | -0.021/+0.026 | +1.8 | +0.3 | -6.3 | 12.5/12.1/20.0 |
| Chart, 5 | +0.010 (2.4) | 6.3% | +0.011/+0.009 | +9.2 | -6.8 | -12.8 | 3.3/10.7/19.2 |
| Chart, 20 | +0.021 (2.6) | 4.1% | +0.021/+0.021 | +6.8 | -0.1 | -6.0 | 11.6/11.7/19.8 |
| Avoid, 20 | +0.007 (0.5) | 75% | -0.014/+0.026 | +1.2 | -2.1 | -5.8 | 10.4/12.6/19.8 |
| Avoid, 60 | -0.004 (-0.2) | 94% | -0.044/+0.033 | +1.8 | -2.2 | -6.1 | 11.2/13.7/20.0 |
| **Combo, 20** | +0.003 (0.4) | 79% | -0.005/+0.012 | +4.2 | +1.9 | -3.1 | 14.9/12.9/19.8 |
| **Combo, 60** | +0.001 (0.1) | 88% | -0.018/+0.020 | +4.7 | +2.8 | -2.9 | 16.3/13.1/20.0 |

Bars (all needed): knows luck ≤2.5%, knows both halves, best>worst both
halves, best beats list after costs. **No try meets them. Combo meets only
the after-costs money bar.**

## What follows (registered)

None passes: no piece of the grade is confirmed on this set, the combo is
not implemented live, and the work moves from picking stocks to how much of
the market to own (#164 dial decision, Ani's). A miss this far from the bar
is not "close" — survivorship does not rescue order ~0.

Files: `run177.py`, `run.txt`, `results.json`, `amendment-2027-01-01.md`.
Data outside repo: `~/test-177-work/`.

## Independent recheck (Jan 1, `recheck.py`)

Separate code path, raw Spearman with no sector/size/swing cleaning, filing
known-date asserted ≤ formation day on every date: combo order +0.019 (20)
and +0.026 (60), piece 1 +0.016/+0.024 — but first halves still negative
(combo -0.004/-0.013). The raw ranking is mostly exposure the cleaning
removes; either way the both-halves bar fails. Verdict unchanged.
