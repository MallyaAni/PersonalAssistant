# Ani's 2026 Schwab Trade History — Reconstruction & Analysis

**Question:** how did the accounts climb from ~$99K to ~$250K before the Oct–Nov drawdown — and how much money was actually contributed vs lost?

**Short answer:** The ~$99K is real — total Schwab value bottomed at **$98,008 on Feb 24, 2026**. The trading accounts (everything except the Rollover …8958, which sat empty until July) then climbed to **$272,736 on Oct 20, 2026**, powered by ~$125K of trading gains (IREN, ORCL, HOOD, ANET the top drivers) plus $45,500 of deposits. Separately, a **$240,285 IRA rollover landed in …8958 on Jul 20, 2026**, which is why the *combined* total peaked higher, at **$520,396 on Oct 30**. From the peaks to Nov 20–21, the trading accounts lost **−$158,007 (−58%)** and the combined total fell to **$342,807**. Against all money put in (Jan-1 opening value + 2026 deposits), she is **net down −$147,112**.

Method & limits are at the end. Every figure below comes from the pulled Plaid records (2,844 investment transactions for 2026, plus Dec 2025 for opening inventory) and Yahoo daily closes.

---

## 1. Value path (reconstructed, month-end)

Positions × daily closes + cash; open options marked at premium paid/received (not market — see caveats). Nov row is Nov 20, the last trading day.

| Date | Individual …5855 | Rollover …8958 | Rollover …8281 | Roth …5297 | HSA …7868 | **Total** |
|---|---:|---:|---:|---:|---:|---:|
| 2025-12-31 | 110,899 | −507 | 47,488 | 34,129 | 4,124 | **196,134** |
| 2026-01-30 | 66,435 | −507 | 48,652 | 42,058 | 3,701 | **160,340** |
| 2026-02-27 | 55,246 | −507 | 32,727 | 26,964 | 2,044 | **116,475** |
| 2026-03-31 | 59,853 | −507 | 34,340 | 29,968 | 1,828 | **125,482** |
| 2026-04-30 | 65,879 | −507 | 36,426 | 31,094 | 1,646 | **134,539** |
| 2026-05-29 | 91,363 | −507 | 38,366 | 32,630 | 1,971 | **163,823** |
| 2026-06-30 | 106,546 | −507 | 44,552 | 36,151 | 1,968 | **188,710** |
| 2026-07-31 | 103,554 | 240,056 | 35,697 | 30,809 | 1,778 | **411,894** |
| 2026-08-31 | 111,600 | 244,459 | 40,582 | 34,565 | 2,040 | **433,246** |
| 2026-09-30 | 143,652 | 246,528 | 45,351 | 38,396 | 2,606 | **476,533** |
| 2026-10-30 | 189,146 | 250,945 | 42,574 | 35,700 | 2,032 | **520,396** |
| 2026-11-20 | 88,177 | 244,998 | 13,277 | 11,433 | 1,297 | **359,183** |
| Plaid balance now | 88,564 | 228,078 | 13,357 | 11,510 | 1,297 | **342,807** |

(HSA …5313 is $0 all year, no transactions. The …8958 Nov-20 reconstruction uses its transaction record — SPY — while the Plaid balance reflects its holdings record — NVDA; see §8.)

**Troughs & peaks (daily reconstruction, 2026):**

| Account | Trough | Peak |
|---|---|---|
| **Total** | **$98,008 — Feb 24** | **$520,396 — Oct 30** |
| Trading accounts (ex-…8958) | $98,514 — Feb 24 | $272,736 — Oct 20 |
| Individual …5855 | $35,268 — Feb 24 | $190,834 — Oct 20 |
| Rollover …8958 | ~$0 until funded Jul 20 | $260,289 — Nov 9 |
| Rollover …8281 | $13,277 — Nov 20 (still falling) | $49,584 — Sep 4 |
| Roth …5297 | $11,433 — Nov 20 (still falling) | $43,300 — Feb 4 |
| HSA …7868 | $1,297 — Nov 20 | $4,123 — Jan 2 |

**Peak → now:** Total $520,396 → $342,807 = **−$177,589 (−34%)**. Trading accounts $272,736 → $114,729 = **−$158,007 (−58%)**. Individual $190,834 → $88,564 = **−$102,270 (−54%)** in one month.

## 2. How the climb happened (Feb 24 trough → Oct 30, trading accounts)

Value rose $98,514 → $269,451 (**+$170,938**). Of that: **+$45,500 was deposits** (all into the Individual account, from Wells Fargo) and **≈ +$125,400 was trading gains and market moves**. Contribution by underlying (realized P&L in the window + change in position value, options at premium):

