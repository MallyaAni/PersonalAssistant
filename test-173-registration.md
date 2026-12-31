# Test #173, piece 7: which exit helps on its own?

Registered December 31, 2026, by Claude. No table was looked at before this lock, on old years or new ones. The rules are the ones this project has used or proposed, not tuned. Free and local data, no options, nothing live.

## The question

An exit is worth something if the stock it sells does worse afterwards than the average stock. If it does not, the exit only costs trades. So exits are judged without any picking skill around them: every stock of the fair list (#170) is bought every week and held 60 sessions. A rule may sell it earlier, at the next close. The money then goes into the average stock of the same third by swing until the 60 sessions are over.

## Thirteen rules, two groups, 26 tries

| Kind | Rules |
|---|---|
| Chart line broken | close below the 9-day EMA; two closes in a row below the 21-day EMA; close below the 50-day average; below the 200-day average; week closes below the 21-week EMA |
| Loss limit | 8% under the purchase; 20% under the purchase |
| Trailing stop | 3 usual daily moves under the highest close since the purchase (about 2 ATR); 25% under it |
| Selling strength | 25% over the purchase; RSI (14) over 75 |
| The grade turns | scale of #169 falls into the lower half; letter falls to C |

- **Groups:** all stocks, and the jumpiest third, where Ani trades.
- A stock that stands on the selling side already on the day of the purchase is left alone. The rule is about breaking a line, not about being below it.
- **Cost:** 0.20% for each early sale and the purchase that replaces it.

## Data

- **Unseen:** April 2017 to September 2026 (last purchase with 60 sessions after it), fair list, about 700 companies a week. Of these rules only the EMA-21 and the scale exit were read there before, as parts of whole systems (#169).
- **Old years:** August 2011 to the end of 2016, about 950 companies a week, with the companies that failed. Not used for any choice here.
- **1995 to 2010:** large companies that still existed in 2017. Shown, no bar.

## Bars, all needed for the same rule and group

1. **Knows:** what the rule adds before costs is above zero, and luck does as well in at most 2.5% of cases, counting all 26 tries.
2. **Knows in both halves** of the unseen years.
3. **Pays:** above zero after costs over the whole time.
4. **Held before:** same sign on the old years.

## A known tilt against exits, measured

The unseen list holds only companies that still exist. Stocks that fell to nothing are missing, and those are the ones a stop would have saved. So the old years are run twice, with and without the failed companies. If the difference is as large as what the rules add or cost, the report says so.

## Shown beside it, no bar

An exit can also be there for the bad days. For every rule: the average result of the worst twentieth of all purchases, held, with the rule, and sold at random equally often. Only what beats random selling is the rule's own work. The rest could be had by owning less.

**My guess: 7%** that one of the 26 passes. In #169 the EMA-21 exit was the worst of five.

## What follows

- **Pass:** the rule becomes the exit of the combination.
- **Miss:** the combination sells by time and by its own score only. Stops stay what they are, a limit on a single loss, and the report says what they cost.
