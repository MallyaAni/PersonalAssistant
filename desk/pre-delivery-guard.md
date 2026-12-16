# Pre-delivery guard — so the Dec 9 audit findings never reach Ani again

Created 2026-12-09. On Dec 9, 2026 a full UX + accuracy audit found
nine failure classes that had all reached Ani or the board uncaught.
This guard is the prevention layer: a script that fails loudly on
each class, wired into the delivery path so a bad note or a bad board
cannot go out silently.

## The checker

`files/pre-delivery-check.py` — stdlib only, same pattern as
`~/hooks/scripts/level-freshness-check.py` (JSON summary on stdout,
exit 1 with findings on failure, state written to
`hidden_files/pre-delivery-check-state.json`).

```
python3 files/pre-delivery-check.py [--as-of YYYY-MM-DD]
    [--note-file PATH] [--catalysts PATH] [--averages PATH]
    [--prior-closes PATH] [--scan-text PATH ...]
```

- `--note-file`: draft EOD note (or any text to be delivered).
- `--catalysts`: JSON list as displayed:
  `[{"date","kind","ticker","label","source"}]`, kind in
  fomc/cpi/jobs/ppi/earnings.
- `--averages`: JSON peer averages as displayed:
  `{"groups": {"memory": {"members": {"SNDK": 1.9, ...},
  "average": 3.76, "construction": "mean"|"median"|"weighted",
  "weights": {...}, "as_of": "2026-12-09"}}}`. When omitted, the
  checker defaults to `hidden_files/peer-groups-latest.json`,
  regenerated from the rich-flag log by
  `files/write_peer_groups_extract.py` (the EOD cron step 0g writes
  the same shape from the getdashboard payload) — but only when
  its `as_of` equals the latest close; a stale extract is reported,
  not trusted.
- `--prior-closes`: JSON `{ticker: prior-session close}`. The
  price CSVs on file are stale (last rows Nov 6), so the run must
  supply the priors it used.

## What each guard catches

