#!/usr/bin/env python3
"""
Market-sentiment gate test — register row #27. Paper only. No trades placed.
Does NOT change the paper trade (flat H3 keeps running as defined).

QUESTION (Ani, 2026-11-08): the H3 grade system does not consider market
sentiment — specifically the AI-crash regime (Nov 4-6, 2025 midterm-driven
selloff). The concrete case: the SNDK per-name signal bought Nov 11, 2025 at
$271.58, sold Dec 10, 2025 at $232.86 (-14.3%), rebought Jan 9, 2026 at
$377.41 (+62% from the sell). It sold low and bought back higher. Would a
market-sentiment gate have avoided that whipsaw and improved the system?

PRE-REGISTERED SPEC (fixed before running; see the .md header — nothing
below was changed after seeing results):
- Window 2022-10-03-2026-11-06, 56-name universe (54 tradeable), $10k,
  7.5 bps/side, 20-session resets anchored 2022-10-03, H2 equal-weight
  no-sentiment grades REUSED from h3-paper-trading/grade_actions_history.json
  (NOT recomputed). 80% SPY / 20% sleeve (flat H3 baseline).
- Walk-forward: tune 2022-10-03-2024-12-31, test 2025-01-02-2026-11-06.
- STRESS at a reset = ANY of (all point-in-time, from closes up to the
  reset): VIX close > 25; QQQ close below its trailing 200-day MA; SPY down
  > 5% over the trailing 20 sessions. VIX = CBOE VIX index (^VIX) daily
  closes via yfinance; QQQ 200-day MA from cached QQQ closes (leg False
  while < 200 closes available — first reset only); SPY 20-session return
  from cached SPY Adj Close. If any gate input cannot be sourced
  point-in-time, the test stops rather than substituting.
- S0 baseline flat H3 — reproduced exactly as a control. NOTE (found during
  this test, §6): the prior pipeline's blended "overall" figures are measured
  from 2023-07-06, not 2022-10-03, because evaluate() re-applied slice_norm
  to the already-sliced blended curve. The as-published H3 is +185.9%
  (Jul-2023 window); the CORRECTED true-window H3 is +270.3%. This test
  validates the engine against the as-published figure AND reports all
  variants on the corrected true window.
- S1 entry gate: no NEW sleeve buys at a reset when stress holds. Exits
  unchanged. If flat and no name passes, park in SPY.
- S2 exit gate: when the sleeve holds a name whose grade falls below A at a
  reset BUT stress holds, HOLD through instead of selling (re-evaluate next
  reset). Entries unchanged. Same rule applied to the per-name SNDK sequence.
- S3 both gates (S1 + S2).
- VERDICT BAR (standard decision gate): beat BOTH SPY and QQQ total return
  overall AND in >= 2 of 3 sub-periods (G1/G2/G3), maxDD no worse than SPY
  by > 5pp, Sharpe >= SPY. Pass only if it passes on test AND overall.
  Plus without-top-trade sensitivity (splice method, validated by
  reproducing known H3 without-MU +114.6% FAIL on S0). A variant passing
  the gate but failing without-top-trade is NOT a candidate.
- ROBUSTNESS (only if a variant passes): re-run the passing variant at
  nearby thresholds (VIX 20 / 30, SPY -3% / -8%, one at a time); a pass
  surviving only at one exact threshold is fragile.
- CASE STUDY: per-variant SNDK Dec 10, 2025 sell (blocked? sold anyway?
  resulting trade outcome) and whether the Nov 11, 2025 buy would have
  been blocked — reported separately from the sleeve P&L (the sleeve never
  held SNDK; it held MU throughout).
- Backtest only. Paper trade stays flat H3.

EVIDENCE RULE (Ani, 2026-11-08): trust ONLY the repo's grading logic.
Nothing else the repo says is used as evidence.
"""
import sys, json, csv
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
DATA = f"{OUT}/data/prices"
COST = 0.00075
START_CAP = 10000.0
TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
UNIVERSE = [t for t in TICKERS if t not in ("SPY", "VIXY")]
ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
GRADES = ("A+", "A", "B", "C")

# ---------------- prices (same loader as prior tests) ----------------
def load(t):
    df = pd.read_csv(f"{DATA}/{t}.csv", index_col=0, parse_dates=True)
    return df[~df.index.duplicated(keep="last")].sort_index()

prices, adj = {}, {}
for t in TICKERS:
    df = load(t)
    prices[t] = df["Close"]; adj[t] = df["Adj Close"] if "Adj Close" in df else df["Close"]
cal = prices["SPY"].index
T = len(cal)
N = len(UNIVERSE)
uix = {t: j for j, t in enumerate(UNIVERSE)}
print(f"calendar {cal[0].date()}..{cal[-1].date()} sessions={T} universe={N}", flush=True)
assert abs(float(prices["SPY"].loc["2025-10-27"]) - 685.24) < 0.05
assert abs(float(prices["SPY"].loc["2026-11-06"]) - 735.29) < 0.05

def panel(series_dict):
    return np.column_stack([series_dict[t].reindex(cal).values.astype(float) for t in UNIVERSE])
ADJ = panel(adj)
SPY_ADJ = adj["SPY"].reindex(cal).values.astype(float)
QQQ_CLOSE = prices["QQQ"].reindex(cal).values.astype(float)

