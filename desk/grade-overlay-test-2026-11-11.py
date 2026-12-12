#!/usr/bin/env python3
"""Test #54 — do GRADES layered on top of the strategy's technical signals
improve buy/sell quality? (Ani, voice 2026-11-11, asked three times whether
grades are used on top of the buy/sell signals; the combination was untested:
grades AS the signal failed #52/#53, risk-scaled sizing failed #44.)

PRE-REGISTERED in experiment-register.md (row #54 + pre-registration
section) BEFORE this script was run. Frozen design summary:

- BASE SIGNAL (per name, raw bars from data/prices/<T>.csv):
  ENTRY at close t (while flat): an ACTIVE descending trendline exists in
  the point-in-time state from bars <= t-1 (trailing 252 bars; fractal
  pivots 5-bar; ATR(14) builder's way; major swing highs >= 20 sessions
  apart; line through the last two major highs, second lower; slope per
  calendar day; ACTIVE = no close strictly after the second anchor and
  <= t-1 crossed above the line) AND raw close[t] > line value at t AND
  raw volume[t] > mean volume of the 20 preceding sessions.
  EXIT at the first close s > entry where (a) raw close[s] < nearest
  floor-pivot support = higher of prior session's {S1, S2} strictly below
  close[s-1] (builder floor_pivots on session s-1 raw H/L/C; #48's
  operationalisation), or (b) raw close[s] < the entry line's value at s.
  Prices (episode returns): close_adj from
  h3-paper-trading/grade_actions_daily.json. PRICE-ONLY, no costs.
  Window 2022-10-03 -> 2026-11-10 (raw bars end 2026-11-06; episodes open
  at the last bar are marked OPEN at its close_adj, excluded from the bar).
- VARIANTS (same engine, entries filtered only):
  V0 BASE — every entry. V1 GRADE-CONFIRM — entry only if the daily
  completed C5-V3 grade is A/A+ on the entry session or any of the 3
  preceding actions-grid sessions. V2 GRADE-VETO — skip entry iff grade
  C AND conviction <= -1.0 on the entry session. V3 (risk veto) DROPPED
  at registration: risk predictions exist only at the 52 reset dates
  (tune-trained once); no daily point-in-time series exists.
- BAR (variant PASSES only if ALL hold vs V0): (i) higher aggregate
  compounded return = sum over names of per-name compounded closed-episode
  returns; (ii) pooled median episode return > V0 median AND > 0;
  (iii) pooled win rate >= V0 win rate + 5pp; (iv) >= 60 closed episodes.
  If V0 itself has < 60 closed episodes the finding is "base signal too
  rare at the registered floor" and no variant is declared passing.
- CONTROLS (hard stops): (1) trendline-driver fidelity vs the builder's
  own code path (build_zones_trendlines.py imported) on the identical
  trailing-252-bar window ending 2026-11-06 for the 23 zones tickers —
  anchors/slope must match; (2) filter-off identity: the same engine with
  an always-true filter, and V2 with threshold -1e18, must reproduce V0
  episode-for-episode.

Read-only on all live artefacts. Outputs: grade_overlay_trades.csv,
grade_overlay_results.json.
"""
import json, csv, statistics, os, sys
from datetime import date as _date
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "h3-paper-trading", "grade_actions_daily.json")
WIN_START, WIN_END = "2022-10-03", "2026-11-10"

# ============ builder helpers, copied verbatim from =========================
# ensemble-leg-active-addendum-2026-11-09.py (themselves the
# build_zones_trendlines.py replica validated in test #38).
PIVOT_WINDOW = 5; CLUSTER_ATR_FRAC = 0.5; MAJOR_GAP = 20; TRAIL_BARS = 252

def _atr14(highs, lows, closes):
    if len(closes) < 15:
        return None
    trs = []
    for i in range(1, len(closes)):
        h, l, pc = highs[i], lows[i], closes[i - 1]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs[-14:]) / 14.0