| Driver | Contribution | | Detractor | Contribution |
|---|---:|---|---|---:|
| IREN | +33,042 | | KTOS | −18,492 |
| ORCL | +29,976 | | AVGO | −13,608 |
| HOOD | +22,271 | | ASTS | −11,895 |
| ANET | +18,468 | | RBRK | −9,649 |
| HIMS | +15,606 | | WDC | −8,820 |
| CRM | +12,101 | | JOBY | −4,923 |
| CRWV | +11,194 | | | |
| GLW | +8,893 | | | |
| STX | +8,891 | | | |
| VG | +8,680 | | | |

The Rollover …8958 had its own, quieter climb: funded **$240,285 on Jul 20**, parked in the Schwab money fund, then flipped through SCHD (Aug–Sep) and QQQ (Oct 26–Nov 19, ~11 round trips of ~$247K each). Realized +$16,159 (QQQ +$11,158, SCHD +$4,920, DGRO +$80); it peaked at $260,289 on Nov 9.

## 3. Money contributed vs money now

External flows found in the 2026 Schwab records. **Withdrawals: $0.** No transfers between her own Schwab accounts appear (nothing to net out).

| Account | Jan-1 opening value | 2026 money in | Nature | Value now (Plaid) | Net vs money in |
|---|---:|---:|---|---:|---:|
| Individual …5855 | 110,899 | 45,500 | 7 transfers from Wells Fargo (Mar 2 $5,000; Mar 3 $5,000; Mar 20 $1,500; Mar 27 $3,000; May 19 $5,000; Jul 29 $11,000; Oct 16 $15,000) | 88,564 | **−67,835** |
| Rollover …8958 | ~0 | 240,285.23 + 500 | **IRA rollover-in (Jul 20) — pre-existing retirement money, not a new contribution** + $500 promo award | 228,078 | **−12,707** |
| Rollover …8281 | 47,488 | 0 | — | 13,357 | **−34,131** |
| Roth …5297 | 34,129 | 7,500 | Transfer from Wells Fargo, Jan 14 — a fresh contribution | 11,510 | **−30,119** |
| HSA …7868 | 4,124 | 0 | — | 1,297 | **−2,827** |
| **Total** | **196,134** | **293,785** | of which rollover $240,285; new money $53,500 | **342,807** | **−147,112** |

**Verdict: net DOWN $147,112 versus the money that went in** (Jan-1 value + 2026 inflows). Excluding the rollover account entirely — i.e., only the accounts she actively trades — $196,641 at Jan 1 + $53,000 of new money = $249,641 in, $114,729 now: **−$134,912**. The …8958 rollover money is down −$12,707 on the Plaid (NVDA) basis; on its own transaction basis (SPY) it would be +$4,213 — the records conflict, see §8.

Decomposition of the 2026 result (FIFO, all accounts): realized P&L on closed trades **−$12,749** (stocks/ETFs −$44,408; options +$31,659), plus unrealized losses on positions still open (IREN stock ≈ −$65K, IRE ≈ −$45K, the …8958 final position ≈ −$13–18K depending on record), plus dividends +$2,187 and interest +$18, less margin interest $547. The realized figure splits by lot age: positions opened *within* the window lost **−$129,990** (1,635 closes); positions opened before Dec 2025 (cost proxied — see caveats) show +$117,241, most of which is the pre-2026 gains embedded in the Jan-1 opening value rather than 2026 trading.

## 4. Retirement accounts, broken out

