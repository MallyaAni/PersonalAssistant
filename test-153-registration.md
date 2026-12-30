# Test #153: sizing by risk after 2017, and linked stocks as one holding

Registered 2026-12-29 (ET) by Claude as lead. Code is locked before any price after March
2017 was pulled and before any return of idea B was read. Paper only. A result changes nothing
live; it produces a proposal that Ani accepts or rejects.

## Questions

**A. Does Test #146 hold on later dates?** It passed on 2009 to 2017, mostly a rising market. Its
registration asks for a repeat before the rule can drive anything. April 2017 to December 2026 has
three real falls: late 2018, early 2020 and all of 2022.

**B. Should stocks that move together count as one holding?** Equal-risk sizing looks at one stock at
a time, so six miners at equal risk are still one bet.

## The rules (frozen; exact form in `test-153/shared_risk.py`)

- **A:** the rule of #146, unchanged: size by the inverse of 60-session daily volatility.
- **B:** take the market's part out of each stock's last 120 sessions. Join stocks into groups, closest
  first, while the average remaining correlation between two groups is at least 0.30. Each group gets
  the same risk. Inside a group, sizes follow rule A.

I chose 0.30 from forecasts alone: random pairs sit near 0.02, tight groups near 0.40. A milder rule that
only evens out each stock's share of total risk moved 5% of the money, so I dropped it.

## Sample

| | Stage 1 | Stage 2 |
|---|---|---|
| Ideas | B | A and B |
| Dates | 97, July 2009 to March 2017 | about 120, April 2017 to December 2026 |
| Prices | the public archive of #145 | Yahoo, free, pulled by Buddy after this lock |
| Can do | close B | pass or fail both |

- Stage 2 names are fixed now: the 1,347 ungraded companies on the archive's liquid list in its last year
  (`test-153/names.txt`). Nobody picks them knowing what came later.
- **Yahoo drops companies that no longer trade.** That would spoil a test of picking stocks. Here both
  sides hold the same stocks, and losing failed companies flatters wild stocks, which works against both
  rules. So a pass counts. A failure is "not proven".
- A name stays only if its January to March 2017 returns match the archive, so a reused ticker cannot slip in.
- Baskets, trading day, 20-session windows and costs as in #146. For B the baskets hold five linked stocks
  and three others, 500 a date; also two linked groups of four, uneven starting sizes, and random stocks.

## Bars

**A, on the later dates alone:** the five bars of #146, unchanged.

**B, against the sizes of rule A:**

1. Bad windows (worst 5%) at least 5% smaller, 95% range below one.
2. Return no more than 0.10 points per 20 sessions lower.
3. Extra over selling a slice of everything, with its 95% range above zero.
4. Extra positive in both halves of the dates.
5. Extra positive for two groups and for uneven starts, and random baskets not more than 2% worse.

Stage 1 closes B if bad windows are not smaller or the extra is not positive. Otherwise B goes to stage 2,
where all five bars must hold on the later dates alone. No other link, window or horizon on these dates.

## What each result leads to (proposals to Ani)

- A passes: the equal-risk size stays on the dashboard, and a trim rule may be designed and tested.
- A fails: the display stays information, marked "not confirmed after 2017".
- B passes: the display counts linked holdings as one.
- B is closed or fails: linked holdings are only pointed out in words.

## Prediction on record

A: bad windows about 9% smaller, extra +0.08; 55% to pass. B: bad windows about 3% smaller; 15% to pass.
By forecast alone, B takes the linked five from 62% to 41% of the money but cuts total risk only 2%.

## Checks done before the lock

- `python3 test-153/selftest.py`: 9 checks. Grouping equals a plain version, groups carry equal risk, six
  linked stocks count as one of three, and the loader handles splits, dividends and wrong companies.
- `test-153/check_lookahead.py`: scrambling the archive from a cut date on moved no earlier decision.
- The one-day moves beyond 40% in the new prices are written to `big-moves.csv`. If one is a data error it is
  corrected, listed and disclosed, and the run repeated.

## Known limits

- Stage 2 loses more names each year. By 2026 only survivors of nine years are left.
- Ticker changes since 2017 look like disappearances.
- Taxes are left out.

## Who does what

1. **Claude:** stage 1 of B, now.
2. **Buddy:** pull the prices (about 1,350 requests, free) and run stage 2:

```
python3 test-153/pull_prices.py --names test-153/names.txt --out ~/later-prices
python3 test-153/shared_risk.py later --archive pystock-data \
    --sic cik-mapping/assets/cik_ticker.csv --prices ~/later-prices --out test-153
```

   Commit `results-later.json`, `big-moves.csv` and `later-prices.npz`, not the raw files.
3. **Claude:** recompute from `later-prices.npz`.

Locked files and the hash of every stage 1 decision: `test-153/hashes.json`.
