#!/usr/bin/env python3
"""
Sentiment-augmented grades test — register row #29. Paper only. No trades placed.
Does NOT change the paper trade (flat H3 keeps running on no-sentiment grades).

PRE-REGISTERED SPEC (fixed before running; see the .md header — nothing
below was changed after seeing results):
- QUESTION (Ani, 2026-11-08): the repo's grades were better than our
  no-sentiment replication. Evidence: (1) IREN graded A/A+ in Jan 2026 in
  the repo but never A in our replication; (2) CRWV's three 2026 Buy signals
  in our replication all lost money (-37.3%, -20.0%, -30.7%). The missing
  piece is the sentiment analyst. Can a proxy for it restore IREN and
  improve H3?
- PROXY (primary): "release-bullish" = the most recent earnings release
  BEFORE the reset had a positive 2-day price reaction > +3%. Reaction =
  Adj Close 2 sessions after the release date / Adj Close on the release
  date - 1. Point-in-time only: the reaction must be fully observable by
  the reset (release date + 2 sessions <= reset); if the most recent
  release's reaction is not yet observable, fall back to the previous
  release whose reaction is observable. Sentiment stance = +1 (bullish) if
  the proxy fires, else 0 (neutral). NO bearish sentiment stance is
  invented. Earnings dates from data/earnings_dates.json (51 of 56 tickers
  have dates; the 5 without — QQQ, VIXY, SPY, SCHD, XLE — are ETFs/index
  with no earnings, stance 0 always).
- SENTIMENT CONVICTION (tie-break) = the stance itself (+1 bullish,
  0 neutral). Documented choice: the proxy is binary, so the minimal
  assumption is used. The GRADE does not depend on it — only the ordering
  among A names. A pick-comparison diagnostic reports whether any sleeve
  pick differs between T0 and T1 and whether the difference is grade-driven
  or tie-break-driven.
- GRADES: full grade panel recomputed with the sentiment analyst added —
  same 5-analyst structure, repo weights (H2 equal: fundamental 1,
  technical 1, sentiment 1, value 1, rotation 0.5; rescaled to the equal
  total, which leaves them unchanged), veto (any bearish core analyst caps
  the grade at B), A+/A/B/C rules exactly as repo grading.py grade_stances
  (A+ = release-bullish AND votes >= 2; A = votes >= 2, OR release-bullish
  AND votes >= 1, OR fundamental+technical both bullish AND votes >= 1.5;
  B = votes >= 0.5; else C). All other analysts unchanged — the
  grading-test panels are reused by exec'ing grading-system-test-2026-11-08.py
  up to (not including) its run section. A+ can now fire.
- VARIANTS: T0 = flat H3 no-sentiment control (must reproduce +270.3% true
  window, Sharpe 1.60, maxDD -21.1%, and the H2 trade list exactly).
  T1 = sentiment-augmented H3 (same 80/20, same resets, same costs) with
  the +3% proxy.
- VALIDATION BAR, in order:
  1. IREN CHECK (gating): does T1 grade IREN A or A+ at the Jan 2026
     resets? If NO, the proxy fails its primary purpose — report plainly
     as the headline and do NOT claim an improvement. (Still report T1's
     gate numbers.)
  2. GATE: T1 passes the standard decision gate (beat BOTH SPY and QQQ
     overall AND >= 2 of 3 sub-periods, maxDD no worse than SPY by > 5pp,
     Sharpe >= SPY; pass on test AND overall) AND survives without-top-trade
     sensitivity AND beats flat H3 on overall return (or improves maxDD by
     >= 2pp without losing return)? Only then a candidate.
  3. CRWV CHECK: CRWV's three 2026 Buy signals under T0 vs T1 — disappear,
     change dates/prices, or improve? Report the per-name CRWV signal
     outcomes under both.
  4. ROBUSTNESS (only if T1 passes): nearby proxy thresholds (+2%, +5%) —
     does the verdict survive?
- METHOD: window 2022-10-03-2026-11-06, 56-name universe (54 tradeable),
  $10k, 7.5 bps/side, 20-session resets anchored 2022-10-03, 80% SPY / 20%
  sleeve. Walk-forward tune/test as before. CORRECTED evaluation
  (norm_curve from sentiment-gate-test-2026-11-08.py — do NOT use the old
  evaluate()); report both corrected and as-published figures.
- SCOPE: backtest only. Do NOT touch the dashboard, paper trade,
  grades.json, grade_markers.json, or grade_actions_history.json.

IREN TRIGGER (pre-run finding, in the .md header): the repo's Jan 2026
IREN A/A+ could only have come from the sentiment analyst reading the
Nov 6, 2025 earnings release's TONE as bullish, persisting as the "last
release" into January. The 2-day price reaction to that release was -10.1%
(Nov 6 $66.96 -> Nov 10 $60.17). Tone and price reaction diverge — the
proxy is expected to FAIL the IREN check by construction.
"""
import sys, json, csv, bisect
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST = 0.00075
START_CAP = 10000.0

