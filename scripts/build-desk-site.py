#!/usr/bin/env python3
"""Build static DeepMatter desk from the SAME source files as the stock
dashboard artifact. PARITY RULE (Ani, Dec 12 2026): everything in the stock
system must 100% match DeepMatter desk incl dashboard — one source of truth.
Sources: grades.json, zones_trendlines.json, current-holdings.json,
earnings_verified.json. Holdings included ONLY because desk is Cloudflare
Access Ani-only (verified 302). site/ gitignored — holdings never in repo.
Verify with scripts/parity-check.py before deploy; mismatch blocks publish."""
import json, os, html, datetime
GOAL = os.path.expanduser("~/workspace/goals/daily-end-of-day-stock-analysis/files")
HOLD = os.path.expanduser("~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/current-holdings.json")
OUT = os.path.expanduser("~/workspace/stock-system/site")
os.makedirs(OUT, exist_ok=True)
g = json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
z = json.load(open(f"{GOAL}/zones_trendlines.json"))
h = json.load(open(HOLD))
rows = []
for d in sorted(g["daily_grades"], key=lambda x: -x.get("conviction", 0)):
    t = z["tickers"].get(d["ticker"], {})
    rows.append({
        "ticker": d["ticker"], "grade": d["grade"], "prior_grade": d.get("prior_grade"),
        "conviction": d.get("conviction"), "action": d.get("action"),
        "stances": d.get("stances"), "veto_cap": d.get("veto_cap"),
        "reasons": d.get("reasons"), "close": t.get("last_close"),
        "close_as_of": t.get("as_of"), "atr14": t.get("atr14"),
        "support_zones": t.get("support_zones") or [],
        "resistance_zones": t.get("resistance_zones") or [],
        "pivots_day": t.get("pivots_day"), "targets": t.get("targets")})
today = datetime.date.today().isoformat(); cats = []
ev = json.load(open(f"{GOAL}/data/earnings_verified.json"))
for tick, lst in ev.items():
    if tick.startswith("_"): continue
    for e in lst:
        if e.get("date", "") >= today:
            cats.append({"ticker": tick, "date": e["date"], "timing": e.get("timing")})
cats.sort(key=lambda c: (c["date"], c["ticker"]))
holdings = []
for tick, p in (h.get("position_details") or {}).items():
    if tick.startswith("_") or p.get("kind") == "none": continue
    close = z["tickers"].get(tick, {}).get("last_close")
    if p.get("kind") == "shares":
        holdings.append({"ticker": tick, "kind": "shares", "shares": p["shares"],
                         "accounts": p.get("accounts"), "close": close,
                         "value": round(p["shares"] * close, 2) if close else None})
    else:
        holdings.append({"ticker": tick, "kind": p.get("kind"), "contracts": p.get("contracts"),
                         "strike": p.get("strike"), "expiry": p.get("expiry"), "close": close})
held = {x["ticker"] for x in holdings}
decisions = [r for r in rows if r["ticker"] in held or (r["action"] not in (None, "Wait"))]
changes = [r for r in rows if r["prior_grade"] and r["prior_grade"] != r["grade"]]
snap = {"generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "grades_as_of": g.get("latest_close"), "grades_generated_at": g.get("generated_at"),
        "zones_generated_at": z.get("generated_at"), "holdings_updated_at": h.get("updated_at"),
        "guard": g.get("guard_state"), "tone_stale": g.get("tone_stale"),
        "rows": rows, "decisions": [r["ticker"] for r in decisions],
        "grade_changes": [{"ticker": r["ticker"], "from": r["prior_grade"], "to": r["grade"]} for r in changes],
        "catalysts": cats, "holdings": holdings,
        "sources": ["h3-paper-trading/grades.json", "zones_trendlines.json",
                    "current-holdings.json", "data/earnings_verified.json"]}
