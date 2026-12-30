#!/usr/bin/env python3
"""Uniform current-formula grade history for dashboard/desk chart chips.

Reads the uniform backfill CSV (57 names x 54 resets, current frozen
formula recomputed point-in-time) and writes grade_actions_uniform.json
in the grade_actions_daily.json shape both surfaces already parse.
Frozen historical letters stay in grade_actions_daily.json untouched;
this file is the labelled backfill series. Tone hindsight + universe
survivorship contamination: see desk/uniform-grade-history.md.
"""
import csv, json, collections, pathlib, hashlib
SRC = pathlib.Path.home()/"workspace/proactivity/uniform-grade-backfill-2026-12-29/uniform-grade-backfill-resets.csv"
GOALS = pathlib.Path.home()/"workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/grade_actions_uniform.json"
REPO = pathlib.Path(__file__).resolve().parent.parent/"desk/uniform-grade-history.json"
actions = collections.defaultdict(list)
for r in csv.DictReader(open(SRC)):
    close = r["reset_close_adj"]
    actions[r["ticker"]].append({
        "date": r["reset_date"], "grade": r["grade_uniform_with_tone"],
        "conviction": float(r["conviction_with_tone"] or 0),
        "action": "Wait", "action_occupancy": "Wait",
        "close_adj": float(close) if close else None,
        "grade_frozen_historical": r["grade_frozen_historical"] or None,
    })
for v in actions.values(): v.sort(key=lambda x: x["date"])
doc = {"generated_at": "2026-12-29", "basis": "uniform current-formula backfill",
       "frozen_basis": "grade_actions_daily.json (record, not displayed as history chips)",
       "cadence": "54 resets, 2022-10-03..2026-12-23",
       "source_csv_sha256": hashlib.sha256(SRC.read_bytes()).hexdigest(),
       "actions": dict(sorted(actions.items()))}
for p in (GOALS, REPO):
    p.write_text(json.dumps(doc))
    print(p, len(actions), sum(len(v) for v in actions.values()))
