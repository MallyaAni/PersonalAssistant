# Test #36 — Defensive risk-off leg (test #35's vol-scaled hybrid, risk-OFF leg: QQQ → SHY)

**Date:** 2026-11-09 · **Paper only, no trades.** Script: `defensive-leg-hybrid-test-2026-11-09.py`
(results JSON: `defensive_leg_hybrid_results.json`; daily series: `defensive_leg_hybrid_daily.csv`)

Ani approved this test on 2026-11-09 (tapped "Yes, test a defensive risk-off leg").
It changes **ONE variable** relative to test #35 and nothing else — the holding on
risk-off days.

---

## Data note (checked before pre-registering)

Defensive-leg candidates fetched with the identical yfinance call and cache format
as test #33's data (`Ticker.history`, 2021-06-01 → 2026-11-09, `auto_adjust=False`),
saved to `data/hybrid_ohlc/SHY.csv` and `data/hybrid_ohlc/SCHD.csv`:

| Series | Window rows (of 1,029 QQQ sessions) | NaNs in window | Total return 2022-10-03–2026-11-06 | Annualised vol | MaxDD in window |
|---|---:|---:|---:|---:|---:|
| **SHY** (iShares 1–3yr Treasury) | 1,029 | 0 | +15.51% | 1.97% | **−1.58%** (2023-05-04 → 2023-07-06) |
| SCHD (dividend equity, sensitivity only) | 1,029 | 0 | +78.84% | 13.69% | −16.12% (to 2025-04-08) |

- **SHY is genuinely defensive inside the window**: worst single day −0.42%,
  annualised vol ~2% vs QQQ's equity vol. It carries a small positive yield
  (total return +15.5% over 4.1 years on adjusted prices).
- **SHY is not cash — stated honestly:** across calendar 2022 (the rate shock,
  mostly *before* this window opens) its total return was −3.77%; short-duration
  Treasuries lose money when rates rise fast. Inside the test window its worst
  peak-to-trough is only −1.58%, because the worst of the 2022 shock predates
  2022-10-03 — the pre-registration does not claim SHY is drawdown-proof, only
  that it does not share equity crashes.
- SCHD is an equity fund: it fell −16.1% into the same April 2025 trough as the
  index. It is a *less-bad equity*, not a defensive asset — which is exactly why
  it is only a sensitivity check on the leg choice.

---

## Pre-registration (written BEFORE the run; nothing below was tuned on results)

### Base design — identical to test #35's vol-scaled hybrid

