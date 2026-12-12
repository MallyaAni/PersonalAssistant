# Risk-Transfer Mechanism — Pre-Registered Spec

**Registered:** 2026-12-06 (Sun), before the engine's first run.
**Directed by:** Ani, 2026-12-06 21:51 ET — "build it live now and make it
the best possible version with any improvements you can find."
**Status:** LIVE from Mon 2026-12-07. Recommendations surface in the
pre-close decision check, the EOD note, and the stock dashboard.
**Execution is always Ani's.** This system recommends; it never trades.

## Purpose

When a held name hits a confirmed trim trigger, the trimmed capital is
transferred into the strongest eligible stock instead of sitting in cash —
shifting risk toward the name with the best expected return per unit of
drawdown, rather than removing the risk or leaving it in a broken name.
The honest objective is **maximum return per unit of drawdown (Calmar)**,
scored against two dumb baselines from the same close: (1) HOLD the slice
in the source, (2) TRIM TO CASH. The mechanism earns its place only if the
transfer leg beats both over a matured sample.

## Data inputs (all point-in-time, read fresh at each run)

| Input | Source | Use |
|---|---|---|
| Zones, ATR14, EMA21, last close | `files/zones_trendlines.json` | decision levels, operative support/strength zones, extension and room math. The file's `as_of` is the evaluation anchor date. |
| Live grades | `files/h3-paper-trading/grades.json` → `daily_grades` | trigger leg 2 and destination eligibility (A/A+ only). |
| Earnings dates | `files/data/earnings_dates.json` | destination exclusion (≤5 trading days) and step halving (≤14 calendar days). |
| Holdings | `hidden_files/current-holdings.json` → `position_details` | share counts; shares positions only. |
| Daily price history | yfinance via `files/.venv-grades` (Close for levels, Adj Close for returns when present) | trailing-20 RS, 60-session correlation, QQQ 200-day SMA, VIX close, #72 regime legs. |
| Trim classifications | `files/trim_context.py` → `compute_context` (imported, never reimplemented) | trigger leg 1. |

Any required input missing for a name → that name is skipped with the
reason printed (fail closed). No data is ever invented or carried over
from a prior run.

## Named constants (the ONLY fixed numbers)

| Constant | Value | Meaning |
|---|---|---|
| `STEP_PCT` | 0.15 | standing trim step: fraction of the source position transferred |
| `DEST_CAP_PCT_OF_EQUITY` | 0.35 | destination's total position (existing + new) may not exceed this share of aggregate equity |
| `CORR_MAX` | 0.80 | 60-session daily-return correlation source↔destination must be strictly below this |
| `CORR_WINDOW` | 60 | sessions for the correlation |
| `RS_WINDOW` | 20 | trailing sessions for relative strength vs QQQ |
| `RS_TOP_DECILE` | 0.10 | destination RS rank must be within the top decile of the ranked universe |
| `MAX_EXTENSION_ATR` | 1.0 | destination close may be at most this many ATR14 above its 21 EMA |
| `ROOM_MIN_ATR` | 1.5 | destination needs at least this much room (in its ATR) to its strength zone's near edge |
| `DEST_SUPPORT_MIN_DIST_ATR` | 0.5 | skip a destination whose operative support zone's lower edge is closer than this below its price |
| `EARNINGS_EXCLUDE_TRADING_DAYS` | 5 | destination ineligible if it reports within this many trading days |
| `EARNINGS_HALVE_DAYS` | 14 | if the chosen destination reports within this many calendar days, the step is halved |
| `BRAKE_VIX_CLOSE` | 30.0 | drawdown brake: VIX close ≥ this pauses transfers |
| `SMA_WINDOW` | 200 | drawdown brake: QQQ close below its 200-day SMA pauses transfers |
| `REGIME_VIX_MAX` | 25.0 | #72 regime leg: VIX prior close must be below this |
| `REGIME_VIX_MAX_1D_CHG_PCT` | +10.0 | #72 regime leg: VIX 1-day change must be ≤ this % |
| `LEVERAGED_BLOCKLIST` | IRE, TQQQ, SQQQ, SOXL, SOXS, UPRO, SPXU | leveraged products hard-excluded from the rotation logic by type (Ani, 2026-12-06) — never a destination, never a source, out of the equity base |

