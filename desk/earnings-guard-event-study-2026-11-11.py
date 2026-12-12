#!/usr/bin/env python3
"""Test #51 — earnings-guard event study (registered 2026-11-11, BEFORE running).

Question (Ani's challenge): the catalyst guard blocks entries around a name's
own earnings. For own-name earnings in the 54-name book, how do entries perform
on each side of the print?

Design (pre-registered in experiment-register.md, #51 section):
  * Events: EDGAR earnings releases from tone_layer_deepseek/<T>.json; dating
    rule = the stored reaction_date (repo EarningsEvent.reaction_date:
    acceptance date in America/New_York, +1 calendar day if accepted >=16:00
    ET). Reaction session S0 = first panel session on/after the reaction
    date. Event kept iff S0 in [2022-10-03, 2026-11-06]; deduped per
    (ticker, S0).
  * Entries at closes indexed by offset k from S0: BLIND k=-2, k=-1;
    INFORMED k=0..+4 (k=0 = close of the first session after the print).
    Forward returns +1/+5/+20 sessions, price-only, adjusted closes.
  * Conditioning: completed daily grade (C5-V3) on the entry date
    (A/A+ vs B vs C); informed entries also split by the sign of the
    reaction-session return (close S0 / close S0-1 - 1; >=0 up, <0 down).
  * Control: same-name entries at every window session with no print of
    that name within +/-10 sessions, pooled per grade band.
  * Fidelity gate (hard stop): the daily C5-V3 panel built here, sampled at
    the 52 resets, must reproduce grades_completed_history_deepseek.json
    exactly (54/54 per reset), as in #48.
  * Verdict bars (fixed in advance): day-after block WRONGLY BLOCKING iff
    informed k=+1 entries show positive mean AND median +5 with n >= 40;
    pre-print block JUSTIFIED iff blind k=-1 entries show negative mean +5
    OR left-tail share >= 25% at +5; otherwise MIXED/INCONCLUSIVE.

Panels and the daily grade panel are built with test #48's exact machinery
(grading-test panel prefix + vendored repo tone features + grade_stances_gen).
No live file is touched.
"""
import json, os, sys, datetime
import numpy as np
import pandas as pd

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, FILES + "/repo_port")
sys.path.insert(0, FILES)

WIN_START = "2022-10-03"
WIN_END = "2026-11-06"
HORIZONS = (1, 5, 20)

# ---------------- 1. panels (exec grading-test prefix verbatim, as #48) ----
src = open(f"{FILES}/grading-system-test-2026-11-08.py").read()
marker = "simulation: 20-session resets"
assert marker in src
prefix = src.split(marker)[0]
ns = {"__name__": "grading_panels"}
exec(compile(prefix, "grading-system-test-2026-11-08.py [panel prefix]", "exec"), ns)

cal = ns["cal"]; T = ns["T"]; N = ns["N"]; UNIVERSE = ns["UNIVERSE"]; uix = ns["uix"]
ADJ = ns["ADJ"]; GRADES = ns["GRADES"]; ORD = ns["ORD"]
F_ST, F_CV = ns["F_ST"], ns["F_CV"]
T_ST, T_CV = ns["T_ST"], ns["T_CV"]
V_ST, V_CV = ns["V_ST"], ns["V_CV"]
R_ST, R_CV = ns["R_ST"], ns["R_CV"]
rank_blend = ns["rank_blend"]; opinion = ns["opinion"]
analyst_weights = ns["analyst_weights"]

start_idx = int(cal.get_loc(WIN_START))
end_idx = int(cal.get_loc(WIN_END))
RESETS = sorted(range(start_idx, T, 20))
reset_dates = [str(cal[i].date()) for i in RESETS]
print(f"panels: T={T} N={N} window idx {start_idx}..{end_idx} "
      f"({WIN_START}..{WIN_END})", flush=True)
assert len(UNIVERSE) == 54, f"universe is {len(UNIVERSE)}, expected 54"

# ---------------- 2. tone records (full live layer; events defined on it) --
from backend.market import language
from backend.market.panel import Panel as PanelShim

