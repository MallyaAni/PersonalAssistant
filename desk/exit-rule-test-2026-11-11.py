#!/usr/bin/env python3
"""Test #60 — exit rule: grade-drop exit with a price floor vs standing
price exits. PRE-REGISTERED in experiment-register.md
("Pre-registration — #60", 2026-11-11) BEFORE this script was run.
Ani directed the sell-side question be settled by backtest, not forward
waiting (2026-11-11 voice).

DATA HONESTY (registered): the Desk history is its "Recalculated grade"
point-in-time replay under current rules (history vintage asof
2026-11-04), NOT as-published-at-the-time grades. This test is evidence
about the DESIGN on recalculated inputs, one notch below true
out-of-sample.

DESIGN (from the registration):
- Populations: PRIMARY = the 234 baseline (ungated) trendline entries
  from test #57 (desk-gate-backtest/baseline_episodes.csv); SECONDARY
  (reported, not the verdict population) = the 23 Arm A gated entries
  (armA_episodes.csv). Entries, prices (local close_adj from
  h3-paper-trading/grade_actions_daily.json), window
  2022-10-03 -> 2026-11-04 identical to #57. ONLY the exit rule varies.
- Grade drop = first panel session strictly after entry whose recorded
  Desk grade is B or C (explicit grades; panel is dense per-session);
  exit executes at that session's close — the first non-null close_adj
  at/after the drop session. This is test #57's grade_drop_version()
  logic, reused verbatim.
- Arms:
  E0 = standing price exit (control, taken from the #57 episode files;
       MUST reproduce #57's baseline stats).
  E1 = pure grade-drop exit; episodes with no drop before window end
       are MARKED at the last close_adj <= cap and INCLUDED in stats
       (never dropped) — per #60 registration, which overrides #57's
       closed-only descriptive convention for the headline stats.
  E2 = FIRST of (grade-drop exit, price exit).
  E3 = grade-drop exit with a hard floor: exit at the grade drop, or at
       the first close >= 15% below the entry price, whichever first;
       episodes where neither fires are marked as in E1.
- Stats (per #60 registration): computed over ALL episodes in the arm
  (closed + marked-open), marked opens contributing their mark return.
  Reported per arm: episodes, closed vs marked-open counts, win rate
  (return > 0), median, mean, sum (pp), worst episode, share of
  episodes worse than -15%, mean sessions held.
- Bars (primary population, per arm vs E0): (1) median > E0 median;
  (2) aggregate sum >= E0 sum; (3) win rate >= E0 win rate; (4) tail:
  worst episode no worse than E0's worst by more than 2pp AND share of
  episodes worse than -15% no higher than E0's. All four = PASS.
- Cross-checks: E0 primary must reproduce #57 baseline (234 closed,
  win 46.2%, median -0.53%, sum +445.6pp). E1 on the secondary
  population, scored under #57's closed-only convention, must reproduce
  #57's descriptive arm (21 closed: win 52.4%, median +2.10%, sum
  +223.7pp; 2 opens marked -21.8% / -40.4%).

Read-only on all live artefacts. Outputs under files/exit-rule-test/.
"""
import json, csv, statistics, os

BASE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(BASE, "exit-rule-test")
os.makedirs(OUTDIR, exist_ok=True)
ACTIONS_SRC = os.path.join(BASE, "h3-paper-trading", "grade_actions_daily.json")
PANEL_SRC = os.path.join(BASE, "repo-grade-ingestion", "incoming",
                         "repo_panel_panel.json")
GD_DIR = os.path.join(BASE, "desk-gate-backtest")
WIN_START, WIN_END = "2022-10-03", "2026-11-04"

# ---------------- local actions: sessions + close_adj -------------------------
_d = json.load(open(ACTIONS_SRC))
SESSIONS = _d["sessions"]
SIDX = {s: i for i, s in enumerate(SESSIONS)}
ACTIONS = _d["actions"]
PXADJ = {(t, r["date"]): r.get("close_adj")
         for t, rows in ACTIONS.items() for r in rows}

# ---------------- Desk panel --------------------------------------------------
_panel = json.load(open(PANEL_SRC))
PANEL_SESSIONS = _panel["sessions"]
PANEL_GRADES = _panel["grades"]
DESK = {}
for t, bydate in PANEL_GRADES.items():
    for dt, cell in bydate.items():
        DESK[(t, dt)] = cell["grade"]
