#!/usr/bin/env python3
"""
Test #41 coverage diagnostic (2026-11-09 re-run): quantify every stage of
the tone pipeline per ticker and per year —
  stage 1: releases harvested (tone_layer/<T>_releases.json, with text)
  stage 2: releases scored    (tone_layer/<T>.json records; accession +
           reaction_date must match stage 1 exactly)
  stage 3: tone present in the session panel (vendored tone_features
           has_tone over the grading panels) and the sentiment analyst's
           score finite (rank_blend needs >= 2 known names per session).
Analysis only — reads the same inputs as sentiment-implementation-2026-11-09.py
and changes nothing.
"""
import json, sys, datetime
import numpy as np

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, FILES + "/repo_port")
sys.path.insert(0, FILES)

src = open(f"{FILES}/grading-system-test-2026-11-08.py").read()
prefix = src.split("simulation: 20-session resets")[0]
ns = {"__name__": "grading_panels"}
exec(compile(prefix, "grading-system-test-2026-11-08.py [panel prefix]", "exec"), ns)
cal = ns["cal"]; T = ns["T"]; N = ns["N"]; UNIVERSE = ns["UNIVERSE"]
start_idx = int(cal.get_loc("2022-10-03"))
years = [str(cal[i].date())[:4] for i in range(T)]

from backend.market import language
from backend.market.panel import Panel as PanelShim

stage = {}
mismatch = []
for t in UNIVERSE:
    import os
    rp = f"{FILES}/tone_layer/{t}_releases.json"
    harvested = []
    if os.path.exists(rp):
        doc = json.load(open(rp))
        harvested = [r for r in doc["releases"] if r.get("text")]
    sp = f"{FILES}/tone_layer/{t}.json"
    scored = []
    if os.path.exists(sp):
        scored = json.load(open(sp))["records"]
    hmap = {r["accession"]: r["reaction_date"] for r in harvested}
    smap = {r["accession"]: r["reaction_date"] for r in scored}
    if hmap != smap:
        mismatch.append(t)
    by_year = {}
    for r in harvested:
        by_year.setdefault(r["reaction_date"][:4], [0, 0])[0] += 1
    for r in scored:
        by_year.setdefault(r["reaction_date"][:4], [0, 0])[1] += 1
    stage[t] = {"events_harvested_with_text": len(harvested), "scored": len(scored),
                "by_year_withtext_scored": {y: v for y, v in sorted(by_year.items())}}

records_by_ticker = {}
for t in UNIVERSE:
    recs = []
    try:
        raw = json.load(open(f"{FILES}/tone_layer/{t}.json"))["records"]
    except FileNotFoundError:
        raw = []
    for r in raw:
        recs.append(language.ToneRecord(
            accession=r["accession"], reaction_date=datetime.date.fromisoformat(r["reaction_date"]),
            guidance=float(r["guidance"]), demand=float(r["demand"]), pricing=float(r["pricing"]),
            capex=float(r["capex"]), supply_constrained=float(r["supply_constrained"]),
            summary=r.get("summary", ""), model="Muse", prompt_version="release_tone/3",
            truncated=bool(r.get("truncated", False)),
            quarter_end=(datetime.date.fromisoformat(r["quarter_end"]) if r.get("quarter_end") else None),
            revenue_usd_m=r.get("revenue_usd_m"), eps_usd=r.get("eps_usd"),
            net_income_usd_m=r.get("net_income_usd_m"), gross_margin_pct=r.get("gross_margin_pct")))
    records_by_ticker[t] = tuple(sorted(recs, key=lambda r: r.reaction_date))

panel = PanelShim(dates=np.asarray(cal.values), tickers=list(UNIVERSE))
TONE = language.tone_features(panel, records_by_ticker)
FN = language.FEATURE_NAMES
has_tone = TONE[:, :, FN.index("has_tone")] > 0

legs = [np.where(has_tone, TONE[:, :, FN.index(n)].astype(float), np.nan)
        for n in ("tone_guidance", "tone_demand", "tone_guidance_change", "tone_pricing")]
from backend.market import baselines as mb
SENT = mb.rank_blend(*legs)
finite = np.isfinite(SENT)

panel_stage = {}
for j, t in enumerate(UNIVERSE):
    panel_stage[t] = {
        "has_tone_share_window": round(float(has_tone[start_idx:, j].mean()), 4),
        "score_finite_share_window": round(float(finite[start_idx:, j].mean()), 4)}
by_year_panel = {}
for y in sorted(set(years[start_idx:])):
    rows = [i for i in range(start_idx, T) if years[i] == y]
    by_year_panel[y] = {
        "sessions": len(rows),
        "has_tone_share": round(float(has_tone[rows].mean()), 4),
        "mean_names_with_tone": round(float(has_tone[rows].sum(axis=1).mean()), 2),
        "mean_names_finite_score": round(float(finite[rows].sum(axis=1).mean()), 2),
        "sessions_ge10_finite": int(sum(1 for i in rows if finite[i].sum() >= 10))}

ji = UNIVERSE.index("IREN")
ai = int(cal.get_loc("2026-01-09"))
iren_anchor = {"date": "2026-01-09", "has_tone": bool(has_tone[ai, ji]),
               "score": (None if not finite[ai, ji] else round(float(SENT[ai, ji]), 4)),
               "names_finite_that_session": int(finite[ai].sum())}

out = {"stage_files": stage, "accession_reactiondate_mismatches": mismatch,
       "panel_stage": panel_stage, "panel_by_year": by_year_panel,
       "iren_anchor_session": iren_anchor,
       "totals": {"with_text": sum(v["events_harvested_with_text"] for v in stage.values()),
                  "scored": sum(v["scored"] for v in stage.values()),
                  "has_tone_share_window": round(float(has_tone[start_idx:].mean()), 4)}}
with open(f"{FILES}/tone_coverage_diagnostic.json", "w") as f:
    json.dump(out, f, indent=1)
print(json.dumps({"totals": out["totals"], "mismatches": mismatch,
                  "panel_by_year": by_year_panel, "iren_anchor_session": iren_anchor}, indent=1))
print("per-ticker has_tone share (window):",
      {t: panel_stage[t]["has_tone_share_window"] for t in UNIVERSE})