records_by_ticker = {}
all_records = {}          # ticker -> list of raw record dicts
for t in UNIVERSE:
    try:
        doc = json.load(open(f"{FILES}/tone_layer_deepseek/{t}.json"))
        raw = doc["records"]
    except FileNotFoundError:
        raw = []
    all_records[t] = raw
    recs = []
    for r in raw:
        recs.append(language.ToneRecord(
            accession=r["accession"],
            reaction_date=datetime.date.fromisoformat(r["reaction_date"]),
            guidance=float(r["guidance"]), demand=float(r["demand"]),
            pricing=float(r["pricing"]), capex=float(r["capex"]),
            supply_constrained=float(r["supply_constrained"]),
            summary=r.get("summary", ""),
            model="deepseek-v4.1-flash-1017 (DeepSeek via vLLM, DGX Spark)",
            prompt_version="release_tone/3", truncated=bool(r.get("truncated", False)),
            quarter_end=(datetime.date.fromisoformat(r["quarter_end"]) if r.get("quarter_end") else None),
            revenue_usd_m=r.get("revenue_usd_m"), eps_usd=r.get("eps_usd"),
            net_income_usd_m=r.get("net_income_usd_m"),
            gross_margin_pct=r.get("gross_margin_pct")))
    records_by_ticker[t] = tuple(sorted(recs, key=lambda r: r.reaction_date))
print("tone records per name (nonzero):",
      {t: len(v) for t, v in all_records.items() if v}, flush=True)

# ---------------- 3. sentiment analyst + daily completed grades (#48) ------
panel = PanelShim(dates=np.asarray(cal.values), tickers=list(UNIVERSE))
TONE = language.tone_features(panel, records_by_ticker)
FN = language.FEATURE_NAMES
has_tone = TONE[:, :, FN.index("has_tone")] > 0

SCORED = ("tone_guidance", "tone_demand", "tone_guidance_change", "tone_pricing")
legs = [np.where(has_tone, TONE[:, :, FN.index(n)].astype(float), np.nan) for n in SCORED]
from backend.market import baselines as market_baselines
SENT_SCORE = market_baselines.rank_blend(*legs)
S_ST, S_CV = opinion(SENT_SCORE)

def grade_stances_gen(stances, convs, weights, veto, veto_names):
    """Repo grade_stances, generalised over the analyst subset (verbatim #48)."""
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

ST5 = {"fundamental": F_ST, "technical": T_ST, "value": V_ST,
       "rotation": R_ST, "sentiment": S_ST}
CV5 = {"fundamental": F_CV, "technical": T_CV, "value": V_CV,
       "rotation": R_CV, "sentiment": S_CV}
V3_W = {"fundamental": 1.0, "technical": 1.0, "sentiment": 1.0,
        "value": 3.0, "rotation": 0.5}
G_C5V3, _, _, _ = grade_stances_gen(
    ST5, CV5, V3_W, veto=True,
    veto_names=("fundamental", "technical", "sentiment", "value"))

def letter(g):
    return GRADES[3 - int(g)]

def band(g):
    l = letter(g)
    return "A" if l in ("A", "A+") else l  # 'A' band = A/A+ pooled

# ---------------- 4. FIDELITY GATE (hard stop, as #48) ----------------------
hist = json.load(open(f"{FILES}/grades_completed_history_deepseek.json"))
assert hist["resets"] == reset_dates, "history reset grid != panel reset grid"
mm = []
for t in UNIVERSE:
    j = uix[t]
    for k, i in enumerate(RESETS):
        a, b = letter(G_C5V3[i, j]), hist["grades"]["C5-V3"][t][k]
        if a != b:
            mm.append({"ticker": t, "reset": reset_dates[k], "panel": a, "stored": b})
print(f"FIDELITY C5-V3: {'EXACT 54/54 x 52 resets' if not mm else f'{len(mm)} MISMATCHES'}",
      flush=True)
if mm:
    out = {"fidelity_gate": {"match": False, "n_mismatches": len(mm),
                             "first": mm[:20]},
           "verdict": "STOPPED — fidelity gate failed; event study NOT executed"}
    json.dump(out, open(f"{FILES}/earnings_guard_event_study_results.json", "w"), indent=1)
    print("STOPPED at fidelity gate.", flush=True)
    sys.exit(2)

# ---------------- 5. events -------------------------------------------------
cal_dates = [str(d.date()) for d in cal]
def s0_index(reaction_date):
    """First panel session on/after the reaction date (calendar date)."""
    i = int(cal.searchsorted(pd.Timestamp(reaction_date)))
    return i if i < T else None

events = []               # one per (ticker, S0)
dupes = []
for t in UNIVERSE:
    j = uix[t]
    seen = {}
    for r in all_records[t]:
        i = s0_index(r["reaction_date"])
        if i is None:
            continue
        if i in seen:
            dupes.append({"ticker": t, "reaction_date": r["reaction_date"],
                          "kept_accession": seen[i], "dropped_accession": r["accession"]})
            continue
        seen[i] = r["accession"]
        if start_idx <= i <= end_idx:
            events.append({"ticker": t, "j": j, "accession": r["accession"],
                           "reaction_date": r["reaction_date"], "s0": i,
                           "s0_date": cal_dates[i]})
