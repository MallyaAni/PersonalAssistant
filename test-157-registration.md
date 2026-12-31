# Test #157: jumpy stocks that earn overnight and give it back by day

Registered Dec 30, 2026, before any opening price after December 8, 2017 was read. Branch `claude/open-price-tests`. Author:
Claude (lead). Runs on the same table as #156. No waiting period.

## Question

Among jumpy stocks, do the ones that make their gains overnight and hand them back by day lag the others over the next 20 sessions?
If so, that is a list of jumpy names not to own.

## Rule

- **Group:** the jumpiest third of the list, by 60-session swing.
- **Night minus day:** overnight gains less daytime gains over the last 63 sessions.
- **Night earners:** the fifth of the group with the most night minus day. A new set every week, acted on one session later, held 20.

## Where it comes from

Design data only (2001 to March 2017). It was the one signal of 29 whose long side was above zero in all four half-periods inside
jumpy stocks, and its other end was the stronger one. With the final code:

| Design data | Night earners against the group, per 20 sessions | Beyond market exposure | t |
|---|---|---|---|
| 2010 to Feb 2017, failed companies included | -0.33 | -0.45 | -1.9 |
| 2001 to 2008, companies that lived to 2017 | -0.38 | -0.42 | -1.2 |

Both are below the bars. It gets one shot because it costs nothing extra to run. A published study leans the other way
(Akbas, Boehmer, Jiang and Koch, 2022: a stronger tug of war between night and day predicts higher returns), with a different measure.

## Data

The table of #156, July 2017 to December 2026. Look-alikes are left out: they were chosen from memory in 2026, which would be hindsight here.
Companies that failed or were bought since 2017 are missing. Failed night earners would make the lag bigger, so a pass counts.

## Bars

1. Night earners lag the group by at least 0.25 points per 20 sessions beyond market exposure, t at least 2.4 in size.
2. They lag the group outright by at least 0.15.
3. Both halves, and without any one industry.
4. Worse than 99% of worthless picks.

**Kill:** any miss. Also reported: what a spread-out holder gains by dropping them, after cost (+0.03 on design data, so this
matters only for a book that is full of them).

**Predicted chance of a pass: 12%.**

## Checks on made-up data

Four random markets: none passed. A planted drag passes. Changing every later price changes no pick.

## Files

`test-157/night_earners.py`, `hashes.json`. Uses `test-155/leaders.py` and `worlds.py`.
