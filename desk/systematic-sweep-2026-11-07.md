# Systematic Sweep — 12 Pre-Registered Combos, Walk-Forward
**Date run:** 2026-11-08 · **Starting capital:** $10,000 · **Costs:** 7.5 bps/side, no slippage/tax
**Test window:** 2022-10-03 to 2026-11-06 (1,029 trading days; signals from 2022-01-03, 200-day warm-up)
**Script:** `systematic-sweep-2026-11-07.py` in this folder · **Trade logs:** `trades_sweep_C01.csv` … `trades_sweep_C12.csv` in this folder
**Data:** yfinance daily closes 2022-01-03..2026-11-06, 55 tickers (reused the /tmp/pullback price cache; re-verified: SPY $685.24 on 2025-10-27 → $735.29 on 2026-11-06, QQQ $628.09 → $656.10, matching the dashboard exactly). Split-adjusted Close for signals, Adj Close for total-return benchmarks / parked SPY.

## Verdict first — NONE PASS. Stay 100% SPY/QQQ. Do not trade rotation live, and do not run further tweaks of this rule family.

| # | Combo | Overall total | Gates | Max DD | Sharpe | Tune rank / legs | Test total | PASS / FAIL |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| C01 | Balanced direct, 9-EMA exit, all, full, park SPY | +186.1% | 2/3 | −62.7% | 0.69 | #10 / 0 of 3 | +108.3% | **FAIL — drawdown, Sharpe** |
| C02 | Balanced direct, weekly-21 exit, all, full, park SPY | +708.7% | 3/3 | −51.8% | 1.25 | #2 / 1 of 3 | +149.8% | **FAIL — drawdown (only leg failed)** |
| C03 | Balanced retrace-21, weekly-21 exit, all, full, park SPY | −65.8% | 0/3 | −82.7% | −0.24 | #11 / 0 of 3 | −62.5% | **FAIL — everything** |
| C04 | Balanced retrace-50, weekly-50 exit, all, full, park SPY | −53.3% | 0/3 | −62.0% | −0.14 | #12 / 0 of 3 | −47.9% | **FAIL — everything** |
| C05 | Strong retrace-21, weekly-21 exit, volatile, full, park SPY | +233.5% | 3/3 | −64.5% | 0.79 | #4 / 1 of 3 | +30.7% | **FAIL — drawdown, Sharpe** |
| C06 | Strong retrace-21, weekly-21 exit, all, full, park SPY | +70.8% | 0/3 | −35.3% | 0.58 | #8 / 0 of 3 | −2.4% | **FAIL — total, consistency, drawdown, Sharpe** |
| C07 | Strong retrace-50, weekly-50 exit, volatile, full, park SPY | +660.1% | 1/3 | −61.5% | 1.12 | #1 / 2 of 3 | +41.5% | **FAIL — consistency, drawdown, Sharpe** |
| C08 | Strong retrace-21, 2x ATR trailing exit, volatile, full, park SPY | −10.0% | 1/3 | −78.5% | 0.19 | #3 / 1 of 3 | −66.1% | **FAIL — everything (tune winner collapses on test)** |
| C09 | Balanced retrace-21, weekly-21 exit, all, 80/20 blend | +59.2% | 0/3 | −23.3% | 0.69 | #5 / 1 of 3 | +8.6% | **FAIL — total, consistency, Sharpe** |
| C10 | Strong retrace-21, weekly-21 exit, volatile, 80/20 blend | +140.2% | 1/3 | −18.2% | 1.21 | #7 / 0 of 3 | +34.1% | **FAIL — total, consistency, Sharpe (by 0.03)** |
| C11 | Strong direct, weekly-21 exit, volatile, full, park SPY | +97.7% | 1/3 | −69.4% | 0.58 | #9 / 0 of 3 | +27.0% | **FAIL — total, consistency, drawdown, Sharpe** |
| C12 | Faber monthly, SPY/QQQ only (200-day SMA, else cash) | +54.6% | 0/3 | −10.9% | 0.93 | #6 / 1 of 3 | +9.8% | **FAIL — total, consistency, Sharpe** |
| — | SPY buy-hold (total, Adj Close) | +111.2% | — | −18.8% | 1.24 | benchmark | +28.2% | benchmark |
| — | QQQ buy-hold (total, Adj Close) | +145.6% | — | −22.8% | 1.14 | benchmark | +29.7% | benchmark |

