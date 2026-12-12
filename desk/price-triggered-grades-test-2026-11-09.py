#!/usr/bin/env python3
"""
Price-triggered grades test — register row #34. Paper only. No trades placed.
Does NOT change the paper trade (flat H3 keeps running as defined).

QUESTION (Ani, 2026-11-09): "it needs to be price triggered not number of
sessions." The live H3 system acts only at 20-session resets (last Oct 27,
2026; next Nov 24), so it flagged none of Monday Nov 9's winners on Friday
and cannot act between resets. The repo's full system graded IREN A and A+
on individual days in Jan 2026 (veto commit ca127345), while our
replication's reset sampling graded IREN C at the Jan 9, 2026 reset and
never A at any reset. This test asks: do the SAME grades produce a better
system when evaluated and acted on at price triggers instead of on the
reset calendar?

PRE-REGISTERED SPEC (fixed before running; see the .md header — nothing
below was changed after seeing results):
- GRADES: the H2 equal-weight no-sentiment replication panel, reused exactly
  as in tests #15/#27/#29/#30 (grading-test panels rebuilt by exec'ing
  grading-system-test-2026-11-08.py up to its run section; veto on; A+
  unreachable without sentiment). All panel inputs are point-in-time per
  session, so the grade read on a trigger day is computable that day. The
  simulation consults grades ONLY on trigger days while the sleeve is empty
  (plus IREN's Jan 2026 trigger days for the diagnostic).
- CONTROL: flat H3 exactly as validated (H2 sleeve at 20-session resets,
  80% SPY / 20% sleeve). C-cost = control at the published 7.5 bps/side —
  VALIDATION: must reproduce corrected +270.3% overall / Sharpe 1.60 /
  maxDD -21.1%, as-published +185.9%, and the trades_grading_H2.csv trade
  list; failure = invalid run, stop. C0 = the same control at zero cost
  (price-only) — the comparison of record for T1.
- TRIGGER (primary, one only): name triggers on session t if its Adj Close
  closes ABOVE its 21-session EMA (ewm span 21, adjust=False, on Adj Close,
  full cached history) AND it closed BELOW that EMA at least once within
  the prior 5 sessions (t-5..t-1).
- ENTRY: on a trigger day with the sleeve empty, among names triggering
  with point-in-time grade >= A, buy the highest summed conviction (repo
  tie-break, identical to the control) at that day's Adj Close. Below A is
  ignored. No entry while the sleeve is occupied.
- EXIT (primary, fixed): first session after entry with a close BELOW the
  21 EMA (strictly) — exit at that close. NO maximum hold. No grade-based
  exit. Exit processed before the entry check at the same close, mirroring
  the control's same-reset exit-then-entry order.
- SLEEVE/BLEND: sleeve parks in SPY when flat (run_grade accounting, cost
  as set); portfolio = 80% SPY / 20% sleeve daily-rebalanced (blend_curve),
  $10,000 start.
- EVALUATION: PRICE ONLY (Ani, 2026-11-09: no trading costs) for T1 and
  C0. CORRECTED evaluation (norm_curve, test #27 — never the old
  evaluate() on a blended curve). Window 2022-10-03-2026-11-06, 56-name
  universe (54 tradeable). Walk-forward tune 2022-10-03-2024-12-31 / test
  2025-01-02-2026-11-06. Benchmarks: SPY +111.2% (Sh 1.24, DD -18.8%),
  QQQ +145.6% (Sh 1.14, DD -22.8%).
- VERDICT BAR, in order: (1) control validation; (2) standard gate (beat
  BOTH SPY and QQQ overall AND in >=2 of 3 sub-periods G1/G2/G3, maxDD no
  worse than SPY by >5pp, Sharpe >= SPY — overall AND test; the house
  evaluate() PASS); (3) improvement bar: T1 overall >= C0 overall;
  (4) without-top-trade sensitivity (splice method) must also pass — a
  gate pass that fails without its top trade is NOT a candidate;
  (5) robustness reported either way: 9 EMA reclaim (lookback 5; exit on
  close below the 9 EMA), 21 EMA lookback 3, 21 EMA lookback 10 (21 EMA
  exit) — each vs the same gate + improvement bar; fragility named.
- IREN DIAGNOSTIC (pre-registered, reported either way): IREN's grades on
  its Jan 2026 trigger days; whether triggered evaluation produces ANY
  IREN A day in Jan 2026 (diagnostic-only companion: the grade on every
  Jan 2026 session — never used by the strategy). If triggered grading
  still never grades IREN A there, the binding constraint is the missing
  sentiment analyst, not the calendar — say so plainly.
- EXPOSURE: trigger name-days, A-grade trigger name-days, entries taken,
  sleeve % time invested for T1 vs C0.
- Backtest only. Paper trade stays flat H3. EVIDENCE RULE (Ani,
  2026-11-08): trust ONLY the repo's grading logic.
"""
import sys, json, csv
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
START_CAP = 10000.0
PUBLISHED_COST = 0.00075