| Kind | Failure class | Source of truth | Operator fix when it fails |
|---|---|---|---|
| `freshness` | Zones or grades older than the latest close | `zones_trendlines.json` `generated_at`, `grades.json` `latest_close` | Rebuild zones / re-run the grades snapshot before delivery. |
| `closes` (B2) | Quoted close ≠ zones `last_close`; quoted % doesn't recompute; quoted price and quoted % contradict each other | `zones_trendlines.json` `last_close`; `--prior-closes` | Correct the close to the zones value and the % to the recomputed value. Dec 9 case: SNDK quoted $93.54 (+4.26%); true close $93.42 — $93.54 implies +4.40%. The guard also caught a QQQ $653.84 vs $653.69 mismatch the audit missed (+0.61% math from $649.73 gives $653.69). |
| `closes` (overnight) | Overnight price + % implies a different close than zones | `hidden_files/overnight-prices.json` implied close = price/(1+pct/100) | Reconcile the two closes before quoting either. IRE is skipped: it mirrors IREN's price by design. |
| `zones` (S3) | Quoted zone range not in the current zones file (cent drift) | `zones_trendlines.json` (daily + weekly edge pairs) | Quote the range from the zones file, never from memory or an older alert. Dec 9 case: $94.34–$100.06 vs file $94.35–$100.05. |
| `catalysts` (B4) | Past event shown as upcoming; earnings date not company-verified; Yahoo-sourced date | `catalyst_calendar.json` (published macro schedules) + `files/data/earnings_verified.json`; future means date > latest close for the evening gate | Remove it, or verify against the company's own announcement and record it in `earnings_verified.json`. Yahoo-only dates never display. |
| `grade_actions` (S2) | `grade_actions_daily.json` older than the latest close | File's `generated_at` vs `grades.json` `latest_close` | Do not cite grade_actions-derived actions; use `grades.json` action fields. Fixed Dec 10, 2026: the builder gates on history per name (Option B, Ani Dec 9, 2026 — AMZN/NFLX skipped until they have a full reset cycle) instead of hard-stopping, and the fidelity gate compares on the frozen basis (see below). |
| `peer_averages` (B5) | Average without stated member set/construction, or math that doesn't reproduce | `--averages` extract (or the default `hidden_files/peer-groups-latest.json`, built from the rich-flag log by `files/write_peer_groups_extract.py`) + `valuation-forward/rich-flag-log.csv` (recorded `peer_median` must equal the median of that date+group's member rows) | Label the construction (mean/median/weighted + weights) and correct the value or the member set. Corrected arithmetic: the four memory bars 1.9/2.89/4.84/5.41 mean 3.76x — the audit's "3.51x" was wrong arithmetic; the guard verifies rather than assumes. The builders 7.7x is the full-basket mean (7 names), not the mean of the three shown bars — the extract carries the full member set. |
| `valuation_source` (S1) | EV/Forward Sales figures with no named dated source | `files/data/valuation-sources.json` (registry; recorded Dec 9, 2026: Yahoo Finance consensus NTM revenue via earningsTrend, SEC EDGAR 12-quarter history average, derived fair range via peer-median + own-history anchors; fundamentals as of Dec 9, 2026) | Record provider + as-of date + method + coverage, or drop/label the figures. No forward sales, shares, or EV exist in the workspace to check against. |
| `analyst_reasons` (B1) | Strip shows vote codes with no reasoning | `grades.json` `reasons` per ticker, or companion `grade_reasons.json` — one plain-language sentence per analyst (fund/tech/value/rot/sent), ≥20 chars, not code-only | Emit reasons from the grade builder. No +1/0/−1 codes, no "0×3". Fixed Dec 10, 2026: `files/grade_reasons.py` emits the reasons and `build_grades_snapshot.py` attaches them to every `daily_grades` entry, so they survive the 07:39/16:10 rebuilds. |
| `today_banner` (B3) | Grade change unannotated; re-baseline overwrote `prior_grade` without preserving the pre-rule grade | `hidden_files/deepmatter-tracking/snapshots.jsonl` (last two distinct dates) + `grades.json` `rule_change_crossings` | Name every change in the snapshot annotation; add a `rule_change_crossings` entry {ticker, from, to, rule, date}. Fixed Dec 10, 2026: `files/h3-paper-trading/rule_change_crossings.json` records CRWV/MU/SNDK B→A (soft veto adopted Dec 9, 2026) and `build_grades_snapshot.py` merges it into every snapshot. |
| `coherence` (S5) | Grade A/A+ with negative conviction, or grade B/C with conviction ≥ 1.5 — reads as broken | `grades.json` grade + conviction + the ticker's analyst reasons | Explain the divergence in the analyst reasons (letter comes from analyst votes, conviction from ranks). Corrected Dec 10, 2026 (with evidence, per this doc's rule): a divergence whose reasons name both the "vote" and the "rank" basis is explained and no longer flags; an unexplained divergence still flags. Current explained cases: NVDA A/−0.139, WDC B/1.732, COHR C/1.748. |
| `catalyst_framing` | Verdict on a name with a catalyst inside 7 days framed one-sided or missing event/date, upside case, downside case, flip condition, or sizing (Dec 15, 2026: SNDK no-buy priced MU Dec 17 earnings only as downside; Ani bought, SNDK opened +~10% Dec 16) | `files/catalyst_call_guard.py` scanning the note text against the displayed catalysts + `earnings_verified.json` + macro calendar, with read-through mapping (MU→SNDK/WDC/STX, CRWV→neoclouds) | Add the two-sided block before the verdict: event + date, upside case, downside case, what outcome changes the call, sizing implication. Standalone: `python3 files/catalyst_call_guard.py --text-file <draft>`; tests `files/catalyst_call_guard_test.py` (11/11 at build, Dec 16, 2026). Limit: catches omission/one-sided language vs known catalysts only; it cannot judge analysis quality or see an unrecorded catalyst. |
| `strip_labels` (S4) | Graded ticker with no securities shown on a holdings strip unlabeled | `hidden_files/current-holdings.json` ("NO SECURITIES" entries) + `hidden_files/strip-labels.json` | Label it benchmark/risk-off in `strip-labels.json`. QQQ is labeled; a new non-held graded ticker fails until labeled. IRE must never be graded — it is a tag on IREN. |

## Gate semantics

- **Exit 0** = pass. **Exit 1** = one or more findings. Every
  finding carries a `fix` field saying the minimal repair.
- A failure **blocks the delivery**: fix the underlying data, or
  remove the offending content from the note/board, then re-run
  until it passes. Never send a note or present a board that fails
  the gate.
