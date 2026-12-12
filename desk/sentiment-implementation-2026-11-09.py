#!/usr/bin/env python3
"""
Test #41 — completed grading system: the repo's sentiment analyst, ported
faithfully, with Muse as the release reader (Ani's directive 2026-11-09;
pre-registered in experiment-register.md BEFORE any scoring).

WHAT THIS DOES
  1. Recomputes the existing no-sentiment panels by exec'ing the panel code
     of grading-system-test-2026-11-08.py verbatim (same method as
     build_grade_actions_history.py).
  2. Builds the tone feature panel with the VENDORED repo module
     repo_port/backend/market/language.py (tone_features, verbatim) from
     the per-ticker tone frames in tone_layer/<TICKER>.json (Claude-scored
     from EDGAR EX-99.1 releases harvested by build_tone_layer_harvest.py).
  3. Computes the sentiment analyst exactly as repo desk/sentiment.py:
     SCORED legs (tone_guidance, tone_demand, tone_guidance_change,
     tone_pricing) gated by has_tone, rank_blend, then the opinions.py
     machinery (the harness's line-equivalent copies).
  4. Grades with repo desk/grading.py grade_stances logic (copied below):
     CTRL (control: no sentiment — must reproduce G2/C2 and the known H3
     numbers exactly), C5-EQ (primary completed system), C5-V3 (repo's
     installed value-3 weights), REC (the record configuration that
     produced Ani's Jan 2026 record: no value analyst, no veto).
  5. Validations (pre-registered): (a) anchor check at the 2026-01-09
     reset + stance decomposition + REC daily January grades; (b) tone
     rank IC at 20 sessions, beta-adjusted; (c) flat-H3-form sleeve
     comparison, price-only primary, corrected evaluation.
  6. Writes grades_completed_history.json, a snapshot candidate, and
     sentiment_implementation_results.json.

Paper only. The running H3 paper trade is NOT touched.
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
for t in UNIVERSE:
    recs = []
    try:
        doc = json.load(open(f"{FILES}/tone_layer/{t}.json"))
        raw = doc["records"]
    except FileNotFoundError:
        raw = []
    for r in raw:
        recs.append(language.ToneRecord(
            accession=r["accession"],
            reaction_date=datetime.date.fromisoformat(r["reaction_date"]),
            guidance=float(r["guidance"]), demand=float(r["demand"]),
            pricing=float(r["pricing"]), capex=float(r["capex"]),
            supply_constrained=float(r["supply_constrained"]),
            summary=r.get("summary", ""), model="Muse (Buddy subagent reader)",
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
    raise SystemExit("TONE-LAYER COMPLETENESS GATE FAILED — the scored tone layer "
                     "does not cover the harvest; refusing to run #41 on a partial "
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

# ---------------- 5a. anchor check ------------------------------------------
ANCHOR_DATE = "2026-01-09"
ai = int(cal.get_loc(ANCHOR_DATE))
ji = uix["IREN"]
anchor = {"reset": ANCHOR_DATE}
for name, G, V in (("CTRL_no_sentiment", G_CTRL, V_CTRL), ("C5-EQ", G_C5EQ, V_C5EQ),
                   ("C5-V3", G_C5V3, V_C5V3), ("REC", G_REC, V_REC)):
    anchor[name] = {"grade": letter(G[ai, ji]), "votes": round(float(V[ai, ji]), 4)}
anchor["stances_at_reset"] = {
    "fundamental": int(F_ST[ai, ji]), "technical": int(T_ST[ai, ji]),
    "sentiment": int(S_ST[ai, ji]), "value": int(V_ST[ai, ji]),
    "rotation": int(R_ST[ai, ji])}
anchor["sentiment_score_at_reset"] = (None if not np.isfinite(SENT_SCORE[ai, ji])
                                      else round(float(SENT_SCORE[ai, ji]), 4))
# the tone record in force for IREN at the anchor
in_force = [r for r in records_by_ticker["IREN"] if r.reaction_date <= cal[ai].date()]
if in_force:
    r = in_force[-1]
    anchor["iren_tone_in_force"] = {
        "accession": r.accession, "reaction_date": r.reaction_date.isoformat(),
        "guidance": r.guidance, "demand": r.demand, "pricing": r.pricing,
        "capex": r.capex, "supply_constrained": r.supply_constrained,
        "summary": r.summary}
# REC + C5-EQ daily grades through January 2026
jan = [(str(cal[i].date()), letter(G_REC[i, ji]), letter(G_C5EQ[i, ji]),
        int(S_ST[i, ji]), int(F_ST[i, ji]), int(T_ST[i, ji]))
       for i in range(T) if str(cal[i].date()).startswith("2026-01")]
anchor["january_2026_daily"] = [
    {"date": d, "REC": g1, "C5-EQ": g2, "sent_st": s, "fund_st": f, "tech_st": t}
    for d, g1, g2, s, f, t in jan]
anchor["rec_january_A_or_Aplus_days"] = sum(1 for row in anchor["january_2026_daily"] if row["REC"] in ("A", "A+"))
anchor["rec_january_Aplus_days"] = sum(1 for row in anchor["january_2026_daily"] if row["REC"] == "A+")
print("ANCHOR:", json.dumps(anchor, indent=1)[:1200], flush=True)

# ---------------- 5b. tone rank IC (beta-adjusted, 20 sessions) -------------
def spearman(x, y):
    from scipy.stats import rankdata
    rx, ry = rankdata(x), rankdata(y)
    if np.std(rx) == 0 or np.std(ry) == 0:
        return np.nan
    return float(np.corrcoef(rx, ry)[0, 1])

ics = []
last_t = T - 21
for t in range(start_idx, last_t + 1):
    with np.errstate(all="ignore"):
        fwd_raw = ADJ[t + 20] / ADJ[t] - 1
        fwd_spy = SPY_ADJ[t + 20] / SPY_ADJ[t] - 1
        fwd = fwd_raw - BETA[t] * fwd_spy
    sc = SENT_SCORE[t]
    ok = np.isfinite(sc) & np.isfinite(fwd)
    if ok.sum() >= 10:
        v = spearman(sc[ok], fwd[ok])
        if np.isfinite(v):
            ics.append(v)
ics = np.array(ics)
tone_ic = {"mean_ic": float(ics.mean()), "t_stat": float(ics.mean() / (ics.std(ddof=1) / np.sqrt(len(ics)))),
           "n_sessions": int(len(ics)),
           "mean_names_per_session": float(np.mean([int((np.isfinite(SENT_SCORE[t])).sum())
                                                    for t in range(start_idx, last_t + 1)]))}
print("TONE IC:", tone_ic, flush=True)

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

# ---------------- 6. outputs -------------------------------------------------
def actions_for(G):
    out = {}
    for j, t in enumerate(UNIVERSE):
        rows = []
        prev_a = False
        for i in RESETS:
            g = int(G[i, j]); a_now = g >= ORD["A"]
            act = ("Buy" if a_now and not prev_a else "Hold" if a_now else
                   "Sell" if prev_a else "Wait")
            rows.append({"reset_date": str(cal[i].date()), "grade": letter(g), "action": act})
            prev_a = a_now
        out[t] = rows
    return out

hist = {
    "generated_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).isoformat(timespec="seconds"),
    "source": "Test #41: repo grading implementation with the sentiment analyst restored; Muse as the release reader (release_tone/3 rubric verbatim); EDGAR EX-99.1 releases, repo event/reaction rules; other four analysts = the validated replications.",
    "variants": {
        "C5-EQ": "PRIMARY completed system: 5 analysts, equal weights, veto on (incl. sentiment).",
        "C5-V3": "5 analysts, repo installed ANALYST_WEIGHTS (value 3), veto on.",
        "REC": "Record configuration (Jan 2026 record): fundamental/technical/sentiment/rotation, equal weights, no value analyst, no veto."},
    "resets": reset_dates, "universe": UNIVERSE,
    "grades": {vid: {t: [letter(G[i, uix[t]]) for i in RESETS] for t in UNIVERSE}
               for vid, G in (("C5-EQ", G_C5EQ), ("C5-V3", G_C5V3), ("REC", G_REC))},
    "conviction_C5-EQ": {t: [round(float(C_C5EQ[i, uix[t]]), 6) for i in RESETS] for t in UNIVERSE},
    "actions_C5-EQ": actions_for(G_C5EQ),
    "anchor": anchor, "tone_ic": tone_ic, "coverage_records_per_name": coverage,
}
with open(f"{FILES}/grades_completed_history.json", "w") as f:
    json.dump(hist, f, indent=1)

last_i = RESETS[-1]
snap = {"generated_at": hist["generated_at"],
        "note": "CANDIDATE ONLY — not wired anywhere. Completed-system (C5-EQ) grades at the last reset and the final session, for Ani's decision.",
        "last_reset": reset_dates[-1], "final_session": str(cal[T - 1].date()),
        "names_at_last_reset": [{"ticker": t, "grade": letter(G_C5EQ[last_i, uix[t]]),
                                 "conviction": round(float(C_C5EQ[last_i, uix[t]]), 6),
                                 "votes": round(float(V_C5EQ[last_i, uix[t]]), 4)}
                                for t in UNIVERSE],
        "a_list_at_last_reset": [t for t in UNIVERSE if int(G_C5EQ[last_i, uix[t]]) >= ORD["A"]],
        "live_grades_informational": [{"ticker": t, "grade": letter(G_C5EQ[T - 1, uix[t]])}
                                      for t in UNIVERSE]}
with open(f"{FILES}/grades_completed_snapshot_candidate.json", "w") as f:
    json.dump(snap, f, indent=1)

def slim(rep):
    if rep is None:
        return None
    return {"eval": rep["eval"], "gate": rep["gate"], "open": rep["open"],
            "top_name": rep["top_name"],
            "eval_without_top": rep["eval_without_top"],
            "gate_without_top": rep["gate_without_top"],
            "trades": [{"ticker": e["ticker"], "in": e["in"], "out": e["out"],
                        "net": (None if e["net"] is None else round(e["net"], 4)),
                        "entry_grade": e.get("entry_grade")} for e in rep["trades"]]}
results = {"control_checks": control_checks, "anchor": anchor, "tone_ic": tone_ic,
           "coverage_records_per_name": coverage,
           "has_tone_share_window": float(has_tone[start_idx:].mean()),
           "sleeves": {k: slim(v) for k, v in sleeves.items()}}
with open(f"{FILES}/sentiment_implementation_results.json", "w") as f:
    json.dump(results, f, indent=1)
print("wrote grades_completed_history.json, snapshot candidate, results json", flush=True)
print("DONE", flush=True)
