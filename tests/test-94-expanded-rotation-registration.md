# Test #94 — Expanded rotation: more sector baskets as a modification of #72

**Pre-registration. Written BEFORE any simulation. No variant figure has been read.**

**Registered:** 2026-12-10, at Ani's direction on the Dec 9, 2026 voice call:
"keep 72 and make this 72 like just a modification of 72" — add cybersecurity,
energy/oil names, Coca-Cola / consumer staples, "and all that. Try to find
various types of baskets." Graded consistently with C5-V3 like SNDK.
**Scope:** RESEARCH ONLY. Live #72 is untouched. The variant is tracked
separately (like #33) until it passes and Ani adopts it. No live grade logic,
decision levels, dashboard content, cron, or alert changes under this
registration, whatever the verdict. The #72 May 3, 2027 judgment stays clean.

## Question

#72 rotates among 3 groups (Builders / Chips / Memory) and passed. #73 widened
the menu to 5 groups (adding Platforms + Software) and FAILED — widening the
menu diluted leadership. Does widening the menu with the sectors Ani named —
cybersecurity, energy/oil, consumer staples — plus the other coherent groups
the universe supports, help or hurt? The new groups are mostly defensive /
cyclical, unlike #73's growth groups, so this is a different hypothesis about
*which* groups dilute: #73 says growth groups crown noise leaders; the open
question is whether defensive/cyclical groups behave differently. The mechanism
for defensives to help is narrow — the regime gate already parks in QQQ on
risk-off days — so a defensive group must lead on risk-on days AND then
outperform to earn its keep.

## Prior (pre-registered, from #71/#73/#74)

Directionally AGAINST the variant. #71: widening a held basket diluted it
(FAIL). #73: widening the menu 3→5 cost −67.3pp costed vs #72, switches 70→93
(+33%), leadership persistence 49.7%→39.6% (FAIL). #74: a slower leadership
ruler also failed. #94 widens further (3→6 primary, 3→8 secondary). A marginal
pass on this window is weak evidence: this is the FIFTH basket-structure test
on the same window (#71, #72, #73, #74, #94), and the bars below are the same
bars #73 failed.

## Basket set (membership fixed by sector, never by performance)

### Arm A — PRIMARY (6 groups, 37 names)

| Group | Members | Status |
|---|---|---|
| Builders | IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR | as #72 |
| Chips | NVDA, AMD, AVGO, ARM, TSM, ASML, AMAT, KLAC, LRCX, ANET, CRDO | as #72 |
| Memory | MU, SNDK, WDC, STX | as #72 |
| Cybersecurity | PANW, CRWD, FTNT, NET, ZS | NEW — Ani named it |
| Energy | XOM, CVX, COP, EOG, SLB | NEW — Ani named oil |
| Consumer Staples | KO, PG, WMT, COST | NEW — Ani named Coca-Cola |

### Arm B — SECONDARY (8 groups, 43 names)

Arm A plus:

| Group | Members | Status |
|---|---|---|
| Industrials | CAT, GE, ETN | NEW |
| Healthcare | JNJ, LLY, UNH | NEW |

Arm B is a pre-registered sensitivity, not a second primary: it answers "the
full set" while Arm A stays a clean test of the sectors Ani named. The primary
verdict binds the recommendation; Arm B is reported alongside. If Arm A passes
and Arm B fails, the recommendation is Arm A's set. If both pass, the 8-group
set. If both fail, drop.

### Excluded, with reasons (decisions, not oversights)

- **Platforms** (AAPL, MSFT, GOOGL, META) and **Software** (ORCL, PLTR, CDNS,
  SNPS): tested in #73 as the 5-group variant; FAIL. Re-including them would
  conflate #73's failed arms with the new question.
- **CLS**: data-center power/cooling; no coherent ≥3-name power basket in the
  universe without mixing utilities/industrials. Same logic as #73's ETN
  exclusion.
- **HD, JPM, LIN, NEE**: lone names in their sectors (retail, financials,
  materials, utilities) — no group.
- **AMZN, NFLX**: outside the frozen 54-name universe (joined the live
  universe Dec 4, 2026, after the window end); no group in any case.
- **QQQ, SCHD, XLE**: ETFs/benchmark — baskets are single-name stocks only.

## Universe and history handling (frozen; no restatement)

- **Window:** engine window 2022-10-03 → 2026-11-04, same as #72/#73.
  Published window to 2026-11-06 for the #33 control only.
- **Frozen universe:** the 54-name panel (the live 56-name universe minus
  AMZN/NFLX, which joined Dec 4 — after the window end). Every Arm A/B member
  except the 5 cybersecurity names is in the frozen 54 AND in the live
  56-name universe (graded daily).
- **Cybersecurity names are NOT in any grading universe.** They enter this
  test ONLY as rotation-basket members (price-only). The rotation chooser is
  price-only, exactly as in #72/#73 — grades are not an input — so no grade
  history is needed and none is restated. **This test adds no names to the
  grading universe and restates no grade history.** The pending AMZN/NFLX
  history A/B decision (backfill vs start-from-present) is unaffected by this
  test and is not needed for it.
- **Price history:** all basket members have full history from 2022-01-03 in
  `files/data/prices/` except the known late listers handled by the
  listed-history convention (CRWV 2025-03-28, ARM 2023-09-14, CORZ 2024-01-24,
  NBIS 2024-10-21, SNDK 2025-02-13 — same as #72/#73).

## Machinery (frozen, same shape as #72/#73)

- Same regime gate (QQQ adjusted open gap, VIX prior close/change, QQQ prior
  close vs 21 EMA) from the verbatim Chassis33; risk-off = 100% QQQ.
- Leader = highest trailing 20-session equal-weight basket return at the prior
  close (point-in-time). Ties or insufficient data → Builders (tie-break
  order: Builders, Chips, Memory, Cybersecurity, Energy, Staples,
  Industrials, Healthcare).
- Equal weight within the held basket; names enter under the listed-history
  convention (applied weights renormalise over names with a valid bar that
  session).
- Costs 7.5 bps × Σ|Δ| at each open rebalance. (Live #72 runs zero-cost since
  Nov 13 by Ani's direction; the backtest keeps 7.5 bps for comparability
  with the #72/#73 controls.)
- One change at a time: the variable under test is the expanded basket set,
  not a new regime gate, ruler, or grading rule.

## Data method for names without OHLC files (pre-registered)

The rotation machinery needs Opens. `data/hybrid_ohlc/` + `final-engine-audit/
engine_ohlc/` cover only the 32-name panel. The new names have closes only
(`data/prices/`). Opens come from the Nasdaq.com unofficial historical endpoint
(stocks assetclass, fromdate 2022-10-03), exactly as #93 did — no account,
no sign-up, no paid service:

- Energy / Staples / Industrials / Healthcare members: reuse
  `files/test-93-opens-aligned.csv` (already basis-aligned and validated in
  #93; 54,354 opens, 6 validation violations incl. the Jan 24, 2023 NYSE
  glitch day — violation dates fall back to close-t+1 execution, as in #93).
- Cybersecurity members (PANW, CRWD, FTNT, NET, ZS): fetch with #93's method
  (`test-94-fetch-opens-cyber.py`), align per-date basis ratio
  b(t) = archive Close / Nasdaq Close, aligned Open = Nasdaq Open × b(t),
  validate aligned Open inside the archive [Low, High] ±1%.
- Per-ticker frames for non-OHLC names: AdjOpen = aligned Open ×
  (Adj Close / Close) from `data/prices/`; Adj Close from `data/prices/`.
  This is exactly the `fetch_any` formula with the aligned Open substituted.
- **Stop rule:** if the cyber fetch fails for a name after 3 tries, or its
  alignment validation fails beyond the close-t+1 fallback, the test STOPS
  and reports a data failure with no verdict. The basket is not built on
  closes alone — that would break the chassis.

## Controls (ALL must pass before any variant figure is read)

- (a) Verbatim harness reproduces #33: +1,017.8% price-only (published
  window), +1,078.9% price-only (engine window), +618.17% costed.
- (b) Generalised runner forced to Builders is byte-identical to the verbatim
  costed control (max |Δret| < 1e-12).
- (c) 3-group mode reproduces #72: +706.9% costed / +1,291.4% price-only,
  70 switches, vs #72's saved results JSON.
- (d) 5-group mode reproduces #73: +639.6% costed / +1,190.8% price-only,
  93 switches, vs #73's saved results JSON.
- (e) Data control: the AdjOpen construction (aligned Open × AdjClose/Close)
  reproduces `engine_ohlc` AdjOpen for NVDA to the cent (max |Δ| < $0.02)
  over the window; cyber alignment validation violations listed with dates.

A failed control stops the run. No verdict.

## Bars (frozen)

Primary Arm A passes only if ALL hold:

1a. Costed total return > #72 (+706.85%) AND > #33 (+618.17%).
1b. Price-only total return > #72 (+1,291.37%).
2. Costed total return > QQQ (+159.03%) and > SPY (+120.30%).
3. Beats #72 in ≥2 of 3 sub-periods (costed; G1 2022-10-03–2023-12-29,
   G2 2024-01-02–2025-10-24, G3 2025-10-27–2026-11-04).
4. Sharpe ≥ SPY's 1.32 (guardrail).
5. Drawdown under the relative rule: within −40%, else excess return over
   #72 ≥ 5× excess drawdown beyond −40%.

Arm B is judged by the same bars vs #72, reported alongside; it does not
alter the primary verdict.

## Mandatory reporting

Switches per year vs #72's 70 and #73's 93; days per group; leadership
persistence vs chance (6-way 16.7%, 8-way 12.5%); cost drag vs #72;
per-subperiod leadership; risk-on day count; worst single-group contribution.
Both arms' full period stats (costed and price-only) in the results JSON.

## Grading-coverage deliverable (required section of the report, NOT a test input)

For each proposed NEW name (the 5 cybersecurity names — every other basket
member is already in the live 56-name universe and graded daily), state per
analyst whether a daily stance can be produced, from the code, and what a
missing analyst means for the grade:

- Fundamental, technical, value, rotation, DeepSeek sentiment.
- Sentiment scores EDGAR 8-K earnings releases ONLY — it is not daily: it
  persists as last-good tone until the next print. State what a new name's
  sentiment stance is before its first covered earnings.
- State what setup each missing analyst needs (EDGAR cache, SIDES assignment,
  tone-pickup registration, universe extension) and that adding names to the
  grading universe rewrites rank-based history (the #92 finding: AMZN/NFLX
  re-graded 3% of historical grades) — gated by the pending AMZN/NFLX A/B
  decision, not resolved here.

## What adoption would change (for the recommendation)

If Arm A passes: live #72's basket set widens to the 6 groups — same regime
gate, same 20-session ruler, same QQQ risk-off. Open questions for Ani at
adoption: whether the May 3, 2027 judgment clock resets or continues (the
system under judgment changes); the new basket names need grading-universe
onboarding (EDGAR fetch + SIDES assignment + tone pickup) BEFORE live adoption
so the dashboard grades them consistently with SNDK; #33 continues as
comparator. If it fails: live #72 stays 3-group and the expansion is closed.

## Files

- Registration: `files/test-94-expanded-rotation-registration.md` (this file)
- Register entry: `experiment-register.md`, `### #94`
- Cyber opens fetch: `files/test-94-fetch-opens-cyber.py`
- Cyber aligned opens: `files/test-94-opens-cyber-aligned.csv` (+ report JSON)
- Script: `files/test-94-expanded-rotation.py`
- Results: `files/test-94-expanded-rotation-results.json`
- Report: `files/test-94-expanded-rotation-results.md`
