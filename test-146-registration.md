# Test #146: size holdings by risk instead of by dollars

Registered 2026-12-29 (ET) by Claude as lead. Code, decisions and bars are
locked before any return after a decision was read. Paper only. A result
changes nothing live; it produces a proposal that Ani accepts or rejects.

## Question

The system has no rule for how big a holding should be. Trims are a flat 15%
whatever the stock. Earlier sizing tests (#17, #18, #35, #44) sized one name or
one basket against the index, on the home list, and judged total return. None
asked how to split money between holdings, and none compared with the dumb way
to cut risk, which is to sell a slice of everything.

**Rule tested:** size each holding by the inverse of its recent swing (daily
volatility over 60 sessions). A stock that swings twice as much gets half the
money.

## Sample (frozen)

- 97 entry dates, every 20 sessions, July 2009 to March 2017. Count dates.
- Ungraded US companies from the public archive of #145: price $5 or more,
  $20M or more traded a day, one share class each. About 630 to 1,110 a date.
- At each date, 1,000 random baskets of 8 stocks, bought at equal dollars up to
  a year earlier and left alone since, so sizes have drifted as real ones do.
- Decide with data up to the close of session t-1, trade at the close of t, judge at
  the close of t+20. Dividends count. No cap on single-stock gains.
- Cost 0.10 points for each 100% of the portfolio traded, the full resize charged
  every time.

## What is compared

- **Hold:** the basket as it has drifted.
- **Resized:** the same stocks at equal-risk sizes, fully invested.
- **Dumb slice:** hold, minus the same slice of every stock, until its bad windows
  are as small as the resized basket's. It earns the hold return times that share.

Bad windows = the average of the worst 5% of all 20-session basket results.

## Primary numbers

1. Bad windows, resized over hold.
2. **Extra:** resized return minus the dumb slice's return, points per 20 sessions.

Ranges come from 4,000 resamples of whole dates.

## Bars

1. Bad windows at least 8% smaller than hold, and the 95% range below hold.
2. Return no more than 0.10 points per 20 sessions below hold.
3. Extra above zero with its whole 95% range.
4. Extra positive in both halves of the dates.
5. Extra positive and bad windows smaller for baskets of 5 and 12, for uneven
   starting sizes, and in each of two random halves of the companies.

- **PASS:** all five. **RISK ONLY:** 1 and 2 pass, another fails. **FAIL:** 1 or 2 fails.
- Shown without a bar: baskets drawn from the wilder half of the list, best 5% of
  windows, and the difference when the average basket rose or fell.

## What each result leads to (proposals to Ani)

- PASS: show an equal-risk size next to each holding, and use it for any new buy.
- RISK ONLY: no sizing rule. Show one number for total risk. If less risk is
  wanted, selling a slice of everything does the same job.
- FAIL: sizing by risk is dropped.

A PASS here still needs a repeat on later dates before it can drive a trim.

## Prediction on record

Bad windows about 12% smaller, extra about +0.05. PASS 25%, RISK ONLY 60%, FAIL
15%. On made-up markets where wild stocks are not paid for their risk, the rule
passes bar 3 only 30% of the time, so a RISK ONLY is weak evidence against it.

## Checks done before the lock

- `python3 test-146/selftest.py`: 8 checks. Equal-risk stocks give no credit, a
  dumb slice gives exactly zero, richly paid wild stocks do not pass.
- `test-146/check_lookahead.py`: on the real archive, scrambling every price from
  a cut date on left all earlier decisions identical, at three cut dates.
- I looked at how much the rule trades (about 28% of the basket) and how much
  forecast risk it removes (about 11%) before choosing it over a softer cap, which
  barely moved anything. No return was read.

## Known limits, stated now

- The same archive and dates as #145 and part of #144, for a different question.
- Companies gone before March 2015 are missing from the early dates. Wild stocks
  fail more often, so this flatters holding and works against the rule.
- 2009 to 2017 was mostly a rising market with short falls. There is no long bear
  market in it.
- Taxes are left out. A real resize sells winners.
- Swings are measured one stock at a time. Stocks that move together, like miners,
  carry more shared risk than this rule sees.

## Reproduce

Uses `test-145/build_archive.py` and the two public repositories in
`test-145-registration.md`.

```
python3 test-146/equal_risk.py run --archive pystock-data \
    --sic cik-mapping/assets/cik_ticker.csv --out test-146
```

Locked files and the hash of every decision: `test-146/hashes.json`.