**Decision gate (agreed in advance, same as before):** beat BOTH SPY and QQQ total return overall AND in at least 2 of 3 sub-periods, max drawdown no worse than SPY by more than 5pp, Sharpe at least as good as SPY. **A combo passes only if it passes that gate on the unseen test period (2025-01-02–2026-11-06) AND overall. No combo passes either leg fully, let alone both.** The closest is C02: it passes return, consistency (3/3 gates) and Sharpe overall, and return and Sharpe on the test period — and fails only the drawdown leg, in both periods (−51.8% vs SPY −18.8%). Relaxing the drawdown leg after seeing that would be moving the goalposts, so the verdict stands: FAIL.

## 1. Benchmarks per period

| Period | SPY total | SPY Sharpe | SPY maxDD | QQQ total | QQQ Sharpe | QQQ maxDD |
|---|---:|---:|---:|---:|---:|---:|
| Overall 2022-10-03–2026-11-06 | +111.2% | 1.24 | −18.8% | +145.6% | 1.14 | −22.8% |
| Tune 2022-10-03–2024-12-31 | +65.1% | 1.61 | −10.0% | +89.8% | 1.54 | −13.6% |
| Test 2025-01-02–2026-11-06 (unseen) | +28.2% | 0.88 | −18.8% | +29.7% | 0.73 | −22.8% |
| G1 2022-10-03–2023-12-29 | +32.2% | 1.49 | −10.0% | +51.1% | 1.67 | −11.2% |
| G2 2024-01-02–2025-10-24 | +46.4% | 1.34 | −18.8% | +54.8% | 1.25 | −22.8% |
| G3 2025-10-27–2026-11-06 | +8.5% | 0.65 | −8.9% | +5.0% | 0.33 | −14.8% |
| 2025 Jan–Oct 2025-01-02–2025-10-24 | +16.9% | 1.03 | −18.8% | +21.4% | 1.09 | −22.8% |

Note the tune period was a much easier Sharpe bar than the overall window (SPY Sharpe 1.61 in tune vs 1.24 overall) — a combo had to beat 1.61 in tune to earn the Sharpe leg there. Only C07 did (1.85).

## 2. Walk-forward — the tune winners do not survive the unseen test

Combos were ranked in the tune period (2022-10-03–2024-12-31) by gate legs passed (return beats both / drawdown within 5pp of SPY / Sharpe ≥ SPY), tie-break tune total return. Then judged on the test period.

| Tune rank | Combo | Tune total | Tune legs | Test total | Test gate legs passed | What happened on test |
|---:|---|---:|---:|---:|---|---|
| #1 | C07 Strong retrace-50, volatile | +440.5% | 2/3 | +41.5% | 1 of 4 (return only) | Fails consistency (1/2 sub-slices), drawdown (−61.5% vs −18.8%), Sharpe (0.62 vs 0.88) |
| #2 | C02 Balanced direct, weekly-21 | +216.3% | 1/3 | +149.8% | 3 of 4 (all but drawdown) | Passes return, consistency fails 1/2 sub-slices, drawdown −51.8% |
| #3 | C08 Strong retrace-21, ATR exit | +166.1% | 1/3 | −66.1% | 0 of 4 | Collapses completely out-of-sample |
| #4 | C05 Strong retrace-21, volatile | +147.7% | 1/3 | +30.7% | 1 of 4 (return only) | Fails consistency, drawdown, Sharpe |
| #5 | C09 Balanced retrace-21 blend | +46.0% | 1/3 | +8.6% | 1 of 4 (drawdown only) | Fails return, consistency, Sharpe |
| #6 | C12 Faber monthly | +41.1% | 1/3 | +9.8% | 1 of 4 (drawdown only) | Fails return, consistency, Sharpe |
| #7 | C10 Strong retrace-21 blend | +78.5% | 0/3 | +34.1% | 2 of 4 (return, drawdown) | Fails consistency, Sharpe (0.86 vs 0.88, by 0.02) |
| #8 | C06 Strong retrace-21, all | +75.3% | 0/3 | −2.4% | 0 of 4 | Fails everything on test |
| #9 | C11 Strong direct, weekly-21 | +51.2% | 0/3 | +27.0% | 1 of 4 (return, sub-slice only) | Fails total (27.0% < QQQ 29.7%), consistency, drawdown, Sharpe |
| #10 | C01 Balanced direct, 9-EMA exit | +37.7% | 0/3 | +108.3% | 3 of 4 (all but drawdown) | Passes return, consistency (2/2 sub-slices), Sharpe — drawdown −47.5% kills it |
| #11 | C03 Balanced retrace-21 | −11.5% | 0/3 | −62.5% | 0 of 4 | Loses in both periods |
| #12 | C04 Balanced retrace-50 | −12.2% | 0/3 | −47.9% | 0 of 4 | Loses in both periods |

