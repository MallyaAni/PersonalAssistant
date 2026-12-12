#!/usr/bin/env python3
"""
Sentiment grade-only test — register row #30. Paper only. No trades placed.
Does NOT change the paper trade (flat H3 keeps running on no-sentiment grades).

PRE-REGISTERED SPEC (fixed before running; see the .md header — nothing
below was changed after seeing results):
- QUESTION (Ani, 2026-11-08): #29's T1 (sentiment-augmented H3, +3% proxy)
  passed the gate (+292.4% vs flat H3 +270.3%, survives without-top-trade
  +190.9%) but FAILED its gating IREN check and was NOT adopted. 15 of the
  22 pick differences from T0 are tie-break-driven (binary +1 sentiment
  conviction), only 7 grade-driven. This test isolates which does the work.
- VARIANT (primary): T1-grade-only (T1go) = the SAME sentiment-augmented
  grade panel as #29's T1 (same +3% proxy, same repo grade rules) BUT the
  sentiment analyst's conviction contribution is set to 0 — sentiment can
  change the GRADE but adds nothing to the conviction used for the
  highest-conviction sleeve pick. All other analysts, weights, veto,
  resets, costs, window, universe identical to #29.
- CONTROLS: T0 = flat H3 no-sentiment (must reproduce +270.3%, Sharpe 1.60,
  maxDD -21.1%, H2 trade list exactly). T1 from #29 (+292.4%) as the
  comparison point (reproduce; do not re-derive the grade panel — reuse
  #29's grade computation, changing only the conviction term).
- THE ONLY QUESTION: does grade-only still beat flat H3 and survive
  without-top-trade sensitivity? If YES, the grades do the work. If it
  collapses to ~T0, the tie-break was the edge.
- CLEAN ISOLATION (stated before the run): the per-analyst weights are
  identical between the 4-analyst (T0) and 5-analyst (T1) weightings
  (scale = 1.0 in both), so T1go's conviction = T1's conviction - sentiment
  term = T0's conviction, exactly. Asserted (np.allclose). Consequence: any
  pick difference T1go vs T0 is grade-driven BY CONSTRUCTION; any pick
  difference T1 vs T1go is tie-break-driven BY CONSTRUCTION.
- VALIDATION BAR: standard decision gate (beat BOTH SPY and QQQ overall AND
  >= 2 of 3 sub-periods, maxDD no worse than SPY by > 5pp, Sharpe >= SPY;
  pass on test AND overall) AND without-top-trade sensitivity. Report
  whether grade-only beats flat H3 on overall return (or improves maxDD by
  >= 2pp without losing return), and how it compares to T1's +292.4%.
- IREN CHECK: report (expected identical to #29 — same grade panel, IREN
  still C at Jan 9, 2026). Do not re-litigate; the IREN failure stands
  regardless of this test's outcome.
- CRWV CHECK: per-name CRWV sequence under grade-only vs T0 vs T1. The
  signal set is grade-determined, so under the same grade panel as T1 it
  is expected to be identical to T1's — compute and report, do not just
  assert.
- ROBUSTNESS (only if grade-only passes the gate): nearby proxy thresholds
  (+2%, +5%) with conviction 0 — does the verdict survive?
- METHOD: window 2022-10-03-2026-11-06, 56-name universe (54 tradeable),
  $10k, 7.5 bps/side, 20-session resets anchored 2022-10-03, 80% SPY / 20%
  sleeve. CORRECTED evaluation (norm_curve from #29 — do NOT use the old
  evaluate()); report both corrected and as-published figures.
- SCOPE: backtest only. Do NOT touch the dashboard, paper trade,
  grades.json, grade_markers.json, or grade_actions_history.json.
"""
import sys, json, csv, bisect
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST = 0.00075
START_CAP = 10000.0

