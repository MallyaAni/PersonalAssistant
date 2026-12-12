# Day-trade rotation test (#32) — intraday entries/exits, flat by end of day

**Date:** 2026-11-09 · **Paper only, no trades, no orders placed.** Script:
`day-trade-rotation-test-2026-11-09.py` (results JSON: `day_trade_rotation_results.json`;
trade log: `trades_daytrade_D1.csv`).

**Why this test exists (Ani, 2026-11-09):** "the whole idea of doing this is so we're able to
rotate and lock max day trade profits." On Mon Nov 9 IREN was flat (+0.5%, ~$21.74) while
COHR was +18%, AVGO +9%, WULF +9%, ETN +6% — the rotation was visible in the morning
alerts but the catalyst guard blocked any new entry (CPI Tue Nov 10). The H3 grade system
(20-session resets) is a position system, not a day-trade rotation system. She approved
designing day-trade rules and changing the guard scope for day trades (below). This test
designs and backtests them. **The paper trade stays flat H3; the live guard for
positions/paper trade is unchanged — the guard-scope change applies ONLY inside this
day-trade design.**

## Step 1 — Data investigation (run FIRST, before pre-registering the rules)

Yahoo Finance intraday depth was probed live at ~13:57 ET Mon Nov 9, 2026 for IREN, QQQ
and COHR (all three identical); 60m coverage was then verified across the full universe by
the fetch in the script (per-ticker bar counts in the results JSON).

| Interval | History depth (verified) | First bar | Bars (IREN) | Usable for |
|---|---|---|---|---|
| 1m | ~7 calendar days | 2026-11-02 09:30 ET | 2,218 | nothing (too short) |
| 5m | ~60 calendar days | 2026-09-10 14:55 ET | 3,265 | the exact 15–30 min trigger — but only ~43 trading days |
| 15m | ~60 calendar days | 2026-09-10 14:45 ET | 1,089 | same ~60-day limit |
| 30m | ~60 calendar days | 2026-09-10 14:30 ET | 545 | same ~60-day limit |
| 60m / 1h | ~2 years | 2024-11-11 09:30 ET | 3,469 | the primary backtest |

**Consequences, stated plainly:**
- Full 2022–2026 intraday data is NOT sourceable from any free source available here.
  Yahoo is the only intraday source in the workspace.
- The exact trigger Ani uses live (VWAP / 9 EMA reclaim in the first 15–30 minutes) is
  only backtestable on 5m bars over ~43 trading days (Sep 10 – Nov 6, 2026) — a window
  dominated by the Nov 4–6 crash regime. A verdict on 43 days would be noise, so the
  primary test runs on **60m bars over ~2 years (2024-11-11 – 2026-11-06, ~500 trading
  days)**, with the trigger resolved at hourly granularity (first-hour reclaim, below).
  The 15–30 min version is therefore NOT what is tested; the tested trigger is the
  closest resolvable version of the same idea. **VWAP is not used in the 60m version:**
  at the 10:30 decision there is exactly one session bar, so session VWAP is degenerate
  (it equals that bar's typical price). The 9 EMA reclaim + volume + market filter carry
  the trigger instead.
- Intraday entries are NEVER simulated from daily bars using the day's high/low (that
  assumes selling at the high — the classic intraday backtest trap). Exits are evaluated
  on 60m bar closes only, for the same reason (no intrabar high/low fills).
- Today (Mon Nov 9, 2026) is excluded — the session is incomplete; the window ends at
  the last complete session, Fri Nov 6, 2026.

## Step 2 — Pre-registered design (D1) — written before the run

**Universe:** the same 54 tradeable names as the H3 tests (TICKERS minus SPY and VIXY).
A name is tradeable on a day only if it has 60m data that day and ≥20 prior sessions of
60m first-hour volume (for the volume average). Names with later IPOs (e.g. CRWV, Mar
2025) enter the universe when their data does.

