#!/usr/bin/env python3
"""Build static desk site: grades + zones snapshot. NO holdings data."""
import json, os, html, datetime
GOAL = os.path.expanduser("~/workspace/goals/daily-end-of-day-stock-analysis/files")
OUT = os.path.expanduser("~/workspace/stock-system/site")
os.makedirs(OUT, exist_ok=True)
g = json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
z = json.load(open(f"{GOAL}/zones_trendlines.json"))
rows = []
for d in sorted(g["daily_grades"], key=lambda x: -x.get("conviction", 0)):
    t = z["tickers"].get(d["ticker"], {})
    sup = t.get("support_zones", [{}])[0]; res = t.get("resistance_zones", [{}])[0]
    rows.append({"ticker": d["ticker"], "grade": d["grade"], "conviction": d.get("conviction"),
                 "action": d.get("action"), "close": t.get("last_close"),
                 "support": [sup.get("lo"), sup.get("hi")], "resistance": [res.get("lo"), res.get("hi")]})
snap = {"generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "grades_as_of": g.get("latest_close"), "guard": g.get("guard_state", {}).get("note"),
        "rows": rows}
json.dump(snap, open(f"{OUT}/snapshot.json", "w"), indent=1)
trs = "".join(f"<tr><td>{html.escape(r['ticker'])}</td><td>{r['grade']}</td><td>{r['conviction']}</td>"
              f"<td>{html.escape(str(r['action']))}</td><td>{r['close'] or ''}</td>"
              f"<td>{r['support'][0] or ''}–{r['support'][1] or ''}</td>"
              f"<td>{r['resistance'][0] or ''}–{r['resistance'][1] or ''}</td></tr>" for r in rows)
page = f"""<!doctype html><meta charset=utf-8><title>DeepMatter Desk</title>
<meta name=viewport content="width=device-width,initial-scale=1">
<style>body{{font-family:system-ui;background:#0b0e14;color:#e6e6e6;margin:2rem}}table{{border-collapse:collapse;width:100%}}td,th{{padding:.4rem .6rem;border-bottom:1px solid #333;text-align:left}}</style>
<h1>DeepMatter Desk</h1><p>Grades as of {snap['grades_as_of']} · snapshot {snap['generated_at']}</p>
<p>{html.escape(str(snap['guard'] or ''))}</p>
<table><tr><th>Ticker<th>Grade<th>Conviction<th>Action<th>Close<th>Support<th>Resistance</tr>{trs}</table>
<p>Static snapshot deploy. Live dashboard + holdings behind Access: phase 2.</p>"""
open(f"{OUT}/index.html", "w").write(page)
print(f"built {OUT} rows={len(rows)}")