start_idx = int(cal.get_loc("2022-10-03"))
cal_w = cal[start_idx:]
RESETS = set(range(start_idx, T, 20))
RESET_LIST = sorted(RESETS)
print(f"resets: {len(RESET_LIST)} (first {cal[RESET_LIST[0]].date()}, last {cal[RESET_LIST[-1]].date()})", flush=True)

# ---------------- grades: reuse grade_actions_history.json (do NOT recompute) ----------------
hist = json.load(open(f"{OUT}/h3-paper-trading/grade_actions_history.json"))
assert hist["universe"] == UNIVERSE or set(hist["universe"]) == set(UNIVERSE), "history universe mismatch"
assert hist["reset_anchor"] == "2022-10-03" and hist["reset_every_sessions"] == 20
hist_dates = sorted({a["reset_date"] for rows in hist["actions"].values() for a in rows})
assert len(hist_dates) == 52, f"history has {len(hist_dates)} resets, expected 52"
grid_dates = [str(cal[i].date()) for i in RESET_LIST]
assert hist_dates == grid_dates, "history reset grid != 20-session anchor grid"
G2 = np.zeros((T, N), dtype=int)          # grade ordinal; only reset rows are read
C2 = np.zeros((T, N), dtype=float)         # summed conviction; only reset rows are read
for j, t in enumerate(UNIVERSE):
    rows = {a["reset_date"]: a for a in hist["actions"][t]}
    assert len(rows) == 52, f"{t}: {len(rows)} history rows"
    for i in RESET_LIST:
        a = rows[str(cal[i].date())]
        G2[i, j] = ORD[a["grade"]]
        C2[i, j] = float(a["conviction"])
print("grades loaded from grade_actions_history.json: 52 resets x 54 names; "
      f"A share at resets {float((G2[RESET_LIST] == ORD['A']).mean()):.3f}", flush=True)

# ---------------- VIX: CBOE VIX index (^VIX) daily closes, yfinance ----------------
import yfinance as yf
vix_raw = yf.download("^VIX", start="2022-01-01", end="2026-11-07", progress=False, auto_adjust=False)
assert vix_raw is not None and len(vix_raw) > 0, "VIX fetch returned nothing — STOP, do not substitute"
vix_close = vix_raw["Close"]
if isinstance(vix_close, pd.DataFrame):
    vix_close = vix_close.iloc[:, 0]
vix_close = pd.Series(vix_close.values, index=pd.DatetimeIndex(vix_close.index)).sort_index()
vix_close = vix_close[~vix_close.index.duplicated(keep="last")]
assert vix_close.index.min() <= cal[0] and vix_close.index.max() >= cal[-1], "VIX coverage does not span the window"
# Point-in-time: VIX close on the session; if no quote that day (calendar
# mismatch), the last known close (never a future one).
vix_on_cal = vix_close.reindex(cal, method="ffill")
n_ffill = int(sum(1 for i in range(T) if cal[i] not in vix_close.index))
assert np.isfinite(vix_on_cal.values).all(), "VIX has NaN after ffill"
vix_on_cal.to_csv(f"{OUT}/data/vix_close.csv", header=["VIX_close"])
print(f"VIX ^VIX closes fetched: {len(vix_close)} quotes {vix_close.index[0].date()}..{vix_close.index[-1].date()}; "
      f"{n_ffill} of {T} sessions carried forward from the last known close; saved to data/vix_close.csv", flush=True)
VIX = vix_on_cal.values.astype(float)

# ---------------- stress (point-in-time, from closes up to the reset) ----------------
def stress_array(vix_thr=25.0, spy_thr=-0.05):
    qqq_ma200 = pd.Series(QQQ_CLOSE).rolling(200, min_periods=200).mean().values
    vix_leg = VIX > vix_thr
    qqq_leg = np.zeros(T, dtype=bool)
    qqq_leg[:] = np.isfinite(qqq_ma200) & (QQQ_CLOSE < qqq_ma200)
    spy_leg = np.zeros(T, dtype=bool)
    spy_leg[20:] = (SPY_ADJ[20:] / SPY_ADJ[:-20] - 1) < spy_thr
    stress = vix_leg | qqq_leg | spy_leg
    return {"stress": stress, "vix": vix_leg, "qqq": qqq_leg, "spy": spy_leg,
            "vix_thr": vix_thr, "spy_thr": spy_thr,
            "qqq_ma200": qqq_ma200}

STRESS = stress_array()
stress = STRESS["stress"]
n_stressed_resets = sum(1 for i in RESET_LIST if stress[i])
print(f"stressed resets: {n_stressed_resets} of {len(RESET_LIST)} "
      f"(VIX leg {sum(1 for i in RESET_LIST if STRESS['vix'][i])}, "
      f"QQQ<200d leg {sum(1 for i in RESET_LIST if STRESS['qqq'][i])}, "
      f"SPY-20d leg {sum(1 for i in RESET_LIST if STRESS['spy'][i])})", flush=True)
for d in ("2025-11-11", "2025-12-10", "2026-01-09"):
    i = int(cal.get_loc(d))
    print(f"  stress {d}: VIX {VIX[i]:.2f} (>{25}: {bool(STRESS['vix'][i])}) | "
          f"QQQ {QQQ_CLOSE[i]:.2f} vs 200d {STRESS['qqq_ma200'][i]:.2f} (below: {bool(STRESS['qqq'][i])}) | "
          f"SPY 20d {SPY_ADJ[i]/SPY_ADJ[i-20]-1:+.2%} (<-5%: {bool(STRESS['spy'][i])}) -> "
          f"STRESS={bool(stress[i])}", flush=True)

