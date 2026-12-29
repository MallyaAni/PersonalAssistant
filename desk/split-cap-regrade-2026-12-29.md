# Split-adjusted market cap in grading — regrade record 2026-12-29 (v1)

Claude spec 2.1 repair, branch `claude/split-cap-grading` off main `08c87a70`.
Accuracy repair, not a returns claim. This file is a versioned record;
pinned/frozen grade history was not overwritten or restated.

## What was wrong

- Live grading (`desk/h3_paper_update.py:build_panels`) computed
  `CAP = SH_OUT * CLOSE` from raw as-filed SEC share counts and
  split-adjusted Yahoo closes. Every filing before a split understated
  cap by the split factor. SanDisk: 142.3M shares (cover, as of
  2026-10-26) x $86.52 post-8:1 close = $12.3B vs ~$98.5B real; its
  value score was +3.00 (cheapest-looking name on the board) instead
  of +0.95. Commit `42b80eee` had fixed only dashboard `valuation.ts`.
- `build_shares` selected shares with `pts.sort()` on (filed, value),
  i.e. the LARGEST count in a filing — usually the older comparative
  period (SNDK 146M @2026-07-03 over 144M @2026-10-02; NVDA 24.477B
  over 24.304B; NFLX 4.222B over 4.106B; AAPL 14.773B over 14.532B).
- The balance-sheet share tag stops years ago for some names
  (WMT 2012, EOG 2013, LIN 2022) while the dei cover count is current
  quarterly: WMT cap computed $438B vs $986.7B quoted, EOG $40.9B vs
  $78.0B. The dei cover count was not read at all.
- The technical CLOSE panel is spliced across cache vintages (SNDK
  closes through 2026-11-06 are pre-split scale, forward cache after
  is post-split), so cap cannot use that panel across a split. Cap
  now uses closes+splits from one Yahoo chart response
  (`events=split`), cached together in `data/cap_prices/` under the
  h3-paper-trading dir; adjusted shares and those closes share one
  scale, so their product is the true cap at each session.

## Fix

- New `desk/share_basis.py`: `point_in_time_shares` with per-filing
  cascade dei cover -> CommonStockSharesOutstanding -> weighted-average
  basic, chained across eras; latest period within a filing (weighted:
  latest end, then shortest duration), never max value.
- Basis date = filing date, or as-of date for cover counts; multiply
  by every split with ex-date strictly after basis. Post-split filings
  (retroactively restated comparatives/weighted counts) and cover
  counts as of the ex-date are not multiplied — no double-count
  (NVDA 2.494B pre-split and 24.94B post-split both adjust to 24.94B).
- Stop rule: any remaining step >=1.8x (or <=1/1.8x) between filings
  after split adjustment, with the later filing inside the panel
  window, makes the name value no-data (score NaN, stance 0, excluded
  from peer medians). Never guess-repaired.
- `build_panels` live basis wires this in; `value_basis="frozen_legacy"`
  keeps the exact legacy series/CAP so the frozen-history revision
  count still compares against the adopted basis. Frozen history
  itself is untouched.
- `grade_reasons._value_multiples` uses the same share info + cap
  close, so reason text cannot contradict the grade.
- Dashboard `valuation.ts`: same date-boundary rule (cover count on
  the ex-date no longer double-counts) and weighted-count basis is
  the filing date, not period end.
- TSM stays value no-data: EDGAR counts are ordinary shares, price is
  the ADS (5:1); the ratio is in neither source, so no hand-typed
  factor. QQQ/SCHD/XLE/DRAM have no share facts (funds).

## Regrade method

Same data caches, same latest close 2026-12-29, same tone layer:
`build_panels` + `completed_from_panels` C5-V3 before (main code,
matches grades.json panel grades) vs after (this branch).
stance_check and CTRL match pass both runs. Panel universe only
(58 names); look-through fund grades (DRAM/SMH/ETFs) recompute in
the snapshot builder at sync time and are not listed here.

## Grade changes (every change, SNDK first)

SNDK: grade unchanged A+ -> A+, conviction 3.876 -> 3.814, value
stance +1 -> +1, value score +3.002 -> +0.950, cap $12.6B (old
basis) -> $98.5B. It was the most overstated cheapness on the board;
it remains genuinely cheap vs memory peers (P/E ~5.1x vs peer
median ~13.1x), so the letter does not move.

| ticker | grade | conviction | value stance | value score | cap $B (new) |
|---|---|---|---|---|---|
| CRWV | A+ -> A | 3.876 -> 1.536 | +1 -> +0 | 1.061 -> no data | no data |
| AVGO | C -> A | -0.393 -> -0.209 | -1 -> +0 | -0.291 -> -0.298 | 1903.9 |
| WMT | B -> C | 1.600 -> -1.739 | +1 -> -1 | 0.528 -> -0.284 | 986.7 |
| NFLX | C -> B | 0.382 -> 0.449 | +0 -> +1 | 0.288 -> 0.316 | 258.8 |

