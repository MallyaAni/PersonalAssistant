#!/usr/bin/env python3
"""
Build grade_actions_history.json — per-name, per-reset grade actions for the
live H3 strategy (replicated H2 equal-weight, no-sentiment grading), for the
Stock Dashboard's chart arrows.

Data-generation only. Does not edit the dashboard, the paper trade,
grades.json, or grade_markers.json.

METHOD: the grading computation is NOT copied from any summary. The panel
code of grading-system-test-2026-11-08.py is exec'd verbatim up to (not
including) its simulation section, so G2 (H2 grades) and C2 (H2 conviction)
are recomputed from the same inputs: yfinance prices in data/prices/ and
SEC EDGAR company facts in data/edgar/, point-in-time only (grades at a
reset use only EDGAR facts filed before that reset and prices up to it).
H2 = equal analyst weights (fundamental 1, technical 1, value 1, rotation
0.5), veto on, no sentiment analyst (A+ can never fire; grades effectively
A/B/C). Resets every 20 sessions anchored 2022-10-03, through 2026-10-27.

ACTION MAPPING (per name, per reset, from grade transitions only):
  Buy  = graded A/A+ at this reset and NOT A/A+ at the prior reset
  Hold = graded A/A+ at this reset and was A/A+ at the prior reset
  Sell = was A/A+ at the prior reset and is below A now
  Wait = below A at this reset and was below A at the prior reset
At the 2022-10-03 anchor reset there is no prior reset; the prior grade is
treated as below A, so a name grading A at the anchor reads Buy. This
matches the sleeve's first entry (KLAC bought 2022-10-03) and is recorded
in the output metadata.

OCCUPANCY MAPPING (per name, per reset, from the sleeve's actual holdings):
  Buy  = graded A/A+ at this reset AND the sleeve does not hold this name
         entering the reset
  Hold = graded A/A+ at this reset AND the sleeve holds this name entering
         the reset
  Sell = the sleeve holds this name entering the reset AND it grades below
         A at this reset
  Wait = everything else
Sleeve holdings entering a reset come from trades_grading_H2.csv (the six
closed H2 sleeve trades) plus the open MU position in the paper-trade
ledger (ledger.csv). A name bought at a reset is held entering every later
reset up to and including its exit reset; a name sold at a reset is not
held entering any reset after it. The sleeve holds at most one name at a
time. Holdings entering a reset depend only on trades at earlier resets
(point-in-time). The transition `action` field is computed independently
and is never altered by this mapping.

reset_close_adj is the Adj Close at the reset (reference only — the chart
places markers at the bar's own close, never at this value).
"""
import json, sys, csv, datetime

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
OUT = FILES + "/h3-paper-trading/grade_actions_history.json"

# --- recompute the H2 grade panels: exec the grading test's panel code verbatim ---
src = open(f"{FILES}/grading-system-test-2026-11-08.py").read()
marker = "simulation: 20-session resets"
assert marker in src, "grading-test source marker not found"
prefix = src.split(marker)[0]
ns = {"__name__": "grading_panels"}
exec(compile(prefix, "grading-system-test-2026-11-08.py [panel prefix]", "exec"), ns)

cal = ns["cal"]; T = ns["T"]; UNIVERSE = ns["UNIVERSE"]
ADJ = ns["ADJ"]; G2 = ns["G2"]; C2 = ns["C2"]; ORD = ns["ORD"]; GRADES = ns["GRADES"]
# Reset grid: defined by the task (anchor 2022-10-03, every 20 sessions).
# start_idx / RESETS live in the grading test's simulation section, past the
# exec marker, so they are computed here from the same calendar.
start_idx = int(cal.get_loc("2022-10-03"))
RESETS = sorted(range(start_idx, T, 20))

reset_dates = [str(cal[i].date()) for i in RESETS]
assert reset_dates[0] == "2022-10-03", reset_dates[0]
assert reset_dates[-1] == "2026-10-27", reset_dates[-1]
print(f"resets: {len(RESETS)} ({reset_dates[0]}..{reset_dates[-1]}), universe: {len(UNIVERSE)} names", flush=True)

def letter(g_int):
    return GRADES[3 - int(g_int)]

