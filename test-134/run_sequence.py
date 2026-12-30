#!/usr/bin/env python3
"""Test #134 trim+rebuy-on-compression. Pre-registered addendum."""
import json,urllib.request,datetime,statistics,collections,os
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")  # DST-correct; fixed UTC-5 dropped pre-Nov sessions (Claude Dec 29)
GOAL="/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
BASKETS={"builders":"IREN CRWV NBIS APLD CIFR WULF CORZ".split(),
 "memory":"MU SNDK WDC STX DRAM".split(),
 "chips":"NVDA AMD AVGO ARM TSM ASML LRCX AMAT KLAC".split(),
 "hyperscalers":"MSFT AAPL GOOGL META AMZN".split()}
PEERS={}
for ms in BASKETS.values():
 for m in ms: PEERS[m]=[x for x in ms if x!=m]
def fetch(t,i,r):
 u=f"https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval={i}&range={r}&includePrePost=false"
 req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
 res=json.load(urllib.request.urlopen(req,timeout=25))["chart"]["result"][0]
 q=res["indicators"]["quote"][0]; bars=[]
 for ts,o,h,l,c,v in zip(res["timestamp"],q["open"],q["high"],q["low"],q["close"],q["volume"]):
  if None in (o,h,l,c) or not v: continue
  bars.append(dict(dt=datetime.datetime.fromtimestamp(ts,ET),o=o,h=h,l=l,c=c,v=v))
 return bars
g=json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
GRADES={r["ticker"]:r["grade"] for r in g["daily_grades"]}
ed=json.load(open(f"{GOAL}/data/earnings_dates.json"))
UNIVERSE=sorted(set(GRADES)|set(ed)|{"QQQ"})
def load(t):
 intra,daily=fetch(t,"5m","60d"),fetch(t,"1d","1y")
 days=collections.defaultdict(list)
 for b in intra:
  if datetime.time(9,30)<=b["dt"].time()<datetime.time(16,0): days[b["dt"].date()].append(b)
 days={d:bs for d,bs in days.items() if bs and bs[-1]["dt"].time()>=datetime.time(15,55)}
 for bs in days.values():
  cum=vol=0
  for b in bs:
   cum+=(b["h"]+b["l"]+b["c"])/3*b["v"]; vol+=b["v"]
   b["vwap"]=cum/vol; b["ext"]=b["c"]/b["vwap"]-1
 dclose={b["dt"].date():b for b in daily}; ddates=sorted(dclose); ema={}
 for span in (9,21):
  e=None;k=2/(span+1)
  for d in ddates:
   c=dclose[d]["c"]; e=c if e is None else c*k+e*(1-k); ema.setdefault(d,{})[span]=e
 return t,dict(days=days,dclose=dclose,ddates=ddates,ema=ema)
data={};failures=[]
with ThreadPoolExecutor(max_workers=8) as ex:
 for fut in [ex.submit(load,t) for t in UNIVERSE]:
  try:
   t,d=fut.result();data[t]=d
  except Exception as e: failures.append(str(e))
print("loaded",len(data),"fail",len(failures),flush=True)
def prior(t,day): return [d for d in data[t]["ddates"] if d<day]
def basket_ret(t,day,mins):
 vals=[]
 for p in PEERS.get(t,["QQQ"]):
  pr=prior(p,day); cand=[b for b in data.get(p,{}).get("days",{}).get(day,[]) if b["dt"].hour*60+b["dt"].minute<=mins]
  if pr and cand: vals.append(cand[-1]["c"]/data[p]["dclose"][pr[-1]]["c"]-1)
 return statistics.mean(vals) if vals else None
def agg(evs):
 if not evs: return dict(n=0)
 def mean(k):
  xs=[e[k] for e in evs if e[k] is not None]
  return round(statistics.mean(xs)*100,3) if xs else None
 def rate(k): return round(sum(1 for e in evs if e[k])/len(evs)*100,1)
 out=dict(n=len(evs),rebuy_rate=rate("rebuy_fired"),missed_run_rate=rate("missed_run"))
 for hz in ("1","5"):
  out[f"holdall{hz}"]=mean(f"hold{hz}")
  out[f"trimcash_minus_hold{hz}"]=mean(f"tc_minus_hold{hz}")
  out[f"rebuy_minus_trimcash{hz}"]=mean(f"rb_minus_tc{hz}")
  out[f"rebuy_minus_hold{hz}"]=mean(f"rb_minus_hold{hz}")
  out[f"rebuy_closefallback_minus_hold{hz}"]=mean(f"rbc_minus_hold{hz}")
 return out
