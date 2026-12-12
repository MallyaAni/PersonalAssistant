#!/usr/bin/env python3
"""
ADDENDUM to register row #38 (2026-11-09, trendline-quality fix). Paper only.
Re-validates variant C with the zone/trendline leg's trendline component
restricted to ACTIVE descending trendlines: in leg_zt clause (a), a line
already broken by an earlier close (any close strictly between the second
anchor and the reset bar above the line, point-in-time — only closes
available at the reset date, no lookahead) no longer makes the leg true.
Zone clauses (b)/(c) unchanged. New variant key: C_ACT. Everything else is
test #38's harness verbatim; #38's own figures are re-computed in the same
run and asserted (common n=217, C separation +8.11pp, C portfolio +268.8% /
Sharpe 1.62, controls +270.3% / +271.0%) before C_ACT is trusted.
Results: ensemble_leg_active_results.json. NOT a new test number.

--- Original #38 header follows ---
Papers-ensemble 9/21-leg test — register row #38. Paper only.
No trades placed. Does NOT change the paper trade, the dashboard, any cron
or hook, or grades.json. The daily notes keep variant A until Ani decides.

PRE-REGISTERED in experiment-register.md (row #38 + pre-registration
section) BEFORE this script was run. Summary of the frozen design:

- QUESTION: the sec.0d papers ensemble in both daily-note crons gates Buys
  with 2-of-3 {9/21 EMA agreement, 12-month return sign, 50/200 agreement}.
  Does the 9/21 leg earn its place? Ani's rule: whichever variant returns
  the best backtested results over multiple names wins.
- LEGS (at reset close t, adjusted closes ADJ):
  leg921   = EMA9 > EMA21 (k=2/(n+1), seeded at panel start, full-history
             recursion — the grading harness's convention).
  leg12m   = ADJ[t]/ADJ[t-252] - 1 > 0 (UNDEFINED for t < 252).
  leg50200 = EMA50 > EMA200 (golden-cross state; the cron text says only
             "50/200 agreement" — choice recorded in the register; the
             price>EMA200 reading is a footnote robustness check only).
  legZT    = point-in-time zone/trendline state, replicating
             h3-paper-trading/build_zones_trendlines.py on raw OHLC from
             data/prices/<T>.csv, trailing 252 bars <= t (the builder's
             1y fetch window): confirmed fractal pivots (5 bars each side,
             pivot at bar i used only when i+5 <= t), ATR(14) the builder's
             way, major points >= 20 sessions apart (greedy, newest),
             descending trendline through the last two major swing highs
             (later high lower), extrapolated per calendar day exactly as
             the builder's trendline(), support zones = builder's
             cluster() over swing lows with width 0.5*ATR(14).
             legZT TRUE iff (a) a descending trendline exists and
             close[t] > its value at t; OR (b) close[t] inside a support
             zone; OR (c) close[t] above the nearest support zone's hi by
             <= 0.5*ATR(14). < 35 bars <= t, no ATR, or no evaluable
             clause -> FALSE (counted).
- VARIANTS: A = >=2 of {leg921, leg12m, leg50200} (current).
            B = leg12m AND leg50200 (leg dropped).
            C = >=2 of {legZT, leg12m, leg50200} (leg replaced).
            D = no gate (control).
  Undefined leg12m: signal level excludes the signal from ALL variants
  (common sample); portfolio level counts it FALSE for A/B/C alike.
- SIGNAL LEVEL (primary): every A-grade name-reset in
  h3-paper-trading/grade_actions_history.json; forward label = 20-session
  excess vs SPY. Per variant: pass/block n, mean/median excess, separation
  (pass mean - block mean), indicative Welch t.
- PORTFOLIO LEVEL (secondary): run_grade copied verbatim, cost = 0
  (PRICE-ONLY), one change — when flat at a reset, A candidates in
  conviction order, enter the first whose gate passes; none passes -> park
  (run_grade's own park mechanics). Exits unchanged; held names are never
  gate-exited. Corrected #34/#37 evaluation (blend_curve + norm_curve).
- HARD-STOP CONTROL: D must reproduce price-only flat H3 +271.0% overall
  (G1 +44.7 / G2 +81.7 / G3 +40.7) and unmodified costed run_grade +270.3%.
- VERDICT RULE (frozen): material margin = 1.0pp of mean separation.
  A beats B and C by >= 1.0pp and A portfolio within 10pp of the best
  gated variant -> KEEP A. Else C >= A and C >= B -> REPLACE WITH C.
  Else B beats A and C by >= 1.0pp -> DROP TO B. Else all separations
  within +/-1.0pp of zero and D within 10pp of best gated -> DROP THE
  GATE. Otherwise -> "no material difference", recommend C if C >= A
  descriptively else B.

EVIDENCE RULE (Ani, 2026-11-08): trust ONLY the repo's grading logic.
"""
import sys, json, math
from datetime import date as _date
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
START_CAP = 10000.0