This is the point of the walk-forward: **the #1 tune-ranked combo (C07) and the #3 (C08) both fail the unseen test on risk, and C08 loses two-thirds of its value there.** Picking the best tune-period combo would have picked a loser. No combo passes the test gate, so there is no "winner" to adopt.

## 3. Results — overall detail

| Combo | Total | Final $10k | Ann. | Sharpe | Max DD | Calmar | Trades | Win % | Avg win | Avg loss | Avg hold (days) | % time invested | Frictionless | Friction drag | MaxDD $ on $523k |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C01 | +186.1% | $28,610 | +29.3% | 0.69 | −62.7% | 0.47 | 117 | 35.9% | +10.9% | −4.0% | 6.6 | 75.3% | +291.5% | 105.4pp | −$327,829 |
| C02 | +708.7% | $80,873 | +66.6% | 1.25 | −51.8% | 1.29 | 11 | 63.6% | +44.8% | −7.3% | 86.4 | 98.5% | +732.1% | 23.4pp | −$270,732 |
| C03 | −65.8% | $3,422 | −23.1% | −0.24 | −82.7% | −0.28 | 33 | 33.3% | +7.6% | −7.6% | 27.6 | 88.6% | −63.6% | 2.2pp | −$432,325 |
| C04 | −53.3% | $4,666 | −17.0% | −0.14 | −62.0% | −0.27 | 16 | 31.3% | +7.9% | −10.3% | 58.3 | 90.6% | −51.8% | 1.6pp | −$324,219 |
| C05 | +233.5% | $33,354 | +34.2% | 0.79 | −64.5% | 0.53 | 9 | 66.7% | +32.2% | −13.1% | 70.4 | 61.6% | +240.4% | 6.8pp | −$337,272 |
| C06 | +70.8% | $17,084 | +14.0% | 0.58 | −35.3% | 0.40 | 13 | 46.2% | +11.4% | −4.4% | 57.8 | 73.0% | +75.6% | 4.8pp | −$184,452 |
| C07 | +660.1% | $76,009 | +64.1% | 1.12 | −61.5% | 1.04 | 5 | 40.0% | +333.3%* | −12.7% | 153.0 | 74.3% | +667.5% | 7.4pp | −$321,637 |
| C08 | −10.0% | $8,998 | −2.5% | 0.19 | −78.5% | −0.03 | 23 | 26.1% | +25.5% | −10.3% | 14.7 | 32.8% | −5.2% | 4.8pp | −$410,443 |
| C09 | +59.2% | $15,922 | +12.0% | 0.69 | −23.3% | 0.52 | 33 (sleeve) | 33.3% | +7.6% | −7.6% | 27.6 | 88.6% sleeve | +60.0% | 0.8pp | −$121,766 |
| C10 | +140.2% | $24,025 | +23.9% | 1.21 | −18.2% | 1.31 | 9 (sleeve) | 66.7% | +32.2% | −13.1% | 70.4 | 61.6% sleeve | +140.6% | 0.3pp | −$95,003 |
| C11 | +97.7% | $19,772 | +18.1% | 0.58 | −69.4% | 0.26 | 12 | 50.0% | +39.0% | −18.1% | 62.3 | 72.7% | +104.7% | 6.9pp | −$363,131 |
| C12 | +54.6% | $15,459 | +11.2% | 0.93 | −10.9% | 1.03 | 5 switches | 80.0%† | +12.8%† | −5.8%† | 154.4 | 87.9% in SPY/QQQ | +55.9% | 1.3pp | −$56,798 |
| SPY | +111.2% | $21,124 | +20.0% | 1.24 | −18.8% | 1.07 | — | — | — | — | — | 100% | — | — | −$98,090 |
| QQQ | +145.6% | $24,561 | +24.5% | 1.14 | −22.8% | 1.08 | — | — | — | — | — | 100% | — | — | −$119,078 |