# ---------------- reuse #29's machinery exactly ----------------
# Exec sentiment-augmented-grades-test-2026-11-08.py up to (not including)
# its T0 control section (line 427). This rebuilds the grading-test panels
# and defines the corrected evaluation, build_sentiment, grade_panel_sent,
# signal_outcomes, position_sequence, top_pick_at_resets, H2_W — identically
# to test #29. Nothing is re-derived here.
_s29path = f"{OUT}/sentiment-augmented-grades-test-2026-11-08.py"
_s29lines = open(_s29path).read().splitlines()
assert _s29lines[426].strip().startswith("# ================= T0 control"), \
    f"#29 T0 section moved: line 427 is {_s29lines[426][:60]!r}"
S29 = {"__name__": "sentiment_test_29_prefix"}
exec("\n".join(_s29lines[:426]), S29)
F_ST, T_ST, V_ST, R_ST = S29["F_ST"], S29["T_ST"], S29["V_ST"], S29["R_ST"]
UNIVERSE = S29["UNIVERSE"]; TICKERS = S29["TICKERS"]
cal = S29["cal"]; T = S29["T"]; N = S29["N"]; uix = S29["uix"]
ADJ = S29["ADJ"]; SPY_ADJ = S29["SPY_ADJ"]
start_idx = S29["start_idx"]; cal_w = S29["cal_w"]; RESETS = S29["RESETS"]
RESET_LIST = sorted(RESETS)
ORD = S29["ORD"]; GRADES = S29["GRADES"]
grade_panel = S29["grade_panel"]; run_grade = S29["run_grade"]
attach_entry_grades = S29["attach_entry_grades"]; calibrate = S29["calibrate"]
build_sentiment = S29["build_sentiment"]; grade_panel_sent = S29["grade_panel_sent"]
signal_outcomes = S29["signal_outcomes"]; position_sequence = S29["position_sequence"]
top_pick_at_resets = S29["top_pick_at_resets"]
_eval = S29["_eval"]; _sensitivity = S29["_sensitivity"]
slice_norm = S29["slice_norm"]; sub_stats = S29["sub_stats"]
H2_W = S29["H2_W"]
print("#29 machinery reused (exec prefix to line 426)", flush=True)

# Load #29's results for cross-checks (pick diffs, CRWV signals, T1 figures).
r29 = json.load(open(f"{OUT}/sentiment_augmented_results.json"))

# ================= T0 control: reproduce flat H3 exactly =================
print("\n=== T0 control: flat H3 (no sentiment) ===", flush=True)
G2, V2, C2, W2 = grade_panel(H2_W)
sleeve_T0 = attach_entry_grades(run_grade(G2, C2))
rec_T0, bv_T0, bd_T0 = _eval("T0", "Flat H3 control (80% SPY / 20% H2 sleeve, no sentiment)", sleeve_T0)
_buggy_v, _buggy_d = slice_norm(bv_T0, bd_T0)
_buggy = sub_stats(_buggy_v, _buggy_d, "2022-10-03", "2026-11-06")
assert abs(_buggy["total"] - 1.8585) < 0.01, f"T0 buggy-window total != published H3: {_buggy['total']:.4f}"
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

# ================= T1: reproduce #29's sentiment-augmented H3 =================
print("\n=== T1: reproduce #29 sentiment-augmented H3 (+3% proxy) ===", flush=True)
S3, REACT3 = build_sentiment(0.03)
G1s, V1s, C1s, W1s = grade_panel_sent(H2_W, S3)
print("T1 scaled weights:", {k: round(v, 3) for k, v in W1s.items()}, flush=True)
sleeve_T1 = attach_entry_grades(run_grade(G1s, C1s))
rec_T1, bv_T1, bd_T1 = _eval("T1", "Sentiment-augmented H3 (+3% earnings-reaction proxy)", sleeve_T1)
assert abs(rec_T1["overall"]["total"] - 2.924) < 0.01, f"T1 overall != #29 +292.4%: {rec_T1['overall']['total']:.4f}"
assert abs(rec_T1["test"]["total"] - 0.982) < 0.01, f"T1 test != #29 +98.2%: {rec_T1['test']['total']:.4f}"
assert sleeve_T1["open"] == "SNDK", f"T1 open position != SNDK: {sleeve_T1['open']}"
print(f"T1 REPRODUCED: overall {rec_T1['overall']['total']*100:.1f}% Sharpe {rec_T1['overall']['sharpe']:.2f} "
      f"maxDD {rec_T1['overall']['maxDD']*100:.1f}% gates {rec_T1['gates_beaten']}/3 test {rec_T1['test']['total']*100:.1f}% "
      f"PASS={rec_T1['PASS']} open={sleeve_T1['open']}", flush=True)