# ---------------- reuse the grading-test panels (exact, as tests #34/#37) ----
_gpath = f"{OUT}/grading-system-test-2026-11-08.py"
_glines = open(_gpath).read().splitlines()
assert _glines[802].strip().startswith("# ---------------- run H1, H2"), \
    f"grading-test run section moved: line 803 is {_glines[802][:60]!r}"
G = {"__name__": "grading_test_prefix"}
exec("\n".join(_glines[:802]), G)
GR = G["G2"]; CV = G["C2"]              # H2 grades / summed conviction (daily, PIT)
UNIVERSE = G["UNIVERSE"]
cal = G["cal"]; T = G["T"]; N = G["N"]; uix = G["uix"]
ADJ = G["ADJ"]; SPY_ADJ = G["SPY_ADJ"]
start_idx = G["start_idx"]; RESETS = sorted(G["RESETS"])
ORD = G["ORD"]; GRADES = G["GRADES"]
run_grade_orig = G["run_grade"]; blend_curve = G["blend_curve"]
print("grading-test panels reused (exec prefix to line 802)", flush=True)

DATE2IDX = {d.date().isoformat(): i for i, d in enumerate(cal)}

# ---------------- corrected evaluation (verbatim from test #37) -------------
def stats(values, dates):
    v = np.array(values, dtype=float); d = pd.DatetimeIndex(dates)
    total = v[-1] / v[0] - 1
    rets = np.diff(v) / v[:-1]
    sharpe = float(np.mean(rets) / np.std(rets) * np.sqrt(252)) if np.std(rets) > 0 else 0.0
    peak = np.maximum.accumulate(v); dd = v / peak - 1; mdd = float(dd.min())
    yrs = (d[-1] - d[0]).days / 365.25
    ann = (1 + total) ** (1 / yrs) - 1 if yrs > 0 else 0
    calmar = float(ann / abs(mdd)) if mdd != 0 else 0.0
    return {"total": float(total), "final": float(v[-1]), "ann": float(ann),
            "sharpe": float(sharpe), "maxDD": float(mdd), "calmar": float(calmar)}

def slice_norm(values, dates):
    v = list(values[start_idx:]); d = list(dates[start_idx:])
    scale = START_CAP / v[0]
    return [x * scale for x in v], pd.DatetimeIndex(d)

def sub_stats(values, dates, a, b):
    s = pd.Series(values, index=pd.DatetimeIndex(dates)).loc[a:b]
    if len(s) < 2:
        return None
    return stats(list(s.values), s.index)

def norm_curve(values, dates):
    v = list(values); d = pd.DatetimeIndex(dates)
    scale = START_CAP / v[0]
    return [x * scale for x in v], d

G1 = ("2022-10-03", "2023-12-29"); G2 = ("2024-01-02", "2025-10-24"); G3 = ("2025-10-27", "2026-11-06")

def evaluate_blended(sleeve_values):
    vals, dates = blend_curve(sleeve_values)
    nv, nd = norm_curve(vals, dates)
    return {"overall": stats(nv, nd),
            "G1": sub_stats(nv, nd, *G1), "G2": sub_stats(nv, nd, *G2),
            "G3": sub_stats(nv, nd, *G3)}