# ---------------- reuse the grading-test panels (exact) ----------------
# Exec grading-system-test-2026-11-08.py up to (not including) its run
# section (line 803). This rebuilds the four analyst panels and the opinion
# machinery identically to test #15 — no panel is re-derived here.
_gpath = f"{OUT}/grading-system-test-2026-11-08.py"
_glines = open(_gpath).read().splitlines()
assert _glines[802].strip().startswith("# ---------------- run H1, H2"), \
    f"grading-test run section moved: line 803 is {_glines[802][:60]!r}"
G = {"__name__": "grading_test_prefix"}
exec("\n".join(_glines[:802]), G)
# Panels and machinery now in G:
F_ST, F_CV = G["F_ST"], G["F_CV"]
T_ST, T_CV = G["T_ST"], G["T_CV"]
V_ST, V_CV = G["V_ST"], G["V_CV"]
R_ST, R_CV = G["R_ST"], G["R_CV"]
UNIVERSE = G["UNIVERSE"]; TICKERS = G["TICKERS"]
cal = G["cal"]; T = G["T"]; N = G["N"]; uix = G["uix"]
ADJ = G["ADJ"]; SPY_ADJ = G["SPY_ADJ"]
start_idx = G["start_idx"]; cal_w = G["cal_w"]; RESETS = G["RESETS"]
RESET_LIST = sorted(RESETS)
ORD = G["ORD"]; GRADES = G["GRADES"]
analyst_weights = G["analyst_weights"]; grade_panel = G["grade_panel"]
run_grade = G["run_grade"]; attach_entry_grades = G["attach_entry_grades"]
calibrate = G["calibrate"]; grade_distribution = G["grade_distribution"]
print("grading-test panels reused (exec prefix to line 802)", flush=True)

# ---------------- corrected evaluation (verbatim from sentiment-gate test #27) ----------------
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

