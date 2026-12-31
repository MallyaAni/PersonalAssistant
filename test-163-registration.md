# Test #163: is the dial's edge luck? The same rule on 14 markets abroad (registered December 31, 2026; Buddy pulls and runs)

**Question.** Does the rule of #162, with nothing changed, beat holding in markets nobody here has looked at?

## Why another test and not a softer bar

#162 beat holding QQQ by 2.5 points a year after costs, met five of six bars and missed the luck bar: above 95.0% of copies on wrong days, 97.5% needed.
That stays a miss, and QQQ is not asked again. A result that could be luck once in twenty is settled by new data, not by a new bar. The bar goes **up**, to 99%,
because a second question is being asked.

## The rule, unchanged

Own 1.5 of the market when it closes more than 1% above its 200-day average, 0.5 when more than 1% below. Decided at the close, done at the next one. 0.10% on what is traded,
1.5% a year on what is borrowed. The code imports all of it from test-162/market_dial.py (locked) and has no setting of its own.

## Data

Japan, Britain, Germany, France, Canada, Hong Kong, South Korea, Taiwan, Australia, Switzerland, the Netherlands, Singapore, Spain, Italy: the main index of each, daily closes, every
year Yahoo has. The list was fixed in #162 before any result. Price moves stand in for returns above bills, because dividends and bill rates were about the same size.

- A hole of more than 30 days: only what follows it is used. A move beyond 20% that the next day undoes is a bad print and is taken out.
- A market needs 15 years. Fewer than 12 markets, or fewer than six with eight years before 2000: stop, no verdict.

## Bars, all four needed

1. Ahead of holding in at least 70% of the markets.
2. Ahead of a steady share with the same swing in at least 70%. This is what separates timing from borrowing.
3. The average gain is above **99%** of 2,000 copies on wrong days. All markets are moved together, so common crises stay common.
4. The years **before 2000** alone, which share nothing with the QQQ test: on average ahead of holding and of a steady share.

## How good is this test?

| Made-up worlds of 14 markets | Passes all four |
|---|---|
| no pattern | 0 of 200 |
| pattern about half as strong as in the old US market | 85% |
| as strong as in the old US market | 96% |

So this one can tell. A miss would mean the edge abroad is less than half of the old one, or none.

**My guess before looking: 45%.** Studies I know in general terms say that trend rules made falls smaller in many countries. Whether this rule beats holding there after costs
I have not looked up, and no price of these markets has been read here.

## What follows

- **Pass:** the dial goes to Ani for a yes or no, together with the weak points of #162: it lost to QQQ over the nine years 2009 to 2017, its lead of 2009 came back only
  in 2022, and since 2009 the extra came from borrowing. No waiting period.
- **Any miss:** the dial is closed for good, on every market. The base stays plain QQQ.

## Run (about five minutes)

```
python3 test-163/world_check.py selftest
python3 test-162/pull_world.py --out test-163/world.csv.gz
git add test-163/world.csv.gz && git commit -m "Test #163: prices, before scoring"
python3 test-163/world_check.py run --data test-163/world.csv.gz --out test-163/results.json | tee test-163/run.txt
python3 test-162/market_dial.py funds --data test-163/world.csv.gz | tee test-163/funds.txt
```

The last line is a check without a verdict: Yahoo's QQQ against the frozen file, SPY beside the rule, and whether 75% QQQ with 25% TQQQ really cost what was assumed.
