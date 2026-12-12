#!/usr/bin/env python3
"""Test #57 — backtest of the #56 design (Desk-grade gate + price entry) on
the exported Desk grade history. PRE-REGISTERED in experiment-register.md
("Pre-registration — #57", 2026-11-11, at Ani's direction) BEFORE this
script was run.

DATA HONESTY (registered): the Desk history is its "Recalculated grade"
point-in-time replay under current rules (history vintage asof
2026-11-04), NOT as-published-at-the-time grades. This test is evidence
about the DESIGN on recalculated inputs, one notch below true
out-of-sample; #56 forward remains the confirmatory leg.

DESIGN (from the registration):
- Window 2022-10-03 -> 2026-11-04 (Desk panel end). Prices: local
  close_adj (grade_actions_daily.json), price-only, no costs.
- Gate (both ways): Desk grade must be A/A+ at entry; if it falls below A
  before an entry confirms, no trade (gated-out counted via gate streaks).
- Baseline: #54's trendline-break episode machinery WITHOUT the gate
  (identical to #54 V0's registered base signal: point-in-time active
  descending trendline from bars <= t-1, close beyond the line, volume >
  20-session mean; exits = floor-pivot support break OR entry-line
  failure; entry/exit prices = close_adj).
- Arm A: baseline entries filtered by the Desk gate (grade on the entry
  session in {A+, A}); standing price exits.
- Arm B: NOT RUN — forward-only. The ML risk veto needs a point-in-time
  DAILY P(drawdown worse than 15%) series. None exists: predictions live
  only at the 52 reset dates (risk_model_rows.csv) from models the fitted
  file itself describes as "tune-trained only (forward window ends
  <= 2024-12-31)... No re-fit" (h3-paper-trading/risk_models_fitted.json).
  Applying that frozen model inside this window would grade 2022-10 ->
  2024-12 entries with a model trained on those same periods' outcomes,
  and the feature vector is sampled on the reset grid. A walk-forward
  daily refit build is a separate test (same basis as #54-V3's
  registered drop), not a silent component of this one.
- Arm C: Ani's dip entry — gated name (Desk A/A+ on the session), session
  opens down >= 5% vs prior close AND closes back above the prior close
  -> enter at that close. Raw bars: data/zones_v2/<T>.csv — the only
  local raw-bar cache carrying an Open column (data/prices has none);
  universe is therefore the 21-name intersection. Exits: the standing
  pivot leg only (see operationalisations).
- Arm D: gate + multi-timeframe zone entry reusing the #39 construction
  (build_zones_v2.build_zones_v2: daily fractal pivots trailing 252 +
  weekly fractal pivots for older structure + provisional pivots,
  clustering 0.75xATR) inside the zones-validation tracked-band walk
  (zones-v2-retest-2026-11-09.py's run_walk_tracked_v2, real SUPPORT
  bands only): a trade entry fires at the walk's own entry event — a
  close inside a live tracked support band approached from above.
  Universe: the same 21-name zones-cache intersection.
- Descriptive extra (registered): Arm A's entries re-scored with a pure
  grade-drop exit (exit at the first close after the Desk grade falls
  below A) alongside the price exits.

OPERATIONALISATIONS (stated, not hidden):
- Bars are capped at 2026-11-04 for entries AND exits in every arm;
  episodes still open at the cap are marked OPEN at that session's
  close_adj and excluded from closed-episode statistics (#52 convention).
- Exit legs for arms without an entry trendline (C, D): the standing
  exit's trendline-failure leg has no referent, so exits are the pivot
  leg alone. (In #54 the pivot leg was involved in 367 of 398 exits,
  92%.) Identical treatment for C and D.
- Arm D's walk records a band entry without the reaction protocol's
  t+FWD<=n-1 condition (that condition exists to score 5-session
  reactions, not to define entries); entries near the cap become OPEN
  episodes instead.
- Gate streaks (gated-out accounting) are computed on the panel's global
  session grid: a streak is a maximal run of adjacent panel sessions
  with grade in {A+, A} inside the window; a missing grade breaks a
  streak (gate treated as closed).
- Verdict bars (registered, per arm vs baseline): win rate >= baseline
  + 5pp; median episode > baseline median AND > 0; aggregate (sum of
  episode returns, pp) >= baseline. Arm A is judged vs the 32-name
  baseline; Arms C and D vs the baseline restricted to their own 21-name
  universe (per-name independence makes the restriction exact); legs vs
  the full 32-name baseline are also recorded.

Read-only on all live artefacts. Outputs under files/desk-gate-backtest/.
"""
import json, csv, statistics, os, sys, importlib.util
from datetime import date as _date
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(BASE, "desk-gate-backtest")
os.makedirs(OUTDIR, exist_ok=True)
ACTIONS_SRC = os.path.join(BASE, "h3-paper-trading", "grade_actions_daily.json")
PANEL_SRC = os.path.join(BASE, "repo-grade-ingestion", "incoming",
                         "repo_panel_panel.json")