json.dump(snap, open(f"{OUT}/snapshot.json", "w"), indent=1)
E = lambda c: html.escape(str(c if c is not None else ""))
def zone(zs): return "; ".join(f"{x['lo']}-{x['hi']} ({x.get('touches','')}t)" for x in zs[:3])
def tr(cells): return "<tr>" + "".join(f"<td>{E(c)}</td>" for c in cells) + "</tr>"
def live_cells(t):
    # LIVE layer (Ani Dec 12 2026): filled by JS polling /api/live (desk-live
    # worker) every 30s market hours. Grades/zones stay close-snapshot.
    return (f'<td data-live="{E(t)}">—</td><td data-livepct="{E(t)}">—</td>'
            f'<td data-livedist="{E(t)}">—</td>')
def tr_live(cells, t, tail=()):
    return "<tr>" + "".join(f"<td>{E(c)}</td>" for c in cells) + live_cells(t) + \
        "".join(f"<td>{E(c)}</td>" for c in tail) + "</tr>"
dts = "".join(tr_live([r["ticker"], r["grade"], r["action"], r["close"]], r["ticker"],
                      [zone(r["support_zones"]), zone(r["resistance_zones"])]) for r in decisions)
hts = "".join(
    "<tr>" + "".join(f"<td>{E(c)}</td>" for c in
        [x["ticker"], x.get("shares", f"{x.get('contracts','')}x {x.get('kind','')} {x.get('strike','')} {x.get('expiry','')}"), x.get("close"), x.get("value", "")])
    + f'<td data-live="{E(x["ticker"])}">—</td><td data-livepct="{E(x["ticker"])}">—</td>'
    + (f'<td data-liveval="{E(x["ticker"])}" data-shares="{E(x["shares"])}">—</td>'
       if x.get("kind") == "shares" else "<td>—</td>") + "</tr>"
    for x in holdings)
gts = "".join(tr([c["ticker"], c["from"], c["to"]]) for c in snap["grade_changes"]) or tr(["none today", "", ""])
cts = "".join(tr([c["ticker"], c["date"], c["timing"]]) for c in cats)
bts = "".join(tr_live([r["ticker"], r["grade"], r["conviction"], r["action"], r["close"]], r["ticker"],
                      [zone(r["support_zones"]), zone(r["resistance_zones"]),
                       " · ".join(f"{k}: {v}" for k, v in (r["reasons"] or {}).items())]) for r in rows)
live_tickers = sorted({r["ticker"] for r in rows} | {x["ticker"] for x in holdings})
live_meta = {r["ticker"]: {"atr14": r["atr14"],
             "support": [[z["lo"], z["hi"]] for z in r["support_zones"]],
             "resistance": [[z["lo"], z["hi"]] for z in r["resistance_zones"]]}
             for r in rows}