Aggregate equity = sum of the market values of Ani's **shares** positions
in `position_details` (dad's account and options excluded), each marked at
the anchor close (zones-file close). Leveraged products are excluded from
the total (see the leveraged-products rule below): IRE contributes nothing
to the base, and the exclusion is printed in the equity breakdown.

## Trigger (per held name, shares positions only; ANY leg fires)

1. **Confirmed-close break** — `trim_context.compute_context` against the
   name's operative support zone classifies `TRIM_ON_CONFIRMED_CLOSE`.
   Operative support selection: the support-side zone (support_zones +
   inside_zone) containing the price; else the nearest below the price;
   else the nearest above it (price below every support zone = the broken
   level).
2. **Grade** — the name's live grade is below A (B/C/D/F).
3. **Regime** — the name belongs to a #72 basket (Builders / Chips /
   Memory, membership frozen in the #72 spec) AND the basket is risk-off:
   the #72 regime gate is OFF, or the basket is not the trailing-20
   leading basket. The engine evaluates the gate's close-based legs —
   QQQ prior close above its 21 EMA, VIX prior close < 25.0, VIX 1-day
   change ≤ +10% — matching the live track's EOD regime read; the
   open-gap leg is an intraday input and is not evaluated on closes
   (named omission, by design).

IRE is not evaluated as a source at all — it is a leveraged product and
is excluded from the engine entirely (see the leveraged-products rule
below). Non-shares positions (ASTS short puts, QQQ = no securities) are
out of scope. A triggered name whose 15% slice rounds to < 1 share
produces no actionable recommendation (noted, not armed).

## Leveraged products — excluded by type (Ani, 2026-12-06)

Ani's rule, verbatim: "leveraged products will not be in the rotation
logic." A leveraged product is a derivative of a non-leveraged reference
name — IRE is based off IREN, the non-leveraged underlying — so its
price is derived from the underlying, and its daily-reset leverage
decays structurally over holding periods. The rotation logic therefore
keys off the non-leveraged reference name only; a leveraged product
never enters as its own input. Enforcement is the `LEVERAGED_BLOCKLIST`
constant in the engine, applied **before** any ranking:

- **Never a destination** — a blocklisted name is excluded by type
  before the RS ranking (it occupies no rank and is not counted in the
  ranked universe), and the exclusion is auditable: the evaluate output
  and the state file name every name excluded by type on that run.
- **Never a source** — a held leveraged position is not evaluated for
  triggers.
- **Out of the equity base** — its value contributes nothing to
  aggregate equity.

The blocklist is seeded with the leveraged tickers present in the
graded/zones universe — currently **IRE** (2x IREN single-stock fund,
in the zones universe; the graded universe currently contains no
leveraged ticker) — plus the standard leveraged index/sector funds
(TQQQ, SQQQ, SOXL, SOXS, UPRO, SPXU) so they are excluded if they ever
enter the universe. Neither the zones file nor grades.json carries a
fund name/description field, so no name-based check is possible on the
data as it exists; the maintained blocklist in the engine is the
enforcement mechanism, and new leveraged tickers are added to it when
they appear in the universe. IRE's own staged exit already keys off
IREN strength, which is consistent with this principle and is
unaffected.

## Destination eligibility (over the graded universe; ALL must pass)

- **Not a leveraged product** — not in `LEVERAGED_BLOCKLIST` (excluded
  by type before ranking; see the leveraged-products rule above).
- Live grade A or A+.
- Not the source name itself; not a name already triggered as a source
  in the same evaluation.
- Price **inside or above** its operative support zone (not broken):
  price is inside a support-side zone, or above the nearest one below it.
- Not extended: close ≤ EMA21 + `MAX_EXTENSION_ATR` × ATR14.
- No earnings within `EARNINGS_EXCLUDE_TRADING_DAYS` trading days
  (sessions counted on the QQQ calendar strictly after the anchor date,
  up to and including the earnings date). A name with no earnings entry,
  or an entry flagged with an error, is **ineligible** (fail closed).
- Trailing-20-session relative strength vs QQQ (name return − QQQ
  return over the same 20 sessions) ranks in the **top decile** of all
  universe names with computable RS (rank ≤ ceil(0.10 × N)).
- Room: distance from close to the nearest resistance zone's near edge
  ≥ `ROOM_MIN_ATR` × ATR14. If the file carries no resistance zone above
  the price, the room test is not applicable and passes with a note
  (an absent overhead zone is a market state, not missing data).
- Destination safety: the operative support zone's lower edge is at
  least `DEST_SUPPORT_MIN_DIST_ATR` × ATR14 below the close — do not
  transfer into a name sitting on the edge of its own break.

## Destination selection

Rank eligible names by RS (descending); tie-break by room-to-strength
in ATR units (descending). Walk the ranking per source and take the
first name whose 60-session correlation with the source is
< `CORR_MAX`; a name rejected on correlation is recorded with its
correlation value and the next-ranked name is tried. If no eligible
name passes correlation, the recommendation is **trim to cash** for
that slice (stated plainly, with the reason).

## Sizing (volatility parity)

- Slice shares (source) = floor(`STEP_PCT` × source shares held);
  halved (floor of half the slice) when the chosen destination reports
  within `EARNINGS_HALVE_DAYS` calendar days.
- Slice ATR-dollar risk = slice shares × source ATR14.
- Destination shares = floor(slice ATR-dollar risk / destination ATR14)
  — the destination carries the same ATR-dollar risk as the slice sold.
- Cap: destination shares are reduced so that (existing destination
  shares + new shares) × destination close ≤ `DEST_CAP_PCT_OF_EQUITY`
  × aggregate equity. If the cap leaves < 1 share, no transfer is armed
  (reason printed).
- Output leads with ACTION + SIZE in shares and % of aggregate equity
  (house style); dollar figures appear only as supporting detail.

## Drawdown brake

Rule B (Ani, 2026-12-12, superseding the Dec 6 pause): if QQQ's anchor
close is below its 200-day SMA **or** VIX's anchor close is ≥
`BRAKE_VIX_CLOSE`, the brake is ON, but it no longer blocks transfers.
Destination eligibility already requires grade A/A+ and correlation <
`CORR_MAX`, so a triggered trim may rotate into any eligible A/A+
destination while the brake is on; with no eligible destination it
trims to cash. The brake state is still computed, recorded in the state
file, reported in the note, and alerted on flips — it gates fresh-cash
buys elsewhere, not transfers. If either brake input cannot be
computed, the brake is treated as ON and the missing input is named
(this no longer blocks a transfer).

## Outputs

- `evaluate` — one block per triggered source: trigger reasons,
  destination (or trim-to-cash / brake / no-eligible-destination),
  size in shares and % of equity, and the filter evidence (grade, RS
  rank, correlation, room, earnings distance).
- `hidden_files/risk-transfer-state.json` — written by every evaluate
  run: anchor date, brake state, aggregate equity, and the armed
  transfers (source, destination, step %, shares). The dashboard reads
  this file the same way it reads `overnight-prices.json`.
- `hidden_files/risk-transfer-ledger.csv` — one row per armed transfer
  recommendation, appended once per (date, source) — re-runs of the
  same close never duplicate a row. Columns carry the entry facts and
  the two counterfactual definitions (hold-the-slice; trim-to-cash)
  marked from the same close.
- `score` — for every ledger row matured by ≥ 1 session, marks the
  transfer leg (destination shares at the latest close), the hold leg
  (slice shares at the latest source close) and the cash leg (frozen at
  the entry close) from the entry close; reports per-row and aggregate
  returns for the three legs and each leg's maximum drawdown over the
  path since entry. No verdict before 20 matured recommendations.

## Alerting (added 2026-12-06, Ani's ask: "will it alert me when transfer arms?")

`risk_transfer.py alert-diff` is the dedicated arm alert. It compares
the current `hidden_files/risk-transfer-state.json` (armed-transfer set
+ brake on/off) against a stored snapshot in
`hidden_files/risk-transfer-alert-state.json` and prints alert text
**only on a change**, then refreshes the snapshot atomically
(temp file + rename). Both crons that run the engine run `alert-diff`
immediately after their evaluate step — the EOD note (§0e, after the
evaluate that writes the state) and the pre-close check (step 2d,
diffing the state the last EOD evaluate wrote). The snapshot is shared,
so each change alerts **exactly once**, in whichever run sees it first;
the printed text goes at the very top of that run's message, verbatim.
The first-ever run seeds the snapshot from the then-current state and
prints nothing — no state ever alerts retroactively.

Alert forms (house format, ≤ 3 short lines each):

- **Newly armed:** `Risk transfer armed — IREN → ORCL 15% (1,277 sh
  IREN).` / `Trigger: <shortened trigger reasons>.` / `Execution is
  yours — nothing has been traded.` (A trim-to-cash arm reads
  `→ CASH`.)
- **Brake flips ON:** `Risk-transfer brake ON — A/A+ transfers still
  arm.` / `Reason: <QQQ below its 200-day SMA / VIX closed at or
  above 30>.`
- **Brake flips OFF:** `Risk-transfer brake off.`
- **Disarm** (a previously armed transfer no longer in the state —
  price recovered / trigger cleared, not executed): one line,
  `Risk transfer disarmed — IREN → ORCL (trigger cleared; not
  executed).`

Alerting only: `alert-diff` never recomputes a trigger, ranking,
size, or brake state — it diffs the state file the engine wrote.

## What this system does NOT change

Zones, grades, trim rules and sizes, the #72 rotation, and every
existing trigger are untouched. `trim_context.py` is imported, never
modified. The standing 15% step is consumed as an input constant, not
redefined.
