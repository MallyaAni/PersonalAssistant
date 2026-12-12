# H3 robustness check — does the grading-system pass survive?

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `h3-robustness-check-2026-11-08.py`
(results JSON: `h3_robustness_results.json`; trade logs: `trades_robust_*.csv`)

## Verdict

| Verdict-rule leg | Result | Needed | Met |
|---|---|---|---|
| Nearby variants passing the overall gate | **5 of 8** (A10, A40, A60, B30, C2) | ≥ 4 | ✅ |
| Alternate splits where H3 passes the test gate | **2 of 2** (D1, D2) | ≥ 1 | ✅ |
| Grade ranking holds on the test period alone | **Yes** — A +6.75% vs B +2.28%, C +2.83% mean excess | A > B and A > C | ✅ |
| **H3 candidate to paper-trade forward** | **YES** | all three legs | ✅ |

**H3 is the first variant in the whole series to survive a robustness check.**
R4 passed the gate and then failed its check; H3 passed the gate and passes
the check. Per the rule fixed in advance, H3 is a candidate to **paper-trade
forward** — paper only, no live money.

**Read §6 before acting on that.** The verdict rule did not include
single-trade sensitivity, and §6 shows every passing variant — H3 included —
collapses to FAIL when its single largest trade is removed. All of those
trades are still open and unrealised at the window end (MU +269.3%, SNDK
+207.5%). So the candidate status means: the pass is not a parameter accident
and not a split accident, but it is still a one-trade pass. Paper-trading
forward is the right next step precisely because it tests whether *new*
trades can carry the system — it is not a verdict that the backtest alone
proves it.

## 1. What was tested

H3 as defined in the grading-system test: 80% SPY / 20% H2 sleeve, where the
sleeve is the grade system with equal weights (value 1, veto on, entry at
A/A+ only, flat sizing, reset every 20 sessions, exit/rotate out of anything
below A, park SPY when flat), daily rebalanced to target weights. H3 as run:
overall +185.9%, 2/3 gates, maxDD −21.1%, Sharpe 1.57, test +73.3%.

The check reuses the grading test's machinery **exactly**: same analyst
stance panels, same no-sentiment limitation (A+ never fires), same 56-name
universe (54 tradeable), same yfinance prices and EDGAR facts, window
2022-10-03–2026-11-06, $10k, 7.5 bps/side. Only the parameters in the grid
vary. The H3 reproduction was asserted against the grading test before the
grid ran: +185.9%, Sharpe 1.57, maxDD −21.1%, test +73.3% — reproduced
exactly.

Benchmarks: SPY +111.2%, Sharpe 1.24, maxDD −18.8%; QQQ +145.6%, Sharpe 1.14,
maxDD −22.8%. Test benchmarks (original split): SPY +28.2%, Sharpe 0.88,
maxDD −18.8%; QQQ +29.7%, Sharpe 0.73, maxDD −22.8%.

One run bug, fixed and re-run: the first run crashed at the end of section F
(a `KeyError` — the single-trade loop looked up a sleeve key for the D
variants, which have no sleeve of their own). All grid results were already
computed and identical in the re-run; the fix only restricted that loop to
A/B/C variants. The verdict and JSON below come from the clean re-run.

## 2. Results — all variants

Overall gate = beat BOTH SPY and QQQ on total return overall AND in ≥2 of 3
sub-periods, maxDD no worse than SPY by >5pp (limit −23.8%), Sharpe ≥ SPY.
"PASS" = overall gate AND test gate on the original 2025-01-02–2026-11-06
test period. DD margin = overall maxDD minus the −23.8% limit, in pp
(positive = passes the drawdown leg).