**Entry — evaluated ONCE per day, at 10:30 ET (the close of the 9:30 60m bar). No
lookahead: every quantity below is known at 10:30 ET.**
1. Price (close of the 9:30 bar) is above the name's daily 9 EMA, computed from daily
   closes through the PRIOR session.
2. Price is above the name's prior close (the name is up on the day — strength, not a
   falling knife).
3. First-hour volume (the 9:30 bar's volume) is above the name's 20-session average
   first-hour volume.
4. QQQ's price at 10:30 (close of its 9:30 bar) is above QQQ's prior close (broad
   market up — rotation into strength).
- Entry price = the open of the 10:30 bar (the price at 10:30 ET).
- Max 3 positions per day. If more than 3 names trigger, take the top 3 by % gain from
  prior close to the 10:30 price. No entries at any other time; no pyramiding.

**Exit — evaluated at each subsequent 60m bar close (11:30, 12:30, 13:30, 14:30 ET);
bar-close evaluation only.**
- Hard stop: close ≤ entry × 0.985 (−1.5%) → exit the full remaining position at that
  close.
- Profit target: close ≥ entry × 1.03 (+3%) → sell 50% at that close (once).
- Trailing stop (after the +3% partial is taken): close ≤ entry × 1.015 (+1.5%) → exit
  the remaining 50% at that close.
- Time exit: any remaining position exits at the close of the last bar starting at or
  before 14:30 ET (15:30 ET on a normal day; the session close on an early-close day).
  Flat by 3:30pm at the latest, flat overnight always, no exceptions.

**Guard scope (the change Ani approved, implemented exactly):** the 5-trading-day
pre-catalyst guard does NOT block day trades — a trade entered and exited within the
session is not exposed to the catalyst. Day trades are NOT allowed on the catalyst day
itself: no entry on a CPI day, FOMC decision day, jobs (Employment Situation) day or
election day (market-wide — blocks all names), and no entry in a name on its own
earnings day (blocks that name only). Sources: `h3-paper-trading/catalyst_calendar.json`
(Fed FOMC calendar; BLS CPI/jobs schedules) and `data/earnings_dates.json`.

**Sizing:** $10,000 account, 100% in the day-trade system (cash when flat). Each trade =
20% of the account value at the start of the day. Max 3 concurrent positions (max 60%
deployed). Flat sizing, no conviction sizing. Cash earns 0% (no money-market interest —
conservative, and consistent with the series; note the cash sits overnight, so a real
money-market yield would lift both D1 and the cash baseline equally).

**Costs:** primary 5 bps/side; sensitivity 10 bps/side. The gate is judged at 5 bps/side;
the 10 bps/side result is the required cost-sensitivity check (high-turnover systems die
on costs — Novy-Marx & Velikov).

**Baseline and adapted gate:** comparators are (a) buy-and-hold SPY over the same window,
(b) buy-and-hold QQQ over the same window, (c) cash (0%). The gate: beat BOTH SPY and QQQ
total return over the window AND beat cash after costs, maxDD no worse than SPY by more
than 5pp, Sharpe at least as good as SPY. Judged overall AND on the test sub-period
(H2: 2025-11-03 – 2026-11-06); the first half (H1: 2024-11-11 – 2025-10-31) is reported
for context. The rules are pre-registered a priori (not fitted to a tune period), so both
halves are effectively out-of-sample; the split is reported, not used for fitting. **If D1
makes money after costs but underperforms SPY/QQQ, it is reported as a cash-plus overlay
result, NOT a pass.**

**Validation (pre-registered):** without-top-trade sensitivity (remove the single best
day-trade, re-check the gate); robustness on nearby thresholds (profit target +2% / +4%,
stop −1.0% / −2.0%) ONLY if D1 passes the gate; day-trade diagnostics — number of trades,
win rate, average win / average loss, max consecutive losers, average holding time — and
the cost sensitivity above. Sample sizes (n trades) reported, not just point estimates.

**Variants:** ONE primary variant (D1). No sweep, no post-hoc variant shopping (~31 tests
have been run in this series; the multiple-comparison bar applies). D0/flat H3 is NOT the
comparator (different timescale) — the comparators are SPY/QQQ buy-and-hold and cash.

**Method:** 60m bars for the engine; daily bars (`data/prices/`, Close) for the 9 EMA
level and prior closes; benchmarks from daily Adj Close over the identical window.
True-window account-curve accounting — the curve is built day by day from trade P&L and
is never re-sliced (the #27 window-bug class of error does not apply, and `evaluate()` is
not used).

**Adoption note (pre-registered):** if D1 passes, adopting it is a SEPARATE decision by
Ani. Adoption would mean a new live day-trade workflow and a paper-trade phase first —
this test alone does not authorise anything live.

## Results

**Verdict: FAIL — D1 does not pass the pre-registered gate and is NOT adopted.** At the
primary cost (5 bps/side) it makes money (+6.23% over the window) but underperforms
buy-and-hold SPY (+25.6%) and QQQ (+29.0%) by ~20pp with a worse Sharpe. At 10 bps/side
it **loses money** (−5.88%). By the pre-registered classification the 5 bps result is a
cash-plus overlay, not a pass — and at 10 bps/side it is not even cash-plus. Robustness
was NOT run (pre-registered: only if D1 passes the gate). The paper trade stays flat H3.

| Period | D1 @5bps | D1 @10bps | SPY | QQQ |
|---|---:|---:|---:|---:|
| Overall 2024-11-11–2026-11-06 | **+6.23%**, Sh 0.32, DD −15.4% | −5.88%, Sh −0.21, DD −19.7% | +25.6%, Sh 0.77, DD −18.8% | +29.0%, Sh 0.68, DD −22.8% |
| H1 2024-11-11–2025-10-31 | −3.10%, Sh −0.23, DD −8.3% | −8.73% | +15.3%, Sh 0.85 | +23.1%, Sh 1.02 |
| H2 2025-11-03–2026-11-06 | +10.08%, Sh 0.87, DD −9.2% | +3.60% | +8.8%, Sh 0.68 | +4.3%, Sh 0.30 |

Gate legs, overall @5bps: beat SPY ✗ · beat QQQ ✗ · beat cash ✓ · drawdown ✓ (−15.4%
vs the −23.8% limit) · Sharpe ✗ (0.32 vs SPY 0.77). **FAIL.** H2 alone passes the gate
at 5 bps (beats SPY +8.8% and QQQ +4.3%, Sharpe 0.87 ≥ 0.68) — but the gate requires
overall AND H2, and H2 itself fails at 10 bps (+3.60% < QQQ +4.3%).

### Diagnostics (@5 bps, n = 605 trades)

- Sample: 605 trades over 209 entry days, out of 499 window days. 62 days were blocked
  market-wide by the catalyst-day rule; on 219 non-catalyst days QQQ was not up at 10:30
  (no entries); 2,115 trigger instances fired in total, 70 of them blocked by the
  name's own earnings day. The cap (3/day, top by morning gain) bound on most entry days.
- Win rate 47.3%. Average win +2.07% on notional, average loss −1.74%. **Median trade
  −0.12%** — the typical trade loses a little; the mean (+0.06%/trade) is carried by a
  right tail. Max consecutive losers: 12. Average holding time 4.1 hours.
- Money: gross P&L +$1,828 on the $10,000 account; trading costs at 5 bps/side $1,204 —
  **66% of the gross edge**; net +$623 (+6.23%). At 10 bps/side costs ≈ $2,409, more
  than the entire gross edge → net −$588. This is the Novy-Marx & Velikov point in
  concrete form: the morning-momentum edge is real but thinner than realistic
  round-trip costs for a system trading ~300 times a year.
- Exit mechanics: final exits were time 420 (69%), stop 176 (29%), trailing stop 9
  (1.5%). Only 93 trades (15%) ever had a bar CLOSE at or above +3% and took the profit
  partial. Most of the money came from riding to the 15:30 time exit, not from the
  lock-in mechanism. Best trade: CIFR 2025-07-02, +$188 (time exit). Worst: −$177.
- Without-top-trade sensitivity: removing CIFR 2025-07-02 (+$188) → overall +4.30%
  @5bps (still FAIL); H2 unchanged (the top trade sits in H1). The result is not
  single-trade dependent — it is uniformly mediocre, which is worse news, not better.

### H1 vs H2 — the regime problem

D1 **lost money in H1** (−3.10%, 299 trades, net −$310) and made all of it in H2
(+10.08%, 306 trades, net +$933). H2 (Nov 2025 – Nov 2026) was a strong
morning-momentum regime for AI names; H1 was not. A system that only works in one half
of a two-year window, and only at the optimistic cost assumption, is regime-dependent,
not robust. With ~32 tests now run in this series, a single-subperiod pass after an
overall fail carries no adoption weight.

### What this does and does not say about Mon Nov 9

Today's pattern (QQQ up, COHR +18%, AVGO +9%, WULF +9%) is exactly what D1 hunts, and
under D1's guard scope today would have been tradeable (CPI is tomorrow, not today —
day trades are blocked only ON the catalyst day). But one day is not evidence: over 605
trades and 499 days, the pattern does not beat simply holding SPY/QQQ once costs are
counted, and in the first half of the window it lost money outright. D1 also caps at 3
names × 20% — it would never have concentrated in COHR alone.