# ---------------- evaluation machinery (verbatim logic from sizing-rules test) ----------------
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
    """Rescale a window-aligned curve to START_CAP at its first element WITHOUT
    re-slicing. (evaluate() must NOT call slice_norm on a curve blend_curve
    already sliced: slice_norm assumes full-length (T=1217) input and would
    drop the first 188 sessions, silently moving the window start from
    2022-10-03 to 2023-07-06. That is exactly what the prior pipeline did —
    see §6.)"""
    v = list(values); d = pd.DatetimeIndex(dates)
    scale = START_CAP / v[0]
    return [x * scale for x in v], d

def daily_rets(values):
    v = np.array(values, dtype=float)
    return np.concatenate([[0.0], np.diff(v) / v[:-1]])

def beats_both(total, spy_total, qqq_total):
    return total > spy_total and total > qqq_total
def dd_ok(maxdd, spy_maxdd):
    return maxdd >= spy_maxdd - 0.05
def sharpe_ok(sharpe, spy_sharpe):
    return sharpe >= spy_sharpe

PERIODS = {"overall": ("2022-10-03", "2026-11-06"), "tune": ("2022-10-03", "2024-12-31"), "test": ("2025-01-02", "2026-11-06")}
GATE_PERIODS = {"G1 2022-10-03-2023-12-29": ("2022-10-03", "2023-12-29"),
                "G2 2024-01-02-2025-10-24": ("2024-01-02", "2025-10-24"),
                "G3 2025-10-27-2026-11-06": ("2025-10-27", "2026-11-06")}
TUNE_SUBS = {"G1 2022-10-03-2023-12-29": ("2022-10-03", "2023-12-29"),
             "2024 2024-01-02-2024-12-31": ("2024-01-02", "2024-12-31")}
TEST_SUBS = {"2025 Jan-Oct 2025-01-02-2025-10-24": ("2025-01-02", "2025-10-24"),
             "G3 2025-10-27-2026-11-06": ("2025-10-27", "2026-11-06")}

def bench_curve(t):
    s = adj[t].reindex(cal).loc["2022-10-03":"2026-11-06"]
    return [x * (START_CAP / s.iloc[0]) for x in s.values], s.index
spy_v, spy_d = bench_curve("SPY"); qqq_v, qqq_d = bench_curve("QQQ")
BENCH = {}
for label, (a, b) in {**PERIODS, **GATE_PERIODS, **TUNE_SUBS, **TEST_SUBS}.items():
    BENCH[label] = {"SPY": sub_stats(spy_v, spy_d, a, b), "QQQ": sub_stats(qqq_v, qqq_d, a, b)}
print("benchmarks overall: SPY %.1f%% Sharpe %.2f maxDD %.1f%% | QQQ %.1f%% Sharpe %.2f maxDD %.1f%%" % (
    BENCH["overall"]["SPY"]["total"]*100, BENCH["overall"]["SPY"]["sharpe"], BENCH["overall"]["SPY"]["maxDD"]*100,
    BENCH["overall"]["QQQ"]["total"]*100, BENCH["overall"]["QQQ"]["sharpe"], BENCH["overall"]["QQQ"]["maxDD"]*100), flush=True)
print("benchmarks test: SPY %.1f%% Sharpe %.2f maxDD %.1f%% | QQQ %.1f%% Sharpe %.2f maxDD %.1f%%" % (
    BENCH["test"]["SPY"]["total"]*100, BENCH["test"]["SPY"]["sharpe"], BENCH["test"]["SPY"]["maxDD"]*100,
    BENCH["test"]["QQQ"]["total"]*100, BENCH["test"]["QQQ"]["sharpe"], BENCH["test"]["QQQ"]["maxDD"]*100), flush=True)

def summarise_trades(trades):
    if not trades:
        return {"trades": 0, "win_rate": None, "avg_win": None, "avg_loss": None,
                "avg_hold_days": None, "median_hold_days": None, "top_3_wins": [], "top_3_losses": []}
    wins = [t for t in trades if t.get("net") is not None and t["net"] > 0]
    losses = [t for t in trades if t.get("net") is not None and t["net"] <= 0]
    holds = [t["hold_days"] for t in trades if t.get("hold_days") is not None]
    return {"trades": len(trades),
            "win_rate": len(wins)/len(trades) if trades else None,
            "avg_win": float(np.mean([t["net"] for t in wins])) if wins else None,
            "avg_loss": float(np.mean([t["net"] for t in losses])) if losses else None,
            "avg_hold_days": float(np.mean(holds)) if holds else None,
            "median_hold_days": float(np.median(holds)) if holds else None,
            "top_3_wins": sorted(wins, key=lambda t: t["net"], reverse=True)[:3],
            "top_3_losses": sorted(losses, key=lambda t: t["net"])[:3]}

