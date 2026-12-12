# Test #75 — The Valuation Channel: entry exception + held-name richness flag (2026-11-13)

**Question (Ani's challenge, 2026-11-13):** on 2026-11-10 the live rules kept her out of CRWV into its print (Desk grade B, below the A/A+ buy gate, plus the then-live earnings guard) while her held IREN traded at ~21.5× EV/Sales vs CRWV's ~9.5× — relative valuation had no decision role anywhere in the stack. The earnings-guard leg of that miss was already settled by #51 (guard dropped 2026-11-11). This test settles the valuation leg: does point-in-time relative valuation carry decision-grade information in the two channels Ani named?

## Verdict

- **Arm A — entry exception: PASS (as registered), with a concentration caveat stated in the same breath.** Exception episodes (Desk B + PIT P/S < 0.5× sector median, entered at #51's informed k=+1 close): **n = 20** at the +20-session horizon, **median +11.72%** vs the B-grade default's **+6.36%**, and a far thinner left tail (**p10 −5.43% vs −15.08%**; share of episodes worse than −10%: **10.0% vs 20.3%**). Both registered bars pass. The caveats: the exception *loses on the mean* (+8.08% vs +11.42% — the default's mean is carried by a fat right tail), and the median edge is concentrated — COHR alone contributes 8 of the 20 episodes; ex-COHR (n = 12) the median is +6.39%, statistically indistinguishable from the default's +6.36%, **while the tail advantage survives intact** (ex-COHR p10 −2.02%). The channel's robust property on this evidence is downside shape, not typical-episode lift.
- **Arm B — held-name richness flag: FAIL, decisively and with power.** Episodes trading above 2× their sector median P/S: **n = 68**, median forward-20 **excess vs their own sector basket = +3.02%** — the registered bar required ≤ −2.0pp. Only 44.1% of episodes underperformed their sector (bar: ≥ 55%), and the flag's median excess sits **+4.25pp above** the dumb baseline's −1.23% (bar: ≥ 2pp below). Every substantive leg fails, most in the wrong direction: in this window the richest names in each sector tended to keep leading it for the next 20 sessions. A >2× relative-P/S flag would have manufactured trim reviews on winners (WULF 19 episodes, median excess +6.3%; ARM +15.2%; CRDO +8.1%; NVDA +1.8%; IREN +9.7%).

Per the registration, Arm A's PASS licenses only a **forward-track proposal** for the entry exception — adoption is Ani's decision. Arm B earns nothing. **No live rule, dashboard content, or cron was changed by this test.**

## Formulation — trailing P/S, point-in-time from EDGAR (not EV/Sales)

Point-in-time EV needs filed-date debt history; this universe's debt (convert tranches, structured facilities, post-period amendments) is not cleanly reconstructible from companyfacts without look-ahead, so EV/Sales history would be fabricated precision. The channel is tested in its **trailing P/S** formulation — the cleanest multiple buildable honestly point-in-time — and the verdict binds that formulation. (The P/S gap between the motivating names is wider than the EV/Sales gap — spot P/S 11.9× vs 3.2× against EV/Sales 21.5× vs 9.5× — so P/S is not a stacked deck against the claim.)

Construction (availability strictly by EDGAR `filed` date; a fact enters only on/after it was filed):

- **Revenue TTM:** EDGAR companyfacts pooled across the registered concept priority; each (start, end) period keeps its earliest-filed value; TTM = last 4 standalone quarters known at t (direct ~90-day facts plus quarters derived as differences of same-start cumulative facts), falling back to the latest filed FY revenue (vintage recorded per observation; staleness caps 210d (Q) / 550d (FY)).
- **Shares:** point-in-time cascade — dei cover count → CommonStockSharesOutstanding → us-gaap weighted-average basic → ifrs WeightedAverageShares — chained across reporting eras; weighted facts select the current period (max period end, then shortest duration); counts split-adjusted to current units (verified split table: GOOGL ×20, NVDA ×10, LRCX ×10, AVGO ×10, ANET ×4) with island repair for filer-restated counts; TSM shares × 1/5 (1 ADS = 5 ordinary shares).
- **Sector:** the #73 partition (Builders 8, Chips 9 after the KLAC exclusion, Memory 4, Platforms 4, Software 4). Median over members with a computable multiple that session (≥ 3 required).
- **Data snapshot:** the shared `files/data/edgar` cache proved to be a partial harvest (IREN facts there begin 2025-08), so full companyfacts were pulled from data.sec.gov on 2026-11-13 and frozen in `valuation-channel-test-75-2026-11-13-data/edgar/`; the script reads only that snapshot. Prices: `files/data/prices` (market cap on split-adjusted Close; returns on Adj Close). Grades: the Desk export replay (one notch below true OOS, as registered since #57). Window: sessions 2022-10-03 → 2026-11-04.
- **Exclusions (all decided on data grounds, logged before final outcomes):** ASML (registration: EUR revenue vs USD price, no PIT FX series). **KLAC** (Amendment 3: its EDGAR share record is internally inconsistent by exactly 10× across the whole window — counts ~130M vs its own public-float/dividend/EPS-implied ~1.31B, resolving only in Aug 2026 with no split in the price path; no clean PIT multiple exists). **NBIS** (the registered share-step audit fired: adjusted step 0.654/0.758 across the Yandex separation). TSM is retained but its multiples lapse after 2026-07-02 — its FY2025 revenue is absent from companyfacts in USD, so the registered 550-day staleness rule ends its series (940/1,027 sessions covered).

## Controls — all PASS on the final run

| Control | Result |
|---|---|
| C1 — #51 return fidelity | Recomputed k=+1 forward +5/+20 returns for all 433 in-universe events match `earnings_guard_events.csv` with median \|Δ\| ≈ 0.000 (float precision); zero events off by > 1pp |
| C2 — split verification | All five table splits found in the filed fact sequence within factor × [0.80, 1.25] (GOOGL 19.75, NVDA 9.97, LRCX 9.91, AVGO 10.03, ANET 4.00); no resolved share step > ±35% within ±15 sessions of any ex-date |
| C3 — hand rebuild at 2026-11-04 | IREN P/S **9.71** (price $21.71 × 316,123,145 weighted-avg shares filed 2026-08-27 ÷ $707.0M TTM), CRWV **3.52** ($48.42 × 551,000,000 ÷ $7,589.6M), NVDA **15.92** ($200.13 × 24,100,000,000 ÷ $302,969M) — independent re-pooling from raw facts agrees with the panel to < 0.1% for all three |
| C4 — no look-ahead | Asserted in code over the full build: no fact with filed > t enters any multiple at t; first-filed vintages only; Arm A grades and multiples taken at sessions strictly before the reaction session |

## Data-integrity record (why this took four runs)

Ani's standard — be 100% sure the test was right before believing its verdict — was exercised in full. Runs 1–3 each passed the controls as then defined, printed provisional verdicts, and were then **superseded in full** when the audit stage proved a construction defect from the filings themselves. No bar, threshold, definition, or baseline was changed at any point; every repair is a data-construction fix documented as a register amendment (A1–A5) before the next run.

1. **End-date split keying double-counted restated counts** (run 1): GOOGL's balance-sheet counts were retroactively split-adjusted in post-split filings and AVGO's Sep-2024 10-Q already carried its post-split count — keying the split factor to period-end overstated GOOGL 20× and AVGO 10× for a quarter each. → island repair (A1/A1′).
2. **Continuity resolution was path-dependent** (run 2): anchored on ANET's two partial-count 2021 facts (76.8M), it chose the ×1 branch for ANET's true counts and understated ANET 4× window-wide, while the unit guard rejected ANET's correct post-split counts 8 times. The run-3 flip logic then reproduced the same understatement from the other direction. → flips restricted to interior segments bounded by split steps on both sides (Amendment 3). The mandated levels table (below) is what caught ANET by level both times.
3. **Weighted-average selection picked stale comparatives** (A5): filings report several period lengths; "shortest in the filing" repeatedly selected year-old comparative quarters (IREN's pre-Nov-2024 count read 53.6M against a true ~104.5M current quarter, manufacturing a spurious ×3.46 step). → current-period selection: max period end, then shortest duration.
4. **The unit guard fired on a split-basis step** (Amendment 4): ANET's step *into* its true series is exactly its verified ×4 split factor (its pre-split segment's source facts were partial counts) — A2's own text fires only on steps the split machinery does not explain, so steps within 2% of the name's own table factor are now exempt. KLAC's ×10.002/×9.975 steps — no table split — were still correctly rejected before KLAC's exclusion superseded them.

Residual share steps after all repairs are real corporate actions, eyeballed individually: APLD issuance (×1.28/×1.37), WULF issuance (×1.45/×1.27), CORZ emergence (×0.46) and issuance (×1.45), CRWV's post-IPO conversion average (×1.98), SNDK's spinoff cover correction (×1.26), IREN's ATM-era growth in current-quarter averages (×1.26–×1.90).

**Levels at 2026-11-04 (the eyeball artifact; P/S · market cap $B):** AAPL 10.61 · 5,079 | MSFT 11.91 · 4,128 | NVDA 15.92 · 4,823 | GOOGL 7.54 · 3,552 | META 6.65 · 1,608 | AVGO 17.44 · 1,554 | MU 6.76 · 900 | AMD 17.64 · 802 | PLTR 56.76 · 414 | ORCL 5.21 · 374 | AMAT 9.51 · 293 | LRCX 10.59 · 277 | ANET 18.96 · 226 | ARM 37.56 · 205 | SNDK 5.10 · 148 | STX 9.27 · 128 | WDC 8.37 · 121 | CDNS 14.74 · 90 | SNPS 9.42 · 89 | COHR 4.86 · 38 | CRWV 3.52 · 27 | CRDO 16.12 · 26 | IREN 9.71 · 7 | WULF 35.34 · 6 | APLD 6.48 · 5 | CORZ 9.31 · 4 | CIFR 20.31 · 3. (TSM has no multiple at this date — see exclusions.) Every level is coherent against the name's own filings and the scenario's price scale.

## Arm A — entry exception

**Funnel:** 439 universe earnings events with reaction session in-window → Desk B with a computable multiple: **80** (20 exception + 60 baseline (i)) · Desk A/A+ with computable multiple: **58** (baseline (ii)) · other grades (C/D): 288 · lost to missing multiples: 10 · lost to excluded names (NBIS/KLAC): 8 · outside window: 5 (+ KLAC's ~17 events left the universe with its exclusion).

Forward returns from the #51 k=+1 informed entry (price-only, Adj Close):

| Group | n₂₀ | median +5 | median +10 | **median +20** | mean +20 | p10 +20 | hit +20 | tail <−10% |
|---|---|---|---|---|---|---|---|---|
| **Exception (B + P/S < 0.5× median)** | 20 | +2.04% | +6.88% | **+11.72%** | +8.08% | **−5.43%** | 70.0% | **10.0%** |
| Baseline (i) — B, not cheap | 59 | +2.56% | +0.82% | +6.36% | +11.42% | −15.08% | 62.7% | 20.3% |
| Baseline (ii) — A/A+ (context) | 57 | +0.84% | +3.28% | +4.95% | +6.70% | −17.56% | 57.9% | 24.6% |
| Sensitivity: exception ∩ entry close > pre-print close | 9 | +1.50% | +7.40% | +12.83% | +8.29% | −7.23% | 77.8% | 11.1% |

**Bars:** n = 20 ≥ 15 ✓ · median +20 exception (+11.72%) > baseline (i) (+6.36%) ✓ · p10 exception (−5.43%) ≥ baseline (i) p10 − 3pp (−18.08%) ✓ → **PASS**.

**Episodes** (ticker, S0, P/S vs sector median = ratio, fwd +20): COHR ×8 (2023-05-10 0.126 → +18.5%; 2023-08-16 0.110 → −31.2%; 2023-11-07 0.165 → +19.3%; 2024-05-07 0.481 → +24.0%; 2024-08-16 0.389 → +13.4%; 2025-02-06 0.353 → −18.1%; 2025-05-08 0.280 → +17.0%; 2025-11-06 0.084 → +32.8%), WDC ×5 (0.466 → −4.0%; 0.406 → −0.5%; 0.437 → +5.6%; 0.421 → +26.7%; 0.471 → +12.9%), LRCX ×4 (0.470 → −2.1%; 0.479 → +12.8%; 0.359 → +4.7%; 0.418 → −1.2%), ORCL ×2 (0.319 → +7.2%; 0.353 → +10.6%), CRWV ×1 (2026-08-12, 0.470 → +13.2%).

**Concentration, stated plainly:** the median edge is substantially a COHR effect — COHR (P/S ~1.0–3.5 against Builders medians inflated by WULF/CIFR/IREN at 20–40×) supplies 8 of 20 episodes with a +17.7% median. Ex-COHR (n = 12): median +6.39% ≈ baseline (i)'s +6.36%, mean +7.15%, **p10 −2.02%** — the typical-episode lift goes away, the downside protection does not. Read the PASS as: *cheap-vs-sector B names at their prints did not blow up the way other B names did, and their typical outcome was at least as good* — not as proof of a universal median premium. Two structural notes: the exception's edge is a +10/+20-session phenomenon (at +5 its median trails baseline (i)); and CRWV — the motivating name — contributes only one episode, because a trailing TTM needs four filed quarters and CRWV's only becomes computable in Mar 2026 (its Aug/Nov 2025 and Feb 2026 prints fall in the multiple-missing bucket despite Desk A grades in the replay). The very print that prompted this test (CRWV, 2026-11-10) sits outside the grade export entirely (ends 2026-11-04); its nearest in-test analogue is CRWV's Aug 2026 exception episode, +13.2%.

## Arm B — held-name richness flag

Episodes = maximal runs with P/S > 2× sector median, entered from ≤ 2×; outcome = name's fwd +20 minus the equal-weight sector basket (ex-name) over the same sessions. Dumb baseline = identical machinery on runs at ≤ 1×.

| | n | mean excess | **median excess** | share negative | p10 excess |
|---|---|---|---|---|---|
| **Flag (> 2× median)** | 68 | +2.45% | **+3.02%** | 44.1% | −21.49% |
| Baseline (≤ 1×, no flag) | 213 | −0.32% | −1.23% | 53.1% | −18.84% |

**Bars:** n = 68 ≥ 25 ✓ · median excess ≤ −2.0pp ✗ (+3.02%) · share negative ≥ 55% ✗ (44.1%) · flag median ≥ 2pp below baseline ✗ (+4.25pp above) → **FAIL**.

By name (episodes · median excess): WULF 19 · +6.3% | MU 11 · −4.8% | CRDO 11 · +8.1% | NVDA 9 · +1.8% | ARM 8 · +15.2% | IREN 4 · +9.7% | CIFR 3 · −31.1% | APLD 2 · −72.0% | PLTR 1 · +1.7%. (2 flag runs and 4 baseline runs were left-censored at the window edge and excluded.)

**Interpretation, with the measure's limits stated:** the excess is *sector-relative* — a flagged name whose whole sector crashes with it does not register as underperformance, and that is the registered claim the flag made (it was proposed as a relative-expensiveness signal, so relative performance is the honest yardstick). On that yardstick the flag had no predictive content at the 20-session horizon in this window: relative richness in this universe was mostly a *consequence of leadership* (the name had run because its business was inflecting), and leadership persisted more often than it reverted within 20 sessions. The fat left tail is real but concentrated (APLD's two episodes, CIFR's three) — the flag occasionally coincides with disaster without identifying it reliably (44% hit rate is worse than the no-flag state's 53%). A longer horizon (60/120 sessions), an absolute-valuation formulation, or an EV/Sales version are *different formulations*, untested by this result; what is rejected is this flag at this horizon on this multiple.

## Caveats that travel with the verdict

- **Formulation-bound:** both verdicts are about trailing PIT P/S. EV/Sales, forward multiples, and EV/ARR were not tested and cannot be built point-in-time from the local data honestly.
- **Desk grades are replays** under current rules (one notch below true OOS) — Arm A inherits that.
- **Share-count lag:** IREN and CRWV multiples rest on weighted-average share counts, which lag fast dilution (IREN's count at 2026-11-04 is the FY26 average of 316M; the 424M current count was only filed 2026-11-05 — correctly excluded point-in-time, but the live multiple understates IREN's current P/S). IREN's TTM is also mostly annual-vintage (739 of 864 covered sessions) — a 20-F filer's multiple moves in steps, not smoothly.
- **Window/regime:** one window (2022-10 → 2026-11), one tape — momentum-led, in which relative richness and leadership were correlated. Arm B's failure is a statement about this evidence, delivered at n = 68; a different regime could differ, which is what forward evidence would be for if the flag had passed. It did not.

## What this licenses

- **Arm A:** a forward-track proposal for the entry exception (Desk B + PIT P/S < 0.5× sector median + #51-style informed entry), to be put to Ani with the concentration caveat attached. Nothing goes live on a backtest PASS alone — adoption is Ani's decision, per the standing rule.
- **Arm B:** nothing. No trim-review trigger, no dashboard flag, no held-name rule is built on relative P/S richness.
- No live rule, dashboard content, or cron was changed by this test.

**Reproducibility:** script `valuation-channel-test-75-2026-11-13.py`; frozen EDGAR snapshot `valuation-channel-test-75-2026-11-13-data/edgar/` (data.sec.gov pull, 2026-11-13); frozen multiples panel `valuation-channel-test-75-2026-11-13-multiples.csv` (30,267 rows); episodes `valuation-channel-test-75-2026-11-13-episodes.csv`; full results incl. audits, coverage and levels `valuation-channel-test-75-2026-11-13-results.json`; registration + Amendments 1–4 + this verdict in `experiment-register.md` #75.