WIN_START, WIN_END = "2022-10-03", "2026-11-04"

def _load_mod(name, fname):
    spec = importlib.util.spec_from_file_location(name, os.path.join(BASE, fname))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

bz2 = _load_mod("bz2", "build_zones_v2.py")

# ============ builder helpers, copied verbatim from =========================
# grade-overlay-test-2026-11-11.py (#54), themselves the builder replica
# validated in #38 (from ensemble-leg-active-addendum-2026-11-09.py).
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

def load_bars(t, cap=None):
    df = pd.read_csv(os.path.join(BASE, "data", "prices", f"{t}.csv"))
    dates = [_date.fromisoformat(x) for x in df["Date"]]
    keep = [i for i, d in enumerate(dates) if cap is None or d.isoformat() <= cap]
    return {"dates": [dates[i] for i in keep],
            "H": df["High"].to_numpy(float)[keep], "L": df["Low"].to_numpy(float)[keep],
            "C": df["Close"].to_numpy(float)[keep], "V": df["Volume"].to_numpy(float)[keep]}

def trendline_state(bars, t_idx):
    """Verbatim from #54: point-in-time descending-trendline state for a
    decision at the close of bar t_idx, from bars <= t_idx-1 only."""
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

def pivot_exit(prevH, prevL, prevC, close):
    """#54's pivot leg: True iff close < higher of prior session's floor
    pivots {S1, S2} that lie strictly below the prior close."""
    P = (prevH + prevL + prevC) / 3.0
    S1 = 2 * P - prevH; S2 = P - (prevH - prevL)
    sups = [s for s in (S1, S2) if s < prevC]
    return bool(sups) and close < max(sups)

# ---------------- local actions: universe + close_adj ------------------------
_d = json.load(open(ACTIONS_SRC))
SESSIONS = _d["sessions"]
SIDX = {s: i for i, s in enumerate(SESSIONS)}
ACTIONS = _d["actions"]
PXADJ = {(t, r["date"]): r.get("close_adj") for t, rows in ACTIONS.items() for r in rows}
LOCAL_NAMES = sorted(ACTIONS)

# ---------------- Desk panel --------------------------------------------------
_panel = json.load(open(PANEL_SRC))
PANEL_SESSIONS = _panel["sessions"]
PANEL_GRADES = _panel["grades"]
DESK = {}
_grade_values = set()
for t, bydate in PANEL_GRADES.items():
    for dt, cell in bydate.items():
        DESK[(t, dt)] = cell["grade"]
        _grade_values.add(cell["grade"])
PANEL_VALIDATION = {
    "format": _panel["format"], "names": len(_panel["names"]),
    "sessions_span": [PANEL_SESSIONS[0], PANEL_SESSIONS[-1]],
    "sessions_n": len(PANEL_SESSIONS),
    "grade_values_seen": sorted(_grade_values),
    "history_asof": _panel["source"]["history_dir"]["asof"],
    "policy": _panel["source"]["history_dir"]["policy"],
    "window_cells": sum(1 for (t, dt) in DESK
                        if t in PANEL_GRADES and WIN_START <= dt <= WIN_END),
}
assert PANEL_VALIDATION["names"] == 94
assert PANEL_SESSIONS[0] == "2015-01-02" and PANEL_SESSIONS[-1] == "2026-11-04"
assert _grade_values <= {"A+", "A", "B", "C"}, _grade_values
print("PANEL VALIDATION:", json.dumps(PANEL_VALIDATION))

PRICE_FILES = {f[:-4] for f in os.listdir(os.path.join(BASE, "data", "prices"))
               if f.endswith(".csv")}
UNIVERSE_A = sorted(set(LOCAL_NAMES) & set(PANEL_GRADES) & PRICE_FILES)
ZONES_NAMES = sorted(set(bz2.TICKERS))
UNIVERSE_CD = sorted(set(UNIVERSE_A) & set(ZONES_NAMES))
print(f"UNIVERSE_A: {len(UNIVERSE_A)} names; UNIVERSE_C/D: {len(UNIVERSE_CD)} names")

