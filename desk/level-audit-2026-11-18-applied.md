# Level Audit Corrections — Applied 2026-11-18

Application of the proposals in `level-audit-2026-11-18.md`, per Ani's system-wide directive: every decision level is a zone (lo–hi) with stated provenance, a dated printed extreme, or a rolling computed pivot — never a bare cent-exact single, never a frozen one-day computation carried as a constant.

**Scope applied:** hook scripts, hook prompts, the IREN week plan, and the pre-close / pre-market / macro cron bodies. **Deliberately NOT touched:** the stock dashboard artifact, its seed (`server/src/actions.ts`), and `app.db` — a separate dashboard repair build is running concurrently; the audit's §5 dashboard corrections (remove 23.34 / 24.50 / 24.28 from seed and live `ticker_settings`, restate 15.23 and QQQ rows) remain to be applied by that pass.

---

## 1. `~/hooks/scripts/iren-level-alerts.sh`

New rolling-pivot block added: P / R1 / S1 / S2 are read fresh every poll from `zones_trendlines.json` → `tickers.IREN.pivots_day` (same file/pattern the script already used for the trendline). When the snapshot's pivot values change, the four pivot sides are re-seeded silently (new `rolling_pivots` state key, same discipline as the prior-day reference) so a value change never fires as a cross. If the snapshot is unreadable, the pivots are simply absent and the fixed levels still poll.

`LEVELS` list (old → new):
- `support_18.61:18.61` → **REMOVED** (no basis anywhere; the wrong twin of 18.51)
- `support_17.50:17.50` → **REMOVED** (frozen S2 from the Nov 10 bar; superseded by rolling S2)
- `support_17.16:17.16` → **KEPT**, provenance now documented in-script (swing extreme, 2026-11-05 low, 1 touch)
- `support_15.23:15.23` → **REPLACED** by `support_zone_lo_14.95:14.95` + `support_zone_hi_16.09:16.09` — the full-history cluster zone [14.95–16.09, 6 touches, zones-validation 2026-11-09], keyed to its edges and labelled as a zone in the header comment
- `pivot_20.14:20.14` → **REPLACED** by rolling `pivot_p` (zones-file P; 15.85 from the Nov 17 bar at apply time)
- `r1_21.26:21.26` → **REPLACED** by rolling `r1` (16.53 at apply time)
- (new) rolling `s1` (15.12) and `s2` (14.44)
- `pivot_23.34:23.34` → **REMOVED** (no basis in any bar, pivot calc, or zone)
- `breakeven_24.28:24.28` → **REMOVED** (retired break-even of the position exited 2026-11-11)
- `resistance_24.50:24.50` → **REMOVED** (no basis)
- `resistance_27.59:27.59` → **REPLACED** by `resistance_28.88:28.88` (swing extreme, 2026-10-28 high, 1 touch; engine zone 28.88–28.88)
- `resistance_30.68:30.68` → **REPLACED** by `resistance_30.76:30.76` (single-touch swing extreme, zones-validation)
- `ema21` / `ema50` → unchanged (computed live, context only)

Duplicated nearest-fixed python block: fixed list replaced with the same corrected set (zone edges, 17.16, 28.88, 30.76) plus the rolling pivots passed in as arguments when available; the `supports` subset is now [17.16, zone_hi 16.09, zone_lo 14.95] instead of `fixed[:4]`.

Hardcoded decision logic:
- Closing-window `above_pivot` branch: `price > 23.34` → `price > $PIVOT_P` (rolling P; branch skipped if the snapshot read failed)
- First-hour checkpoint: fixed `20.14` reference → `$PIVOT_P` for both `below_pivot` and `between` kinds (checkpoint silent if pivots unavailable); comment updated

All other behaviour preserved: session windows, extended-hours throttle, prior-day high/low logic, trendline logic, payload shape, alert reasons.

## 2. `~/hooks/scripts/qqq-level-alerts.sh`