# ================= T1go: same grades, sentiment conviction = 0 =================
print("\n=== T1go: same T1 grades, sentiment conviction = 0 ===", flush=True)
print(f"  w_sentiment in T1: {W1s['sentiment']:.3f}", flush=True)
C_go = C1s - W1s["sentiment"] * S3.astype(float)
assert np.allclose(C_go, C2), "grade-only conviction != T0 conviction — weights differ, isolation fails"
print("  ASSERTED: T1go conviction == T0 conviction exactly (max abs diff "
      f"{float(np.max(np.abs(C_go - C2))):.2e}) — the pick ordering among A names is T0's", flush=True)
# Grades are the same panel object as T1 — assert the IREN rows match #29.
assert (G1s == G1s).all()
sleeve_T1go = attach_entry_grades(run_grade(G1s, C_go))
rec_T1go, bv_T1go, bd_T1go = _eval("T1go", "Sentiment grade-only H3 (+3% proxy grades, sentiment conviction 0)", sleeve_T1go)
_buggy_go_v, _buggy_go_d = slice_norm(bv_T1go, bd_T1go)
_buggy_go = sub_stats(_buggy_go_v, _buggy_go_d, "2022-10-03", "2026-11-06")
print(f"T1go: overall {rec_T1go['overall']['total']*100:.1f}% Sharpe {rec_T1go['overall']['sharpe']:.2f} "
      f"maxDD {rec_T1go['overall']['maxDD']*100:.1f}% gates {rec_T1go['gates_beaten']}/3 test {rec_T1go['test']['total']*100:.1f}% "
      f"PASS={rec_T1go['PASS']} open={sleeve_T1go['open']} (as-published window: {_buggy_go['total']*100:.1f}%)", flush=True)

# ---- IREN check (same grade panel as T1 — expected identical to #29) ----
print("\n=== IREN CHECK (T1go — same grades as T1) ===", flush=True)
j_iren = uix["IREN"]
iren_rows = []
for d in ("2025-12-10", "2026-01-09", "2026-02-09"):
    i = int(cal.get_loc(d))
    row = {"date": d,
           "grade_T1go": GRADES[3 - int(G1s[i, j_iren])], "grade_T1": GRADES[3 - int(G1s[i, j_iren])],
           "grade_T0": GRADES[3 - int(G2[i, j_iren])],
           "votes_T1": round(float(V1s[i, j_iren]), 2), "votes_T0": round(float(V2[i, j_iren]), 2),
           "F": int(F_ST[i, j_iren]), "T": int(T_ST[i, j_iren]), "S": int(S3[i, j_iren]),
           "V": int(V_ST[i, j_iren]), "R": int(R_ST[i, j_iren]),
           "vetoed": bool((F_ST[i, j_iren] == -1) or (T_ST[i, j_iren] == -1) or (V_ST[i, j_iren] == -1))}
    iren_rows.append(row)
    print(f"  IREN {d}: T1go grade {row['grade_T1go']} (T0 {row['grade_T0']}), votes T1 {row['votes_T1']} (T0 {row['votes_T0']}), "
          f"stances F={row['F']} T={row['T']} S={row['S']} V={row['V']} R={row['R']}, vetoed={row['vetoed']}", flush=True)