# ---------------- reuse the grading-test panels (exact, as tests #29/#30) ----------------
_gpath = f"{OUT}/grading-system-test-2026-11-08.py"
_glines = open(_gpath).read().splitlines()
assert _glines[802].strip().startswith("# ---------------- run H1, H2"), \
    f"grading-test run section moved: line 803 is {_glines[802][:60]!r}"
G = {"__name__": "grading_test_prefix"}
exec("\n".join(_glines[:802]), G)
F_ST, T_ST, V_ST, R_ST = G["F_ST"], G["T_ST"], G["V_ST"], G["R_ST"]
GR = G["G2"]; VT = G["V2"]; CV = G["C2"]          # H2 grades / votes / summed conviction (daily, PIT)
UNIVERSE = G["UNIVERSE"]; TICKERS = G["TICKERS"]
cal = G["cal"]; T = G["T"]; N = G["N"]; uix = G["uix"]
ADJ = G["ADJ"]; SPY_ADJ = G["SPY_ADJ"]
start_idx = G["start_idx"]; cal_w = G["cal_w"]; RESETS = G["RESETS"]
ORD = G["ORD"]; GRADES = G["GRADES"]
run_grade = G["run_grade"]; attach_entry_grades = G["attach_entry_grades"]
ema_arr = G["ema_arr"]
print("grading-test panels reused (exec prefix to line 802)", flush=True)

# ---------------- corrected evaluation (verbatim from tests #27/#29) ----------------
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
    2022-10-03 to 2023-07-06 — the window bug found in test #27.)"""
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
    s = G["adj"][t].reindex(cal).loc["2022-10-03":"2026-11-06"]
    return [x * (START_CAP / s.iloc[0]) for x in s.values], s.index
spy_v, spy_d = bench_curve("SPY"); qqq_v, qqq_d = bench_curve("QQQ")
BENCH = {}
for label, (a, b) in {**PERIODS, **GATE_PERIODS, **TUNE_SUBS, **TEST_SUBS}.items():
    BENCH[label] = {"SPY": sub_stats(spy_v, spy_d, a, b), "QQQ": sub_stats(qqq_v, qqq_d, a, b)}
print("benchmarks overall: SPY %.1f%% Sharpe %.2f maxDD %.1f%% | QQQ %.1f%% Sharpe %.2f maxDD %.1f%%" % (
    BENCH["overall"]["SPY"]["total"]*100, BENCH["overall"]["SPY"]["sharpe"], BENCH["overall"]["SPY"]["maxDD"]*100,
    BENCH["overall"]["QQQ"]["total"]*100, BENCH["overall"]["QQQ"]["sharpe"], BENCH["overall"]["QQQ"]["maxDD"]*100), flush=True)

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
    # 2022-10-03. Use norm_curve (rescale only), NOT slice_norm.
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

