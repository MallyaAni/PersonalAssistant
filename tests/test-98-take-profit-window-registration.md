# Test #98 — IREN TAKE PROFIT window extension: does the afternoon carry fades the morning window misses?

**STATUS: REGISTERED 2026-12-10 — pre-registration filed before any forward logging.**

Registered 2026-12-10, at Ani's direction in chat. On the Dec 9, 2026
session Ani asked "we didn't get a vwap extension trigger today right" /
"for trim" — the morning stretch peaked at +2.72%, just under the +3.0%
line, and the afternoon was volatile around the 2:00pm FOMC decision. Ani
approved the forward test ("yep work on all these"). One test only, one
question only (Ani's rule: create only useful tests, one test per question;
no variant arms beyond the two forms of the same question named below).

## Question

The live TAKE PROFIT trigger fires when IREN trades >= +3.0% above
regular-session VWAP inside the first two hours only ([09:30, 11:30) ET).
Does extending the window past 11:30 — or an afternoon re-arm — catch real
fades without adding noise?

## The Dec 9 motivating session (excluded from the sample — fully visible at registration)

Dec 9, 2026, IREN, closed $14.29 (+7.04%), final VWAP $13.88:

- Morning: max first-2h extension **+2.72%** (stretch 09:54, #87 row). Arm A
  0 fires; the live hook sent nothing (hook state `sent: []`).
- Midday: price reclaimed VWAP 11:53, then dipped to **−2.89% below VWAP**
  in the FOMC afternoon — the fade the morning window missed. But that
  fade did NOT follow a >= +3.0% extension: it followed a +2.72% morning
  stretch.
- Late: price recovered and stretched to a **+3.38%** session max. The
  Arm-B dry-run replay fires once at **15:55 (+3.21%, $14.27)** — and that
  fire did NOT fade: never reclaimed, worst post-fire dip +2.94% (still
  above VWAP), close +0.21% above the fire price. A would-be false alarm.

Dec 9 contains both sides of the question: an afternoon fade with no >= 3%
trigger, and an afternoon >= 3% trigger with no fade. Neither side settles
it — hence the forward test, with a stated false-alarm rate, rather than an
assumption either way.

## Design (frozen)

- **Symbol: IREN only.** The live alert is IREN-only; the question is about
  its window, not the universe.
- **VWAP and extension (frozen, the live hook's definitions).** Regular-session
  VWAP = cumulative from 09:30 ET, typical price (H+L+C)/3, volume-weighted,
  1-minute bars (test #81's machinery, imported not re-implemented).
  Extension at a bar = bar close / running VWAP (including that bar) − 1.
- **Arms (frozen):**
  - **A (control): the live rule exactly.** Fire on the first bar in
    [09:30, 11:30) with extension >= **+3.0%** while armed; disarm after a
    fire; re-arm when extension <= **+1.0%**. This is what
    `hooks/scripts/iren-vwap-fade-alerts.sh` does today (EXT_FIRE = 3.0,
    EXT_REARM = 1.0).
  - **B (extended window, PRIMARY): the same +3.0% / +1.0% rule, window
    extended to the close — [09:30, 16:00).** Fires logged, never alerted.
  - **C (afternoon re-arm, SECONDARY): fires only in [11:30, 16:00), and
    only if the session already had a morning Arm-A fire AND price re-armed
    (extension <= +1.0%) at some bar after that morning fire.** Once
    qualified, the same fire/re-arm cycle runs in the afternoon. C tests
    whether the afternoon signal is a second leg of the same episode rather
    than a fresh afternoon stretch; its fires are a subset of B's afternoon
    fires.
- **Per-fire outcomes (frozen, same session, #87's reclaim/dip
  definitions).** Reclaimed = a later bar's low <= the running VWAP at that
  bar, + minutes to reclaim; worst dip below VWAP after the fire (min over
  post-fire bars of low / running VWAP − 1); close vs fire price (session
  close vs fire price — did trimming at the fire beat holding to the close);
  max extension from the fire bar through the close.
- **HIT (frozen).** A fire is a real fade (HIT) iff it reclaimed VWAP
  same-day AND its worst dip was <= **−1.0%** below VWAP. A touch of VWAP
  with no give-back is not a HIT. False-alarm rate = 1 − HIT rate.
- **Forward sample = IREN sessions from 2026-12-10 onward** (first session
  after registration). Dec 9 is the motivating example only and is never in
  the log.

## Bars (frozen)

**Read floors — no verdict before BOTH are met:** >= **30 forward complete
sessions** logged AND >= **20 Arm-B afternoon fires**. No interim verdict
language before the floors are met.

**Arm B PASSES iff ALL hold on its afternoon fires ([11:30, 16:00)):**

(i) HIT rate >= **60%** (false-alarm rate <= 40%);
(ii) median close vs fire price <= **0%** (the typical afternoon fire's price
is at or above the close — the trim avoided give-back);
(iii) median minutes to reclaim <= **120** (the fade is actionable same-day);
(iv) the afternoon increment adds >= **10 HITs** absolute (worth the extra
alerts);
(v) control guard: afternoon HIT rate >= Arm-A HIT rate − **10pp** — SKIPPED
if Arm A has < 5 fires in the sample (no morning baseline).

**Arm C PASSES iff the same bars (i)–(v) hold on its own fires** (it needs
its own >= 20 fires for a PASS; below that it is UNPROVEN, not failed).

**Verdict mapping:** B passes → propose extending the window (B form) to
Ani. B fails but C passes → propose the conditional re-arm form. Both fail
→ DROP, the live [09:30, 11:30) window stands, reported as "this
formulation failed." Floors unmet → INCONCLUSIVE, still logging.

**What a PASS earns:** a proposal to Ani only. Adoption needs his decision
AND a follow-up registration for the live trigger change. A PASS does not
change the hook by itself.

## Prior (pre-registered)

NEUTRAL. Dec 9 cuts both ways (see above): the afternoon held a real fade
the morning window missed, and a >= 3% afternoon stretch that did not fade
at all. The afternoon is a different regime than the morning (thinner
volume, news lands — FOMC at 2:00pm on Dec 9), so an afternoon >= 3%
stretch may be late-day momentum into the close rather than a fade;
equally, the morning window demonstrably misses real afternoon fades. No
directional bet.

## Controls (all must pass before any read)

(a) **Arm B's morning fires must equal Arm A's fires on every logged
session** (same rule, same bars) — checked per session, reported in
`vwap98_state.md`; any violation is a logger bug, not a result.
(b) **Dec 9 dry-run replay reproduces the known facts:** Arm A 0 fires; max
first-2h extension +2.72%; session close $14.305; hook state `sent: []`
(fidelity match). Run at build — see Build verification below.
(c) **Forward-only guard:** the logger refuses to log any session before
2026-12-10 (verified by the refused `--log-session 2026-12-09`). Dec 9 is
replayable with `--session + --dry-run` only, never appended.
(d) **Fidelity:** on every logged session, the logger's Arm-A fire times are
compared against the live hook's sent list (hook state file, read-only);
mismatches are flagged in the session row and the state file, never
silently reconciled.

## FEASIBILITY CHECK — PASSED (2026-12-10, before any forward logging)

No mechanical collision (unlike #95): the afternoon window is a real window
with real bars, and the +3.0% threshold is reachable there (Dec 9 reached
+3.38% after 11:30). **Slow-sample warning:** +3.0% afternoon extensions are
rare (one on Dec 9, five minutes before the close), so 20 Arm-B afternoon
fires may take weeks to months; there is no calendar deadline — the read
happens when the floors are met, whenever that is. If the rate is much
slower than expected, that itself is reported: the extension would rarely
fire even if adopted.

## Logging

- Script: `files/vwap-extension/vwap98_log_session.py` (imports test #81's
  fetch_1m / split_sessions / _cum_vwap_series verbatim; IREN only).
- Rows: `files/vwap-extension/vwap98_fires.csv` (one row per would-be fire:
  date, arm, fire_time_et, price, vwap, ext_pct, reclaimed,
  minutes_to_reclaim, worst_dip_below_vwap_pct, close_vs_fire_pct,
  max_further_ext_pct, hit, session_close, final_vwap — append-only,
  duplicates refused by (date, arm, fire_time_et));
  `files/vwap-extension/vwap98_sessions.csv` (one row per IREN session:
  date, session_complete, n_rth_bars, atr14_pct_prior, max_ext_2h_pct,
  max_ext_session_pct, close_vs_vwap_pct, final_vwap, session_close,
  n_fires_A/B/C, fidelity, notes — append-only).
- Status + bar progress: `files/vwap-extension/vwap98_state.md`
  (regenerated by the logger each run from the full logs; per-arm HIT rates,
  medians, fidelity tally, and the frozen bars judged only when the floors
  are met).
- Cron wiring: the logger joins the daily-system-improvement job's LOGGING
  DUTIES alongside #87/#90 (`python3
  files/vwap-extension/vwap98_log_session.py --log-latest`, from the goal
  workspace); the nightly run reports the running forward session count and
  Arm-B afternoon-fire count in its log entry.

## Scope

LOGGING ONLY — no alerts (Ani's actionable-only rule), no live effect on
any rule, level, grade, or note. The live sell-side IREN VWAP-extension
alert (the hook) is untouched: same +3.0% threshold, same [09:30, 11:30)
window, same re-arm rule. Any live use of an extended window or afternoon
re-arm requires a PASS verdict AND Ani's adoption decision AND a follow-up
registration.

## Data caveats

Yahoo 1-minute bars reach back ~30 days only and are vintage-unstable at the
margin (#78/#81 findings); rows are logged once from the bars as served and
never rewritten. Early-close sessions fail the completeness rule (#81's rule:
>= 380 regular-session 1m bars AND a 15:59 bar) and carry no event fields
(excluded by rule, as in #79/#81/#87). The hook computes VWAP live from
bars as served during the window while this logger replays from bars as
served after the close — the fidelity check (control (d)) exists precisely
because those two reads can differ at the margin.

## BUILD VERIFICATION (2026-12-10)

Dry-run replay of 2026-12-09 (`--session 2026-12-09 --dry-run`, nothing
written): session complete (390 RTH bars), ATR14% prior 14.65, max first-2h
extension **+2.72%**, session close **$14.305** — all matching the #87 Dec 9
row exactly. Arm A **0 fires**; Arm B **1 fire at 15:55 (+3.21%, $14.27,
VWAP $13.831)** — never reclaimed, worst post-fire dip +2.94%, close +0.21%
vs fire price (HIT = false); Arm C **0 fires** (no morning fire to re-arm
from). Fidelity: **match** (hook state for Dec 9: `sent: []`). Refusal
guard verified: `--log-session 2026-12-09` (non-dry-run) refused with exit
1 and wrote nothing. Vintage note: the replay's final VWAP is $13.862 vs
#87's $13.8823 and its session-max extension 3.38% vs #87's 3.18% — the
documented Yahoo 1m vintage instability on late-session bars; the control
facts (max 2h extension, Arm-A fires, session close) reproduce exactly.
