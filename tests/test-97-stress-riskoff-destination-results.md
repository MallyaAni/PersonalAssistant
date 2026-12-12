# Test #97 — Stress-gated risk-off destination: park in the leading defensive basket instead of QQQ on stress days

**RESULT: FAIL. Recommendation: DROP. Live #72 stays QQQ risk-off.**

Registered 2026-12-10 (pre-registration filed before any simulation).
Window 2022-10-03 → 2026-11-04. Costs 7.5 bps × Σ|Δ| at each open rebalance.
Live #72 untouched throughout; this was a research-only variant. Runs in
parallel with test #96 (lookback sensitivity); #96's files were not touched.

## Verdict

| | Costed total | Price-only total | Sharpe (costed) | MaxDD (costed) | Sub-periods vs #72 | Bars |
|---|---|---|---|---|---|---|
| **#72 (live, QQQ risk-off)** | **+706.85%** | **+1,291.37%** | 1.370 | −33.60% | — | — |
| #33 (paper) | +618.17% | — | — | — | — | — |
| **#97 — defensive parking on stress days** | **+662.34%** | **+1,240.53%** | 1.344 | −33.60% | 1 of 3 | **4 of 7 sub-bars — FAIL** |
| QQQ | +159.03% | — | 1.217 | −22.77% | — | — |
| SPY | +120.30% | — | 1.320 | −18.76% | — | — |

