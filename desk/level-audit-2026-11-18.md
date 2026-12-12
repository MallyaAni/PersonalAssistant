# Level Audit — 2026-11-18

**Trigger:** Ani caught that the IREN "$15.23 support" used all day on 2026-11-18 was a bare cent-exact single with no recorded basis. This audit traces every price decision level in the system to a basis — a zone (lo–hi, with swing extremes and touches) from the zone/pivot construction, a computed pivot (P/R1/R2/S1/S2), a computed average, a dated printed extreme, or the user's own stated value — and flags every level whose basis cannot be found.

**Scope audited:** `~/hooks/scripts/iren-level-alerts.sh`, `~/hooks/scripts/qqq-level-alerts.sh`, `~/hooks/scripts/iren-target-21.sh`, `~/hooks/scripts/iren-vwap-fade-alerts.sh`, the hook prompts in `~/hooks/definitions/`, `files/iren-plan-2026-11-16-week.md`, the pre-close / pre-market / macro / EOD cron bodies, the stock dashboard (seed in `server/src/actions.ts` and the **live** `ticker_settings` in `app.db`), and `files/zones_trendlines.json` itself.

**Method:** every candidate value was checked against (a) the zone engine output in `zones_trendlines.json` (as of 2026-11-17), (b) 1 year of Yahoo daily bars — exact OHLC matches, and (c) classic floor pivots (P, R1, R2, S1, S2) computed from every session in that year. Prior work was also used: `files/zones-validation-2026-11-09.md` (which re-ran the zone method on 2y / full-history / weekly windows) and `files/rules-audit-2026-11-09.md` row 28 (which already warned these were "single-session technical levels computed Nov 6–7, 2026 and then frozen").

**No live file, hook, or dashboard behaviour was changed. This is a report with proposals only.**

---

## 1. What the zone engine actually supports today (zones_trendlines.json, as of 2026-11-17)

### IREN (last close $15.81, ATR14 $2.76)
- **Support zones: NONE (empty).** Price has fallen through every clustered swing extreme in the 1y window; there is no engine support zone below price.
- Resistance zones: **28.88–28.88 (1 touch, last 2026-10-28)**; 42.24–43.72 (3 touches, last 2026-08-04); 45.35–45.54 (2 touches, last 2026-07-09).
- Computed pivots (from the 2026-11-17 bar): **P 15.85 · R1 16.53 · S1 15.12 · R2 17.26 · S2 14.44**.
- Descending trendline (anchors 2026-09-23 $49.37 → 2026-10-28 $28.88): status **BROKEN**, break date 2026-11-11. No active trendline exists, so the hook's trendline triggers are correctly silent.
- Weekly: direction down, weekly EMA21 $33.62.

### QQQ (last close $656.95, ATR14 $20.01)
- Support zones: **647.05–647.05 (1 touch, last 2026-11-05)**; **591.33–610.15 (6 touches, last 2026-03-09)**; 555.60–555.60 (1 touch, last 2026-03-30).
- Resistance zones: 721.89–728.54 (4 touches); 734.58–737.62 (2); 745.45–748.65 (3).
- Computed pivots (from the 2026-11-17 bar): **P 655.65 · R1 664.66 · S1 647.94 · R2 672.37 · S2 638.93**.
- No active trendlines.

**Structural finding:** almost none of the levels the system actually alerts on come from this engine. The engine's IREN support list is empty and its QQQ pivots differ from the saved ones — the saved levels are a frozen Nov 6–13 snapshot living in scripts, prompts, a plan file, and the dashboard DB, while the engine moved on.

---

## 2. The $18.51 vs $18.61 discrepancy — resolved

- **$18.51 HAS a basis.** It is the classic floor-pivot **S1 computed from the Thu 2026-11-12 bar** (H $20.28, L $18.43, C $19.48 → P = 19.397, S1 = 2P − H = **18.513**). It was the S1 in force for Fri Nov 13, the day IREN closed at $18.17 below it — which is why the plan, the pre-close cron, and the dashboard all call it "S1". Its flaw is not invention, it is **freezing**: a one-day pivot has been carried as a fixed level for five sessions. The engine's current S1 (Nov 17 bar) is $15.12.
- **$18.61 has NO basis found.** No IREN daily open/high/low/close in the last year equals 18.61, and no classic pivot from any session in the last year computes to it. It exists only in `iren-level-alerts.sh` (in both the `LEVELS` list and the duplicated nearest-fixed list). It is 10 cents above the traceable 18.51 and appears to be a transcription error that has been polled as a live "support" ever since.
- **Correction:** delete 18.61 from the hook. If a fixed S1 line is kept at all, it is 18.51, labelled "S1 from the 2026-11-12 bar, frozen 2026-11-13" — but the doctrine fix is to use the rolling computed S1 from `zones_trendlines.json` instead of any frozen pivot.

