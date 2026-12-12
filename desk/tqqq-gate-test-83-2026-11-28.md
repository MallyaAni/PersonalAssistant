# Test #83 — TQQQ vs QQQ under the #72 regime gate

**Registered 2026-11-28** (experiment-register.md), at Ani's direction — he is
considering rotating his Individual account into TQQQ when his single names hit
resistance. Two pre-results amendments the same day added the secondary
analyses and the trend-filtered Arms F/G. **This test changes no live rule.**
Script: `tqqq-gate-test-83-2026-11-28.py` · Machine results:
`tqqq-gate-test-83-2026-11-28-results.json` · Episode table:
`tqqq-gate-test-83-2026-11-28-episodes.csv`

**Window:** 2010-02-11 → 2026-11-27 (TQQQ inception → latest close; fixed by
data availability). 4,225 sessions, 4,224 return days. Sub-periods (equal
thirds): P1 2010-02-12→2015-09-16 · P2 2015-09-17→2021-04-21 · P3
2021-04-22→2026-11-27. **Costs:** 7.5 bps × |Δweights| per executed switch
(the #72 convention); cash earns 0%; baselines uncosted. Gate = the #72
rotation's own (QQQ adjusted open gap ≥ 0.00%, VIX prior close < 25 with 1-day
change ≤ +10%, QQQ prior close above its 21 EMA), trades at the close —
the position earning day t's return is gate(t−1). Gate invested **34.9%** of
days across **1,362** executed switches.

## Verdict (pre-registered bars): FAILED — and F/G NOT PROMISING

- **Primary:** gated TQQQ (A) beat gated QQQ (B) in **3 of 3** sub-periods
  (return leg passed) but A's max drawdown was worse than B's by
  **17.6 / 12.4 / 18.4 pp** in P1/P2/P3 against a 10 pp allowance (drawdown
  leg failed everywhere) → **this formulation FAILED**.
- **Trend-filtered bar:** Arm F beat A in 0 of 3 sub-periods; Arm G in 1 of 3
  (G did hold max DD better than A in every sub-period). Neither is PROMISING.

## Per-arm results (costed; % invested and switches for gated arms)

| Arm | Period | Total return | CAGR | Sharpe | Max DD | % invested | Switches |
|---|---|---|---|---|---|---|---|
| A — Gated TQQQ | Full | **+693.6%** | +13.2% | 0.64 | −46.4% | 35% | 1362 |
| | P1 | +8.9% | +1.5% | 0.18 | −46.4% | 35% | 457 |
| | P2 | +150.6% | +17.9% | 0.82 | −21.6% | 37% | 477 |
| | P3 | +190.8% | +21.1% | 0.83 | −31.5% | 33% | 428 |
| B — Gated QQQ | Full | **+18.0%** | +1.0% | 0.16 | −30.6% | 35% | 1362 |
| | P1 | −16.5% | −3.2% | −0.44 | −28.8% | 35% | 457 |
| | P2 | +10.6% | +1.8% | 0.26 | −9.2% | 37% | 477 |
| | P3 | +27.7% | +4.5% | 0.51 | −13.1% | 33% | 428 |
| C — Buy & hold QQQ | Full | **+1,621.2%** | +18.5% | 0.92 | −35.1% | — | — |
| | P1 | +161.0% | +18.7% | 1.08 | −16.1% | | |
| | P2 | +232.8% | +24.0% | 1.09 | −28.6% | | |
| | P3 | +98.1% | +13.0% | 0.65 | −35.1% | | |
| D — Buy & hold TQQQ | Full | **+23,707.8%** | +38.6% | 0.84 | −81.7% | — | — |
| | P1 | +878.9% | +50.4% | 1.05 | −43.9% | | |
| | P2 | +1,191.1% | +58.1% | 1.04 | −69.9% | | |
| | P3 | +88.4% | +12.0% | 0.51 | −81.7% | | |
| E — Buy & hold SPY | Full | **+804.8%** | +14.0% | 0.85 | −33.7% | — | — |
| | P1 | +106.8% | +13.9% | 0.90 | −18.6% | | |
| | P2 | +132.2% | +16.3% | 0.91 | −33.7% | | |
| | P3 | +88.4% | +12.0% | 0.75 | −24.5% | | |
| F — Gate + SMA200 trend, TQQQ | Full | **+276.7%** | +8.2% | 0.47 | −47.4% | 33% | 1274 |
| | P1 | −12.3% | −2.3% | −0.02 | −46.8% | 34% | 441 |
| | P2 | +111.5% | +14.3% | 0.71 | −23.6% | 35% | 447 |
| | P3 | +103.1% | +13.5% | 0.63 | −37.3% | 31% | 386 |
| G — Gate + ER20 ≥ 0.30, TQQQ | Full | **+312.5%** | +8.8% | 0.65 | −24.7% | 17% | 668 |
| | P1 | +11.2% | +1.9% | 0.21 | −21.9% | 16% | 236 |
| | P2 | +69.9% | +9.9% | 0.75 | −18.7% | 18% | 234 |
| | P3 | +118.4% | +15.0% | 0.91 | −21.5% | 15% | 198 |