Why each moved:
- CRWV A+ -> A: stop rule. Weighted count stepped 1.98x between
  filings 2025-05-15 (245.6M) and 2025-08-13 (486.6M, post-IPO
  issuance). Value +1 -> no data; soft veto/votes drop it to A.
- AVGO C -> A: value stance -1 -> 0. Current multiple barely moves;
  the stance is a cross-sectional rank with 3-session persistence,
  and repairing every name's cap history (AVGO's own pre-Jul-2024
  caps were 10x understated) changes the rank path that persistence
  carries into today.
- WMT B -> C: cap $438B -> $986.7B (cover count replaces the 2012
  balance-sheet tag); P/E ~47x vs retail peer median ~35.6x; value
  stance +1 -> -1.
- NFLX C -> B: latest-period selection (4.106B, not 4.222B) plus
  split-adjusted history; value stance 0 -> +1.

Value stance changes with no grade change: WULF C, value -1 -> no
data (50.82x de-SPAC step, filings 2021-11-15 -> 2022-03-31).
IREN (1.90x, 2024-11-26) and CORZ (0.46x, 2024-03-13, bankruptcy
emergence) also become value no-data; both already had value
stance 0, grades B/B unchanged, convictions move with the rank
reshuffle. Every other name keeps its grade and value stance;
convictions shift slightly board-wide because value scores are
ranked cross-sectionally.

Stop-rule no-data names: IREN, WULF, CORZ, CRWV. These steps look
like real corporate events (issuance / de-SPAC / bankruptcy / IPO),
not unit errors — the rule as specified still abstains rather than
guess-repair, and their latest caps do validate (below). Whether
to soften the rule for confirmed corporate events is a decision
for Ani/Claude before merge; this branch implements it as written.

## Cap validation vs Yahoo quoted cap (2026-12-29 close)

Latest adjusted shares x cap close vs Yahoo quoted market cap
(yfinance fast_info). Network was available. All 53 names with
share facts are within 15% except the TSM ADR exception (5.00x,
by construction, value no-data). Most ratios are 1.000 because
Yahoo's quoted shares are the same dei cover count — consistency,
not independent confirmation. Non-trivial ratios: NBIS 0.864
(latest filing 2026-04-30, issuance since), IREN 0.939 (weighted
count, issuance since), LLY 1.056 (dei cover 940.7M vs Yahoo
890.7M shares), AMD 0.991, META 0.998, NEE 0.994, CVX 1.007,
CRWV 0.993. Foreign 1:1 listings ASML/ARM validate at 1.000;
dual-class GOOGL/META/PLTR validate (total-company counts).
ETFs QQQ/SCHD/XLE/DRAM: no quoted cap, no share facts, value
no-data as before.