assert _panel["names"] == 94 or len(_panel["names"]) == 94
assert PANEL_SESSIONS[0] == "2015-01-02" and PANEL_SESSIONS[-1] == "2026-11-04"


# ---------------- episode loading (#57 outputs = the fixed entry sets) --------
def load_eps(fname):
    eps = []
    with open(os.path.join(GD_DIR, fname)) as f:
        for row in csv.DictReader(f):
            eps.append({
                "ticker": row["ticker"],
                "entry_date": row["entry_date"],
                "entry_price": float(row["entry_price"]),
                "exit_date": row["exit_date"],
                "exit_price": float(row["exit_price"]),
                "exit_reason": row["exit_reason"],
                "status": row["status"],
                "return_pct": float(row["return_pct"]),
                "sessions_held": int(row["sessions_held"]),
                "entry_desk_grade": row["entry_desk_grade"],
            })
    return eps


# ---------------- exit engines -------------------------------------------------
def grade_drop_exit(t, ep):
    """Verbatim logic of #57's grade_drop_version(): exit at the first
    close after the Desk grade falls below A (panel sessions, explicit
    B/C only); exit price = first non-null close_adj at/after the drop
    session; no drop -> marked OPEN at last close_adj <= cap."""
    entry = ep["entry_date"]
    drop = None
    for s in PANEL_SESSIONS:
        if s <= entry:
            continue
        if s > WIN_END:
            break
        if DESK.get((t, s)) in ("B", "C"):
            drop = s
            break
    if drop is not None:
        xd, xp = None, None
        for s in PANEL_SESSIONS:
            if s < drop:
                continue
            if s > WIN_END:
                break
            v = PXADJ.get((t, s))
            if v is not None:
                xd, xp = s, v
                break
        if xd is not None:
            return {"status": "closed", "exit_date": xd, "exit_price": xp,
                    "drop_date": drop,
                    "return_pct": (xp / ep["entry_price"] - 1) * 100}
    # no drop (or no price at/after it): mark OPEN at last close_adj <= cap
    xd, xp = None, None
    for s in reversed(PANEL_SESSIONS):
        if s > WIN_END or s <= entry:
            continue
        v = PXADJ.get((t, s))
        if v is not None:
            xd, xp = s, v
            break
    return {"status": "marked_open", "exit_date": xd, "exit_price": xp,
            "drop_date": drop,
            "return_pct": (xp / ep["entry_price"] - 1) * 100 if xp else None}


def floor_exit(t, ep):
    """First local session after entry (<= WIN_END) whose close_adj is
    >= 15% below the entry price. Returns (date, price) or None."""
    thresh = ep["entry_price"] * 0.85
    for s in SESSIONS:
        if s <= ep["entry_date"]:
            continue
        if s > WIN_END:
            break
        v = PXADJ.get((t, s))
        if v is not None and v <= thresh:
            return s, v
    return None


def held(entry, exit_date):
    if entry in SIDX and exit_date in SIDX:
        return SIDX[exit_date] - SIDX[entry]
    return None