- Same frozen regime rule, decided at the open of day t, point-in-time only —
  RISK-ON iff ALL of: (1) QQQ adjusted open gap ≥ 0.00%; (2) VIX prior close
  < 25.0 AND VIX 1-day change at prior close ≤ +10%; (3) QQQ prior close above
  its 21 EMA. (Test #33's rule, reused unchanged on #33's cached data.)
- Same FIXED volatile basket: IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR,
  equal-weighted across members valid on both t−1 and t; <3 valid → basket
  return = index (QQQ) return that day (mechanical availability, as #33/#35).
- Same vol scaling on risk-on days: **w_t = min(1.00, max(0.25, 0.40 /
  TRAILING_VOL_t))**, TRAILING_VOL = sample std (ddof=1) of the basket's daily
  close-to-close returns over sessions t−20…t−1, × √252, point-in-time only;
  w recomputed at every open. On risk-on days the portfolio is w_t basket +
  (1 − w_t) QQQ — **unchanged from #35**.
- **NO profit-lock** (it failed in #33 and is not part of this family).
- Same accounting as #33/#35: the overnight move (prior close → open) is
  earned by the allocation held *into* the day; the intraday move (open →
  close) is earned by the allocation set *at* the open. Equity starts at 1.0
  at the 2022-10-03 close, in the risk-off allocation.
- Same data: #33's cached OHLC (`data/hybrid_ohlc/`) and `data/vix_close.csv`,
  reused unchanged, plus the SHY/SCHD files from the data note above.
- **Control obligations:** both ancestors are re-run inside this test and
  must reproduce before any new number is trusted — #35 primary (+644.3%,
  Sharpe 1.60, maxDD −28.5%) and #33 plain hybrid (+1,017.8%, Sharpe 1.43,
  maxDD −36.2%). If either does not reproduce, the test stops and says so.

### The single change — the risk-OFF leg

> **On risk-off days the account holds 100% SHY (the DEFENSIVE leg) instead of
> 100% QQQ.** In #35, risk-off days were 100% QQQ; the risk-on allocation
> (w basket + (1−w) QQQ) is byte-identical to #35. Nothing else changes.

**Why this is the variable to test (from #35's own anatomy):** vol scaling cut
the basket-driven 2023 drawdown (−36.2% → −21.5%) but the worst episode *moved*
to Jan–Apr 2025 — an index-led crash (QQQ −21.6%) in which only 13 of 54 days
were risk-on, yet the account still lost −28.5% because on the other 41 days it
sat in the falling index. #35's conclusion: a long-only two-leg system's
drawdown floor is its safer leg's own crash. This test attacks that floor
directly by making the off leg something that does not crash with equities.

### Evaluation — PRICE ONLY, gate unchanged

Per Ani's standing direction (2026-11-09), price-only: no trading costs
anywhere. Window 2022-10-03–2026-11-06; corrected evaluation exactly as
#33/#35 (equity built from the strategy's own daily returns inside the exact
window; the test #27 window bug cannot occur). Benchmarks from the same
fetched prices by the same code path (register: SPY +111.2% Sh 1.24
DD −18.8%; QQQ +145.6% Sh 1.14 DD −22.8%).

**Gate (standard, unchanged):** beat BOTH SPY and QQQ total return overall
AND in ≥2 of 3 sub-periods (G1 2022-10-03–2023-12-29, G2 2024-01-02–2025-10-24,
G3 2025-10-27–2026-11-06); maxDD no worse than SPY by >5pp (**limit −23.8%**);
Sharpe ≥ SPY (1.24). Walk-forward reporting: tune 2022-10-03–2024-12-31 /
test 2025-01-02–2026-11-06. Flat H3 (+270.3% corrected) as context only.

**THE success question of this test (pre-registered):** does the defensive
off-leg bring maxDD inside the −23.8% gate limit while keeping the return
edge over SPY/QQQ — and at what return cost vs #35 (+644.3% / −28.5%)?

### Validation (all pre-registered)

- **Opportunity-cost accounting (the known risk of this design — REQUIRED).**
  The regime rule whipsaws (median risk-off stint ≈ 2 days in #33/#35), so a
  defensive off-leg pays for crash protection with missed snap-backs. Report:
  (a) the compounded QQQ close-to-close return across all risk-off days vs
  the compounded SHY return across the same days — the total index return
  the defensive leg gave up, in return points; (b) the drawdown actually
  avoided on those days — max peak-to-trough of the QQQ-only path compounded
  over risk-off days only, vs the same for SHY, plus the Jan–Apr 2025
  episode specifically (QQQ vs SHY cumulative, risk-off-day count); (c) the
  worst risk-off stints where being defensive hurt most (consecutive
  risk-off days ranked by QQQ-minus-SHY compounded return — the snap-backs
  missed), with dates and magnitudes. The verdict discussion must weigh
  (a)+(c) against (b) with numbers, not just cite the drawdown.
- **Drawdown anatomy:** the primary's worst peak-to-trough episode — dates,
  depth, which leg(s) bled, QQQ/SHY/basket cumulative returns over the
  episode, risk-on/off day counts, w path. Did the floor actually move vs
  #35's Jan–Apr 2025 episode?
- **Sensitivity (pre-registered as sensitivity, NOT variant shopping):** the
  identical test with the off-leg as (i) **cash at 0%** and (ii) **SCHD**.
  Report the full gate for each and state whether the GATE VERDICT — not
  just the return — depends on the defensive-leg choice.
- **Sensitivity:** remove the single best calendar month (by the primary's
  log-return contribution) and re-check the gate.
- **Regime diagnostics identical to #35's** (switches, flip-backs within
  2 days, median stint, risk-on hit rate, mean excess): the signal is
  frozen, so these must match #35 exactly — if they don't, something other
  than the off-leg changed and the attribution is void.

**Multiple-comparison honesty:** 35 tests precede this one. A marginal pass
is not a candidate; adoption would additionally need a separate decision by
Ani. The paper trade stays flat H3 regardless of the result.

---

## Results

**Verdict: FAIL — not adopted. The paper trade stays flat H3.** The primary
misses the gate on the drawdown leg only, by 0.06pp (−23.86% vs the −23.8%
limit) — the closest fail in the hybrid family, and still a fail: the bar
was fixed in advance, and at 36 tests run, a margin this size is a coin
flip, not a near-pass to round up. Both sensitivity legs fail the same leg,
so the verdict does not depend on the defensive-leg choice.

**Control reproduction check (required before trusting the new run):**
both ancestors reproduce **exactly** inside this test — plain hybrid
+1,017.8% / Sh 1.43 / DD −36.2% (#33) and vol-scaled +644.3% / Sh 1.60 /
DD −28.5% (#35). Benchmarks also reproduce (SPY +111.2% Sh 1.24 DD −18.8%;
QQQ +145.6% Sh 1.14 DD −22.8%). Regime diagnostics of the primary are
**identical** to #35's (330 switches, 228 flip back within 2 days, median
stint 2 days, risk-on hit rate 58.3%, mean excess +1.16%/day; sizing
identical too — w on risk-on days mean 0.55, range 0.31–0.95, never at
cap/floor; average basket exposure 0.20, average defensive exposure 0.64).
Attribution is clean: only the off-leg changed. A full re-run reproduces
every figure exactly.

### Primary — vol-scaled hybrid with SHY risk-off leg

| Period | #36 (off=SHY) | SPY | QQQ | Beats both? |
|---|---:|---:|---:|:--:|
| Overall | **+399.6%** (Sh 1.51, DD **−23.9%**) | +111.2% | +145.6% | return ✓ / **DD ✗** |
| G1 2022-10-03–2023-12-29 | +57.8% (Sh 1.47) | +32.2% | +51.1% | ✓ |
| G2 2024-01-02–2025-10-24 | +214.4% (Sh 2.14) | +45.6% | +52.2% | ✓ |
| G3 2025-10-27–2026-11-06 | +0.7% (Sh 0.15) | +9.7% | +6.8% | ✗ |
| Tune 2022–2024 | +218.6% (Sh 1.95) | +65.1% | +89.8% | ✓ |
| Test 2025–2026 | +56.8% (Sh 0.98) | +27.9% | +29.4% | ✓ |

Gate: beats both overall ✓, consistency 2/3 ✓, Sharpe 1.51 ≥ 1.24 ✓,
**drawdown ✗ — −23.86% vs the −23.8% limit, a 0.06pp miss.** G3 is positive
for the first time in the hybrid family (#33: −12.7%, #35: −2.7%) but still
trails both benchmarks there.

### The tradeoff vs #35 — the success question, answered

Does the defensive off-leg bring maxDD inside the limit while keeping the
return edge? **Almost, at a real price:** maxDD −28.5% → **−23.9%**
(4.6pp removed), return +644.3% → **+399.6%** (−244.7pp surrendered,
≈53pp of return per point of drawdown — a worse exchange rate than #35's
≈48pp), Sharpe 1.60 → 1.51. The return edge over SPY/QQQ survives overall
and in 2 of 3 sub-periods; the drawdown lands 0.06pp outside the gate.

### Opportunity-cost accounting — the snap-back fear, weighed with numbers

The pre-registered worry was that a whipsawing regime (median risk-off
stint 2.0 days; 654 risk-off days in 166 stints) would make the defensive
leg pay for crash protection with missed snap-backs. **Inside the stints,
the opposite happened:**

- **(a) Return given up on risk-off days: none — it was a gain.** Compounded
  across all 654 risk-off days, QQQ returned **−61.2%** while SHY returned
  **+9.8%** — a 71.0pp *advantage* to the defensive leg on the days it was
  held. (QQQ's entire +145.6% window return was earned around the 374
  risk-on days; the frozen rule's off days are genuinely bad index days.)
- **(b) Drawdown avoided on those days: large.** A path compounded over
  risk-off days only fell **−63.7%** peak-to-trough in QQQ vs **−1.3%**
  in SHY. In the Jan–Apr 2025 episode specifically (41 risk-off days,
  13 risk-on): QQQ −21.6% cumulative, SHY **+1.7%** — and the strategy's
  own equity drawdown inside that episode window was halved vs #35
  (−14.0% worst intra-window vs −28.5%).
- **(c) Worst snap-back stints: small.** The worst was the very first,
  30-day stint (2022-10-04 → 2022-11-14): QQQ +4.4% vs SHY +0.0%, a 4.3pp
  give-up. Next worst are single/short stints of 4.3pp and 3.5pp. Only
  **4 of 166 stints** saw QQQ gain ≥ +3% while the account sat defensive;
  SHY beat QQQ in **107 of 166** stints.

**So where did the 244.7pp go? To the re-entry boundary, not the stints.**
Decomposing the log-return gap vs #35 (−0.399 total): off days themselves
contributed **+0.409 in #36's favour**; days that *followed* an off day
contributed **−0.808**; all other days 0.000 (identical by construction).
The mechanism is mechanical: the regime's entry condition includes "QQQ
gaps up at the open", so #35 — sitting in QQQ overnight — systematically
harvested the overnight gap into every risk-on day. #36 sits in SHY
overnight and joins only at the open, missing each of those gaps; with
330 switches, the missed gaps compound to more than the entire return
difference. The snap-back cost of a defensive off-leg is real, but in this
design it is paid at the moment of re-entry, in the overnight gap the
signal itself requires — not during the off days.

### Drawdown anatomy — the floor moved; a different floor appeared

- **The old floor is fixed.** Jan–Apr 2025 (#35's worst: −28.5%,
  index-led) is no longer the binding episode: in #36 the equity's worst
  drawdown inside that window is −14.0%. Making the off leg defensive did
  exactly what #35's anatomy said it should.
- **The new worst episode is a grind, not a crash: 2025-10-13 →
  2026-01-26, −23.9%, unrecovered at window end.** Over its 72 days
  (25 risk-on, 47 risk-off): basket cumulative **−2.6%**, QQQ **+4.0%**,
  SHY +0.7% — *no leg crashed*. Mean w on risk-on days was 0.60 with
  trailing vol 47% at the peak rising to 59% at the trough. The loss is
  death by a thousand cuts: repeated small losses on ~60%-weight basket
  days in the choppy recent regime (the same G3 weakness the whole hybrid
  family shows), which no off-leg choice can dodge — the index actually
  *rose* over the episode. Drawdown risk in this family has two distinct
  sources — crash risk (now addressed twice over, by scaling and by the
  defensive leg) and grind risk in the recent regime (untouched by either).

### Sensitivity

**Off-leg choice (pre-registered sensitivity — full gate each):**

| Off-leg | Total | Sharpe | MaxDD | Sub-periods | Gate |
|---|---:|---:|---:|:--:|:--:|
| **SHY (primary)** | +399.6% | 1.51 | −23.9% | 2/3 | FAIL — drawdown only, by 0.06pp |
| Cash at 0% | +347.1% | 1.42 | −24.5% | 2/3 | FAIL — drawdown only |
| SCHD | +607.9% | 1.70 | −24.6% | 3/3 | FAIL — drawdown only |

**The gate verdict does NOT depend on the defensive-leg choice:** all
three fail, all on the drawdown leg only, all within 0.8pp of the limit.
SCHD (an equity that participates in recoveries, Sharpe 1.70, the only
leg beating both benchmarks in G3 as well) lands at nearly the same
drawdown as SHY — confirming the residual drawdown is the grind episode,
not off-leg crash exposure. Cash is strictly worse than SHY on return
(SHY's yield is worth ~52pp over the window) at a similar drawdown.

**Best month removed** (Dec 2023): +284.4%, gate still fails (consistency
falls to 1/3, drawdown still outside). The result is not carried by one
month.

### Bottom line

1. **The defensive off-leg works mechanically, exactly as #35's anatomy
   predicted** — the index-led crash floor is gone (Jan–Apr 2025 halved),
   and on the regime's own off days the defensive leg *gained* 71pp
   compounded vs QQQ, avoiding a −63.7% off-day path drawdown.
2. **It does not pass.** The gate's drawdown leg fails by 0.06pp, the
   return cost vs #35 is 244.7pp — paid not in missed off-day rebounds
   (there were almost none) but in the overnight re-entry gaps the
   regime signal itself is built on — and the binding drawdown is now a
   2025-10 → 2026-01 *grind* in which no leg crashed. Neither sensitivity
   leg changes the verdict.
3. **What this family has now established, cumulatively:** the regime
   forecast is real (58.3% hit rate); vol scaling fixes basket-crash
   drawdown partway; a defensive off-leg fixes index-crash drawdown —
   and the residual failure is a slow bleed in the most recent regime
   (G3), which is a property of the basket/regime in chop, not of any
   leg's crash exposure. Fixing that would be a different design
   question (the regime rule itself in sideways markets), not another
   leg swap — and it is not pre-registered here.

**Do not adopt. Do not paper-trade.** Flat H3 remains the live system.

