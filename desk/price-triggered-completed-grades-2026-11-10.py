#!/usr/bin/env python3
"""
Test #48 \u2014 price-triggered COMPLETED grades (pre-registered in
experiment-register.md BEFORE running; Ani's directive 2026-11-10,
voice call: "I want to get rid of the 20 session rule and try to build
something based on price").

DESIGN (exactly as registered):
  * Panel: test #46's completed grading machinery via its byte-identical
    code path (grading-test panel prefix + DeepSeek tone layer + repo
    sentiment analyst + grade_stances_gen), C5-V3 configuration,
    computed at EVERY session, window 2022-10-03..2026-11-06,
    strictly point-in-time.
  * FIDELITY GATE (first): the daily panel sampled at the 52 resets
    must reproduce #46's C5-V3 reset grades EXACTLY (54/54 per reset
    vs grades_completed_history_deepseek.json) \u2014 else STOP.
  * Portfolio: blended 80% SPY / 20% sleeve (sibling accounting copied
    verbatim). Sleeve holds at most one name. ENTRY at any session
    close (sleeve flat): highest-conviction A/A+ name that session.
    EXIT at every close while held, whichever first: (a) daily grade
    drops below A; (b) close below the defined support \u2014 classic
    floor pivots (zones/trendlines machinery) computed point-in-time
    from the prior session's adjusted H/L/C; the defined support is
    the nearest of {S1, S2} strictly below the prior close. After an
    exit the sleeve parks in SPY the same close; re-entry on any
    LATER session (no other cooldown).
  * Costs: price-only PRIMARY (Ani's convention); 7.5 bps/side costed
    variant with run_grade's exact transition convention alongside.
  * BAR: beat BOTH the price-only flat-H3 control +271.0% AND the
    reset-grid completed C5-V3 +306.0%, AND pass the amended gate
    (beat SPY and QQQ overall and in >=2 of 3 sub-periods, Sharpe
    >= SPY, maxDD >= -35% absolute).

Paper only. Nothing live is touched; #35 / H3 / C5-V3 track / #45
stay frozen regardless of outcome.
"""
import json, os, sys, csv, datetime
import numpy as np
import pandas as pd

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, FILES + "/repo_port")
sys.path.insert(0, FILES)

# ---------------- 1. existing panels (exec grading-test prefix verbatim) ----
src = open(f"{FILES}/grading-system-test-2026-11-08.py").read()
marker = "simulation: 20-session resets"
assert marker in src
prefix = src.split(marker)[0]
ns = {"__name__": "grading_panels"}
exec(compile(prefix, "grading-system-test-2026-11-08.py [panel prefix]", "exec"), ns)

cal = ns["cal"]; T = ns["T"]; N = ns["N"]; UNIVERSE = ns["UNIVERSE"]; uix = ns["uix"]
ADJ = ns["ADJ"]; SPY_ADJ = ns["SPY_ADJ"]; BETA = ns["BETA"]
ORD = ns["ORD"]; GRADES = ns["GRADES"]; COST = ns["COST"]; START_CAP = ns["START_CAP"]
F_ST, F_CV = ns["F_ST"], ns["F_CV"]
T_ST, T_CV = ns["T_ST"], ns["T_CV"]
V_ST, V_CV = ns["V_ST"], ns["V_CV"]
R_ST, R_CV = ns["R_ST"], ns["R_CV"]
G2, C2 = ns["G2"], ns["C2"]
rank_blend = ns["rank_blend"]; opinion = ns["opinion"]
analyst_weights = ns["analyst_weights"]

start_idx = int(cal.get_loc("2022-10-03"))
RESETS = sorted(range(start_idx, T, 20))
reset_dates = [str(cal[i].date()) for i in RESETS]
print(f"panels: T={T} N={N} resets={len(RESETS)} ({reset_dates[0]}..{reset_dates[-1]})", flush=True)

# ---------------- 2. tone layer (vendored repo language.py) -----------------
from backend.market import language
from backend.market.panel import Panel as PanelShim

