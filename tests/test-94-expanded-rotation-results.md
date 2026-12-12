# Test #94 — Expanded rotation: more sector baskets as a modification of #72

**RESULT: FAIL — both arms. Recommendation: DROP. Live #72 stays 3-group.**

Registered 2026-12-10 (pre-registration filed before any simulation).
Window 2022-10-03 → 2026-11-04. Costs 7.5 bps × Σ|Δ| at each open rebalance.
Live #72 untouched throughout; this was a research-only variant.

## Verdict

| | Costed total | Price-only total | Sharpe (costed) | MaxDD (costed) | Sub-periods vs #72 | Bars |
|---|---|---|---|---|---|---|
| **#72 (live, 3 groups)** | **+706.85%** | **+1,291.37%** | 1.370 | −33.60% | — | — |
| #33 (paper) | +618.17% | — | — | — | — | — |
| **Arm A — 6 groups (PRIMARY)** | **+499.40%** | **+946.13%** | 1.226 | −35.45% | 1 of 3 | **1 of 6 passed** |
| **Arm B — 8 groups (SECONDARY)** | **+497.67%** | **+944.68%** | 1.238 | −33.95% | 0 of 3 | **1 of 6 passed** |
| #73 (5 groups, for reference) | +639.59% | +1,190.79% | 1.359 | −32.64% | — | FAIL |
| QQQ | +159.03% | — | 1.217 | −22.77% | — | — |
| SPY | +120.30% | — | 1.320 | −18.76% | — | — |

Arm A misses #72 by **−207pp costed (−345pp price-only)** and misses #33
costed by −119pp. Arm B is no better (+497.67% costed, 0 of 3 sub-periods).
The only bar either arm passes is beating QQQ/SPY (bar 2); both also pass
the drawdown rule (within −40%), which is not a win — it only says the
failure was not a blow-up. Both fail the Sharpe guardrail (1.226 / 1.238
vs SPY 1.320).

Bars (frozen in the registration):

| Bar | Arm A | Arm B |
|---|---|---|
| 1a. Costed > #72 (+706.85%) AND > #33 (+618.17%) | ✗ (+499.40%) | ✗ (+497.67%) |
| 1b. Price-only > #72 (+1,291.37%) | ✗ (+946.13%) | ✗ (+944.68%) |
| 2. Costed > QQQ (+159.03%) and SPY (+120.30%) | ✓ | ✓ |
| 3. Beats #72 in ≥2 of 3 sub-periods (costed) | ✗ (1 of 3: G1 only) | ✗ (0 of 3) |
| 4. Sharpe ≥ SPY 1.32 | ✗ (1.226) | ✗ (1.238) |
| 5. Drawdown rule (within −40%, else 5:1 excess) | ✓ (−35.45%) | ✓ (−33.95%) |
| **PASS** | **NO** | **NO** |

