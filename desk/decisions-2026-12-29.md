# Decisions — Dec 29, 2026 (Ani delegated best-call decisions)

Recorded on branch `claude/guard-breakout-decisions`. No positions
or balances in this file.

## 1. Confirmed-close trim: information-only

Already implemented in `08c87a70` (Test #142: confirmed-close trim
OFF by default, loses to holding). A confirmed close beyond prior
support is recorded as information only
(`broken_prior_support_info` in `desk/risk_transfer.py`, decision
strip wording in `dashboard/shared/compose/decision.ts`); it never
instructs a trim. Re-enable only on a pre-registered test that
beats holding. No code change in this branch for this item.

## 2. Chip-law catalyst guard kept through Mon Jan 4, 2027

- One guard-events file:
  `dashboard/shared/compose/guard-events.json`, fields
  `date / label / scope / approved_by / date_approved` (optional
  `end_date`). Sole current event: chip law, 2027-01-01,
  scope `all`, approved by Ani, approved 2026-12-29. Add future
  guard events there only.
- All three readers read that file and arm on the same window:
  `dashboard/shared/compose/guard.ts` (bundled JSON import;
  `MAJOR_EVENT_SEEDS` guard rows now come from the file, FOMC
  context rows unchanged), `desk/catalyst_call_guard.py`, and
  `desk/risk_transfer.py` (the Python pair via the shared
  `desk/guard_events.py`).
- Armed window counts NYSE sessions, not weekdays: 5th session
  strictly before the event through 1st session strictly after it.
  For Jan 1, 2027 that is Thu Dec 24, 2026 through Mon Jan 4, 2027
  (Dec 25 and Jan 1 are holidays; Dec 24 is an early-close
  session). The previous weekday count in `time.ts` armed Dec 25;
  session counting arms Dec 24 and matches the spec. Holiday
  tables (2026–2027) are mirrored in `time.ts`,
  `desk/guard_events.py`, and `scripts/shadow_intraday_scenarios.py`
  — extend all three before 2028.
- While armed, `risk_transfer.py` prints "guard on, no new buys",
  names no destination (selection list emptied, verbose candidate
  table suppressed, alert label names no destination — not even
  CASH), and writes the guard state into the state file. Trims are
  unaffected: a triggered trim still fires as a trim-to-cash arm
  with proceeds uninvested until the guard clears. A missing or
  unreadable guard-events file fails closed (armed, reason
  printed) rather than silently naming destinations.
- When the list runs out, surfaces say "no guard event on file
  after 2027-01-01": risk-transfer evaluation line, catalyst-guard
  CLI output (`guard` field + stderr line), and the exported
  `guardNotice()` in `guard.ts`. The dashboard UI does not render
  the notice yet (that needs a payload-schema/UI change; not in
  this branch).
- Deployment note: when the desk Python modules run from a copied
  `files/` directory outside the repo, `guard_events.py` must be
  copied alongside `risk_transfer.py` / `catalyst_call_guard.py`;
  the events JSON is then found at the repo path
  (`~/workspace/stock-system/dashboard/shared/compose/guard-events.json`)
  or as a `guard-events.json` beside `guard_events.py`.

## 3. Breakout destinations OFF until a registered backtest passes

- `BREAKOUT_DESTINATIONS_ENABLED = False` in
  `desk/risk_transfer.py`. A destination whose only location
  qualification is a breakout close is ineligible; at-support
  destinations (inside support or within 0.5 ATR above its top)
  remain eligible, including a name that is both at support and
  breaking out. Re-enable only on a registered backtest pass.
- Shared compose has no destination-eligibility mirror to gate:
  `rotation.ts` only parses armed transfers, and buy candidates
  already block on the catalyst guard. No compose change for this
  item beyond the guard work above.

## Tests

- `desk/guard_events_test.py` — single-file event, NYSE-session
  window Dec 24, 2026–Jan 4, 2027, both Python readers agree on
  armed dates Dec 20, 2026–Jan 8, 2027, guard texts, fail-closed.
- `dashboard/shared/compose/compose.test.ts` — identical armed
  window pinned on the TS side, guard-events file contents,
  run-out notice.
- `desk/risk_transfer_test.py` — breakout default OFF (and flag is
  the gate), at-support eligible, guard-armed names no destination.
- `desk/catalyst_call_guard_test.py` — guard event merged, near
  for the whole armed window, status/notice texts.

## 4. Destinations Hold until Test #143 passes; no-value-data cap at B (evening, Ani delegated)