print(f"events in window: {len(events)} "
      f"(dupes dropped: {len(dupes)})", flush=True)

# every print session per ticker (any date) — used for the control exclusion
prints_by_ticker = {}
for t in UNIVERSE:
    s = set()
    for r in all_records[t]:
        i = s0_index(r["reaction_date"])
        if i is not None:
            s.add(i)
    prints_by_ticker[t] = s

# ---------------- 6. cross-check vs yfinance announcement dates -------------
yf = json.load(open(f"{FILES}/data/earnings_dates.json"))
xcheck = {"agree": 0, "disagree": [], "yf_unmatched": []}
for ev in events:
    R = datetime.date.fromisoformat(ev["reaction_date"])
    cands = {str(R), str(R - datetime.timedelta(days=1))}
    yf_dates = set((yf.get(ev["ticker"]) or {}).get("dates") or [])
    if cands & yf_dates:
        xcheck["agree"] += 1
    else:
        xcheck["disagree"].append({"ticker": ev["ticker"], "reaction_date": ev["reaction_date"],
                                   "s0_date": ev["s0_date"]})
for t in UNIVERSE:
    ev_R = {ev["reaction_date"] for ev in events if ev["ticker"] == t}
    ev_cands = set()
    for rs in ev_R:
        R = datetime.date.fromisoformat(rs)
        ev_cands |= {str(R), str(R - datetime.timedelta(days=1))}
    for d in (yf.get(t) or {}).get("dates") or []:
        if WIN_START <= d <= WIN_END and d not in ev_cands:
            xcheck["yf_unmatched"].append({"ticker": t, "yf_date": d})
print(f"cross-check: {xcheck['agree']}/{len(events)} EDGAR events match a yfinance "
      f"announcement date (reaction date or reaction-1d); "
      f"{len(xcheck['disagree'])} disagree; "
      f"{len(xcheck['yf_unmatched'])} yfinance dates in-window unmatched", flush=True)

# ---------------- 7. entries + forward returns ------------------------------
def fwd(e, h):
    """Forward return from entry index e over h sessions; None if unavailable."""
    if e < 0 or e + h >= T:
        return None
    p0, p1 = ADJ[e, CUR_J[0]], ADJ[e + h, CUR_J[0]]
    if not (np.isfinite(p0) and np.isfinite(p1)) or p0 <= 0:
        return None
    return float(p1 / p0 - 1)

CUR_J = [0]  # mutable cell so fwd() can see the current column

def entry_obs(ticker, j, e):
    """Forward returns + grade band for an entry at session index e."""
    global CUR_J
    CUR_J[0] = j
    out = {"ticker": ticker, "entry_idx": e, "entry_date": cal_dates[e],
           "grade": letter(G_C5V3[e, j]), "band": band(G_C5V3[e, j])}
    for h in HORIZONS:
        out[f"r{h}"] = fwd(e, h)
    return out

event_rows = []           # per (event, offset k) observations
for ev in events:
    j = ev["j"]; s0 = ev["s0"]
    reaction = None
    if s0 - 1 >= 0 and np.isfinite(ADJ[s0, j]) and np.isfinite(ADJ[s0 - 1, j]) and ADJ[s0 - 1, j] > 0:
        reaction = float(ADJ[s0, j] / ADJ[s0 - 1, j] - 1)
    for k in (-2, -1, 0, 1, 2, 3, 4):
        e = s0 + k
        if e < 0 or e >= T:
            continue
        o = entry_obs(ev["ticker"], j, e)
        o.update({"accession": ev["accession"], "reaction_date": ev["reaction_date"],
                  "s0_date": ev["s0_date"], "k": k,
                  "side": "blind" if k < 0 else "informed",
                  "reaction": reaction,
                  "reaction_sign": (None if reaction is None else
                                    ("up" if reaction >= 0 else "down"))})
        event_rows.append(o)

control_rows = []
for t in UNIVERSE:
    j = uix[t]
    pset = prints_by_ticker[t]
    for e in range(start_idx, end_idx + 1):
        if any(abs(e - p) <= 10 for p in pset):
            continue
        o = entry_obs(t, j, e)
        o.update({"k": None, "side": "control"})
        control_rows.append(o)
print(f"event observations: {len(event_rows)}; control observations: {len(control_rows)}",
      flush=True)