guard = snap["guard"] or {}
page = f"""<!doctype html><meta charset=utf-8><title>DeepMatter Desk</title>
<meta name=viewport content="width=device-width,initial-scale=1">
<style>body{{font-family:system-ui;background:#0b0e14;color:#e6e6e6;margin:1.5rem}}table{{border-collapse:collapse;width:100%;margin-bottom:2rem;font-size:.9rem}}td,th{{padding:.35rem .55rem;border-bottom:1px solid #333;text-align:left;vertical-align:top}}.chip{{font-weight:700}}</style>
<h1>DeepMatter Desk</h1>
<p id=live-banner>LIVE prices loading… (grades/zones/decisions = close snapshot {E(snap['grades_as_of'])})</p>
<p>Grades as of close {E(snap['grades_as_of'])} · grades generated {E(snap['grades_generated_at'])} · zones {E(snap['zones_generated_at'])} · holdings updated {E(snap['holdings_updated_at'])} · snapshot {E(snap['generated_at'])}</p>
<p>Guard: {E(guard.get('note') or '; '.join(guard.get('reasons') or []))}</p>
<h2>1 · Action today</h2><table><tr><th>Ticker<th>Grade<th>Decision<th>Close<th>LIVE<th>LIVE %<th>Dist S/R<th>Support<th>Resistance</tr>{dts}</table>
<h2>2 · Holdings (close {E(snap['grades_as_of'])})</h2><table><tr><th>Ticker<th>Shares/Contracts<th>Close<th>Value<th>LIVE<th>LIVE %<th>LIVE value</tr>{hts}</table>
<h2>3 · Grade changes</h2><table><tr><th>Ticker<th>From<th>To</tr>{gts}</table>
<h2>4 · Catalysts (company-verified earnings)</h2><table><tr><th>Ticker<th>Date<th>Timing</tr>{cts}</table>
<h2>5 · Board — grades / decisions / zones / analyst reasons</h2>
<table><tr><th>Ticker<th>Grade<th>Conviction<th>Action<th>Close<th>LIVE<th>LIVE %<th>Dist S/R<th>Support<th>Resistance<th>Reasons</tr>{bts}</table>
<p>LIVE layer: prices/%/distances poll desk-live worker (/api/live, Yahoo, 15s cache) every 30s market hours; grades/zones/decisions/holdings from close snapshot above, same source files as dashboard, parity-checked before publish. Dist S/R = % from LIVE price down to nearest support top / up to nearest resistance bottom.</p>
<script>
const TICKERS={json.dumps(live_tickers)}, META={json.dumps(live_meta)};
const POLL_MS=30000;
function marketHours(){{
  const p=new Intl.DateTimeFormat('en-US',{{timeZone:'America/New_York',weekday:'short',hour:'numeric',minute:'numeric',hour12:false}}).formatToParts(new Date());
  const g=k=>p.find(x=>x.type===k).value, mins=(+g('hour')%24)*60+(+g('minute'));
  return !['Sat','Sun'].includes(g('weekday')) && mins>=540 && mins<990; // Mon-Fri 09:00-16:30 ET
}}
function dist(t,price){{
  const m=META[t]; if(!m) return '—';
  const sup=m.support.map(z=>z[1]).filter(hi=>hi<price).sort((a,b)=>b-a)[0];
  const res=m.resistance.map(z=>z[0]).filter(lo=>lo>price).sort((a,b)=>a-b)[0];
  const f=(lvl,sign)=>lvl==null?'—':sign+Math.abs((lvl/price-1)*100).toFixed(1)+'%';
  return 'S '+f(sup,'-')+' · R '+f(res,'+');
}}
async function poll(){{
  const banner=document.getElementById('live-banner');
  try{{
    const r=await fetch('/api/live?tickers='+TICKERS.join(','));
    if(!r.ok) throw new Error(r.status);
    const d=await r.json();
    for(const [t,q] of Object.entries(d.quotes)){{
      if(!q) continue;
      document.querySelectorAll(`[data-live="${{t}}"]`).forEach(el=>el.textContent=q.price.toFixed(2));
      document.querySelectorAll(`[data-livepct="${{t}}"]`).forEach(el=>{{
        el.textContent=(q.pct>=0?'+':'')+q.pct.toFixed(2)+'%';
        el.style.color=q.pct>=0?'#3fb950':'#f85149';}});
      document.querySelectorAll(`[data-livedist="${{t}}"]`).forEach(el=>el.textContent=dist(t,q.price));
      document.querySelectorAll(`[data-liveval="${{t}}"]`).forEach(el=>
        el.textContent=Math.round(+el.dataset.shares*q.price).toLocaleString());
    }}
    const et=new Date(d.generated_at).toLocaleTimeString('en-US',{{timeZone:'America/New_York'}});
    banner.textContent=(marketHours()?'LIVE':'LIVE (market closed, last quotes)')+
      ' updated '+et+' ET · Yahoo via desk-live · grades/zones/decisions = close snapshot {E(snap['grades_as_of'])}'+
      (d.failed?' · '+d.failed+' quote(s) failed':'');
  }}catch(e){{ banner.textContent='LIVE unavailable ('+e.message+') — showing close snapshot {E(snap['grades_as_of'])}'; }}
}}
poll(); setInterval(()=>{{ if(marketHours()) poll(); }}, POLL_MS);
</script>"""
open(f"{OUT}/index.html", "w").write(page)
print(f"built {OUT} rows={len(rows)} holdings={len(holdings)} catalysts={len(cats)} decisions={len(decisions)} changes={len(changes)}")