Sub-periods, costed: Arm A G1 +88.91% (beats #72's +87.09%), G2 +224.19%
(vs #72 +289.28%), **G3 −2.13% (vs #72 +10.79%)** — the variant *lost money*
in the most recent sub-period while #72 gained. Arm B: G1 +77.00%,
G2 +216.02%, G3 +6.85% — beats #72 in none.

## Mechanism: the same dilution #73 showed, worse

- **Switches:** Arm A 92 vs #72's 70 (+31%); Arm B 97 (+39%). #73 was 93.
- **Leadership persistence (20d):** Arm A 36.6% (137/374) vs #72's 49.7%;
  Arm B 31.3% (117/374). Chance is 16.7% (6-way) / 12.5% (8-way) — the
  rule still beats chance, but the extra choices keep crowning leaders
  that do not persist.
- **Days stolen from the engine:** Arm A held Builders 180 days (vs #72's
  197) and Memory 81 (vs 102). The new groups took 66 of 374 risk-on days
  (Cybersecurity 42, Energy 13, Staples 11). Arm B: Builders 175, Memory
  74; new groups took 81 days.
- **The recent period is where it hurts:** in G3 (Oct 2025–Nov 2026) #72
  held Memory 55 of 75 risk-on days; Arm A held it 47, with Cybersecurity
  taking 12 and Energy 7 — and Arm A's G3 costed return is −2.13% vs
  #72's +10.79%.
- **Not a cost story:** total cost drag Arm A 55.65% vs #72 54.45% — only
  +1.2pp more. The loss is leadership dilution: the price-only gap
  (−345pp) is wider than the costed gap (−207pp).

Standalone basket totals over the window (continuously held): Memory
+981.10%, Builders +755.25%, Chips +608.76%, Industrials +351.22%,
Cybersecurity +217.96%, Staples +83.41%, Healthcare +76.54%, Energy
+41.57%. The new groups' standalone returns are far below the #72 groups'
— but standalone is not the test; the rotation's job is to hold the leader
at the right time, and the new groups led on days when Builders/Memory
would have done better.

## Leave-one-out attribution (costed; delta = full total − LOO total)

A negative delta means removing the group *improved* the total — the group
was a drag. A positive delta means the group helped.

| Group | Arm A LOO total | Arm A delta | Arm B LOO total | Arm B delta |
|---|---|---|---|---|
| Builders | +159.39% | **+340.02** | +168.91% | **+328.76** |
| Chips | +567.35% | −67.95 | +558.62% | −60.95 |
| Memory | +544.31% | −44.91 | +379.99% | +117.69 |
| Cybersecurity | +430.06% | **+69.34** | +471.34% | **+26.33** |
| Energy | +674.25% | **−174.85** | +584.26% | **−86.59** |
| Staples | +537.41% | −38.01 | +493.11% | +4.56 |
| Industrials | — | — | +502.67% | −5.00 |
| Healthcare | — | — | +511.66% | −13.99 |

Two readings, both stable across arms:

1. **Energy is the biggest drag in both arms** (−174.85pp in A,
   −86.59pp in B). The oil basket's 13 (A) / 6 (B) leadership days were
   the most expensive days in the variant.
2. **Cybersecurity is the only new group that helped in both arms**
   (+69.34pp in A, +26.33pp in B). It is also the only new group whose
   standalone return (+217.96%) is in the same league as the #72 groups.
3. **Builders is the engine:** removing it collapses either arm to
   ~+160–169% — barely above QQQ's +159.03%. The variant lives or dies on
   Builders days, and the extra choices mostly take days *away* from
   Builders.

The LOO deltas are attributions of one counterfactual each, not
independent measurements — the Memory sign flip between arms (drag in A,
helped in B) shows their noise. The headline (both arms fail by 200pp+)
does not depend on them.

## Controls — all 11 pass (no verdict was read before they did)

- (a) Verbatim harness reproduces #33: +1,017.8% price-only (published),
  +1,078.9% (engine), +618.17% costed.
- (b) Runner forced to Builders byte-identical to the verbatim costed
  control (max |Δret| = 0.00e+00).
- (c) 3-group mode reproduces #72 exactly: +706.85% costed /
  +1,291.37% price-only, 70 switches.
- (d) 5-group mode reproduces #73 exactly: +639.59% costed /
  +1,190.79% price-only, 93 switches.
- (e) Data control: the AdjOpen construction (aligned Open × AdjClose/Close)
  reproduces `engine_ohlc` AdjOpen for NVDA to the cent — max |Δ| $0.0050
  over 1,367 days (bar: < $0.02).

## Data for the new names

- **Cybersecurity opens:** 5,145 aligned opens fetched from Nasdaq.com
  (same unofficial endpoint #93 used), 1,029 days per name, basis ratio
  1.0000 throughout (both vendors agree — no in-window corporate-action
  divergence for these names), **0 validation violations, 0 fetch failures**.
  File: `files/test-94-opens-cyber-aligned.csv` (+ alignment report JSON).
- **Energy / Staples / Industrials / Healthcare opens:** reused
  `files/test-93-opens-aligned.csv` (54,354 opens, 6 validation violations
  across the 54-name panel). The only violation dates touching a #94 basket
  member are JNJ 2023-01-24 + 2023-08-23 and LLY 2023-01-24 (the Jan 24,
  2023 date is the NYSE opening-auction glitch day). On those 3 name-days
  the split was collapsed — AdjOpen set to the prior close's Adj Close —
  preserving the day's close-to-close return exactly and removing only the
  unreliable overnight/intraday split. Arm A has zero violation dates.
- **History handling (as registered):** frozen 54-name panel; the 5 cyber
  names entered ONLY as rotation-basket members (price-only). No names were
  added to the grading universe and no grade history was restated. The
  pending AMZN/NFLX history A/B decision is unaffected.

## Grading coverage: can we get DAILY ratings from ALL analysts for the new names?

Ani asked this on the Dec 9 call; it is an explicit part of this
deliverable. The answer is verified from the grading code
(`h3-paper-trading/h3_paper_update.py` `build_panels`,
`files/completed_grades.py`), not from a summary. The 5 cybersecurity
names are in an identical position — none has an EDGAR cache file, a tone
file, or a SIDES assignment — so one table covers all five
(PANW, CRWD, FTNT, NET, ZS).

| Analyst | Daily stance today? | What it needs | What it needs it for |
|---|---|---|---|
| Fundamental | **NO** | EDGAR companyfacts fetch (CIKs below) + `build_quarters` parsing | Revenue / gross-profit quarters; needs ≥5 quarters for the yoy legs. All five names have years of filings, so this is feasible once fetched. |
| Technical | **YES** | Nothing — price history in `data/prices/` from 2022-01-03 covers every warm-up (120-session residual momentum, 60-session range, 20-session band) | Price only (EMAs, residual momentum, band position, range) |
| Value | **NO** | EDGAR TTM revenue + shares outstanding **AND a SIDES assignment** | `ELIGIBLE = t in SIDES`; without a side, VALUE_SCORE is NaN → stance 0, conviction 0. Value is weight 3 — the biggest analyst. |
| Rotation | **NO as coded** | A SIDES assignment | `SIDE_SIGN` is NaN without a side → ROT_SCORE NaN → stance 0, conviction 0. Price data exists; once a side is assigned, YES. |
| DeepSeek sentiment | **NEUTRAL until the first covered earnings** | CIK registered in the tone pickup + EDGAR 8-K Item 2.02 monitoring + DeepSeek scoring | Sentiment scores earnings releases ONLY — it is not daily. Before the first covered print the stance is 0 and the conviction is 0 (verified mechanically: unknown scores leave NaN ranks → stance 0 → `nan_to_num` → 0 in the vote sum; `release_bullish` is False, so no A+ boost). It also cannot trigger the veto — a 0 stance is not bearish. After the first scored release the stance persists (tone_expiry HARD is NOT applied) until the next print. |

CIKs (verified from SEC `company_tickers.json`, the same file the EDGAR
refresh uses): PANW 1327567, CRWD 1535527, FTNT 1262039, NET 1477333,
ZS 1713683.

**Grade consequence.** A cyber name added to the universe *today* — no
EDGAR, no tone, no side — would grade on **technical alone** (effective
weight ≈ 0.69 of 4.5; the other four analysts contribute exactly 0). That
is a 1-analyst grade, **not** consistent with SNDK's 5-analyst grade.
Full consistency needs, in order: (1) EDGAR companyfacts fetch
(fundamental + value data), (2) a SIDES assignment — cyber names are
software companies, so "software" is the natural side, but it is a
modeling decision: it puts them in the software peer group for value
cheapness and flips the rotation analyst's sign to −SPREAD, and (3) tone
pickup registration, with sentiment neutral until the first covered print.
None of that was done for this test — deliberately: the rotation test is
price-only and needs no grades.

**Caveat that also covers the existing basket members.** "Graded
consistently like SNDK" holds fully only for names in SIDES. The
energy/staples/industrials/healthcare members are already in the live
56-name universe and graded daily, but they are NOT in SIDES, so their
value and rotation stances are 0 — they grade on fundamental + technical
+ sentiment (3 of 5 analysts). KO is graded A (conviction 0.919, Dec 9
snapshot) on those three. The same would be true of a cyber name with
EDGAR + tone but no side: 3 analysts, not 5.

**Universe-extension caveat.** Adding names to the grading universe
rewrites rank-based history — the #92 finding: adding AMZN/NFLX re-graded
3% of historical grades (1,737/56,538 cells). Onboarding the cyber names
into live grading is therefore gated by the pending AMZN/NFLX history A/B
decision (backfill vs start-from-present), which this test does not resolve.

## Recommendation: DROP

- **Do not adopt the expansion as a #72 modification.** Both arms fail
  the pre-registered bars by wide margins, in the direction the
  pre-registered prior predicted (#73 FAIL). This is now the third
  consecutive menu-widening failure on the same window (#71 held-basket,
  #73 menu, #94 menu with defensive groups). The defensive/cyclical
  hypothesis is tested and does not rescue the widening: Energy is the
  worst drag in the variant, and Staples/Healthcare/Industrials add days
  without adding return.
- **Live #72 stays 3-group (Builders / Chips / Memory).** Nothing changes:
  no basket-set change, no regime-gate change, no grading change, no
  dashboard change, no cron change. The May 3, 2027 judgment clock is
  unaffected — the variant was tracked separately and is now closed.
- **What adoption would have changed (for the record):** the live #72
  basket set would have widened to 6 (or 8) groups with the same gate,
  ruler, and QQQ risk-off; the May 3 judgment clock would have needed
  Ani's call on reset vs continue; and the new names would have needed
  grading-universe onboarding (EDGAR + SIDES + tone pickup, above) before
  going live. None of that is triggered.
- **Follow-up option, flagged as post-hoc (NOT recommended on this
  evidence):** Cybersecurity was the only new group that helped in both
  arms. A 4-group variant (Builders/Chips/Memory/Cybersecurity) was NOT
  pre-registered, and testing it now would be a sixth bite at the same
  window after seeing which group helped — the multiple-comparison burden
  is already the fifth test. If Ani wants it, it needs its own
  pre-registration and a higher bar than the one #94 failed. The clean
  read of this test is that widening the menu does not work, and
  cherry-picking the one group that helped after the fact is how a
  backtest becomes a mirage.

## Files

- Pre-registration: `files/test-94-expanded-rotation-registration.md`
- Register entry: `experiment-register.md`, `### #94`
- Cyber opens fetch: `files/test-94-fetch-opens-cyber.py`
- Cyber aligned opens: `files/test-94-opens-cyber-aligned.csv`
  (+ `files/test-94-opens-cyber-alignment-report.json`)
- Script: `files/test-94-expanded-rotation.py`
- Results: `files/test-94-expanded-rotation-results.json`
- This report: `files/test-94-expanded-rotation-results.md`
