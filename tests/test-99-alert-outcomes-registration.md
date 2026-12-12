# Test #99 — Alert outcomes: do the alerts Ani actually receives work? FORWARD, LOGGING ONLY

**STATUS: REGISTERED 2026-12-10 — pre-registration filed before any scoring.**

Registered 2026-12-10, at Ani's direction in chat. Ani asked (2026-12-10,
~10:06 ET): "are you tracking all the alerts for decisions to see if they
worked in favor? both intraday and short term like next few minutes. we can
use that as data to improve" — after a morning of level alerts on IREN
($14.04 shelf) and SNDK (in/out of the $94.35–$100.05 trim zone) and a
VWAP-extension fire. The honest answer was: no, not systematically. This
test builds the tracker. One test only, one question only (Ani's rule:
create only useful tests, one test per question).

## Question

Do the live alerts delivered to Ani work in his favour — intraday (next few
minutes) and short-term (to the close)? "Work" is judged on prices only,
never on the alert's wording.

## Scope (frozen)

Every alert **DELIVERED** to Ani, never suppressed flickers. In scope:

- IREN level alerts (zone crosses / touches)
- SNDK level / trim alerts
- VWAP TAKE PROFIT extension fires (IREN, live hook)
- VWAP DIP BUY cues (live hook, universe set)
- IREN $21 target hook (one-shot)

Out of scope: off-cycle grade regrades, steps check-ins, CPI/macro notes,
pre-market / EOD notes, breaking-news pings. A delivered alert is recorded
in `files/alert-outcomes/delivered-alerts.csv` at delivery time by the main
agent (the delivery-log contract, below); the scorer never invents a row.

## Delivery-log contract (frozen)

- The main agent appends **one row per delivered in-scope alert** to
  `files/alert-outcomes/delivered-alerts.csv`, at the moment of delivery:
  `row_id,date,time_et,ticker,alert_type,price,level_ref,action,trigger_level,trigger_side,crossed_side,zone_top,void,source,notes`.
- `row_id` = `YYYY-MM-DD_HHMM_TICKER_TYPE` (unique). `alert_type` is one of
  `level_cross`, `level_touch`, `trim_into_strength`, `vwap_extension`,
  `dip_buy`, `target_21`, `hold_wait`.
- `void` is empty/false unless a row is later voided (a voided row is never
  scored; voiding is done by setting the flag, never by deleting the row).
- Rows are append-only and are never edited after scoring. A wrong row is
  voided and re-appended as a corrected row.
- **Forward-only guard:** the log refuses rows dated before 2026-12-10.
  Dec 10, 2026 is the first forward date; its rows are seeded from the
  main-chat record (see Seed, below).

## Scoring rules (frozen — prices only, never wording)

Horizons: **+5 min, +15 min, +30 min, and the regular 16:00 close.**
Intraday horizon price = close of the 1-minute bar starting at
alert_time + horizon (Yahoo 1m, test #81's `fetch_1m`/`split_sessions`
machinery, imported not re-implemented); if that bar is missing, the last
bar at or before that time. Pre-market alerts score on pre-market bars
(`includePrePost=true`) at the same offsets. Close = the zones file's
`last_close` for the ticker, used **only when `as_of` == the alert date**;
otherwise the close fields stay empty until a later run fills them. The
scorer is idempotent: it fills missing fields on re-runs and never rewrites
a scored field.

