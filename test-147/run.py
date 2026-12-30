#!/usr/bin/env python3
"""Test #147 intraday entry timing. Registration ../test-147-registration.md"""
import json, urllib.request, datetime, statistics, collections, csv, math, os
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
ET=ZoneInfo("America/New_York")
GOAL="/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST=0.0005
def fetch(t,i,r):
 u=f"https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval={i}&range={r}&includePrePost=false"
 req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
 res=json.load(urllib.request.urlopen(req,timeout=25))["chart"]["result"][0]
 q=res["indicators"]["quote"][0]; bars=[]
 for ts,o,h,l,c,v in zip(res["timestamp"],q["open"],q["high"],q["low"],q["close"],q["volume"]):
  if None in (o,h,l,c): continue
  bars.append(dict(dt=datetime.datetime.fromtimestamp(ts,ET),o=o,h=h,l=l,c=c,v=v or 0))
 return bars
g=json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
UNIVERSE=sorted({r["ticker"] for r in g["daily_grades"]})
def ema(vals,span):
 k=2/(span+1); e=None; out=[]
 for v in vals:
  e=v if e is None else v*k+e*(1-k); out.append(e)
 return out
def load(t):
 try:
  daily=fetch(t,"1d","1y"); intra=fetch(t,"5m","60d")
 except Exception as e:
  return t,[],[],str(e)
 dd={}
 for b in daily: dd[b["dt"].date()]=b
 dates=sorted(dd)
 days=collections.defaultdict(list)
 for b in intra: days[b["dt"].date()].append(b)
 return t,[(d,dd[d]) for d in dates],days,None
rows=[]
with ThreadPoolExecutor(8) as ex:
 for t,daily,days,err in ex.map(load,UNIVERSE):
  if err: print("ERR",t,err); continue
  dmap={d:b for d,b in daily}; dlist=[d for d,_ in daily]
  for d in sorted(days):
   bars=sorted(days[d],key=lambda x:x["dt"])
   if len(bars)<60 or d not in dmap: continue
   idx=dlist.index(d)
   if idx<1 or idx+5>=len(dlist): continue
   horizon=dmap[dlist[idx+5]]["c"]; pdl=dmap[dlist[idx-1]]["l"]
   # VWAP cumulative through finished bar
   cum_pv=cum_v=0; vwap=[]
   for b in bars:
    tp=(b["h"]+b["l"]+b["c"])/3; cum_pv+=tp*b["v"]; cum_v+=b["v"]
    vwap.append(cum_pv/cum_v if cum_v else b["c"])
   # 15m aggregates
   bars15=[]
   for i in range(0,len(bars)-2,3):
    chunk=bars[i:i+3]
    bars15.append(dict(end_idx=i+2,c=chunk[-1]["c"]))
   closes15=[b["c"] for b in bars15]
   e9=ema(closes15,9); e21=ema(closes15,21)
   def fill_price(trigger_idx):
    # fill next bar open, trigger must end by 15:50 (bar start <=15:45)
    if trigger_idx is None or trigger_idx+1>=len(bars): return None
    if bars[trigger_idx]["dt"].time()>datetime.time(15,45): return None
    return bars[trigger_idx+1]["o"]
   arms={}
   arms["open"]=bars[0]["o"]
   ti=next((i for i,b in enumerate(bars) if b["c"]<=vwap[i]),None)
   arms["vwap"]=fill_price(ti)
   ti=None
   for j in range(1,len(bars15)):
    if e9[j]>e21[j] and e9[j]>e9[j-1] and e21[j]>e21[j-1]:
     ti=bars15[j]["end_idx"]; break
   arms["ema"]=fill_price(ti)
   ti=next((i for i,b in enumerate(bars) if b["l"]<=pdl),None)
   arms["level"]=fill_price(ti)
   row=dict(date=str(d),ticker=t,open_px=round(bars[0]["o"],4),horizon_close=round(horizon,4),pdl=round(pdl,4))
   for arm,px in arms.items():
    row[arm+"_px"]=round(px,4) if px else ""
    row[arm+"_filled"]=1 if px else 0
    row[arm+"_ret_pp"]=round(((horizon/px-1)-COST)*100,4) if px else 0.0
   rows.append(row)
rows.sort(key=lambda r:(r["date"],r["ticker"]))
os.makedirs(os.path.dirname(os.path.abspath(__file__)),exist_ok=True)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"rows.csv"),"w",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
def clustered(arm):
 by=collections.defaultdict(list)
 for r in rows: by[r["date"]].append(r[arm+"_ret_pp"]-r["open_ret_pp"])
 means=[statistics.mean(v) for v in by.values()]
 m=statistics.mean(means); sd=statistics.stdev(means) if len(means)>1 else 0
 t=m/(sd/math.sqrt(len(means))) if sd else 0
 filled=[r for r in rows if r[arm+"_filled"]]
 improv=[(r["open_px"]/r[arm+"_px"]-1)*100 for r in filled]
 return dict(arm=arm,n_rows=len(rows),n_dates=len(by),fill_rate=round(len(filled)/len(rows)*100,1),
  diff_pp=round(m,3),t_clustered=round(t,2),
  entry_improvement_pp_filled=round(statistics.mean(improv),3) if improv else None,
  verdict="PASS" if m>0.20 and t>=2 else "FAIL/kill")
res=dict(test=147,rows=len(rows),dates=len({r["date"] for r in rows}),
 tickers=len({r["ticker"] for r in rows}),
 open_ret_pp=round(statistics.mean([r["open_ret_pp"] for r in rows]),3),
 arms=[clustered(a) for a in ("vwap","ema","level")])
json.dump(res,open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"results.json"),"w"),indent=1)
print(json.dumps(res,indent=1))
