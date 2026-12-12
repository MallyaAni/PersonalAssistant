# Test #35 — Vol-scaled hybrid (test #33's plain hybrid + volatility scaling on the volatile leg)

**Date:** 2026-11-09 · **Paper only, no trades.** Script: `vol-scaled-hybrid-test-2026-11-09.py`
(results JSON: `vol_scaled_hybrid_results.json`; daily series: `vol_scaled_hybrid_daily.csv`)

Ani approved this test on 2026-11-09 (tapped "Yes, test the vol-scaled hybrid") and
added: *"make sure you are doing it properly."* This test changes **ONE variable**
relative to test #33 and nothing else.

---

## Pre-registration (written BEFORE the scaled run; nothing below was tuned on results)

### Base design — identical to test #33's PLAIN hybrid (the ablation)

- Same regime rule, decided at the open of day t, point-in-time only — RISK-ON iff
  ALL of: (1) QQQ adjusted open gap ≥ 0.00%; (2) VIX prior close < 25.0 AND VIX
  1-day change at prior close ≤ +10%; (3) QQQ prior close above its 21 EMA.
- Same FIXED volatile basket: IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR,
  equal-weighted across members valid on both t−1 and t; <3 valid → basket
  return = index return that day (mechanical availability, as #33).
- Same index leg: QQQ. Same accounting as #33: the overnight move (prior
  close → open) is earned by the allocation held *into* the day; the intraday
  move (open → close) is earned by the allocation set *at* the open. Equity
  starts at 1.0 at the 2022-10-03 close, 100% index leg.
- **NO profit-lock** (it failed in #33 and is not part of this test).
- Same data: #33's cached OHLC (`data/hybrid_ohlc/`) and `data/vix_close.csv`,
  reused unchanged; the regime series is #33's frozen rule on the same data.
- Control obligation: the plain hybrid is re-run inside this test and must
  reproduce #33's ablation (+1,017.8%, Sharpe 1.43, maxDD −36.2%) before any
  scaled number is trusted. If it does not reproduce, the test stops and says so.

### The single change — volatility scaling of the volatile leg

On a risk-on day t, the basket weight is

> **w_t = min(1.00, max(0.25, TARGET_VOL / TRAILING_VOL_t))**

and the portfolio is **w_t in the basket sleeve + (1 − w_t) in the index leg
(QQQ)** — the remainder sits in QQQ, **NOT cash**. On risk-off days the basket
weight is 0 (100% QQQ), exactly as #33. The basket sleeve internally remains
equal-weighted across valid members, exactly as #33; scaling acts only on the
sleeve's portfolio weight.

- **Vol estimate (point-in-time only):** TRAILING_VOL_t = sample standard
  deviation (ddof=1) of the basket's daily close-to-close returns over the
  **prior 20 sessions** (sessions t−20 … t−1), × √252. The basket return
  series is #33's own (equal-weight mean of valid members; <3 valid → QQQ
  return). Every input is a close on or before t−1 — nothing from day t or
  later enters the estimate. Computed on the full fetched history (from
  2021-06), so the first window day already has a full 20-session lookback.
- **Rebalancing:** w_t is recomputed at **every open** (daily), and the
  portfolio is rebalanced to the new weights at that open. The overnight leg
  of day t is earned at the weights set at the open of t−1; the intraday leg
  at the weights set at the open of day t — the same convention as #33's leg
  switches, generalised to weights.