\* C07 "avg win +333.3%" is the mean of two wins: PLTR +657.1% and WULF +9.4%. It is not a typical win — see §5.
† C12 "trades" are completed monthly holding periods (switches), not rotation trades; win rate is the share of completed holding periods with a positive return. C12 was in SPY 883 days, QQQ 21 days, cash 125 days; one SPY position is still open at window end.

### Gate sub-periods (total return, continuous run)

| | G1 | G2 | G3 | Beats BOTH in |
|---|---:|---:|---:|---|
| C01 | +104.1% | +7.1% | +34.8% | G1, G3 (G2 misses both) |
| C02 | +72.8% | +127.8% | +109.1% | **G1, G2, G3** |
| C03 | +23.4% | −51.4% | −41.0% | none |
| C04 | +1.4% | −21.2% | −42.5% | none |
| C05 | +54.4% | +67.7% | +29.8% | **G1, G2, G3** |
| C06 | +49.3% | +31.1% | −12.4% | none (G1 misses QQQ, G2 misses QQQ) |
| C07 | +22.7% | +1013.6% | −43.8% | G2 only |
| C08 | +109.2% | +24.4% | −65.6% | G1 only |
| C09 | +30.7% | +20.9% | +1.0% | none |
| C10 | +36.2% | +48.7% | +18.2% | G3 only |
| C11 | +51.0% | +138.6% | −44.9% | G2 only |
| C12 | +13.0% | +38.7% | −2.0% | none |
| **SPY** | **+32.2%** | **+46.4%** | **+8.5%** | — |
| **QQQ** | **+51.1%** | **+54.8%** | **+5.0%** | — |

## 4. The two closest combos, and why they still fail

**C02 — Balanced direct, weekly-21 exit — is the best combo in the sweep and the only one that passes the Sharpe leg overall (1.25 vs SPY 1.24) and all 3 gate periods.** The exit is the whole difference from C01: same Balanced entry, but exiting on a weekly close below the 21 EMA instead of a daily close below the 9 EMA turns +186.1% / 117 trades / 6.6-day holds into +708.7% / 11 trades / 86-day holds, win rate 35.9% → 63.6%, avg win +10.9% → +44.8%. Its trades: CLS +115.6% (238 days), SNDK +125.5% (103 days, Feb–Jul 2026), META +26.5%, QQQ +13.1%. But it fails the one leg that matters for holding it: max drawdown −51.8% overall and −51.8% on the test period, 33.0pp worse than SPY. The portfolio peaked after the SNDK exit in July 2026 and then rode the crash in CIFR (−16.4%), the open COP position, and the SPY park leg. A +708% headline with a −52% drawdown is not a pass under the gate we agreed, and the test period shows the drawdown is not a tune-period artefact.

