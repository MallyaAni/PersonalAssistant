# Test #145: cheapness, share issuance and profitability on ungraded companies

Registered 2026-12-29 (ET). Builder, scorer and self-test are locked with
this page, before any of the three ideas was joined to a return. Ani put
Claude in charge as lead; Buddy approved ideas 1, 2 and 5 of the grade
brainstorm as one registration. Paper only. A result changes nothing live;
it produces a proposal that Ani accepts or rejects.

## Question

The grade gives value 55% of its weight and fundamentals, mostly revenue
growth, 18%. It has not been shown to rank returns outside memory (#141,
#143). On US companies the system has never graded or shown, do these three
rank returns, by enough to use?

1. **Value as a score.** Cheap against its own industry beats expensive,
   using the full ranking instead of three votes.
2. **Share-count growth as a veto.** The 20% of companies issuing the most
   new shares lag the rest.
5. **Profitability in place of growth.** Operating income over assets
   ranks returns after value is held equal.

## Two stages, one scorer

| | Stage 1 | Stage 2 |
|---|---|---|
| Entry dates | 70, Aug 2011 to Feb 2017 | 69, Apr 2017 to Sep 2022 |
| Data | public archive, on hand | SEC data sets and a price file that keeps delisted companies |
| Can do | close an idea | pass or fail an idea |

Stage 1 runs right after this lock. An idea with t below 0.5 after cost is
CLOSED. The rest go on. **Nobody pulls stage 2 data for a closed idea, and
nothing is bought without Ani's yes.** The final verdict uses all 139 dates.

## Sample (frozen)

- Entry every 20 sessions, windows never overlap. Count dates, not rows.
- US-listed companies that file 10-Q and 10-K; price $5 or more; median
  dollar volume over 20 sessions $20M or more; at least 100 of the last 120
  daily returns. One share class per company. About 920 a date in stage 1.
- Out: every ticker in `test-145/graded_names.txt` (all names the system
  has graded or shown, with their old tickers).
- Signals are fixed at the close of session t-1. Buy at the close of t, sell
  at the close of t+20. Dividends count. A stock that stops trading keeps its
  last price and stays in.
- A 10-Q counts from 50 days after its quarter ends, a 10-K from 105 days,
  or later if the archive first showed it later. Amended filings are dropped.

## Signals (frozen; exact form in `test-145/build_archive.py`)

- **Peers:** same 3-digit SEC industry code if ten or more names, else 2-digit,
  else division, else all. Distance from the peer median.
- **Value:** trailing-year net income over market value against peers.
  Loss-makers are compared on revenue over market value instead.
- **Share-count growth:** change over a year, splits removed, middle one of the
  last three yearly changes. Flag = highest 20% on that date.
- **Profitability:** trailing-year operating income over assets against peers,
  financial companies left out.
- Shown with no bar: 12-month momentum and revenue growth.

## Primary number (one per idea)

Per date: returns after removing what stocks of the same beta and volatility
did, then a spread between high-ranked and low-ranked names, one unit long
and one unit short, weights by rank. Idea 2: unflagged against flagged.
Idea 5: the part of the profit rank that the value rank does not explain.
Single-stock returns are capped at +100%. Cost is 0.10 points per unit
traded. Primary = mean over dates, in points per 20 sessions; t from dates.

## Dumb baselines

- Holding the whole list, which is zero by construction.
- 1,000 worthless scores that stay with a company and lean on its industry.

## Bars (PASS = all, on both stages together)

1. t at least 2.4 and above 99.2% of the worthless scores.
2. At least 0.30 points per 20 sessions after cost.
3. Positive in each stage alone.
4. Positive when also matched on size and momentum.
5. Positive with any one 2-digit industry removed.
6. The useful side works: the best 30% beats the list (1 and 5), or the heavy
   issuers lag the list (2).

Otherwise **FAIL: no useful edge** if the 90% range tops out below 0.30, else
**FAIL: not proven**. Reported without a bar: halves, rising and falling
market, 2.5 times the cost, 60-session holding. None can rescue a failure.

## Kill rules

One run per idea. No flipped signs, no new variants, no other horizon on
these dates. A closed or failed idea needs new dates and a new number.

## What each result leads to (proposals to Ani)

- Idea 1 passes: the ranked value score replaces the three-way value vote.
- Idea 1 closed or failed: value goes to zero weight in the next formula.
- Idea 2 passes: the top 20% of issuers cannot grade above B.
- Idea 5 passes: profitability replaces the revenue-growth legs.
- None pass: the grade stays information only, and work moves to position
  size by risk and to entry timing.

## Prediction on record

| Idea | Points per 20 sessions | Chance of a final pass |
|---|---|---|
| 1 value | +0.05 | 8% |
| 2 share count | +0.20 | 18% |
| 5 profitability | +0.15 | 14% |

These are lower than the odds in the brainstorm (25%, 40%, 30%) because bar 2
now asks for a useful size, not only a positive one.

## Power

On the real stage 1 returns, worthless scores have a standard error near 0.10
over 70 dates, and their t values spread wide enough that bar 1 will likely
sit near 2.7. Real factors usually swing more, so assume an error of 0.20.
Then a true edge of 0.50 passes about 80% of the time, 0.30 about 30%, and no
edge under 1%. Stage 1 wrongly closes a true 0.30 edge about one time in six.

## Checks done before the lock

- `python3 test-145/selftest.py`: 20 checks on made-up data. No edge passes
  the t bar 0.6% of the time, planted edges are measured to within 0.1 point,
  a stand-in for volatility or for value earns nothing.
- `test-145/check_lookahead.py`: on the real archive, four dates, every price
  and filing dated after the signal was scrambled. The signals came out identical.
- Returns against an unrelated S&P 500 price file: 24,122 windows, 98.4%
  within 1.5 points; the large gaps are spin-offs the other file misses.

## Known limits, stated now

- Published research covers all three ideas and some of these years, and I know
  its outline. The dates are new to this system, not to the world. That is why
  the predictions are written down and a pass needs both stages.
- I used the archive's prices in #144 and to measure noise. Its filings were
  never joined to a return.
- Companies that vanished before March 2015 are missing from the early dates.
  Stage 2 must keep them.
- Share counts in stage 1 are net income over earnings per share. Industry codes
  are from about 2015. The archive has no gross profit, so idea 5 uses
  operating income.
- `test-145/corrections.csv` fixes 38 splits, spin-offs and ticker changes the
  archive missed. I found them from price jumps and known corporate events,
  with no signal in view. Small ones may remain.
- If this page and the locked code differ, the code decides and I report it.

## Stage 2 data, only for ideas still open

- Filings: SEC Financial Statement Data Sets, 2015 Q1 to 2022 Q4, `sub` and
  `num`, consolidated lines only. Net income, revenue, operating income, assets,
  weighted basic shares. Same 50 and 105 day delays, or the accepted time if
  later.
- Prices: daily raw close, volume, splits, dividends and spin-offs, March 2016 to
  December 2022, delisted companies included.
- Gates: prices for at least 95% of the archive's liquid names of 31 March 2017,
  and January to March 2017 returns within 1 point of the archive for at least
  95% of names. If a gate fails, a pass does not count.
- The stage 2 builder, its self-test and the finished signals are committed
  before any stage 2 return is computed. The scorer stays as locked here.

## Who does what

- **Claude:** runs stage 1, sends every row, writes the stage 2 builder.
- **Buddy:** merges this lock, reruns stage 1 from the two public repositories
  with the commands below, and compares. Pulls stage 2 data only after that.
- **Ani:** nothing until there is a proposal.

```
git clone https://github.com/eliangcs/pystock-data
git -C pystock-data checkout 79fd5f4
git clone https://github.com/janlukasschroeder/cik-mapping
git -C cik-mapping checkout e72e075
python3 test-145/build_archive.py rows --archive pystock-data \
    --sic cik-mapping/assets/cik_ticker.csv --out test-145
python3 test-145/score.py --stage 1 test-145/rows.csv.gz --out test-145
```

Hashes of every locked file and of the finished stage 1 signals:
`test-145/hashes.json`.