### Limitations (stated, not hidden)

1. **Resolution.** The tested trigger is the first-hour reclaim on 60m bars, not Ani's
   live 15–30 min VWAP reclaim; VWAP is degenerate at 60m (one session bar at the
   decision time) and is not used. The exact live trigger is backtestable only over
   ~60 days of 5m data — too short for a verdict.
2. **Conservative exit evaluation.** Exits are evaluated on bar closes only, so
   intrabar touches of +3% / −1.5% that do not close there are missed; the
   profit-lock engages less often (15% of trades) than a live limit-order
   implementation would. Backtesting intrabar fills honestly needs 5m/1m history that
   does not exist beyond ~60 days; using 60m highs/lows instead would be the
   sell-at-the-high trap and was not done.
3. **Earnings block uses the listed announcement date.** For after-close reporters the
   reaction session is the next day (not blocked). Effect is small (70 blocked
   triggers out of 2,185).
4. **Cash earns 0%.** Money-market interest on the (mostly idle) cash would lift D1
   and the cash baseline equally; it does not change the SPY/QQQ comparison, which is
   where D1 fails.
5. **Window.** Two years (2024-11-11 – 2026-11-06), not the 2022–2026 window of the
   position-system tests — intraday data does not exist further back from free
   sources. Coverage: all 56 tickers have 60m data across the window except CRWV
   (from 2025-03-28, its IPO) and SNDK (from 2025-02-24); both enter when their data
   starts, per the design.

