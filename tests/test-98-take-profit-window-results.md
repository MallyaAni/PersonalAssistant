# Test #98 — IREN TAKE PROFIT window extension: results

**STATUS: LOGGING — registered 2026-12-10; no read yet.**

**Question:** does extending the IREN TAKE PROFIT window past 11:30 ET — or
an afternoon re-arm — catch real fades without adding noise?

**Registration:** `files/test-98-take-profit-window-registration.md`.
**Register entry:** `files/experiment-register.md`, `### #98`.

## Sample

- Forward sample: IREN sessions from **2026-12-10** onward. Dec 9, 2026 is
  the motivating example only and is never in the log.
- Live record: `files/vwap-extension/vwap98_state.md` (regenerated nightly
  by the logger); fire-level rows in `files/vwap-extension/vwap98_fires.csv`,
  session rows in `files/vwap-extension/vwap98_sessions.csv`.

## Read floors (no verdict before BOTH are met)

- >= **30 forward complete sessions** logged.
- >= **20 Arm-B afternoon fires** ([11:30, 16:00)).

## Current counts

- Forward sessions logged: 0 (first forward session is Dec 10, 2026 —
  logged by the nightly run after its close).
- Arm A (control, morning) fires: 0.
- Arm B afternoon fires: 0.
- Arm C (conditional re-arm) fires: 0.

## Verdict

None yet. No interim verdict language before the floors are met. When the
floors are met, the verdict is judged against the frozen bars (i)–(v) in
the registration: Arm B passes iff HIT rate >= 60%, median close vs fire
<= 0%, median minutes to reclaim <= 120, >= 10 afternoon HITs, and the
control guard (afternoon HIT rate >= Arm-A HIT rate − 10pp, skipped if Arm
A has < 5 fires); Arm C is judged on the same bars on its own fires.
