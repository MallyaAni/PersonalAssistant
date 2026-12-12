# Test #33 — Hybrid regime-switch system (index on worse days, volatile basket on expected good days)

**Date:** 2026-11-09 · **Paper only, no trades.** Script: `hybrid-regime-test-2026-11-09.py`
(results JSON: `hybrid_regime_results.json`; daily series: `hybrid_regime_daily.csv`)

Ani's design, her words (2026-11-09): *"on worse days stay in index and in expected good
days be in volatile stocks."* A daily regime allocation: each day the whole account is in
ONE of two legs — the INDEX leg or a fixed VOLATILE basket — decided at the open from
point-in-time information only. Full window 2022-10-03–2026-11-06, daily data.

---

## Step 1 — Data investigation (done before pre-registering the rule)

Probed live via yfinance on 2026-11-09 (OHLC download, `auto_adjust=False`):

| Input | Sourceable point-in-time over 2022-10-03–2026-11-06? | Notes |
|---|---|---|
| QQQ open gap vs prior close | **YES** | Daily Open + Adj Close for QQQ/SPY, 1,029 rows in window, no NaNs. Gap known at the open print. |
| QQQ close vs 200-day / 21 EMA at prior close | **YES** | Fetched from 2021-06-01 so EMA21 and SMA200 are fully warmed up before the window starts. |
| VIX level + 1-day change at prior close | **YES** | `data/vix_close.csv` (^VIX index closes; verified against fresh yfinance pulls in test #28). |
| KOSPI daily (^KS11) | **YES** | 1,000 rows in window (Korean holidays explain the shortfall vs 1,029 US sessions). Seoul closes before the US open, so the latest KOSPI session is known at the decision time. Sourceable — but NOT used in the primary rule (see pre-registration; adding it would be a different rule form, not a nearby threshold, and is left for a future pre-registered test if warranted). |
| Historical pre-market futures (e.g. NQ level at 09:25 ET on day t) | **NO — not sourceable point-in-time** | yfinance serves only continuous front-month DAILY futures bars (NQ=F/ES=F). A daily bar's Open/Close is not a 09:25 ET pre-market print, and its date alignment vs the cash session is ambiguous (the bar spans the overnight Globex session). Using it as "pre-market futures" would embed look-ahead/alignment error. **Excluded.** |
| Basket daily OHLC (Open + Adj Close) | **YES, with mechanical availability** | IREN, APLD, CIFR, WULF, COHR: full window. CORZ from 2024-01-24 (post-bankruptcy relist), NBIS from 2024-10-21 (relist), CRWV from 2025-03-28 (IPO). Handled by the pre-registered availability rule below — no discretion, no back-filling. |

**Consequence:** the regime rule below uses only gap + VIX + trend — every input is in
hand at the open of the day it allocates. No same-day close data enters the signal.

---

## Step 2 — Pre-registration (written BEFORE the run; nothing below was tuned on results)

### How this differs from the closed relatives (not a re-run)

- **vs R4 regime+vol (tests #12/#13):** R4 scaled exposure *inside* the single-name
  20-session rotation sleeve (vol-target sizing + regime-gated entries); when flat it
  parked in SPY between trades. It never held a fixed volatile basket, never switched
  daily, and its "regime" acted on trade entries, not on the whole account. #33 is a
  standalone daily two-leg allocation — no grades, no resets, no vol sizing.
- **vs hybrid resets E1/E2 (test #22):** those were early-exit triggers on an H3 sleeve
  position (leave the held name on an EMA/fundamental break) — a holding-period tweak
  of H3. #33 has no H3 position at all; both legs stand alone.
- **vs rotation gate V1 (test #28):** V1 used a 60-session AI-vs-software rotation
  spread to *block or allow H3 trades*; H3 still picked the stock. #33's regime rule
  directly allocates the whole account every day; there is no underlying picker.
- **vs sentiment gate (test #27):** that gate was sampled only at 20-session resets —
  the Nov 4–6, 2025 crash fell between resets and was never seen. #33 decides *daily*,
  which directly addresses that sampling failure.

### The primary variant (ONE variant — "HYB")

**Regime rule — decided at the open of day t, all three conditions required for RISK-ON:**

1. **Gap:** QQQ adjusted open gap ≥ 0.00% — `AdjOpen_t / AdjClose_{t−1} − 1 ≥ 0`
   (AdjOpen = Open × AdjClose/Close, the standard split/dividend-consistent open).
2. **Vol calm:** VIX prior close < 25.0 **AND** VIX 1-day change at prior close ≤ +10%
   (`VIX_{t−1} / VIX_{t−2} − 1 ≤ 0.10`).
3. **Trend:** QQQ prior close above its 21 EMA (`AdjClose_{t−1} > EMA21_{t−1}`, EMA on
   Adj Close, warmed from 2021-06).

If any condition fails → RISK-OFF (index leg). This is a *forecast* of a good day for
volatile names (overnight gap + calm vol + uptrend), not a reaction to the day in
progress: no input uses day-t data beyond the opening print itself.

**Volatile basket (FIXED, never changed after this writing):**
IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR — the Tier-2 neocloud/builder set plus
COHR (the name whose +18% day on 2026-11-09 prompted this test). Equal-weighted each
day across members with valid adjusted open/close on both t−1 and t (mechanical
availability: CRWV enters 2025-03-28, NBIS 2024-10-21, CORZ 2024-01-24; five members
exist from the window start). Pre-registered fallback: if fewer than 3 members are
valid on a day, that day's basket return equals the index-leg return.

**Index leg: QQQ.** Ani's actual index holding and the index the builders rotate
against; it is also the harder of the two benchmarks. SPY rejected (not her rotation
counterpart); the H3 80/20 blend rejected (would import H3's single-trade MU
dependency and conflate two systems — H3 is reported as context only).

**Switching & return accounting (implementable, no look-ahead):** full switch at the
open when the regime flips. Each day's strategy return decomposes honestly: the
overnight move (prior close → open) is earned by the leg held *into* the day; the
intraday move (open → close) is earned by the leg chosen *at* the open. On non-switch
days this equals the leg's close-to-close return. Equity starts at 1.0 at the
2022-10-03 close in the index leg. (Known small caveat: on a dividend ex-date, the
ratio-adjusted open puts the dividend into the intraday leg rather than the overnight
leg — a few bp on ~4 days/yr for QQQ, affecting only the decomposition, stated here
rather than hidden.)

**Evaluation — PRICE ONLY.** Per Ani's standing direction (2026-11-09: "dont include
trading costs just the stock price"), this test is pre-registered as price-only: no
trading costs anywhere. Switch counts and implied turnover are still reported so the
friction question stays visible.

**Gate (standard, price-only):** beat BOTH SPY and QQQ total return overall AND in
≥2 of 3 sub-periods (G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24,
G3 2025-10-27–2026-11-06); maxDD no worse than SPY by >5pp; Sharpe ≥ SPY.
Walk-forward reporting: tune 2022-10-03–2024-12-31 / test 2025-01-02–2026-11-06
(thresholds are fixed a priori above, not fitted on either). Flat H3 (+270.3%
corrected) reported as context, not as the gate. Benchmarks computed from the same
fetched prices by the same code path as the strategy (register values: SPY +111.2%
Sh 1.24 DD −18.8%; QQQ +145.6% Sh 1.14 DD −22.8% — reproduced in the run and any
deviation reported).

**Method:** corrected evaluation — the strategy's equity curve is built directly from
its own daily returns within the exact window (rescale-only normalisation, no
re-slicing of a pre-blended curve; the test #27 window bug cannot occur). Sub-period
returns compound the strategy's own daily returns inside each period's dates, for
strategy and benchmarks alike.

**Validation (pre-registered):**
- *Robustness:* 8 nearby variants, one change each — gap ≥ −0.25%; gap ≥ +0.25%;
  VIX < 20; VIX < 30; ΔVIX ≤ +5%; ΔVIX ≤ +20%; trend vs SMA200 instead of EMA21;
  trend = above EMA21 AND SMA200. Robust = ≥5 of 8 also pass the full gate (the R4
  lesson: a pass at exact thresholds only is fragile and will be called fragile).
- *Sensitivity:* remove the single best calendar month (by strategy log-return
  contribution) and re-check the gate.
- *Regime diagnostics (whipsaw is this family's known failure mode):* risk-on hit
  rate (share of risk-on days where the basket's close-to-close return beat QQQ's
  that day) and mean excess; whipsaw count (a switch followed by a flip back within
  2 trading days); average days per regime stint; days in each leg; return
  contribution split by leg (full day return attributed to the leg chosen at that
  day's open — stated convention); switch count / implied turnover.

**Adoption bar:** a gate pass alone does NOT adopt this — per the standing
multiple-comparison rule (~32 tests run), adoption would additionally need the
robustness check to pass and a separate decision by Ani. The paper trade stays
flat H3 regardless of the result.

---

## Amendment — 2026-11-09, 14:13 ET (Ani, before any results were delivered to her)

Ani's words: *"even with the hybrid it should know how and when to take profit
intraday — if it entered COHR today it would've made 12%, not the full 18, and
next day it can lose it"* and *"often market goes up at open and profit taking
towards the closes."*

Amended design (this amendment supersedes the variant structure above):

1. **PRIMARY variant is now HYB+PL — the hybrid WITH a profit-lock on the
   volatile leg.** Exact rule: on a day the account holds the volatile leg, any
   basket name that **closes up ≥ +10%** (close-to-close, adjusted) **exits at
   that close**; its slot earns the index leg's returns from the next day until
   it re-enters. **Re-entry:** the name stays out at least one full trading day
   and re-enters at the open of the first later risk-on day (earliest: the
   second trading day after the lock day). Lock state persists across regime
   flips; locks are evaluated only on volatile-leg days for names actually
   held. Threshold justification: +10% is Ani's own scale (her COHR example is
   an +18% day), and it is a ~2–3σ day for these names (basket daily σ ≈
   3–5%) — a spike, not noise. **One threshold, fixed: +10%.**
2. **SECONDARY — intraday form** (60m bars, 2024-11-11–2026-11-06, test #32's
   cache): within a risk-on day, a held name up ≥ +10% vs prior close at any
   60m bar close exits at that bar close into the index leg for the rest of the
   day, and is locked under the same re-entry rule. Reported alongside; the
   daily form carries the verdict.
3. **ABLATION — the plain hybrid** (the variant pre-registered above) is
   reported against the same gate for attribution only. It had already been
   run under the original pre-registration when the amendment arrived; the
   amendment re-designated it before its verdict was delivered, and the
   profit-lock's parameters come from Ani's brief, not from the ablation's
   results. This is an ablation, not variant shopping.
4. **NEW DIAGNOSTIC — Ani's intraday-shape claim, verified on the 60m data,**
   not assumed: for basket name-days in the 60m window where the name was up
   at midday (close of the 11:30-start bar, 12:30 ET, above prior close):
   mean first-hour return (09:30→10:30) vs mean final-90-minute return
   (close vs the 13:30-start bar's close — 60m bars do not split at 15:00;
   final-30-minute also reported), the share of such days that faded from
   their post-midday high into the close, and the mean give-back from that
   high.

Everything else in the original pre-registration stands: same regime rule,
same fixed basket, same index leg (QQQ), same gate, price-only, same
robustness set (now applied to the primary, HYB+PL), same sensitivity check.

---

## Results

**Verdict: FAIL — not adopted, in either form. The paper trade stays flat H3.**

Benchmarks reproduced exactly from the same fetched prices (full window: SPY
+111.2% Sh 1.24 DD −18.8%; QQQ +145.6% Sh 1.14 DD −22.8%), so the comparisons
are clean.

### Primary — HYB+PL (hybrid + profit-lock, daily form)

| Period | HYB+PL | SPY | QQQ | Beats both? |
|---|---:|---:|---:|:--:|
| Overall | **+633.5%** (Sh 1.26, DD **−36.1%**) | +111.2% | +145.6% | return ✓ / **DD ✗** |
| G1 2022-10-03–2023-12-29 | +94.4% (Sh 1.37) | +32.2% | +51.1% | ✓ |
| G2 2024-01-02–2025-10-24 | +332.3% (Sh 1.83) | +45.6% | +52.2% | ✓ |
| G3 2025-10-27–2026-11-06 | **−12.7%** (Sh −0.12) | +9.7% | +6.8% | ✗ |
| Tune 2022–2024 | +343.4% (Sh 1.59) | +65.1% | +89.8% | ✓ |
| Test 2025–2026 | +65.4% (Sh 0.83) | +27.9% | +29.4% | return ✓ |

Gate: beats both overall ✓, consistency 2/3 ✓, Sharpe 1.26 ≥ 1.24 ✓,
**drawdown ✗ — −36.1% vs the −23.8% limit.** The gate fails on the same leg as
the plain hybrid.

**Attribution (ablation): the profit-lock made things worse, not better.**
Plain hybrid: +1,017.8%, Sh 1.43, DD −36.2%. Adding the lock: **+633.5%
(−384pp of return), Sharpe down, drawdown unchanged (−36.1%).** The mechanism
is in the lock diagnostics:

- **191 lock events** over the window (CIFR 40, IREN 38, WULF 37, APLD 31,
  NBIS 15, CRWV 12, COHR 10, CORZ 8); 688 name-days spent locked out.
- **On the first day out after a lock, the name averaged +1.89%** (median
  +0.77%; only 47% of first-days-out were negative). A ≥+10% day in these
  names is usually day one of a multi-day run, not the top. Ani's worry —
  "next day it can lose it" — is the minority case in this data: more often
  than not, the spike continues, and exiting at the spike close amputates
  the run while the name sits in the index for at least a day.
- The drawdown the lock was meant to prevent does not come from names giving
  back spike gains the next day; it comes from broad basket crashes on days
  no lock has triggered (see ablation diagnostics), so the lock never fires
  in time to matter for the tail.

**Whipsaw diagnostics (unchanged by the lock — it does not touch regime
switching):** 374 of 1,028 days in the volatile leg; **330 switches, 228
(69%) flipped back within 2 trading days; median regime stint 2 days.**
Risk-on hit rate 58.3%, mean excess +1.16%/day — the forecast is real but the
signal has almost no persistence, and implied one-way turnover is ~660× the
account over the window (reported for visibility; the test is price-only).

**Robustness of the primary: 0 of 8 pass** (bar ≥5). Returns +182.6% to
+918.6%, every variant fails on drawdown (−34.4% to −54.5%). **Sensitivity:**
removing the best month (Dec 2023) → +396.3%, Sharpe and consistency also
fail. The failure is structural, not threshold luck — the same conclusion as
the ablation (0 of 8 there too).

### Secondary — intraday form (60m bars, 2024-11-11–2026-11-06)

Exiting at the +10% bar close instead of the day close: **+96.4%** overall
(Sh 1.01, DD −31.8%) vs window benchmarks SPY +25.6% (Sh 0.77, DD −18.8%) and
QQQ +29.0%. Beats both on return and Sharpe, **fails the drawdown leg**
(−31.8% vs the −23.8% limit) → gate FAIL. 128 intraday exits, 154 switches,
181 of 498 days in the volatile leg. Split by halves it is regime-dependent:
first half +119.0% (Sh 1.93), **second half −10.3%** (Sh −0.09). Capturing
spikes earlier helps relative to the daily form, but it loses money in the
recent half and does not fix the tail. Not a rescue.

### Ablation — plain hybrid (no profit-lock), for attribution

+1,017.8% (Sh 1.43, DD −36.2%); G1 +139.4% ✓, G2 +453.2% ✓, G3 −15.6% ✗;
tune +574.5%, test +65.7%. Gate fails on drawdown only, robustness 0/8,
best-month removal +591.1% (still fails). Always-basket context: +2,025%,
DD −64.9% — the hybrid is a risk-reduced basket, not an index strategy with
index-like risk. Worst drawdown 2023-07-13 → 2023-11-13 was spent in *both*
legs (60 index days, 27 volatile days): a grinding window where switching
kept the account exposed to whichever leg fell next. Full ablation detail in
`hybrid_regime_results.json` (`ablation_plain_hybrid`,
`ablation_diagnostics`) and `hybrid_regime_daily_ablation.csv`.

### Diagnostic — is Ani's intraday-shape claim real?

**Yes — as a description of the average day, it is real.** Basket name-days
in the 60m window with full bars: n = 3,837; up at midday: 1,915 (49.9%).
On up-at-midday days:

| Measure | Mean |
|---|---:|
| First-hour return (09:30→10:30) | **+1.83%** |
| Midday → close return | +0.05% (49.9% of days negative — a coin flip) |
| Final 90 minutes (14:30→close) | **−0.01%** |
| Final 30 minutes | +0.01% |
| Share that faded from their post-midday high into the close | **74.5%** |
| Mean give-back from the post-midday high | **−1.40%** |

The day's gains in these names are made in the first hour; after midday the
average up day goes sideways-to-down and gives back ~1.4% from its high
three times out of four. Ani's "goes up at open, profit taking towards the
close" pattern is verified. **But it does not rescue the profit-lock:**
the fade is a ~1.4% give-back on ordinary up days, while the days the lock
actually triggers on (≥+10% spikes) continue upward the next day (+1.89%
mean). The pattern and the lock operate at different scales — the lock
sells exactly the days that break the fade pattern.

### Bottom line

Three honest findings survive this test:

1. **The regime forecast works** — 58.3% hit rate, +1.16% mean excess on
   risk-on days, and the volatile days contribute all of the return.
2. **Ani's intraday-shape observation is verified** — first-hour strength,
   flat-to-fading afternoons, 74.5% of up days giving back their
   post-midday high.
3. **Neither converts into a gate-passing system.** The basket's tail
   (maxDD −36% in every form, every nearby variant) cannot be timed away —
   not at the open by a regime signal that flips every 2 days, and not at
   the close of a spike day, because spikes continue more often than they
   reverse. Return was never the problem; the drawdown leg is, and it fails
   robustly.

**Do not adopt. Do not paper-trade.** Flat H3 remains the live system.