def _eval(vid, label, sleeve_res):
    bv, bd = blend_curve(sleeve_res["values"])
    rec, _, _ = evaluate(vid, label, bv, bd,
                         {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                          "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec["trades_summary"] = summarise_trades(sleeve_res["trades"])
    rec["open_position"] = sleeve_res["open"]
    return rec, bv, bd

def _sensitivity(vid, sleeve_res):
    top = largest_trade(sleeve_res)
    mod = sleeve_without_trade(sleeve_res["values"], top)
    bv_m, bd_m = blend_curve(mod)
    rec_m, _, _ = evaluate(vid + "_noTop", f"{vid} without largest trade", bv_m, bd_m,
                           {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                            "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    return top, rec_m

# ---------------- CONTROL: flat H3 (reset-based), costed + price-only ----------------
# C-cost (validation): published 7.5 bps/side. Must reproduce corrected
# +270.3% / Sharpe 1.60 / maxDD -21.1%, as-published +185.9%, and the
# trades_grading_H2.csv trade list exactly.
sleeve_cost = attach_entry_grades(run_grade(GR, CV, cost=PUBLISHED_COST))
rec_cost, bv_cost, bd_cost = _eval("C-cost", "Flat H3 control, 7.5 bps/side (validation)", sleeve_cost)
# as-published figure via the ORIGINAL (buggy) evaluate in the grading prefix:
# it re-slices the already window-aligned blend, measuring from 2023-07-06.
rec_pub, _, _ = G["evaluate"]("H3pub", "Flat H3 as published (old-window evaluate)", bv_cost, bd_cost,
                              {"trades": sleeve_cost["trades"], "in_days": sleeve_cost["in_days"],
                               "park_days": sleeve_cost["park_days"], "open": sleeve_cost["open"]})
ref = {}
with open(f"{OUT}/trades_grading_H2.csv") as f:
    ref_rows = list(csv.DictReader(f))
mine_rows = [{"ticker": tr["ticker"], "in": tr["in"], "out": tr["out"],
              "net": tr["net"], "hold_days": tr["hold_days"]} for tr in sleeve_cost["trades"]]
trades_match = len(ref_rows) == len(mine_rows) and all(
    r["ticker"] == m["ticker"] and r["in"] == m["in"] and r["out"] == m["out"]
    and abs(float(r["net"]) - m["net"]) < 1e-9 and int(r["hold_days"]) == m["hold_days"]
    for r, m in zip(ref_rows, mine_rows))
validation = {
    "corrected_overall": rec_cost["overall"]["total"],
    "corrected_sharpe": rec_cost["overall"]["sharpe"],
    "corrected_maxDD": rec_cost["overall"]["maxDD"],
    "as_published_overall": rec_pub["overall"]["total"],
    "trades_match_H2_csv": bool(trades_match),
    "open_position": sleeve_cost["open"],
}
validation["ok"] = bool(
    abs(validation["corrected_overall"] - 2.703) < 0.002
    and abs(validation["corrected_sharpe"] - 1.60) < 0.01
    and abs(validation["corrected_maxDD"] + 0.211) < 0.002
    and abs(validation["as_published_overall"] - 1.859) < 0.002
    and trades_match)
print(f"CONTROL validation: corrected {validation['corrected_overall']*100:.1f}% "
      f"Sh {validation['corrected_sharpe']:.2f} DD {validation['corrected_maxDD']*100:.1f}% | "
      f"as-published {validation['as_published_overall']*100:.1f}% | trades match: {trades_match} "
      f"| OK={validation['ok']}", flush=True)
if not validation["ok"]:
    json.dump({"validation": validation}, open(f"{OUT}/price_triggered_results.json", "w"), indent=1, default=str)
    raise SystemExit("CONTROL VALIDATION FAILED — run invalid, stopping before any variant is run.")

# C0 (comparison of record): same control, price-only.
sleeve_c0 = attach_entry_grades(run_grade(GR, CV, cost=0.0))
rec_c0, _, _ = _eval("C0", "Flat H3 control, price-only (comparison of record)", sleeve_c0)
top_c0, rec_c0_notop = _sensitivity("C0", sleeve_c0)
print(f"C0 price-only control: overall {rec_c0['overall']['total']*100:.1f}% "
      f"Sh {rec_c0['overall']['sharpe']:.2f} DD {rec_c0['overall']['maxDD']*100:.1f}% "
      f"gates {rec_c0['gates_beaten']}/3 test {rec_c0['test']['total']*100:.1f}% PASS={rec_c0['PASS']} | "
      f"without-top ({top_c0['ticker']} {top_c0['in']} {top_c0['ret']*100:+.1f}%): "
      f"{rec_c0_notop['overall']['total']*100:.1f}% PASS={rec_c0_notop['PASS']}", flush=True)

# ---------------- trigger machinery ----------------
EMA21 = ema_arr(ADJ, 21)
EMA9 = ema_arr(ADJ, 9)

def trigger_panel(ema, lookback):
    """(T, N) bool: close above EMA today AND at least one close below the
    EMA in the prior `lookback` sessions. NaN comparisons are False, so
    names without data cannot trigger. Rows before the window are masked
    off (decisions exist only from 2022-10-03)."""
    above = ADJ > ema
    below = ADJ < ema
    was_below = np.zeros((T, N), dtype=bool)
    for i in range(1, T):
        was_below[i] = below[max(0, i - lookback):i].any(axis=0)
    trig = above & was_below
    trig[:start_idx] = False
    return trig

def run_triggered(trig, exit_ema, cost=0.0):
    """run_grade accounting, daily decisions. At each session >= start_idx:
    (1) if holding and today's close < exit EMA -> exit at today's close;
    (2) if flat, among names triggering today with grade >= A, buy the
    highest summed conviction at today's Adj Close; if none and not parked,
    park in SPY. Grades are read ONLY at step (2) on trigger days."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; entry_grade = None; park_shares = 0.0
    values = []; trades = []; entries = []; in_days = 0; park_days = 0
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
        if i >= start_idx:
            if holding is not None and i > entry_idx:
                j = uix[holding]
                if np.isfinite(ADJ[i, j]) and np.isfinite(exit_ema[i, j]) and ADJ[i, j] < exit_ema[i, j]:
                    exit_val = value * (1 - cost)
                    tr = {"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                          "in_px": entry_px, "out_px": float(ADJ[i, j]),
                          "net": exit_val / entry_val - 1, "hold_days": i - entry_idx,
                          "entry_grade": entry_grade}
                    trades.append(tr); entries.append(tr)
                    value = exit_val; holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None; entry_grade = None
            if holding is None:
                trig_js = np.flatnonzero(trig[i])
                cands = [(float(CV[i, j]), UNIVERSE[j]) for j in trig_js
                         if int(GR[i, j]) >= ORD["A"]]
                if cands:
                    cands.sort(reverse=True)
                    t = cands[0][1]; j = uix[t]
                    px = float(ADJ[i, j])
                    if park_shares > 0:
                        value = park_shares * float(SPY_ADJ[i]) * (1 - cost); park_shares = 0.0
                    invest = value * (1 - cost)
                    holding = t; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
                    entry_grade = GRADES[3 - int(GR[i, j])]
                    value = invest
                    entries.append({"ticker": t, "in": str(dt.date()), "out": None,
                                    "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                    "entry_grade": entry_grade})
                elif park_shares == 0:
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
        values.append(value)
    closed = [tr for tr in entries if tr["out"] is not None]
    open_t = holding
    return {"values": values, "trades": closed, "entries": entries,
            "in_days": in_days, "park_days": park_days, "open": open_t}

def trig_stats(trig):
    sub = trig[start_idx:]
    a_sub = sub & (GR[start_idx:] >= ORD["A"])
    return {"trigger_name_days": int(sub.sum()),
            "a_grade_trigger_name_days": int(a_sub.sum()),
            "trigger_days_with_any": int((sub.any(axis=1)).sum()),
            "a_trigger_days_with_any": int((a_sub.any(axis=1)).sum())}

# ---------------- T1: primary — 21 EMA reclaim, lookback 5, price-only ----------------
TRIG21_5 = trigger_panel(EMA21, 5)
sleeve_t1 = run_triggered(TRIG21_5, EMA21, cost=0.0)
rec_t1, _, _ = _eval("T1", "Price-triggered grades: 21 EMA reclaim (lb 5), 21 EMA exit, price-only", sleeve_t1)
top_t1, rec_t1_notop = _sensitivity("T1", sleeve_t1)
stats_t1 = trig_stats(TRIG21_5)
print(f"T1: overall {rec_t1['overall']['total']*100:.1f}% Sh {rec_t1['overall']['sharpe']:.2f} "
      f"DD {rec_t1['overall']['maxDD']*100:.1f}% gates {rec_t1['gates_beaten']}/3 "
      f"test {rec_t1['test']['total']*100:.1f}% PASS={rec_t1['PASS']} | triggers {stats_t1} | "
      f"entries {len(sleeve_t1['entries'])} closed {len(sleeve_t1['trades'])} open {sleeve_t1['open']} | "
      f"without-top ({top_t1['ticker']} {top_t1['in']} {top_t1['ret']*100:+.1f}%): "
      f"{rec_t1_notop['overall']['total']*100:.1f}% PASS={rec_t1_notop['PASS']}", flush=True)

# ---------------- robustness variants ----------------
ROB = {}
for vid, label, ema, lb in (
        ("R9", "9 EMA reclaim (lb 5), 9 EMA exit", EMA9, 5),
        ("R3", "21 EMA reclaim (lb 3), 21 EMA exit", EMA21, 3),
        ("R10", "21 EMA reclaim (lb 10), 21 EMA exit", EMA21, 10)):
    trig_r = trigger_panel(ema, lb)
    sleeve_r = run_triggered(trig_r, ema, cost=0.0)
    rec_r, _, _ = _eval(vid, f"Price-triggered grades: {label}, price-only", sleeve_r)
    top_r, rec_r_notop = _sensitivity(vid, sleeve_r)
    ROB[vid] = {"label": label, "rec": rec_r, "rec_noTop": rec_r_notop, "top_trade": top_r,
                "trig_stats": trig_stats(trig_r), "entries": len(sleeve_r["entries"]),
                "closed": len(sleeve_r["trades"]), "open": sleeve_r["open"],
                "improvement_ok": bool(rec_r["overall"]["total"] >= rec_c0["overall"]["total"])}
    print(f"{vid} ({label}): overall {rec_r['overall']['total']*100:.1f}% Sh {rec_r['overall']['sharpe']:.2f} "
          f"DD {rec_r['overall']['maxDD']*100:.1f}% gates {rec_r['gates_beaten']}/3 PASS={rec_r['PASS']} "
          f"improvement_ok={ROB[vid]['improvement_ok']} | without-top {rec_r_notop['overall']['total']*100:.1f}% "
          f"PASS={rec_r_notop['PASS']}", flush=True)

# ---------------- IREN diagnostic (Jan 2026) ----------------
ji = uix["IREN"]
jan_idx = [i for i in range(start_idx, T) if cal[i].year == 2026 and cal[i].month == 1]
def stance_row(i, j):
    vetoed = bool((F_ST[i, j] == -1) or (T_ST[i, j] == -1) or (V_ST[i, j] == -1))
    return {"date": str(cal[i].date()), "adj_close": float(ADJ[i, j]), "ema21": float(EMA21[i, j]),
            "grade": GRADES[3 - int(GR[i, j])], "votes": float(VT[i, j]),
            "stances": {"fundamental": int(F_ST[i, j]), "technical": int(T_ST[i, j]),
                        "value": int(V_ST[i, j]), "rotation": int(R_ST[i, j])},
            "vetoed": vetoed}
iren_trig_jan = [stance_row(i, ji) | {"trigger": True} for i in jan_idx if TRIG21_5[i, ji]]
iren_jan_all = [stance_row(i, ji) for i in jan_idx]
iren_a_days = [r for r in iren_jan_all if r["grade"] in ("A", "A+")]
best_votes_row = max(iren_jan_all, key=lambda r: r["votes"]) if iren_jan_all else None
iren_full_trig = int(TRIG21_5[start_idx:, ji].sum())
iren_full_a_trig = int((TRIG21_5[start_idx:, ji] & (GR[start_idx:, ji] >= ORD["A"])).sum())
iren_diag = {
    "jan2026_sessions": len(jan_idx),
    "jan2026_trigger_days": iren_trig_jan,
    "jan2026_any_A_day": bool(iren_a_days),
    "jan2026_A_days": iren_a_days,
    "jan2026_grade_counts": {g: int(sum(1 for r in iren_jan_all if r["grade"] == g)) for g in GRADES},
    "jan2026_best_votes_day": best_votes_row,
    "jan2026_all_days": iren_jan_all,
    "full_window_trigger_days": iren_full_trig,
    "full_window_A_trigger_days": iren_full_a_trig,
}
print(f"IREN diagnostic: Jan 2026 sessions {len(jan_idx)}, trigger days {len(iren_trig_jan)}, "
      f"A days {len(iren_a_days)}, grade counts {iren_diag['jan2026_grade_counts']}, "
      f"best votes {best_votes_row['votes']:.2f} on {best_votes_row['date']} (grade {best_votes_row['grade']})",
      flush=True)
for r in iren_trig_jan:
    print(f"  IREN trigger {r['date']}: close {r['adj_close']:.2f} EMA21 {r['ema21']:.2f} "
          f"grade {r['grade']} votes {r['votes']:.2f} stances {r['stances']} vetoed {r['vetoed']}", flush=True)

# ---------------- verdict components ----------------
verdict = {
    "control_validation_ok": validation["ok"],
    "T1_gate_PASS": bool(rec_t1["PASS"]),
    "T1_improvement_ok": bool(rec_t1["overall"]["total"] >= rec_c0["overall"]["total"]),
    "T1_without_top_PASS": bool(rec_t1_notop["PASS"]),
    "C0_gate_PASS": bool(rec_c0["PASS"]),
    "C0_without_top_PASS": bool(rec_c0_notop["PASS"]),
    "iren_any_A_jan2026": iren_diag["jan2026_any_A_day"],
    "iren_A_on_trigger_day_jan2026": bool(any(r["grade"] in ("A", "A+") for r in iren_trig_jan)),
}
verdict["T1_candidate"] = bool(verdict["T1_gate_PASS"] and verdict["T1_improvement_ok"]
                               and verdict["T1_without_top_PASS"])
print("VERDICT components:", json.dumps(verdict), flush=True)

results = {
    "spec": "Register #34: price-triggered grade actions (21 EMA reclaim, lb 5; grade at trigger; "
            "21 EMA exit; no max hold) vs flat H3; price-only; corrected evaluation.",
    "benchmarks": BENCH,
    "validation": validation,
    "control_costed": rec_cost,
    "control_costed_as_published": {"overall": rec_pub["overall"], "test": rec_pub["test"]},
    "control_C0_price_only": rec_c0,
    "control_C0_top_trade": top_c0, "control_C0_noTop": rec_c0_notop,
    "T1": rec_t1, "T1_top_trade": top_t1, "T1_noTop": rec_t1_notop,
    "T1_trig_stats": stats_t1,
    "T1_entries": sleeve_t1["entries"],
    "robustness": ROB,
    "iren_diagnostic": iren_diag,
    "verdict": verdict,
}
json.dump(results, open(f"{OUT}/price_triggered_results.json", "w"), indent=1, default=str)
with open(f"{OUT}/trades_triggered_T1.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net", "hold_days", "entry_grade"])
    w.writeheader()
    for tr in sleeve_t1["trades"]:
        w.writerow(tr)
print("\nwrote price_triggered_results.json and trades_triggered_T1.csv", flush=True)
print("T1 candidate:", verdict["T1_candidate"], flush=True)