Families (the alert's type decides its family; the family decides "worked"):

- **Trim** (`trim_into_strength`, `vwap_extension`): worked iff the horizon
  price is **below** the alert price (trimming captured a better exit).
  Report median move and hit rate at each horizon. Also record
  `zone_rejected` (trim alerts with a `zone_top` only): True iff the
  session close is below the zone top — the zone held, price did not break
  out above it.
- **Cross** (`level_cross`): worked iff the price is on the crossed side
  of the referenced level at the horizon and at the close (`crossed_side`
  = above/below the level in `level_ref`).
- **Hold** (`level_touch`, `hold_wait`): worked iff no decision trigger
  fired — the horizon/close price has **not** crossed `trigger_level` on
  `trigger_side` (below = worked while price stays >= level; above =
  worked while price stays <= level).
- **Dip buy** (`dip_buy`): worked iff the horizon price is **above** the
  alert price (the reclaim held and the entry is green). Median move
  reported alongside.
- **Target** (`target_21`): worked iff the regular close is **>= $21.00**
  (the target held into the close, not just touched intraday). Intraday
  horizons are reported as moves only; `worked_*` for +5/+15/+30 is the
  price still >= $21.00 at that horizon.

## Bars (frozen)

**Read floors — no verdict before BOTH are met:** >= **30 scored alerts**
AND >= **20 sessions** with at least one scored alert. No interim verdict
language before the floors are met. Per-family bars need their own >= 20
scored alerts in that family before any family-level claim.

- **Trim family PASSES (useful)** iff BOTH hold at +30 min: median move
  <= **−0.5%** AND hit rate (worked) >= **60%**. Close-horizon numbers
  reported alongside; the bar is on +30 min.
- **Cross family PASSES (useful)** iff persistence rate >= **60%** at +30
  min AND >= **60%** at the close.
- **Hold family PASSES (useful)** iff no-trigger rate >= **80%** at the
  close.
- **Dip-buy family PASSES (useful)** iff median +30 min move >= **+0.5%**
  AND hit rate >= **60%** at +30 min.
- **Target family:** no pass bar (one-shot hook, n will stay tiny) —
  reported descriptively only, never judged.

**Verdict mapping:** a family PASS earns only a proposal to Ani (keep the
alert family as-is, or adjust its threshold/wording); a family FAIL is
reported as "this formulation failed" with the numbers, and the proposal is
to change or drop that alert family. Floors unmet → INCONCLUSIVE, still
logging. A PASS never changes a live alert by itself — adoption needs his
decision AND a follow-up registration.

## Prior (pre-registered)

NEUTRAL. No systematic evidence either way — that is the gap this test
closes. The Dec 10 morning is suggestive in both directions (SNDK entered
the trim zone, slipped out, re-entered within ~15 minutes; IREN flickered
around $14.04 and $14.24 all morning), but a morning of flickers is not a
sample.

## Seed — Dec 10, 2026 (the first forward date, from the main-chat record)

Six alerts were delivered this morning; all six are seeded, completely, not
selectively. Times are the chat-record times (the VWAP fire is exact from
the hook state file; the SNDK $94.76 time is ±2 min — the hook message
carried no timestamp).

| time ET | ticker | type | price | level / framing |
|---|---|---|---|---|
| 04:02 | IREN | level_touch | $13.80 | inside $13.08–$14.04 support; Hold/Watch; trigger close below $13.08 |
| 09:32 | IREN | level_cross | $14.12 | crossed back above $14.04 (top of $13.08–$14.04); Hold; next $14.24; trim trigger close below $13.08 |
| 09:37 | SNDK | trim_into_strength | $94.76 | into $94.35–$100.05 trim zone, above prior-day high $94.41; Trim 15% (90 sh) |
| 09:46 | IREN | vwap_extension | $14.38 | +3.05% above regular-session VWAP $13.95; trim into strength / rotate |
| 09:48 | SNDK | hold_wait | $93.70 | slipped back below $94.35, out of the trim zone; no trim; Hold / wait for close; plan changes only on a close below $83.64 |
| 09:52 | SNDK | trim_into_strength | $94.57 | back into $94.35–$100.05, above prior-day high $94.41; Trim 15% (90 sh) |

Deliberately NOT seeded (suppressed, never delivered — the delivered-only
rule): the VWAP re-fires 09:55 ($14.46, +3.2%) and 09:56 ($14.50, +3.4%)
— the hook sent them, the main agent suppressed them as duplicate-window
re-fires with no fade between; the IREN $14.04/$14.24 touches at ~09:32
($13.99), ~09:36 ($13.67), ~09:46 ($14.32, unverified), ~09:48 (~$14.10),
~09:50 ($14.29), ~09:52 ($14.37), ~09:53 ($14.34), ~09:55 ($14.32),
10:00 ($14.23, $14.31) and the 10:00 first-hour check ($14.30); the SNDK
$94.70 whipsaw (~09:52). Suppression is a delivery decision, not a data
gap — the exclusions are listed here so the seed is auditable.

## Controls (all must pass before any read)

(a) **VWAP fidelity (exact).** On every date with a delivered
    `vwap_extension` row, the hook's sent list
    (`~/hooks/state/iren-vwap-fade-alerts.json`, read-only) must contain
    that row's time. Hook-sent times with no delivery row are listed as
    suppressed (expected when the main agent judges a re-fire a duplicate);
    delivered rows with no hook-sent time are a data error, flagged, never
    silently reconciled.
(b) **DIP BUY fidelity (exact).** Same check against
    `hidden_files/vwap-dipbuy-alert-state.json` (`sent` map) for delivered
    `dip_buy` rows.
(c) **Level-alert fidelity (best-effort).** The level hooks keep side flags,
    not sent lists, so no exact check exists. The scorer checks that the
    referenced level's flag in `~/hooks/state/iren-level-alerts.json` /
    `sndk-level-alerts.json` is consistent with the alert on that date and
    reports the result; a missing flag is reported as "no flag for level",
    not as a failure.
(d) **Forward-only guard.** The scorer refuses rows dated before
    2026-12-10. Dec 10 is the first forward date; nothing earlier is ever
    scored.
(e) **Close provenance.** Close fields come only from
    `files/zones_trendlines.json` `last_close` with `as_of` == the alert
    date (the standing CLOSE RULE). A stale or missing zones close leaves
    the close fields empty for a later run — never a substitute source.

## Logging

- Delivery log: `files/alert-outcomes/delivered-alerts.csv` (append-only,
  one row per delivered alert; seeded with the six Dec 10 rows above).
- Scorer: `files/alert-outcomes/alert99_score_session.py` (imports test
  #81's `fetch_1m` / `split_sessions` verbatim; stdlib + Yahoo 1m only).
  Usage: `python3 files/alert-outcomes/alert99_score_session.py --score-all`
  (fills every row with missing scored fields), `--date YYYY-MM-DD`,
  `--dry-run` (compute, print, write nothing).
- Scores: `files/alert-outcomes/alert99_scores.csv` (one row per delivered
  alert: horizon prices, % moves, worked flags per horizon, zone_rejected,
  scored timestamp — append-only by row, fields filled in place only when
  previously empty).
- Status + bar progress: `files/alert-outcomes/alert99_state.md`
  (regenerated by the scorer each run from the full logs; per-family n,
  hit rates and median moves at every horizon, fidelity tally, read-floor
  progress; bars judged only when the floors are met).
- Cron wiring: the scorer joins the daily-system-improvement job's LOGGING
  DUTIES alongside #87/#90/#98 (`python3
  files/alert-outcomes/alert99_score_session.py --score-all`, from the goal
  workspace); the nightly run reports the running scored-alert count and
  session count in its log entry. The delivery-log contract is the main
  agent's standing duty — if a night's run finds a hook-sent alert with no
  delivery row, it flags it in the log entry.

## Scope

LOGGING ONLY — no alerts, no live effect on any rule, level, grade, or
note. No live alert threshold, wording, or delivery decision changes. Any
change to a live alert family needs a PASS verdict AND Ani's adoption
decision AND a follow-up registration.

## Data caveats

Yahoo 1-minute bars reach back ~30 days only and are vintage-unstable at
the margin (#78/#81 findings); horizon prices are read once from the bars
as served and never rewritten. Pre-market horizon bars are thin prints — a
pre-market alert's +5/+15/+30 reads are pre-market prices, recorded as
such. The delivery log's timestamps for level alerts are chat-record times
(±2 min where the hook message carried no timestamp); horizon prices shift
by at most one or two bars on those rows — noted per row, not silently
smoothed. The close is the zones `last_close`, so a row's close fields can
only fill once the zones file carries that date's close (normally the
evening refresh); intraday horizons fill earlier the same day.

## BUILD VERIFICATION (2026-12-10)

Scorer dry-run on the six seeded Dec 10 rows (run 2026-12-10 ~10:10 ET,
intraday horizons only; the close was not yet in the zones file at run
time, `as_of` 2026-12-09, so close fields stayed empty by rule (e)):

- 04:02 IREN level_touch $13.80: +5m −0.01%, +15m −0.22%, +30m +0.07% —
  worked T/T/T (never near the $13.08 trigger).
- 09:32 IREN level_cross $14.12: +5m −1.38% (below $14.04, not persisted),
  +15m +0.81%, +30m +0.21% (persisted) — the morning flicker, scored
  mechanically.
- 09:37 SNDK trim $94.76: +5m +1.35% (ran higher first, to $96.03), +15m
  −0.74%, +30m −3.92%.
- 09:46 IREN vwap_extension $14.38: +5m −0.21%, +15m −1.43%; +30m not yet
  matured at run time (10:16 > 10:10) — left empty, fills on a later run.
- 09:48 SNDK hold_wait $93.70: +5m +0.14%, +15m −1.17%; +30m not yet
  matured.
- 09:52 SNDK trim $94.57: +5m −0.76%, +15m −3.72%; +30m not yet matured.

All six rows scored on the first real run (10:11 ET); close fields remain
empty until the zones file carries 2026-12-10. Forward-only guard verified
(a 2026-12-09 row is refused, exit 1, nothing written). VWAP fidelity:
the 09:46 delivered row matches the hook sent list
(`sent: ["09:46", "09:55", "09:56"]`); 09:55/09:56 are listed as
suppressed, not errors. DIP BUY fidelity: no `dip_buy` rows on Dec 10;
state file `sent: {}` — consistent. Level-flag check: `sup_lo_13.08` and
`sup_hi_14.04` present in the IREN state file for the two IREN level rows.