# ---------------- CONTROL 1: builder fidelity (verbatim from #54) ------------
sys.path.insert(0, os.path.join(BASE, "h3-paper-trading"))
import build_zones_trendlines as bzt

zones_file = json.load(open(os.path.join(BASE, "zones_trendlines.json")))
fidelity = {"checked": 0, "matched": 0, "mismatches": []}
for t in sorted(zones_file["tickers"]):
    bars = load_bars(t)
    bar_dicts = [{"date": bars["dates"][i].isoformat(), "high": bars["H"][i],
                  "low": bars["L"][i], "close": bars["C"][i]}
                 for i in range(len(bars["dates"]) - TRAIL_BARS, len(bars["dates"]))]
    highs_b, _ = bzt.swing_points(bar_dicts)
    mh_b = bzt.major_points(highs_b)
    builder_line = None
    if len(mh_b) >= 2 and mh_b[-1][1] < mh_b[-2][1]:
        builder_line = bzt.trendline(mh_b[-2], mh_b[-1])
    mine = trendline_state(bars, len(bars["dates"]))
    my_line = None
    if mine["state"] in ("active", "tl_broken"):
        my_line = {"p1": [mine["a1_date"], mine["a1_price"]],
                   "p2": [mine["a2_date"], mine["a2_price"]],
                   "slope_per_day": mine["slope"]}
    fidelity["checked"] += 1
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

# ---------------- trendline episode engine (from #54, filter-generalised) ----
def run_name_tl(t, bars, entry_filter):
    """#54's run_name with the entry filter generalised. bars are already
    capped at WIN_END. entry_filter: None or callable(t, idx, diso, cnt)."""
    dates, H, L, C, V = bars["dates"], bars["H"], bars["L"], bars["C"], bars["V"]
    n = len(dates)
    episodes, cnt = [], {"signals_seen": 0, "filtered": 0, "gate_blocked": 0,
                         "missing_grade": 0, "unpricable_entry": 0,
                         "unpricable_exit_days": 0}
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
                       "entry_desk_grade": DESK.get((t, diso))}
        else:
            reason = None
            if pivot_exit(H[idx - 1], L[idx - 1], C[idx - 1], C[idx]):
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
    for ep in episodes:
        ep["return_pct"] = (ep["exit_price"] / ep["entry_price"] - 1) * 100
        b, s = ep["entry_date"], ep["exit_date"]
        ep["sessions_held"] = (SIDX[s] - SIDX[b]) if b in SIDX and s in SIDX else None
        ep.pop("entry_bar", None); ep.pop("slope", None)
    return episodes, cnt

def desk_gate_filter(t, idx, diso, cnt):
    g = DESK.get((t, diso))
    if g is None:
        cnt["missing_grade"] += 1
        cnt["gate_blocked"] += 1
        return False
    if g in ("A+", "A"):
        return True
    cnt["gate_blocked"] += 1
    return False

# ---------------- gate streaks (gated-out accounting) -------------------------
def gate_streaks(t, armA_entry_dates):
    """Streaks of Desk A/A+ on the panel's global session grid, window only.
    Each streak: classified by whether an Arm A entry fell inside it, and
    whether it ended (grade fell below A / missing) or runs to WIN_END."""
    sess = [s for s in PANEL_SESSIONS if WIN_START <= s <= WIN_END]
    out = []
    cur = None
    for i, s in enumerate(sess):
        g = DESK.get((t, s))
        open_now = g in ("A+", "A")
        if open_now and cur is None:
            cur = {"ticker": t, "start": s, "end": s, "sessions": 1}
        elif open_now:
            cur["end"] = s; cur["sessions"] += 1
        elif cur is not None:
            cur["ended_by_drop"] = True
            out.append(cur); cur = None
    if cur is not None:
        cur["ended_by_drop"] = False
        out.append(cur)
    for st in out:
        st["entries"] = sum(1 for d in armA_entry_dates if st["start"] <= d <= st["end"])
        st["produced_entry"] = st["entries"] > 0
    return out