| ticker | our cap $B | Yahoo cap $B | ratio | latest filing | source |
|---|---|---|---|---|---|
| IREN | 5.6 | 6.0 | 0.939 | 2026-11-05 | weighted |
| WULF | 5.3 | 5.3 | 1.000 | 2026-11-06 | cover |
| CIFR | 3.1 | 3.1 | 1.000 | 2026-11-02 | cover |
| CORZ | 3.7 | 3.7 | 1.000 | 2026-11-05 | cover |
| APLD | 3.5 | 3.5 | 1.000 | 2026-10-07 | cover |
| NBIS | 23.1 | 26.7 | 0.864 | 2026-04-30 | instant |
| CRWV | 31.6 | 31.8 | 0.993 | 2026-11-12 | weighted |
| MSFT | 3429.7 | 3429.7 | 1.000 | 2026-10-28 | cover |
| AAPL | 4990.4 | 4990.4 | 1.000 | 2026-11-03 | cover |
| ANET | 294.0 | 294.0 | 1.000 | 2026-11-04 | cover |
| SNPS | 79.9 | 79.9 | 1.000 | 2026-12-17 | cover |
| CDNS | 76.6 | 76.6 | 1.000 | 2026-10-28 | cover |
| GOOGL | 3510.6 | 3510.6 | 1.000 | 2026-10-29 | instant |
| META | 1842.7 | 1845.8 | 0.998 | 2026-10-22 | weighted |
| TSM | 8884.2 | 1776.8 | 5.000 | 2026-04-16 | cover |
| ETN | 129.4 | 129.4 | 1.000 | 2026-11-03 | cover |
| COHR | 48.9 | 48.9 | 1.000 | 2026-11-04 | cover |
| AMD | 782.2 | 789.4 | 0.991 | 2026-11-04 | cover |
| AVGO | 1903.9 | 1903.9 | 1.000 | 2026-12-16 | cover |
| NVDA | 3362.6 | 3362.6 | 1.000 | 2026-12-09 | cover |
| MU | 805.4 | 805.4 | 1.000 | 2026-12-18 | cover |
| STX | 138.4 | 138.4 | 1.000 | 2026-10-29 | cover |
| WDC | 131.3 | 131.3 | 1.000 | 2026-10-23 | cover |
| SNDK | 98.5 | 98.5 | 1.000 | 2026-10-30 | cover |
| LRCX | 226.4 | 226.4 | 1.000 | 2026-10-22 | cover |
| ASML | 530.1 | 530.1 | 1.000 | 2026-02-25 | cover |
| PLTR | 502.4 | 502.5 | 1.000 | 2026-11-03 | instant |
| ORCL | 361.9 | 361.9 | 1.000 | 2026-12-15 | cover |
| AMAT | 234.6 | 234.6 | 1.000 | 2026-12-11 | cover |
| KLAC | 181.7 | 181.7 | 1.000 | 2026-10-29 | cover |
| CRDO | 16.9 | 16.9 | 1.000 | 2026-12-02 | cover |
| CLS | 28.8 | 28.8 | 1.000 | 2026-10-26 | cover |
| KO | 407.4 | 407.4 | 1.000 | 2026-10-28 | cover |
| PG | 406.3 | 406.3 | 1.000 | 2026-10-22 | cover |
| JNJ | 625.4 | 625.4 | 1.000 | 2026-10-21 | cover |
| NEE | 175.5 | 176.5 | 0.994 | 2026-04-23 | cover |
| HD | 329.7 | 329.7 | 1.000 | 2026-11-20 | cover |
| WMT | 986.7 | 986.7 | 1.000 | 2026-11-30 | cover |
| GE | 366.3 | 366.3 | 1.000 | 2026-10-20 | cover |
| COST | 469.0 | 469.0 | 1.000 | 2026-12-16 | cover |
| LIN | 235.0 | 235.0 | 1.000 | 2026-10-29 | cover |
| LLY | 1270.4 | 1202.9 | 1.056 | 2026-10-29 | cover |
| JPM | 826.4 | 826.4 | 1.000 | 2026-11-03 | cover |
| UNH | 317.1 | 317.1 | 1.000 | 2026-11-03 | cover |
| SLB | 70.3 | 70.3 | 1.000 | 2026-10-28 | cover |
| COP | 165.0 | 165.0 | 1.000 | 2026-11-05 | cover |
| EOG | 78.0 | 78.0 | 1.000 | 2026-11-05 | cover |
| CVX | 422.8 | 419.8 | 1.007 | 2026-11-05 | cover |
| XOM | 664.3 | 664.3 | 1.000 | 2026-11-02 | cover |
| CAT | 267.2 | 267.2 | 1.000 | 2026-11-04 | cover |
| ARM | 192.4 | 192.4 | 1.000 | 2026-11-04 | instant |
| AMZN | 2962.7 | 2962.7 | 1.000 | 2026-10-30 | cover |
| NFLX | 258.8 | 258.8 | 1.000 | 2026-10-21 | cover |

## Gaps / sync notes

- Live copies are outside the repo: on merge, sync
  `desk/share_basis.py` -> `files/h3-paper-trading/share_basis.py`,
  `desk/h3_paper_update.py` -> `files/h3-paper-trading/`,
  `desk/grade_reasons.py` -> `files/`. First live build creates
  `files/h3-paper-trading/data/cap_prices/` (one Yahoo chart fetch
  per name, parallel; refetched when the cache does not reach the
  latest close). If Yahoo is unreachable with no cache, names go
  value no-data that run rather than falling back to raw counts;
  with a stale cache, caps stay correct through its last close and
  the latest session's multiple is NaN.
- Snapshot builder must run before build_daily_actions after sync:
  its live gate compares the panel to grades.json, which will
  legitimately differ by the 4 grade changes above until the
  snapshot rebuilds.
- Historical test scripts (grading-system-test, h3-robustness,
  sizing-rules) keep their own frozen build_shares copies; they are
  experiment records, not live grading, and were not rewritten.
- The technical CLOSE panel splice across split cache vintages
  (SNDK Nov 2026) is a separate bug, not fixed here; cap no longer
  depends on it, but technical scores around that splice still see
  the 8x cliff.
- Yahoo spin-off distributions recorded as non-integer split
  events (WDC 1.323, GE, COP) are applied to shares like splits:
  correct for cap (close was divided by the same factor), but
  adjusted counts before such events are cap-scale, not literal.
