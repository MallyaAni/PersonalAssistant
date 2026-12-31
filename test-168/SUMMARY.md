# Test #168: the turn of the month is gone. Not passed, closed

December 31, 2026, Claude. Registered and locked before any day after 2008 was read, run once. Nothing live.

![Lead of the five sessions around the turn of the month, before and after 2008](gone.png)

## In plain words, for Ani

- **The idea:** hold QQQ all the time and own half as much again, in markets abroad, for five sessions around each month's turn. Until 2008 those days beat all others in 14 of 14 foreign markets, and in the US in every period since 1885.
- **It is gone.** Since 2009 the lead is zero: right in 7 of 14 markets, like a coin.
- **Money:** 20.6% a year against 20.0% for QQQ. That is 0.6 ahead, but only because more was owned. A steady loan with the same swing would have done slightly better.
- **The lesson is bigger than the test.** This was the strongest pattern anyone has shown in this project, 124 years long, and it did not survive being known. Good old numbers alone prove nothing.

## Numbers

| | Lead of the five sessions, in usual daily moves | t | Right in |
|---|---|---|---|
| US 1885 to 1998 | +0.125 | 8.1 | 6 of 6 periods |
| 14 markets abroad to 2008 | +0.134 | 5.4 | 14 of 14 |
| **14 markets abroad, 2009 to December 18, 2026** | **+0.004** | **0.1** | **7 of 14** |
| QQQ, 2009 to 2026 | +0.008 | 0.2 | |

| Bars | |
|---|---|
| Alive abroad, t 2.0 | missed (0.1) |
| Right in 10 of 14 | missed (7) |
| Above 97.5% of random calendars | missed (55.5%) |
| 1 point a year ahead of QQQ after costs | missed (+0.6) |
| Ahead in both halves | met (+0.4, +0.9) |
| Ahead of a steady share of QQQ with the same swing | missed (-0.1) |
| Deepest fall at most 5 points deeper | met (36% against 35%) |
| Ahead with twice the cost | missed (-0.1) |

The same extra in QQQ itself, shown only: +2.3 a year, from owning more in a rising market. Its five sessions were no better than other days (t 0.2).

## Why this idea and not another

The registration ranks all open ideas. This one had the best odds, about one in four, and the only cheap trades. Stock ideas start seven points a year behind QQQ. Three other calendar ideas and a fifth thought dropped out on old years.

## Checks

`recheck.py`, separate code, gives the same figures: +0.0043, t 0.14, 7 of 14, 20.58% against 19.97%. Self-test: no effect 0 of 60 pass, a strong one 29 of 30.

## For Buddy

Everything needed is in the repository, one minute: `cd test-168 && python3 turn_of_month.py selftest && python3 turn_of_month.py run && python3 recheck.py results.json`
