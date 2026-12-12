# Risk-Adjusted Selection Test — does picking the A name by predicted risk-adjusted return beat picking by highest conviction?

**Date:** 2026-11-08 · **Paper only, no trades.** Script: `risk-adjusted-selection-test-2026-11-08.py`
(results JSON: `risk_adjusted_selection_results.json`; trade logs: `trades_rasel_RA.csv`,
`trades_rasel_RB.csv`, `trades_rasel_RAa.csv`, `trades_rasel_RBa.csv`, `trades_rasel_H3R.csv`;
pick logs: `picks_rasel_RA.csv`, `picks_rasel_RB.csv`; mechanism rows:
`rasel_mechanism_rows.csv`; run log: `risk-adjusted-selection-run.log`)

## Verdict — read this first

| Variant | Overall | Sharpe | Max DD | Test | Gate | Beats flat H3 | Verdict |
|---|---:|---:|---:|---:|---|---|---|---|
| **RA Low-vol pick** (lowest predicted forward vol among A) | +88.1% | 1.13 | −20.4% | +38.9% | FAIL | No (−97.8pp) | **FAIL** |
| **RB Conviction-per-risk pick** (highest conviction / predicted vol) | +135.2% | 1.37 | −20.4% | +64.6% | FAIL | No (−50.7pp) | **FAIL** |
| Flat H3 (S1, baseline) | +185.9% | 1.57 | −21.1% | +73.3% | PASS | — | baseline |

**Neither risk-adjusted pick rule beats flat H3. Risk-adjusted selection does
not earn adoption.** The failure is not a portfolio accident — the mechanism
check (§4) shows the new rules pick *worse* realised risk-adjusted names
than highest conviction does, in both windows. The idea fails at the ranking
level, before compounding ever gets a say. Paper trade stays flat H3,
unchanged.

Benchmarks: SPY +111.2%, Sharpe 1.24, maxDD −18.8%; QQQ +145.6%, Sharpe 1.14,
maxDD −22.8%. Test benchmarks: SPY +28.2%, Sharpe 0.88; QQQ +29.7%, Sharpe 0.73.

## 1. What was tested — the problem first

H3's pick rule is the weak spot. Conviction does not rank forward returns
within grade A — the conviction diagnostic showed rank 2 beats rank 1 on
mean/median/win in both windows (overall +5.93% vs +5.50%; test +12.72% vs
+9.24%), so the top pick is effectively arbitrary. But risk *is* predictable
within A (label-predictability diagnostic: forward vol pooled IC 0.738,
forward MDD −0.596 on A-only test pairs). This test changes **selection
only**: pick the A name by predicted risk-adjusted return instead of by
highest conviction. It does not change sizing (flat 20% sleeve), the grade
rule, the reset cadence, or the exit rule. Selection is where H3's edge
lives; sizing is where every attempt has failed — this test stays on the
selection side.

Pre-registered design (fixed before running; nothing changed after seeing
results — the full spec is in the script docstring):

- **Predicted vol:** trailing 20-day annualised realised vol at the reset
  close (vol20_ann, unadjusted closes, ddof=1, × √252) — the persistence
  forecast. NOT the risk test's 23-feature ridge: it did not beat the single
  feature (vol Spearman 0.816 vs atr_frac 0.888). The forecast is the dumb
  honest one; if the selection rule works, it works on the dumb forecast.
  A candidate with no finite trailing vol is excluded from the pick; if no
  candidate has one, the pick falls back to highest conviction (counted and
  reported — it never fired: 0 fallbacks in either variant, and 0 A-name
  pairs lacked a finite vol under either definition).
- **Variants** (everything else exactly H3 — entry A/A+ only, exit anything
  below A at the reset, single position, hold through B between resets, park
  SPY when flat, 80% SPY / 20% sleeve, daily rebalance, $10k, 7.5 bps/side):
  (a) RA — lowest predicted forward vol among A/A+ names (ties → higher
  conviction, then ticker). (b) RB — highest conviction / predicted vol
  (ties → higher conviction, then ticker).
