# Trendline audit — 2026-11-11

Audit of every trendline in `files/zones_trendlines.json` (file generated
2026-11-12T00:41:50Z, data as of the 2026-11-11 close), re-derived from raw
price data. Requested by Ani (2026-11-11): she does not fully trust the drawn
lines; this audit is the registered precondition for test #56's first verdict.
**Audit only — no file was modified.**

## Method and convention

- Price source: the same one the system itself uses — Yahoo chart API daily
  bars, raw quote OHLC (`h3-paper-trading/build_zones_trendlines.py` builds
  the file this way; `charts/build_charts.py` fetches the same endpoint).
  Anchors were checked against RAW session highs/lows. No adjusted data was
  used anywhere.
- Every line was re-derived with the generator's own logic: 5-bar fractal
  swing points, "major" points ≥20 sessions apart, descending line through
  the last two major swing highs (second lower), ascending through the last
  two major swing lows (second higher).
- Line-value convention (the one both the generator and the chart builder
  use): **slope is per CALENDAR day**; value at date d = anchor price +
  slope × calendar days from the anchor. Status: broken iff a daily close
  strictly after the second anchor crosses the line (close above a
  descending line; close below an ascending line); break_date = first such
  close. Touches: sessions after the second anchor, up to any break, whose
  high (descending) / low (ascending) came within 0.25 × ATR(14) of the line
  without a closing break.
- Data caveat (one session only): during the audit, Yahoo's chart API
  intermittently withheld the 2026-11-11 session — most responses ended
  2026-11-10, even though the generator's own 19:41 EST run had received
  Nov 11 (the file's as_of is 2026-11-11). The Nov 11 bar was therefore
  appended per ticker with close = the file's stored last_close (exact;
  independently corroborated for IREN at $20.84) and high/low recovered from
  the stored daily pivots (H = 2P − S1, L = 2P − R1, accurate to ~$0.02).
  All status/break verdicts depend only on closes, so they are exact;
  touches verdicts are unaffected in practice (every touches count matched
  exactly, and no Nov 11 high/low sat anywhere near the tolerance boundary).

## Summary counts

| Check | Result |
|---|---|
| Tickers in the file | **23** (see coverage note — not 54) |
| Trendlines stored | **25** (15 descending, 10 ascending) |
| Anchors checked | 50 — **50 exact** (price = raw high/low of the anchor session; genuine 5-bar swing point; correct last-two-major selection) |
| Statuses checked | 25 — **25 correct**, including every break_date |
| Touches counts checked | 25 — **25 correct** |
| Slopes | 23/25 exactly equal to the slope from the stored anchors; 2 differ by 0.0001/day (rounding note, §3 — not errors) |
| Lines with a substantive discrepancy | **0** |

## Coverage — the real finding

The implementation's arithmetic is right; the **coverage** is the thin part,
and it is a construction limit, not wrong lines:

- `zones_trendlines.json` only ever covers **23 tickers** — the generator's
  fixed universe (IREN, QQQ + the 21 watchlist-alert names). The other ~31
  names in the wider ~54-name book have **no trendlines computed at all**.
- Of the 23 covered names: **10 have at least one active line** (APLD, CIFR,
  MSFT, MU, WDC, STX, AVGO, ETN, CRDO, and NBIS which has one active + one
  broken); **11 have only broken lines** (IREN, QQQ, CRWV, WULF, CORZ, NVDA,
  SNDK, AMD, PLTR, COHR, ANET); **2 have no lines at all** (AAPL, CLS — no
  qualifying major swing pair).
- Line status split: 10 active / 15 broken. Charts draw only active lines,
  so on most covered names there is currently no line on the chart — which
  matches what Ani saw ("some others were missing").
- Against the full ~54-name book, names with an active trendline are 10 of
  54 (~19%); against the 23 covered names, 10 of 23 (~43%).

## IREN spot-check

- Anchors: **2026-09-23 high $49.37 → 2026-10-28 high $28.88 — confirmed
  exactly** against the raw Yahoo highs of those sessions; both are genuine
  fractal swing highs.
- Slope: **−0.5854/session (per calendar day) — confirmed exactly.**
- Status nuance: the expectation "unbroken" was correct **through the
  2026-11-10 close** (close $19.73 vs line value $21.27 that day). The
  **2026-11-11 close of $20.84 crossed the line's Nov 11 value of $20.68**,
  so the current file correctly records status = broken,
  break_date = 2026-11-11, touches = 4. The file (regenerated after the
  Nov 11 close) is right; the line broke on Nov 11 itself.

## Per-name table

| Ticker | Lines (desc / asc) | Stored status | Verdict |
|---|---|---|---|
| IREN | desc + asc | both broken (desc 2026-11-11, asc 2026-09-28) | OK |
| QQQ | asc | broken 2026-10-16 | OK |
| CRWV | desc + asc | both broken (desc 2026-11-11, asc 2026-10-08) | OK — slope rounding note (desc) |
| NBIS | desc + asc | desc active, asc broken 2026-10-08 | OK |
| APLD | desc | active | OK |
| CIFR | desc | active | OK — slope rounding note |
| WULF | desc | broken 2026-11-09 | OK |
| CORZ | desc | broken 2026-11-11 | OK |
| NVDA | asc | broken 2026-10-15 | OK |
| MSFT | asc | active | OK |
| MU | desc | active | OK |
| WDC | desc | active | OK |
| STX | desc | active | OK |
| SNDK | asc | broken 2026-10-05 | OK |
| AMD | asc | broken 2026-10-30 | OK |
| AVGO | desc | active | OK |
| PLTR | asc | broken 2026-10-30 | OK |
| AAPL | none | — | OK (no qualifying swing pair) |
| ETN | desc | active | OK |
| CRDO | desc | active | OK |
| COHR | desc | broken 2026-11-09 | OK |
| ANET | desc + asc | both broken (desc 2026-11-09, asc 2026-10-14) | OK |
| CLS | none | — | OK (no qualifying swing pair) |

## Discrepancy detail

**No substantive discrepancies.** Every anchor, status, break date and
touches count in the file reproduces exactly from the raw bars under the
system's own rules. The only items of any kind:

1. **Slope rounding (2 lines, benign).** CRWV descending: stored slope
   −0.7638 vs −0.7637 recomputed from the stored anchors; CIFR descending:
   stored −0.1095 vs −0.1094. Cause: anchors are stored rounded to 2
   decimals, while the generator computes the slope from unrounded prices —
   the stored slope is the more accurate of the two. Worst-case effect on a
   drawn line value is ~$0.01. Not an error.
2. **Three lines broke on the audit day itself (2026-11-11) and are
   correctly recorded:** IREN descending (close $20.84 vs line $20.68),
   CRWV descending (close $60.77 vs line $54.46), CORZ descending (close
   $14.57 vs line $13.38) — all stored broken with break_date 2026-11-11,
   all confirmed.

## Bottom line

The drawn trendlines are reliable: wherever a line exists, its anchors are
real swing highs/lows to the cent, its slope and status are correct, and its
break dates are the first violating closes. What Ani observed — lines that
look wrong or are missing — is explained by coverage and status, not bad
math: only 23 of ~54 names are ever computed, 15 of the 25 lines are already
broken (and therefore not drawn), and 2 covered names have no line at all.
If test #56 leans on trendlines beyond those 23 names, the generator's
ticker list — not the lines — is what has to change first.