### Rollover IRA …8958 (the big one)
- **Path:** empty (≈ −$507) until **Jul 20, 2026**, when a **$240,285.23 rollover** arrived. Jul 31: $240,056 → Aug 31: $244,459 → Sep 30: $246,528 → Oct 30: $250,945 → **peak $260,289 on Nov 9** → now **$228,078** (Plaid).
- **What the trades did:** money fund → DGRO flip (Aug 10–11, +$80) → SCHD flips (Aug–Sep, +$4,920 realized) → QQQ flips Oct 26–Nov 19 (+$11,158 realized on ~$2.0M bought / $2.01M sold) → final purchase Nov 19–20 of **$258,125.44**. Account realized P&L 2026: **+$16,159** — the only profitable account.
- **The record conflict:** the transaction feed records that final purchase as **355 shares of SPY** (5 sh @ $725.99 + 350 sh @ $727.13, Nov 19–20) and contains **no NVDA trades at all**; the holdings feed shows **1,816 shares of NVDA** (institution value $227,962, cost $246,350) and no SPY. Both cannot be right. On the SPY record the account is worth $244,998 and is *up* ~$4.2K vs money in; on the NVDA record it is worth $228,078 and *down* −$12,707. (Ani has confirmed NVDA is the true holding; the trade-history reconstruction follows the transactions, so this account's terminal gap of $16,920 is disclosed, not hidden.)

### Rollover IRA …8281
- **Path:** $47,488 (Dec 31) → $48,652 (Jan 30) → **peak $49,584 (Sep 4)** → $42,574 (Oct 30) → **$13,357 now — its 2026 low is today.** No 2026 contributions. **Net vs money in: −$34,131 (−72% of its starting value).**
- **Realized 2026: −$13,441.** Worst: HIMS −$9,575; AMZZ (2× Amazon ETF) −$8,675; NOW −$5,084; IREN −$4,865; AAOI −$2,420; METU (2× Meta ETF) −$2,105. Best: IRE flip +$4,577; CRWV +$4,273; HOOD +$4,249; ORCL +$4,131.
- **Biggest open wound: IRE** — see §5. This account put **$71,424 into IRE on Nov 12–13 alone**, more than its entire Oct-30 value ($42,574), funded by liquidating other positions.

### Roth IRA …5297
- **Path:** $34,129 (Dec 31) → **peak $43,300 (Feb 4)** → ground down all year → **$11,510 now — also at its 2026 low.** Money in: **$7,500 fresh contribution on Jan 14**. **Net vs money in: −$30,119.**
- **Realized 2026: −$12,385.** Worst: AMZZ −$9,446; HIMS −$8,246; NOW −$4,486; IREN −$3,899; WDC −$3,306; CRWG −$2,466. Best: CRWV +$7,139; ORCL +$4,003; HOOD +$3,863; IRE flip +$3,689.
- **IRE:** $60,617 bought Nov 12–20; the Nov-12 lot was flipped same-day (+$3,689), but 21,200 sh bought Nov 13–20 (cost $31,817) are still held at $11,448 → **−$20,369 unrealized**.

**Retirement total:** the three IRAs held $81,617 at Jan 1 (…8281 + Roth; …8958 empty), took in $248,285 (of which $240,285 was the rollover, $7,500 a fresh Roth contribution, $500 a promo), and are worth **$252,945 now** — but that headline hides the split: …8958 is roughly intact (−5% vs its rollover), while the two actively-traded IRAs fell from $81,617 + $7,500 in to **$24,867 (−72%)**. Losses inside IRAs are permanent — there is no tax-loss harvest to soften them.

## 5. The IRE position (both IRAs) — full ledger

IRE = Defiance Daily Target 2X Long IREN ETF. First bought **Nov 12, 2026** — after it had already fallen from $23.76 (Dec 31, 2025 close) to ~$1.60.

| Date | Account | Action | Shares | Price | $ |
|---|---|---|---:|---:|---:|
| Nov 12 | Roth | Buy | 18,000 | 1.6000 | 28,800 |
| Nov 12 | Roth | Sell (same day) | 18,000 | 1.8050 | +32,489 |
| Nov 12 | …8281 | Buy (5 fills) | 21,950 | 1.594–1.697 | 35,057 |
| Nov 12 | …8281 | Sell | 21,000 | 1.8200 | +38,219 |
| Nov 13 | Roth | Buy | 18,000 | 1.5400 | 27,720 |
| Nov 13 | …8281 | Buy | 23,050 | 1.5579 | 35,910 |
| Nov 16 | Roth | Buy | 3,000 | 1.305–1.310 | 3,920 |
| Nov 20 | Roth / …8281 | Buy | 200 / 400 | 0.888 / 0.892 | 534 |

Totals: **bought $132,040; sold $70,709; realized +$8,265** (the Nov-12 flips). Still held: **45,600 sh, cost $69,627, worth $24,624 → unrealized −$45,003** (Roth −$20,369; …8281 −$24,605, at $0.54/sh). **Net IRE result to date: ≈ −$36,700.** The Nov-13 rebuys — $63,630 across the two IRAs at $1.54–$1.56, five days before the position's price fell another ~65% — are the single largest open mistake in the retirement accounts.

## 6. Realized P&L by symbol, 2026 (FIFO, all accounts)

| Symbol | Realized | Options | Stock/ETF | | Symbol | Realized | Options | Stock/ETF |
|---|---:|---:|---:|---|---|---:|---:|---:|
| ANET | +18,468 | +13,526 | +4,942 | | AMZZ | −18,121 | −238 | −17,883 |
| HOOD | +17,040 | +12,878 | +4,162 | | KTOS | −18,492 | −7,662 | −10,830 |
| ORCL | +13,078 | −769 | +13,847 | | AVGO | −13,608 | +2,889 | −16,497 |
| CRWV | +12,614 | +22,917 | −10,303 | | ASTS | −11,895 | −11,322 | −573 |
| SLV | +12,218 | +11,637 | +581 | | RBRK | −11,297 | +5,504 | −16,801 |
| CRM | +12,101 | +10,553 | +1,548 | | AMZN (options) | −8,594 | −8,594 | — |
| QQQ | +11,450 | +292 | +11,158 | | WDC | −8,820 | −2,525 | −6,294 |
| GLW | +8,893 | +4,191 | +4,702 | | JOBY | −4,923 | −4,373 | −550 |
| VG | +8,680 | +13 | +8,667 | | NOW | −3,957 | +35,099* | −39,056 |
| IRE | +8,266 | — | +8,266 | | METU | −3,897 | — | −3,897 |
| CRDO | +7,384 | +7,384 | — | | STX | −2,997 | −6,854 | +3,858 |
| MSFT | +5,612 | +4,414 | +1,198 | | CRWG | −2,724 | +3,340 | −6,064 |
| SCHD | +4,920 | — | +4,920 | | AAOI | −2,090 | +7,943 | −10,033 |
| IREN | +2,069 | −38,493 | +40,562 | | HIMS | **−63,552** | −45,729 | −17,823 |

* NOW options include +$37,483 from a put lot opened before Dec 2025 whose true cost is unknown (seeded at $0) — the NOW options figure is overstated by an unknown amount; NOW stock −$39,056 is solid. HIMS options likewise include −$21,230 from a seeded pre-2026 lot; excluding it, HIMS is still the worst symbol at ≈ −$42K.

Options by underlying/type (realized): CRWV puts **+$79,499** vs CRWV calls **−$56,582**; NOW puts +$36,763*; HOOD calls +$18,175; ANET puts +$20,508; IREN puts −$20,200 and IREN calls −$18,293; HIMS puts −$40,554.

**Biggest single winning closes (lots opened in 2026):** CRWV stock, 2,400 sh, Jul 29 → Aug 4: **+$45,691**. CRWV Jun-12 puts, Jun 12 → Jun 15: +$17,108. ORCL stock, 1,000 sh, Mar 10 → Mar 12: +$16,300. IREN Aug-14 $40 puts, Aug 10 → Aug 13: +$15,437. IREN stock Oct 5 → Oct 16: +$12,914; Oct 21 → Oct 22 (7,700 sh): +$12,407. HOOD Jun-2027 $80 calls, Apr 16 → Apr 20: +$12,038.

**Biggest single losing closes (lots opened in 2026):** CRWV stock, 2,400 sh, Jul 17 → Jul 22: **−$53,836**. CRWV Jun-2027 $100 calls, 30 contracts, Jul 29 → Aug 5: **−$43,991**. NOW stock, 2,000 sh, bought and sold May 4: −$33,589. IREN Oct-30 $34 puts, 90 contracts, Oct 16 → Oct 21: −$26,220. IREN Nov-20 $43 calls, 55 contracts, Aug 31 → Sep 8: −$22,623. NOW stock Apr 27 → May 1: −$22,612. IREN stock, 4,999 sh, Nov 2 → Nov 12: −$16,849. AVGO stock, Jun 23 → Jun 24: −$16,497.

## 7. Biggest mistakes (what the data shows)

1. **IRE in the IRAs, Nov 12–13 (§5).** A 2× daily-reset ETF bought *after* a −93% fall, in size ($132,040 gross; $63,630 of rebuys on Nov 13 alone), inside retirement accounts where the loss can never be harvested. Net ≈ −$36,700 and still open at $0.54. The Nov-12 same-day flip made +$8,265 — the mistake was rebuying the next day and holding.
2. **Short IREN Jan-2029 $25 puts against a falling stock (Individual).** Sold 40 contracts on **Oct 23, 2026 @ $11.40 = $45,572.58 collected**; IREN kept falling; bought to close **Nov 19/20 @ $15.35 = $61,426.44 → −$15,853.86** in four weeks — while also long the stock. A second short-put layer (Nov-6 $25 puts, 100 contracts, $13,133.53 premium) was open at the Oct-30 peak.
3. **The Nov-13 IREN stock add (Individual).** 8,500 sh bought **Nov 13 @ $19.17**, after IREN had already fallen ~60% from its fall highs. Still held at $11.82 → **−$62,471 unrealized on that one lot**; the full Individual IREN position (9,500 sh, cost $177,621) is −$65,331 unrealized. Total IREN-complex at the Oct-30 peak: $110,170 of stock = **41% of the trading accounts' value in one name**, plus short puts on the same name.
4. **CRWV: right on puts, wrong on calls, whipsawed in the stock.** Puts +$79,499; calls −$56,582 (worst: −$43,991 on Jun-2027 $100 calls held 7 days); stock round-trips of identical 2,400-sh size lost −$53,836 (Jul 17–22) then made +$45,691 (Jul 29–Aug 4) — net CRWV stock −$10,303 on $2.5M bought in the Individual account alone.
5. **NOW stock churn (Individual, Apr–May).** $3.29M of NOW stock bought across episodes; stock realized **−$39,056**, including −$33,589 lost in a single day (May 4) and −$42,203 in the Apr 27–May 5 episode, where ~$335K of adds were made at successively lower prices ($90.77 → $86.50) into the decline. The options book was short the same name via puts at the same time.
6. **HIMS — the year's worst symbol: −$63,552 realized** (options −$45,729, stock −$17,823), spread across the Individual account and both traded IRAs (…8281 −$9,575; Roth −$8,246).
7. **Leveraged single-stock ETFs as IRA holdings.** AMZZ (2× AMZN) −$18,121 realized (Roth −$9,446, …8281 −$8,675), METU (2× META) −$3,897, plus constant churn in MSFL, NVDL, NOWL, CRWG — decay-prone instruments in the accounts least able to afford it.
8. **Winners cut fast, losers held longer — with bigger size.** Closed stock trades (in-window lots): **win rate 59.9%**, but average win **+$1,222** vs average loss **−$2,057**, and median hold of **1 day for winners vs 3 days for losers**. Gross stock wins +$400,818 vs gross stock losses −$452,441: the stock book lost money despite winning 3 of 5 trades.
9. **Turnover.** $29.66M bought + $29.06M sold (Dec 2025–Nov 2026) — over **200×** the trading accounts' peak value — across 2,844 investment transactions in 2026 alone. Plaid-reported transaction fees total **$24,233** (Individual $22,176), embedded in trade amounts.

## 8. Tie-out, quirks, and coverage

- **Tie-out:** reconstructed final values vs Plaid balances — Individual $88,177 vs $88,564 (−$387); …8281 $13,277 vs $13,357 (−$80); Roth $11,433 vs $11,510 (−$77); HSA $1,297 vs $1,297 ($0). Residual −$544 across the trading accounts = open options marked at premium rather than market, plus seeded-lot pricing. **…8958 is the exception:** reconstruction (transactions) $244,998 vs Plaid $228,078, a **+$16,920 gap that is exactly the SPY-vs-NVDA record conflict** described in §4 — transaction records say the account bought 355 SPY shares for $258,125.44 on Nov 19–20 and never traded NVDA; holdings records say it holds 1,816 NVDA shares (cost $246,350) and no SPY. This analysis follows the transactions for history and reports both terminal values.
- **Coverage:** all six Schwab accounts returned data; every page of the 2026 pull reported ok (2,844/2,844 transactions). HSA …5313 has a $0 balance and no transactions. One earlier probe returned ok:false; it did not recur and no account is missing.
- **Options in the path** are marked at premium paid/received, not market value (no options price history in the feed). Peak/trough levels during heavy option episodes are therefore approximations — e.g., Schwab's own all-time high for the Individual account (~$240K, per Ani) exceeds the reconstructed $190,834 peak, consistent with Schwab marking her winning short puts and long-dated IREN calls at market in October.
- **Pre-2026 positions:** Plaid history before Dec 1, 2025 was not pulled, so positions opened earlier are seeded at the Nov 28, 2025 close (stocks) or unknown cost (options). Ten opening items compute negative — all options opened before the window, plus IREN −1,500 sh in the Individual account (an exercise/assignment share delivery appears to be missing from the feed). Realized P&L on those seeded lots (+$117,241) is therefore approximate and is reported separately from in-window trading (−$129,990).
- **Open options now:** Plaid holdings list **no** open options, but the transaction record (and Schwab eConfirms) shows **100 IREN Sep-2028 $70 call contracts sold Nov 19 @ $2.43 ($24,233.40 credit)** still open — it is excluded from current values above because Plaid carries it at zero quantity.
- **Contribution claims are bounded** to "Jan-1-2026 opening inventory + 2026 flows." Lifetime contributions before 2026 cannot be computed from this data and are not claimed.
- Dividends received 2026: $2,187 (mostly money-fund dividends in …8958, $1,802). Interest: $18. Margin interest charged: $547 (Individual). Internal transfers between her own Schwab accounts: none found in 2026.

*Working files (raw pulls, scripts, intermediate results): `~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/trade-history-2026/`*