- **Gate:** the same decision gate as all prior tests (beat both SPY and QQQ
  overall AND in ≥2 of 3 sub-periods, maxDD no worse than SPY by >5pp,
  Sharpe ≥ SPY, on test AND overall) AND beat flat H3 on overall return
  without worsening drawdown or Sharpe. A variant that improves
  Sharpe/drawdown but not total return does NOT beat flat H3 under the
  agreed gate.
- **Single-trade sensitivity:** for any variant passing the gate, replace
  its largest trade with parking in SPY. No variant passed, so the check
  ran on the best variant (RB) as a diagnostic only — labelled as such.
- **Robustness:** re-run both variants with predicted vol from atr_frac
  (ATR14/price × √252). The √252 factor is a common constant across names
  at a reset and does not affect any ranking; the test is about ATR
  ordering vs realised-vol ordering.
- **Mechanism check:** at each reset with ≥3 A names and a full 20-session
  forward window, each rule's pick vs the other A names on realised
  20-session Sharpe (excess return / realised forward vol).

**Caveat stated in advance:** on the test window, high-vol names had HIGHER
forward excess returns (vol20_ann return IC +0.087 in the diagnostic), so a
low-vol pick rule may give up raw return even while it improves
risk-adjusted return. Raw total return AND risk-adjusted metrics are
reported for every variant so the trade-off is visible.

## 2. Results — full portfolio (80% SPY + sleeve)

| Variant | Overall | Sharpe | Max DD | Calmar | Tune | Test | Gates | Test subs | Trades | Win | Avg hold | Friction | Open | PASS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **RA Low-vol** | **+88.1%** | 1.13 | −20.4% | 1.02 | +34.8% | +38.9% | 1/3 | 1/2 | 23 | 57% | 43.5 d | 1.13pp | CVX | **FAIL** |
| **RB Conv/vol** | **+135.2%** | 1.37 | −20.4% | 1.43 | +42.3% | +64.6% | 2/3 | 2/2 | 11 | 64% | 72.7 d | 0.77pp | MU | **FAIL** |
| S1 flat H3 | +185.9% | 1.57 | −21.1% | 1.75 | +64.3% | +73.3% | 2/3 | 2/2 | 6 | 100% | 127 d | 0.43pp | MU | PASS |

Gate sub-periods (total return): RA G1 +10.8% (beats neither), G2 +42.1%
(beats neither), G3 +18.5% (beats both) — 1/3. RB G1 +9.7% (beats neither),
G2 +60.3% (beats both), G3 +32.6% (beats both) — 2/3.

Gate legs: RA fails overall on total return, consistency (1/3), and Sharpe
(1.13 vs SPY 1.24); its test gate fails on consistency (1/2). RB fails the
overall gate on **total return only** — +135.2% vs QQQ +145.6%, a 10.4pp
miss — while passing the drawdown and Sharpe legs overall and passing the
test gate in full (test +64.6%, subs 2/2, Sharpe 1.27, maxDD −20.4%).

### Why each variant failed

- **RA low-vol — FAIL, and it fails the way the caveat warned it might.**
  The rule systematically buys calm names — ORCL, CVX, LLY, COST, NEE,
  GOOGL — and calm names do not run. Its best trade is +31.8% (ORCL, 140
  days); no trade in the whole window exceeds +32%, against H3's MU
  +269.3% and NVDA +120.1%. The decisive reset is 2025-10-14: RA picked
  **GE** (predicted vol 0.227) over MU (predicted vol ~0.55) — GE lost
  −5.6% over the next 40 days while MU ran +269% over the hold. RA did
  pick MU once, on 2025-06-20 at $123.27, and lost −8.4% in 20 days before
  MU's grade dropped and it exited. The rule also churns: 23 trades, avg
  hold 43.5 days, vs H3's 7 trades / 127 days — the calm names keep
  dropping below A, so the sleeve rotates through them. Friction 1.13pp
  (vs 0.43pp) is real but small; the failure is the picks, not the costs.
  And the drawdown it was supposed to buy barely moved: −20.4% vs H3's
  −21.1% — the same lesson as the risk-model test, that the sleeve's
  drawdown is market-wide and the 80% SPY leg's, not the pick's.