# ---------------- Arm C engine (zones_v2 bars, dip entry, pivot exit) --------
def run_name_dip(t):
    bars = [b for b in bz2.load_csv(t) if b["date"] <= WIN_END]
    n = len(bars)
    episodes = []
    cnt = {"dip_signals": 0, "gate_blocked": 0, "missing_grade": 0,
           "unpricable_entry": 0, "unpricable_exit_days": 0}
    holding = None
    for idx in range(n):
        b = bars[idx]; diso = b["date"]
        if holding is None:
            if diso < WIN_START or idx < 1:
                continue
            pc = bars[idx - 1]["close"]
            if not (b["open"] <= 0.95 * pc and b["close"] > pc):
                continue
            cnt["dip_signals"] += 1
            g = DESK.get((t, diso))
            if g is None:
                cnt["missing_grade"] += 1; cnt["gate_blocked"] += 1; continue
            if g not in ("A+", "A"):
                cnt["gate_blocked"] += 1; continue
            px = PXADJ.get((t, diso))
            if px is None:
                cnt["unpricable_entry"] += 1; continue
            holding = {"ticker": t, "entry_date": diso, "entry_price": px,
                       "entry_bar": idx, "entry_desk_grade": g,
                       "open_drop_pct": (b["open"] / pc - 1) * 100}
        else:
            pb = bars[idx - 1]
            if pivot_exit(pb["high"], pb["low"], pb["close"], b["close"]):
                px = PXADJ.get((t, diso))
                if px is None:
                    cnt["unpricable_exit_days"] += 1; continue
                ep = dict(holding)
                ep.update({"status": "closed", "exit_date": diso, "exit_price": px,
                           "exit_reason": "pivot"})
                episodes.append(ep); holding = None
    if holding is not None:
        ep = dict(holding)
        mark = None; mark_date = None
        for j in range(n - 1, holding["entry_bar"] - 1, -1):
            v = PXADJ.get((t, bars[j]["date"]))
            if v is not None:
                mark, mark_date = v, bars[j]["date"]; break
        ep.update({"status": "open", "exit_date": mark_date, "exit_price": mark,
                   "exit_reason": "open_mark"})
        episodes.append(ep)
    for ep in episodes:
        ep["return_pct"] = (ep["exit_price"] / ep["entry_price"] - 1) * 100
        bb, ss = ep["entry_date"], ep["exit_date"]
        ep["sessions_held"] = (SIDX[ss] - SIDX[bb]) if bb in SIDX and ss in SIDX else None
        ep.pop("entry_bar", None)
    return episodes, cnt

# ---------------- Arm D: tracked-band walk (from zones-v2-retest, real -------
# support bands only) + trade layer on data/prices bars -----------------------
def zone_candidate_entries(t):
    """run_walk_tracked_v2's live/spent/definition logic verbatim, real
    SUPPORT arm only, minus the reaction-scoring FWD condition on entry
    recording. Returns candidate entries [{date, lo, hi, def_date, age}]."""
    bars = [b for b in bz2.load_csv(t) if b["date"] <= WIN_END]
    hf, lf = bz2.pivot_flags(bars, 5)
    weekly_recs = bz2.weekly_pivot_records(bars)
    n = len(bars)
    atrs = bz2.atr_series(bars)
    closes = [b["close"] for b in bars]
    WARMUP, TRACK_MAX = 252, 60
    candidates = []
    live, spent = [], []
    stats = {"defined": 0, "expired": 0, "gapped": 0}

    def overlaps(a_lo, a_hi, b_lo, b_hi):
        return a_lo <= b_hi and b_lo <= a_hi

    for tt in range(WARMUP - 1, n):
        if tt >= 1:
            still = []
            for band in live:
                entered = band["lo"] <= closes[tt] <= band["hi"]
                from_outside = closes[tt - 1] > band["hi"]
                gapped = closes[tt] < band["lo"]
                if entered and from_outside:
                    candidates.append({"date": bars[tt]["date"],
                                       "lo": band["lo"], "hi": band["hi"],
                                       "def_date": bars[band["def_idx"]]["date"],
                                       "age": band["age"]})
                    spent.append({"lo": band["lo"], "hi": band["hi"]})
                elif gapped:
                    stats["gapped"] += 1
                elif tt - band["def_idx"] > TRACK_MAX:
                    stats["expired"] += 1
                else:
                    still.append(band)
            live = still
        if tt > n - 2:
            continue
        atr = atrs[tt]
        if atr is None:
            continue
        z = bz2.build_zones_v2(bars, tt, hf, lf, weekly_recs, atrs)
        if z is None:
            continue
        kept = []
        for sb in spent:
            if closes[tt] > sb["hi"]:
                continue
            kept.append(sb)
        spent = kept
        for src in z["support"]:
            cand = {"lo": src["lo"], "hi": src["hi"], "def_idx": tt,
                    "age": tt - src["youngest_idx"]}
            blocked = any(overlaps(cand["lo"], cand["hi"], b["lo"], b["hi"])
                          for b in live + spent)
            if not blocked:
                live.append(cand); stats["defined"] += 1
    return candidates, stats

