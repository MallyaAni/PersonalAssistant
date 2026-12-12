# Test #101 adoption record — live grade, 2026-12-10

**Direction:** Ani, Dec 10, 2026, ~12:32 ET, in chat: "Adopt the repaired grade live"
(after "huh? we need the live system to be accurate"). He overruled the
#101 DO NOT ADOPT verdict. The pre-registered bar was the safeguard against
adopting noise on my own initiative, not his law — the override is stated
plainly here and in the register.

**Scope — GRADE ONLY.** Technical analyst removed from the live C5-V3 grade
(stance neutralised, conviction zeroed, weight 0.0); soft veto over
fundamental / sentiment / value; every other weight/threshold identical.
The portfolio-selection layer (top-10 by candidate conviction, Builders
excluded) is NOT adopted — it stays on the forward paper track only, as
the NEW arm of the live monitor. #72, rotation, trim rules untouched.

## What changed (code)

- `files/completed_grades.py` — C5-V3 computes with technical neutralised;
  C5-EQ (diagnostic) and CTRL (control) untouched; module docstring records
  the adoption. Verified byte-identical to #101 `candidate_grades` on all
  1,239 sessions x 56 names; old-rule capture matches #101 `current_grades`
  56/56. Script: `files/test-101-adoption/verify_live_matches_candidate.py`.
- `files/h3-paper-trading/build_grades_snapshot.py` — source/engine strings,
  `_pre_veto_ord` (both_bullish path removed), stances now 4-key
  (fund/value/rot/sent), daily_grades_note updated.
- `files/grade_reasons.py` — technical reason removed (function deleted);
  reasons now {fund, value, rot, sent}.
- `files/pre-delivery-check.py` — ANALYSTS = ("fund", "value", "rot",
  "sent"); two narrow checker bug fixes, Dec 10 (see below).
- `files/build_daily_actions.py` — fidelity_basis label updated to mention
  the technical removal (descriptive only; frozen-basis fidelity check
  untouched). Rebuilt under the new rule: all 8 validation checks pass,
  fidelity 2,862/2,862 on the frozen 54-name hard-veto basis.
- `files/c5v3-paper-trading/c5v3_paper_update.py` — header notes the Dec 10
  basis change; the C5-V3 paper track follows the live engine automatically.

## Snapshot (Dec 9 close — the latest completed close)

Rebuilt via `files/test-101-adoption/rebuild_snapshot_dec9.py` (caps
`fetch_new_bars` at 2026-12-09; the plain builder would take yfinance's
Dec 10 partial bar — the same partial-bar failure that produced the
09:34 ET Dec 10 snapshot the live monitor flagged). Verified:
latest_close 2026-12-09, all 56 names 4-key stances and 4-key reasons,
no short reasons, reasons_error None, tone_stale False.
Old-rule capture: `files/test-101-adoption/old-rule-dec9.json`
(validated 32/32 against the tracker baseline before any code changed).

## Grade movers, old rule -> new rule (Dec 9 close, 15 names)

| Ticker | Old | Conv | New | Conv |
|---|---|---|---|---|
| IREN | C | -0.550 | B | 0.003 |
| SNDK | A | 2.607 | A+ | 3.838 |
| CRWV | A | 2.595 | A+ | 3.790 |
| MU | A | 2.300 | A+ | 3.408 |
| GOOGL | B | 0.101 | A | 0.860 |
| STX | B | 0.514 | A | 1.395 |
| WDC | B | 1.732 | A | 2.681 |
| CORZ | C | 0.801 | B | 1.509 |
| APLD | C | 0.144 | B | 0.764 |
| COHR | C | 1.748 | B | 2.571 |
| KO | A | 0.919 | B | 0.283 |
| GE | B | 0.620 | C | 0.160 |
| LLY | B | 1.122 | C | 0.570 |
| SCHD | B | 0.667 | C | 0.000 |
| COP | B | 0.039 | C | -0.693 |

All 56 names changed conviction (removing an analyst moves every
conviction); 15 changed letter. QQQ stays C (conviction -0.598 -> 0.000 —
its only nonzero conviction was technical). For every mover, the new-rule
Dec 8 grade equals the new-rule Dec 9 grade: no market move under the new
rule Dec 8 -> 9 — the whole change is the rule.

## Rule-change crossings + tracker re-baseline