### Recommendation

**Do not adopt D1.** It does not beat holding SPY/QQQ, it loses money at the realistic
10 bps/side cost, and it lost money outright in the first half of the window. The
day-trade rotation idea, tested honestly at the resolution the data allows, does not
clear the bar. The one honest route left for the exact 15–30 minute version is forward
paper-trading it live (the history to backtest it does not exist) — a separate decision
for Ani, and the H1/H2 split is a warning about how regime-dependent the pattern is,
not encouragement. Paper trade stays flat H3; the live guard for positions is
unchanged.

## Addendum — price-only (no costs), per Ani 2026-11-09

**Ani's direction (2026-11-09): "dont include trading costs just the stock price."**
D1 was re-run with trading costs set to zero — same pre-registered rules, same 60m
data, same window (2024-11-11 – 2026-11-06), same guard scope, same sizing
(script: `day-trade-rotation-test-2026-11-09-gross.py`; results:
`day_trade_rotation_results_gross.json`).

**Framing, plainly: the pre-registered gate for #32 included costs, so the verdict of
record stays FAIL and D1 stays NOT adopted. This gross view is the price-only picture
Ani asked for — it is not a re-verdict.** It is still worth reading: it separates
"the pattern has no edge" from "the pattern has an edge too thin to survive costs."
The answer is in between — even at zero cost, D1's overall return trails both
benchmarks; only in H2 does it beat them.