- **RB conv/vol — FAIL, closer, same story at the decisive reset.** RB is
  nearer H3 because conviction still dominates the ratio when vols are
  similar, so it often agrees with H3 — its first trade is AVGO +84.5%
  over 220 days, and it holds names longer (avg 72.7 days). But at
  2025-10-14 it also picked **GE** over MU: GE's conviction/vol ratio
  (1.78 / 0.227 = 7.84) beat MU's (2.82 / ~0.55 = 5.13), because MU's
  volatility is exactly what the ratio penalises. RB caught MU late, on
  2025-12-10 (conviction 2.75, pred vol 0.696), for +161.9% unrealised —
  a good trade, but two months and 107pp of run after H3's entry. RB
  passes the test gate in full and fails overall on total return alone,
  which is the closest any selection variant has come — but the agreed
  gate is the gate, and flat H3 beats it by 50.7pp overall.

## 3. Single-trade sensitivity (diagnostic only — no variant passed the gate)

RB's largest trade is the late MU entry (2025-12-10, open, +161.9%).
Without it, RB falls to +88.5% overall (was +135.2%) and +31.9% on test,
PASS=False. Like H3, RB's headline rests on one open MU trade — entered
two months later and worth 107pp less. The sensitivity check does not
rescue RB; it confirms the same dependence, one reset later.

## 4. Mechanism check — the idea fails at the ranking level

47 resets overall (19 on test) with ≥3 A names and a full forward window.
Realised 20-session Sharpe = realised excess return vs SPY / realised
forward vol. Rank 1 = highest realised Sharpe among the A names at that
reset.

| Rule | n | Mean rank (lower = better) | Mean realised Sharpe | Share rank 1 | Mean realised excess |
|---|---|---:|---:|---:|---:|
| **H3 highest conviction — overall** | 47 | **2.89** | **+0.115** | 21.3% | +5.22% |
| **H3 highest conviction — test** | 19 | **2.58** | **+0.170** | 26.3% | +8.96% |
| RA low-vol — overall | 47 | 3.32 | +0.024 | 19.1% | +0.96% |
| RA low-vol — test | 19 | 3.32 | +0.023 | 15.8% | +1.06% |
| RB conv/vol — overall | 47 | 3.53 | +0.022 | 8.5% | +0.92% |
| RB conv/vol — test | 19 | 3.37 | +0.061 | 5.3% | +3.13% |
| Oracle: best A name per reset — overall / test | 47 / 19 | — | +0.319 / +0.358 | — | — |
| Oracle: average A name per reset — overall / test | 47 / 19 | — | +0.075 / +0.118 | — | — |

Three things in this table:

1. **The risk-adjusted rules pick worse realised Sharpe than highest
   conviction does, in both windows** — mean rank 3.32 / 3.53 vs 2.89
   overall, and mean realised Sharpe 0.024 / 0.022 vs 0.115. RB's
   rank-1 share collapses to 8.5% overall (5.3% on test) against H3's
   21.3% (26.3%). The portfolio failure is not bad luck in compounding;
   the rules select worse names on the very measure they were designed
   to optimise.
2. **They pick worse than the average A name.** The average A name at a
   reset carries realised Sharpe +0.075 overall (+0.118 on test). RA and
   RB picks carry +0.024 / +0.022 (+0.023 / +0.061 on test) — below
   average. Dividing by predicted vol does not find the good
   risk-adjusted names; it finds the quiet ones, and quiet names in this
   universe give up return faster than they give up vol — exactly the
   diagnostic's caveat (high-vol names had the higher forward excess,
   vol20_ann return IC +0.087 on test).