def evaluate(vid, label, values, dates, base, kind="full"):
    # NOTE: values here is a blend_curve output, already window-aligned to
    # 2022-10-03. Use norm_curve (rescale only), NOT slice_norm — slice_norm
    # re-slices [start_idx:] and would silently move the window start to
    # 2023-07-06 (the bug documented in §6).
    v, d = norm_curve(values, dates)
    rec = {"id": vid, "label": label, "kind": kind}
    for pname, (a, b) in PERIODS.items():
        rec[pname] = sub_stats(v, d, a, b)
    rec["gate_periods"] = {}
    for gname, (a, b) in GATE_PERIODS.items():
        s = sub_stats(v, d, a, b)
        rec["gate_periods"][gname] = s
        rec["gate_periods"][gname + "__beats_both"] = beats_both(s["total"], BENCH[gname]["SPY"]["total"], BENCH[gname]["QQQ"]["total"]) if s else False
    rec["gates_beaten"] = sum(1 for g in GATE_PERIODS if rec["gate_periods"][g + "__beats_both"])
    rec["tune_subs"] = {}
    for sname, (a, b) in TUNE_SUBS.items():
        s = sub_stats(v, d, a, b)
        rec["tune_subs"][sname] = s
        rec["tune_subs"][sname + "__beats_both"] = beats_both(s["total"], BENCH[sname]["SPY"]["total"], BENCH[sname]["QQQ"]["total"]) if s else False
    rec["test_subs"] = {}
    for sname, (a, b) in TEST_SUBS.items():
        s = sub_stats(v, d, a, b)
        rec["test_subs"][sname] = s
        rec["test_subs"][sname + "__beats_both"] = beats_both(s["total"], BENCH[sname]["SPY"]["total"], BENCH[sname]["QQQ"]["total"]) if s else False
    o, tu, te = rec["overall"], rec["tune"], rec["test"]
    bs, bq = BENCH["overall"]["SPY"], BENCH["overall"]["QQQ"]
    rec["overall_gate"] = {
        "beats_both_overall": beats_both(o["total"], bs["total"], bq["total"]),
        "gates_beaten": rec["gates_beaten"], "consistency_ok": rec["gates_beaten"] >= 2,
        "drawdown_ok": dd_ok(o["maxDD"], bs["maxDD"]), "sharpe_ok": sharpe_ok(o["sharpe"], bs["sharpe"])}
    rec["overall_gate"]["PASS"] = (rec["overall_gate"]["beats_both_overall"] and rec["overall_gate"]["consistency_ok"]
                                   and rec["overall_gate"]["drawdown_ok"] and rec["overall_gate"]["sharpe_ok"])
    ts, tq = BENCH["test"]["SPY"], BENCH["test"]["QQQ"]
    test_beats_subs = sum(1 for s in TEST_SUBS if rec["test_subs"][s + "__beats_both"])
    rec["test_gate"] = {
        "beats_both_test": beats_both(te["total"], ts["total"], tq["total"]),
        "test_subs_beaten": test_beats_subs, "consistency_ok": test_beats_subs == 2,
        "drawdown_ok": dd_ok(te["maxDD"], ts["maxDD"]), "sharpe_ok": sharpe_ok(te["sharpe"], ts["sharpe"])}
    rec["test_gate"]["PASS"] = (rec["test_gate"]["beats_both_test"] and rec["test_gate"]["consistency_ok"]
                                and rec["test_gate"]["drawdown_ok"] and rec["test_gate"]["sharpe_ok"])
    tus, tuq = BENCH["tune"]["SPY"], BENCH["tune"]["QQQ"]
    rec["tune_legs"] = {"beats_both": beats_both(tu["total"], tus["total"], tuq["total"]),
                        "drawdown_ok": dd_ok(tu["maxDD"], tus["maxDD"]),
                        "sharpe_ok": sharpe_ok(tu["sharpe"], tus["sharpe"])}
    rec["tune_legs_passed"] = sum(1 for x in rec["tune_legs"].values() if x)
    rec["PASS"] = bool(rec["overall_gate"]["PASS"] and rec["test_gate"]["PASS"])
    trades = base.get("trades", [])
    rec.update(summarise_trades(trades))
    tot_days = len(cal_w)
    rec["pct_time_invested"] = base.get("in_days", 0) / tot_days if tot_days else None
    rec["park_days"] = base.get("park_days")
    rec["open_position"] = base.get("open")
    rec["maxDD_dollars_523k"] = 523000 * abs(o["maxDD"])
    rec["final_523k"] = 523000 * (1 + o["total"])
    return rec, v, d

def blend_curve(sleeve_values):
    vs, _ = slice_norm(sleeve_values, cal)
    sr = daily_rets(vs); spy_r = daily_rets(spy_v)
    port = [START_CAP]
    for k in range(1, len(spy_v)):
        port.append(port[-1] * (1 + 0.80 * spy_r[k] + 0.20 * sr[k]))
    return port, spy_d

def largest_trade(sleeve_res):
    best = None
    for tr in sleeve_res["trades"]:
        if tr.get("net") is not None and (best is None or tr["net"] > best["ret"]):
            best = {"ticker": tr["ticker"], "in": tr["in"], "out": tr["out"], "ret": tr["net"]}
    if sleeve_res.get("open"):
        t = sleeve_res["open"]; j = uix[t]
        entry = [e for e in sleeve_res["entries"] if e["ticker"] == t and e["out"] is None]
        if entry:
            e = entry[-1]
            unrl = float(ADJ[-1, j]) / e["in_px"] - 1
            if best is None or unrl > best["ret"]:
                best = {"ticker": t, "in": e["in"], "out": None, "ret": unrl}
    return best