| Variant | Overall | Max DD | DD margin | Sharpe | Gates | Test | Overall gate | Full PASS |
|---|---:|---:|---:|---:|---:|---:|---|---|
| **H3 (reproduction)** | **+185.9%** | −21.1% | +2.64pp | 1.57 | 2/3 | +73.3% | PASS | **PASS** |
| A10 reset 10 | +167.1% | −23.7% | +0.06pp | 1.48 | 2/3 | +65.8% | PASS | FAIL — test consistency (1/2 subs) |
| A40 reset 40 | +184.2% | −21.4% | +2.34pp | 1.55 | 2/3 | +73.6% | PASS | **PASS** |
| A60 reset 60 | +180.1% | −21.4% | +2.34pp | 1.44 | 2/3 | +82.6% | PASS | **PASS** |
| B10 90/10 blend | +123.3% | −19.8% | +3.96pp | 1.44 | 2/3 | +49.6% | FAIL — total (misses QQQ) | FAIL |
| B30 70/30 blend | +262.3% | −22.6% | +1.20pp | 1.62 | 2/3 | +99.2% | PASS | **PASS** |
| B40 60/40 blend | +354.8% | −24.0% | −0.27pp | 1.63 | 2/3 | +127.2% | FAIL — drawdown | FAIL |
| C2 value weight 2 | +185.9% | −21.1% | +2.64pp | 1.57 | 2/3 | +73.3% | PASS | **PASS** |
| C3 value weight 3 | +118.4% | −20.2% | +3.52pp | 1.23 | 2/3 | +46.9% | FAIL — total, Sharpe (1.23 vs 1.24) | FAIL |

Trade detail: A10 12 trades, win 58%, avg win +37.8% / avg loss −7.4%, avg
hold 63 d. A40 5 trades, win 100%, avg win +46.8%, avg hold 152 d. A60 5
trades, win 100%, avg win +40.3%, avg hold 156 d. B30/B40/B10 6 trades each,
win 100%, avg win +40.0%, avg hold 127 d (same sleeve as H3). C2 5 trades,
win 100%, avg win +55.4%, avg hold 152 d. C3 11 trades, win 82%, avg win
+40.8% / avg loss −10.5%, avg hold 85 d.

### Reading the grid

- **Reset cadence barely matters (A).** 10/20/40/60 sessions give +167% to
  +186% overall with the same 2/3 gates. The only failure is A10, and only on
  test consistency — its drawdown margin is +0.06pp, the thinnest in the
  grid, the same coin-flip territory R4 lived in. Longer resets trade less
  (5 trades vs 12) and hold longer (152–156 d vs 63 d) with no return cost.
- **Blend weight is monotonic in return and drawdown (B).** More sleeve =
  more return (+123% → +355%) and more drawdown (−19.8% → −24.0%). The
  70/30 blend (B30) passes everything at +262.3%, Sharpe 1.62. The 60/40
  blend fails only the drawdown leg, by 0.27pp. The 90/10 blend is too
  diluted to beat QQQ.
- **Value weight 2 changes nothing; value weight 3 breaks it (C).** C2
  reproduces H3's headline numbers exactly (+185.9%, Sharpe 1.57, maxDD
  −21.1%, test +73.3%) with one fewer trade (5 vs 6) — on this universe,
  moving value from 1 to 2 votes does not change which names grade A at
  any reset that matters. C3 (value 3, the H1 sleeve as an 80/20 blend)
  falls to +118.4% and fails total and Sharpe (1.23 vs 1.24). This is the
  same finding as the grading test: value-at-3 does not reproduce on our
  universe.
- **The drawdown leg is not a coin flip here — except at the edges.** Margins
  run +0.06pp (A10) to +3.96pp (B10); five of the eight nearby variants clear
  it by more than 1pp. Contrast R4's robustness check, where the margin
  flipped sign twice across target vols. The two failures on this leg (B40
  −0.27pp, and A10's +0.06pp pass) are both at the grid's edges.

## 3. Alternate walk-forward splits (D) — H3 parameters exactly

| Split | Test window | H3 test return | Bench SPY / QQQ | Test Sharpe (SPY) | Test maxDD (SPY) | Sub-slices | Test gate |
|---|---|---:|---:|---:|---:|---:|---|
| D1 | 2024-01-02–2026-11-06 | +158.0% | +60.7% / +65.3% | 1.59 (1.15) | −21.1% (−18.8%) | 2/2 | **PASS** |
| D2 | 2025-07-01–2026-11-06 | +63.1% | +20.7% / +20.7% | 1.74 (1.15) | −13.4% (−8.9%) | 2/2 | **PASS** |

Both alternate splits pass every leg of the test gate. D1's test window
includes all of 2024, a year the original test period never saw, and H3 beats
both benchmarks there by ~95pp. D2's drawdown margin is thinner (+0.5pp
against its −13.9% limit) but it passes. Tune never corroborates strongly
here either — but unlike R4, the test leg does not depend on which split you
pick.