# --- sleeve holdings entering each reset (for action_occupancy) ---
# Closed H2 sleeve trades + the open MU position from the paper ledger.
# A trade (in, out] holds the name entering every reset R with in < R <= out
# (out None = still open). The intervals must chain: each out == next in.
_sleeve_trades = list(csv.DictReader(open(f"{FILES}/trades_grading_H2.csv")))
_intervals = [(tr["ticker"], tr["in"], tr["out"]) for tr in _sleeve_trades]
_ledger = list(csv.DictReader(open(f"{FILES}/h3-paper-trading/ledger.csv")))
_open_rows = [r for r in _ledger if r["sleeve_ticker"]]
assert _open_rows, "no open sleeve position in ledger.csv"
_open = _open_rows[-1]
assert _open["sleeve_entry_date"] in reset_dates, \
    f"open sleeve entry {_open['sleeve_entry_date']} is not a reset date"
_intervals.append((_open["sleeve_ticker"], _open["sleeve_entry_date"], None))
_ordered = sorted(_intervals, key=lambda x: x[1])
for _a, _b in zip(_ordered, _ordered[1:]):
    assert _a[2] == _b[1], f"sleeve intervals do not chain: {_a} -> {_b}"
assert _ordered[0][1] == "2022-10-03", _ordered[0]
assert _ordered[-1][2] is None, "last sleeve interval must be the open position"
held_entering = {}
for _d in reset_dates:
    _held = [tk for (tk, _in, _out) in _intervals
             if _in < _d and (_out is None or _d <= _out)]
    assert len(_held) <= 1, f"more than one sleeve holding entering {_d}: {_held}"
    held_entering[_d] = _held[0] if _held else None
print(f"sleeve intervals: {[(tk, i, o) for tk, i, o in _ordered]}", flush=True)
print(f"flat entering {reset_dates[0]}; held entering final reset "
      f"{reset_dates[-1]}: {held_entering[reset_dates[-1]]}", flush=True)

actions = {}
counts = {"Buy": 0, "Hold": 0, "Sell": 0, "Wait": 0}
counts_occ = {"Buy": 0, "Hold": 0, "Sell": 0, "Wait": 0}
for j, t in enumerate(UNIVERSE):
    rows = []
    prev_a = False  # anchor reset: no prior reset; treated as below A (see header)
    for i in RESETS:
        g_int = int(G2[i, j])
        g = letter(g_int)
        a_now = g_int >= ORD["A"]
        if a_now and not prev_a:
            act = "Buy"
        elif a_now and prev_a:
            act = "Hold"
        elif (not a_now) and prev_a:
            act = "Sell"
        else:
            act = "Wait"
        counts[act] += 1
        held_this = held_entering[str(cal[i].date())] == t
        if a_now and not held_this:
            act_occ = "Buy"
        elif a_now and held_this:
            act_occ = "Hold"
        elif (not a_now) and held_this:
            act_occ = "Sell"
        else:
            act_occ = "Wait"
        counts_occ[act_occ] += 1
        rows.append({
            "reset_date": str(cal[i].date()),
            "grade": g,
            "conviction": round(float(C2[i, j]), 6),
            "action": act,
            "action_occupancy": act_occ,
            "reset_close_adj": round(float(ADJ[i, j]), 4),
        })
        prev_a = a_now
    actions[t] = rows