---

## 3. IREN levels — location by location

### 3a. `~/hooks/scripts/iren-level-alerts.sh` — fixed `LEVELS` list (plus the same list duplicated in the nearest-fixed block)

| Level | Basis recorded in script | Basis found by audit | Engine support | Proposed correction |
|---|---|---|---|---|
| support 18.61 | "Fixed key levels from the Nov 7 research" | **None** — no OHLC match, no pivot match in 1y (see §2) | No | **REMOVE.** Replace with rolling S1 from zones file (15.12 as of Nov 17 bar); if a frozen line must stay, use 18.51 with its provenance labelled |
| support 17.50 | none | Classic **S2 from the 2026-11-10 bar** (= 17.503) — a computed pivot, frozen since ~Nov 11; no OHLC print and no zone at 17.50 | No | **REMOVE as a fixed level**; use rolling S2 from zones file |
| support 17.16 | none | **Nov 5, 2026 daily low, exactly** (that day: L $17.16). Zones-validation (2026-11-09) also found it 0.06 from the Aug 20, 2025 swing low ($17.22) | No zone (single unconfirmed extreme in the 1y window — the engine emits no zone for it) | **KEEP, restated with provenance:** "swing extreme $17.16, 1 touch, 2026-11-05 low" — a dated printed extreme, not a zone |
| support 15.23 | none | **None in the live engine and none in 1y bars/pivots.** No daily low in the last 6 months equals 15.23 (recent lows: Nov 17 $15.17, Nov 18 $14.98). The only basis anywhere is deep-history: the full-history zone study (zones-validation, 2026-11-09) puts 15.23 **inside a genuine cluster zone [14.95–16.09], 6 touches** — a window the live 1y engine does not contain. (Nov 18's close printed $15.225 ≈ 15.23; that is today's print, not a basis.) | **No — support_zones is EMPTY** | **RESTATED as a zone or replaced:** either zone **14.95–16.09 (6 touches, full-history construction, per zones-validation 2026-11-09)** with the wider window adopted into the engine, or the rolling computed pivots **S1 15.12 / S2 14.44** (Nov 17 bar). The bare single 15.23 must not be a decision trigger |
| pivot 20.14 | none | Classic **pivot P from the 2026-11-10 bar** (= 20.143) — computed pivot, frozen since ~Nov 11 | No (engine P is now 15.85) | **REMOVE as fixed**; use rolling P from zones file |
| r1 21.26 | none | Classic **R1 from the 2026-11-10 bar** (= 21.257) — computed pivot, frozen | No (engine R1 is now 16.53) | **REMOVE as fixed**; use rolling R1 from zones file |
| pivot 23.34 | none | **None found anywhere** — no OHLC match, no classic-pivot match in 1y, and zones-validation found it "absent in every window at any setting" (1y, 2y, full daily, weekly) | No | **REMOVE.** No replacement zone exists between price and 28.88 in the engine. Note this value is also hardcoded in the script's closing-window (`> 23.34`) and first-hour logic, and in the plan and dashboard — all inherit the flaw |
| breakeven 24.28 | none | Position-derived: break-even of the IREN position **Ani exited on 2026-11-11**. The hook's own prompt says "$24.28 … retired, do not use it" — yet the script still polls it as a level and still lists it in nearest-fixed | No | **REMOVE from the script** (the prompt already retired it; the code never caught up) |
| resistance 24.50 | none | **None found anywhere** — same verdict as 23.34 in zones-validation: absent in every window at any setting; no OHLC or pivot match | No | **REMOVE.** Nearest engine resistance is 28.88 (1 touch) |
| resistance 27.59 | none | Weak: classic R2 from the 2026-10-22 bar (= 27.587), and 0.71 from the Oct 28 swing high. No zone at 27.59 | No — engine has 28.88 (1 touch) | **REPLACE with 28.88** — swing extreme, 1 touch, 2026-10-28 high; engine resistance zone 28.88–28.88 |
| resistance 30.68 | none | **No exact basis** — no OHLC or pivot match; zones-validation found only a nearby single-touch swing point at 30.76 | No | **REPLACE with 30.76 (single-touch swing extreme, per zones-validation) or REMOVE** |
| ema21, ema50 | computed live in-script from 6mo daily closes | Computed fresh every poll ✓ | n/a | Keep — context only, never triggers (Ani's doctrine, already honoured) |

Also in this script, by design and **sound**: prior-day high/low (computed fresh from the last completed session), and the trendline value read live from `zones_trendlines.json` (silent while the line is broken). No correction.

### 3b. Hook prompt — `~/hooks/definitions/iren-level-alerts.json`

Repeats, as the operative alert levels: supports **17.16, 15.23**; above: **~19.51, 20.14, R1 21.26, 23.34, 24.50, 27.59, 30.68**; decision language keyed to closes below **$18.51** and below **$15.23**. Every verdict from §3a applies. One prompt-only level:

| Level | Basis found | Proposed correction |
|---|---|---|
| ~19.51 "a close above cancels the trim logic" | It was the **descending trendline's value at the Fri 2026-11-13 close** (daily log, 2026-11-15) — a computed, *moving* value frozen into a constant. The trendline is now marked **BROKEN** (break 2026-11-11) in the engine, so the cancel-line's own source no longer exists as an active line | **REMOVE the fixed number.** Either key the cancel to the live trendline value from the zones file while a line is active, or drop the cancel-line until a new active trendline exists |

### 3c. Plan file — `files/iren-plan-2026-11-16-week.md`

| Level | Basis | Verdict / correction |
|---|---|---|
| $18.51 decision level (Fri close $18.17 below it → TRIM 15%) | Classic S1 from the 2026-11-12 bar (§2) | Basis exists; label it as that dated pivot, or supersede with rolling S1 |
| ~$19.51 cancel | Trendline value at Nov 13 close, frozen | See §3b — remove the fixed number |
| Supports $17.50, $17.16, then $15.23 | §3a | 17.50 frozen S2 → remove; 17.16 keep as dated extreme; 15.23 restate as zone/pivots |
| $22.46 "break-even" in the rally zone | **Ani's current blended cost basis** (10,000 sh @ $22.46, Plaid-verified) | Grounded — but it is a position fact, not a market level. Keep, labelled "her basis", never as resistance |
| $23.34 pivot; $24.50 resistance; "$22.00–$24.50 zone" | None (§3a) | Remove both; the "sell-into-strength zone" built on them has no structural basis — the next engine resistance above is 28.88 |
| Weekly EMA200 $24.08 | Computed weekly EMA200 (dashboard/notes convention) | Computed value, context only — keep as context, never a trigger |
| ~$29 / $28.88 LH "only structural trend change" | **2026-10-28 swing high, exactly**; engine resistance zone 28.88–28.88, 1 touch | **KEEP** — provenance: swing extreme $28.88, 1 touch, 2026-10-28 |

### 3d. Other IREN hooks

- `iren-target-21.sh` — **$21.00**: Ani's own stated first sell target (set 2026-11-17, "let me know when IREN hits $21"). User-set value, grounded by her instruction. Keep, labelled as her target (it sits just under the old R1 21.26, which is itself a frozen pivot — the target does not depend on it).
- `iren-vwap-fade-alerts.sh` — **no fixed levels**: prior-day high, prior-day low, and prior-day EMA21, all computed fresh from daily bars each run. **Passes the doctrine as-is.**

### 3e. Cron bodies (IREN references)

- **Pre-close decision check** — its standing-rule example reads "close below **$18.51 (S1)** → TRIM 15%". The (S1) label is accurate for the Nov 12 bar (§2), and the body does instruct reading the latest note's levels — but the frozen example is what gets quoted. Correction: drop the numeric example or date it.
- **EOD note (§2)** — reads "saved pivot, break-even from tonight's Plaid cost basis, supports/resistances, and the ACTIVE descending trendline" from the plan + zones files. It inherits every plan-file verdict above; it also already states zones are display context only (tests #39/#40) while the plan/hook/dashboard still treat the saved singles as triggers — an internal inconsistency worth resolving when the corrections are applied.
- **Pre-market check** — explicitly warns against reusing the old IREN anchors $23.34 / $24.28 ✓, and directs scenario levels to `zones_trendlines.json` ✓. No IREN correction needed there.

---

## 4. QQQ levels — location by location

### 4a. `~/hooks/scripts/qqq-level-alerts.sh` — fixed `LEVELS` list

The script header honestly dates them: "Key levels, Fri Nov 6 close $656.10 — support $647.05 Nov 5 low, pivot $658.21, resistance $662.41, 200-day $680.89, bear level $608". They were computed once, on Nov 6–7, and frozen.

| Level | Basis found by audit | Engine support | Proposed correction |
|---|---|---|---|
| support 647.05 | **Nov 5, 2026 daily low AND close ($647.05)** | **Yes** — engine support zone 647.05–647.05, **1 touch**, last touch 2026-11-05 | **KEEP, restated:** zone 647.05–647.05, 1 touch (2026-11-05 extreme). Note the engine's current S1 is 647.94 — nearly the same place, computed fresh |
| pivot 658.21 | Classic **pivot P from the 2026-11-06 bar** (= 658.203) — computed pivot for Nov 7's session, frozen since | No — engine P (Nov 17 bar) is 655.65 | **REMOVE as fixed**; use rolling P from zones file |
| resistance 662.41 | Classic **R1 from the 2026-11-06 bar** (= 662.417) — computed pivot, frozen | No — engine R1 is now 664.66 | **REMOVE as fixed**; use rolling R1 from zones file |
| 200-day 680.89 | **SMA200 at the 2026-11-06 close — verified exactly (680.89)**. A computed average, frozen: SMA200 at the Nov 17 close is **682.59** | n/a (average, not a zone) | **Compute live** (the script already computes EMAs live each poll; add SMA200 the same way) or update the constant on a stated cadence with its date |
| bear 608 | No basis recorded anywhere (rules-audit 2026-11-09 said the same). It does sit **inside** the engine's 6-touch support zone | Partial — inside zone **591.33–610.15, 6 touches**, last touch 2026-03-09 | **REPLACE with the zone 591.33–610.15 (6 touches)**; the bare 608 single goes |
| ema21, ema50 | Computed live ✓ | n/a | Keep — context only |

### 4b. QQQ hook prompt, pre-market cron, macro cron

- `~/hooks/definitions/qqq-level-alerts.json` repeats 647.05 / 658.21 / 662.41 / 680.89 / 608 as "the triggers" — §4a verdicts apply.
- **Pre-market cron** names "the saved pivot ($658.21) and the 200-day ($680.89)" as the levels that matter — both frozen Nov 6 values (§4a). Correction: read P and SMA200 fresh (zones file carries P; SMA200 computed).
- **Macro-release cron** cites "200-day 680.89 / pivot 658.21" as examples with a "use live values, not stale ones" instruction — the examples themselves are the stale values. Correction: remove the numbers from the example or date them.

---

## 5. Stock dashboard — level sources

The dashboard draws user-saved levels for IREN/QQQ from `ticker_settings` (server `actions.ts` seed, live rows in `app.db`); every other name gets **computed** pivot / R1 / S1 / 20-day high-low levels (per `client/src/App.tsx`), which pass the doctrine. The saved rows do not:

### Live `ticker_settings` (app.db, read 2026-11-18)
- **IREN:** Break-even **22.46** ✓ (her basis — grounded, position fact) · Pivot **23.34** ✗ no basis → REMOVE · Resistance **24.50** ✗ no basis → REMOVE · Support S1 **18.51** — true provenance (S1, Nov 12 bar) but frozen; also note the client code treats the *highest* saved support as "IREN's operative trim line" for the scenario grid, so this stale S1 is still presented as the operative line while price is $5 below it → replace with rolling S1 or remove · Support **17.16** ✓ dated extreme (Nov 5 low) → keep with provenance · Support 2 **15.23** ✗ bare single, no live-engine basis → restate as zone 14.95–16.09 (6 touches, full-history) or rolling S1/S2.
  - The settings note also carries the rule text "close < $18.51 w/ vol → trim 15%" — frozen with the level.
- **QQQ:** Pivot 658.21, Resistance 662.41, 200-day 680.89, Support 647.05, Bear level 608 — identical to §4a, identical corrections.
- **VIX:** "VIX ref (Nov 6 close) 25.64" — a reference value **labelled with its own date** in the label. Acceptable as a labelled reference; flag only that it is 12 days stale.

### Seed in `server/src/actions.ts` (first-run only, superseded by the live DB but still wrong if ever re-seeded)
IREN seed carries **Break-even 24.28** (the retired, exited position's basis), Pivot 23.34, Resistance 24.50, Support 17.16, Support 2 15.23 — including two no-basis levels and the retired break-even. Correction: align the seed with whatever corrected set is adopted, so a fresh install cannot resurrect 24.28 / 23.34 / 24.50.

---

## 6. Summary of verdicts

**Distinct levels audited: 23** (IREN 17, QQQ 5, VIX 1), appearing in 8 locations (2 hook scripts, 2 hook prompts, plan file, 3 cron bodies, dashboard seed + live DB).

| Verdict | Count | Levels |
|---|---|---|
| **No basis found — REMOVE** | 4 | IREN **23.34**, IREN **24.50**, IREN **18.61** (the hook's wrong twin of 18.51), QQQ **608** as a bare single (zone replacement exists) |
| **No basis in the live engine — restate as a zone or rolling pivot** | 1 | IREN **15.23** (basis exists only in the full-history study: zone 14.95–16.09, 6 touches; live engine support list is empty) |
| **Retired but still live in code** | 1 | IREN **24.28** (exited position's break-even; prompt retired it, the hook script and dashboard seed still carry it) |
| **Real basis, but a one-day computed value frozen as a constant** | 8 | IREN 18.51 (S1, Nov 12 bar), 17.50 (S2, Nov 10 bar), 20.14 (P, Nov 10 bar), 21.26 (R1, Nov 10 bar), ~19.51 (trendline value, Nov 13 — and its trendline is now broken); QQQ 658.21 (P, Nov 6 bar), 662.41 (R1, Nov 6 bar), 680.89 (SMA200 at Nov 6; now 682.59) |
| **Weak / near-miss — replace with the traced extreme** | 2 | IREN 27.59 → 28.88 (1 touch); IREN 30.68 → 30.76 (1 touch) or remove |
| **Grounded — keep (with provenance stated)** | 7 | IREN 17.16 (Nov 5, 2026 low, 1 touch), 28.88 (Oct 28, 2026 high, 1 touch, engine zone), 22.46 (her current basis — position fact), 21.00 (Ani's own sell target), 24.08 weekly EMA200 (computed, context only); QQQ 647.05 (engine zone, 1 touch); VIX 25.64 (date-labelled reference) |

**Worst offenders, in order:**
1. **$15.23 (IREN)** — the level that triggered a full day of decision alerts on 2026-11-18, present in the hook script, hook prompt, plan, and dashboard, with **no basis in the live zone engine (IREN support_zones is empty)** and no matching bar or pivot in a year of data. Its only support is a full-history cluster zone the live engine doesn't run.
2. **$23.34 (IREN)** — called a "pivot" everywhere and hardcoded into the hook's closing-window and first-hour decision logic, the plan's rally framework, and the dashboard — and it appears in **no** price record: no bar, no pivot computation, no zone in any history window tested.
3. **$24.28 (IREN)** — a dead position's break-even that the system itself retired in prose on Nov 17, yet it is **still polled as a live level** by the hook script and still sits in the dashboard seed.
4. **$18.61 vs $18.51** — the hook polls 18.61, which traces to nothing; every other surface uses 18.51, which traces to the Nov 12 bar's S1. The two halves of the system disagreed about the trim line by 10 cents, and the wrong one was in the code.
5. **$24.50 (IREN)** — paired with 23.34 as the "sell-into-strength zone" in the plan and dashboard; no basis in any window.

**The systemic fix (proposal, not applied):** no fixed dollar level should live in a script, prompt, plan, or dashboard row unless it carries its provenance inline (zone lo–hi + touches + window, or "pivot S1 from YYYY-MM-DD bar", or "her basis", or "her target"). Everything else should be read at run time from `zones_trendlines.json` — rolling pivots, live SMA200, live trendline value — the way the EMAs and prior-day high/low already are. Two engine gaps must close for that to work for IREN: the 1y window produces **no support zones at all** in a fast fall (the full-history window does — [14.95–16.09], 6 touches), and single unconfirmed extremes like the Nov 5 low never become zones, so dated extremes need a stated home too.
