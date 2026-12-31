# Test #167 — Does Ani lead QQQ? Result (2026-12-31)

Private run on Buddy's machine. Aggregates only; no ticker/date/amount/share count here.
Registration: test-167-registration.md (committed before returns read).

Window Dec 1, 2025–Dec 30, 2026. Stock/ETF only: 541 buys, 406 sells, 57 symbols.
Options excluded: 2,131 events. Money-market excluded: 27. FIFO closed lots: 696,
unmatched sells: 0. Median hold 1 session, mean 2.1. Costs 0.10% round trip.
Month-cluster t; bar |t| ≥ 2.5 with ≥100 closed trades.

| Question | n | Mean | Median | Win | Months | t |
|---|---:|---:|---:|---:|---:|---:|
| Trade as done vs QQQ | 696 lots | −0.54pp | +0.19pp | 56% | 13 | −1.10 |
| Pick 20 sessions vs QQQ | 529 buys | −4.99pp | −3.79pp | 39% | 13 | −1.61 |
| Pick 20 sessions vs board mix | 529 | −6.19pp | −7.40pp | 40% | 13 | −2.03 |
| Pick 60 sessions vs QQQ | 434 buys | −2.49pp | −3.95pp | 45% | 11 | −1.25 |
| Pick 60 sessions vs board mix | 434 | −5.52pp | −9.28pp | 31% | 11 | −2.26 |
| Entry (close−fill)/day range | 491 buys | −0.156 | −0.211 | 43% below close | 13 | −2.50 |
| Exit: stock 20 sessions after sale vs QQQ | 398 sells | −4.71pp | −6.31pp | 38% beat QQQ after | 13 | −1.78 |

Entry filter disclosed: 50 buys excluded where fill sat far outside the day's
raw high/low (split-basis mismatch in price source), before averaging.

## Read
- No lead proven: no question clears the bar in Ani's favour. Entry t −2.50 is
  exactly at bar in the lag direction: fills typically above that day's close.
- Actual short trades roughly matched QQQ (−0.54pp/lot, median positive, t −1.10).
- Picks held 20/60 sessions lagged QQQ and board mix badly; quick exits avoided
  most of it — after sales, names lagged QQQ by 4.71pp over 20 sessions.
- Plain: strength is getting out fast; weakness is what gets bought / averaged into
  and entry price vs close. Holding picks longer would have hurt, not helped.

## Limits
13 months, one regime; overlapping repeated buys of same names; pooled-account FIFO;
options (majority of events) excluded, so options skill untested; price source
survivorship; lots not dollar-weighted by design (privacy), so account-level
return differs. Nothing live changes.