# ---------------- 8. stats ---------------------------------------------------
def cell_stats(rows):
    out = {}
    for h in HORIZONS:
        vals = np.array([r[f"r{h}"] for r in rows if r[f"r{h}"] is not None], dtype=float)
        out[f"n{h}"] = int(len(vals))
        out[f"mean{h}"] = float(vals.mean()) if len(vals) else None
        out[f"median{h}"] = float(np.median(vals)) if len(vals) else None
    v5 = np.array([r["r5"] for r in rows if r["r5"] is not None], dtype=float)
    out["hit5"] = float((v5 > 0).mean()) if len(v5) else None
    out["tail5"] = float((v5 < -0.10).mean()) if len(v5) else None
    return out

def table(rows, keyfn):
    groups = {}
    for r in rows:
        groups.setdefault(keyfn(r), []).append(r)
    return {str(k): cell_stats(v) for k, v in sorted(groups.items(), key=lambda kv: str(kv[0]))}

blind = [r for r in event_rows if r["side"] == "blind"]
informed = [r for r in event_rows if r["side"] == "informed"]
results = {
    "test": 51,
    "design": "earnings-guard event study; S0 = first session on/after EDGAR reaction date; "
              "blind k=-2,-1; informed k=0..+4; fwd +1/+5/+20; price-only; C5-V3 daily grades",
    "fidelity_gate": {"match": True, "resets": len(RESETS)},
    "n_events": len(events),
    "events_per_ticker": {t: sum(1 for ev in events if ev["ticker"] == t) for t in UNIVERSE},
    "dupes_dropped": dupes,
    "cross_check": {"agree": xcheck["agree"], "n_events": len(events),
                    "disagree": xcheck["disagree"], "yf_unmatched": xcheck["yf_unmatched"]},
    "blind_by_k": table(blind, lambda r: r["k"]),
    "blind_by_k_band": table(blind, lambda r: (r["k"], r["band"])),
    "informed_by_k": table(informed, lambda r: r["k"]),
    "informed_by_k_band": table(informed, lambda r: (r["k"], r["band"])),
    "informed_by_k_sign": table(informed, lambda r: (r["k"], r["reaction_sign"])),
    "informed_by_k_band_sign": table(informed,
                                     lambda r: (r["k"], r["band"], r["reaction_sign"])),
    "control_by_band": table(control_rows, lambda r: r["band"]),
    "control_all": cell_stats(control_rows),
    "reaction_dist": cell_stats([{"r1": None, "r5": ev_r, "r20": None} for ev_r in
                                 [r["reaction"] for r in event_rows
                                  if r["k"] == 0 and r["reaction"] is not None]]),
}

# ---------------- 9. verdict vs pre-registered bars --------------------------
inf1 = results["informed_by_k"].get("1", {})
bl1 = results["blind_by_k"].get("-1", {})
bar_day_after = (inf1.get("n5", 0) >= 40 and inf1.get("mean5") is not None
                 and inf1["mean5"] > 0 and inf1["median5"] is not None
                 and inf1["median5"] > 0)
bar_preprint = (bl1.get("mean5") is not None
                and (bl1["mean5"] < 0 or (bl1.get("tail5") or 0) >= 0.25))
if bar_day_after and bar_preprint:
    verdict = ("BOTH BARS MET — day-after block is WRONGLY BLOCKING (informed +1 "
               "entries make money on average) AND the pre-print block is JUSTIFIED "
               "(blind entries lose / tail-heavy): the evidence supports narrowing "
               "the guard to the blind side only. PROPOSAL only — no live change.")
elif bar_day_after:
    verdict = ("Day-after bar MET — the day-after block is WRONGLY BLOCKING; "
               "pre-print bar NOT met — the blind side is not shown to be harmful "
               "either. PROPOSAL only — no live change.")
elif bar_preprint:
    verdict = ("Pre-print bar MET — the pre-print block is JUSTIFIED; day-after "
               "bar NOT met — informed +1 entries do not clear the positivity bar. "
               "Guard stands as designed. PROPOSAL only — no live change.")
else:
    verdict = ("MIXED/INCONCLUSIVE — neither pre-registered bar is met; the guard "
               "stays as-is by default. PROPOSAL only — no live change.")
results["verdict"] = verdict
results["bars"] = {"day_after_wrongly_blocking": bool(bar_day_after),
                   "preprint_justified": bool(bar_preprint),
                   "informed_k+1": inf1, "blind_k-1": bl1}

json.dump(results, open(f"{FILES}/earnings_guard_event_study_results.json", "w"), indent=1)
pd.DataFrame(event_rows).to_csv(f"{FILES}/earnings_guard_events.csv", index=False)
print(json.dumps({"n_events": len(events), "verdict": verdict,
                  "informed_k+1": inf1, "blind_k-1": bl1}, indent=1), flush=True)
print("DONE", flush=True)
