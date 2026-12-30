#!/usr/bin/env python3
"""Test #150 conjunction entry. Registration ../test-150-registration.md
Anchored to #147 rows.csv stock-dates/open/pdl/horizon."""
import json, urllib.request, datetime, statistics, collections, csv, math, os, bisect
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
ET=ZoneInfo("America/New_York"); COST=0.0005
HERE=os.path.dirname(os.path.abspath(__file__))
BASE=list(csv.DictReader(open(os.path.join(HERE,"..","test-147","rows.csv"))))
WANT={(r["date"],r["ticker"]):r for r in BASE}
UNIVERSE=sorted({r["ticker"] for r in BASE})
# uniform grades
GRADES=collections.defaultdict(list)
for r in csv.DictReader(open("/home/hatch/workspace/proactivity/uniform-grade-backfill-2026-12-29/uniform-grade-backfill-resets.csv")):
    GRADES[r["ticker"]].append((r["reset_date"],r["grade_uniform_with_tone"]))
for t in GRADES: GRADES[t].sort()
def grade_before(t,date):
    g=GRADES.get(t,[]); i=bisect.bisect_left([x[0] for x in g],date)-1
    return g[i][1] if i>=0 else ""
def fetch(t):
    u=f"https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval=5m&range=60d&includePrePost=false"
    req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
    res=json.load(urllib.request.urlopen(req,timeout=25))["chart"]["result"][0]
    q=res["indicators"]["quote"][0]; days=collections.defaultdict(list)
    for ts,o,h,l,c,v in zip(res["timestamp"],q["open"],q["high"],q["low"],q["close"],q["volume"]):
        if None in (o,h,l,c): continue
        dt=datetime.datetime.fromtimestamp(ts,ET)
        days[str(dt.date())].append(dict(dt=dt,o=o,h=h,l=l,c=c,v=v or 0))
    return t,days
def ema(vals,span):
    k=2/(span+1); e=None; out=[]
    for v in vals:
        e=v if e is None else v*k+e*(1-k); out.append(e)
    return out
rows=[]; missing=0
with ThreadPoolExecutor(8) as ex:
    fetched=dict(ex.map(fetch,UNIVERSE))
for (date,t),base in sorted(WANT.items()):
    bars=sorted(fetched[t].get(date,[]),key=lambda x:x["dt"])
    if len(bars)<60: missing+=1; continue
    horizon=float(base["horizon_close"]); pdl=float(base["pdl"]); open_px=float(base["open_px"])
    cum_pv=cum_v=0; vwap=[]
    for b in bars:
        tp=(b["h"]+b["l"]+b["c"])/3; cum_pv+=tp*b["v"]; cum_v+=b["v"]
        vwap.append(cum_pv/cum_v if cum_v else b["c"])
    bars15=[]
    for i in range(0,len(bars)-2,3):
        bars15.append(dict(end_idx=i+2,c=bars[i+2]["c"]))
    e9=ema([b["c"] for b in bars15],9); e21=ema([b["c"] for b in bars15],21)
    def fill(ti):
        if ti is None or ti+1>=len(bars): return None
        if bars[ti]["dt"].time()>datetime.time(15,45): return None
        return bars[ti+1]["o"]
    touch=next((i for i,b in enumerate(bars) if b["l"]<=pdl),None)
    trend_ti=vwap_ti=None
    if touch is not None:
        for j in range(1,len(bars15)):
            if bars15[j]["end_idx"]>touch and e9[j]>e21[j] and e9[j]>e9[j-1] and e21[j]>e21[j-1]:
                trend_ti=bars15[j]["end_idx"]; break
        vwap_ti=next((i for i in range(touch+1,len(bars)) if bars[i]["c"]>vwap[i]),None)
    grade=grade_before(t,date); gate=grade in ("A","A+")
    all_ti=max(trend_ti,vwap_ti) if (trend_ti is not None and vwap_ti is not None) else None
    arms=dict(open=open_px, level=fill(touch), level_trend=fill(trend_ti),
              level_vwap=fill(vwap_ti), level_grade=fill(touch) if gate else None,
              level_all=fill(all_ti) if gate else None)
    row=dict(date=date,ticker=t,open_px=open_px,horizon_close=horizon,pdl=pdl,
             grade_uniform=grade,grade_gate=1 if gate else 0,
             touch_idx=touch if touch is not None else "",
             trend_idx=trend_ti if trend_ti is not None else "",
             vwap_reclaim_idx=vwap_ti if vwap_ti is not None else "")
    for arm,px in arms.items():
        row[arm+"_px"]=round(px,4) if px else ""
        row[arm+"_filled"]=1 if px else 0
        row[arm+"_ret_pp"]=round(((horizon/px-1)-COST)*100,4) if px else 0.0
    rows.append(row)
rows.sort(key=lambda r:(r["date"],r["ticker"]))
with open(os.path.join(HERE,"rows.csv"),"w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
dates=sorted({r["date"] for r in rows}); half=set(dates[:len(dates)//2])
def stats(arm,vs="level",subset=None):
    rs=[r for r in rows if subset is None or subset(r)]
    by=collections.defaultdict(list)
    for r in rs: by[r["date"]].append(r[arm+"_ret_pp"]-r[vs+"_ret_pp"])
    means=[statistics.mean(v) for v in by.values()]
    m=statistics.mean(means); sd=statistics.stdev(means) if len(means)>1 else 0
    t=m/(sd/math.sqrt(len(means))) if sd else 0
    def hm(ds):
        v=[statistics.mean(by[d]) for d in ds if d in by]
        return round(statistics.mean(v),3) if v else None
    filled=[r for r in rs if r[arm+"_filled"]]
    improv=[(r["open_px"]/r[arm+"_px"]-1)*100 for r in filled]
    both=[r for r in rs if r[arm+"_filled"] and r[vs+"_filled"]]
    return dict(arm=arm,n_rows=len(rs),n_dates=len(by),
        fill_rate=round(len(filled)/len(rs)*100,1) if rs else 0,
        diff_vs_level_pp=round(m,3),t_clustered=round(t,2),
        half1_pp=hm([d for d in dates if d in half]),half2_pp=hm([d for d in dates if d not in half]),
        entry_improvement_pp_filled=round(statistics.mean(improv),3) if improv else None,
        filled_only_diff_vs_level_pp=round(statistics.mean([r[arm+"_ret_pp"]-r[vs+"_ret_pp"] for r in both]),3) if both else None,
        n_both_filled=len(both))
arms=[]
for a in ("level_trend","level_vwap","level_grade","level_all"):
    s=stats(a); s["diff_vs_open_pp"]=stats(a,vs="open")["diff_vs_level_pp"]
    s["verdict"]="BEATS LEVEL" if (s["diff_vs_level_pp"]>0.20 and s["t_clustered"]>=2
        and (s["half1_pp"] or 0)>0 and (s["half2_pp"] or 0)>0) else "FAIL/kill"
    arms.append(s)
res=dict(test=150,rows=len(rows),missing_vs_147=missing,dates=len(dates),
    tickers=len({r["ticker"] for r in rows}),
    open_ret_pp=round(statistics.mean([r["open_ret_pp"] for r in rows]),3),
    level=stats("level",vs="open"),arms=arms,
    grade_subset=dict(n=sum(r["grade_gate"] for r in rows),
        level_grade_vs_level=stats("level_grade",subset=lambda r:r["grade_gate"]),
        level_all_vs_level=stats("level_all",subset=lambda r:r["grade_gate"])))
json.dump(res,open(os.path.join(HERE,"results.json"),"w"),indent=1)
print(json.dumps(res,indent=1))