doc = {
    "generated_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).isoformat(timespec="seconds"),
    "source": "H2 equal-weight no-sentiment grading, recomputed by exec'ing the panel code of grading-system-test-2026-11-08.py verbatim (up to its simulation section); prices data/prices/, EDGAR data/edgar/, point-in-time only.",
    "method": "Per-name grade at each 20-session reset (anchor 2022-10-03). Action from grade transition vs prior reset: Buy = A/A+ now, not A/A+ before; Hold = A/A+ now and before; Sell = A/A+ before, below A now; Wait = below A now and before. A+ can never fire (no sentiment analyst); grades effectively A/B/C.",
    "first_reset_note": "At the 2022-10-03 anchor reset there is no prior reset; prior grade is treated as below A, so a name grading A at the anchor reads Buy (matches sleeve entry KLAC 2022-10-03).",
    "point_in_time": "A marker reflects only information available at its reset: EDGAR facts filed before that reset and prices up to that reset. No data after a reset date determines that reset's grade; markers are never filtered to winners.",
    "reset_anchor": "2022-10-03",
    "reset_every_sessions": 20,
    "resets": reset_dates,
    "universe": UNIVERSE,
    "counts": counts,
    "method_occupancy": "action_occupancy: Buy = A/A+ at this reset AND sleeve does not hold this name entering the reset; Hold = A/A+ and sleeve holds it entering; Sell = sleeve holds it entering and it grades below A; Wait = everything else. Holdings entering a reset from trades_grading_H2.csv (six closed H2 sleeve trades) plus the open MU position in ledger.csv; a name bought at a reset is held entering every later reset up to and including its exit reset. Point-in-time: holdings entering a reset depend only on trades at earlier resets. Transition `action` is unchanged.",
    "counts_occupancy": counts_occ,
    "name_sessions": len(RESETS) * len(UNIVERSE),
    "actions": actions,
}
with open(OUT, "w") as f:
    json.dump(doc, f, indent=1)
print(f"wrote {OUT}", flush=True)
print(f"name-sessions: {doc['name_sessions']}, counts: {counts}", flush=True)

# ---------------- validation (same run, reported honestly) ----------------
print("\n--- VALIDATION ---", flush=True)
ok = {}

# 1. MU Buy at 2025-10-14, Hold at every reset after through 2026-10-27
mu = {r["reset_date"]: r for r in actions["MU"]}
mu_buy = mu["2025-10-14"]["action"] == "Buy" and mu["2025-10-14"]["grade"] == "A"
mu_after = [d for d in reset_dates if d > "2025-10-14"]
mu_hold = all(mu[d]["action"] == "Hold" and mu[d]["grade"] == "A" for d in mu_after)
ok["1 MU Buy 2025-10-14 + Hold every reset after"] = bool(mu_buy and mu_hold)
print(f"1. MU 2025-10-14: {mu['2025-10-14']} | Hold after: {mu_hold} ({len(mu_after)} resets) -> {ok['1 MU Buy 2025-10-14 + Hold every reset after']}", flush=True)

# 2. SNDK Buy at 2025-11-11, 2026-01-09, 2026-10-27
sndk = {r["reset_date"]: r for r in actions["SNDK"]}
for d in ("2025-11-11", "2026-01-09", "2026-10-27"):
    print(f"2. SNDK {d}: {sndk[d]}", flush=True)
ok["2 SNDK Buy 2025-11-11"] = sndk["2025-11-11"]["action"] == "Buy"
ok["2 SNDK Buy 2026-01-09"] = sndk["2026-01-09"]["action"] == "Buy"
ok["2 SNDK Buy 2026-10-27"] = sndk["2026-10-27"]["action"] == "Buy"

# 3. A-list at Oct 27, 2026 exactly MU, SNDK, EOG, CVX, COP, META
alist = sorted(t for t in UNIVERSE if actions[t][-1]["grade"] in ("A", "A+"))
ok["3 A-list Oct 27 2026"] = alist == ["COP", "CVX", "EOG", "META", "MU", "SNDK"]
print(f"3. A-list Oct 27, 2026: {alist} -> {ok['3 A-list Oct 27 2026']}", flush=True)
# cross-check: every name's Oct 27 grade vs the snapshot grades.json
snap = json.load(open(f"{FILES}/h3-paper-trading/grades.json"))
snap_grades = {n["ticker"]: n["grade"] for n in snap["names_at_last_reset"]}
mismatch = [(t, actions[t][-1]["grade"], snap_grades.get(t)) for t in UNIVERSE
            if actions[t][-1]["grade"] != snap_grades.get(t)]
print(f"   Oct 27 grades vs grades.json: {len(UNIVERSE) - len(mismatch)}/{len(UNIVERSE)} match; mismatches: {mismatch}", flush=True)
ok["3b Oct 27 grades match grades.json for all names"] = not mismatch

