# Test #74 — Literature-standard momentum ruler for rotation (2026-11-12)

**Question (registered 2026-11-12, from Ani's research question on sector money-flow algorithms):** #72's rotation picks its leader with a single trailing 20-session return — a horizon where the academic literature documents short-term *reversal*, not momentum (Jegadeesh & Titman 1993; Moskowitz & Grinblatt 1999 measure industry momentum over 3–12 months), a plausible cause of #72's weak 49.7% leadership persistence. Does the literature's ruler beat our 20-day ruler on the same rotation chassis?

**Design (frozen except the leadership measure):** same #33 regime gate (QQQ adjusted open gap ≥ 0.00%; VIX prior close < 25.0 with 1-day change ≤ +10%; QQQ prior close above its 21 EMA), risk-off = 100% QQQ, same three baskets (Builders = IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR; Chips = NVDA, AMD, AVGO, ARM, TSM, ASML, AMAT, KLAC, LRCX, ANET, CRDO; Memory = MU, SNDK, WDC, STX), window 2022-10-03 → 2026-11-04, costs 7.5 bps × Σ|Δ| at each open rebalance (#58 segment accounting). Leadership measure: each basket's score = equal-weight average of its ranks (1 = strongest; tied returns share the average rank) on trailing **21-, 63- and 126-session** equal-weight returns, all at the prior close; hold the top-scoring basket. Score ties → Builders. Registration: experiment-register.md, section #74.

**Warm-up handling:** a horizon contributes to a day's score only if all three baskets have a valid trailing return at that horizon (ranks are comparable only on a common horizon set); the score averages ranks over the horizons available that day; if no horizon is available for all three, the day defaults to Builders. In the event, the warm-up rule never bound in-window: the price calendar starts 2021-06-01, so **all 374 risk-on decision days scored on the full 21/63/126 set; zero default days.**

## Controls (mandatory — reproduced before any variant figure was read)

| Control | Got | Reference | Status |
|---|---|---|---|
| #33 price-only, published window (→2026-11-06) | **+1,017.8%**, Sh 1.43, DD −36.2% | +1,017.8% / 1.43 / −36.2% | ✓ |
| #33 price-only, engine window (→2026-11-04) | **+1,078.9%**, Sh 1.46, DD −36.2% | +1,078.9% / 1.46 / −36.2% | ✓ |
| #33 costed, engine window | **+618.17%**, Sh 1.22, DD −38.0% | +618.17% | ✓ |
| #72 rotation (this runner, trailing-20 chooser), costed | **+706.85%** | +706.9% | ✓ exact |
| #72 rotation, price-only | **+1,291.37%** | +1,291.4% | ✓ exact |

The runner with its chooser forced to Builders was also byte-identical to the verbatim costed control (max |Δdaily return| = 0.00e+00, inherited from the #72 harness check). Benchmarks recomputed in-run: SPY +120.3% (Sh 1.32, DD −18.8%); QQQ +159.0% (Sh 1.22, DD −22.8%). Risk-on days: 374 of 1,026.

## Results (engine window 2022-10-03 → 2026-11-04)

| Variant | Costed total | Sharpe | Max DD | Price-only total | G1 | G2 | G3 |
|---|---|---|---|---|---|---|---|
| **#74 multi-horizon ruler** | **+632.0%** | 1.29 | **−47.4%** | +1,139.7% | +62.2% | +288.5% | +16.2% |
| #72 (20-day ruler) | +706.9% | 1.37 | −33.6% | +1,291.4% | +87.1% | +289.3% | +10.8% |
| #33 control | +618.2% | 1.22 | −38.0% | +1,078.9% | +107.9% | +338.3% | −21.2% |
| SPY B&H | +120.3% | 1.32 | −18.8% | — | +32.2% | +45.6% | +14.4% |
| QQQ B&H | +159.0% | 1.22 | −22.8% | — | +51.1% | +52.2% | +12.7% |

(Sub-period columns are costed.)

**Rotation diagnostics — #74 vs #72:**

| Measure | #74 | #72 |
|---|---|---|
| Leadership switches (total) | **51** | 70 |
| Switches by year | 2023: 22, 2024: 9, 2025: 17, 2026: 3 | 2023: 19, 2024: 15, 2025: 25, 2026: 11 |
| Leadership spells / avg spell | 52 / 7.2 risk-on days | 71 / 5.3 |
| **Leadership persistence (leader still leader 20 sessions later)** | **65.8%** (246/374) | 49.7% (186/374) |
| Days held — Builders / Chips / Memory | 212 / 71 / 91 | 197 / 75 / 102 |
| Total cost paid | 0.5265 | 0.5445 |

## Bars (registered; comparator is #72)

| Bar | Result |
|---|---|
| 1a. Beat #72 costed (+706.9%) | ✗ (+632.0%) |
| 1b. Beat #72 price-only (+1,291.4%) | ✗ (+1,139.7%) |
| 2. Beat QQQ (+159.0%) and SPY (+120.3%) | ✓ |
| 3. Beat #72 in ≥2 of 3 sub-periods | ✗ (1/3 — only G3; G2 a near-tie, −0.7pp) |
| 4. Sharpe ≥ SPY (1.32) | ✗ (1.29) |
| 5. Drawdown under the relative rule | ✗ (−47.4%; beyond −40% with *negative* excess return over #72) |
| **Verdict** | **FAIL** |

## Reading — the split the registration told us to report plainly

Both halves of the hypothesis landed, in opposite directions:

- **The ruler works as a ruler.** The literature's horizons produced a materially more stable leadership signal: persistence rose from 49.7% to **65.8%**, switches fell from 70 to 51, average leadership spells lengthened from 5.3 to 7.2 risk-on days, and total trading cost was slightly lower. The diagnosis behind #74 — that the 20-day ruler sits in the reversal horizon and whipsaws — is supported.
- **The stability did not pay.** #74 returned **less** than #72, costed (−74.9pp) and price-only (−151.6pp), and drew down far more (−47.4% vs −33.6%). Sub-periods: G1 gave back 24.9pp to #72 (the slow ruler held Builders longer into weakness), G2 was a near-tie (−0.7pp), and G3 was #74's one win (+16.2% vs +10.8% — it committed to Memory even harder, 64 of 75 risk-on days vs #72's 55). The deeper drawdown is the mechanism in plain sight: a slower ruler exits a deteriorating group later, and on this chassis — where the regime gate, not the ruler, is the drawdown defence — the extra persistence was ridden through declines the 20-day ruler happened to sidestep by switching early. On this window, the 20-day ruler's "noise" was partly profitable twitchiness.

**VERDICT — #74: FAIL.** The multi-horizon rank ruler is the better-measured signal (persistence 65.8% vs 49.7%, fewer switches, lower cost) and the worse strategy on this chassis (return, Sharpe guardrail, and drawdown all fail against #72). Reported as the registration required: persistence and return separately, no composite. #72's 20-day ruler stands as the live rotation rule; adoption questions remain Ani's, and nothing in the live tracks, dashboard, or crons was altered by this test.
