# Put Paper-Tracking — Combined Strong-Buy Handling (Track B)

Started: 2026-11-07 / 2026-11-08, approved by Ani.
Status: PAPER ONLY. No real trades, no orders, no positions changed.

## Rule (combined, as approved)
1. Strong Buy on a volatile name = WATCH, not buy shares.
2. While waiting for a pullback, sell a short-dated put: 30-45 days to expiry, strike at or near the 21 EMA level, delta ~0.20-0.30.
3. Buy shares only on a pullback to the 21 EMA + reclaim (Track A, backtested separately in pullback-entry-test-2026-11-07.md).
4. If the put expires worthless: keep the premium, can sell another or buy shares on the pullback.
5. If assigned: own the shares at the pullback strike MINUS the premium already collected.
6. If the name never pulls back: keep the premium for waiting.

## Why this is forward-only, not backtested
Historical options premiums are not in Yahoo price data. Premium, IV, bid/ask and expiry for a given strike/day cannot be reconstructed from closes. Do NOT approximate them with Black-Scholes / guessed IV — that would invent the return. Track B builds real evidence from live chains only, starting from the next Strong Buy.

## Log
Record each paper put with: date, ticker, Strong Buy trigger date/price, put strike, expiry, premium (real chain, bid/mid), delta, IV, 21 EMA at trigger, outcome (expired / assigned / closed early), premium kept, assignment price if assigned, and what happened to the shares leg.

| Date | Ticker | Trigger | Strike | Expiry | Premium | Delta | IV | 21 EMA | Outcome |
|---|---|---|---|---|---|---|---|---|---|
| — | — | — | — | — | — | — | — | — | No Strong Buy paper put yet — none firing as of Nov 7 close (QQQ below 200-day, Best Buys: no clean setup). Next Strong Buy will be logged here and in the 8pm note. |

## Notes
- Short-dated puts only. Long-dated IREN/HIMS short puts are Ani's long-term positions and are ignored in all reports/alerts, per her instruction — do not log them here.
- Cash-secured sizing only in paper tracking: note the cash that would be required to secure the put.
- Do not present paper premium as a realised return until the put actually expires / is closed / assigned.