def _swing_points(highs, lows):
    hp, lp = [], []
    n = len(highs)
    for i in range(PIVOT_WINDOW, n - PIVOT_WINDOW):
        h, l = highs[i], lows[i]
        if all(h >= highs[j] for j in range(i - PIVOT_WINDOW, i + PIVOT_WINDOW + 1)):
            hp.append((i, h))
        if all(l <= lows[j] for j in range(i - PIVOT_WINDOW, i + PIVOT_WINDOW + 1)):
            lp.append((i, l))
    return hp, lp

def _major(points):
    kept = []
    for idx, price in reversed(points):
        if not kept or kept[-1][0] - idx >= MAJOR_GAP:
            kept.append((idx, price))
    return list(reversed(kept))
# ============================================================================

# ---------------- raw bars ---------------------------------------------------
def load_bars(t):
    df = pd.read_csv(os.path.join(BASE, "data", "prices", f"{t}.csv"))
    dates = [_date.fromisoformat(x) for x in df["Date"]]
    return {"dates": dates,
            "H": df["High"].to_numpy(float), "L": df["Low"].to_numpy(float),
            "C": df["Close"].to_numpy(float), "V": df["Volume"].to_numpy(float)}

# ---------------- trendline state (point-in-time, bars <= t-1) ---------------
def trendline_state(bars, t_idx):
    """Descending-trendline state for a decision at the close of bar t_idx,
    computed ONLY from bars <= t_idx-1 (trailing 252). Returns a dict:
    state in {insufficient_bars, no_atr, no_desc_tl, tl_broken, active};
    when active: a1_date, a1_price, a2_date, a2_price, slope (per cal day)."""
    w1 = t_idx - 1
    if w1 + 1 < 35:
        return {"state": "insufficient_bars"}
    w0 = max(0, w1 - TRAIL_BARS + 1)
    Hh = bars["H"][w0:w1 + 1]; Ll = bars["L"][w0:w1 + 1]; Cc = bars["C"][w0:w1 + 1]
    dts = bars["dates"][w0:w1 + 1]
    atr = _atr14(Hh, Ll, Cc)
    if atr is None:
        return {"state": "no_atr"}
    highs, _ = _swing_points(Hh, Ll)
    mh = _major(highs)
    if len(mh) < 2 or not mh[-1][1] < mh[-2][1]:
        return {"state": "no_desc_tl"}
    (i1, p1), (i2, p2) = mh[-2], mh[-1]
    days = (dts[i2] - dts[i1]).days or 1
    slope = (p2 - p1) / days
    anchors = {"a1_date": dts[i1].isoformat(), "a1_price": float(p1),
               "a2_date": dts[i2].isoformat(), "a2_price": float(p2),
               "slope": float(slope)}
    for k in range(i2 + 1, len(Cc)):
        if Cc[k] > p2 + slope * (dts[k] - dts[i2]).days:
            return {"state": "tl_broken", **anchors}
    return {"state": "active", **anchors}

def line_value(st, d):
    return st["a2_price"] + st["slope"] * (d - _date.fromisoformat(st["a2_date"])).days

# ---------------- grades -----------------------------------------------------
d = json.load(open(SRC))
SESSIONS = d["sessions"]
SIDX = {s: i for i, s in enumerate(SESSIONS)}
ACTIONS = d["actions"]
GRADE = {}   # (ticker, date) -> (grade, conviction)
GRID_IDX = {}  # (ticker, date) -> index into the name's actions rows
for t, rows in ACTIONS.items():
    for gi, r in enumerate(rows):
        GRADE[(t, r["date"])] = (r["grade"], r["conviction"])
        GRID_IDX[(t, r["date"])] = gi
    # rows are on the global session grid in order
    assert [r["date"] for r in rows] == SESSIONS, f"{t}: rows off grid"
PXADJ = {(t, r["date"]): r.get("close_adj") for t, rows in ACTIONS.items() for r in rows}