- **TARGET_VOL = 40% annualized — fixed.** Justification from the basket's
  trailing-vol distribution, measured on the input series before any scaled
  result existed (trailing-20d basket vol, all 1,028 window days): min
  38.2%, p5 52.6%, p25 67.2%, median 76.7%, p75 86.3%, p95 113.3%, max
  130.5%; on risk-on days: p25 65.4%, median 75.2%, mean 76.4%. The basket is
  far hotter than single-name intuition — it essentially never trades below
  ~38% trailing vol. 40% is therefore the vol of the basket's **calmest
  regime** — approximately the lowest trailing vol the basket ever attains —
  so the rule runs the leg at full size only when the basket is as calm as
  it ever gets, and scales down in proportion to how much hotter than calm
  the basket is running. (Input-implied consequence, stated in advance: at
  a 40% target the mean w on risk-on days will be ≈ 0.55 and w = 1 will be
  rare; the floor binds only if trailing vol exceeds 160%, which never
  occurs in the window, so the floor is a stated safeguard, not an active
  ingredient.) This is the same vol-targeting form the series has used
  throughout (exposure = min(1, target / 20-day realised vol), floor 0.25 —
  tests #12/#17), with the target set for THIS basket's vol scale.
- **FLOOR = 0.25, CAP = 1.00 — fixed** (the series convention).

### Evaluation — PRICE ONLY, gate unchanged

Per Ani's standing direction (2026-11-09), price-only: no trading costs
anywhere. Daily rebalancing turnover is reported (mean |Δ basket weight|) so
the friction question stays visible. Window 2022-10-03–2026-11-06; corrected
evaluation exactly as #33 (equity built from the strategy's own daily
returns inside the exact window; the test #27 window bug cannot occur).
Benchmarks from the same fetched prices by the same code path (register:
SPY +111.2% Sh 1.24 DD −18.8%; QQQ +145.6% Sh 1.14 DD −22.8%).

**Gate (standard):** beat BOTH SPY and QQQ total return overall AND in ≥2 of
3 sub-periods (G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24,
G3 2025-10-27–2026-11-06); maxDD no worse than SPY by >5pp (**limit
−23.8%**); Sharpe ≥ SPY (1.24). Walk-forward reporting: tune
2022-10-03–2024-12-31 / test 2025-01-02–2026-11-06. Flat H3 (+270.3%
corrected) as context only.

**THE success question of this test:** does vol scaling bring the hybrid's
maxDD inside −23.8% while keeping its return edge over SPY/QQQ? The
return/drawdown tradeoff vs #33's plain hybrid (+1,017.8% / −36.2%) is
reported explicitly, including return surrendered per point of drawdown
removed.

### Validation (all pre-registered)

- **Robustness:** the identical test at TARGET_VOL = 30% and = 50% (±10pp),
  everything else frozen. A gate pass only at exactly 40% is **fragile** and
  will be called fragile; "robust pass" requires both neighbours to pass too.
- **Sensitivity:** remove the single best calendar month (by the scaled
  strategy's log-return contribution) and re-check the gate.
- **Diagnostics carried over from #33:** regime switches, flip-backs within
  2 days, median stint, risk-on hit rate and mean excess (these describe the
  frozen signal and should match #33 — if they don't, something other than
  sizing changed and the attribution is void). Plus the sizing diagnostics:
  distribution of w on risk-on days (mean/median/min/max, share at cap,
  share at floor), average basket exposure over all days, mean daily |Δ
  basket weight|.
- **Drawdown anatomy:** the scaled strategy's worst peak-to-trough episode —
  dates, depth, the basket's and QQQ's cumulative returns over the episode,
  the w path through it (value at the peak, mean/min during the episode),
  and trailing vol at the peak vs at the trough. Stated risk in advance:
  trailing vol is backward-looking — if the worst drawdown begins from low
  trailing vol (w still near its high), scaling cannot have helped, and the
  report must say so plainly. The plain hybrid's worst episode is reported
  alongside for comparison.

**Multiple-comparison honesty:** 34 tests precede this one. A marginal pass
is not a candidate; adoption would additionally need the robustness bar above
and a separate decision by Ani. The paper trade stays flat H3 regardless.

---

## Results

**Verdict: FAIL — not adopted. The paper trade stays flat H3.**

**The success question, answered directly: NO.** Vol scaling cut the hybrid's
max drawdown from −36.2% to **−28.5%** — a real, mechanically clean
improvement — but the gate limit is −23.8%, and −28.5% is still 4.7pp
outside it. Both robustness neighbours fail the same leg, monotonically, so
the shortfall is structural, not threshold luck. Scaling removed about a
fifth of the drawdown; it needed to remove a third.

**Control reproduction check (required before trusting the scaled run):**
the plain hybrid re-run inside this test reproduces test #33's ablation
**exactly** — +1,017.8%, Sharpe 1.43, maxDD −36.2%. Benchmarks also
reproduce (SPY +111.2% Sh 1.24 DD −18.8%; QQQ +145.6% Sh 1.14 DD −22.8%).
Attribution is clean: the regime diagnostics of the scaled run are
**identical** to the control's (330 switches, 228 flip back within 2 days,
median stint 2 days, risk-on hit rate 58.3%, mean excess +1.16%/day) —
sizing changed the risk, not the signal.

### Primary — vol-scaled hybrid (target 40%, floor 0.25)

| Period | Scaled | SPY | QQQ | Beats both? |
|---|---:|---:|---:|:--:|
| Overall | **+644.3%** (Sh **1.60**, DD **−28.5%**) | +111.2% | +145.6% | return ✓ / **DD ✗** |
| G1 2022-10-03–2023-12-29 | +110.8% (Sh 1.97) | +32.2% | +51.1% | ✓ |
| G2 2024-01-02–2025-10-24 | +263.0% (Sh 2.12) | +45.6% | +52.2% | ✓ |
| G3 2025-10-27–2026-11-06 | −2.7% (Sh 0.06) | +9.7% | +6.8% | ✗ |
| Tune 2022–2024 | +347.5% (Sh 2.16, DD −22.1%) | +65.1% | +89.8% | ✓ |
| Test 2025–2026 | +66.3% (Sh 0.96) | +27.9% | +29.4% | ✓ |

Gate: beats both overall ✓, consistency 2/3 ✓, Sharpe 1.60 ≥ 1.24 ✓,
**drawdown ✗ — −28.5% vs the −23.8% limit.** One leg fails, the same leg as
#33, by less than half the previous margin (4.7pp vs 12.4pp).

### The tradeoff vs #33's plain hybrid

| | Plain (#33) | Scaled (#35) | Δ |
|---|---:|---:|---:|
| Total return | +1,017.8% | +644.3% | −373.5pp |
| Sharpe | 1.43 | **1.60** | +0.17 |
| Max drawdown | −36.2% | −28.5% | +7.8pp removed |

Headline arithmetic: **373.5pp of return surrendered for 7.8pp of drawdown
removed — ≈48pp of return per point of drawdown.** On a risk-adjusted basis
the trade was favourable (Sharpe 1.60 is the best in the hybrid family and
equals flat H3's 1.60, on +644% vs H3's +270%); on the gate's absolute
drawdown leg it is not enough. The expensive part of the bargain is
symmetric exposure-cutting: w averaged 0.55 on risk-on days (median 0.53,
range 0.31–0.95; never at the 1.00 cap, never at the 0.25 floor), so the
leg ran at roughly half size through the strong G1/G2 runs as well as the
crashes — average basket exposure across all days was 0.20 of the account.
Daily rebalancing churn is large (mean |Δ basket weight| 0.175/day,
weights changed on 539 days) — reported for visibility; the test is
price-only.

### Drawdown anatomy — where scaling helped, and where it could not

The scaled strategy's worst episode is a **different episode** from the
plain hybrid's — scaling demoted the old worst case and exposed the next
one:

- **2023 episode (plain's worst, basket-driven): 2023-07-13 → 2023-11-13.**
  Basket −52.3% cumulative, QQQ −0.4% (flat). Plain hybrid −36.2%; scaled
  **−21.5%**. Scaling worked here, cutting ~14.7pp: trailing vol had
  registered the basket's deterioration and the index leg gave the reduced
  exposure somewhere flat to sit.
- **2025 episode (scaled's worst, index-led): 2025-01-22 → 2025-04-08,
  −28.5%, recovered 2025-05-16.** Basket −52.4%, **QQQ −21.6%**. Only 13 of
  the 54 episode days were risk-on — the regime was mostly OFF — yet the
  account still lost 28.5%, because on risk-off days it is 100% in an index
  that itself fell 21.6%, and the 13 risk-on days at reduced weight added
  basket losses on top. Plain hybrid lost −33.4% over the same episode;
  scaling gained only ~4.9pp here.
- **Did exposure fall before the worst days?** Partially. At the 2025 peak,
  trailing vol was 64.0% (below the basket's ~75% median but far above
  calm), so w was already cut to **0.63** before the episode began — the
  drawdown did not start from full exposure. As the crash developed,
  trailing vol rose to 107.2% at the trough and w fell (episode mean 0.40,
  min 0.34): the scaler kept cutting, but backward-looking vol necessarily
  lags — the largest cuts arrived after much of the basket damage was done.
  And no value of w fixes the deeper problem in this episode: **a two-leg
  long-only system cannot draw down less than its safer leg's own crash
  plus whatever residual risk-on exposure it carries.** QQQ's −21.6% slide
  is the floor; −28.5% is that floor plus 13 days of half-size basket.

### Robustness (±10pp on the target — everything else frozen)

| Target | Total | Sharpe | MaxDD | Gate |
|---|---:|---:|---:|:--:|
| 30% (mean w 0.41) | +475.8% | 1.59 | −26.8% | FAIL — drawdown only |
| **40% (primary)** | +644.3% | 1.60 | −28.5% | FAIL — drawdown only |
| 50% (mean w 0.68) | +821.3% | 1.59 | −30.1% | FAIL — drawdown only |

**0 of 2 neighbours pass; the primary is not a fragile near-miss at a lucky
threshold — the whole neighbourhood fails the same leg, smoothly and
monotonically** (tighter scaling buys ~1.7pp of drawdown per 10pp of
target). Extrapolating that slope, reaching −23.8% would need a target near
15–20% — mean w ≈ 0.25, i.e. mostly QQQ with a small basket tilt, a
different exposure profile from the one pre-registered, not a nearby
variant of it. (Stated as an observation of the monotone pattern, not run.)

**Sensitivity:** removing the best month (Dec 2023) → +466.1%, gate still
fails on drawdown only. The failure is not carried by one month.

### Bottom line

1. **Vol scaling does what it mechanically promises** — same signal, same
   switches, Sharpe up (1.43 → 1.60), drawdown down (−36.2% → −28.5%),
   return still far ahead of both benchmarks overall and in 2 of 3
   sub-periods. It is the only mechanism in this series that has ever
   improved the hybrid's drawdown — consistent with tests #12/#13's
   finding that vol scaling is the robust part.
2. **It does not do enough.** The gate's drawdown leg fails at the primary
   target and at both neighbours. The residual drawdown is dominated by an
   episode where the *index leg itself* crashed −21.6% — basket sizing
   cannot go below that floor.
3. **G3 remains negative** (−2.7%; plain was −15.6% — scaling helped there
   too, just not past zero): the recent-regime weakness of the whole
   hybrid family is reduced, not cured.

**Do not adopt. Do not paper-trade.** Flat H3 remains the live system. If
this family is ever revisited, the honest open problem is the index leg's
own tail (e.g. what the account holds on risk-off days), not further
tuning of the basket's size — and that would be a new pre-registered test,
not a tweak of this one.
