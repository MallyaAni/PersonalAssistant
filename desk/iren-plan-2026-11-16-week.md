# IREN plan — week of Mon Nov 16, 2026 (one page, decision-only)

_Written Sun Nov 15 evening from the standing rules and Friday's verified position. Execution is always Ani's._
_Levels corrected 2026-11-18 per files/level-audit-2026-11-18.md: every level in this plan is a zone with provenance, a dated printed extreme, a rolling computed pivot, or her basis — no bare frozen singles._

## Position (verified Nov 13 evening, Plaid)
- 10,109 IREN common: 10,000 in Schwab Individual (margin, …5855) @ $22.46 blended basis + 109 in HSA
- IRAs hold no common — 45,000 sh of IRE (2× IREN ETF) instead; a common sale does **not** exit IREN exposure
- Short puts still open: IREN Jan-2029 $25 ×4,000
- ~$325.6K cash across accounts

## Monday Nov 16 — the standing call
- Friday closed **$18.17**, below the $18.51 decision level on heavy volume → **TRIM 15% of common ≈ 1,516 shares**. ($18.51 was that day's S1 — a classic pivot computed from the Thu Nov 12 bar; a dated pivot, not a standing level. The rolling S1 now comes from zones_trendlines.json.)
- No fixed cancel-line stands: ~$19.51 was the descending trendline's value at the Nov 13 close, and that trendline is now **BROKEN** (break 2026-11-11) in the zones engine — reinstate a cancel-line only from a live trendline value while a line is active
- Next supports if it keeps falling: **$17.16** (swing extreme — 2026-11-05 low, 1 touch), then the **support zone $14.95–$16.09** (full-history cluster, 6 touches); rolling S1/S2 from zones_trendlines.json (Nov 17 bar: S1 $15.12, S2 $14.44) sit inside/below it. ($17.50 was a frozen S2 from the Nov 10 bar — removed 2026-11-18.)
- 8:00am pre-market check and 3:55pm pre-close check are already scheduled — decisions on closes, not intraday touches

## If it rallies instead
- There is no structural "sell-into-strength zone" overhead: the old $22.00–$24.50 stack was built on $23.34 / $24.50, which have no basis in any bar, pivot calc, or zone (level audit 2026-11-18) and are removed. The first structural level above is $28.88.
- $22.46 is her blended cost basis — a position fact, not a market level or resistance. Weekly EMA200 $24.08 is a computed average — context only, never a trigger.
- Standing: strength is an execution window for the already-triggered 15% trim steps (if Monday's weakness trim already went, a strength trim is the second 15% step) — execution is Ani's
- **Proposed, not yet adopted:** if it tags the basis area intraday but is closing weak (back under $22.46 into the bell), take a double step — 30% total — instead of 15%
- **~$29 ($28.88 LH — swing extreme, 2026-10-28 high, 1 touch; engine resistance zone 28.88–28.88) on a close is the only structural trend change.** Everything below it is still lower highs / lower lows

## Real-time — NEW Sun Nov 15 evening (at Ani's request, on test #80)
- Hook `iren-vwap-fade-alerts` is LIVE: during market hours it watches for the FIRST intraday touch of the prior-day high / prior-day low / fixed prior-day 21 EMA that is **counter-trend AND stretched past session VWAP** — test #80's claim cell (held into the close 48.3%, n=201; the downtrend-bounce arm 43.8%, n=121). When it fires, Ani gets one ≤3-line alert naming the level, the stretch, and the historical hold rate, framed as this plan's trim-into-strength window. It does NOT change the plan: decisions still land on closes and the 3:55pm check. Detector replay-verified field-for-field against #80's data (Oct 26, 2026 bounce: PDH $26.47, 11:15, +6.47% vs VWAP → claim; Fri Nov 13 break: with-trend → correctly silent). Backtest-supported; #79/#80 forward accrual still running.

## Not doing
- **No full-position intraday VWAP sale-and-rebuy.** Ani's own condition: not before an immediate catalyst; NVDA earnings are Tue Nov 17. The idea is unproven (see Test #79 / holdout draft) and a full exit still leaves the IRE + short-put exposure. Wash-sale caution: rebuying common within 30 days of a loss sale defers the loss.
- **No new buys.** Regime risk-off, QQQ below its 200-day, #72 parked in QQQ.

## Catalysts this week
- **Tue Nov 17:** NVDA earnings — swing event for the whole AI complex
- **Wed Nov 18:** Anthropic (ANT) pricing. Filed range $70–$78; Robinhood request may carry a higher authorised max (Ani saw $70–85) — cap at $78 if only the filed range is wanted, and use the post-pricing confirmation window rather than autopilot. Request only what she'd hold 30+ days; do not chase day one (Thu Nov 19)
- Schwab margin call (flagged Fri Nov 13, $44,500 figure) is still **unconfirmed** as handled — Monday's trim comes out of that same margin account