records_by_ticker = {}
coverage = {}
SKIPPED_TONE_RECORDS = []
for t in UNIVERSE:
    recs = []
    try:
        doc = json.load(open(f"{FILES}/tone_layer_deepseek/{t}.json"))
        raw = doc["records"]
    except FileNotFoundError:
        raw = []
    # #48 frozen-corpus filter: the live tone layer has grown since #46
    # (the adoption pickup, #47, scores new releases into the same
    # directory — e.g. CRWV's 2026-11-10 earnings release). This test's
    # registered corpus is #46's frozen harvest: keep exactly the
    # with-text accessions of tone_layer/<T>_releases.json. Skipped
    # records are logged and reported; the tone features are
    # point-in-time by reaction_date and the test window ends
    # 2026-11-06, so a post-window record cannot affect any figure.
    _rel_path = f"{FILES}/tone_layer/{t}_releases.json"
    if os.path.exists(_rel_path):
        _keep = {r["accession"] for r in json.load(open(_rel_path))["releases"] if r.get("text")}
        for r in raw:
            if r["accession"] not in _keep:
                print(f"frozen-corpus filter: skipping post-#46 record {t} "
                      f"{r['accession']} reaction_date={r.get('reaction_date')}", flush=True)
                SKIPPED_TONE_RECORDS.append({"ticker": t, "accession": r["accession"],
                                             "reaction_date": r.get("reaction_date")})
        raw = [r for r in raw if r["accession"] in _keep]
    for r in raw:
        recs.append(language.ToneRecord(
            accession=r["accession"],
            reaction_date=datetime.date.fromisoformat(r["reaction_date"]),
            guidance=float(r["guidance"]), demand=float(r["demand"]),
            pricing=float(r["pricing"]), capex=float(r["capex"]),
            supply_constrained=float(r["supply_constrained"]),
            summary=r.get("summary", ""), model="deepseek-v4.1-flash-1017 (DeepSeek via vLLM, DGX Spark)",
            prompt_version="release_tone/3", truncated=bool(r.get("truncated", False)),
            quarter_end=(datetime.date.fromisoformat(r["quarter_end"]) if r.get("quarter_end") else None),
            revenue_usd_m=r.get("revenue_usd_m"), eps_usd=r.get("eps_usd"),
            net_income_usd_m=r.get("net_income_usd_m"),
            gross_margin_pct=r.get("gross_margin_pct")))
    records_by_ticker[t] = tuple(sorted(recs, key=lambda r: r.reaction_date))
    coverage[t] = len(recs)
print("tone records per name:", {t: c for t, c in coverage.items() if c > 0}, flush=True)
print(f"names with >=1 scored release: {sum(1 for c in coverage.values() if c > 0)}/{N}", flush=True)

# COMPLETENESS GATE (implementation fix added for the 2026-11-09 re-run —
# the first run of this script executed while the scoring stage was still
# in progress: only IREN.json existed on disk, the loader's FileNotFoundError
# default silently converted the 50 missing frames into zero records, and
# the run "tested" a tone layer that was effectively absent — has_tone
# 0.54%, tone IC n=0, C5-EQ byte-identical to CTRL. Correctness fix only:
# every with-text release in a ticker's harvest file must have exactly one
# scored record, by accession, or the run HARD-STOPS here instead of
# producing numbers. Tickers with no harvest file (QQQ/SCHD/XLE — no CIK)
# are legitimately empty. No registered design choice is changed.)
_gate_violations = []
for t in UNIVERSE:
    _rel_path = f"{FILES}/tone_layer/{t}_releases.json"
    if not os.path.exists(_rel_path):
        continue
    _rel_doc = json.load(open(_rel_path))
    _expected = {r["accession"] for r in _rel_doc["releases"] if r.get("text")}
    _actual = {r.accession for r in records_by_ticker[t]}
    if _expected != _actual:
        _gate_violations.append(
            f"{t}: expected {len(_expected)} scored records, found {len(_actual)} "
            f"(missing {sorted(_expected - _actual)[:3]}, extra {sorted(_actual - _expected)[:3]})")
if _gate_violations:
    raise SystemExit("TONE-LAYER COMPLETENESS GATE FAILED — the DeepSeek-scored tone layer "
                     "does not cover the harvest; refusing to run #48 on a partial "
                     "layer:\n  " + "\n  ".join(_gate_violations))
print(f"tone-layer completeness gate: PASS (scored accessions == with-text harvest "
      f"accessions for every harvested ticker; total scored records "
      f"{sum(coverage.values())})", flush=True)

panel = PanelShim(dates=np.asarray(cal.values), tickers=list(UNIVERSE))
TONE = language.tone_features(panel, records_by_ticker)  # (T, N, 11) float32
FN = language.FEATURE_NAMES
has_tone = TONE[:, :, FN.index("has_tone")] > 0
print(f"has_tone share of name-sessions (window): "
      f"{float(has_tone[start_idx:].mean()):.3f}", flush=True)

# ---------------- 3. sentiment analyst (repo desk/sentiment.py, verbatim) ---
SCORED = ("tone_guidance", "tone_demand", "tone_guidance_change", "tone_pricing")
legs = [np.where(has_tone, TONE[:, :, FN.index(n)].astype(float), np.nan) for n in SCORED]
# sentiment.py calls backend.market.baselines.rank_blend — use the vendored
# repo function itself (verified byte-equivalent logic to the harness copy:
# mean of per-leg percentile ranks, NaN where any leg is NaN; percentile_rank
# needs >= 2 known values in a row).
from backend.market import baselines as market_baselines
SENT_SCORE = market_baselines.rank_blend(*legs)
S_ST, S_CV = opinion(SENT_SCORE)
print("sentiment stance shares: bull %.3f neut %.3f bear %.3f" % (
    float((S_ST == 1).mean()), float((S_ST == 0).mean()), float((S_ST == -1).mean())), flush=True)