- Daily fetch `range=6mo` → `range=1y` (supplies ≥200 sessions); the DATA python now computes `sma200` live from the closes.
- Rolling-pivot block added (QQQ `pivots_day` from the zones file) with the same silent re-seed discipline for `pivot_p` / `r1`.
- `LEVELS` list (old → new):
  - `support_647.05:647.05` → `support_zone_647.05:647.05` — **KEPT**, restated as the engine zone 647.05–647.05, 1 touch (2026-11-05)
  - `pivot_658.21:658.21` → rolling `pivot_p` (655.65 from the Nov 17 bar at apply time)
  - `resistance_662.41:662.41` → rolling `r1` (664.66 at apply time)
  - `ma200_680.89:680.89` → `ma200:$SMA200` computed live each poll (test run printed 682.81 intraday Nov 18 — the window includes today's partial bar; the audit's 682.59 was at the Nov 17 close)
  - `bear_608:608` → **REPLACED** by `bear_zone_hi_610.15:610.15` + `bear_zone_lo_591.33:591.33` — engine support zone 591.33–610.15, 6 touches, last touch 2026-03-09
  - `ema21` / `ema50` → unchanged

## 3. Hook prompts (`~/hooks/definitions/`)

**`iren-level-alerts.json`** (JSON re-validated after edit):
- Trigger history restated with provenance: "$18.51 (Fri Nov 13 — that day's S1, a classic pivot computed from the Nov 12 bar, since superseded by the rolling S1)" and "$17.16 (Mon Nov 16 — the 2026-11-05 swing low, 1 touch)"
- "~$19.51 cancels the trim logic" → replaced: no standing cancel-line; the old value was the broken trendline's Nov 13 value, and the trim logic stands until a new active trendline exists or a close back above $28.88 changes the picture (the number survives only inside that explanation, never as an operative level)
- "The levels that matter now" list rewritten: 17.16 with provenance → support ZONE $14.95–$16.09 (6 touches; payload keys `support_zone_lo_14.95` / `support_zone_hi_16.09`; below 16.09 = entering, below 14.95 = through) → rolling pivots `pivot_p / r1 / s1 / s2` quoted from the payload, never remembered → resistances 28.88 (provenance stated) and 30.76; $22.46 labelled "her cost basis — a position fact, not a market level"
- The "$24.28 … retired, do not use it" sentence → **deleted** (24.28 no longer appears anywhere in the prompt)
- Decision language: "losing $15.23 into the close" / "a CLOSE below $15.23" / first-hour "close below $15.23" → "a close below $14.95, through the $14.95–$16.09 zone"; closing-window text now distinguishes closing below 14.95 (decision point) from closing at the 16.09 edge (inside the zone — tested, not broken), and the "~$19.51 cancels" clause is gone
- First-hour `below_pivot`: "the $20.14 pivot zone" → "the rolling pivot (the payload's level — pivot P recomputed daily, never a remembered constant)"

**`qqq-level-alerts.json`** (JSON re-validated):
- Level list restated: support zone $647.05 (engine zone, 1 touch — 2026-11-05), rolling pivot P and R1 from the zones snapshot at their current payload values, 200-day SMA computed live, bear support ZONE $591.33–$610.15 (6 touches, edges keyed)
- Example lean updated: "holding above $658.21 is risk-on … losing $647.05 is risk-off, watch $608" → "holding above the pivot is risk-on … watch the $591.33–$610.15 bear zone next"

## 4. `files/iren-plan-2026-11-16-week.md`

- Header: corrections note added (every level is a zone with provenance, a dated extreme, a rolling pivot, or her basis)
- "$18.51 decision level" → labelled in place: that day's S1 from the Thu Nov 12 bar, a dated pivot; rolling S1 now from zones_trendlines.json
- "A close back above ~$19.51 cancels the trim logic" → replaced: no fixed cancel-line stands (trendline BROKEN, break 2026-11-11); reinstate only from a live trendline value while a line is active
- "Next supports: $17.50, then $17.16 (then $15.23)" → "$17.16 (swing extreme — 2026-11-05 low, 1 touch), then the support zone $14.95–$16.09 (full-history cluster, 6 touches); rolling S1/S2 (Nov 17 bar: 15.12 / 14.44)"; $17.50 noted as a removed frozen S2
- Rally section: the "$22.00–$24.50 zone" stack (built on 23.34 / 24.50) → removed and replaced: no structural sell-into-strength zone overhead, first structural level above is $28.88; $22.46 relabelled "her blended cost basis — a position fact, not a market level"; weekly EMA200 $24.08 labelled computed context, never a trigger; strength reframed as the execution window for the already-triggered 15% steps; the unadopted 30% proposal re-anchored from "back under $23.34" to "back under $22.46 (her basis)"; the $23.34–$24.50 "close-through" bullet removed (subsumed by the trend-change line)
- "~$29 ($28.88 LH)" → kept, provenance added (swing extreme, 2026-10-28 high, 1 touch; engine resistance zone 28.88–28.88)