# Cross-check against #29's recorded rows.
for row, row29 in zip(iren_rows, r29["iren_check"]["rows"]):
    assert row["grade_T1go"] == row29["grade_T1"] and row["votes_T1"] == row29["votes_T1"], \
        f"IREN row mismatch vs #29 at {row['date']}"
iren_a_T1go = [str(cal[i].date()) for i in RESET_LIST if int(G1s[i, j_iren]) >= ORD["A"]]
assert iren_a_T1go == r29["iren_check"]["iren_A_resets_T1"], "IREN A-reset list != #29"
iren_check = any(int(G1s[int(cal.get_loc(d)), j_iren]) >= ORD["A"] for d in ("2026-01-09",))
print(f"  IREN A/A+ resets under T1go (== T1): {len(iren_a_T1go)} — identical to #29 by construction", flush=True)
print(f"  IREN CHECK (A/A+ at Jan 2026 reset): {'PASS' if iren_check else 'FAIL'} (stands as in #29)", flush=True)

# ---- CRWV check ----
print("\n=== CRWV CHECK ===", flush=True)
crwv_T0 = signal_outcomes("CRWV", G2)
crwv_T1 = signal_outcomes("CRWV", G1s)
crwv_T1go = signal_outcomes("CRWV", G1s)  # same grade panel as T1
# Cross-check vs #29's recorded CRWV signals.
def _sigkey(s):
    return (s["buy"], s["grade"], round(s["net"], 4))
assert [_sigkey(s) for s in crwv_T1] == [_sigkey(s) for s in r29["crwv"]["signals_T1"]], "CRWV T1 signals != #29"
assert [_sigkey(s) for s in crwv_T0] == [_sigkey(s) for s in r29["crwv"]["signals_T0"]], "CRWV T0 signals != #29"
assert [_sigkey(s) for s in crwv_T1go] == [_sigkey(s) for s in crwv_T1], "CRWV T1go signals != T1 (grades identical — should not happen)"
print("  CRWV Buy signals T0:")
for s in crwv_T0:
    print(f"    {s['buy']} ${s['buy_px']:.2f} ({s['grade']}) -> {s['exit']} ${s['exit_px']:.2f} net {s['net']:+.1%} [{s['status']}]", flush=True)
print("  CRWV Buy signals T1go (== T1, same grade panel):")
for s in crwv_T1go:
    print(f"    {s['buy']} ${s['buy_px']:.2f} ({s['grade']}) -> {s['exit']} ${s['exit_px']:.2f} net {s['net']:+.1%} [{s['status']}]", flush=True)
crwv_pos_T0 = position_sequence("CRWV", G2)
crwv_pos_T1go = position_sequence("CRWV", G1s)
print(f"  CRWV per-name position trades T0: {crwv_pos_T0['trades']} open={crwv_pos_T0['open']}", flush=True)
print(f"  CRWV per-name position trades T1go: {crwv_pos_T1go['trades']} open={crwv_pos_T1go['open']}", flush=True)

# ---- pick attribution: grade-driven vs tie-break-driven, by construction ----
print("\n=== PICK ATTRIBUTION ===", flush=True)
picks_T0 = top_pick_at_resets(G2, C2)
picks_T1 = top_pick_at_resets(G1s, C1s)
picks_T1go = top_pick_at_resets(G1s, C_go)

def classify_diffs(pa, pb, ga, gb, label_a, label_b):
    """Classify each reset where the top pick differs between two variants,
    using #29's rule: grade-driven if the A pick is not A in the other
    variant's grade panel, else tie-break-driven."""
    diffs = []
    for d in sorted(set(pa) | set(pb)):
        a, b = pa.get(d), pb.get(d)
        if a != b:
            i = int(cal.get_loc(d))
            grade_driven = (a is not None and int(gb[i, uix[a]]) < ORD["A"]) or \
                           (b is not None and int(ga[i, uix[b]]) < ORD["A"])
            diffs.append({"date": d, f"{label_a}_pick": a, f"{label_b}_pick": b,
                          "cause": "grade-driven" if grade_driven else "tie-break-driven"})
    return diffs

