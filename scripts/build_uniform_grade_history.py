#!/usr/bin/env python3
"""Uniform DAILY grade history for dashboard/desk chart markers.
Ani Dec 31, 2026: daily backfill every stock; chart marks ONLY at
grade-change dates, new grade letter only (no strip/blocks).
Reads daily backfill CSV.gz (57 x 1065 days, 2022-10-03..2026-12-30,
current frozen formula point-in-time, independently recomputed
0 mismatches) and writes transitions-only entries (first day + each
change) in grade_actions_uniform.json shape both surfaces parse.
Frozen letters untouched. Tone hindsight/survivorship: desk doc.
"""
import csv, gzip, json, collections, pathlib, hashlib
SRC = pathlib.Path.home()/"workspace/proactivity/uniform-daily-grade-backfill-2026-12-31/uniform-daily-grade-backfill.csv.gz"
GOALS = pathlib.Path.home()/"workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/grade_actions_uniform.json"
REPO = pathlib.Path(__file__).resolve().parent.parent/"desk/uniform-grade-history.json"
actions = collections.defaultdict(list); prev={}
with gzip.open(SRC,"rt") as f:
    for r in csv.DictReader(f):
        t,g=r["ticker"],r["grade_uniform_with_tone"]
        if prev.get(t)==g: continue
        prev[t]=g
        close=r.get("close_adj") or r.get("reset_close_adj") or ""
        actions[t].append({"date":r.get("date") or r["reset_date"],"grade":g,
          "conviction":float(r["conviction_with_tone"] or 0),
          "action":"Wait","action_occupancy":"Wait",
          "close_adj":float(close) if close else None,
          "grade_frozen_historical":None})
for v in actions.values(): v.sort(key=lambda x:x["date"])
doc={"generated_at":"2026-12-31","basis":"uniform daily current-formula backfill",
 "frozen_basis":"grade_actions_daily.json (record, not displayed)",
 "cadence":"daily 2022-10-03..2026-12-30, 57 tickers x 1065 days; entries are first day + grade changes only",
 "source_csv_sha256":hashlib.sha256(SRC.read_bytes()).hexdigest(),
 "actions":dict(sorted(actions.items()))}
for p in (GOALS,REPO):
    p.write_text(json.dumps(doc)); print(p,len(actions),sum(len(v) for v in actions.values()))