def run_name_zone(t, bars):
    """Trade layer: candidates -> gated entries while flat; pivot exit on
    data/prices bars. bars = capped data/prices bars for the name."""
    cand, walk_stats = zone_candidate_entries(t)
    by_date = {}
    for c in cand:
        by_date.setdefault(c["date"], c)
    dates, H, L, C = bars["dates"], bars["H"], bars["L"], bars["C"]
    n = len(dates)
    episodes = []
    cnt = {"candidates_total": len(cand), "candidates_in_window": 0,
           "gate_blocked": 0, "missing_grade": 0, "skipped_holding": 0,
           "no_price_bar": 0, "unpricable_entry": 0, "unpricable_exit_days": 0,
           "walk_defined": walk_stats["defined"], "walk_gapped": walk_stats["gapped"],
           "walk_expired": walk_stats["expired"]}
    holding = None
    for idx in range(n):
        dt = dates[idx]; diso = dt.isoformat()
        if holding is None:
            if diso < WIN_START or diso not in by_date:
                continue
            cnt["candidates_in_window"] += 1
            c = by_date[diso]
            g = DESK.get((t, diso))
            if g is None:
                cnt["missing_grade"] += 1; cnt["gate_blocked"] += 1; continue
            if g not in ("A+", "A"):
                cnt["gate_blocked"] += 1; continue
            px = PXADJ.get((t, diso))
            if px is None:
                cnt["unpricable_entry"] += 1; continue
            holding = {"ticker": t, "entry_date": diso, "entry_price": px,
                       "entry_bar": idx, "entry_desk_grade": g,
                       "band_lo": c["lo"], "band_hi": c["hi"],
                       "band_def_date": c["def_date"]}
        else:
            if diso in by_date:
                cnt["skipped_holding"] += 1
            if pivot_exit(H[idx - 1], L[idx - 1], C[idx - 1], C[idx]):
                px = PXADJ.get((t, diso))
                if px is None:
                    cnt["unpricable_exit_days"] += 1; continue
                ep = dict(holding)
                ep.update({"status": "closed", "exit_date": diso, "exit_price": px,
                           "exit_reason": "pivot"})
                episodes.append(ep); holding = None
    if holding is not None:
        ep = dict(holding)
        mark = None; mark_date = None
        for j in range(n - 1, holding["entry_bar"] - 1, -1):
            v = PXADJ.get((t, dates[j].isoformat()))
            if v is not None:
                mark, mark_date = v, dates[j].isoformat(); break
        ep.update({"status": "open", "exit_date": mark_date, "exit_price": mark,
                   "exit_reason": "open_mark"})
        episodes.append(ep)
    for ep in episodes:
        ep["return_pct"] = (ep["exit_price"] / ep["entry_price"] - 1) * 100
        bb, ss = ep["entry_date"], ep["exit_date"]
        ep["sessions_held"] = (SIDX[ss] - SIDX[bb]) if bb in SIDX and ss in SIDX else None
        ep.pop("entry_bar", None)
    return episodes, cnt

# ---------------- descriptive: Arm A entries with pure grade-drop exit -------
def grade_drop_version(t, ep):
    """Same entry as an Arm A episode; exit at the first close after the
    Desk grade falls below A (panel sessions, explicit B/C only); the exit
    price is the first non-null close_adj at/after the drop session."""
    entry = ep["entry_date"]
    drop = None
    for s in PANEL_SESSIONS:
        if s <= entry:
            continue
        if s > WIN_END:
            break
        if DESK.get((t, s)) in ("B", "C"):
            drop = s; break
    out = {"ticker": t, "entry_date": entry, "entry_price": ep["entry_price"],
           "price_exit_date": ep["exit_date"], "price_exit_return_pct": ep["return_pct"],
           "price_exit_status": ep["status"]}
    if drop is not None:
        xd, xp = None, None
        for s in PANEL_SESSIONS:
            if s < drop:
                continue
            if s > WIN_END:
                break
            v = PXADJ.get((t, s))
            if v is not None:
                xd, xp = s, v; break
        if xd is not None:
            out.update({"status": "closed", "exit_date": xd, "exit_price": xp,
                        "drop_date": drop,
                        "return_pct": (xp / ep["entry_price"] - 1) * 100})
            return out
    # no drop (or no price at/after it): mark OPEN at last close_adj <= cap
    xd, xp = None, None
    for s in reversed(PANEL_SESSIONS):
        if s > WIN_END or s <= entry:
            continue
        v = PXADJ.get((t, s))
        if v is not None:
            xd, xp = s, v; break
    out.update({"status": "open", "exit_date": xd, "exit_price": xp, "drop_date": drop,
                "return_pct": (xp / ep["entry_price"] - 1) * 100 if xp else None})
    return out