## 4. Grade ranking on the test period alone (E)

At each reset in the test period only (2025-01-02–2026-11-06), H2 weights,
mean 20-session forward excess return vs SPY:

| Grade | n | Mean excess | Median | Win rate |
|---|---:|---:|---:|---:|
| **A** | 98 | **+6.75%** | +3.03% | 61.2% |
| B | 291 | +2.28% | +0.43% | 52.6% |
| C | 795 | +2.83% | +0.68% | 53.7% |
| A+ | 0 | — | — | — |

**The ranking holds on unseen data alone, and it is stronger there than
overall** (A was +3.60% mean over the full window, +6.75% on the test period
alone). A beats B and C on mean, median and win rate. C edges B slightly on
mean in this slice (+2.83% vs +2.28%) — the leg only requires A to beat both,
which it does by 3.9–4.5pp. This is the first selection signal in the series
whose ranking survives an unseen-period-only check.

## 5. What the pass is made of

The passing variants share a sleeve of 5–6 trades, 100% win rate, average
holds of 127–156 days, average wins of +40–55%. The H2 sleeve's closed trades
are KLAC +13.7%, AVGO +33.4%, ANET +39.3%, NVDA +120.1% (300 d), META +1.4%,
KLAC +31.9%. The open position at window end is MU, entered 2025-10-14 at
$186.85, +269.3% unrealised ($690.00). A60's sleeve differs: its open trade
is SNDK, entered 2025-11-11, +207.5% unrealised.

## 6. Single-trade sensitivity (F) — the qualification on the verdict

For H3 and each passing variant, the single largest contributing trade
replaced by parking in SPY from its entry date, everything else unchanged:

| Variant | Largest trade | Without it: overall | Without it: test | PASS without it |
|---|---|---:|---:|---|
| H3 | MU 2025-10-14, open, +269.3% | +114.6% (was +185.9%) | +30.1% | **FAIL** |
| A40 | MU 2025-10-14, open, +269.3% | +113.3% (was +184.2%) | +30.3% | **FAIL** |
| A60 | SNDK 2025-11-11, open, +207.5% | +107.7% (was +180.1%) | +35.4% | **FAIL** |
| B30 | MU 2025-10-14, open, +269.3% | +137.8% (was +262.3%) | +30.7% | **FAIL** |
| C2 | MU 2025-10-14, open, +269.3% | +114.6% (was +185.9%) | +30.1% | **FAIL** |

Every passing variant collapses without its largest trade. Without MU, H3
misses QQQ overall (+114.6% vs +145.6%) and fails test consistency and test
Sharpe — the same result as in the grading test. And every one of those
trades is **open and unrealised** at the window end: the backtest's final
values mark MU at $690 and SNDK at its window-end price. If MU gives back a
third of its run, the pass is gone. The robustness check proves the pass is
not a parameter or split accident; it does not prove the system can find the
next MU. Only forward paper-trading can test that.

## 7. Recommendation

**H3 is a candidate to paper-trade forward — paper only, no live money.**
That is what the pre-registered rule says, and all three legs pass with
margin to spare on two of them (5 of 8 nearby variants, 2 of 2 splits,
ranking stronger on unseen data alone than overall).

Paper-trading forward should be defined before it starts, not improvised:
track the H2 sleeve exactly as tested (equal weights, value 1, veto on,
entry A/A+ only, reset every 20 sessions, 80/20 blend, daily rebalance),
log every reset decision and grade, and judge it after a fixed window
against the same gate — not by whether MU keeps rising. The first thing to
watch is the open MU position: it is the trade the whole backtest rests on,
and its exit (grade below A at a reset) is the first real out-of-sample
event for the system.

What survives regardless of what paper-trading shows: the grades rank
forward returns on our universe, on unseen data alone (A +6.75% vs B +2.28%,
C +2.83% per 20 sessions), and vol scaling remains the only robust
drawdown fix from the earlier checks. If paper-trading fails, the grade
ranking is still a usable selection signal for holdings already owned —
it was never only a rotation engine.