| Period | D1 gross (0 bps) | SPY | QQQ |
|---|---:|---:|---:|
| Overall 2024-11-11–2026-11-06 | **+19.90%**, Sh 0.85, DD −13.5% | +25.6%, Sh 0.77, DD −18.8% | +29.0%, Sh 0.68, DD −22.8% |
| H1 2024-11-11–2025-10-31 | +2.88%, Sh 0.32, DD −7.6% | +15.3%, Sh 0.85 | +23.1%, Sh 1.02 |
| H2 2025-11-03–2026-11-06 | **+16.96%**, Sh 1.37, DD −8.0% | +8.8%, Sh 0.68 | +4.3%, Sh 0.30 |

- **Overall, price-only:** +19.90% (final $11,990 on $10,000). Sharpe 0.85 is actually
  above SPY's 0.77 and the drawdown is shallower (−13.5%), but total return still
  trails SPY by 5.7pp and QQQ by 9.1pp — on a price-only basis D1 would still fail
  the gate's two return legs (beat SPY, beat QQQ). The gap to the benchmarks is not
  only a costs story.
- **H2, price-only:** +16.96% vs SPY +8.8% and QQQ +4.3% — D1 beats both benchmarks
  in the second half, with all five gate legs true on a price-only basis. Same
  regime-dependence caveat as the main run: H2 was the strong morning-momentum
  regime for AI names.
- **H1, price-only:** +2.88% (vs −3.10% net at 5 bps) — costs were the whole
  difference between losing and slightly gaining in H1, but +2.88% still trails
  SPY (+15.3%) and QQQ (+23.1%) by a wide margin.

### Diagnostics, gross (n = 605 trades — identical trades; selection is cost-independent)

- Win rate 49.3% (vs 47.3% net at 5 bps). Average win +2.09% on notional
  (+$43.96), average loss −1.71% (−$36.19). **Median trade −0.02% on notional**
  (−$0.33) vs −0.12% net — price-only, the typical trade is roughly flat; the mean
  trade is +0.16%. Max consecutive losers 12. Average holding time 4.1 hours.
- Exit mix identical to the costed run: time 420 (69%), stop 176 (29%), trailing
  stop 9 (1.5%). Only 15% of trades ever took the +3% profit partial (bar-close
  evaluation, as pre-registered).
- Without-top-trade sensitivity, gross: removing the single best gross trade
  (APLD 2025-09-22, +$198) → overall **+17.76%** (Sh 0.78, DD −14.2%); H2 unchanged
  at +16.96% (the top trade sits in H1). Still trails SPY/QQQ overall — the gross
  result is not single-trade dependent either.
- Money: total gross P&L **+$1,990** at zero cost, vs net +$623 at 5 bps/side in the
  main run.

### Reconciliation with the main run's gross headline (+$1,828 / +18.3%)

The main report quoted gross P&L of +$1,828 (+18.3%) — that was the sum of per-trade
gross P&L along the **5 bps account path**, where each day's notionals were sized off
the cost-dragged account. This addendum re-runs the engine with no cost drag, so the
account compounds slightly higher and every day's 20%-of-account notionals are
slightly larger; the identical price paths therefore produce +$1,990 (+19.90%). The
+$162 difference is purely that sizing-path/compounding effect — no rule, data or
selection changed (same 605 trades, same exits, same run diagnostics). Both figures
are correct for the path they were measured on; +19.90% is the honest standalone
price-only number.