The arm misses #72 by **−44.51pp costed (−50.84pp price-only)** and beats
#33 costed by +44.17pp. It passes the Sharpe guardrail (1.344 vs SPY
1.320) and the drawdown rule (MaxDD −33.60%, identical to #72's), but
those are not wins — they only say the failure was not a blow-up.

Bars (frozen in the registration):

| Bar | #97 |
|---|---|
| 1a. Costed > #72 (+706.85%) AND > #33 (+618.17%) | ✗ (+662.34%) |
| 1b. Price-only > #72 (+1,291.37%) | ✗ (+1,240.53%) |
| 2. Costed > QQQ (+159.03%) and SPY (+120.30%) | ✓ |
| 3. Beats #72 in ≥2 of 3 sub-periods (costed) | ✗ (1 of 3: G1 only) |
| 4. Sharpe ≥ SPY 1.32 | ✓ (1.344) |
| 5. Drawdown rule (within −40%, else 5:1 excess) | ✓ (−33.60%) |
| **PASS** | **NO** |

Sub-periods, costed: G1 **+104.17%** (beats #72's +87.09%), G2 +267.22%
(vs #72 +289.28%), G3 +1.68% (vs #72 +10.79%).

## Mechanism: the war pattern fired once and did not repeat

The whole effect lives in 26 stress days plus 6 exit days — every other
day the arm is byte-identical to #72 (same risk-on leader, same QQQ
parking; the risk-on leader is a pure function of price data, not
holdings). Compounded over the 26 stress days the defensive parking made
**+3.09% vs QQQ's +6.28% — a −3.19pp gap**. With the 6 exit days (the
switch-back cost and the overnight leg off defensive weights) the
relative shortfall is ~5.5%, which is the whole −44.51pp costed gap
against #72's final equity. Extra switch cost is only +1.95pp of total
cost (0.5640 vs #72's 0.5445) — costs are not the story; the stress-day
price action is.

Per-episode breakdown (variant vs QQQ, strict episode and episode + exit
day; exit day = first non-stress day after the episode, which captures
the switch-back cost):

| Episode | Days | Held | Strict gap | + Exit-day gap |
|---|---|---|---|---|
| Oct 4, 2022 | 1 | Energy | +0.46pp | +1.71pp |
| Oct 7–20, 2022 | 10 | Energy ×10 | **+5.81pp** | **+7.24pp** |
| Aug 6, 2024 | 1 | Staples | −0.36pp | −1.72pp |
| Apr 4–17, 2025 | 10 | Staples ×9, Energy ×1 | −0.89pp | +0.34pp |
| Apr 22–23, 2025 | 2 | Staples ×2 | −2.97pp | −4.70pp |
| Mar 30–31, 2026 | 2 | Energy ×2 | **−5.23pp** | **−8.54pp** |

Readings:

1. **The Oct 2022 episode is the war pattern Ani named, and it worked
   there.** Energy held all 10 days of the Oct 7–20 stretch, +2.01% while
   QQQ fell −3.81% — the single biggest win in the test (+5.81pp
   strict, +7.24pp with the exit day). G1 is the only sub-period the
   arm wins, entirely on this episode.
2. **It did not repeat.** In 4 of 6 episodes the defensive parking
   lost. The Apr 2025 tariff shock — the closest thing to a war-style
   stress event in the window — went the wrong way: Staples held 9 of
   10 days in the Apr 4–17 episode while QQQ fell less than the
   defensives, and the Apr 22–23 snapback punished the parking hardest
   (QQQ +4.95% over the two days vs defensives +1.98%; +7.91% vs
   +3.20% with the exit day). Being out of tech means missing the
   snapback too.
3. **VIX ≥ 30 did not mean tech falling.** QQQ ROSE +6.28% compounded
   over the 26 stress days. The worst episode, Mar 30–31, 2026, had
   QQQ up +2.60% over the two stress days while Energy fell −2.63% —
   the stress signal fired on days tech was rising. This is the point
   Ani raised on the Dec 9 call: high VIX is fear, not a promise that
   energy leads or tech falls.
4. **Cybersecurity never led on a stress day (0 of 26).** The parking
   was Energy 14 days, Staples 12 days, Cybersecurity 0 days. The
   AI-concern tear in cyber did not translate into defensive leadership
   when stress actually fired.
5. **The parking never interrupted a risk-on stretch.** All 6 entries
   came from QQQ parking and all 6 exits went back to QQQ (5 counted
   transitions plus the first run day, which starts parked defensive
   with no predecessor row; zero RISKON→DEF or DEF→RISKON
   transitions). Stress episodes always sat inside QQQ-parking
   stretches — the defensive leg only ever replaced QQQ, never a
   risk-on basket.

## Controls — all 10 pass (no verdict was read before they did)

- (a) Verbatim harness reproduces #33: +1,017.8% price-only (published),
  +1,078.9% (engine), +618.17% costed.
- (b) QQQ-always risk-off mode reproduces #72 exactly: +706.85% costed /
  +1,291.37% price-only, 70 switches. Forced-Builders fidelity
  0.00e+00 vs the verbatim costed control.
- (c) Data control: the AdjOpen construction (aligned Open × AdjClose/Close)
  reproduces `engine_ohlc` AdjOpen for NVDA to the cent — max |Δ| $0.0050
  over 1,367 days (bar: < $0.02).
- (d) Defensive-basket construction: standalone totals match #94 exactly
  (Energy +41.57%, Cybersecurity +217.96%, Staples +83.41%).
- (e) Gate-logic unit check: threshold −∞ parks defensively on every
  risk-off day with the independently recomputed leader; threshold +∞ is
  byte-identical to the QQQ-always run (max |Δret| = 0.00e+00).

## Data and feasibility (as registered)

- **Feasibility re-verified before simulation** (`test-97-feasibility.py`,
  `test-97-feasibility.json`): 26 stress days, 0 on risk-on days, 26 on
  risk-off days (G1 11, G2 13, G3 2) — identical to #95 in every cell.
  Strict consecutive-run episodes (6): Oct 4, 2022 (1); Oct 7–20, 2022
  (10); Aug 6, 2024 (1); Apr 4–17, 2025 (10); Apr 22–23, 2025 (2);
  Mar 30–31, 2026 (2). Note: #95 listed the Oct 2022 span as one
  11-day episode; strictly, Oct 5–6, 2022 were non-stress days, so the
  span is two runs totalling the same 11 days.
- **Defensive opens:** reused `test-93-opens-aligned.csv` (54-name
  panel) and `test-94-opens-cyber-aligned.csv` (5,145 cyber opens, 0
  violations). VIX closes from `data/vix_close.csv` via
  `Chassis33.vix_full`, exactly the regime gate's timing.
- **Thin-sample caveat (pre-registered):** the test was powered for a
  large effect only. The effect found is negative and concentrated:
  the −44.51pp costed gap is a ~5.5% relative shortfall on 32 days,
  driven by two episodes (Mar 2026, Apr 22–23 2025) against one win
  (Oct 2022). A small total gap would not have been a verdict on the
  idea; this gap is not small, and it points the wrong way.

## Recommendation: DROP

- **Do not adopt the stress-gated risk-off destination.** The arm fails
  the pre-registered bars (1a, 1b, 3) under a neutral prior. The
  war pattern is real in exactly one episode and does not generalize
  across the six stress episodes in-window; QQQ rose on net over the
  stress days, so "out of tech" was the wrong side of the trade more
  often than the right side.
- **Live #72 stays QQQ risk-off.** Nothing changes: no risk-off change,
  no basket-set change, no regime-gate change, no grading change, no
  dashboard change, no cron change. The May 3, 2027 judgment clock is
  unaffected — the variant was tracked separately and is now closed.
- **What adoption would have changed (for the record):** on VIX prior
  close ≥ 30 days the system would park in the leading defensive basket
  (Energy/Cybersecurity/Staples by 20-session strength) instead of QQQ;
  the May 3 judgment clock would have needed Ani's call on reset vs
  continue; and the defensive names would have needed grading-universe
  onboarding (EDGAR + SIDES + tone pickup, per the grading parity rule)
  before going live. None of that is triggered.
- **No further repair is proposed from this test.** The two remaining
  designs from #95's repair list — a lower threshold (~20) and a stress
  override of the regime gate — were already assessed in #95: ~20 is
  not stress (p95 of risk-on prior VIX) and the override is a different
  system, not a repair of this one. The war-pattern question has now
  been tested in its only feasible form on this window and failed.

## Files

- Pre-registration: `files/test-97-stress-riskoff-destination-registration.md`
- Register entry: `experiment-register.md`, `### #97`
- Feasibility: `files/test-97-feasibility.py`,
  `files/test-97-feasibility.json`
- Script: `files/test-97-stress-riskoff-destination.py`
- Results: `files/test-97-stress-riskoff-destination-results.json`
- This report: `files/test-97-stress-riskoff-destination-results.md`