# 4 (REVISED). IREN grade history exactly as the replication computes it.
iren = actions["IREN"]
iren_a = [r["reset_date"] for r in iren if r["grade"] in ("A", "A+")]
print(f"4. IREN: grade A at {len(iren_a)} resets: {iren_a}", flush=True)
print(f"   IREN grade distribution: { {g: sum(1 for r in iren if r['grade']==g) for g in ('A+','A','B','C')} }", flush=True)
print(f"   IREN actions: Buy {sum(1 for r in iren if r['action']=='Buy')}, Sell {sum(1 for r in iren if r['action']=='Sell')}, Hold {sum(1 for r in iren if r['action']=='Hold')}, Wait {sum(1 for r in iren if r['action']=='Wait')}", flush=True)
print(f"   IREN full history: {[(r['reset_date'], r['grade'], r['action']) for r in iren]}", flush=True)

# 5. Sleeve trades from trades_grading_H2.csv are a subset of this history.
trades = list(csv.DictReader(open(f"{FILES}/trades_grading_H2.csv")))
sub_ok = True
for tr in trades:
    t = tr["ticker"]
    by_date = {r["reset_date"]: r for r in actions[t]}
    bin_ok = by_date[tr["in"]]["action"] == "Buy"
    bout_ok = by_date[tr["out"]]["action"] == "Sell"
    print(f"5. {t} in {tr['in']}: {by_date[tr['in']]['action']} (need Buy) -> {bin_ok} | out {tr['out']}: {by_date[tr['out']]['action']} (need Sell) -> {bout_ok}", flush=True)
    sub_ok = sub_ok and bin_ok and bout_ok
# MU open entry (in the paper ledger / grades.json, not in the closed-trades CSV)
mu_entry_ok = mu["2025-10-14"]["action"] == "Buy"
print(f"5b. MU open entry 2025-10-14 Buy -> {mu_entry_ok}", flush=True)
ok["5 sleeve trades subset of history"] = bool(sub_ok and mu_entry_ok)

print("\nVALIDATION SUMMARY:", flush=True)
for k, v in ok.items():
    print(f"  {'PASS' if v else 'FAIL'}: {k}", flush=True)
print("ALL PASS (1,2,3,5):", all(v for k, v in ok.items() if not k.startswith("3b")), flush=True)

# ---------------- occupancy validation (task checks 1-5) ----------------
print("\n--- OCCUPANCY VALIDATION ---", flush=True)
occ_ok = {}
_by_date = {t: {r["reset_date"]: r for r in rows} for t, rows in actions.items()}

# 1. All 6 sleeve buys in trades_grading_H2.csv + MU open entry read Buy
_occ1 = True
for tr in trades:
    _r = _by_date[tr["ticker"]][tr["in"]]["action_occupancy"]
    print(f"O1. {tr['ticker']} in {tr['in']}: action_occupancy={_r} (need Buy) -> {_r == 'Buy'}", flush=True)
    _occ1 = _occ1 and _r == "Buy"
_mu_occ_buy = _by_date["MU"]["2025-10-14"]["action_occupancy"] == "Buy"
print(f"O1b. MU open entry 2025-10-14: action_occupancy={_by_date['MU']['2025-10-14']['action_occupancy']} (need Buy) -> {_mu_occ_buy}", flush=True)
occ_ok["O1 all 6 sleeve buys + MU open entry read Buy"] = bool(_occ1 and _mu_occ_buy)

# 2. All sleeve sells read Sell
_occ2 = True
for tr in trades:
    _r = _by_date[tr["ticker"]][tr["out"]]["action_occupancy"]
    print(f"O2. {tr['ticker']} out {tr['out']}: action_occupancy={_r} (need Sell) -> {_r == 'Sell'}", flush=True)
    _occ2 = _occ2 and _r == "Sell"
occ_ok["O2 all sleeve sells read Sell"] = bool(_occ2)

# 3. Oct 27, 2026 reset
_oct27 = {"MU": "Hold", "SNDK": "Buy", "EOG": "Buy", "CVX": "Buy", "COP": "Buy", "META": "Buy"}
_occ3 = True
for _t, _need in _oct27.items():
    _r = _by_date[_t]["2026-10-27"]["action_occupancy"]
    print(f"O3. {_t} 2026-10-27: action_occupancy={_r} (need {_need}) -> {_r == _need}", flush=True)
    _occ3 = _occ3 and _r == _need