- **Never edit the checker's rules to silence a finding.** If a
  finding is wrong, the fix is to correct the checker with evidence
  (as the B5 arithmetic correction was: the audit said 3.51x, the
  checker proved 3.76x; and the Dec 10, 2026 coherence correction:
  a divergence the reasons already explain is not a finding — the
  check still fires on any unexplained divergence, verified by the
  regression test's direct-function assertions) — not to delete the
  check.
- If a finding is blocked on a decision Ani has not made yet,
  remove the content that depends on the stale file from the note
  and say so in one line. The stale file itself is never quoted.
  (The AMZN/NFLX history decision that blocked `grade_actions`
  was made Dec 9, 2026 — Option B, start fresh — and the builder
  was fixed Dec 10, 2026, so this no longer applies to it.)

## Fidelity gate, frozen basis (Dec 10, 2026)

`build_daily_actions.py` verifies the live panel computation
against the adopted history on the FROZEN basis, not the live
basis. The adopted history
(`grades_completed_history_deepseek.json`, 53 resets) was built on
the 54-name universe under the hard veto. Two decided changes
since legitimately change the live grades vs that history: AMZN/
NFLX joined the live universe (Dec 4, 2026 — rank drift rewrites
~3% of historical grades) and the soft veto was adopted (Dec 9,
2026 — lone-veto caps now A instead of B). Comparing the live
panel to history would therefore fail on decided changes, not on
drift — the Dec 10 probe measured 84 mismatches on the live
basis, all explained by those two decisions. The gate instead
recomputes the frozen-universe hard-veto panel and requires an
exact match: verified Dec 10, 2026, **2,862/2,862 cells (53
resets × 54 names), zero mismatches**. Any mismatch on the frozen
basis is real computation drift and still fails the build. The
live grades (56 names, soft veto) are never compared to the
adopted history — no adopted history covers them.

Per-name history gating (Option B, Ani Dec 9, 2026 — start fresh,
no backfill): a name enters the daily actions only once it has a
full reset cycle (a recorded grade at the last two resets). Names
without reset history (AMZN, NFLX) are skipped from the actions,
markers and sleeve simulation and listed in
`gates["skipped_no_history"]` and the output doc's
`skipped_no_history` / `full_universe` fields. They keep getting
graded daily and enter once they have recorded grades at two
consecutive resets. `completed_grades.extend_completed_history`
initializes a missing name with None placeholders for prior
resets (never a backfilled grade) so the next reset appends
cleanly; the initialization is recorded in the history file's
`extensions` log.

## Wiring

- **EOD cron, step 0g**: run the check on tonight's draft note +
  catalyst list + peerGroups extract + prior closes BEFORE
  composing/sending the note. The step writes the peerGroups
  extract (from the getdashboard payload) so the check verifies
  the averages as displayed; `files/write_peer_groups_extract.py`
  regenerates the same shape from the rich-flag log for bare runs.
- **Daily improvement run, step 2B**: run the bare check every
  night as a mandatory audit step, next to the level-freshness
  guard (2A). Fix in-run where the fix is a data/registry
  correction; otherwise write it up as a proposal with the
  decision Ani needs to make.
- **Dashboard refresh crons (08:00 / 20:00 / 20:15)**: consult
  `hidden_files/pre-delivery-check-state.json` before treating a
  refresh as verified. If the latest state shows FAILED, report
  the failing kinds and do not present the board as checked.

## Regression test

`files/pre-delivery-check-test.py` — run it any time the checker
changes: `python3 files/pre-delivery-check-test.py`. It builds the
Dec 9 as-delivered fixtures (note quoting SNDK $93.54, the Dec 9
catalyst list, the Dec 9 peer averages) and asserts each failure
class flags, plus a clean control that must produce no
closes/catalysts/zones/peer_averages findings.

Result at build time (2026-12-09): **24/24 assertions pass.**
The Dec 9 fixtures flag: SNDK $93.54 close mismatch, SNDK
price/% pair contradiction, QQQ $653.84 mismatch, SNDK zone cent
drift, stale grade_actions (5 days), past FOMC 2026-12-09,
unverified COST/MU/IREN/SNDK earnings dates, peer-average
construction missing + math mismatch, valuation source
unverifiable, analyst reasons missing (56 tickers), Today-banner
rule-change annotation missing (CRWV/MU/SNDK), NVDA coherence.
The clean control is clean on all note/catalyst/zone/average
classes.

Result after the Dec 10, 2026 fixes: **25/25 assertions pass.**
The fixture-driven assertions (R1/R3/R4/B5, closes/zones/
catalysts) still flag exactly as before. The live-data
assertions now assert the fixed state: grade_actions fresh (not
flagged), valuation source recorded, analyst reasons emitted,
rule-change crossings recorded, NVDA coherence explained. The
coherence check is verified both ways by direct-function
assertions (unexplained divergence still flags; explained does
not). The clean control is clean on note/catalyst/zone/average
classes; its only remaining finding is the known live overnight
SNDK item (see below).

## Current open findings (bare run, Dec 10, 2026, 00:15 ET)

The original 10 findings from Dec 9, 2026, 23:51 ET are ALL
CLEARED: grade_actions rebuilt and fresh; peer_averages verified
from the default extract (memory 3.76×, builders 7.70× — full
member sets, mean construction); valuation_source registry
recorded; coherence explained for NVDA/WDC/COHR; analyst_reasons
emitted for all 56 tickers; today_banner crossings recorded for
CRWV/MU/SNDK.

**1 finding remains, new since the 23:51 run** — `closes`,
overnight SNDK: TradingView BOATS $91.11 at −2.55% (read
2026-12-10 00:03 ET) implies close $93.49, but zones
`last_close` is $93.42 (+$0.07 over the $0.05 tolerance). Every
other overnight ticker agrees within $0.02. This is a
cross-source disagreement (TradingView's own price/pct pair
implies a $93.49 prior close; the Yahoo-based zones close
$93.42 is triple-confirmed by the zones build, the +4.26% math
from $89.60, and the earlier overnight print), not a zones
error. Fix by reconciling TradingView's implied close (live
browser read of the BOATS line) or deciding which source is
authoritative for the overnight pct — not by widening the
tolerance or editing the check.
The state file records every run:
`hidden_files/pre-delivery-check-state.json`.
