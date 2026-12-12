#!/usr/bin/env python3
"""Build static desk site: grades/zones/decisions/catalysts + holdings summary.
Holdings included ONLY because desk.deep-matter.com is Cloudflare-Access gated
(Ani-only policy, verified 302 to Access login Dec 12 2026). Values use latest
close in zones file, labelled. Site dir gitignored — holdings never enter repo."""
import json, os, html, datetime
GOAL = os.path.expanduser("~/workspace/goals/daily-end-of-day-stock-analysis/files")
HOLD = os.path.expanduser("~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/current-holdings.json")
OUT = os.path.expanduser("~/workspace/stock-system/site")
os.makedirs(OUT, exist_ok=True)
g = json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
z = json.load(open(f"{GOAL}/zones_trendlines.json"))
rows = []
for d in sorted(g["daily_grades"], key=lambda x: -x.get("conviction", 0)):
    t = z["tickers"].get(d["ticker"], {})
    sup = (t.get("support_zones") or [{}])[0]; res = (t.get("resistance_zones") or [{}])[0]
    rows.append({"ticker": d["ticker"], "grade": d["grade"], "conviction": d.get("conviction"),
                 "action": d.get("action"), "close": t.get("last_close"),
                 "support": [sup.get("lo"), sup.get("hi")], "resistance": [res.get("lo"), res.get("hi")]})
today = datetime.date.today().isoformat(); cats = []
try:
    ev = json.load(open(f"{GOAL}/data/earnings_verified.json"))
    for tick, lst in ev.items():
        if tick.startswith("_"): continue
        for e in lst:
            if e.get("date", "") >= today:
                cats.append({"ticker": tick, "date": e["date"], "timing": e.get("timing")})
    cats.sort(key=lambda c: c["date"])
except Exception as ex:
    cats = [{"ticker": "error", "date": str(ex), "timing": ""}]
holdings = []; h = json.load(open(HOLD))
for tick, p in (h.get("position_details") or {}).items():
    if tick.startswith("_") or p.get("kind") == "none": continue
    close = z["tickers"].get(tick, {}).get("last_close")
    if p.get("kind") == "shares":
        holdings.append({"ticker": tick, "shares": p["shares"], "accounts": p.get("accounts"),
                         "close": close, "value": round(p["shares"] * close, 2) if close else None})
    else:
        holdings.append({"ticker": tick, "kind": p.get("kind"), "contracts": p.get("contracts"),
                         "strike": p.get("strike"), "expiry": p.get("expiry"), "close": close})
snap = {"generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "grades_as_of": g.get("latest_close"), "guard": g.get("guard_state", {}).get("note"),
        "rows": rows, "catalysts": cats, "holdings": holdings, "holdings_updated_at": h.get("updated_at")}
json.dump(snap, open(f"{OUT}/snapshot.json", "w"), indent=1)
def tr(cells): return "<tr>" + "".join(f"<td>{html.escape(str(c if c is not None else ''))}</td>" for c in cells) + "</tr>"
trs = "".join(tr([r["ticker"], r["grade"], r["conviction"], r["action"], r["close"],
                  f"{r['support'][0] or ''}-{r['support'][1] or ''}",
                  f"{r['resistance'][0] or ''}-{r['resistance'][1] or ''}"]) for r in rows)
hts = "".join(tr([x["ticker"], x.get("shares", f"{x.get('contracts','')}x {x.get('kind','')} {x.get('strike','')} {x.get('expiry','')}"),
                  x.get("close"), x.get("value", "")]) for x in holdings)
cts = "".join(tr([c.get("ticker"), c.get("date"), c.get("timing")]) for c in cats)
page = f"""<!doctype html><meta charset=utf-8><title>DeepMatter Desk</title>
<meta name=viewport content="width=device-width,initial-scale=1">
<style>body{{font-family:system-ui;background:#0b0e14;color:#e6e6e6;margin:2rem}}table{{border-collapse:collapse;width:100%;margin-bottom:2rem}}td,th{{padding:.4rem .6rem;border-bottom:1px solid #333;text-align:left}}</style>
<h1>DeepMatter Desk</h1><p>Grades as of {snap['grades_as_of']} - snapshot {snap['generated_at']}</p>
<p>{html.escape(str(snap['guard'] or ''))}</p>
<h2>Holdings (close {snap['grades_as_of']})</h2>
<table><tr><th>Ticker<th>Shares/Contracts<th>Close<th>Value</tr>{hts}</table>
<h2>Catalysts (company-verified earnings)</h2>
<table><tr><th>Ticker<th>Date<th>Timing</tr>{cts}</table>
<h2>Grades / Decisions / Zones</h2>
<table><tr><th>Ticker<th>Grade<th>Conviction<th>Action<th>Close<th>Support<th>Resistance</tr>{trs}</table>"""
open(f"{OUT}/index.html", "w").write(page)
print(f"built {OUT} rows={len(rows)} holdings={len(holdings)} catalysts={len(cats)}")