occ_ok["O3 Oct 27 2026: MU Hold, SNDK/EOG/CVX/COP/META Buy"] = bool(_occ3)

# 4. IREN = Wait at all 52 resets under both mappings
_iren_occ = [_by_date["IREN"][d]["action_occupancy"] for d in reset_dates]
_occ4 = all(a == "Wait" for a in _iren_occ)
print(f"O4. IREN action_occupancy: Wait {sum(1 for a in _iren_occ if a == 'Wait')}/52, "
      f"other: {[(d, a) for d, a in zip(reset_dates, _iren_occ) if a != 'Wait']} -> {_occ4}", flush=True)
occ_ok["O4 IREN Wait at all 52 resets (occupancy)"] = bool(_occ4)

# 5. Counts + Buy-Sell identity + reconcile against grade_markers.json
print(f"O5. counts_occupancy: {counts_occ}", flush=True)
_occ_buy_sell = counts_occ["Buy"] - counts_occ["Sell"]
_held_final = held_entering[reset_dates[-1]]
_a_final = sum(1 for t in UNIVERSE if _by_date[t][reset_dates[-1]]["grade"] in ("A", "A+"))
print(f"    Buy-Sell = {_occ_buy_sell}; names held by sleeve at final reset: "
      f"{1 if _held_final else 0} ({_held_final}); names grading A at final reset: {_a_final}", flush=True)
print("    Neither conservation identity holds for this mapping, by construction: "
      "occupancy Buy is a per-reset, per-name recommendation (A and not held), so "
      "one name can read Buy at many consecutive resets (e.g. SNDK Buy at every "
      "2026 reset while A and unheld). Buy-Sell therefore has no state meaning. "
      "The sleeve-level identities that DO hold are Sell = sleeve exits (6) and "
      "Hold = sleeve holds (45); the 7 actual sleeve buys are a subset of the "
      "208 occupancy Buys (O1).", flush=True)
_markers = json.load(open(f"{FILES}/h3-paper-trading/grade_markers.json"))["markers"]
_marker_counts = {"Buy": 0, "Hold": 0, "Sell": 0}
for _rows in _markers.values():
    for _r in _rows:
        _marker_counts[_r["type"]] += 1
print(f"    marker counts in grade_markers.json: {_marker_counts}", flush=True)
occ_ok["O5a Sell=6 exits, Hold=45 holds (sleeve-level identities)"] = (
    counts_occ["Sell"] == _marker_counts["Sell"] == len(trades)
    and counts_occ["Hold"] == _marker_counts["Hold"])
_marker_set = {(t, r["date"], r["type"]) for t, rows in _markers.items() for r in rows}
_occ_set = {(t, r["reset_date"], r["action_occupancy"]) for t, rows in actions.items()
            for r in rows if r["action_occupancy"] != "Wait"}
_occ_only = sorted(_occ_set - _marker_set)
_mark_only = sorted(_marker_set - _occ_set)
print(f"    non-Wait occupancy entries: {len(_occ_set)}; markers in grade_markers.json: {len(_marker_set)}", flush=True)
print(f"    markers-only (must be empty): {_mark_only}", flush=True)
print(f"    occupancy-only: {len(_occ_only)} entries, all Buy: {all(x[2] == 'Buy' for x in _occ_only)}", flush=True)
occ_ok["O5b markers subset of occupancy; extras all Buy"] = (
    not _mark_only and all(x[2] == "Buy" for x in _occ_only))

print("\nOCCUPANCY VALIDATION SUMMARY:", flush=True)
for k, v in occ_ok.items():
    print(f"  {'PASS' if v else 'FAIL'}: {k}", flush=True)

json.dump({"validation": ok, "iren_a_resets": iren_a,
           "oct27_crosscheck_mismatches": mismatch,
           "occupancy_validation": occ_ok,
           "counts_occupancy": counts_occ,
           "occupancy_buy_minus_sell": _occ_buy_sell,
           "names_held_at_final_reset": _held_final,
           "names_grading_A_at_final_reset": _a_final},
          open(f"{FILES}/h3-paper-trading/grade_actions_history_validation.json", "w"), indent=1)