# ---------------- run arms ----------------------------------------------------
BARS_A = {t: load_bars(t, cap=WIN_END) for t in UNIVERSE_A}

def run_tl_arm(universe, filt):
    eps, cnts = [], {}
    for t in universe:
        e, c = run_name_tl(t, BARS_A[t], filt)
        eps.extend(e); cnts[t] = c
    return eps, cnts

print("running baseline (no gate)...", flush=True)
base_eps, base_cnt = run_tl_arm(UNIVERSE_A, None)
print("running Arm A (Desk gate)...", flush=True)
armA_eps, armA_cnt = run_tl_arm(UNIVERSE_A, desk_gate_filter)

# CONTROL 2: identity — always-true filter must reproduce baseline exactly
id_eps, _ = run_tl_arm(UNIVERSE_A, lambda t, i, d, c: True)
def ep_key(e):
    return (e["ticker"], e["entry_date"], e["exit_date"], e["status"],
            round(e["return_pct"], 10))
assert sorted(map(ep_key, id_eps)) == sorted(map(ep_key, base_eps)), \
    "identity control FAILED: always-true gate != baseline"
print("IDENTITY CONTROL: always-true gate reproduces baseline episode-for-episode")

print("running Arm C (dip entry)...", flush=True)
armC_eps, armC_cnt = [], {}
for t in UNIVERSE_CD:
    e, c = run_name_dip(t)
    armC_eps.extend(e); armC_cnt[t] = c

print("running Arm D (zone entry)...", flush=True)
armD_eps, armD_cnt = [], {}
for t in UNIVERSE_CD:
    e, c = run_name_zone(t, BARS_A[t])
    armD_eps.extend(e); armD_cnt[t] = c

# gate streaks for Arm A names
streaks = []
for t in UNIVERSE_A:
    dates_a = [e["entry_date"] for e in armA_eps if e["ticker"] == t]
    streaks.extend(gate_streaks(t, dates_a))
gate_acct = {
    "streaks_total": len(streaks),
    "streaks_with_entry": sum(1 for s in streaks if s["produced_entry"]),
    "gated_out_total": sum(1 for s in streaks if not s["produced_entry"]),
    "gated_out_gate_closed": sum(1 for s in streaks
                                 if not s["produced_entry"] and s["ended_by_drop"]),
    "gated_out_still_open_at_window_end": sum(
        1 for s in streaks if not s["produced_entry"] and not s["ended_by_drop"]),
}

# descriptive grade-drop exits on Arm A entries
gd_eps = [grade_drop_version(e["ticker"], e) for e in armA_eps]

# ---------------- summaries ----------------------------------------------------
def comp(rs):
    v = 1.0
    for r in rs:
        v *= 1 + r / 100
    return (v - 1) * 100

def summarise(eps, universe):
    closed = [e for e in eps if e["status"] == "closed"]
    opn = [e for e in eps if e["status"] == "open"]
    rs = [e["return_pct"] for e in closed]
    per_name = {}
    for t in universe:
        ce = [e for e in closed if e["ticker"] == t]
        oe = [e for e in opn if e["ticker"] == t]
        per_name[t] = {
            "episodes": len(ce) + len(oe), "closed": len(ce), "open": len(oe),
            "wins": sum(1 for e in ce if e["return_pct"] > 0),
            "win_rate_pct": (100 * sum(1 for e in ce if e["return_pct"] > 0) / len(ce)) if ce else None,
            "mean_return_pct": statistics.mean([e["return_pct"] for e in ce]) if ce else None,
            "median_return_pct": statistics.median([e["return_pct"] for e in ce]) if ce else None,
            "sum_return_pp": sum(e["return_pct"] for e in ce) if ce else None,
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
        "mean_sessions_held": statistics.mean(
            [e["sessions_held"] for e in closed if e["sessions_held"] is not None]) if closed else None,
        "exit_reasons": {r: sum(1 for e in closed if e["exit_reason"] == r)
                         for r in ("pivot", "trendline", "both")},
        "names_with_closed_episodes": sum(1 for v in per_name.values() if v["closed"] > 0),
    }
    return agg, per_name

