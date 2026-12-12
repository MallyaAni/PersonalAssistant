# Test #78 — clean-room re-verification (2026-11-15)

**Ani challenged #78's correctness in chat ("Are you 100% sure that the test was done correctly?"). This re-verification was run to her standard: an independent implementation, written from scratch, fresh data, event-by-event comparison. Outcome: #78's verdict is CONFIRMED in substance — with one data-vintage qualification, documented in full below.**

## Method

- New script (`intraday-vwap-test-78-reverify-2026-11-15.py`), written independently: no import, copy, or reading of #78's code. Only the registered definitions were used (from #77/#78's register entries): #77's touch definitions, prior-day levels and prior-close daily 21 EMA from daily bars, cumulative session VWAP (typical price × volume, bars up to and including the touch bar), classification = level vs VWAP at the touch bar, hold-through = close beyond the level in the touch direction.
- Fresh Yahoo chart-API pulls (15m, 60d; daily, 1y) for the same 12 names; same completed-session rule (≥ 20 bars, 15:45 last bar); same window — all 12 names returned exactly 60 sessions, 2026-08-21 → 2026-11-13, matching #78's coverage exactly.
- Comparison against #78's saved events CSV on identity (symbol, date, level type) plus touch time, direction, VWAP side and hold flag exactly, and level value / VWAP value numerically.

## Headline reproduction

| | #78 (as published) | Clean-room rebuild |
|---|---|---|
| Events | 512 | 509 |
| Above-VWAP hold | 53.7% (n = 270) | 53.4% (n = 268) |
| Below-VWAP hold | 56.6% (n = 242) | 56.8% (n = 241) |
| Unconditional hold | 55.1% | 55.0% |
| Pooled gap | −2.9pp | −3.4pp |

The verdict bar was a ≥ 10pp pooled gap. Both vintages land an order of magnitude inside it. **Verdict NOT SUPPORTED reproduces.**

## Event-by-event comparison

- 509 events are common to both sets; **503 match exactly on every compared field** (identity, touch time, direction, VWAP side, hold flag; level values agree to ≤ 0.00005 everywhere; VWAP within 0.1% on all 503).
- 9 discrepancies, every one traced to the data source, none to either implementation:

**3 events present in #78, absent in the rebuild** — AMD 2026-10-21 PDH, AMD 2026-11-11 PDH, NVDA 2026-09-04 PDH. Each turns entirely on the 09:30 bar's open vs the level (touch requires the open on the near side; a gap through the open is not a touch). Proven cause: **Yahoo's chart API serves two variants of the opening 15-minute bar's open across pulls.** In six repeated fetches per name, each of these sessions' 09:30 bars appeared with both opens (identical high, low, close and volume): AMD 2026-10-21 open 545.69 or 550.57 (PDH 548.11); AMD 2026-11-11 open 532.99 or 543.06 (PDH 539.25); NVDA 2026-09-04 open 230.19 or 231.14 (PDH 230.40). #78's own session files record the below-level opens (545.69 / 532.99 / 230.19) — **#78 applied the registered definition correctly to the data it fetched**; the rebuild's pull received the above-level variants, on which those sessions are gap-throughs and correctly produce no event.

**1 touch-time difference** — AMD 2026-08-31 PDL: rebuild 09:30, #78 12:00. Same phenomenon on the opening bar's *low*, which also has two served variants (463.88 vs 466.42; PDL 465.29). #78's session file records day low 465.19 — the 12:00 bar's low — confirming its pull never saw a sub-PDL low before 12:00. VWAP side (below) and hold flag (False) are identical; only the time bucket differs, which #78's verdict does not use.

**5 VWAP values differing by 0.15–0.40%** — AMD 2026-10-16 PDL, AMD 2026-10-28 EMA21, NVDA 2026-09-29 PDL, NVDA 2026-10-19 PDH, WULF 2026-08-21 PDL. Small bar-vintage differences between the two pulls (a systematic formula difference is ruled out: it would shift all 509, not 5). **Zero classification flips, zero hold-flag flips** — every one of the 509 shared events agrees on side and hold.

## Materiality

Removing the 3 disputed events from #78's published numbers moves the pooled gap from −2.9pp to −3.4pp; the n floors (≥ 100 per side) hold under both vintages (268 / 241 on the rebuild). No verdict leg is close under either vintage. The direction-subset pattern #78 reported descriptively is likewise unchanged in character (the rebuild's cells: up×above 204 / 45.1%, up×below 42 / 81.0%, down×above 64 / 79.7%, down×below 199 / 51.8%).

## Conclusion

**CONFIRMED.** #78's implementation and verdict reproduce under an independent implementation. The one qualification Ani's standard requires stating plainly: the published point estimates are data-vintage-dependent at the ±0.3pp level, because Yahoo's 15-minute opening bars are not stable across pulls — no implementation can reproduce the exact 512-event set bit-for-bit from the live API. What is certified: the verdict is identical under both observed vintages, and 503 of 509 shared events reproduce exactly on every field. #78's files are left untouched; this report and the results JSON (`intraday-vwap-test-78-reverify-2026-11-15-results.json`) stand alongside them.

**Standing caveat for the intraday line (#77/#78/#79):** any future test on Yahoo 15m data inherits this opening-bar instability — a handful of events per 500 will be vintage-dependent. Verdict bars must be wide enough to absorb it (the 10pp bars used here are), and event counts should be reported as approximate at the ±3 level.