# ---------------- 4. grading (repo desk/grading.py grade_stances) -----------
def grade_stances_gen(stances, convs, weights, veto, veto_names):
    """Repo grade_stances, generalised over the analyst subset (the repo's
    function takes sentiment as a required analyst; the no-sentiment control
    configuration is the harness's own grade_panel, reproduced via the same
    code path with sentiment absent and veto over (f, t, v) — see CTRL)."""
    w = analyst_weights(weights, tuple(stances))
    votes = np.zeros((T, N))
    for name, st in stances.items():
        votes = votes + w[name] * st
    grades = np.zeros((T, N), dtype=int)
    s = stances.get("sentiment")
    release_bullish = (s == 1) if s is not None else np.zeros((T, N), dtype=bool)
    both_bullish = (stances["fundamental"] == 1) & (stances["technical"] == 1)
    grades[votes >= 0.5] = ORD["B"]
    a_grade = (votes >= 2) | (release_bullish & (votes >= 1)) | (both_bullish & (votes >= 1.5))
    grades[a_grade] = ORD["A"]
    grades[release_bullish & (votes >= 2)] = ORD["A+"]
    summed = np.zeros((T, N))
    for name, cv in convs.items():
        summed = summed + w.get(name, 1.0) * np.nan_to_num(cv)
    if veto:
        vetoed = np.zeros((T, N), dtype=bool)
        for name in veto_names:
            vetoed = vetoed | (stances[name] == -1)
        grades[vetoed & (grades > ORD["B"])] = ORD["B"]
    return grades, votes, summed, w

ST4 = {"fundamental": F_ST, "technical": T_ST, "value": V_ST, "rotation": R_ST}
CV4 = {"fundamental": F_CV, "technical": T_CV, "value": V_CV, "rotation": R_CV}
ST5 = dict(ST4, sentiment=S_ST)
CV5 = dict(CV4, sentiment=S_CV)
ST_REC = {"fundamental": F_ST, "technical": T_ST, "sentiment": S_ST, "rotation": R_ST}
CV_REC = {"fundamental": F_CV, "technical": T_CV, "sentiment": S_CV, "rotation": R_CV}

H2_W = {"fundamental": 1.0, "technical": 1.0, "value": 1.0, "rotation": 0.5}
V3_W = {"fundamental": 1.0, "technical": 1.0, "sentiment": 1.0, "value": 3.0, "rotation": 0.5}

G_CTRL, V_CTRL, C_CTRL, _ = grade_stances_gen(ST4, CV4, H2_W, veto=True,
                                              veto_names=("fundamental", "technical", "value"))
ctrl_grades_match = bool(np.array_equal(G_CTRL, G2))
ctrl_conv_match = bool(np.allclose(C_CTRL, C2, atol=1e-9))
print(f"CONTROL grade panel reproduces G2 exactly: {ctrl_grades_match}; "
      f"conviction allclose: {ctrl_conv_match}", flush=True)

G_C5EQ, V_C5EQ, C_C5EQ, W_C5EQ = grade_stances_gen(ST5, CV5, None, veto=True,
                                                   veto_names=("fundamental", "technical", "sentiment", "value"))
G_C5V3, V_C5V3, C_C5V3, W_C5V3 = grade_stances_gen(ST5, CV5, V3_W, veto=True,
                                                   veto_names=("fundamental", "technical", "sentiment", "value"))
G_REC, V_REC, C_REC, W_REC = grade_stances_gen(ST_REC, CV_REC, None, veto=False, veto_names=())
print("C5-EQ weights:", {k: round(v, 3) for k, v in W_C5EQ.items()}, flush=True)
print("C5-V3 weights:", {k: round(v, 3) for k, v in W_C5V3.items()}, flush=True)
print("REC weights:", {k: round(v, 3) for k, v in W_REC.items()}, flush=True)

def letter(g):
    return GRADES[3 - int(g)]


# ---------------- 5c. sleeve comparison (machinery copied from the grading
# test / test #37-#38 corrected evaluation) -----------------------------------
RESET_SET = set(RESETS)