# ---------------- episode engine (one engine, filter is the only diff) -------
def run_name(t, bars, entry_filter):
    """entry_filter: None (V0) or callable(t, bar_idx, date_iso) -> bool
    (True = take the entry). Returns (episodes, counters)."""
    dates, H, L, C, V = bars["dates"], bars["H"], bars["L"], bars["C"], bars["V"]
    n = len(dates)
    episodes, cnt = [], {"signals_seen": 0, "filtered": 0, "unpricable_entry": 0,
                         "unpricable_exit_days": 0, "missing_grade": 0}
    holding = None
    for idx in range(n):
        dt = dates[idx]; diso = dt.isoformat()
        if holding is None:
            if diso < WIN_START or diso > WIN_END or idx < 1:
                continue
            st = trendline_state(bars, idx)
            if st["state"] != "active":
                continue
            if not (C[idx] > line_value(st, dt)):
                continue
            if idx < 20 or not (V[idx] > float(np.mean(V[idx - 20:idx]))):
                continue
            cnt["signals_seen"] += 1
            if entry_filter is not None and not entry_filter(t, idx, diso, cnt):
                cnt["filtered"] += 1
                continue
            px = PXADJ.get((t, diso))
            if px is None:
                cnt["unpricable_entry"] += 1
                continue
            holding = {"ticker": t, "entry_date": diso, "entry_price": px,
                       "entry_bar": idx,
                       "a1_date": st["a1_date"], "a1_price": st["a1_price"],
                       "a2_date": st["a2_date"], "a2_price": st["a2_price"],
                       "slope": st["slope"],
                       "entry_grade": GRADE.get((t, diso), (None, None))[0],
                       "entry_conviction": GRADE.get((t, diso), (None, None))[1]}
        else:
            # exit checks at this close (idx > entry bar by construction)
            reason = None
            P = (H[idx - 1] + L[idx - 1] + C[idx - 1]) / 3.0
            S1 = 2 * P - H[idx - 1]; S2 = P - (H[idx - 1] - L[idx - 1])
            sups = [s for s in (S1, S2) if s < C[idx - 1]]
            if sups and C[idx] < max(sups):
                reason = "pivot"
            if C[idx] < line_value(holding, dt):
                reason = "both" if reason else "trendline"
            if reason is not None:
                px = PXADJ.get((t, diso))
                if px is None:
                    cnt["unpricable_exit_days"] += 1
                    continue
                ep = dict(holding)
                ep.update({"status": "closed", "exit_date": diso, "exit_price": px,
                           "exit_reason": reason})
                episodes.append(ep)
                holding = None
    if holding is not None:
        # mark OPEN at the last bar's close_adj (walk back if null)
        ep = dict(holding)
        mark = None; mark_date = None
        for j in range(n - 1, holding["entry_bar"] - 1, -1):
            v = PXADJ.get((t, dates[j].isoformat()))
            if v is not None:
                mark, mark_date = v, dates[j].isoformat()
                break
        ep.update({"status": "open", "exit_date": mark_date, "exit_price": mark,
                   "exit_reason": "open_mark"})
        episodes.append(ep)
    # episode stats on the close_adj series between entry and exit
    for ep in episodes:
        b, s = ep["entry_date"], ep["exit_date"]
        seg = [PXADJ[(t, SESSIONS[k])] for k in range(SIDX[b], SIDX[s] + 1)
               if PXADJ.get((t, SESSIONS[k])) is not None]
        ep["return_pct"] = (ep["exit_price"] / ep["entry_price"] - 1) * 100
        ep["sessions_held"] = SIDX[s] - SIDX[b]
        ep["peak_return_pct"] = (max(seg) / ep["entry_price"] - 1) * 100
        ep["trough_return_pct"] = (min(seg) / ep["entry_price"] - 1) * 100
        ep.pop("entry_bar", None); ep.pop("slope", None)
    return episodes, cnt

# ---------------- variant filters --------------------------------------------
def filt_v1(t, idx, diso, cnt, grades_ok=("A+", "A"), lookback=3):
    gi = GRID_IDX.get((t, diso))
    if gi is None:
        cnt["missing_grade"] += 1
        return False
    rows = ACTIONS[t]
    for k in range(max(0, gi - lookback), gi + 1):
        if rows[k]["grade"] in grades_ok:
            return True
    return False

