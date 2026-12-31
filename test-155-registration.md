# Test #155: buy the leaders when fear jumps in an uptrend

Registered Dec 30, 2026, before any return after March 2017 was read for picking stocks. Branch `claude/pick-leaders`.
Author: Claude (lead). First of the new offense ideas. No waiting period: an unseen pass goes to Ani for a yes or no.

## Question

When VIX jumps while the market is still in an uptrend, do the strongest stocks of the past year beat simply holding
the list over the next 20 sessions, after costs?

## Rule

- **Signal**, at the close: VIX is at least 1.10 times its ten-day average, and the list (equal money in every name) is
  above its 200-day average.
- **Buy** at the next close: the top fifth of the list by twelve-month return, the last month left out. Equal money.
- **Hold** 20 sessions. The next trade starts at the first signal after that. Trades never overlap.

## Where it comes from: design data only

Everything up to March 2017 is design data. On it I tried 29 price and volume signals over the whole list and inside its
jumpiest third (`test-155/design-search.csv`). **None paid on its long side in both 1995 to 2007 and 2010 to 2017.** Plain
leadership earned +0.46 points per 20 sessions in the first era and nothing in the second. Then I tried 11 market
conditions, five VIX thresholds, six ways to define a leader and six holding periods. Leaders after fear in an uptrend
was the most consistent: above zero in both eras at every threshold from 1.05 to 1.20 and every holding period from 5 to 60
sessions.

| Design data | Trades | Leaders less list, after 0.20 cost | t |
|---|---|---|---|
| 1996 to 2009, companies that lived to 2017 | 60 | +1.12 | 2.2 |
| 2010 to Feb 2017, failed companies included | 37 | +0.28 | 1.0 |

The edge shrinks over time, as published edges do. That is the main reason to expect a fail.

## Unseen data

`test-153/later-prices.npz`: 783 ungraded companies from the March 2017 list that still trade, July 2016 to December 2026. It
was used only for sizing tests, never for picking. The first trade needs a year of history, so trades start in July 2017.
VIX: public daily file, github.com/datasets/finance-vix, commit b9b45d9.

**Limits.** Companies that failed or were bought since 2017 are missing, and so are the 74 names on the board, some of
them the decade's biggest winners. Leaving winners out works against this rule. Test #137 looked at a cousin of the signal
(QQQ after VIX spikes) on these years, so the timing half is not fully fresh. The picking half is.

## Bars, all on the unseen years

1. Leaders beat the list by at least 0.40 points a trade after 0.20 points of cost, with t at least 2.0.
2. Above zero in both halves.
3. Above zero without its three best trades, and without any one industry.
4. Better than 97.5% of worthless picks on the same dates.

**Closed** if any bar is missed. Also reported, no bar: the same leaders on any uptrend day, random uptrend dates, and QQQ over the
same windows (Buddy adds the QQQ file). If it passes, Buddy repeats the run with the board names of March 2017 added before
Ani is asked.

**Predicted chance of a pass: 12%.**

## Checks on made-up data

Twelve random markets: none passed. A planted 2-point edge is found (t 5.1). Changing everything after a signal changes no
date and no pick.

## Files

`test-155/wobble.py` (rule, score, self-test), `worlds.py` (builds the price tables), `leaders.py` (engine of the design search),
`design-search.csv`, `hashes.json` (code, and the hash of every date and pick on the unseen years).