# ---------------- EMAs on ADJ (NaN-aware, harness convention) ---------------
def ema_panel(X, span):
    k = 2.0 / (span + 1.0)
    out = np.full(X.shape, np.nan)
    for j in range(X.shape[1]):
        e = np.nan
        col = X[:, j]
        for i in range(X.shape[0]):
            v = col[i]
            if np.isfinite(v):
                e = v if not np.isfinite(e) else v * k + e * (1 - k)
                out[i, j] = e
    return out

EMA9 = ema_panel(ADJ, 9); EMA21 = ema_panel(ADJ, 21)
EMA50 = ema_panel(ADJ, 50); EMA200 = ema_panel(ADJ, 200)
print("EMA panels computed", flush=True)

# ---------------- legZT: builder-method zones/trendlines, point-in-time -----
PIVOT_WINDOW = 5; CLUSTER_ATR_FRAC = 0.5; MAJOR_GAP = 20; TRAIL_BARS = 252

_raw = {}
def load_raw(t):
    if t in _raw:
        return _raw[t]
    try:
        df = pd.read_csv(f"{OUT}/data/prices/{t}.csv")
    except FileNotFoundError:
        _raw[t] = None; return None
    dates = [_date.fromisoformat(x) for x in df["Date"]]
    _raw[t] = (dates, df["High"].to_numpy(float), df["Low"].to_numpy(float),
               df["Close"].to_numpy(float))
    return _raw[t]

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

def _cluster(points, width):
    clusters = []
    for idx, price in points:
        placed = False
        for c in clusters:
            if abs(price - c["seed"]) <= width:
                c["lo"] = min(c["lo"], price); c["hi"] = max(c["hi"], price)
                placed = True; break
        if not placed:
            clusters.append({"seed": price, "lo": price, "hi": price})
    return clusters

def _major(points):
    kept = []
    for idx, price in reversed(points):
        if not kept or kept[-1][0] - idx >= MAJOR_GAP:
            kept.append((idx, price))
    return list(reversed(kept))

ZT_DIAG = {"tl_clause_suppressed": 0}

def leg_zt(ticker, reset_iso, active_only=False):
    """Returns (bool, reason). Point-in-time: only bars <= reset date."""
    raw = load_raw(ticker)
    if raw is None:
        return False, "no_data"
    dates, H, L, C = raw
    rd = _date.fromisoformat(reset_iso)
    # last bar <= reset date
    tbar = -1
    for i, d in enumerate(dates):
        if d <= rd:
            tbar = i
        else:
            break
    if tbar < 0 or tbar + 1 < 35:
        return False, "insufficient_bars"
    w0 = max(0, tbar - TRAIL_BARS + 1)
    Hh, Ll, Cc = H[w0:tbar + 1], L[w0:tbar + 1], C[w0:tbar + 1]
    dts = dates[w0:tbar + 1]
    atr = _atr14(Hh, Ll, Cc)
    if atr is None:
        return False, "no_atr"
    close = Cc[-1]
    highs, lows = _swing_points(Hh, Ll)
    # (a) above descending trendline through last two major swing highs
    mh = _major(highs)
    if len(mh) >= 2 and mh[-1][1] < mh[-2][1]:
        (i1, p1), (i2, p2) = mh[-2], mh[-1]
        days = (dts[i2] - dts[i1]).days or 1
        slope = (p2 - p1) / days
        tl_val = p2 + slope * (rd - dts[i2]).days
        if close > tl_val:
            if not active_only:
                return True, "above_desc_tl"
            # ADDENDUM (active-only): ineligible if any close strictly
            # between the second anchor and the reset bar already crossed
            # above the line (point-in-time; the reset bar's own close is
            # the fresh cross being tested, not an earlier break).
            broken_earlier = False
            for k in range(i2 + 1, len(Cc) - 1):
                if Cc[k] > p2 + slope * (dts[k] - dts[i2]).days:
                    broken_earlier = True
                    break
            if not broken_earlier:
                return True, "above_desc_tl_active"
            ZT_DIAG["tl_clause_suppressed"] += 1
            # fall through — zone clauses may still make the leg true
    # (b)/(c) support zones from swing lows
    sup = _cluster(lows, CLUSTER_ATR_FRAC * atr)
    for z in sup:
        if z["lo"] <= close <= z["hi"]:
            return True, "inside_support_zone"
    below = [z for z in sup if z["hi"] < close]
    if below:
        nearest = max(below, key=lambda z: z["hi"])
        if close - nearest["hi"] <= CLUSTER_ATR_FRAC * atr:
            return True, "resting_on_support"
    if not sup:
        return False, "no_support_zone"
    return False, "neither"

