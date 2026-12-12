# Test #78 — Intraday touch hold-through conditioned on VWAP

**Registered 2026-11-15 (before the run) in `experiment-register.md`, as the follow-up to #77 at Ani's critique: "test 77 didnt account for vwap during the day." Verdict: NOT SUPPORTED.**

## Design (as registered)

- **Events:** #77 Q2's definitions, unchanged — first intraday reach of prior-day high (from below), prior-day low (from above), or the fixed prior-day daily 21 EMA (from either side); one event per symbol-session per level type; gap-throughs are not touches; hold-through = session close beyond the level in the touch direction.
- **Universe/data:** QQQ, SPY, IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, NVDA, AMD, MU; Yahoo 15-minute bars (60d) + daily bars (1y); completed regular sessions only.
- **Conditioning variable:** cumulative session VWAP (typical price × volume) over bars up to and including the touch bar — no look-ahead. Classification: level price vs VWAP at the touch bar (above / below / at). Distance in % and in prior-session ATR14 units recorded per event.
- **Bars (fixed in advance):** SUPPORTED only if (a) n ≥ 100 on each side of the pooled split, (b) pooled above-vs-below hold-through gap ≥ 10pp, (c) at least one direction subset shows a ≥ 10pp gap in the same direction as the pooled gap. n floors unmet → INCONCLUSIVE; (b) or (c) failed → NOT SUPPORTED.

## Coverage

All 12 names × 60 completed sessions, 2026-08-21 → 2026-11-13, 720 symbol-sessions, none dropped — identical window to #77. **512 touches, exactly reconciling with #77's event count**, and the unconditional hold-through rate reproduces #77's: **55.1%**. No "at" or "unknown" VWAP classifications (0 each).

## Verification (Ani's 2026-11-11 protocol — passed before any verdict was read)

Independent code path (fresh fetch, separately written session/EMA code, VWAP recomputed by direct slice sums rather than the main script's incremental carry):

- **8 touch events hand-checked end-to-end** (QQQ ×5 — the first event in each direction × VWAP-side cell plus an EMA21 event — and the first IREN, MU and NVDA events): every level, touch time, VWAP-at-touch, above/below classification and hold flag agreed exactly.
- **Known-signal check:** final-bar cumulative VWAP lies inside the session's [low, high] in **720/720 sessions**.
- The registered "level equals session high ⇒ above/at" check was **vacuous on this data** (0 events with level exactly equal to the session high — prior-day levels essentially never coincide to the tick); the mirror check (level == session low) had 1 event, correctly classified below. The pipeline's signal-sight rests on the 720/720 range check and the 8 exact event reproductions.

Full output: `intraday-vwap-test-78-2026-11-15-verify-output.txt` (script: `-verify.py`); bar-by-bar cumulative-VWAP dump: `-verify.txt`.

## Results

**Pooled (the registered primary comparison), vs #77's unconditional baseline of 55.1%:**

| VWAP side at touch | n | Hold-through |
|---|---|---|
| Above VWAP | 270 | 53.7% |
| Below VWAP | 242 | 56.6% |
| **Gap (above − below)** | | **−2.9pp** |

Both sides sit within ±1.5pp of the unconditional baseline. The n floors (≥100 each) were met; the pooled gap of 2.9pp is nowhere near the 10pp bar.

**By direction (the registered secondary splits):**

| Subset | Above VWAP | Below VWAP | Gap |
|---|---|---|---|
| Up touches (PDH, EMA21-up) | n=206, 45.6% | n=43, 79.1% | −33.4pp |
| Down touches (PDL, EMA21-down) | n=64, 79.7% | n=199, 51.8% | +27.9pp |

**Four cells:** up×above 206 / 45.6% · up×below 43 / 79.1% · down×above 64 / 79.7% · down×below 199 / 51.8%.

## Reading

The pooled VWAP conditioning Ani hypothesised is **not there**: knowing only whether the level sat above or below VWAP at the touch tells you essentially nothing about hold-through (−2.9pp against a 10pp bar, both sides hugging the 55.1% baseline).

The two direction subsets point in *opposite* directions and cancel in the pool. Descriptively — and this is an observation, not the registered claim, carrying no verdict weight — the pattern is symmetric: touches printed while the level was still on the *far* side of VWAP from the touch direction (an up touch with the level below VWAP; a down touch with the level above VWAP) held ~79% of the time in both cases, while touches with price already extended past VWAP in the touch direction held ~46–52%. The cell imbalance is mechanical: cumulative VWAP lags a moving price, so most up touches classify "above" (206 vs 43) and most down touches "below" (199 vs 64) — the far-side cells are the small ones (n=43, n=64). If this interaction is ever to be tested, it needs its own pre-registration; nothing here licenses acting on it.

## Verdict

**NOT SUPPORTED** — bar (a) met (270 / 242), bar (b) failed (pooled gap −2.9pp vs the ≥10pp requirement); bar (c) is moot, and the two direction subsets disagree with each other in sign in any case. Per the registration: **no alert, hook, dashboard, cron, or live-system behaviour changes.** The close-based decision rule stands, and VWAP-at-touch joins time-of-day (#77) as a conditioning variable that does not survive its dumb comparison.

## Files

- `intraday-vwap-test-78-2026-11-15.py` — main script
- `intraday-vwap-test-78-2026-11-15-events.csv` — 512 touches with VWAP fields
- `intraday-vwap-test-78-2026-11-15-sessions.csv` — 720 symbol-sessions with final VWAP
- `intraday-vwap-test-78-2026-11-15-results.json` — headline stats + verdict
- `intraday-vwap-test-78-2026-11-15-verify.py` / `-verify-output.txt` / `-verify.txt` — independent verification