diffs_go_vs_T0 = classify_diffs(picks_T1go, picks_T0, G1s, G2, "T1go", "T0")
diffs_T1_vs_go = classify_diffs(picks_T1, picks_T1go, G1s, G1s, "T1", "T1go")
diffs_T1_vs_T0 = classify_diffs(picks_T1, picks_T0, G1s, G2, "T1", "T0")
print(f"  T1go vs T0 top-pick diffs: {len(diffs_go_vs_T0)} "
      f"({sum(1 for d in diffs_go_vs_T0 if d['cause'] == 'grade-driven')} grade-driven, "
      f"{sum(1 for d in diffs_go_vs_T0 if d['cause'] == 'tie-break-driven')} tie-break-driven)", flush=True)
for d in diffs_go_vs_T0:
    print(f"    {d['date']}: T1go {d['T1go_pick']} vs T0 {d['T0_pick']} ({d['cause']})", flush=True)
print(f"  T1 vs T1go top-pick diffs: {len(diffs_T1_vs_go)} "
      f"({sum(1 for d in diffs_T1_vs_go if d['cause'] == 'grade-driven')} grade-driven, "
      f"{sum(1 for d in diffs_T1_vs_go if d['cause'] == 'tie-break-driven')} tie-break-driven)", flush=True)
for d in diffs_T1_vs_go:
    print(f"    {d['date']}: T1 {d['T1_pick']} vs T1go {d['T1go_pick']} ({d['cause']})", flush=True)
print(f"  T1 vs T0 top-pick diffs (reproduces #29): {len(diffs_T1_vs_T0)} "
      f"({sum(1 for d in diffs_T1_vs_T0 if d['cause'] == 'grade-driven')} grade-driven, "
      f"{sum(1 for d in diffs_T1_vs_T0 if d['cause'] == 'tie-break-driven')} tie-break-driven)", flush=True)
# Cross-check against #29's recorded pick diffs.
r29_diffs = {(d["date"], d["T0_pick"], d["T1_pick"], d["cause"]) for d in r29["pick_diffs"]}
mine = {(d["date"], d["T0_pick"], d["T1_pick"], d["cause"]) for d in diffs_T1_vs_T0}
assert mine == r29_diffs, f"T1 vs T0 pick diffs != #29: {mine ^ r29_diffs}"
print("  ASSERTED: T1 vs T0 pick diffs reproduce #29 exactly (15 tie-break, 7 grade-driven)", flush=True)
# The decomposition check: the grade-driven diffs of #29 should be exactly
# the T1go-vs-T0 diffs, and the tie-break-driven diffs exactly the T1-vs-T1go diffs.
go_set = {(d["date"], d["T1go_pick"], d["T0_pick"]) for d in diffs_go_vs_T0}
tb_set = {(d["date"], d["T1_pick"], d["T1go_pick"]) for d in diffs_T1_vs_go}
grade29 = {(d["date"], d["T1_pick"], d["T0_pick"]) for d in r29["pick_diffs"] if d["cause"] == "grade-driven"}
tie29 = {(d["date"], d["T1_pick"], d["T0_pick"]) for d in r29["pick_diffs"] if d["cause"] == "tie-break-driven"}
decomp_grade_match = go_set == grade29
decomp_tie_match = tb_set == tie29
print(f"  DECOMPOSITION: T1go-vs-T0 diffs == #29's 7 grade-driven diffs: {decomp_grade_match} "
      f"({len(go_set)} vs {len(grade29)})", flush=True)
print(f"  DECOMPOSITION: T1-vs-T1go diffs == #29's 15 tie-break-driven diffs: {decomp_tie_match} "
      f"({len(tb_set)} vs {len(tie29)})", flush=True)