def _sensitivity(vid, sleeve_res, rec):
    top = largest_trade(sleeve_res)
    mod = sleeve_without_trade(sleeve_res["values"], top)
    bv_m, bd_m = blend_curve(mod)
    rec_m, _, _ = evaluate(vid + "_noTop", f"{vid} without largest trade", bv_m, bd_m,
                           {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                            "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    return top, rec_m

# ---------------- sentiment proxy ----------------
EARN = json.load(open(f"{OUT}/data/earnings_dates.json"))
def build_sentiment(threshold):
    """Return (S, REACT): S is the (T, N) sentiment stance (+1 where the most
    recent earnings release before the session had a 2-day reaction >
    threshold, else 0); REACT maps ticker -> [(observable_from_idx,
    reaction)] per release. Reaction = Adj Close 2 sessions after the
    release date / Adj Close on the release date - 1. Point-in-time: the
    reaction must be fully observable by the session (release base + 2 <=
    session index); if the most recent release's reaction is not yet
    observable, fall back to the previous release whose reaction is
    observable. Names with no earnings dates get stance 0 always."""
    S = np.zeros((T, N), dtype=int)
    REACT = {}
    for j, t in enumerate(UNIVERSE):
        dates = (EARN.get(t) or {}).get("dates") or []
        events = []
        for d in dates:
            dt = pd.Timestamp(d)
            pos = int(cal.searchsorted(dt, side="right")) - 1  # last session <= release date
            if pos < 0 or pos + 2 >= T:
                continue
            r = float(ADJ[pos + 2, j]) / float(ADJ[pos, j]) - 1
            events.append((pos + 2, r, str(dt.date()), pos))
        events.sort()
        REACT[t] = events
        if not events:
            continue
        obs_idx = [e[0] for e in events]
        for i in range(T):
            k = bisect.bisect_right(obs_idx, i) - 1
            if k >= 0 and events[k][1] > threshold:
                S[i, j] = 1
    return S, REACT

def grade_panel_sent(weights, sent_stance, veto=True):
    """Mirror of repo grading.py grade_stances (and the grading test's
    grade_panel), with the sentiment analyst added as the 5th analyst.
    Sentiment conviction = stance (binary +1/0) — the minimal assumption
    for a binary proxy; the grade does not depend on it, only the tie-break
    among A names. Returns (grades, votes, summed conviction, weights)."""
    names = ("fundamental", "technical", "sentiment", "value", "rotation")
    stances = {"fundamental": F_ST, "technical": T_ST, "sentiment": sent_stance,
               "value": V_ST, "rotation": R_ST}
    convs = {"fundamental": F_CV, "technical": T_CV,
             "sentiment": sent_stance.astype(float),
             "value": V_CV, "rotation": R_CV}
    w = analyst_weights(weights, names)
    votes = np.zeros((T, N))
    for n in names:
        votes = votes + w[n] * stances[n]
    grades = np.zeros((T, N), dtype=int)
    release_bullish = sent_stance == 1
    both_bullish = (F_ST == 1) & (T_ST == 1)
    grades[votes >= 0.5] = ORD["B"]
    a_grade = (votes >= 2) | (release_bullish & (votes >= 1)) | (both_bullish & (votes >= 1.5))
    grades[a_grade] = ORD["A"]
    grades[release_bullish & (votes >= 2)] = ORD["A+"]
    summed = np.zeros((T, N))
    for n in names:
        summed = summed + w.get(n, 1.0) * np.nan_to_num(convs[n])
    vetoed = (F_ST == -1) | (T_ST == -1) | (sent_stance == -1) | (V_ST == -1)
    if veto:
        grades[vetoed & (grades > ORD["B"])] = ORD["B"]
    return grades, votes, summed, w

def signal_outcomes(ticker, grades):
    """Each Buy signal (grade A/A+ at a reset) -> exit at the next reset
    where the grade is below A, or the window end if still A. This is the
    chart-arrow outcome: every Buy arrow's forward return to its Sell."""
    j = uix[ticker]
    out = []
    for i in RESET_LIST:
        if int(grades[i, j]) >= ORD["A"]:
            ex = None
            for k in RESET_LIST:
                if k > i and int(grades[k, j]) < ORD["A"]:
                    ex = k; break
            if ex is not None:
                out.append({"ticker": ticker, "buy": str(cal[i].date()), "buy_px": float(ADJ[i, j]),
                            "exit": str(cal[ex].date()), "exit_px": float(ADJ[ex, j]),
                            "net": float(ADJ[ex, j]) / float(ADJ[i, j]) - 1,
                            "grade": GRADES[3 - int(grades[i, j])], "status": "closed"})
            else:
                out.append({"ticker": ticker, "buy": str(cal[i].date()), "buy_px": float(ADJ[i, j]),
                            "exit": str(cal[-1].date()), "exit_px": float(ADJ[-1, j]),
                            "net": float(ADJ[-1, j]) / float(ADJ[i, j]) - 1,
                            "grade": GRADES[3 - int(grades[i, j])], "status": "open"})
    return out

def position_sequence(ticker, grades):
    """Per-name position: buy at the first A/A+ reset, sell at the first
    later reset below A, rebuy at the next A/A+ reset. The sleeve-independent
    per-name trade sequence."""
    j = uix[ticker]
    holding = False; entry_px = None; entry_date = None; entry_idx = None
    closed = []
    for i in RESET_LIST:
        g = int(grades[i, j])
        if holding and g < ORD["A"]:
            out_px = float(ADJ[i, j])
            closed.append({"ticker": ticker, "in": entry_date, "out": str(cal[i].date()),
                           "in_px": entry_px, "out_px": out_px,
                           "net": (out_px / entry_px) * (1 - COST) ** 2 - 1,
                           "hold_days": i - entry_idx})
            holding = False; entry_px = None; entry_date = None; entry_idx = None
        if not holding and g >= ORD["A"]:
            holding = True; entry_px = float(ADJ[i, j]); entry_date = str(cal[i].date()); entry_idx = i
    open_pos = None
    if holding:
        open_pos = {"date": entry_date, "px": entry_px,
                    "unrealised": float(ADJ[-1, j]) / entry_px - 1}
    return {"trades": closed, "open": open_pos}

def top_pick_at_resets(grades, conv):
    """Top-conviction A/A+ name at each reset (the sleeve's candidate pick
    when flat)."""
    picks = {}
    for i in RESET_LIST:
        cands = [(float(conv[i, j]), t) for j, t in enumerate(UNIVERSE)
                 if int(grades[i, j]) >= ORD["A"]]
        if cands:
            cands.sort(reverse=True)
            picks[str(cal[i].date())] = cands[0][1]
    return picks

H2_W = {"fundamental": 1.0, "technical": 1.0, "value": 1.0, "rotation": 0.5}

# ================= T0 control: reproduce flat H3 exactly =================
print("\n=== T0 control: flat H3 (no sentiment) ===", flush=True)
G2, V2, C2, W2 = grade_panel(H2_W)
print("H2 scaled weights:", {k: round(v, 3) for k, v in W2.items()}, flush=True)
hist = json.load(open(f"{OUT}/h3-paper-trading/grade_actions_history.json"))
for j, t in enumerate(UNIVERSE):
    rows = {a["reset_date"]: a for a in hist["actions"][t]}
    for i in RESET_LIST:
        a = rows[str(cal[i].date())]
        assert int(G2[i, j]) == ORD[a["grade"]], f"T0 grade mismatch {t} {cal[i].date()}"
print("T0 grades match grade_actions_history.json at all 52 resets x 54 names", flush=True)
sleeve_T0 = attach_entry_grades(run_grade(G2, C2))
rec_T0, bv_T0, bd_T0 = _eval("T0", "Flat H3 control (80% SPY / 20% H2 sleeve, no sentiment)", sleeve_T0)
_buggy_v, _buggy_d = slice_norm(bv_T0, bd_T0)
_buggy = sub_stats(_buggy_v, _buggy_d, "2022-10-03", "2026-11-06")
print(f"T0 as-published-window (2023-07-06 start): overall {_buggy['total']*100:.1f}% Sharpe {_buggy['sharpe']:.2f} maxDD {_buggy['maxDD']*100:.1f}%", flush=True)
assert abs(_buggy["total"] - 1.8585) < 0.01, f"T0 buggy-window total != published H3: {_buggy['total']:.4f}"
assert abs(_buggy["maxDD"] - (-0.2112)) < 0.01, f"T0 buggy-window maxDD != published: {_buggy['maxDD']:.4f}"
assert abs(rec_T0["overall"]["total"] - 2.703) < 0.01, f"T0 corrected overall != +270.3%: {rec_T0['overall']['total']:.4f}"
assert abs(rec_T0["overall"]["sharpe"] - 1.60) < 0.05, f"T0 Sharpe != 1.60: {rec_T0['overall']['sharpe']:.3f}"
assert abs(rec_T0["overall"]["maxDD"] - (-0.211)) < 0.01, f"T0 maxDD != -21.1%: {rec_T0['overall']['maxDD']:.4f}"
assert abs(rec_T0["test"]["total"] - 0.7326) < 0.01, f"T0 test != +73.3%: {rec_T0['test']['total']:.4f}"
h2_log = list(csv.DictReader(open(f"{OUT}/trades_grading_H2.csv")))
h2_closed = [(r["ticker"], r["in"], r["out"]) for r in h2_log if r["out"]]
t0_closed = [(tr["ticker"], tr["in"], tr["out"]) for tr in sleeve_T0["trades"]]
assert h2_closed == t0_closed, f"T0 trade list != H2 log: {t0_closed} vs {h2_closed}"
assert sleeve_T0["open"] == "MU", f"T0 open position != MU: {sleeve_T0['open']}"
print(f"T0 REPRODUCED: overall {rec_T0['overall']['total']*100:.1f}% Sharpe {rec_T0['overall']['sharpe']:.2f} "
      f"maxDD {rec_T0['overall']['maxDD']*100:.1f}% gates {rec_T0['gates_beaten']}/3 test {rec_T0['test']['total']*100:.1f}% "
      f"PASS={rec_T0['PASS']} open={sleeve_T0['open']}", flush=True)

# ================= T1: sentiment-augmented H3 (+3% proxy) =================
print("\n=== T1: sentiment-augmented H3 (+3% proxy) ===", flush=True)
S3, REACT3 = build_sentiment(0.03)
# Diagnostics: the IREN and CRWV reactions the proxy reads.
for t in ("IREN", "CRWV"):
    print(f"  {t} earnings reactions (2-day, close-to-close):")
    for obs, r, d, pos in REACT3[t]:
        print(f"    {d}: {r:+.1%} (observable from {cal[obs].date()})")
n_bull_resets = int(S3[RESET_LIST].sum())
n_name_resets = S3[RESET_LIST].size
print(f"  sentiment bullish at resets: {n_bull_resets} of {n_name_resets} name-resets ({n_bull_resets/n_name_resets:.1%})", flush=True)
print(f"  names ever bullish at a reset: {sum(1 for j in range(N) if S3[RESET_LIST, j].any())} of {N}", flush=True)
G1s, V1s, C1s, W1s = grade_panel_sent(H2_W, S3)
print("T1 scaled weights:", {k: round(v, 3) for k, v in W1s.items()}, flush=True)
print(f"  grade distribution at resets — A+ {(G1s[RESET_LIST]==ORD['A+']).mean():.3f}, "
      f"A {(G1s[RESET_LIST]==ORD['A']).mean():.3f}, B {(G1s[RESET_LIST]==ORD['B']).mean():.3f}, "
      f"C {(G1s[RESET_LIST]==ORD['C']).mean():.3f} (T0: A {(G2[RESET_LIST]==ORD['A']).mean():.3f}, no A+)", flush=True)
sleeve_T1 = attach_entry_grades(run_grade(G1s, C1s))
rec_T1, bv_T1, bd_T1 = _eval("T1", "Sentiment-augmented H3 (+3% earnings-reaction proxy)", sleeve_T1)
_buggy1_v, _buggy1_d = slice_norm(bv_T1, bd_T1)
_buggy1 = sub_stats(_buggy1_v, _buggy1_d, "2022-10-03", "2026-11-06")
print(f"T1: overall {rec_T1['overall']['total']*100:.1f}% Sharpe {rec_T1['overall']['sharpe']:.2f} "
      f"maxDD {rec_T1['overall']['maxDD']*100:.1f}% gates {rec_T1['gates_beaten']}/3 test {rec_T1['test']['total']*100:.1f}% "
      f"PASS={rec_T1['PASS']} open={sleeve_T1['open']} (as-published window: {_buggy1['total']*100:.1f}%)", flush=True)

# ---- IREN check (gating) ----
print("\n=== IREN CHECK ===", flush=True)
j_iren = uix["IREN"]
iren_rows = []
for d in ("2025-12-10", "2026-01-09", "2026-02-09"):
    i = int(cal.get_loc(d))
    row = {"date": d,
           "grade_T1": GRADES[3 - int(G1s[i, j_iren])], "grade_T0": GRADES[3 - int(G2[i, j_iren])],
           "votes_T1": round(float(V1s[i, j_iren]), 2), "votes_T0": round(float(V2[i, j_iren]), 2),
           "F": int(F_ST[i, j_iren]), "T": int(T_ST[i, j_iren]), "S": int(S3[i, j_iren]),
           "V": int(V_ST[i, j_iren]), "R": int(R_ST[i, j_iren]),
           "vetoed": bool((F_ST[i, j_iren] == -1) or (T_ST[i, j_iren] == -1) or (V_ST[i, j_iren] == -1))}
    iren_rows.append(row)
    print(f"  IREN {d}: T1 grade {row['grade_T1']} (T0 {row['grade_T0']}), votes T1 {row['votes_T1']} (T0 {row['votes_T0']}), "
          f"stances F={row['F']} T={row['T']} S={row['S']} V={row['V']} R={row['R']}, vetoed={row['vetoed']}", flush=True)
iren_a_T1 = [str(cal[i].date()) for i in RESET_LIST if int(G1s[i, j_iren]) >= ORD["A"]]
iren_a_T0 = [str(cal[i].date()) for i in RESET_LIST if int(G2[i, j_iren]) >= ORD["A"]]
print(f"  IREN grades A/A+ at ANY reset — T1: {iren_a_T1} | T0: {iren_a_T0}", flush=True)
iren_check = any(int(G1s[int(cal.get_loc(d)), j_iren]) >= ORD["A"] for d in ("2026-01-09",))
print(f"  IREN CHECK (A/A+ at Jan 2026 reset): {'PASS' if iren_check else 'FAIL'}", flush=True)

# ---- CRWV check ----
print("\n=== CRWV CHECK ===", flush=True)
crwv_T0 = signal_outcomes("CRWV", G2)
crwv_T1 = signal_outcomes("CRWV", G1s)
print("  CRWV Buy signals T0:")
for s in crwv_T0:
    print(f"    {s['buy']} ${s['buy_px']:.2f} ({s['grade']}) -> {s['exit']} ${s['exit_px']:.2f} net {s['net']:+.1%} [{s['status']}]", flush=True)
print("  CRWV Buy signals T1:")
for s in crwv_T1:
    print(f"    {s['buy']} ${s['buy_px']:.2f} ({s['grade']}) -> {s['exit']} ${s['exit_px']:.2f} net {s['net']:+.1%} [{s['status']}]", flush=True)
crwv_pos_T0 = position_sequence("CRWV", G2)
crwv_pos_T1 = position_sequence("CRWV", G1s)
print(f"  CRWV per-name position trades T0: {crwv_pos_T0['trades']} open={crwv_pos_T0['open']}", flush=True)
print(f"  CRWV per-name position trades T1: {crwv_pos_T1['trades']} open={crwv_pos_T1['open']}", flush=True)

# ---- pick comparison (grade-driven vs tie-break-driven) ----
print("\n=== PICK COMPARISON (T0 vs T1 top-conviction A name at each reset) ===", flush=True)
picks_T0 = top_pick_at_resets(G2, C2)
picks_T1 = top_pick_at_resets(G1s, C1s)
pick_diffs = []
for d in sorted(set(picks_T0) | set(picks_T1)):
    a, b = picks_T0.get(d), picks_T1.get(d)
    if a != b:
        i = int(cal.get_loc(d))
        # grade-driven if the T0 pick is not A in T1, or the T1 pick was not A in T0
        grade_driven = (a is not None and int(G1s[i, uix[a]]) < ORD["A"]) or \
                       (b is not None and int(G2[i, uix[b]]) < ORD["A"])
        pick_diffs.append({"date": d, "T0_pick": a, "T1_pick": b,
                           "cause": "grade-driven" if grade_driven else "tie-break-driven"})
        print(f"  {d}: T0 pick {a} -> T1 pick {b} ({pick_diffs[-1]['cause']})", flush=True)
print(f"  resets where the top pick differs: {len(pick_diffs)} of {len(RESET_LIST)}", flush=True)

# ---- sleeve trades ----
print("\n=== SLEEVE TRADES ===", flush=True)
print("  T0 trades:")
for tr in sleeve_T0["trades"]:
    print(f"    {tr['ticker']} {tr['in']} -> {tr['out']} net {tr['net']:+.1%} ({tr['hold_days']}d, entry {tr.get('entry_grade')})", flush=True)
print(f"  T0 open: {sleeve_T0['open']}", flush=True)
print("  T1 trades:")
for tr in sleeve_T1["trades"]:
    print(f"    {tr['ticker']} {tr['in']} -> {tr['out']} net {tr['net']:+.1%} ({tr['hold_days']}d, entry {tr.get('entry_grade')})", flush=True)
print(f"  T1 open: {sleeve_T1['open']}", flush=True)

# ---- without-top-trade sensitivity ----
print("\n=== WITHOUT-TOP-TRADE SENSITIVITY ===", flush=True)
top_T0, rec_T0_noTop = _sensitivity("T0", sleeve_T0, rec_T0)
print(f"  T0 largest trade: {top_T0} -> without it overall {rec_T0_noTop['overall']['total']*100:.1f}% "
      f"PASS={rec_T0_noTop['PASS']}", flush=True)
top_T1, rec_T1_noTop = _sensitivity("T1", sleeve_T1, rec_T1)
print(f"  T1 largest trade: {top_T1} -> without it overall {rec_T1_noTop['overall']['total']*100:.1f}% "
      f"PASS={rec_T1_noTop['PASS']}", flush=True)

# ---- gate + improvement verdict ----
print("\n=== GATE + IMPROVEMENT ===", flush=True)
t1_passes_gate = bool(rec_T1["PASS"])
t1_survives_sens = bool(rec_T1_noTop["PASS"])
t1_beats_flat = rec_T1["overall"]["total"] > rec_T0["overall"]["total"]
t1_dd_improves = rec_T1["overall"]["maxDD"] >= rec_T0["overall"]["maxDD"] + 0.02
t1_improvement = t1_beats_flat or (t1_dd_improves and rec_T1["overall"]["total"] >= rec_T0["overall"]["total"])
print(f"  T1 passes standard gate: {t1_passes_gate} (overall {rec_T1['overall_gate']}, test {rec_T1['test_gate']})", flush=True)
print(f"  T1 survives without-top-trade: {t1_survives_sens}", flush=True)
print(f"  T1 beats flat H3 overall: {t1_beats_flat} "
      f"({rec_T1['overall']['total']*100:.1f}% vs {rec_T0['overall']['total']*100:.1f}%)", flush=True)
print(f"  T1 maxDD improves >=2pp without losing return: {t1_dd_improves and rec_T1['overall']['total'] >= rec_T0['overall']['total']} "
      f"({rec_T1['overall']['maxDD']*100:.1f}% vs {rec_T0['overall']['maxDD']*100:.1f}%)", flush=True)
t1_candidate = bool(iren_check and t1_passes_gate and t1_survives_sens and t1_improvement)
print(f"  T1 CANDIDATE (IREN check AND gate AND sensitivity AND improvement): {t1_candidate}", flush=True)

# ---- robustness (only if T1 passes the gate, sensitivity and improvement) ----
robust = {}
if t1_passes_gate and t1_survives_sens and t1_improvement:
    print("\n=== ROBUSTNESS (nearby thresholds) ===", flush=True)
    for thr, tag in ((0.02, "T1b_+2pct"), (0.05, "T1c_+5pct")):
        Sx, _ = build_sentiment(thr)
        Gx, _, Cx, _ = grade_panel_sent(H2_W, Sx)
        slx = attach_entry_grades(run_grade(Gx, Cx))
        recx, _, _ = _eval(tag, f"Sentiment-augmented H3 (+{int(thr*100)}% proxy)", slx)
        topx, recx_noTop = _sensitivity(tag, slx, recx)
        robust[tag] = {"rec": recx, "noTop": recx_noTop, "top": topx,
                       "passes_gate": bool(recx["PASS"]), "survives_sens": bool(recx_noTop["PASS"]),
                       "beats_flat": recx["overall"]["total"] > rec_T0["overall"]["total"]}
        print(f"  {tag}: overall {recx['overall']['total']*100:.1f}% Sharpe {recx['overall']['sharpe']:.2f} "
              f"maxDD {recx['overall']['maxDD']*100:.1f}% PASS={recx['PASS']} "
              f"noTop {recx_noTop['overall']['total']*100:.1f}% PASS={recx_noTop['PASS']}", flush=True)
else:
    print("\n=== ROBUSTNESS SKIPPED (T1 does not pass the gate/sensitivity/improvement bar) ===", flush=True)

# ---- calibration: do T1 grades still rank returns? ----
cal_T1 = calibrate(G1s, C1s)
cal_T0 = calibrate(G2, C2)
def _fmt(x, pct=True):
    if x is None:
        return "—"
    return f"{x*100:+.2f}%" if pct else f"{x*100:.0f}%"
print("\n=== CALIBRATION (20-session forward excess vs SPY, by grade) ===", flush=True)
for g in ("A+", "A", "B", "C"):
    print(f"  {g}: T1 n={cal_T1[g]['n']} mean {_fmt(cal_T1[g]['mean_excess_20d'])} median {_fmt(cal_T1[g]['median_excess_20d'])} "
          f"win {_fmt(cal_T1[g]['win_rate'], pct=False)} | T0 n={cal_T0[g]['n']} mean {_fmt(cal_T0[g]['mean_excess_20d'])}", flush=True)

# ---- write outputs ----
results = {
    "test": 29, "date": "2026-11-08",
    "proxy": {"definition": "release-bullish = most recent earnings release before the reset had a 2-day price reaction > +3% (Adj Close 2 sessions after the release date / Adj Close on the release date - 1), reaction fully observable by the reset, fallback to previous observable release; stance +1 if fires else 0; no bearish stance invented; sentiment conviction = stance",
             "threshold_primary": 0.03, "thresholds_robustness": [0.02, 0.05],
             "earnings_source": "data/earnings_dates.json (51 of 56 tickers have dates; QQQ, VIXY, SPY, SCHD, XLE are ETFs/index, stance 0)",
             "sentiment_bullish_name_resets_at_resets": n_bull_resets,
             "sentiment_bullish_share_at_resets": n_bull_resets / n_name_resets,
             "names_ever_bullish_at_a_reset": int(sum(1 for j in range(N) if S3[RESET_LIST, j].any()))},
    "iren_check": {"pass": bool(iren_check),
                   "rows": iren_rows,
                   "iren_A_resets_T1": iren_a_T1, "iren_A_resets_T0": iren_a_T0,
                   "iren_nov2025_earnings_reaction_2d": float([r for _, r, d, _ in REACT3["IREN"] if d == "2025-11-06"][0]) if any(d == "2025-11-06" for _, _, d, _ in REACT3["IREN"]) else None},
    "crwv": {"signals_T0": crwv_T0, "signals_T1": crwv_T1,
             "position_T0": crwv_pos_T0, "position_T1": crwv_pos_T1},
    "pick_diffs": pick_diffs,
    "T0": rec_T0, "T1": rec_T1,
    "T0_noTop": rec_T0_noTop, "T1_noTop": rec_T1_noTop,
    "T0_largest_trade": top_T0, "T1_largest_trade": top_T1,
    "T1_as_published_window_overall": float(_buggy1["total"]),
    "T0_as_published_window_overall": float(_buggy["total"]),
    "verdict": {"iren_check": bool(iren_check), "T1_passes_gate": t1_passes_gate,
                "T1_survives_sensitivity": t1_survives_sens, "T1_beats_flat": t1_beats_flat,
                "T1_improvement": bool(t1_improvement), "T1_candidate": t1_candidate},
    "robustness": {k: {"overall_total": v["rec"]["overall"]["total"], "sharpe": v["rec"]["overall"]["sharpe"],
                       "maxDD": v["rec"]["overall"]["maxDD"], "passes_gate": v["passes_gate"],
                       "survives_sens": v["survives_sens"], "beats_flat": v["beats_flat"],
                       "noTop_total": v["noTop"]["overall"]["total"], "top_trade": v["top"]}
                   for k, v in robust.items()},
    "calibration_T1": cal_T1, "calibration_T0": cal_T0,
    "grade_distribution_T1_at_resets": {g: float((G1s[RESET_LIST] == ORD[g]).mean()) for g in ("A+", "A", "B", "C")},
    "grade_distribution_T0_at_resets": {g: float((G2[RESET_LIST] == ORD[g]).mean()) for g in ("A+", "A", "B", "C")},
}
json.dump(results, open(f"{OUT}/sentiment_augmented_results.json", "w"), indent=1, default=str)
for vid, sleeve in (("T0", sleeve_T0), ("T1", sleeve_T1)):
    with open(f"{OUT}/trades_sentiment_aug_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net", "hold_days", "entry_grade"])
        w.writeheader()
        for tr in sleeve["trades"]:
            w.writerow(tr)
print(f"\nWROTE sentiment_augmented_results.json, trades_sentiment_aug_T0.csv, trades_sentiment_aug_T1.csv", flush=True)
print(f"VERDICT: IREN check={'PASS' if iren_check else 'FAIL'} | T1 gate={'PASS' if t1_passes_gate else 'FAIL'} | "
      f"sensitivity={'PASS' if t1_survives_sens else 'FAIL'} | beats flat={t1_beats_flat} | CANDIDATE={t1_candidate}", flush=True)