Episodes: A/B share the gate's **681 episodes, median hold 2 sessions**
(win rate A 53.0%, B 51.0%). F: 637 episodes, median 2, win 52.6%.
G: 334 episodes, median 1, win 52.7%.

## Ani's three points, measured (secondary analyses, descriptive)

1. **Exit timing dominates.** 681 episodes at a median hold of 2 sessions —
   the gate whipsaws, so a gated plan's outcome *is* its switch timing.
   Best episodes (both arms): 2026-04-30 entry, 8 days, A +24.3% / B +7.7%;
   worst: 2022-01-04 entry, 2 days, A −12.8% / B −4.4%. (The best/worst sets
   coincide for A and B — same days, leverage preserves the ranking.)
2. **Chop.** True for the *ungated* fund: buy-and-hold TQQQ's within-state
   max DD was −73.5% on SMA-chop days and −83.7% on ER-chop days. For the
   *gated* arm it needs a qualifier — gated TQQQ still compounded +95.8% on
   SMA-chop days and +76.5% on ER-chop days, because the days it holds inside
   chop states are selected gap-up days.
3. **Trends carry it.** 66.6% of gated TQQQ's log-gain came on SMA200-trending
   days; 72.6% on ER20-trending days.

## Trend-state split (total return / max DD within state, days compounded in order)

| Lens | State | Days | A gated TQQQ | B gated QQQ | C B&H QQQ | D B&H TQQQ |
|---|---|---|---|---|---|---|
| SMA200 | TRENDING | 3,555 | +281.0% / −47.2% | −4.4% / −33.3% | +590.1% / −23.3% | +5,047.8% / −55.9% |
| SMA200 | CHOP/RISK | 647 | +95.8% / −14.7% | +21.5% / −5.8% | +129.1% / −27.6% | +259.9% / −73.5% |
| ER20 | ER-TRENDING | 1,485 | +349.6% / −24.1% | +33.8% / −11.4% | +528.1% / −15.0% | +8,582.2% / −39.8% |
| ER20 | ER-CHOP | 2,739 | +76.5% / −39.0% | −11.8% / −28.0% | +174.0% / −41.1% | +174.2% / −83.7% |

(22 early sessions unclassified under the SMA lens — 200-day warm-up.)

## Classifier quality — what the filters threw away

- **F (SMA200):** excluded only **76** of Arm A's 1,476 invested days — and
  Arm A compounded **+117.6%** on those 76 days (vs +508.0% on the 1,400 kept
  days). The filter removed early-recovery gap-ups below the 200-day line:
  some of TQQQ's very best days. F is Arm A minus its best days.
- **G (ER20):** excluded **779** invested days on which Arm A compounded
  **+142.4%**, keeping 697 days worth +445.7%. Per day the kept set was far
  stronger — the filter genuinely concentrates exposure and halves the
  drawdown (−24.7% vs −46.4%) at the same Sharpe (0.65 vs 0.64). But the
  excluded days still made money, so total return falls by more than half.

## Honest read

The registered question was whether Ani's regime gate makes TQQQ safe enough
to beat gated QQQ on his terms. It does beat gated QQQ on return — but that
says more about the gate than about TQQQ: **gated QQQ returned +18% in 16.8
years**, because a gate built to time a cross-sectional rotation is invested
only ~35% of days and its gap leg systematically misses strong index days.
Stacked against the baselines Ani actually judges by, both gated arms were
crushed by buy-and-hold QQQ (+1,621%) and even SPY (+805%), and gating did not
tame TQQQ's drawdown (−46.4% vs buy-and-hold QQQ's −35.1%). The trend filters
split cleanly: the 200-day filter is actively harmful here (it vetoes
recoveries), the efficiency-ratio filter is a real risk filter — half the
drawdown, same Sharpe — that fails the return bar because what it excludes
still profits. **This formulation failed; the TQQQ idea is not thereby
refuted** — but if leveraged index exposure is ever proposed again, it needs a
different, slower chassis registered as its own test, not this gate. No live
rule changes follow from this test; adoption remains Ani's call.

## Data caveats

- yfinance adjusted prices are not bit-stable between downloads (~1e-6
  relative revisions minutes apart). The gate's knife-edge comparisons
  (gap ≥ 0.00%, close vs EMA21) flip a handful of days on that noise: across
  three executions on 2026-11-28, Arm A's full-window total ranged
  +637% → +694% (switches 1,362–1,368). **The verdict was identical in every
  execution** (return leg 3/3, drawdown leg failed in all sub-periods;
  F/G not PROMISING). Treat the second decimal of any gated figure as noise.
- Sub-period max drawdowns are computed within each sub-period's own equity
  curve (from 1.0), per the chassis convention; state-split drawdowns are
  within-state curves on that state's days only.
- The initial entry at the close of TQQQ's first session is uncosted, the
  same single-purchase convention as the baselines.