# ---------------- A-grade signal population (history file) ------------------
hist = json.load(open(f"{OUT}/h3-paper-trading/grade_actions_history.json"))
signals = []          # dicts: ticker, reset_idx, reset_date, fwd_excess (or None)
n_hist_A = 0
for t, recs in hist["actions"].items():
    for r in recs:
        if r["grade"] != "A":
            continue
        n_hist_A += 1
        i = DATE2IDX[r["reset_date"]]
        j = uix[t]
        assert int(GR[i, j]) >= ORD["A"], f"history/panel grade mismatch {t} {r['reset_date']}"
        fwd = None
        if i + 20 < T and np.isfinite(ADJ[i, j]) and np.isfinite(ADJ[i + 20, j]) \
           and np.isfinite(SPY_ADJ[i]) and np.isfinite(SPY_ADJ[i + 20]):
            fwd = float(ADJ[i + 20, j] / ADJ[i, j] - 1 - (SPY_ADJ[i + 20] / SPY_ADJ[i] - 1))
        leg12 = None
        if i >= 252 and np.isfinite(ADJ[i, j]) and np.isfinite(ADJ[i - 252, j]):
            leg12 = bool(ADJ[i, j] / ADJ[i - 252, j] - 1 > 0)
        zt, zt_reason = leg_zt(t, r["reset_date"])
        zt_act, zt_act_reason = leg_zt(t, r["reset_date"], active_only=True)
        signals.append({
            "ticker": t, "reset_idx": i, "reset_date": r["reset_date"],
            "fwd_excess": fwd,
            "leg921": bool(EMA9[i, j] > EMA21[i, j]),
            "leg12m": leg12,
            "leg50200": bool(EMA50[i, j] > EMA200[i, j]),
            "leg50200_alt": bool(ADJ[i, j] > EMA200[i, j]),
            "legZT": bool(zt), "legZT_reason": zt_reason,
            "legZT_active": bool(zt_act), "legZT_active_reason": zt_act_reason,
        })
print(f"A signals: history={n_hist_A}, with fwd window={sum(1 for s in signals if s['fwd_excess'] is not None)}, "
      f"leg12m undefined={sum(1 for s in signals if s['leg12m'] is None)}", flush=True)

def gate_pass(variant, s, alt50200=False):
    l12 = s["leg12m"]
    l50 = s["leg50200_alt"] if alt50200 else s["leg50200"]
    if variant == "A":
        return (s["leg921"] + bool(l12) + l50) >= 2
    if variant == "B":
        return bool(l12) and l50
    if variant == "C":
        return (s["legZT"] + bool(l12) + l50) >= 2
    if variant == "C_ACT":
        return (s["legZT_active"] + bool(l12) + l50) >= 2
    if variant == "D":
        return True
    raise ValueError(variant)

# ---------------- SIGNAL LEVEL ----------------------------------------------
common = [s for s in signals if s["fwd_excess"] is not None and s["leg12m"] is not None]
print(f"signal-level common sample n={len(common)}", flush=True)

def welch_t(a, b):
    a = np.asarray(a, float); b = np.asarray(b, float)
    if len(a) < 2 or len(b) < 2:
        return None
    va, vb = np.var(a, ddof=1), np.var(b, ddof=1)
    se = math.sqrt(va / len(a) + vb / len(b))
    if se == 0:
        return None
    return float((np.mean(a) - np.mean(b)) / se)

def group_stats(rows):
    if not rows:
        return {"n": 0, "mean": None, "median": None}
    v = np.array([r["fwd_excess"] for r in rows])
    return {"n": int(len(v)), "mean": float(np.mean(v)), "median": float(np.median(v)),
            "win_rate": float((v > 0).mean())}

