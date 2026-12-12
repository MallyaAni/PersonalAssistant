# Test #77 — Intraday touch vs close-through, and morning/afternoon direction flips

**Registered 2026-11-15 in `experiment-register.md` BEFORE any data was fetched; run the same day. Study only — no alert, hook, dashboard, or live-system behaviour was changed.**

Ani's hypotheses (2026-11-15): (a) an intraday touch of a key level often happens near the EMAs and does NOT hold into the close; (b) the market often does the opposite in the second half of the day vs the open.

## Data and coverage

Yahoo Finance chart API. 15-minute bars (range 60d) for sessions/touches; daily bars (range 1y) for prior-day high/low and the daily 21 EMA (closes up to the prior session, held fixed intraday — never intraday-recomputed). Only completed regular sessions (≥ 20 bars AND a 15:45 bar).

| Universe | Sessions per name | Span |
|---|---|---|
| QQQ, SPY, IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, NVDA, AMD, MU (all 12) | 60 each, none dropped | 2026-08-21 → 2026-11-13 |

Total: **720 symbol-sessions**. No name had shorter 15m coverage; no half-days were present to drop.

## Q1 — Does the afternoon reverse the morning?

Morning return = 12:00 price (close of the 11:45 bar) vs the 09:30 open; afternoon = close vs the 12:00 price. Flip = opposite signs. Usable n = **719** (1 symbol-session excluded for an exactly-zero leg).

| Metric | Value |
|---|---|
| Flip rate | **48.3%** (347 / 719) |
| Morning up-rate | 49.5% |
| Afternoon up-rate (unconditional) | 43.8% |
| Independence baseline (from the marginals) | 49.9% |
| Coin-flip reference | 50.0% |
| Flip rate − independence baseline | **−1.7pp** |
| Flip rate − 50% | **−1.7pp** |

**Pre-registered bar:** SUPPORTED only if the flip rate exceeds BOTH baselines by ≥ 5pp with n ≥ 300. n = 719 ✓, but the flip rate sits slightly BELOW both baselines.

**Q1 verdict: NOT SUPPORTED.** Afternoons reverse mornings 48.3% of the time — a touch LESS often than a no-relationship baseline predicts (49.9%). If anything the second half very slightly continues the first half's direction relative to independence. There is no afternoon-reversal edge to account for in touch detection.

## Q2 — Do early touches hold through the close less than late touches?

Touch = first bar reaching the level (one event per symbol-session per level type; gap-throughs at the open are not touches). Hold-through = session close finishes beyond the level in the touch direction. Baseline = unconditional hold-through rate across all touches.

**512 touches; overall hold-through 55.1%.**

| Time-of-touch bucket | n | Hold-through |
|---|---|---|
| 09:30–11:00 | 412 | **56.3%** |
| 11:00–13:00 | 51 | 45.1% |
| 13:00–15:00 | 30 | 63.3% |
| 15:00–16:00 | 19 | **42.1%** |

| Level type | n | Hold-through |
|---|---|---|
| Prior-day high (from below) | 177 | 50.3% |
| Prior-day low (from above) | 196 | 59.7% |
| Daily 21 EMA (either side) | 139 | 54.7% |

**Pre-registered bar:** SUPPORTED only if the earliest bucket's hold-through is ≥ 10pp BELOW the latest bucket's, with n ≥ 40 in EACH compared bucket. The latest bucket has **n = 19 < 40** — a first touch after 15:00 requires the level to survive untouched all day, which is mechanically rare (19 of 512 touches). And the point estimate runs the WRONG WAY: the earliest bucket held 56.3% vs the latest bucket's 42.1% (earliest is 14.2pp ABOVE, not ≥ 10pp below).

**Q2 verdict: INCONCLUSIVE (underpowered on the latest bucket, per the registered bar) — with the descriptive note that the observed direction contradicts the claim:** early touches in this window held through MORE often than late ones, so the data gives the "early touches don't hold" heuristic no support even before the power shortfall.

## Verification (Ani's 2026-11-11 protocol — all passed before any verdict was read)

- **Known-signal check (independent code path, fresh fetch):** 5 QQQ sessions with morning ≥ +0.50% and afternoon ≤ −0.50% (2026-09-01 +0.62%/−0.58%, 09-30 +0.58%/−0.64%, 10-19 +0.51%/−0.69%, 10-23 +0.92%/−0.59%, 11-04 +1.15%/−0.65%) — the study classified all 5 as flips, with morning/afternoon returns matching the independent recomputation to < 0.01pp. The pipeline demonstrably sees a known reversal signal when one exists.
- **Hand-checks (5 symbol-sessions recomputed by hand from the raw bars in `-verify.txt`; every sign, touch time, bucket and hold flag agreed):**
  - QQQ 2026-08-25 — morning −0.12%, afternoon +0.03% → flip ✓; EMA21 touch 09:45 from below, close below → no hold ✓; gapped above PDH at the open → correctly no PDH event ✓.
  - IREN 2026-08-21 — morning −5.54%, afternoon +0.66% → flip ✓; PDL and EMA21 both first touched on the 10:30 bar (L = 40.86), close 41.88 back above both → no hold ✓.
  - NVDA 2026-09-01 — morning +1.68%, afternoon −1.23% → flip ✓; PDL and EMA21 touched on the 09:30 bar, close above → no hold ✓; PDH 221.30 never reached (day high 220.41) → no event ✓.
  - MU 2026-08-25 — morning −0.24%, afternoon +0.63% → flip ✓; PDH touched 09:30 (H = 946.62 ≥ 936.45), close 932.59 below → no hold ✓; EMA21 touched from above 09:30, no hold ✓.
  - CRWV 2026-08-25 — morning +1.20%, afternoon −1.40% → flip ✓; EMA21 touch 09:45 from below (H = 90.25 ≥ 90.2342), close 88.04 below → no hold ✓.

## Bottom line

Neither heuristic survives its dumb baseline in this window. Afternoons do not systematically reverse mornings (48.3% vs a 49.9% no-relationship baseline), and early level touches did not fail into the close more than late ones (56.3% vs 42.1% hold-through, latest bucket underpowered at n = 19). The standing rule — decide on the close, not the touch — needs no time-of-day adjustment on this evidence. Per the registration, nothing in the live stack changes.

Files: script `intraday-touch-close-test-77-2026-11-15.py`; per-session data `-sessions.csv` (720 rows); per-event data `-events.csv` (512 rows); headline stats `-results.json`; hand-check bar dump `-verify.txt`.
