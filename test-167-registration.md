# Test #167 — Does Ani lead QQQ? (registered 2026-12-31, before returns read)

Ani approved Dec 31, 2026. Private: runs only on Buddy's machine. No ticker, date,
amount, or share count leaves the machine or enters this repo. Outputs are counts,
averages in percent, and t only. Nothing live changes.

## Data
- Plaid investment transactions Dec 2025–Nov 20, 2026 (local trade-history cache)
  plus executions ledger Nov 21–Dec 30, 2026 (dedupe by date cut).
- Stock/ETF buys and sells only. Options and money-market excluded (count reported).
- Closed trade = FIFO lot match per symbol pooled across accounts (account mapping
  unavailable in cache; disclosed). Sells with no prior buy lot in window are
  unmatched and excluded from closed-trade question (count reported).
- Prices: Yahoo adjusted daily closes/highs/lows for traded symbols, QQQ, board names.

## Four questions, each vs QQQ over same days, 0.10% cost per round trip
1. Trade as done: closed-lot return (sell/buy − 1) minus QQQ return buy day→sell day, minus 0.10%.
2. Pick alone: stock return buy close→+20 and +60 sessions minus QQQ same, minus 0.10%.
   Buys without full horizon by Dec 30, 2026 excluded (count reported).
3. Entry: (day close − fill)/day range for buys; positive = filled below close.
   Also vs QQQ entry same measure is not defined; report range units only.
4. Exit: stock return sell close→+20 sessions minus QQQ same; negative = sold before
   lagging QQQ (good exit). Sells without full horizon excluded.

## Board theme control
Pick 20/60 also vs equal-weight board mix (57 uniform-backfill names) same days,
where prices available. Secondary, no separate verdict.

## Statistics / bar
- Month-cluster t: average within calendar month (buy month for pick/entry,
  sell month for trade/exit), t across monthly means.
- Verdict bar: |t| ≥ 2.5 and ≥100 closed trades; otherwise averages only, no verdict.
- Report n, mean, median, win share, month count, t for each question.
- One run. No setting search. Limits stated: window, unmatched sells, options excluded,
  pooled-account FIFO, survivorship of price source.