**C10 — Strong retrace-21, 80/20 blend — is the closest on risk.** Max drawdown −18.2% (passes, 0.6pp better than SPY), Sharpe 1.21 (misses SPY 1.24 by 0.03), overall +140.2% (misses QQQ +145.6% by 5.4pp), gates 1/3. It is the pullback blend reproduced (see §6). On the test period it beats both benchmarks' totals (+34.1% vs +28.2% / +29.7%) and passes drawdown, but fails consistency (1/2 sub-slices) and Sharpe (0.86 vs SPY test 0.88, by 0.02). Two near-misses by 0.02–0.03 on Sharpe are not a pass, and they rest on the same 9 trades as C05.

## 5. C07 — the tune winner is one trade

C07 (Strong retrace-50, volatile) ranked #1 in tune (+440.5%, Sharpe 1.85) and finished +660.1% overall. It is 5 trades. One of them is PLTR: Strong Buy trigger Dec 15, 2023 at $18.20, retrace entry Dec 19, 2023 at $17.95, exit Feb 6, 2026 at $135.90 — **+657.1% over 534 days**. The other four trades compound to **−28.5%** (MU −1.5%, CRDO −11.1%, WULF +9.4%, NBIS −25.5%). Without PLTR, C07 loses money. And on the unseen test period C07 is +41.5% overall but −43.8% in G3, with max drawdown −61.5%. A system whose entire edge is one 534-day trade that happened to be held through a 7x run is not a system — it is a lottery ticket that happened to pay. The walk-forward caught exactly this: it looked best in tune and failed on test.

## 6. Calibration — what reproduced, what did not

- **Exact reproductions (same numbers as the prior reports):** C03 R21 −65.8% / 33 trades, C04 R50 −53.3% / 16 trades, C05 pullback +233.5% / 9 trades, C09 R21-blend +59.2%, C11 V6b +97.7% / 12 trades. The sweep engine is the same engine as those tests.
- **C05 note:** the sweep's retrace definition adds a reach-within-5-days requirement that the pullback test did not have. It changed nothing — same 9 trades, same +233.5% — because Strong Buy triggers on volatile names are already at/above the 21 EMA when they fire.
- **C10 within 0.1pp** of the pullback blend (+140.2% vs +140.3%): rounding / slice-boundary difference, not a different result.
- **C01 vs decisive V1:** +186.1% here vs +138.5% (momentum tie-break) / +435.3% (Sharpe tie-break) in the decisive report. Differences: this sweep's tradeable universe includes QQQ (the decisive V1 excluded it), and entries start only at the window start (2022-10-03) rather than carrying positions entered during the warm-up. The drawdown is consistent (−62.7% vs −58.8% to −61.4% in the decisive runs), which is the robust part. The total-return spread across implementations (+138% / +186% / +435%) is the known implementation fragility of single-position rotation — it does not change any verdict, because every implementation fails drawdown.
- **C08 vs wider-exit V6a:** not directly comparable — V6a was a direct Strong Buy entry with an ATR exit; C08 is a retrace entry with an ATR exit. C08's tune/test split (+166.1% → −66.1%) is itself the finding.

## 7. What this does and does not show

- **Does show:** (1) Across 12 pre-registered combos and a walk-forward split, no version of this 9/21 reclaim family passes. (2) The tune winners fail out-of-sample — C07 on risk and consistency, C08 catastrophically (−66.1% on test). Picking the best tune combo would have picked a loser. (3) The weekly-21 exit is the single biggest improvement in the family (C01 → C02: +186% → +709%, 117 trades → 11, win rate 36% → 64%) — and it still fails, on drawdown alone. (4) The slow Faber rule (C12) has the smallest drawdown in the sweep (−10.9%, −$56,798 on $523k) but underperforms buy-and-hold in every period (+54.6% overall vs SPY +111.2%; tune +41.1% vs +65.1%; test +9.8% vs +28.2%) — it spends too much time in cash during rallies and still catches part of the crash (G3 −2.0%).
- **Does not show:** that no rotation system of any kind could ever beat SPY/QQQ — it shows these 12 combos, as defined here, do not, on this data, under this gate, in-sample or out-of-sample. It also does not show that the weekly-21 exit is useless as a *holding* rule: C02's exit is what let CLS/SNDK/META run, and it may be worth keeping as an exit for positions already owned — that is a different claim from "trade this rotation live," and it was not tested as a standalone holding rule here.
- **Regime note:** gate periods were pre-defined; sub-period labels are descriptive, not a separate test. Signals are a recomputed proxy (trendline gate omitted, as documented in the decisive test), and single-position total returns have been shown to be implementation-fragile. The drawdown, win/loss-asymmetry, and walk-forward failures are consistent across every implementation so far.