- Test #144: at-support −0.15pp, breakout −0.61pp vs holding — both FAIL. Breakout off permanently pending new evidence; no destination named at all until Test #143 passes. Engine note and alert say Hold when guard armed or no destination (never TRIM/proceeds-uninvested/Risk-transfer-armed without a destination).
- Bad guard-events file (mistyped scope, missing label, bad date) fails closed guard ON in all readers (guard.ts, guard_events.py, catalyst_call_guard.py).
- No-value-data names cannot grade A/A+: cap at B in live variants (TSM case), frozen history untouched.
- Best Buys: pivot fallback removed — no descending trendline, no listing (coin-flip BUY). Desk recompose carries delta analyst state through (put-conversion line restored).
- Share-count steps: validated-issuance fix already in 89760ec5 (IREN/WULF/CORZ/CRWV full history restored); filings-based split-vs-issuance distinction registered as branch work if Claude still wants it.

## 5. Best Buys BUY off; guard seed gap; grade formula frozen (evening)

- `BEST_BUYS_ENABLED=False` (compose `buy-candidates.ts`, engine
  `desk/risk_transfer.py`, live buy-line alerts
  `scripts/buy_line_alerts.py` silent; self-test/replay stay).
  Rationale: Test #143 FAIL (A/A+ vs B/C -0.05pp outside memory,
  split-corrected); Tests #54/#128 A/A+ breakout win 32% vs B/C
  52%. Best Buys rows stay as information — grade and
  closed-above line unchanged — pill reads "WAIT · Not proven",
  never BUY. Re-enable only on a pre-registered pass.
- Guard seed gap fixed: live-page `ensureSeeds` deduped major
  events by date alone, so a new guard event sharing a date with
  an existing row was skipped, pre-2027 seeds never landed, and
  endDate was dropped. Now `missingMajorEventSeeds` keys
  date+label+scope and preserves endDate/scope.
- Grade formula FROZEN as of Dec 29, 2026: no weight, threshold,
  veto, analyst-set, or cap change without a pre-registered test
  and Ani approval. Repairs (data accuracy, e.g. split caps) are
  not formula changes but must be recorded with changed letters.
- Daily A+ letter logging checked Dec 29, 2026:
  `daily_grades_history.jsonl` (goal h3-paper-trading) has full
  65-name rows Dec 24, 28, 29 with A+ letters present
  (CLS/CRWV/DRAM/MU/NVDA/SNDK each day); Dec 23 row is a 1-row
  stub — known gap, not backfilled.

## 6. Main-cell partial trim alert to INFO-ONLY (evening, lead decision)

- Clock-fixed Test #136 rerun: pooled +5 trim+rebuy -0.159pp
  (was +0.015pp), BULL regime -0.458pp (n250). Edge gone.
- `MAIN_CELL_TRIM_ENABLED=False` in
  `scripts/main_cell_trim_alerts.py`: detection, dedupe and
  forward logging continue for retest; alert reads "Stretch
  info ... Lean: hold, no trim", kind `main_cell_info`,
  `trim_pct=None`. Dashboard/desk carry no main-cell surface;
  parity-check pins switch + wording. Re-enable only on a
  pre-registered retest beating holding after costs.
- UTC-5 clock also fixed in test-137/run.py and test-138/run.py
  (ZoneInfo America/New_York); results not rerun — daily-bar
  date keys, EDT timestamps could shift a date boundary.

## 7. Legacy IREN VWAP fade TAKE PROFIT to INFO-ONLY (lead decision)

- Same rationale as §6: clock-fixed Test #136 rerun pooled +5
  trim+rebuy -0.159pp, BULL -0.458pp — stretch-trim edge gone.
  The legacy +3% VWAP-extension hook (Dec 6 adoption) carried the
  same trim-into-strength instruction on weaker evidence.
- `VWAP_TAKE_PROFIT_ENABLED=False` in
  `dashboard/shared/compose/queue.ts`: queue row reads WATCH
  "info only, no trim"; status pill already read "Stretched
  above average price". Hook scripts (live `-2` incl. Dec 28
  trend-change branch, unchanged) + hook definition prompt:
  "Stretch info ... Lean: hold, no trim ... logging only",
  `info_only=true` in payload. Detection, dedupe, downside
  stretch/reclaim, forward logging unchanged.
- Parity-check pins switch + wording + hook definition.
  Re-enable only on a pre-registered retest beating holding
  after costs.