def filt_v2(t, idx, diso, cnt, threshold=-1.0):
    g = GRADE.get((t, diso))
    if g is None:
        cnt["missing_grade"] += 1
        return True
    grade, conv = g
    return not (grade == "C" and conv is not None and conv <= threshold)

# ---------------- CONTROL 1: builder fidelity --------------------------------
sys.path.insert(0, os.path.join(BASE, "h3-paper-trading"))
import build_zones_trendlines as bzt  # builder's own code (no side effects)

zones = json.load(open(os.path.join(BASE, "zones_trendlines.json")))
fidelity = {"checked": 0, "matched": 0, "mismatches": []}
for t in sorted(zones["tickers"]):
    bars = load_bars(t)
    # builder's window: trailing 252 bars ending at the last bar (2026-11-06)

    bar_dicts = [{"date": bars["dates"][i].isoformat(), "high": bars["H"][i],
                  "low": bars["L"][i], "close": bars["C"][i]}
                 for i in range(len(bars["dates"]) - TRAIL_BARS, len(bars["dates"]))]
    highs_b, _ = bzt.swing_points(bar_dicts)
    mh_b = bzt.major_points(highs_b)
    builder_line = None
    if len(mh_b) >= 2 and mh_b[-1][1] < mh_b[-2][1]:
        builder_line = bzt.trendline(mh_b[-2], mh_b[-1])
    # my driver, builder-mode: state whose window ends AT the last bar
    # (t_idx = len, i.e. bars <= t_idx-1 = all bars through the last one)
    mine = trendline_state(bars, len(bars["dates"]))
    my_line = None
    if mine["state"] in ("active", "tl_broken"):
        my_line = {"p1": [mine["a1_date"], mine["a1_price"]],
                   "p2": [mine["a2_date"], mine["a2_price"]],
                   "slope_per_day": mine["slope"]}
    fidelity["checked"] += 1
    # NOTE: bzt.trendline() ROUNDS its returned anchor prices to 2dp and the
    # slope to 4dp (storage format). The fidelity question is whether the
    # same swing points are selected — anchor DATES must be exactly equal
    # and prices/slope equal within the builder's own rounding quantum
    # (0.005 / 5e-5). (First run tripped on a 1e-9 price tolerance: all 15
    # diffs were date-identical and <= 0.005 — pure output rounding.)
    ok = (builder_line is None and my_line is None) or (
        builder_line is not None and my_line is not None
        and builder_line["p1"][0] == my_line["p1"][0]
        and builder_line["p2"][0] == my_line["p2"][0]
        and abs(builder_line["p1"][1] - my_line["p1"][1]) <= 0.0051
        and abs(builder_line["p2"][1] - my_line["p2"][1]) <= 0.0051
        and abs(builder_line["slope_per_day"] - my_line["slope_per_day"]) <= 5e-5)
    if ok:
        fidelity["matched"] += 1
    else:
        fidelity["mismatches"].append({"ticker": t, "builder": builder_line, "mine": my_line})
print("FIDELITY:", json.dumps(fidelity, default=str))
assert fidelity["matched"] == fidelity["checked"], "trendline fidelity control FAILED"

# ---------------- run variants ------------------------------------------------
UNIVERSE = sorted(ACTIONS)
BARS = {t: load_bars(t) for t in UNIVERSE}
VARIANTS = {
    "V0": None,
    "V1": lambda t, i, d, c: filt_v1(t, i, d, c),
    "V2": lambda t, i, d, c: filt_v2(t, i, d, c),
    # identity-control configurations (not reported as variants)
    "ID_TRUE": lambda t, i, d, c: True,
    "ID_V1NULL": lambda t, i, d, c: filt_v1(t, i, d, c, grades_ok=("A+", "A", "B", "C"),
                                            lookback=10 ** 9),
    "ID_V2NULL": lambda t, i, d, c: filt_v2(t, i, d, c, threshold=-1e18),
}
all_eps, all_cnt = {}, {}
for name, f in VARIANTS.items():
    eps, cnts = [], {}
    for t in UNIVERSE:
        e, c = run_name(t, BARS[t], f)
        eps.extend(e); cnts[t] = c
    all_eps[name] = eps; all_cnt[name] = cnts
    cl = [e for e in eps if e["status"] == "closed"]
    print(f"{name}: episodes {len(eps)} (closed {len(cl)}, open {len(eps) - len(cl)}), "
          f"signals seen {sum(c['signals_seen'] for c in cnts.values())}, "
          f"filtered {sum(c['filtered'] for c in cnts.values())}", flush=True)