def sleeve_without_trade(sleeve_values, trade):
    v = np.array(sleeve_values, dtype=float)
    r = np.concatenate([[0.0], np.diff(v) / v[:-1]])
    spy_r = np.concatenate([[0.0], np.diff(SPY_ADJ) / SPY_ADJ[:-1]])
    i0 = int(cal.get_loc(trade["in"]))
    i1 = int(cal.get_loc(trade["out"])) if trade["out"] else T - 1
    r2 = r.copy()
    r2[i0 + 1:i1 + 1] = spy_r[i0 + 1:i1 + 1]
    out = [float(v[0])]
    for k in range(1, len(v)):
        out.append(out[-1] * (1 + r2[k]))
    return out

# ---------------- gated sleeve engine (run_grade verbatim + gates) ----------------
def stress_legs(i, st):
    legs = []
    if st["vix"][i]:
        legs.append(f"VIX {VIX[i]:.1f}>25")
    if st["qqq"][i]:
        legs.append(f"QQQ {QQQ_CLOSE[i]:.2f}<200d {st['qqq_ma200'][i]:.2f}")
    if st["spy"][i]:
        legs.append(f"SPY 20d {SPY_ADJ[i]/SPY_ADJ[i-20]-1:+.1%}")
    return legs

def run_gated(entry_gate=False, exit_gate=False, st=None, cost=COST):
    """Single position, flat sizing. run_grade verbatim except:
    - entry_gate: at a reset under stress, no new buy (park in SPY).
    - exit_gate: at a reset under stress, a holding that grades below A is
      HELD through instead of sold (re-evaluated next reset).
    st defaults to the pre-registered stress array."""
    if st is None:
        st = STRESS
    sarr = st["stress"]
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0
    blocked = []; held_through = []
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
                if int(G2[i, uix[holding]]) < ORD["A"]:
                    if exit_gate and sarr[i]:
                        held_through.append({"date": str(dt.date()), "ticker": holding,
                                             "grade": GRADES[3 - int(G2[i, uix[holding]])],
                                             "legs": stress_legs(i, st)})
                    else:
                        exit_val = value * (1 - cost)
                        trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                                       "in_px": entry_px, "out_px": float(ADJ[i, uix[holding]]),
                                       "net": exit_val / entry_val - 1, "hold_days": i - entry_idx,
                                       "entry_grade": None})
                        value = exit_val; holding = None; entry_px = None; entry_val = None
                        entry_date = None; entry_idx = None
            if holding is None:
                cands = [(float(C2[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(G2[i, j]) >= ORD["A"]]
                cands.sort(reverse=True)
                if entry_gate and sarr[i] and cands:
                    blocked.append({"date": str(dt.date()), "top_ticker": cands[0][1],
                                    "top_conviction": cands[0][0],
                                    "legs": stress_legs(i, st), "n_a_candidates": len(cands)})
                    cands_eff = []
                else:
                    cands_eff = cands
                if cands_eff:
                    t = cands_eff[0][1]; j = uix[t]
                    px = float(ADJ[i, j])
                    if park_shares > 0:
                        value = park_shares * float(SPY_ADJ[i]) * (1 - cost); park_shares = 0.0
                    invest = value * (1 - cost)
                    holding = t; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
                    value = invest
                    trades.append({"ticker": t, "in": str(dt.date()), "out": None,
                                   "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                   "entry_grade": GRADES[3 - int(G2[i, j])]})
                elif park_shares == 0:
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
        values.append(value)
    closed = [tr for tr in trades if tr["out"] is not None]
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days, "open": holding,
            "blocked": blocked, "held_through": held_through}

def _eval(vid, label, sleeve_res):
    bv, bd = blend_curve(sleeve_res["values"])
    rec, _, _ = evaluate(vid, label, bv, bd,
                         {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                          "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec["trades_summary"] = summarise_trades(sleeve_res["trades"])
    rec["open_position"] = sleeve_res["open"]
    rec["blocked_entries"] = sleeve_res["blocked"]
    rec["held_through_exits"] = sleeve_res["held_through"]
    return rec, bv, bd

def _sensitivity(vid, sleeve_res, rec):
    top = largest_trade(sleeve_res)
    mod = sleeve_without_trade(sleeve_res["values"], top)
    bv_m, bd_m = blend_curve(mod)
    rec_m, _, _ = evaluate(vid + "_noTop", f"{vid} without largest trade", bv_m, bd_m,
                           {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                            "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    return top, rec_m

# ---------------- per-name SNDK case study ----------------
def snd_k_sequence(entry_gate=False, exit_gate=False, st=None):
    """Per-name SNDK position under the same reset/grade/stress rules:
    buy when grade A and not held; sell when grade < A at a reset (unless
    the exit gate holds through stress). Returns the trade sequence."""
    if st is None:
        st = STRESS
    sarr = st["stress"]
    j = uix["SNDK"]
    holding = False; entry_px = None; entry_date = None; entry_idx = None
    closed = []; blocked = []; held_through = []
    for i in RESET_LIST:
        g = int(G2[i, j])
        if holding and g < ORD["A"]:
            if exit_gate and sarr[i]:
                held_through.append({"date": str(cal[i].date()), "grade": GRADES[3 - g],
                                     "legs": stress_legs(i, st)})
            else:
                out_px = float(ADJ[i, j])
                closed.append({"ticker": "SNDK", "in": entry_date, "out": str(cal[i].date()),
                               "in_px": entry_px, "out_px": out_px,
                               "net": (out_px / entry_px) * (1 - COST) ** 2 - 1,
                               "hold_days": i - entry_idx})
                holding = False; entry_px = None; entry_date = None; entry_idx = None
        if not holding and g >= ORD["A"]:
            if entry_gate and sarr[i]:
                blocked.append({"date": str(cal[i].date()), "legs": stress_legs(i, st),
                                "grade": GRADES[3 - g], "conviction": float(C2[i, j])})
            else:
                holding = True; entry_px = float(ADJ[i, j]); entry_date = str(cal[i].date()); entry_idx = i
    open_entry = None; open_unrl = None
    if holding:
        open_entry = {"date": entry_date, "px": entry_px}
        open_unrl = float(ADJ[-1, j]) / entry_px - 1
    return {"trades": closed, "blocked": blocked, "held_through": held_through,
            "open": holding, "open_unrealised": open_unrl,
            "open_entry": open_entry}

# ================= S0 baseline validation =================
print("\n=== S0 baseline validation: gate OFF must reproduce flat H3 ===", flush=True)
sleeve_S0 = run_gated(entry_gate=False, exit_gate=False)
rec_S0, bv_S0, bd_S0 = _eval("S0", "Flat H3 control (80% SPY / 20% H2 sleeve, no gate)", sleeve_S0)
# (a) Engine check vs the prior pipeline: re-applying the OLD slice_norm to
# the blended curve must reproduce the as-published H3 figures (+185.9%,
# Sharpe 1.57, maxDD -21.1%, test +73.3%) — proving the engine matches the
# prior pipeline exactly, including its window bug (§6).
_buggy_v, _buggy_d = slice_norm(bv_S0, bd_S0)
_buggy = sub_stats(_buggy_v, _buggy_d, "2022-10-03", "2026-11-06")
print(f"S0 as-published-window (2023-07-06 start, prior pipeline): overall "
      f"{_buggy['total']*100:.1f}% Sharpe {_buggy['sharpe']:.2f} maxDD {_buggy['maxDD']*100:.1f}%", flush=True)
assert abs(_buggy["total"] - 1.8585) < 0.01, f"buggy-window total != published H3: {_buggy['total']:.4f}"
assert abs(_buggy["maxDD"] - (-0.2112)) < 0.01, f"buggy-window maxDD != published: {_buggy['maxDD']:.4f}"
assert abs(_buggy["sharpe"] - 1.5681) < 0.05, f"buggy-window Sharpe != published: {_buggy['sharpe']:.4f}"
# (b) Corrected true-window figures: overall must equal the blended curve's
# own Oct 2022 -> Nov 2026 return, and the trade list must match H2 exactly.
assert abs(rec_S0["overall"]["total"] - (bv_S0[-1] / bv_S0[0] - 1)) < 1e-9, "corrected overall != curve return"
assert abs(rec_S0["test"]["total"] - 0.7326) < 0.01, f"S0 test != H3: {rec_S0['test']['total']:.4f}"
# trade list must match the H2 sleeve log exactly
h2_log = []
with open(f"{OUT}/trades_grading_H2.csv") as f:
    for row in csv.DictReader(f):
        h2_log.append(row)
h2_closed = [(r["ticker"], r["in"], r["out"]) for r in h2_log if r["out"]]
s0_closed = [(t["ticker"], t["in"], t["out"]) for t in sleeve_S0["trades"]]
assert s0_closed == h2_closed, f"S0 closed trades != H2 log:\n{s0_closed}\n{h2_closed}"
h2_open = [r for r in h2_log if not r["out"]]
# trades_grading_H2.csv lists closed trades only (no open row); the open
# position is checked against the grading test's own record instead:
# MU entered 2025-10-14 at $186.85, open at window end.
assert sleeve_S0["open"] == "MU", f"S0 open position != MU: {sleeve_S0['open']}"
mu_entry = [e for e in sleeve_S0["entries"] if e["ticker"] == "MU" and e["out"] is None]
assert len(mu_entry) == 1 and mu_entry[0]["in"] == "2025-10-14" \
    and abs(mu_entry[0]["in_px"] - 186.85) < 0.05, f"S0 MU entry mismatch: {mu_entry}"
print(f"S0 CORRECTED true-window: overall {rec_S0['overall']['total']*100:.1f}% Sharpe {rec_S0['overall']['sharpe']:.2f} "
      f"maxDD {rec_S0['overall']['maxDD']*100:.1f}% gates {rec_S0['gates_beaten']}/3 "
      f"test {rec_S0['test']['total']*100:.1f}% trades {rec_S0['trades']} open {rec_S0['open_position']} "
      f"PASS={rec_S0['PASS']}", flush=True)
print("S0 reproduces flat H3 exactly (engine + grade history validated).", flush=True)

# splice sensitivity validation on S0: the splice method must reproduce the
# as-published without-MU figure (+114.6%, FAIL) when measured on the prior
# pipeline's window, and the corrected true-window figure is recorded.
top_S0, rec_S0_noTop = _sensitivity("S0", sleeve_S0, rec_S0)
_bv_m, _bd_m = blend_curve(sleeve_without_trade(sleeve_S0["values"], top_S0))
_buggy_m_v, _buggy_m_d = slice_norm(_bv_m, _bd_m)
_buggy_m = sub_stats(_buggy_m_v, _buggy_m_d, "2022-10-03", "2026-11-06")
print(f"splice validation (as-published window): without MU overall {_buggy_m['total']*100:.1f}%", flush=True)
assert abs(_buggy_m["total"] - 1.146) < 0.015, \
    f"splice does not reproduce H3 without-MU +114.6% (as-published window): {_buggy_m['total']:.4f}"
print(f"splice validation (corrected true window): without {top_S0['ticker']} {top_S0['in']} ({top_S0['ret']*100:+.1f}%): "
      f"overall {rec_S0_noTop['overall']['total']*100:.1f}% PASS={rec_S0_noTop['PASS']}", flush=True)
assert rec_S0_noTop["PASS"] is False
print("Splice sensitivity method validated (as-published +114.6%, FAIL; corrected FAIL too).", flush=True)

# ================= S1 / S2 / S3 =================
results = {"S0": rec_S0, "S0_noTop": rec_S0_noTop,
           "S0_as_published_window": {"overall_total": _buggy["total"], "overall_sharpe": _buggy["sharpe"],
                                      "overall_maxDD": _buggy["maxDD"],
                                      "without_top_overall_total": _buggy_m["total"]},
           "window_bug": {
               "description": "Prior pipeline's evaluate() re-applied slice_norm to the "
                   "already window-aligned blended curve, dropping the first 188 sessions "
                   "(2022-10-03 to 2023-07-05). Every blended (80/20) variant's 'overall', "
                   "'tune' and 'G1' figures in tests #15 (H3), #17 (S1-S5) and #21 (G-H3) "
                   "are therefore measured from 2023-07-06, not 2022-10-03, while the "
                   "benchmarks they were compared against are measured from 2022-10-03. "
                   "Pure-sleeve figures (H2) and all test-period / G2 / G3 figures are "
                   "unaffected (test window starts 2025-01-02). This test measures "
                   "everything on the true 2022-10-03 window and reports the "
                   "as-published figures alongside for comparability. The paper trade "
                   "is unaffected (forward, separate script).",
               "effective_window_start_as_published": "2023-07-06",
               "sessions_dropped": 188,
               "affected": ["H3 overall/tune/G1 in test #15", "S1-S5 overall/tune/G1 in test #17",
                            "G-H3 overall/tune/G1 in test #21"],
               "corrected_H3_overall_total": rec_S0["overall"]["total"],
               "as_published_H3_overall_total": _buggy["total"],
               "corrected_H3_without_top_overall_total": rec_S0_noTop["overall"]["total"],
               "as_published_H3_without_top_overall_total": _buggy_m["total"]},
           "benchmarks": {"SPY_overall": BENCH["overall"]["SPY"], "QQQ_overall": BENCH["overall"]["QQQ"],
                          "SPY_test": BENCH["test"]["SPY"], "QQQ_test": BENCH["test"]["QQQ"]},
           "stress": {"vix_thr": 25.0, "spy_thr": -0.05,
                      "stressed_resets": [str(cal[i].date()) for i in RESET_LIST if stress[i]],
                      "n_stressed_resets": n_stressed_resets,
                      "vix_ffill_sessions": n_ffill}}
variants = [("S1", "Entry gate only", True, False),
            ("S2", "Exit gate only", False, True),
            ("S3", "Both gates", True, True)]
sleeves = {"S0": sleeve_S0}
for vid, label, eg, xg in variants:
    print(f"\n=== {vid}: {label} ===", flush=True)
    sl = run_gated(entry_gate=eg, exit_gate=xg)
    sleeves[vid] = sl
    rec, bv, bd = _eval(vid, f"{label}: 80% SPY / 20% H2 sleeve, market-stress gate", sl)
    top, rec_m = _sensitivity(vid, sl, rec)
    rec["single_trade"] = {"largest_trade": top,
                           "without_overall_total": rec_m["overall"]["total"],
                           "without_test_total": rec_m["test"]["total"],
                           "without_PASS": rec_m["PASS"]}
    results[vid] = rec
    results[vid + "_noTop"] = rec_m
    print(f"{vid}: overall {rec['overall']['total']*100:.1f}% Sharpe {rec['overall']['sharpe']:.2f} "
          f"maxDD {rec['overall']['maxDD']*100:.1f}% gates {rec['gates_beaten']}/3 "
          f"test {rec['test']['total']*100:.1f}% trades {rec['trades']} open {rec['open_position']} "
          f"blocked {len(sl['blocked'])} held-through {len(sl['held_through'])} PASS={rec['PASS']}", flush=True)
    for b in sl["blocked"]:
        print(f"  blocked entry {b['date']}: {b['top_ticker']} (conv {b['top_conviction']:.2f}) "
              f"[{'; '.join(b['legs'])}] ({b['n_a_candidates']} A candidates)", flush=True)
    for h in sl["held_through"]:
        print(f"  held through {h['date']}: {h['ticker']} grade {h['grade']} "
              f"[{'; '.join(h['legs'])}]", flush=True)
    print(f"  largest trade {top['ticker']} {top['in']}..{top['out'] or 'open'} {top['ret']*100:+.1f}% -> "
          f"without it overall {rec_m['overall']['total']*100:.1f}% test {rec_m['test']['total']*100:.1f}% "
          f"PASS={rec_m['PASS']}", flush=True)

# ================= SNDK case study =================
print("\n=== SNDK per-name case study ===", flush=True)
sndk_cases = {}
for vid, label, eg, xg in [("S0", "no gate", False, False)] + variants:
    case = snd_k_sequence(entry_gate=eg, exit_gate=xg)
    sndk_cases[vid] = case
    print(f"{vid} ({label}):", flush=True)
    for tr in case["trades"]:
        print(f"  SNDK {tr['in']} ${tr['in_px']:.2f} -> {tr['out']} ${tr['out_px']:.2f} "
              f"net {tr['net']*100:+.1f}% ({tr['hold_days']}d)", flush=True)
    if case["open"]:
        print(f"  SNDK BUY {case['open_entry']['date']} ${case['open_entry']['px']:.2f} "
              f"open, unrealised {case['open_unrealised']*100:+.1f}% to 2026-11-06", flush=True)
    for b in case["blocked"]:
        print(f"  SNDK buy BLOCKED {b['date']} [{'; '.join(b['legs'])}]", flush=True)
    for h in case["held_through"]:
        print(f"  SNDK sell HELD THROUGH {h['date']} grade {h['grade']} [{'; '.join(h['legs'])}]", flush=True)
results["sndk_case_study"] = sndk_cases

# ================= verdicts =================
def verdict_for(vid):
    rec = results[vid]
    noTop = results[vid + "_noTop"]
    if rec["PASS"] and noTop["PASS"]:
        return "PASSES gate AND without-top-trade — CANDIDATE (pending robustness)"
    if rec["PASS"]:
        return "PASSES gate but FAILS without-top-trade — NOT a candidate"
    return "FAILS the gate"
for vid in ("S1", "S2", "S3"):
    print(f"VERDICT {vid}: {verdict_for(vid)} "
          f"(overall {results[vid]['overall']['total']*100:.1f}% vs flat {rec_S0['overall']['total']*100:.1f}%; "
          f"maxDD {results[vid]['overall']['maxDD']*100:.1f}% vs flat {rec_S0['overall']['maxDD']*100:.1f}%)", flush=True)
    results[vid]["verdict"] = verdict_for(vid)

# ================= robustness (only for passing variants) =================
robustness = {}
for vid, label, eg, xg in variants:
    if not results[vid]["PASS"]:
        continue
    print(f"\n=== Robustness for {vid} (passes gate) ===", flush=True)
    robust = {}
    for name, vix_thr, spy_thr in [("VIX 20", 20.0, -0.05), ("VIX 30", 30.0, -0.05),
                                   ("SPY -3%", 25.0, -0.03), ("SPY -8%", 25.0, -0.08)]:
        st_alt = stress_array(vix_thr=vix_thr, spy_thr=spy_thr)
        sl = run_gated(entry_gate=eg, exit_gate=xg, st=st_alt)
        rec, _, _ = _eval(vid + "_rob", f"{vid} robustness {name}", sl)
        top, rec_m = _sensitivity(vid + "_rob", sl, rec)
        robust[name] = {"overall_total": rec["overall"]["total"], "test_total": rec["test"]["total"],
                        "maxDD": rec["overall"]["maxDD"], "sharpe": rec["overall"]["sharpe"],
                        "PASS": rec["PASS"], "without_top_PASS": rec_m["PASS"],
                        "without_overall_total": rec_m["overall"]["total"],
                        "blocked": len(sl["blocked"]), "held_through": len(sl["held_through"])}
        print(f"  {name}: overall {rec['overall']['total']*100:.1f}% test {rec['test']['total']*100:.1f}% "
              f"maxDD {rec['overall']['maxDD']*100:.1f}% PASS={rec['PASS']} "
              f"without-top PASS={rec_m['PASS']}", flush=True)
    n_pass = sum(1 for r in robust.values() if r["PASS"] and r["without_top_PASS"])
    robust["n_pass_with_sensitivity"] = n_pass
    robust["fragile"] = n_pass < 3
    print(f"  Robustness: {n_pass}/4 nearby variants pass gate AND sensitivity; "
          f"fragile={robust['fragile']}", flush=True)
    robustness[vid] = robust
results["robustness"] = robustness

# ================= outputs =================
json.dump(results, open(f"{OUT}/sentiment_gate_results.json", "w"), indent=1, default=str)
for vid, sl in sleeves.items():
    with open(f"{OUT}/trades_sentiment_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net",
                                          "hold_days", "entry_grade"])
        w.writeheader()
        for tr in sl["trades"]:
            w.writerow({k: tr.get(k) for k in ["ticker", "in", "out", "in_px", "out_px", "net",
                                               "hold_days", "entry_grade"]})
# stress table per reset
with open(f"{OUT}/stress_table_sentiment.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["reset_date", "vix_close", "vix_gt_25", "qqq_close",
                                      "qqq_200d_ma", "qqq_below_200d", "spy_20d_return",
                                      "spy_down_gt_5pct", "stress"])
    w.writeheader()
    for i in RESET_LIST:
        w.writerow({"reset_date": str(cal[i].date()), "vix_close": round(float(VIX[i]), 2),
                    "vix_gt_25": bool(STRESS["vix"][i]), "qqq_close": round(float(QQQ_CLOSE[i]), 2),
                    "qqq_200d_ma": (round(float(STRESS["qqq_ma200"][i]), 2)
                                    if np.isfinite(STRESS["qqq_ma200"][i]) else None),
                    "qqq_below_200d": bool(STRESS["qqq"][i]),
                    "spy_20d_return": round(float(SPY_ADJ[i]/SPY_ADJ[i-20]-1), 4),
                    "spy_down_gt_5pct": bool(STRESS["spy"][i]), "stress": bool(stress[i])})
print("\nDONE. Outputs: sentiment_gate_results.json, trades_sentiment_S0/S1/S2/S3.csv, "
      "stress_table_sentiment.csv, data/vix_close.csv", flush=True)