def build_arms(eps):
    """Return {arm: [episode dicts]} for one population."""
    arms = {"E0": [], "E1": [], "E2": [], "E3": []}
    for ep in eps:
        t = ep["ticker"]
        base = {"ticker": t, "entry_date": ep["entry_date"],
                "entry_price": ep["entry_price"],
                "entry_desk_grade": ep["entry_desk_grade"]}
        # E0: the #57 price exit, unchanged
        arms["E0"].append({**base, "exit_date": ep["exit_date"],
                           "exit_price": ep["exit_price"],
                           "exit_reason": ep["exit_reason"],
                           "status": "closed" if ep["status"] == "closed"
                           else "marked_open",
                           "return_pct": ep["return_pct"],
                           "sessions_held": ep["sessions_held"],
                           "drop_date": None})
        gd = grade_drop_exit(t, ep)
        gd_row = {**base, "exit_date": gd["exit_date"],
                  "exit_price": gd["exit_price"],
                  "exit_reason": "grade_drop" if gd["status"] == "closed"
                  else "marked_open",
                  "status": gd["status"],
                  "return_pct": gd["return_pct"],
                  "sessions_held": held(ep["entry_date"], gd["exit_date"]),
                  "drop_date": gd["drop_date"]}
        arms["E1"].append(gd_row)
        # E2: first of grade-drop / price exit
        if gd["status"] == "closed" and gd["exit_date"] <= ep["exit_date"]:
            arms["E2"].append({**gd_row, "exit_reason": "grade_drop"})
        else:
            arms["E2"].append({**arms["E0"][-1], "drop_date": gd["drop_date"]})
        # E3: grade drop or -15% floor, whichever first; else marked open
        fl = floor_exit(t, ep)
        if gd["status"] == "closed" and (fl is None
                                         or gd["exit_date"] <= fl[0]):
            arms["E3"].append({**gd_row, "exit_reason": "grade_drop"})
        elif fl is not None:
            arms["E3"].append({**base, "exit_date": fl[0],
                               "exit_price": fl[1],
                               "exit_reason": "floor_15pct",
                               "status": "closed",
                               "return_pct": (fl[1] / ep["entry_price"] - 1)
                               * 100,
                               "sessions_held": held(ep["entry_date"],
                                                     fl[0]),
                               "drop_date": gd["drop_date"]})
        else:
            arms["E3"].append({**gd_row, "exit_reason": "marked_open"})
    return arms


# ---------------- statistics ----------------------------------------------------
def stats(eps):
    rs = [e["return_pct"] for e in eps if e["return_pct"] is not None]
    closed = [e for e in eps if e["status"] == "closed"]
    marked = [e for e in eps if e["status"] != "closed"]
    return {
        "episodes": len(eps), "closed": len(closed),
        "marked_open": len(marked),
        "wins": sum(1 for r in rs if r > 0),
        "win_rate_pct": 100 * sum(1 for r in rs if r > 0) / len(rs),
        "median_pct": statistics.median(rs),
        "mean_pct": statistics.mean(rs),
        "sum_pp": sum(rs),
        "worst_pct": min(rs),
        "share_worse_than_-15_pct":
            100 * sum(1 for r in rs if r < -15) / len(rs),
        "mean_sessions_held": statistics.mean(
            [e["sessions_held"] for e in eps
             if e["sessions_held"] is not None]),
    }


def stats_closed_only(eps):
    cl = [e for e in eps if e["status"] == "closed"]
    rs = [e["return_pct"] for e in cl]
    return {"closed": len(cl), "open": len(eps) - len(cl),
            "win_rate_pct": 100 * sum(1 for r in rs if r > 0) / len(rs),
            "median_pct": statistics.median(rs),
            "mean_pct": statistics.mean(rs), "sum_pp": sum(rs)}


def bars_vs(arm_stats, e0):
    legs = {
        "1_median_gt_E0": arm_stats["median_pct"] > e0["median_pct"],
        "2_sum_ge_E0": arm_stats["sum_pp"] >= e0["sum_pp"],
        "3_win_rate_ge_E0": arm_stats["win_rate_pct"] >= e0["win_rate_pct"],
        "4a_worst_within_2pp_of_E0":
            arm_stats["worst_pct"] >= e0["worst_pct"] - 2.0,
        "4b_share_below_-15_le_E0":
            arm_stats["share_worse_than_-15_pct"]
            <= e0["share_worse_than_-15_pct"],
    }
    legs["tail_leg"] = legs["4a_worst_within_2pp_of_E0"] and \
        legs["4b_share_below_-15_le_E0"]
    legs["PASS"] = all([legs["1_median_gt_E0"], legs["2_sum_ge_E0"],
                        legs["3_win_rate_ge_E0"], legs["tail_leg"]])
    return legs