# CONTROL 2: filter-off identities must reproduce V0 episode-for-episode
def ep_key(e):
    return (e["ticker"], e["entry_date"], e["exit_date"], e["status"],
            round(e["return_pct"], 10))
for idname in ("ID_TRUE", "ID_V1NULL", "ID_V2NULL"):
    assert sorted(map(ep_key, all_eps[idname])) == sorted(map(ep_key, all_eps["V0"])), \
        f"identity control {idname} != V0"
print("IDENTITY CONTROLS: all three reproduce V0 exactly")

# ---------------- aggregates ---------------------------------------------------
def comp(rs):
    v = 1.0
    for r in rs:
        v *= 1 + r / 100
    return (v - 1) * 100

def summarise(eps):
    closed = [e for e in eps if e["status"] == "closed"]
    opn = [e for e in eps if e["status"] == "open"]
    rs = [e["return_pct"] for e in closed]
    per_name = {}
    for t in UNIVERSE:
        ce = [e for e in closed if e["ticker"] == t]
        oe = [e for e in opn if e["ticker"] == t]
        per_name[t] = {
            "episodes": len(ce) + len(oe), "closed": len(ce), "open": len(oe),
            "wins": sum(1 for e in ce if e["return_pct"] > 0),
            "win_rate_pct": (100 * sum(1 for e in ce if e["return_pct"] > 0) / len(ce)) if ce else None,
            "mean_return_pct": statistics.mean([e["return_pct"] for e in ce]) if ce else None,
            "median_return_pct": statistics.median([e["return_pct"] for e in ce]) if ce else None,
            "compounded_closed_pct": comp([e["return_pct"] for e in ce]) if ce else None,
        }
    agg = {
        "episodes_total": len(eps), "closed": len(closed), "open": len(opn),
        "wins": sum(1 for e in closed if e["return_pct"] > 0),
        "win_rate_pct": (100 * sum(1 for e in closed if e["return_pct"] > 0) / len(closed)) if closed else None,
        "mean_return_pct": statistics.mean(rs) if rs else None,
        "median_return_pct": statistics.median(rs) if rs else None,
        "sum_return_pp": sum(rs) if rs else None,
        "pooled_compounded_pct": comp(rs) if rs else None,
        "aggregate_compounded_sum_of_names_pct": sum(
            v["compounded_closed_pct"] for v in per_name.values()
            if v["compounded_closed_pct"] is not None),
        "mean_sessions_held": statistics.mean([e["sessions_held"] for e in closed]) if closed else None,
        "exit_reasons": {r: sum(1 for e in closed if e["exit_reason"] == r)
                         for r in ("pivot", "trendline", "both")},
        "names_with_closed_episodes": sum(1 for v in per_name.values() if v["closed"] > 0),
        "names_profitable": sum(1 for v in per_name.values()
                                if v["compounded_closed_pct"] is not None and v["compounded_closed_pct"] > 0),
        "names_losing": sorted(t for t, v in per_name.items()
                               if v["compounded_closed_pct"] is not None and v["compounded_closed_pct"] < 0),
    }
    return agg, per_name