def run_grade(grades, conviction, cost=COST, banned=None):
    """Copied verbatim from grading-system-test-2026-11-08.py (one addition:
    `banned`, a name excluded from candidacy — used only for the
    without-top-trade sensitivity, as in prior tests)."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0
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
        if i in RESET_SET:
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
                         if int(grades[i, j]) >= ORD["A"] and t != banned]
                if cands:
                    cands.sort(reverse=True)
                    t = cands[0][1]; j = uix[t]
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
            "in_days": in_days, "park_days": park_days, "open": holding}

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

def daily_rets(values):
    v = np.array(values, dtype=float)
    return np.concatenate([[0.0], np.diff(v) / v[:-1]])

def norm_curve(values, dates):
    v = list(values); d = pd.DatetimeIndex(dates)
    scale = START_CAP / v[0]
    return [x * scale for x in v], d

adj = ns["adj"]
def bench_curve(t):
    s = adj[t].reindex(cal).loc["2022-10-03":"2026-11-06"]
    return [x * (START_CAP / s.iloc[0]) for x in s.values], s.index
spy_v, spy_d = bench_curve("SPY"); qqq_v, qqq_d = bench_curve("QQQ")

def blend_curve(sleeve_values):
    vs, _ = slice_norm(sleeve_values, cal)
    sr = daily_rets(vs); spy_r = daily_rets(spy_v)
    port = [START_CAP]
    for k in range(1, len(spy_v)):
        port.append(port[-1] * (1 + 0.80 * spy_r[k] + 0.20 * sr[k]))
    return port, spy_d

G1W = ("2022-10-03", "2023-12-29"); G2W = ("2024-01-02", "2025-10-24"); G3W = ("2025-10-27", "2026-11-06")

def evaluate_blended(sleeve_values):
    vals, dates = blend_curve(sleeve_values)
    nv, nd = norm_curve(vals, dates)
    return {"overall": stats(nv, nd), "G1": sub_stats(nv, nd, *G1W),
            "G2": sub_stats(nv, nd, *G2W), "G3": sub_stats(nv, nd, *G3W)}

BENCH = {w: {"SPY": sub_stats(spy_v, spy_d, *w), "QQQ": sub_stats(qqq_v, qqq_d, *w)}
         for w in (("2022-10-03", "2026-11-06"), G1W, G2W, G3W)}
BENCH_O = BENCH[("2022-10-03", "2026-11-06")]

def gate_verdict(ev):
    subs = [ev["G1"], ev["G2"], ev["G3"]]
    wins = [BENCH[w] for w in (G1W, G2W, G3W)]
    beats = [s["total"] > b["SPY"]["total"] and s["total"] > b["QQQ"]["total"]
             for s, b in zip(subs, wins)]
    o = ev["overall"]
    checks = {
        "beats_both_overall": bool(o["total"] > BENCH_O["SPY"]["total"] and o["total"] > BENCH_O["QQQ"]["total"]),
        "subperiods_beaten": int(sum(beats)), "consistency_ok": bool(sum(beats) >= 2),
        "drawdown_ok": bool(o["maxDD"] >= BENCH_O["SPY"]["maxDD"] - 0.05),
        "sharpe_ok": bool(o["sharpe"] >= BENCH_O["SPY"]["sharpe"])}
    checks["PASS"] = bool(all([checks["beats_both_overall"], checks["consistency_ok"],
                               checks["drawdown_ok"], checks["sharpe_ok"]]))
    return checks

def sleeve_report(grades, conv, cost):
    res = run_grade(grades, conv, cost=cost)
    ev = evaluate_blended(res["values"])
    # without-top: ban the name with the largest winning closed trade (or the
    # open position when it is the largest winner, per programme convention)
    closed = res["trades"]
    top_name, top_net = None, None
    for tr in closed:
        if top_net is None or tr["net"] > top_net:
            top_name, top_net = tr["ticker"], tr["net"]
    if res["open"] is not None:  # the open position may be the largest winner
        for e in res["entries"]:
            if e["out"] is None and e["ticker"] == res["open"]:
                unreal = float(ADJ[T - 1, uix[res["open"]]]) / e["in_px"] - 1
                if top_net is None or unreal > top_net:
                    top_name, top_net = res["open"], unreal
    ev_notop = None
    if top_name is not None:
        res2 = run_grade(grades, conv, cost=cost, banned=top_name)
        ev_notop = evaluate_blended(res2["values"])
    return {"eval": ev, "gate": gate_verdict(ev), "trades": res["entries"],
            "open": res["open"], "top_name": top_name,
            "eval_without_top": ev_notop,
            "gate_without_top": gate_verdict(ev_notop) if ev_notop else None}

sleeves = {}
# CONTROL (hard-stop checks first)
ctrl_costed = sleeve_report(G_CTRL, C_CTRL, COST)
ctrl_free = sleeve_report(G_CTRL, C_CTRL, 0.0)
known = json.load(open(f"{FILES}/trades_grading_H2.csv")) if False else list(csv.DictReader(open(f"{FILES}/trades_grading_H2.csv")))
ctrl_trades = [(e["ticker"], e["in"], e["out"]) for e in ctrl_costed["trades"]]
known_trades = [(r["ticker"], r["in"], r["out"]) for r in known]
# the open MU entry is in the entries list with out=None; closed known trades in the csv
ctrl_closed = [(e["ticker"], e["in"], e["out"]) for e in ctrl_costed["trades"] if e["out"] is not None]
control_checks = {
    "grade_panel_exact": ctrl_grades_match, "conviction_allclose": ctrl_conv_match,
    "costed_overall_pct": round(ctrl_costed["eval"]["overall"]["total"] * 100, 2),
    "costed_target_+270.3": abs(ctrl_costed["eval"]["overall"]["total"] * 100 - 270.3) < 0.15,
    "priceonly_overall_pct": round(ctrl_free["eval"]["overall"]["total"] * 100, 2),
    "priceonly_target_+271.0": abs(ctrl_free["eval"]["overall"]["total"] * 100 - 271.0) < 0.15,
    "priceonly_G1_pct": round(ctrl_free["eval"]["G1"]["total"] * 100, 2),
    "priceonly_G2_pct": round(ctrl_free["eval"]["G2"]["total"] * 100, 2),
    "priceonly_G3_pct": round(ctrl_free["eval"]["G3"]["total"] * 100, 2),
    "closed_trades_match_csv": ctrl_closed == known_trades,
    "open_position": ctrl_costed["open"]}
print("CONTROL CHECKS:", json.dumps(control_checks, indent=1), flush=True)
sleeves["CTRL_costed"] = ctrl_costed; sleeves["CTRL_priceonly"] = ctrl_free

for vid, G, C in (("C5-EQ", G_C5EQ, C_C5EQ), ("C5-V3", G_C5V3, C_C5V3)):
    sleeves[vid + "_priceonly"] = sleeve_report(G, C, 0.0)
    sleeves[vid + "_costed"] = sleeve_report(G, C, COST)
    r = sleeves[vid + "_priceonly"]
    print(f"{vid} price-only: overall {r['eval']['overall']['total']*100:+.1f}% "
          f"Sharpe {r['eval']['overall']['sharpe']:.2f} maxDD {r['eval']['overall']['maxDD']*100:.1f}% "
          f"gate PASS={r['gate']['PASS']} open={r['open']}", flush=True)


# ---------------- 5. FIDELITY GATE -----------------------------------------
hist46 = json.load(open(f"{FILES}/grades_completed_history_deepseek.json"))
assert hist46["resets"] == reset_dates, "history file reset grid != panel reset grid"
def sampled_letters(G):
    return {t: [letter(G[i, uix[t]]) for i in RESETS] for t in UNIVERSE}
fid = {}
all_match = True
mismatches = []
for vid, G in (("C5-V3", G_C5V3), ("C5-EQ", G_C5EQ)):
    got = sampled_letters(G)
    want = hist46["grades"][vid]
    mm = []
    for t in UNIVERSE:
        for k, (a, b) in enumerate(zip(got[t], want[t])):
            if a != b:
                mm.append({"ticker": t, "reset": reset_dates[k], "daily_panel": a, "test46": b})
    fid[vid] = {"match": len(mm) == 0, "n_mismatches": len(mm)}
    if vid == "C5-V3":
        mismatches = mm
        all_match = len(mm) == 0
    print(f"FIDELITY {vid}: {'EXACT 54/54 x 52 resets' if not mm else f'{len(mm)} MISMATCHES'}", flush=True)
if mismatches:
    print("FIDELITY GATE FAILED \u2014 first mismatches:", json.dumps(mismatches[:20], indent=1), flush=True)

# ---------------- 6. controls (sibling machinery, hard stops) ----------------
ctrl_costed = sleeve_report(G_CTRL, C_CTRL, COST)
ctrl_free = sleeve_report(G_CTRL, C_CTRL, 0.0)
v3_free = sleeve_report(G_C5V3, C_C5V3, 0.0)
v3_costed = sleeve_report(G_C5V3, C_C5V3, COST)
eq_free = sleeve_report(G_C5EQ, C_C5EQ, 0.0)
control_checks = {
    "ctrl_costed_pct": round(ctrl_costed["eval"]["overall"]["total"] * 100, 2),
    "ctrl_costed_target_+270.3": abs(ctrl_costed["eval"]["overall"]["total"] * 100 - 270.3) < 0.15,
    "ctrl_priceonly_pct": round(ctrl_free["eval"]["overall"]["total"] * 100, 2),
    "ctrl_priceonly_target_+271.0": abs(ctrl_free["eval"]["overall"]["total"] * 100 - 271.0) < 0.15,
    "c5v3_priceonly_pct": round(v3_free["eval"]["overall"]["total"] * 100, 2),
    "c5v3_priceonly_target_+306.0": abs(v3_free["eval"]["overall"]["total"] * 100 - 306.0) < 0.15,
    "c5eq_priceonly_pct": round(eq_free["eval"]["overall"]["total"] * 100, 2),
    "c5eq_priceonly_target_+283.8": abs(eq_free["eval"]["overall"]["total"] * 100 - 283.8) < 0.15,
}
print("CONTROL CHECKS:", json.dumps(control_checks, indent=1), flush=True)

if not all_match:
    out = {"fidelity_gate": fid, "fidelity_mismatches": mismatches,
           "control_checks": control_checks,
           "verdict": "STOPPED \u2014 fidelity gate failed; price-triggered run NOT executed (per registration)"}
    with open(f"{FILES}/price_triggered_completed_results.json", "w") as f:
        json.dump(out, f, indent=1)
    print("STOPPED at fidelity gate.", flush=True)
    sys.exit(2)

# ---------------- 7. point-in-time floor-pivot supports ----------------------
HIGH_A = ns["HIGH_A"]; LOW_A = ns["LOW_A"]
SUPPORT = np.full((T, N), np.nan)
for i in range(1, T):
    H = HIGH_A[i - 1]; L = LOW_A[i - 1]; C = ADJ[i - 1]
    with np.errstate(all="ignore"):
        P = (H + L + C) / 3.0
        S1 = 2 * P - H
        S2 = P - (H - L)
    sup = np.where(S1 < C, S1, np.where(S2 < C, S2, np.nan))
    SUPPORT[i] = sup
print("support coverage (window sessions x names):",
      float(np.isfinite(SUPPORT[start_idx:]).mean()), flush=True)

# ---------------- 8. the price-triggered sleeve -------------------------------
def run_grade_daily(grades, conviction, cost=COST):
    """Registered #48 sleeve: daily entry/exit checks at closes >= start_idx.
    Accounting mirrors run_grade: mark-to-market at loop top; exit cost,
    park-in cost, park-out cost and entry cost applied with run_grade's
    exact transition convention. After an exit at close t the sleeve
    parks in SPY at that close; the next possible entry is close t+1."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0; nan_marks = 0
    for i, dt in enumerate(cal):
        if holding is not None:
            j = uix[holding]
            prev = float(ADJ[i - 1, j]) if i > 0 else float(ADJ[i, j])
            cur = float(ADJ[i, j])
            if np.isfinite(cur) and np.isfinite(prev) and prev > 0:
                value = value * (cur / prev)
            else:
                nan_marks += 1
            if i >= start_idx:
                in_days += 1
        elif park_shares > 0:
            value = park_shares * float(SPY_ADJ[i])
            if i >= start_idx:
                park_days += 1
        if i >= start_idx:
            exited_today = False
            if holding is not None and entry_idx is not None and entry_idx < i:
                j = uix[holding]
                grade_exit = int(grades[i, j]) < ORD["A"]
                sup = float(SUPPORT[i, j]); close_t = float(ADJ[i, j])
                support_exit = bool(np.isfinite(sup) and np.isfinite(close_t) and close_t < sup)
                if grade_exit or support_exit:
                    exit_val = value * (1 - cost)
                    trades.append({"ticker": holding, "in": str(entry_date.date()),
                                   "out": str(dt.date()), "in_px": entry_px,
                                   "out_px": close_t, "net": exit_val / entry_val - 1,
                                   "hold_days": i - entry_idx, "entry_grade": None,
                                   "exit_reason": ("grade+support" if grade_exit and support_exit
                                                   else "grade" if grade_exit else "support"),
                                   "support_level": (None if not np.isfinite(sup) else round(sup, 4))})
                    value = exit_val; holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
                    exited_today = True
            if holding is None and not exited_today:
                cands = [(float(conviction[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(grades[i, j]) >= ORD["A"] and np.isfinite(ADJ[i, j])]
                if cands:
                    cands.sort(reverse=True)
                    t = cands[0][1]; j = uix[t]
                    px = float(ADJ[i, j])
                    if park_shares > 0:
                        value = park_shares * float(SPY_ADJ[i]) * (1 - cost); park_shares = 0.0
                    invest = value * (1 - cost)
                    holding = t; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
                    value = invest
                    trades.append({"ticker": t, "in": str(dt.date()), "out": None,
                                   "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                   "entry_grade": GRADES[3 - int(grades[i, j])],
                                   "exit_reason": None, "support_level": None})
                elif park_shares == 0:
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
        values.append(value)
    closed = [tr for tr in trades if tr["out"] is not None]
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days, "open": holding,
            "nan_marks": nan_marks}

def amended_gate(ev):
    o = ev["overall"]
    subs = [ev["G1"], ev["G2"], ev["G3"]]
    wins = [BENCH[w] for w in (G1W, G2W, G3W)]
    beats = [s["total"] > b["SPY"]["total"] and s["total"] > b["QQQ"]["total"]
             for s, b in zip(subs, wins)]
    checks = {
        "beats_both_overall": bool(o["total"] > BENCH_O["SPY"]["total"] and o["total"] > BENCH_O["QQQ"]["total"]),
        "subperiods_beaten": int(sum(beats)), "subperiod_beats": [bool(x) for x in beats],
        "consistency_ok": bool(sum(beats) >= 2),
        "sharpe_ok": bool(o["sharpe"] >= BENCH_O["SPY"]["sharpe"]),
        "drawdown_ok_absolute_-35": bool(o["maxDD"] >= -0.35)}
    checks["PASS"] = bool(all([checks["beats_both_overall"], checks["consistency_ok"],
                               checks["sharpe_ok"], checks["drawdown_ok_absolute_-35"]]))
    return checks

pt_free = run_grade_daily(G_C5V3, C_C5V3, cost=0.0)
pt_costed = run_grade_daily(G_C5V3, C_C5V3, cost=COST)
pt_ev_free = evaluate_blended(pt_free["values"])
pt_ev_costed = evaluate_blended(pt_costed["values"])
pt_gate = amended_gate(pt_ev_free)
bar = {
    "leg_i_beats_ctrl_+271.0": bool(pt_ev_free["overall"]["total"] > ctrl_free["eval"]["overall"]["total"]),
    "leg_ii_beats_c5v3_+306.0": bool(pt_ev_free["overall"]["total"] > v3_free["eval"]["overall"]["total"]),
    "leg_iii_amended_gate": bool(pt_gate["PASS"]),
}
bar["PASS"] = bool(all(bar.values()))
print(f"#48 price-only: {pt_ev_free['overall']['total']*100:+.1f}% Sharpe {pt_ev_free['overall']['sharpe']:.2f} "
      f"maxDD {pt_ev_free['overall']['maxDD']*100:.1f}% gate={pt_gate} bar={bar}", flush=True)
print(f"#48 costed: {pt_ev_costed['overall']['total']*100:+.1f}% "
      f"(entries {sum(1 for e in pt_costed['entries'])} exits {len(pt_costed['trades'])})", flush=True)

# ---------------- 9. case studies ---------------------------------------------
def a_episodes(ticker):
    j = uix[ticker]
    eps = []
    i = start_idx
    while i < T:
        if int(G_C5V3[i, j]) >= ORD["A"]:
            k = i
            while k + 1 < T and int(G_C5V3[k + 1, j]) >= ORD["A"]:
                k += 1
            eps.append({"start": str(cal[i].date()), "end": str(cal[k].date()),
                        "n_sessions": k - i + 1,
                        "grades": [letter(G_C5V3[m, j]) for m in range(i, k + 1)],
                        "entry_close": round(float(ADJ[i, j]), 4),
                        "end_close": round(float(ADJ[k, j]), 4),
                        "episode_ret": round(float(ADJ[k, j] / ADJ[i, j] - 1), 4),
                        "start_idx": i, "end_idx": k})
            i = k + 1
        else:
            i += 1
    return eps

def shadow_exit(ticker, start_i):
    """Registered exit rules applied to a lone position entered at close
    start_i (case-study lens only \u2014 ignores the one-name constraint):
    first close > start_i where grade < A or close < defined support."""
    j = uix[ticker]
    for i in range(start_i + 1, T):
        g = int(G_C5V3[i, j]) < ORD["A"]
        sup = float(SUPPORT[i, j]); c = float(ADJ[i, j])
        s = bool(np.isfinite(sup) and np.isfinite(c) and c < sup)
        if g or s:
            return {"exit_date": str(cal[i].date()), "exit_close": round(c, 4),
                    "reason": ("grade+support" if g and s else "grade" if g else "support"),
                    "support_level": (None if not np.isfinite(sup) else round(sup, 4)),
                    "ret_vs_episode_entry": round(float(ADJ[i, j] / ADJ[start_i, j] - 1), 4)}
    return {"exit_date": None, "note": "still open at window end"}

case = {}
for tk in ("CRWV", "IREN"):
    eps = a_episodes(tk)
    sys_trades = [e for e in pt_free["entries"] if e["ticker"] == tk]
    case[tk] = {
        "a_days_total_window": int(sum(e["n_sessions"] for e in eps)),
        "a_episodes": [{k2: v2 for k2, v2 in e.items() if k2 not in ("start_idx", "end_idx")} for e in eps],
        "episodes_with_shadow_exit": [
            {**{k2: v2 for k2, v2 in e.items() if k2 not in ("start_idx", "end_idx")},
             "shadow_exit": shadow_exit(tk, e["start_idx"])} for e in eps],
        "system_trades_priceonly": sys_trades,
    }
    print(f"{tk}: A days {case[tk]['a_days_total_window']}, episodes {len(eps)}, "
          f"system trades {len(sys_trades)}", flush=True)

# CRWV reset-system record
crwv_j = uix["CRWV"]
case["CRWV"]["a_resets_c5v3"] = [
    {"reset": reset_dates[k], "grade": letter(G_C5V3[RESETS[k], crwv_j]),
     "close": round(float(ADJ[RESETS[k], crwv_j]), 4)}
    for k in range(len(RESETS)) if int(G_C5V3[RESETS[k], crwv_j]) >= ORD["A"]]
case["CRWV"]["reset_sleeve_c5v3_trades"] = [e for e in v3_free["trades"] if e["ticker"] == "CRWV"]
# no-sentiment replication occupancy record (Ani's original observation)
try:
    occ = json.load(open(f"{FILES}/h3-paper-trading/grade_actions_history.json"))
    rows = occ["actions"]["CRWV"]
    pairs = []
    open_row = None
    for r in rows:
        if r["action_occupancy"] == "Buy":
            open_row = r
        elif r["action_occupancy"] == "Sell" and open_row is not None:
            i_in = int(cal.get_loc(open_row["reset_date"])); i_out = int(cal.get_loc(r["reset_date"]))
            pairs.append({"in": open_row["reset_date"], "out": r["reset_date"],
                          "net": round(float(ADJ[i_out, crwv_j] / ADJ[i_in, crwv_j] - 1), 4)})
            open_row = None
    case["CRWV"]["replication_occupancy_pairs"] = pairs
except Exception as ex:
    case["CRWV"]["replication_occupancy_pairs"] = f"unavailable: {ex}"

# IREN facts
iren_eps = case["IREN"]["a_episodes"]
case["IREN"]["a_reset_grades_c5v3"] = [letter(G_C5V3[i, uix["IREN"]]) for i in RESETS]
case["IREN"]["aplus_days"] = int(sum(1 for e in iren_eps for g in e["grades"] if g == "A+"))
case["CRWV"]["aplus_days"] = int(sum(1 for e in case["CRWV"]["a_episodes"] for g in e["grades"] if g == "A+"))

# ---------------- 10. outputs ---------------------------------------------------
def slim_eval(ev):
    return {k: ({kk: round(vv, 6) for kk, vv in v.items()} if isinstance(v, dict) else v)
            for k, v in ev.items()}
results = {
    "test": 48,
    "design": "price-triggered completed grades (C5-V3 daily panel; entry any close on A/A+, top conviction; exit grade<A or close below point-in-time floor-pivot support; 80/20 blend; sibling accounting)",
    "fidelity_gate": fid, "control_checks": control_checks,
    "tone_corpus_note": {"skipped_post_harvest_records": SKIPPED_TONE_RECORDS,
                         "explanation": "The live tone_layer_deepseek/ has grown since #46 via the #47 adoption pickup (new releases scored into the same directory). #48's registered corpus is #46's frozen harvest (tone_layer/<T>_releases.json with-text accessions); records outside it were filtered at load and are listed here. Tone features are point-in-time by reaction_date and the test window ends 2026-11-06, so post-window records cannot affect any in-window figure."},
    "benchmarks": {"overall": {"SPY_total": BENCH_O["SPY"]["total"], "QQQ_total": BENCH_O["QQQ"]["total"],
                               "SPY_sharpe": BENCH_O["SPY"]["sharpe"], "SPY_maxDD": BENCH_O["SPY"]["maxDD"]},
                   "G1": BENCH[G1W], "G2": BENCH[G2W], "G3": BENCH[G3W]},
    "ctrl_priceonly": {"eval": slim_eval(ctrl_free["eval"]), "trades": ctrl_free["trades"], "open": ctrl_free["open"]},
    "c5v3_reset_priceonly": {"eval": slim_eval(v3_free["eval"]), "trades": v3_free["trades"], "open": v3_free["open"]},
    "c5v3_reset_costed": {"eval": slim_eval(v3_costed["eval"])},
    "pt48_priceonly": {"eval": slim_eval(pt_ev_free), "amended_gate": pt_gate, "bar": bar,
                       "entries_n": sum(1 for e in pt_free["entries"]),
                       "round_trips": len(pt_free["trades"]), "open": pt_free["open"],
                       "in_days": pt_free["in_days"], "park_days": pt_free["park_days"],
                       "nan_marks": pt_free["nan_marks"], "trades": pt_free["entries"]},
    "pt48_costed": {"eval": slim_eval(pt_ev_costed),
                    "entries_n": sum(1 for e in pt_costed["entries"]),
                    "round_trips": len(pt_costed["trades"]), "open": pt_costed["open"]},
    "case_studies": case,
    "verdict": "PASS" if bar["PASS"] else "FAIL",
}
with open(f"{FILES}/price_triggered_completed_results.json", "w") as f:
    json.dump(results, f, indent=1)
print("wrote price_triggered_completed_results.json", flush=True)
print("VERDICT:", results["verdict"], flush=True)
print("DONE", flush=True)