## 5. Cron bodies (updated via cron.update; schedules, delivery, owners unchanged — verified by cron.view read-back)

- **`pre-close-decision-check`** — step 1: the frozen example "close below $18.51 (S1) → TRIM 15% (≈541 of 3,609 shares)" and "200-day average (~$680.89 as of 2026-11-13)" → **removed**. The step now directs the run to read decision points from the corrected plan + `zones_trendlines.json` (rolling pivots, zones with touches, active trendline), states the rule in form only (close below the operative level with volume → TRIM 15% of the current share count from the latest verified holdings read), and requires QQQ's 200-day average to be computed fresh. Steps 2–4 verbatim.
- **`daily-premarket-stock-check`** — step 1: "the saved pivot ($658.21) and the 200-day ($680.89)" → "the rolling pivot P from files/zones_trendlines.json (recomputed for today) and the 200-day SMA (computed fresh from daily closes — never a stored constant)". Everything else verbatim (including §4's existing warning against the superseded $23.34 / $24.28 anchors, which is a do-not-use note, not a level).
- **`macro-release-alert`** — step 4 example: "its 200-day 680.89 / pivot 658.21 — use live values, not stale ones" → numbers removed; the example now requires the live 200-day SMA (from daily closes) and rolling pivot (from zones_trendlines.json), never a stored constant.

Note: `cron.update` was called with body only; per the cron tool's documented behaviour a body change clears the jobs' `predicted_connector_permissions` setup guidance (guidance only — it grants no authority and does not affect execution).

## 6. Verification

- `bash -n` passes on both hook scripts; both definition JSONs parse.
- **IREN script, live run against a stub hook runtime** (state in /tmp, live state untouched): completed the full poll path in the post session; rolling pivots read correctly (P 15.85 / R1 16.53 / S1 15.12 / S2 14.44, Nov 17 bar); sides seeded silently under the new names (`support_zone_lo_14.95`, `support_zone_hi_16.09`, `support_17.16`, `resistance_28.88`, `resistance_30.76`, `pivot_p`, `r1`, `s1`, `s2`); no cross fired on first seed; trendline correctly null (broken).
- **Pivot-change guard test:** stub state tampered (stored pivots set to 99s, `s1` side forced wrong) → the run re-seeded silently, restored `rolling_pivots` to the true values, corrected the side, and fired **no** wake. The guard works.
- **QQQ script, test copy with only the hours/throttle gates neutralised** (live file keeps its gates): full poll path completed; pivots read (P 655.65 / R1 664.66); SMA200 computed live (682.81 intraday); sides seeded under `support_zone_647.05`, `bear_zone_hi_610.15`, `bear_zone_lo_591.33`, `ma200`, `pivot_p`, `r1`; no cross on first seed.
- REPLAY_DATE exists only on `iren-vwap-fade-alerts.sh` (not a level hook; it has no fixed levels and was out of scope) — the level scripts were verified with the stub-runtime runs above instead.
- Every edited file was read back after editing (scripts, both JSON definitions, plan, and all three cron bodies via cron.view / the regenerated copies). Greps confirm no operative occurrence of 18.61, 15.23, 23.34, 24.50, 24.28, 658.21, 662.41, 680.89, or bare 608 remains in the edited locations; surviving mentions are provenance explanations of what was removed and why.
- First real poll after deploy: the hooks' live state files still carry side keys under the old level names — they are inert (never read again); the new names seed silently on first sight, exactly as in the stub tests.

## 7. Not changed, and why

- **Dashboard seed + live `ticker_settings`** — excluded by instruction (concurrent dashboard build). The audit §5 corrections there are still outstanding.
- **EOD cron body** — out of the assigned scope; it reads levels from the plan + zones files, which are now corrected, so it inherits the fix.
- **Pre-close step 2 / pre-market context** still mention share counts from older reads (3,609 sh etc.) — holdings figures, not price levels; both bodies already instruct using the freshest verified read. Out of this pass's scope.
- **$21.00 target hook** (`iren-target-21.sh`) — Ani's own stated value; grounded, untouched.
