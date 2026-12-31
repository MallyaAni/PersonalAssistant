# Test #154: when in the day to buy

Registered Dec 30, 2026, before any saving was read. Branch `claude/when-to-buy`. Author: Claude (lead). Asked for by Ani
on Dec 30: use the VWAP and EMA logs for intraday entries, test on unseen data, no waiting period.

## Question

She has decided to buy a stock today. Does any VWAP, EMA or level rule get her a better price than buying at the open?

Every rule buys once and always by 15:55. No rule can win by staying out, which is what flattered #147. Holding is the
same afterwards, so the price paid is the whole difference.

## Rules

They come from the live logs and alerts, which are the design data. Decisions use finished five-minute bars and buy at the
next bar's open. A **stretch** is 0.20 of the stock's typical daily range (ATR14), the live alert's number.

| Rule | Buys when | Otherwise | From |
|---|---|---|---|
| wait for VWAP | first bar closing at or below VWAP | 15:55 | #147 |
| dip | first bar closing a stretch below VWAP, before 11:30 | 11:30 | log #90 |
| dip+trend+level | the same, price above a rising 21-day average, and within half a daily range of yesterday's low or that average | 11:30 | live dip-buy alert |
| dip, then reclaim | after a dip, first bar closing back above VWAP | 15:55 (11:30 if no dip) | the alert's entry cue |
| do not chase | 10:00, unless price is a stretch above VWAP; then the first bar back at VWAP | 15:55 | log #87 |
| EMA turn | first 15-minute bar with the 9 EMA above the 21, both rising | 15:55 | #147 |
| level, then reclaim | after trading at yesterday's low, first bar closing above it and VWAP | 15:55 | #150 |
| 10:30 | the clock | | log #86 |
| close | 15:55 | | log #86 |
| gap rule | the open, or 15:55 if it opens a stretch above yesterday's close | | log #88 |

The live zones and the grade do not exist for unseen companies. Yesterday's low and the 21-day average stand in for the
zone. A grade version can only be described on board names, not proven.

## Samples

| | Data | Rules | Role |
|---|---|---|---|
| A | One-minute prices of 71 Nasdaq-100 companies, 103 days, July to December 2016 | all | unseen; can close a rule |
| B | Daily bars of about 900 ungraded companies a day, January 2010 to March 2017, including later failures | close, gap rule | unseen; can close a rule |
| C | Yahoo five-minute bars of 755 ungraded companies, last 60 days (`names.txt`) | all | unseen; decides |
| D | The same for 101 jumpy names like the board's (`lookalikes.txt`, typed before any price was read) | all | unseen; must agree |
| E | The board's own bars and logs | all | shaped the rules; can close one, never pass one |

Sample A has no volume. Its VWAP weights each five minutes by the usual share of the day's volume (30 stock-days of real
one-minute volume): price is on the same side of either line in 97% of bars. C and D carry real volume.
The free one-minute library that covers 1,253 stocks was not used: its terms allow research only, not trading.

## Primary number and bars

Saved against buying at the open, in typical daily ranges, averaged over stocks within a day, then over days. 0.02 is
0.10% on a stock that moves 5% a day. A second yardstick is the same clock times without looking: the day's average stock
at the bars the rule bought at.

A rule passes when, on C, all of these hold, and it was not closed on A or B and its saving on D is above zero:

1. at least 0.02 better than the open, t at least 2.0 (3.1 for the two clock rules);
2. better than the same clock times, t at least 3.1 (ten rules are tried);
3. above zero in both halves, in the jumpiest third of names, and without its five best days.

**Closed** when, on A or B, it saves nothing against the open or does no better than the same clock times.
A pass goes straight to Ani for a yes or no. There is no waiting period. A fail means buy at the open or whenever it suits.

## What to expect

At most one chance in ten that any rule passes. If prices moved at random inside the day, every rule would save exactly
zero on average, however it is built. Big companies are close to that. The size of the prize is limited too: even buying
at the day's exact low is a one-off gain on that purchase.

## Checks already done, on made-up data

Six random markets: no rule passed, largest t 2.5. A planted pull back to VWAP is found (t 15). Changing every price
after a rule's deciding bar changes no decision. Made-up Yahoo files, with a half day and empty bars, read back exactly.

## Files

`test-154/when_to_buy.py` (rules and score), `samples.py`, `open_or_close.py` (sample B), `pull_bars.py`, `check_samples.py`,
`names.txt`, `lookalikes.txt`, `hashes.json` (code and the hash of every buying bar on sample A).
