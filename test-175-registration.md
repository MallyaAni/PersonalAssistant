# Test #175, piece 2: a technical analyst that sees the turn before the cross

Registered December 31, 2026, by Claude. Asked for by Ani (15:44 and 15:45). Only the study years were looked at (main list, August 2011 to February 2017). Free and local data, no options, nothing live. What is measured, and how: `test-175/analysis-rules.md`, written before the first table.

## What the study years said (`test-175/old-years.txt`)

1. **The cross can be seen coming.** Of 2,771 weekly crosses of the 21 under the 50, 90% were announced a week or more before, 78% two weeks or more, the middle one three weeks. After a warning 66% crossed within 8 weeks, without one 4%.
2. **Seeing it early did not pay.** Stocks with an announced cross did what the average stock did (+0.2 points a year, t 0.1). Fresh crosses: -3.1 (t -0.8).
3. **What is late carries the little there is.** The order of the 9, 21 and 50 on the month chart +0.012 at 5 sessions (t 1.7), on the week chart +0.007. Every early reading (curve, closing gaps, speed) points slightly the wrong way, t -1 to -1.8.
4. **The state matters more than the event.** Jumpy stocks that stand below in the week chart (21 under 50) lagged by 5 points a year (t -2.4). With all nine lines down: -10 to -12 (t -1.0 to -1.8).
5. **Selling on a cross** added between 0.0 and +0.4 points a year before costs, t 1.5 at best.

No frame was turned round and no reading dropped: nothing reached t -2 at 20 sessions.

## Three questions, 92 tries

| Question | Tries |
|---|---|
| **Does a score rank stocks?** Lines on day, week, month, all. Early on day, week, month, all. Alignment 0 to 9. Learned | 10 scores x 5, 10, 20, 60 sessions = 40 |
| **Avoid or enter?** Week 21 under 50, newly under, announced; day newly under; all lines down. And the four mirror images for buying | 9 groups x all and jumpy x 20 and 60 sessions = 36 |
| **Sell on it?** Day 9/21 and 21/50, week 9/21 and 21/50, month 9/21, both announced crosses, day and week together | 8 rules x all and jumpy = 16 |

The learned score is a ridge regression on 28 price readings, trained each January on 1998 to 2010, the study years and the main list up to then. The smaller companies are never trained on.

## Data

- **Judge:** main list, April 2017 to November 2026, about 700 companies a week. #169 read trend, EMA distance, RSI and support there. Never crosses, alignment, slope, curve or gaps.
- **Repeat 1:** smaller companies, April 2012 to February 2017, failed ones included. Nothing about charts was ever read there.
- **Repeat 2:** large companies, 1998 to 2010, only those that still existed in 2017. #170 read three chart scores there.
- **Volume and VWAP** are shown on the two repeat sets. The main list has no volume here after 2017.

## Bars, all needed

1. **Knows** on the main list: luck does as well in at most 0.8% of cases. That is a third of 2.5%, because there are three questions. All tries of a question are counted.
2. **Knows in both halves.**
3. **Pays:** scores: best fifth beats worst fifth in both halves, and beats its list after costs. Exits: above zero after costs. Avoiding costs nothing, so there it is not asked.
4. **Held before:** same sign on the study years.
5. **It repeats:** same sign on both repeat sets.

**The main list tilts against "avoid":** companies that fell to nothing are missing since 2017. So a miss there with a clear yes on repeat 1 would be reported as open, not as closed.

**My guesses:** a score passes 8%, an avoid rule 12%, an entry 2%, an exit 2%.

## What follows

- **Whatever passes** goes into the combination with a weight set by its evidence (order times certainty on all sets), swept from 0 to 100%, never by hand.
- **Nothing passes:** the weight of the technical part in the final grade is zero, and the charts stay on the page as a picture. The announced cross may still be shown as a fact ("the 21 will cross the 50 in about three weeks if this goes on"), because that part works.