3. **Highest conviction, for all its failure on raw returns, is the best
   risk-adjusted picker of the three.** Its mean realised Sharpe (+0.115
   overall, +0.170 on test) beats the average A name (+0.075 / +0.118)
   in both windows, and its mean rank improves on test (2.58 vs 2.89).
   The conviction diagnostic's verdict stands — conviction does not rank
   *raw* returns within A (rank 2 beats rank 1) — but on *risk-adjusted*
   returns the highest-conviction pick is better than average and better
   than either risk-adjusted rule. That is a narrower claim, and it is
   the only thing in this test that favours the current pick rule.

## 5. Robustness — the verdict does not flip with ATR-based vol

| Variant | Overall | Sharpe | Max DD | Test | Gates | PASS | Beats flat H3 |
|---|---:|---:|---:|---:|---:|---:|---|
| RAa low-vol, ATR vol | +88.8% | 1.11 | −20.4% | +42.2% | 2/3 | FAIL | No |
| RBa conv/vol, ATR vol | +131.9% | 1.34 | −20.4% | +64.6% | 2/3 | FAIL | No |

Both robustness variants reproduce the headline verdicts to within 4pp.
RAa gains a gate leg (2/3 vs 1/3) on a different sub-period split but still
fails total return and Sharpe by wide margins. The failure is in the idea,
not in the vol definition.

## 6. What survives

- **Flat H3, unchanged.** The pick rule stays highest conviction — not
  because conviction is a good ranker of raw returns (it is not: the
  conviction diagnostic refuted that), but because both proposed
  replacements are worse, including on the risk-adjusted measure they
  were built for, and because H3 is the only variant in the series that
  passed the gate and survived a robustness check. The paper trade is
  untouched; first forward reset Mon Nov 24, 2026.
- **The selection problem is now bounded from three sides.** Conviction
  does not rank raw returns within A (conviction diagnostic). Predicted
  vol does not rank risk-adjusted returns within A (this test — the
  rules pick below-average realised Sharpe). And the return label itself
  is effectively unpredictable from hand features (label-predictability
  diagnostic). Within-A picking has now failed on return ranking,
  risk-adjusted ranking, and label predictability. The remaining
  untested middle ground from the conviction diagnostic — a top-2 sleeve
  — is a *portfolio-construction* variant, not a pick rule, and the
  multi-name evidence points the other way for wider sleeves; it would
  need its own pre-registered test and is not adopted on the strength
  of an observation.
- **Risk's role is settled by elimination.** As a sizing rule it fails
  (sizing-rules S2, risk-model R1). As an exit guard it fails (risk-model
  R2, hybrid-reset E1). As a selection rule it fails (this test). What
  survives is the dashboard/alert layer already approved: predicted vol
  and drawdown shown next to each holding so Ani judges exposure
  herself — information for a decision, not a rule that decides.

## 7. Reproducibility

- Script: `risk-adjusted-selection-test-2026-11-08.py` (run with `python3
  risk-adjusted-selection-test-2026-11-08.py` from this folder; exit 0,
  ~10 s plus the imported sizing module's panel build). **Re-run
  reproduced every headline number exactly** (overall totals, Sharpes,
  maxDDs, test totals, PASS flags, mechanism summary, robustness
  totals — identical to six decimals on the second run).
- Engine validation: my sleeve engine with a highest-conviction pick
  reproduces S1 exactly — max |value| difference 0.00, identical trade
  lists — so the RA/RB differences are the pick rules alone, not an
  engine artifact.
- Data: `risk_adjusted_selection_results.json` (variant records,
  single-trade, robustness, mechanism summary, benchmarks),
  `rasel_mechanism_rows.csv` (47 resets × 3 rules), `trades_rasel_*.csv`,
  `picks_rasel_*.csv`, `risk-adjusted-selection-run.log`.
- Baselines reproduced exactly on import: S1 +185.9% / Sharpe 1.57 /
  maxDD −21.1% (asserted in the sizing module).
- Logged in the experiment register (#26). Verdict delivered to Ani via the
  parent agent. Paper only — no test here placed a trade.
- **Paper trade unchanged:** flat H3, first forward reset Mon Nov 24, 2026.