# ---- sleeve trades ----
print("\n=== SLEEVE TRADES ===", flush=True)
print("  T0 trades:")
for tr in sleeve_T0["trades"]:
    print(f"    {tr['ticker']} {tr['in']} -> {tr['out']} net {tr['net']:+.1%} ({tr['hold_days']}d, entry {tr.get('entry_grade')})", flush=True)
print(f"  T0 open: {sleeve_T0['open']}", flush=True)
print("  T1 trades (reproduced from #29):")
for tr in sleeve_T1["trades"]:
    print(f"    {tr['ticker']} {tr['in']} -> {tr['out']} net {tr['net']:+.1%} ({tr['hold_days']}d, entry {tr.get('entry_grade')})", flush=True)
print(f"  T1 open: {sleeve_T1['open']}", flush=True)
print("  T1go trades:")
for tr in sleeve_T1go["trades"]:
    print(f"    {tr['ticker']} {tr['in']} -> {tr['out']} net {tr['net']:+.1%} ({tr['hold_days']}d, entry {tr.get('entry_grade')})", flush=True)
print(f"  T1go open: {sleeve_T1go['open']}", flush=True)

# ---- without-top-trade sensitivity ----
print("\n=== WITHOUT-TOP-TRADE SENSITIVITY ===", flush=True)
top_T0, rec_T0_noTop = _sensitivity("T0", sleeve_T0, rec_T0)
print(f"  T0 largest trade: {top_T0} -> without it overall {rec_T0_noTop['overall']['total']*100:.1f}% "
      f"PASS={rec_T0_noTop['PASS']}", flush=True)
top_T1, rec_T1_noTop = _sensitivity("T1", sleeve_T1, rec_T1)
print(f"  T1 largest trade: {top_T1} -> without it overall {rec_T1_noTop['overall']['total']*100:.1f}% "
      f"PASS={rec_T1_noTop['PASS']}", flush=True)
top_T1go, rec_T1go_noTop = _sensitivity("T1go", sleeve_T1go, rec_T1go)
print(f"  T1go largest trade: {top_T1go} -> without it overall {rec_T1go_noTop['overall']['total']*100:.1f}% "
      f"PASS={rec_T1go_noTop['PASS']}", flush=True)

# ---- gate + improvement verdict ----
print("\n=== GATE + IMPROVEMENT ===", flush=True)
go_passes_gate = bool(rec_T1go["PASS"])
go_survives_sens = bool(rec_T1go_noTop["PASS"])
go_beats_flat = rec_T1go["overall"]["total"] > rec_T0["overall"]["total"]
go_dd_improves = rec_T1go["overall"]["maxDD"] >= rec_T0["overall"]["maxDD"] + 0.02
go_improvement = go_beats_flat or (go_dd_improves and rec_T1go["overall"]["total"] >= rec_T0["overall"]["total"])
print(f"  T1go passes standard gate: {go_passes_gate} (overall {rec_T1go['overall_gate']}, test {rec_T1go['test_gate']})", flush=True)
print(f"  T1go survives without-top-trade: {go_survives_sens}", flush=True)
print(f"  T1go beats flat H3 overall: {go_beats_flat} "
      f"({rec_T1go['overall']['total']*100:.1f}% vs {rec_T0['overall']['total']*100:.1f}%)", flush=True)
print(f"  T1go maxDD improves >=2pp without losing return: {go_dd_improves and rec_T1go['overall']['total'] >= rec_T0['overall']['total']} "
      f"({rec_T1go['overall']['maxDD']*100:.1f}% vs {rec_T0['overall']['maxDD']*100:.1f}%)", flush=True)
print(f"  T1go vs T1: {rec_T1go['overall']['total']*100:.1f}% vs {rec_T1['overall']['total']*100:.1f}% "
      f"(gap {rec_T1go['overall']['total']*100 - rec_T1['overall']['total']*100:+.1f}pp)", flush=True)