def legs_vs(agg, base):
    return {
        "i_win_rate_ge_base_plus_5pp": (agg["win_rate_pct"] is not None and base["win_rate_pct"] is not None
                                        and agg["win_rate_pct"] >= base["win_rate_pct"] + 5.0),
        "ii_median_gt_base_and_positive": (agg["median_return_pct"] is not None and base["median_return_pct"] is not None
                                           and agg["median_return_pct"] > base["median_return_pct"]
                                           and agg["median_return_pct"] > 0),
        "iii_aggregate_sum_ge_base": (agg["sum_return_pp"] is not None and base["sum_return_pp"] is not None
                                      and agg["sum_return_pp"] >= base["sum_return_pp"]),
    }

base_agg, base_pn = summarise(base_eps, UNIVERSE_A)
armA_agg, armA_pn = summarise(armA_eps, UNIVERSE_A)
baseCD_eps = [e for e in base_eps if e["ticker"] in UNIVERSE_CD]
baseCD_agg, baseCD_pn = summarise(baseCD_eps, UNIVERSE_CD)
armC_agg, armC_pn = summarise(armC_eps, UNIVERSE_CD)
armD_agg, armD_pn = summarise(armD_eps, UNIVERSE_CD)

verdicts = {}
for name, agg, base in (("A", armA_agg, base_agg),
                        ("C", armC_agg, baseCD_agg),
                        ("D", armD_agg, baseCD_agg)):
    lg = legs_vs(agg, base)
    verdicts[name] = {"legs": lg, "passes": all(lg.values()),
                      "baseline_used": "32-name" if name == "A" else "matched 21-name"}
verdicts["C_vs_full_baseline"] = legs_vs(armC_agg, base_agg)
verdicts["D_vs_full_baseline"] = legs_vs(armD_agg, base_agg)

gd_closed = [e for e in gd_eps if e["status"] == "closed"]
gd_open = [e for e in gd_eps if e["status"] == "open"]
gd_stats = {
    "entries": len(gd_eps), "closed": len(gd_closed), "open": len(gd_open),
    "win_rate_pct": (100 * sum(1 for e in gd_closed if e["return_pct"] > 0) / len(gd_closed)) if gd_closed else None,
    "median_return_pct": statistics.median([e["return_pct"] for e in gd_closed]) if gd_closed else None,
    "mean_return_pct": statistics.mean([e["return_pct"] for e in gd_closed]) if gd_closed else None,
    "sum_return_pp_closed": sum(e["return_pct"] for e in gd_closed) if gd_closed else None,
    "open_marked_sum_pp": sum(e["return_pct"] for e in gd_open if e["return_pct"] is not None),
    "mean_price_exit_return_same_entries_closed_only": armA_agg["mean_return_pct"],
}

results = {
    "test": 57, "date": "2026-11-11",
    "window": [WIN_START, WIN_END],
    "data_caveat": ("Desk grades are the desk's 'Recalculated grade' point-in-time replay "
                    "under current rules (history vintage asof 2026-11-04), NOT "
                    "as-published-at-the-time grades. Design evidence one notch below "
                    "true out-of-sample; #56 forward is the confirmatory leg."),
    "panel_validation": PANEL_VALIDATION,
    "controls": {"builder_fidelity": fidelity,
                 "identity_always_true_gate": "reproduces baseline episode-for-episode (asserted)"},
    "universes": {"A_and_baseline": UNIVERSE_A, "C_and_D": UNIVERSE_CD},
    "baseline": {"aggregate": base_agg, "per_name": base_pn,
                 "counters": {t: base_cnt[t] for t in UNIVERSE_A}},
    "baseline_matched_CD": {"aggregate": baseCD_agg, "per_name": baseCD_pn},
    "armA": {"aggregate": armA_agg, "per_name": armA_pn,
             "counters": {t: armA_cnt[t] for t in UNIVERSE_A}},
    "armB": {"status": "NOT RUN — forward-only",
             "reason": ("No point-in-time daily P(drawdown worse than 15%) series exists. "
                        "Risk predictions exist only at the 52 reset dates "
                        "(risk_model_rows.csv, 2,637 rows) from models described in "
                        "h3-paper-trading/risk_models_fitted.json as 'tune-trained only "
                        "(forward window ends <= 2024-12-31)... No re-fit' — applying that "
                        "frozen model to entries inside 2022-10 -> 2024-12 would grade them "
                        "with a model trained on those periods' outcomes (lookahead), and "
                        "its feature vector is sampled on the reset grid. A walk-forward "
                        "daily refit build is a separate test (same basis as #54-V3's "
                        "registered drop). In #56 the veto is handled by logging risk "
                        "values forward at each gate event.")},
    "armC": {"aggregate": armC_agg, "per_name": armC_pn,
             "counters": {t: armC_cnt[t] for t in UNIVERSE_CD}},
    "armD": {"aggregate": armD_agg, "per_name": armD_pn,
             "counters": {t: armD_cnt[t] for t in UNIVERSE_CD}},
    "gate_accounting": gate_acct,
    "grade_drop_descriptive": gd_stats,
    "verdicts": verdicts,
}
json.dump(results, open(os.path.join(OUTDIR, "results.json"), "w"), indent=1, default=str)