`files/h3-paper-trading/rule_change_crossings.json` now holds 13 entries:
the 3 Dec 9 soft-veto entries (SNDK/MU/CRWV B->A) plus 10 Dec 10 entries
(APLD C->B, COHR C->B, CORZ C->B, GOOGL B->A, IREN C->B, STX B->A,
WDC B->A, CRWV B->A+, MU B->A+, SNDK B->A+). For CRWV/MU/SNDK the entry
spans two adopted rule changes (soft veto Dec 9: B->A; technical removal
Dec 10: A->A+ on the same Dec 9 close); each entry's note explains the
composition; the Dec 9 entries are left untouched as history. The grade
snapshot embeds all 13 crossings. Tracker re-baselined the same way as
Dec 9 (second snapshot for desk_as_of 2026-12-09 appended to
`hidden_files/deepmatter-tracking/snapshots.jsonl`, `latest.json` updated,
source annotation names all 10 changes). A missing-newline junction bug
in snapshots.jsonl (the append concatenated onto the Dec 9 entry) was
found by the guard crashing on a malformed line and fixed by splitting
the line; all lines now parse.

## Checker fixes (Dec 10, 2026 — bug fixes, not silencings)

Both were disclosed as fixes to checks that fail on correct data. Each
still fires on genuinely bad data — proven by
`files/test-101-adoption/checker_fix_tests.py` (6/6 pass) and by the
26-test regression suite (26/26 pass, all Dec 9 failure classes still
flag, clean control fully clean).

1. **Freshness** (`check_freshness`): compared the zones `generated_at`
   date to the latest close. The zones builder runs the morning after the
   close, so generated_at is routinely the day after the close it was
   built from — on Dec 10 the file was built 07:43 ET from Dec 9 closes
   (per-ticker as_of Dec 9 for 122/123 names; VIX alone reads Dec 10,
   last_close 21.26, an intraday index value) and the proxy flagged that
   fresh file. The proxy could not be cleared by its own prescribed fix
   (rebuilding zones today still dates the build today). Now tests the
   zones DATA date: the modal per-ticker as_of must equal the latest
   close. Still flags zones data genuinely older than the latest close.
2. **`check_today_banner` loop 3**: checked EVERY registry entry against
   the LATEST tracker diff with no date scoping — so after tonight's
   Dec 10 snapshot is appended, any crossing ticker that moves by market
   would flag, even though the registry entries are correct for the
   Dec 9 diff. Now checks only the latest entry per ticker AND only
   entries whose date equals the diff's later date. Still flags a
   same-date crossing that disagrees with the diff it belongs to.

## Verification (all run Dec 10, 2026, ~12:41–12:55 ET)

- Live grade == #101 candidate grade: byte-identical, 1,239 sessions x
  56 names; old-rule capture == #101 current_grades 56/56.
- Snapshot rebuild: latest_close 2026-12-09, 56/56 four reasons, no short
  reasons, tone_stale False, 13 crossings embedded.
- Grade-actions rebuild: 8/8 validation checks, fidelity 2,862/2,862.
- Pre-delivery guard: **0 findings, exit 0** (after the snapshot re-run
  embedded the 13 crossings and the two checker fixes).
- Regression suite `files/pre-delivery-check-test.py`: **26/26 pass**.
- Checker-fix synthetic tests: **6/6 pass**.
- Live monitor (`files/test-101-live-monitor/`, built in parallel):
  adoption fidelity NEW vs grades.json @ 2026-12-09 — **0 letter
  mismatches, max |conv| diff 0.0005, snapshot final: True,
  adoption_live=True** (its 12:39 run, before the rebuild, correctly
  showed 15 mismatches and deferred the Dec 10 session).

## Dashboard — FIXED + VERIFIED Dec 10, 2026, ~13:05 ET (strip fix task)

**Root cause (proven, overturns the latest_close hypothesis above):**
the server's 5-key `analystStancesSchema` (`server/src/actions.ts`)
rejected the new 4-key stances — run against the repo's own zod,
`gradesFileSchema.parse` throws `tech: Invalid input: expected
number, received undefined`, so `parseGradesFile` returned null and
`syncGradesSnapshot` silently kept the 09:34 snapshot. Removing
`tech` from the schema fixed the strip AND the snapshot parse; a
4-key schema still parses old 5-key snapshots (extra key stripped).