## 8. Method — fixed in advance

- **Grid:** the 12 combos in the verdict table, pre-registered in the task. No combos added or dropped after seeing results.
- **Definitions:** Balanced Buy = 5-condition (daily close above 9 EMA reclaim + confluence ≥2 + weekly not in downtrend + QQQ above pivot + volume above 20-day average + catalyst guard 2026-10-27→11-06). Strong Buy = 8-condition (two consecutive closes above 9 EMA + confluence ≥2 + weekly OK + QQQ gate + no guard + volume + close above 200-day SMA for ticker and QQQ + Hurst 2-of-3 + regime UP). Retrace = reach EMA within 5 days, pull back (close ≤ EMA) within 10 days of trigger, reclaim (close > EMA) to enter; fresh trigger resets the watch. Exits: daily close below 9 EMA / Friday close below weekly EMA / 2x ATR(14) trailing stop (stop = highest close since entry − 2×ATR). Tie-break fixed: highest 20-day momentum. Single position (blends: 80% SPY / 20% sleeve, daily rebalanced). Universe: 53 tradeable names (all 55 except SPY and VIXY); volatile: 17 names. Park: SPY Adj Close when flat; blends' sleeves hold cash when flat.
- **Faber (C12):** at each month-end, hold SPY if SPY close > its 200-day SMA, else QQQ if QQQ close > its 200-day SMA, else cash. Switch pays 7.5 bps per side. Initial position set at the 2022-09-30 month-end decision, held from 2022-10-03.
- **Walk-forward:** tune 2022-10-03–2024-12-31 (rank by gate legs passed, tie-break tune total return); test 2025-01-02–2026-11-06 (unseen). Pass requires the gate on test AND overall. Test gate: test total beats both benchmarks' test totals; beats both in both test sub-slices (2025-01-02–2025-10-24 and G3); test maxDD no worse than SPY's test maxDD by more than 5pp; test Sharpe ≥ SPY's test Sharpe. Overall gate as in prior tests.
- **Costs, window, benchmarks:** $10k, 7.5 bps/side, no slippage/tax, no look-ahead, entry/exit at signal close. Benchmarks are Adj Close total return. Friction is small for the long-hold combos (C02 drag 23.4pp, C05 6.8pp, C12 1.3pp) and large only for the churny one (C01 drag 105.4pp over 117 trades) — costs are not the story for the failures that matter.
- **No fundamental data** was used (price/volume only) — the fundamental score is left blank per the skill, not filled with a neutral placeholder.

## 9. Recommendation

**Stay 100% SPY/QQQ. Do not trade rotation live — not C02, not C07, not C10, not Faber.**

This was the last rotation test in the series, done the honest way: 12 combos pre-registered, all reported, and a walk-forward split so a tune-period winner had to prove itself on unseen data. None did. The closest, C02, fails only on drawdown — but drawdown is the leg that decides whether a person can actually hold the thing, and −51.8% is not holdable. The tune winner, C07, is one PLTR trade. Faber, the slowest and safest rule, underperforms buy-and-hold everywhere.

Keep what is useful as guardrails for holdings already owned — catalyst guard, QQQ-below-200-day wait, level alerts, 8pm/8am notes as a decision aid — not as a rotation engine. The weekly-21 EMA exit is worth remembering as a holding rule for existing positions (it is what let C02's winners run), but that is a separate, untested claim, not a reason to trade rotation live. **Do not run further tweaks of this 9/21 reclaim rule family.**

*End of report. Backtest only — no trades were placed, no orders, no positions changed.*