# ---------------- CSVs ----------------------------------------------------------
COLS = ["arm", "ticker", "entry_date", "entry_price", "exit_date", "exit_price",
        "exit_reason", "status", "return_pct", "sessions_held", "entry_desk_grade",
        "line_a1_date", "line_a1_price", "line_a2_date", "line_a2_price",
        "open_drop_pct", "band_lo", "band_hi", "band_def_date"]
def write_eps(fname, arm, eps):
    with open(os.path.join(OUTDIR, fname), "w", newline="") as f:
        w = csv.writer(f); w.writerow(COLS)
        for e in sorted(eps, key=lambda x: (x["ticker"], x["entry_date"])):
            w.writerow([arm, e["ticker"], e["entry_date"], round(e["entry_price"], 4),
                        e["exit_date"], round(e["exit_price"], 4) if e["exit_price"] else None,
                        e["exit_reason"], e["status"], round(e["return_pct"], 2),
                        e["sessions_held"], e.get("entry_desk_grade"),
                        e.get("a1_date"), e.get("a1_price"), e.get("a2_date"), e.get("a2_price"),
                        round(e["open_drop_pct"], 2) if e.get("open_drop_pct") is not None else None,
                        e.get("band_lo"), e.get("band_hi"), e.get("band_def_date")])
write_eps("baseline_episodes.csv", "BASELINE", base_eps)
write_eps("armA_episodes.csv", "A", armA_eps)
write_eps("armC_episodes.csv", "C", armC_eps)
write_eps("armD_episodes.csv", "D", armD_eps)
with open(os.path.join(OUTDIR, "armA_gradedrop_episodes.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["ticker", "entry_date", "entry_price", "status", "drop_date", "exit_date",
                "exit_price", "return_pct", "price_exit_date", "price_exit_status",
                "price_exit_return_pct"])
    for e in sorted(gd_eps, key=lambda x: (x["ticker"], x["entry_date"])):
        w.writerow([e["ticker"], e["entry_date"], round(e["entry_price"], 4), e["status"],
                    e.get("drop_date"), e["exit_date"],
                    round(e["exit_price"], 4) if e["exit_price"] else None,
                    round(e["return_pct"], 2) if e["return_pct"] is not None else None,
                    e["price_exit_date"], e["price_exit_status"],
                    round(e["price_exit_return_pct"], 2)])
with open(os.path.join(OUTDIR, "gate_streaks.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["ticker", "start", "end", "sessions", "entries", "produced_entry",
                "ended_by_drop"])
    for s in sorted(streaks, key=lambda x: (x["ticker"], x["start"])):
        w.writerow([s["ticker"], s["start"], s["end"], s["sessions"], s["entries"],
                    s["produced_entry"], s["ended_by_drop"]])

for name, agg in (("BASELINE(32)", base_agg), ("BASELINE-CD(21)", baseCD_agg),
                  ("A", armA_agg), ("C", armC_agg), ("D", armD_agg)):
    print(f"{name}: closed {agg['closed']} open {agg['open']} win {agg['win_rate_pct']} "
          f"median {agg['median_return_pct']} mean {agg['mean_return_pct']} sum {agg['sum_return_pp']}")
print("GATE ACCOUNTING:", json.dumps(gate_acct))
print("GRADE-DROP DESCRIPTIVE:", json.dumps(gd_stats, default=str))
print("VERDICTS:", json.dumps(verdicts, indent=1))
print("wrote desk-gate-backtest/results.json + episode CSVs")