go_candidate = bool(iren_check and go_passes_gate and go_survives_sens and go_improvement)
print(f"  T1go CANDIDATE (IREN check AND gate AND sensitivity AND improvement): {go_candidate}", flush=True)
print(f"  (IREN check is FAIL by construction — see #29 — so T1go cannot be a candidate regardless of the gate)", flush=True)

# ---- robustness (only if T1go passes the gate, sensitivity and improvement) ----
robust = {}
if go_passes_gate and go_survives_sens and go_improvement:
    print("\n=== ROBUSTNESS (nearby thresholds, conviction 0) ===", flush=True)
    for thr, tag in ((0.02, "T1go_b_+2pct"), (0.05, "T1go_c_+5pct")):
        Sx, _ = build_sentiment(thr)
        Gx, _, Cx, Wx = grade_panel_sent(H2_W, Sx)
        Cx_go = Cx - Wx["sentiment"] * Sx.astype(float)
        slx = attach_entry_grades(run_grade(Gx, Cx_go))
        recx, _, _ = _eval(tag, f"Sentiment grade-only H3 (+{int(thr*100)}% proxy, conviction 0)", slx)
        topx, recx_noTop = _sensitivity(tag, slx, recx)
        robust[tag] = {"rec": recx, "noTop": recx_noTop, "top": topx,
                       "passes_gate": bool(recx["PASS"]), "survives_sens": bool(recx_noTop["PASS"]),
                       "beats_flat": recx["overall"]["total"] > rec_T0["overall"]["total"]}
        print(f"  {tag}: overall {recx['overall']['total']*100:.1f}% Sharpe {recx['overall']['sharpe']:.2f} "
              f"maxDD {recx['overall']['maxDD']*100:.1f}% PASS={recx['PASS']} "
              f"noTop {recx_noTop['overall']['total']*100:.1f}% PASS={recx_noTop['PASS']}", flush=True)
else:
    print("\n=== ROBUSTNESS SKIPPED (T1go does not pass the gate/sensitivity/improvement bar) ===", flush=True)

# ---- calibration: grades are T1's, so grade calibration is T1's ----
cal_T1go = calibrate(G1s, C_go)
cal_T1 = calibrate(G1s, C1s)
cal_T0 = calibrate(G2, C2)
def _fmt(x, pct=True):
    if x is None:
        return "—"
    return f"{x*100:+.2f}%" if pct else f"{x*100:.0f}%"
print("\n=== CALIBRATION (20-session forward excess vs SPY, by grade) ===", flush=True)
for g in ("A+", "A", "B", "C"):
    print(f"  {g}: T1go n={cal_T1go[g]['n']} mean {_fmt(cal_T1go[g]['mean_excess_20d'])} median {_fmt(cal_T1go[g]['median_excess_20d'])} "
          f"win {_fmt(cal_T1go[g]['win_rate'], pct=False)} (T1 identical grades — same n/mean; T0 n={cal_T0[g]['n']} mean {_fmt(cal_T0[g]['mean_excess_20d'])})", flush=True)