sig_results = {}
for var in ["A", "B", "C", "C_ACT", "D"]:
    ps = [s for s in common if gate_pass(var, s)]
    bl = [s for s in common if not gate_pass(var, s)]
    gp, gb = group_stats(ps), group_stats(bl)
    sep = (gp["mean"] - gb["mean"]) if (gp["mean"] is not None and gb["mean"] is not None) else None
    sig_results[var] = {"pass": gp, "block": gb, "separation": sep,
                        "welch_t": welch_t([s["fwd_excess"] for s in ps],
                                           [s["fwd_excess"] for s in bl]) if bl else None}
# robustness footnote: A with the alternative 50/200 reading (price > EMA200)
ps = [s for s in common if gate_pass("A", s, alt50200=True)]
bl = [s for s in common if not gate_pass("A", s, alt50200=True)]
gp, gb = group_stats(ps), group_stats(bl)
sig_results["A_alt50200"] = {"pass": gp, "block": gb,
                             "separation": (gp["mean"] - gb["mean"]) if gb["mean"] is not None else None}

leg_rates = {k: float(np.mean([s[k] for s in common])) for k in ["leg921", "leg12m", "leg50200", "legZT", "legZT_active"]}
zt_reasons = {}
for s in signals:
    zt_reasons[s["legZT_reason"]] = zt_reasons.get(s["legZT_reason"], 0) + 1
zt_act_reasons = {}
for s in signals:
    zt_act_reasons[s["legZT_active_reason"]] = zt_act_reasons.get(s["legZT_active_reason"], 0) + 1
leg_flips_common = [s for s in common if s["legZT"] and not s["legZT_active"]]
print(f"legZT flips (common sample, True -> False under active-only): {len(leg_flips_common)}; "
      f"tl-clause suppressions (all A signals): {ZT_DIAG['tl_clause_suppressed']}", flush=True)