**Change (artifact edit, stock-dashboard):** Technical row removed
from the client strip array ("All four always shown"); server
`techReason` deleted, `tech` dropped from `analystStancesSchema` /
`analystReasonsSchema` and the detail composition; stale description
passages updated. `RULE_CHANGE_ANNOTATIONS` gained a second block
dated 2026-12-09, note "technical analyst removed (test #101
adopted)", with the 10 Dec 10 crossings. No grade logic, zones,
trim rules, or other content changed.

**Verified live (~13:05 ET):** `gettickerdetail` IREN — analyst
grade **B**, four reasons (fund/value/rot/sent), no tech key, desk
B. `getdashboard` serves the current snapshot — generatedAt
2026-12-10T12:46:49, latestClose 2026-12-09, engine "technical
removed 2026-12-10"; IREN B / 0.003 / 4-key stances; 0 of 56
entries carry a tech stance. `today.ruleChanges` = 13 (3 soft veto
+ 10 #101; CRWV/MU/SNDK appear twice — two rule changes, same
close). Pre-delivery guard: **0 findings, exit 0**.

**Still open:** re-check `getdashboard` after the 16:10 ET grades
run (final Dec 10 close) before the EOD note — the parse fix means
that snapshot should be accepted normally, but it has not been
observed yet.

[Original "Dashboard — PARTIALLY VERIFIED" section above is now
superseded by this fix; kept for history.]

Verified via payload after `refreshsources` (12:48, 12:55 ET) and
`refreshdashboard` (12:52 ET, updated 56):

- Desk panel / board grades: NEW — IREN B, SNDK A+, CRWV A+, MU A+,
  GOOGL/STX/WDC A; `latestChanges` all 10 movers dated 2026-12-10.
- Today banner `deskChanges`: all 10 movers, correct from/to.
- Buy candidates: SNDK/MU/META A+ (waiting, blocked by #72 regime off).
- Decision strips: IREN WAIT, SNDK WAIT, QQQ WAIT (live prices).
- **NOT verified — analyst strip + banner rule-changes still stale:**
  `getdashboard` `grades.dailyGrades` still shows the 09:34 ET Dec 10
  snapshot (generatedAt 2026-12-10T09:34:51, latestClose 2026-12-10,
  old 5-analyst rule, IREN C/-0.475 with a tech stance) and
  `gettickerdetail` IREN shows analyst grade C with FIVE reasons
  including tech ("Weekly trend down; price 14% below its 21-day
  average") while its desk field says B. `today.ruleChanges` shows only
  the 3 Dec 9 soft-veto entries, not the 10 Dec 10 entries. Three
  `refreshsources` calls and one `refreshdashboard` did not move it.
  Only one `grades.json` exists in the workspace
  (`files/h3-paper-trading/grades.json`, correct since 12:41 ET), so the
  artifact is serving a stale cached copy of the grades snapshot.
  Likely mechanism (unconfirmed — artifact code not inspected): the
  refresh accepts only a snapshot whose latest_close advances, and the
  stored snapshot claims Dec 10 (the 09:34 partial-bar artifact) while
  the file correctly claims Dec 9. Expected self-heal: the 16:10 ET
  grades run rebuilds from the final Dec 10 close (latest_close Dec 10,
  generated ~16:10) — newer than the stored snapshot on both axes —
  and the strip should then pick it up. **Must be re-verified after the
  16:10 run before the EOD note goes out; until then the board shows
  two grades for the same name (desk B, strip C).** Do not present the
  strip as the new grade until that re-check passes.

## Kill-switch (frozen, from the live monitor — not invented here)

`files/test-101-live-monitor/DEFINITION.md`. First read 30 sessions,
Mon 2027-01-25 (status only, no verdict). Revert-eligible at >= 60
sessions, Tue 2027-03-09: **REVERT RECOMMENDED iff cumulative gap
(NEW - OLD) <= -10pp OR paired daily spread Newey-West t (lag 10)
<= -2**. Full read 120 sessions, Thu 2027-06-03. A trigger is a
recommendation only — the revert itself is Ani's decision; the monitor
never changes live grade logic. Before 60 sessions there is no verdict:
a gap <= -5pp or NEW MaxDD >= 5pp worse than OLD only raises WATCH.
Power caveat (from the monitor): the revert bar is deliberately a
large-failure bar — at the backtest's observed paired spread a t of 2
needs ~11,000 sessions, so it fires only on a clear live breakdown,
not on noise.