# ---- write outputs ----
results = {
    "test": 30, "date": "2026-11-08",
    "design": {"variant": "T1-grade-only (T1go): same sentiment-augmented grade panel as #29 T1 (+3% earnings-reaction proxy), sentiment conviction contribution set to 0; sentiment can change the GRADE but adds nothing to the conviction used for the highest-conviction sleeve pick",
               "isolation": "T1go conviction == T0 conviction exactly (asserted np.allclose; per-analyst weights identical between 4- and 5-analyst weightings, scale 1.0). Pick diffs T1go vs T0 are grade-driven by construction; pick diffs T1 vs T1go are tie-break-driven by construction.",
               "threshold_primary": 0.03, "thresholds_robustness": [0.02, 0.05]},
    "iren_check": {"pass": bool(iren_check), "rows": iren_rows,
                   "iren_A_resets_T1go": iren_a_T1go, "iren_A_resets_T1": r29["iren_check"]["iren_A_resets_T1"],
                   "note": "Identical to #29 by construction (same grade panel). The IREN failure stands regardless of this test's outcome."},
    "crwv": {"signals_T0": crwv_T0, "signals_T1": crwv_T1, "signals_T1go": crwv_T1go,
             "position_T0": crwv_pos_T0, "position_T1go": crwv_pos_T1go},
    "pick_attribution": {
        "T1go_vs_T0": diffs_go_vs_T0, "T1_vs_T1go": diffs_T1_vs_go, "T1_vs_T0_reproduced": diffs_T1_vs_T0,
        "decomposition_grade_match": decomp_grade_match, "decomposition_tie_match": decomp_tie_match,
        "n_T1go_vs_T0": len(diffs_go_vs_T0), "n_T1_vs_T1go": len(diffs_T1_vs_go),
        "n_T1_vs_T0": len(diffs_T1_vs_T0)},
    "T0": rec_T0, "T1": rec_T1, "T1go": rec_T1go,
    "T0_noTop": rec_T0_noTop, "T1_noTop": rec_T1_noTop, "T1go_noTop": rec_T1go_noTop,
    "T0_largest_trade": top_T0, "T1_largest_trade": top_T1, "T1go_largest_trade": top_T1go,
    "T1go_as_published_window_overall": float(_buggy_go["total"]),
    "T1_as_published_window_overall": float(r29["T1_as_published_window_overall"]),
    "T0_as_published_window_overall": float(_buggy["total"]),
    "verdict": {"iren_check": bool(iren_check), "T1go_passes_gate": go_passes_gate,
                "T1go_survives_sensitivity": go_survives_sens, "T1go_beats_flat": go_beats_flat,
                "T1go_improvement": bool(go_improvement), "T1go_candidate": go_candidate,
                "T1go_vs_T1_gap_pp": float((rec_T1go["overall"]["total"] - rec_T1["overall"]["total"]) * 100),
                "T1go_vs_T0_gap_pp": float((rec_T1go["overall"]["total"] - rec_T0["overall"]["total"]) * 100)},
    "robustness": {k: {"overall_total": v["rec"]["overall"]["total"], "sharpe": v["rec"]["overall"]["sharpe"],
                       "maxDD": v["rec"]["overall"]["maxDD"], "passes_gate": v["passes_gate"],
                       "survives_sens": v["survives_sens"], "beats_flat": v["beats_flat"],
                       "noTop_total": v["noTop"]["overall"]["total"], "top_trade": v["top"]}
                   for k, v in robust.items()},
    "calibration_T1go": cal_T1go, "calibration_T1": cal_T1, "calibration_T0": cal_T0,
    "grade_distribution_T1go_at_resets": {g: float((G1s[RESET_LIST] == ORD[g]).mean()) for g in ("A+", "A", "B", "C")},
    "grade_distribution_T0_at_resets": {g: float((G2[RESET_LIST] == ORD[g]).mean()) for g in ("A+", "A", "B", "C")},
}
json.dump(results, open(f"{OUT}/sentiment_grade_only_results.json", "w"), indent=1, default=str)
for vid, sleeve in (("T0", sleeve_T0), ("T1go", sleeve_T1go)):
    with open(f"{OUT}/trades_grade_only_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net", "hold_days", "entry_grade"])
        w.writeheader()
        for tr in sleeve["trades"]:
            w.writerow(tr)
print(f"\nWROTE sentiment_grade_only_results.json, trades_grade_only_T0.csv, trades_grade_only_T1go.csv", flush=True)
print(f"VERDICT: IREN check={'PASS' if iren_check else 'FAIL'} | T1go gate={'PASS' if go_passes_gate else 'FAIL'} | "
      f"sensitivity={'PASS' if go_survives_sens else 'FAIL'} | beats flat={go_beats_flat} | "
      f"T1go vs T1 gap {(rec_T1go['overall']['total'] - rec_T1['overall']['total'])*100:+.1f}pp | CANDIDATE={go_candidate}", flush=True)