# ---------------- gated sleeve (run_grade verbatim + entry gate) ------------
def run_grade_gated(grades, conviction, cost=0.0, variant="D"):
    """run_grade copied from grading-system-test-2026-11-08.py; the ONLY
    change: when flat at a reset, A candidates are taken in conviction
    order and the sleeve enters the first whose gate passes for `variant`
    (gate=None path = variant D reproduces the original exactly)."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0
    gate_stats = {"entries": 0, "top_pick_blocked": 0, "fallthrough_entries": 0,
                  "parked_by_gate": 0}
    sig_by_key = {(s["reset_idx"], s["ticker"]): s for s in signals}
    for i, dt in enumerate(cal):
        if holding is not None:
            j = uix[holding]
            prev = float(ADJ[i-1, j]) if i > 0 else float(ADJ[i, j])
            cur = float(ADJ[i, j])
            value = value * (cur / prev)
            if i >= start_idx:
                in_days += 1
        elif park_shares > 0:
            value = park_shares * float(SPY_ADJ[i])
            if i >= start_idx:
                park_days += 1
        if i in RESETS:
            if holding is not None:
                if int(grades[i, uix[holding]]) < ORD["A"]:
                    exit_val = value * (1 - cost)
                    trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                                   "in_px": entry_px, "out_px": float(ADJ[i, uix[holding]]),
                                   "net": exit_val / entry_val - 1, "hold_days": i - entry_idx,
                                   "entry_grade": None})
                    value = exit_val; holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None
            if holding is None:
                cands = [(float(conviction[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(grades[i, j]) >= ORD["A"]]
                if cands:
                    cands.sort(reverse=True)
                    chosen = None
                    for k, (cv_, t) in enumerate(cands):
                        if variant == "D":
                            chosen = t; break
                        s = sig_by_key.get((i, t))
                        # leg12m undefined at portfolio level counts FALSE (pre-reg):
                        # gate_pass already treats None leg12m as False via bool().
                        if s is not None and gate_pass(variant, s):
                            chosen = t; break
                    if chosen is None:
                        gate_stats["parked_by_gate"] += 1
                        if park_shares == 0:
                            park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                            value = park_shares * float(SPY_ADJ[i])
                    else:
                        if variant != "D":
                            if chosen != cands[0][1]:
                                gate_stats["top_pick_blocked"] += 1
                                gate_stats["fallthrough_entries"] += 1
                            gate_stats["entries"] += 1
                        t = chosen; j = uix[t]
                        px = float(ADJ[i, j])
                        if park_shares > 0:
                            value = park_shares * float(SPY_ADJ[i]) * (1 - cost); park_shares = 0.0
                        invest = value * (1 - cost)
                        holding = t; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
                        value = invest
                        trades.append({"ticker": t, "in": str(dt.date()), "out": None,
                                       "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                       "entry_grade": GRADES[3 - int(grades[i, j])]})
                elif park_shares == 0:
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
        values.append(value)
    closed = [tr for tr in trades if tr["out"] is not None]
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days, "open": holding,
            "gate_stats": gate_stats}

# attach entry grades on closed trades (same fix-up as the original file)
def attach_entry_grades(res):
    ent = {(e["ticker"], e["in"]): e for e in res["entries"]}
    for tr in res["trades"]:
        e = ent.get((tr["ticker"], tr["in"]))
        if e is not None:
            tr["entry_grade"] = e["entry_grade"]
    return res

# ---------------- CONTROL CHECKS (hard stop) --------------------------------
ctrl_costed = attach_entry_grades(run_grade_orig(GR, CV))            # default COST
ev_costed = evaluate_blended(ctrl_costed["values"])
ctrl_D_orig = attach_entry_grades(run_grade_orig(GR, CV, cost=0.0))  # price-only, unmodified
ev_D_orig = evaluate_blended(ctrl_D_orig["values"])
print(f"CONTROL costed flat H3: {ev_costed['overall']['total']*100:+.1f}% (expect +270.3%)", flush=True)
print(f"CONTROL D (orig run_grade, price-only): {ev_D_orig['overall']['total']*100:+.1f}% "
      f"G1 {ev_D_orig['G1']['total']*100:+.1f} G2 {ev_D_orig['G2']['total']*100:+.1f} "
      f"G3 {ev_D_orig['G3']['total']*100:+.1f} (expect +271.0 / +44.7 / +81.7 / +40.7)", flush=True)
assert abs(ev_costed["overall"]["total"] - 2.703) < 0.01, "costed control failed to reproduce"
assert abs(ev_D_orig["overall"]["total"] - 2.710) < 0.01, "price-only control failed to reproduce"

# ---------------- PORTFOLIO LEVEL -------------------------------------------
port_results = {}
for var in ["A", "B", "C", "C_ACT", "D"]:
    res = attach_entry_grades(run_grade_gated(GR, CV, cost=0.0, variant=var))
    if var == "D":
        assert np.allclose(res["values"], ctrl_D_orig["values"]), "gated-runner D != original run_grade"
    ev = evaluate_blended(res["values"])
    port_results[var] = {"overall": ev["overall"], "G1": ev["G1"], "G2": ev["G2"], "G3": ev["G3"],
                         "gate_stats": res["gate_stats"],
                         "trades": [{"ticker": t["ticker"], "in": t["in"], "out": t["out"],
                                     "net": t["net"]} for t in res["entries"]]}
    print(f"PORT {var}: {ev['overall']['total']*100:+.1f}% Sh {ev['overall']['sharpe']:.2f} "
          f"DD {ev['overall']['maxDD']*100:.1f}% | G1 {ev['G1']['total']*100:+.1f} "
          f"G2 {ev['G2']['total']*100:+.1f} G3 {ev['G3']['total']*100:+.1f} | "
          f"gate {res['gate_stats']}", flush=True)

# ---------------- ADDENDUM COMPARISON (not a new verdict tree) ---------------
sepB = sig_results["B"]["separation"]; sepC = sig_results["C"]["separation"]
sepCA = sig_results["C_ACT"]["separation"]
portA = port_results["A"]["overall"]; portC = port_results["C"]["overall"]
portCA = port_results["C_ACT"]["overall"]

# Hard reproduction asserts vs test #38's published figures.
assert len(common) == 217, f"common sample n={len(common)} != 217"
assert abs(sepC - 0.0811) < 0.002, f"C separation {sepC*100:+.2f}pp != #38 +8.11pp"
assert abs(portC["total"] - 2.688) < 0.01, f"C portfolio {portC['total']*100:+.1f}% != #38 +268.8%"
assert abs(portC["sharpe"] - 1.62) < 0.02, f"C Sharpe {portC['sharpe']:.2f} != #38 1.62"
print("REPRODUCTION OK: n=217, C sep +8.11pp, C portfolio +268.8% / Sh 1.62 (all match #38)", flush=True)

sep_below_B = sepCA < sepB                      # task threshold: drops below B's +7.67pp
port_below_A = portCA["total"] < portA["total"]  # task threshold: falls below A (+255.2%)
material = bool(sep_below_B or port_below_A)
conclusion = (
    "MATERIAL CHANGE: active-only trendlines weaken variant C past a registered threshold "
    f"({'separation below B' if sep_below_B else ''}{' + ' if sep_below_B and port_below_A else ''}"
    f"{'portfolio below A' if port_below_A else ''}) — DO NOT silently swap definitions; "
    "parent takes it back to Ani."
    if material else
    "NO MATERIAL CHANGE: variant C with active-only trendlines stays within the #38 picture "
    "(separation not below B's; portfolio not below A's) — the #38 recommendation (replace "
    "with C) survives the stricter, correct trendline definition.")
print(f"\nADDENDUM — C (mechanical lines) vs C_ACT (active-only trendlines):", flush=True)
print(f"  signal separation: C {sepC*100:+.2f}pp -> C_ACT {sepCA*100:+.2f}pp "
      f"(B {sepB*100:+.2f}pp; below B: {sep_below_B})", flush=True)
print(f"  portfolio: C {portC['total']*100:+.1f}% Sh {portC['sharpe']:.2f} -> "
      f"C_ACT {portCA['total']*100:+.1f}% Sh {portCA['sharpe']:.2f} DD {portCA['maxDD']*100:.1f}% "
      f"(A {portA['total']*100:+.1f}%; below A: {port_below_A})", flush=True)
print(f"  leg flips in common sample: {len(leg_flips_common)}; "
      f"trendline-clause suppressions (all A signals): {ZT_DIAG['tl_clause_suppressed']}", flush=True)
print(f"  CONCLUSION: {conclusion}", flush=True)

results = {
    "addendum_to_test": 38, "date": "2026-11-09",
    "change": "Variant C's zone/trendline leg: clause (a) (close above descending trendline) "
              "restricted to ACTIVE lines — a line already broken by any close strictly "
              "between its second anchor and the reset bar (point-in-time) no longer counts. "
              "Zone clauses unchanged. Everything else is #38's harness verbatim.",
    "reproduction_of_38": {"common_n": len(common), "C_separation_pp": sepC * 100,
                           "C_portfolio_total_pct": portC["total"] * 100,
                           "C_portfolio_sharpe": portC["sharpe"]},
    "signal_level": {v: sig_results[v] for v in ["A", "B", "C", "C_ACT", "D"]},
    "portfolio_level": {v: {k: port_results[v][k] for k in ["overall", "G1", "G2", "G3", "gate_stats"]}
                        for v in ["A", "B", "C", "C_ACT", "D"]},
    "leg_flips_common_sample": [{"ticker": s["ticker"], "reset_date": s["reset_date"],
                                  "reason_was": s["legZT_reason"],
                                  "reason_now": s["legZT_active_reason"]}
                                 for s in leg_flips_common],
    "tl_clause_suppressions_all_A_signals": ZT_DIAG["tl_clause_suppressed"],
    "thresholds": {"separation_below_B_pp": sepB * 100, "portfolio_below_A_pct": portA["total"] * 100},
    "material_change": material,
    "conclusion": conclusion,
}
json.dump(results, open(f"{OUT}/ensemble_leg_active_results.json", "w"), indent=1, default=str)
print("wrote ensemble_leg_active_results.json", flush=True)
