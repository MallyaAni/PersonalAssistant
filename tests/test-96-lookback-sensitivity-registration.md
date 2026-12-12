# Test #96 — Rotation lookback sensitivity: is the 20-session ruler the right length?

**STATUS: REGISTERED 2026-12-10, pre-registration filed before any simulation.**

Registered 2026-12-10, at Ani's direction on the Dec 9, 2026 voice call.
One test only, one question only (Ani's rule, same call: create only useful
tests, one test per question). The three arms ARE the one parameter under
test — a lookback sensitivity, not variant sprawl.

## Question

Live #72 ranks baskets by trailing 20-session equal-weight relative
strength. Is 20 sessions the right ruler, or does a longer lookback yield
better results? Ani's hypothesis: a longer window would yield better
results. His own counter-concern: sector moves are news/catalyst-driven
and can flip at any moment, so a longer window may lag too much to work.
The test decides — neither side is assumed.

## Design (frozen)

- **Base machinery:** live #72 exactly as in tests #94/#95 — same regime
  gate, same QQQ risk-off, same 3 baskets, window 2022-10-03 → 2026-11-04,
  costs 7.5 bps × Σ|Δ| at each open rebalance. Live #72 untouched;
  research-only.
- **Baskets:** Builders IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR;
  Chips NVDA, AMD, AVGO, ARM, TSM, ASML, AMAT, KLAC, LRCX, ANET, CRDO;
  Memory MU, SNDK, WDC, STX.
- **ONLY the ruler length changes.** Arms: 20-session (control), 40-session,
  60-session. Leader = highest trailing-L-session equal-weight basket
  return at the prior close, ties → Builders (same tie-break as #72).
  No extra baskets, no gate changes, no risk-off changes.
- **Data:** reuse `test-93-opens-aligned.csv` (54-name panel). No new data
  source. The basket daily series are computed over the full calendar, so
  the 40- and 60-session rulers have genuine history from the first window
  day (no warm-up fallback inside the window — verified by the runner:
  the 20-session control must reproduce #72 exactly, which it can only do
  if the series pre-date the window).
- **Stress-episode edge analysis (pre-registered diagnostic):** for the 6
  in-window stress episodes (Oct 4–20, 2022; Aug 6, 2024; Apr 4–17, 2025;
  Apr 22–23, 2025; Mar 30–31, 2026 — all days the system sat parked in
  QQQ), report per arm: leader chosen on the first risk-on day after the
  episode, switches in the 20 risk-on sessions after re-entry, and days
  until the arm's leader settles (equals the leader it holds 20 risk-on
  sessions later). This speaks directly to Ani's news-flip concern: does
  the longer ruler re-enter the right leader late, or does its smoothing
  skip the whipsaw the 20-day ruler suffers?

## Bars (frozen, identical to #94)

An arm passes only if ALL hold: (1a) costed total > #72 (+706.85%) AND >
#33 (+618.17%); (1b) price-only total > #72 (+1,291.37%); (2) costed total
> QQQ (+159.03%) and > SPY (+120.30%); (3) beats #72 in ≥2 of 3
sub-periods (costed); (4) Sharpe ≥ SPY 1.32 (guardrail); (5) drawdown under
the relative rule (within −40%, else excess return over #72 ≥ 5× excess DD
beyond −40%). The 20-session arm is the control: it passes only by
reproducing #72, so it is judged by the controls, not the bars.

## Prior (pre-registered)

NEUTRAL. No prior for or against. Ani's belief (longer is better) is the
hypothesis under test, not evidence; his counter-concern (news flips make
longer windows lag) is equally live. The 20-session ruler is the incumbent
because #72 passed with it, not because the length was ever tested.

## Controls (all must pass before any arm is read)

(a) verbatim harness reproduces #33: +1,017.8% price-only (published
window), +1,078.9% price-only (engine window), +618.17% costed (engine
window); (b) this generalised runner, 3-group mode with chooser forced to
Builders, is byte-identical (max |dRet| < 1e-12) to the verbatim costed
control; (c) the 20-session arm reproduces #72 exactly (+706.85% costed /
+1,291.37% price-only, 70 switches) against #72's saved results JSON;
(d) the AdjOpen construction reproduces engine_ohlc AdjOpen for NVDA to
the cent (max |d| < $0.02) over the window.

## Scope

RESEARCH ONLY — live #72 untouched; the #72 May 3, 2027 judgment stays
clean. If a longer lookback wins on the pre-registered bars, adopting it
would change live #72's ruler — that is Ani's decision, not this test's.
Nothing is changed by the test itself: no basket set, gate, grading,
dashboard, or cron change.