events=collections.defaultdict(list)
for t in sorted(data):
 if t=="QQQ": continue
 for day,bs in sorted(data[t]["days"].items()):
  pr=prior(t,day)
  if len(pr)<25: continue
  pc=data[t]["dclose"][pr[-1]]["c"]
  hi20=max(data[t]["dclose"][d]["c"] for d in pr[-20:])
  trs=[]
  for i in range(max(1,len(pr)-14),len(pr)):
   b=data[t]["dclose"][pr[i]];p=data[t]["dclose"][pr[i-1]]["c"]
   trs.append(max(b["h"]-b["l"],abs(b["h"]-p),abs(b["l"]-p)))
  atr_pct=statistics.mean(trs)/pc; atr_abs=atr_pct*pc
  e9=data[t]["ema"][pr[-1]][9];e21=data[t]["ema"][pr[-1]][21]
  trend="UP" if pc>e21 and pc>e9 else ("DOWN" if pc<e21 else "MIXED")
  fut=[d for d in data[t]["ddates"] if d>day]
  if len(fut)<5: continue
  trig={}
  i=next((i for i,b in enumerate(bs) if b["ext"]>=0.03 and b["c"]>=0.98*hi20),None)
  if i is not None: trig["A_raw3"]=i
  i=next((i for i,b in enumerate(bs) if b["ext"]/atr_pct>=0.5 and b["c"]>=0.98*hi20),None)
  if i is not None: trig["A_atr0.5"]=i
  for scen,i in trig.items():
   bar=bs[i];p0=bar["c"];ext0=bar["ext"]
   mins=bar["dt"].hour*60+bar["dt"].minute
   br=basket_ret(t,day,mins)
   basket="BASKET_UP" if br is not None and br>0 else "BASKET_DOWN"
   variants={
    "half_ext":lambda b:b["ext"]<=0.5*ext0,
    "ext_le_0.5pct":lambda b:b["ext"]<=0.005,
    "ext_atr_le_0.25":lambda b:b["ext"]/atr_pct<=0.25}
   for vname,pred in variants.items():
    rb=None
    for b in bs[i+1:]:
     if pred(b) and b["c"]>=p0-0.25*atr_abs:
      rb=b["c"];break
    ev=dict(ticker=t,day=str(day),trend=trend,basket=basket,
      bucket="<0.5" if ext0/atr_pct<0.5 else "0.5-1",
      rebuy_fired=rb is not None,
      missed_run=(bs[-1]["c"]>p0 and rb is None))
    for hz,k in (("1",1),("5",5)):
     close=data[t]["dclose"][fut[k-1]]["c"]
     hold=0.125*(close/p0-1)
     tc=-0.0005*0.125  # sleeve cash, relative to trigger value
     # policies as sleeve P&L fraction of position value
     if rb is not None:
      rbp=0.125*((rb/p0-1)*0 + (close/rb-1)*(rb/p0)) -0.001*0.125
      # trim at p0 (cash=p0), rebuy rb: shares=p0/rb per unit; value=close*p0/rb
      rbp=0.125*(close/rb-1)-0.001*0.125
     else:
      rbp=tc
     # close fallback: rebuy at session close if no compression
     rbc_price=rb if rb is not None else bs[-1]["c"]
     rbcp=0.125*(close/rbc_price-1)-0.001*0.125
     ev[f"hold{hz}"]=hold
     ev[f"tc_minus_hold{hz}"]=tc-hold
     ev[f"rb_minus_tc{hz}"]=rbp-tc
     ev[f"rb_minus_hold{hz}"]=rbp-hold
     ev[f"rbc_minus_hold{hz}"]=rbcp-hold
    events[f"{scen}|{vname}"].append(ev)
results=dict(test="134-sequence",generated=str(datetime.datetime.now(ET)),
 universe_loaded=len(data),failures=len(failures),scenarios={})
for scen,evs in sorted(events.items()):
 entry=dict(all=agg(evs))
 for dim in ("trend","basket","bucket"):
  groups=collections.defaultdict(list)
  for e in evs: groups[e[dim]].append(e)
  entry["by_"+dim]={k:agg(v) for k,v in sorted(groups.items())}
 groups=collections.defaultdict(list)
 for e in evs: groups[e["trend"]+"|"+e["basket"]].append(e)
 entry["by_trend_basket"]={k:agg(v) for k,v in sorted(groups.items()) if len(v)>=5}
 results["scenarios"][scen]=entry
 print(scen,json.dumps(entry["all"]))
 print(" trend",json.dumps(entry["by_trend"]));print(" basket",json.dumps(entry["by_basket"]))
out=os.path.join(os.path.dirname(__file__),"sequence-results.json")
json.dump(results,open(out,"w"),indent=1);print("written",out)