def write_eps(fname, eps):
    cols = ["ticker", "entry_date", "entry_price", "entry_desk_grade",
            "exit_date", "exit_price", "exit_reason", "status",
            "return_pct", "sessions_held", "drop_date"]
    with open(os.path.join(OUTDIR, fname), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for e in eps:
            w.writerow({c: e.get(c) for c in cols})


# ---------------- run ------------------------------------------------------------
base_eps = load_eps("baseline_episodes.csv")
armA_eps = load_eps("armA_episodes.csv")
print(f"populations: primary={len(base_eps)} secondary={len(armA_eps)}")

prim = build_arms(base_eps)
sec = build_arms(armA_eps)

prim_stats = {a: stats(e) for a, e in prim.items()}
sec_stats = {a: stats(e) for a, e in sec.items()}

# CONTROL 1: E0 primary reproduces #57 baseline
e0 = prim_stats["E0"]
assert e0["episodes"] == 234 and e0["closed"] == 234, e0
assert abs(e0["win_rate_pct"] - 46.2) < 0.15, e0
assert abs(e0["median_pct"] - (-0.53)) < 0.1, e0
assert abs(e0["sum_pp"] - 445.6) < 0.5, e0
print("CONTROL E0 primary: PASS", json.dumps(e0, default=str))

# CONTROL 2: E0 secondary reproduces #57 Arm A price-exit stats
e0s = sec_stats["E0"]
assert e0s["episodes"] == 23
assert abs(e0s["win_rate_pct"] - 43.5) < 0.15, e0s
assert abs(e0s["median_pct"] - (-2.07)) < 0.1, e0s
assert abs(e0s["sum_pp"] - 92.4) < 0.5, e0s
print("CONTROL E0 secondary: PASS", json.dumps(e0s, default=str))

# CONTROL 3: E1 secondary under #57's closed-only convention reproduces
# #57's descriptive arm, incl. the two marked opens
e1s_closed = stats_closed_only(sec["E1"])
opens = sorted((e for e in sec["E1"] if e["status"] != "closed"),
               key=lambda e: e["ticker"])
assert e1s_closed["closed"] == 21 and e1s_closed["open"] == 2, e1s_closed
assert abs(e1s_closed["win_rate_pct"] - 52.4) < 0.15, e1s_closed
assert abs(e1s_closed["median_pct"] - 2.10) < 0.1, e1s_closed
assert abs(e1s_closed["sum_pp"] - 223.7) < 0.5, e1s_closed
marks = {e["ticker"]: round(e["return_pct"], 1) for e in opens}
assert marks.get("MU") == -21.8 and marks.get("SNDK") == -40.4, marks
print("CONTROL E1 secondary (closed-only, vs #57 descriptive): PASS",
      json.dumps(e1s_closed, default=str), "opens:", marks)

verdicts = {a: bars_vs(prim_stats[a], e0) for a in ("E1", "E2", "E3")}
for a in ("E1", "E2", "E3"):
    print(a, "primary:", json.dumps(prim_stats[a], default=str))
    print(a, "verdict legs:", json.dumps(verdicts[a], default=str))
for a in ("E0", "E1", "E2", "E3"):
    print(a, "secondary:", json.dumps(sec_stats[a], default=str))

results = {
    "test": 60, "date": "2026-11-11",
    "window": [WIN_START, WIN_END],
    "data_caveat": "Desk grades are the desk's 'Recalculated grade' "
                   "point-in-time replay under current rules (history "
                   "vintage asof 2026-11-04), NOT as-published-at-the-"
                   "time grades. Design evidence one notch below true "
                   "out-of-sample.",
    "controls": {
        "E0_primary_vs_57_baseline": "PASS (234 closed, win 46.2%, "
                                     "median -0.53%, sum +445.6pp)",
        "E0_secondary_vs_57_armA": "PASS (23 eps, win 43.5%, median "
                                   "-2.07%, sum +92.4pp)",
        "E1_secondary_closedonly_vs_57_descriptive":
            "PASS (21 closed, win 52.4%, median +2.10%, sum +223.7pp; "
            "opens MU -21.8%, SNDK -40.4%)",
    },
    "primary_population": {"n": len(base_eps), "stats": prim_stats,
                           "verdicts_vs_E0": verdicts},
    "secondary_population": {"n": len(armA_eps), "stats": sec_stats,
                             "E1_closed_only_convention": e1s_closed},
}
with open(os.path.join(OUTDIR, "results.json"), "w") as f:
    json.dump(results, f, indent=1, default=str)

for a, eps in prim.items():
    write_eps(f"{a}_episodes.csv", eps)
for a, eps in sec.items():
    write_eps(f"{a}_secondary_episodes.csv", eps)
print("outputs written to", OUTDIR)