summary = {}
for name in ("V0", "V1", "V2"):
    agg, pn = summarise(all_eps[name])
    agg["signals_seen"] = sum(c["signals_seen"] for c in all_cnt[name].values())
    agg["entries_filtered"] = sum(c["filtered"] for c in all_cnt[name].values())
    agg["missing_grade_events"] = sum(c["missing_grade"] for c in all_cnt[name].values())
    agg["unpricable_entries"] = sum(c["unpricable_entry"] for c in all_cnt[name].values())
    summary[name] = {"aggregate": agg, "per_name": pn}

v0 = summary["V0"]["aggregate"]
verdicts = {}
for name in ("V1", "V2"):
    a = summary[name]["aggregate"]
    legs = {
        "i_aggregate_compounded_higher": a["aggregate_compounded_sum_of_names_pct"] > v0["aggregate_compounded_sum_of_names_pct"],
        "ii_median_higher_and_positive": (a["median_return_pct"] is not None and v0["median_return_pct"] is not None
                                          and a["median_return_pct"] > v0["median_return_pct"] and a["median_return_pct"] > 0),
        "iii_win_rate_plus_5pp": (a["win_rate_pct"] is not None and v0["win_rate_pct"] is not None
                                  and a["win_rate_pct"] >= v0["win_rate_pct"] + 5.0),
        "iv_at_least_60_closed": a["closed"] >= 60,
    }
    verdicts[name] = {"legs": legs, "passes": all(legs.values())}
base_too_rare = v0["closed"] < 60
if base_too_rare:
    overall = ("INCONCLUSIVE — V0 yields only %d closed episodes (< 60 floor); "
               "no variant is declared passing and the bar is not relaxed" % v0["closed"])
elif any(v["passes"] for v in verdicts.values()):
    overall = "PASS — " + ", ".join(n for n, v in verdicts.items() if v["passes"]) + \
              " improve(s) the technical signals at the registered bar (PROPOSAL to Ani)"
else:
    overall = "FAIL — no grade-overlay variant passes the registered bar"
print("VERDICT:", overall)
print(json.dumps(verdicts, indent=1))

out = {"source": SRC, "window": [WIN_START, WIN_END],
       "note": "Raw bars (data/prices) end 2026-11-06; the final two grading sessions "
               "(2026-11-09/10) cannot fire or be evaluated. V3 (risk veto) DROPPED at "
               "registration — no daily point-in-time risk series exists (reset-date "
               "snapshots only, tune-trained once).",
       "fidelity_control": fidelity, "identity_controls": "ID_TRUE, ID_V1NULL, ID_V2NULL "
       "all reproduce V0 episode-for-episode (asserted)",
       "variants": summary, "verdicts": verdicts, "overall_verdict": overall,
       "crwv": {n: [e for e in all_eps[n] if e["ticker"] == "CRWV"] for n in ("V0", "V1", "V2")},
       "orcl": {n: [e for e in all_eps[n] if e["ticker"] == "ORCL"] for n in ("V0", "V1", "V2")}}
json.dump(out, open(os.path.join(BASE, "grade_overlay_results.json"), "w"), indent=1)

with open(os.path.join(BASE, "grade_overlay_trades.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["variant", "ticker", "entry_date", "entry_grade", "entry_conviction",
                "entry_price", "exit_date", "exit_price", "exit_reason", "status",
                "return_pct", "sessions_held", "peak_return_pct", "trough_return_pct",
                "line_a1_date", "line_a1_price", "line_a2_date", "line_a2_price"])
    for name in ("V0", "V1", "V2"):
        for e in sorted(all_eps[name], key=lambda x: (x["ticker"], x["entry_date"])):
            w.writerow([name, e["ticker"], e["entry_date"], e["entry_grade"],
                        e["entry_conviction"], round(e["entry_price"], 4), e["exit_date"],
                        round(e["exit_price"], 4) if e["exit_price"] else None,
                        e["exit_reason"], e["status"], round(e["return_pct"], 2),
                        e["sessions_held"], round(e["peak_return_pct"], 2),
                        round(e["trough_return_pct"], 2),
                        e.get("a1_date"), e.get("a1_price"), e.get("a2_date"), e.get("a2_price")])
print("wrote grade_overlay_results.json + grade_overlay_trades.csv")
