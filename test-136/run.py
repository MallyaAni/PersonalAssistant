#!/usr/bin/env python3
"""Test #136 main-cell across regimes, Yahoo 60m/730d. See registration."""
import json,urllib.request,datetime,statistics,collections,math,os
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")  # DST-correct; fixed UTC-5 dropped pre-Nov sessions (Claude Dec 29)
GOAL="/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
BASKETS={"builders":"IREN CRWV NBIS APLD CIFR WULF CORZ".split(),
 "memory":"MU SNDK WDC STX DRAM".split(),
 "chips":"NVDA AMD AVGO ARM TSM ASML LRCX AMAT KLAC".split(),
 "hyperscalers":"MSFT AAPL GOOGL META AMZN".split()}
PEERS={}
for n,ms in BASKETS.items():
 for m in ms: PEERS[m]=[x for x in ms if x!=m]
def fetch(t,i,r):
 u=f"https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval={i}&range={r}&includePrePost=false"
 req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
 res=json.load(urllib.request.urlopen(req,timeout=30))["chart"]["result"][0]
 q=res["indicators"]["quote"][0]; bars=[]
 for ts,o,h,l,c,v in zip(res["timestamp"],q["open"],q["high"],q["low"],q["close"],q["volume"]):
  if None in (o,h,l,c): continue
  bars.append(dict(dt=datetime.datetime.fromtimestamp(ts,ET),o=o,h=h,l=l,c=c,v=v or 1))
 return bars
g=json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
GRADES={r["ticker"]:r["grade"] for r in g["daily_grades"]}
ed=json.load(open(f"{GOAL}/data/earnings_dates.json"))
UNIVERSE=sorted(set(GRADES)|set(ed)|{"QQQ"})
def load(t):
 intra,daily=fetch(t,"60m","730d"),fetch(t,"1d","5y")
 days=collections.defaultdict(list)
 for b in intra:
  if datetime.time(9,30)<=b["dt"].time()<datetime.time(16,0): days[b["dt"].date()].append(b)
 days={d:bs for d,bs in days.items() if len(bs)>=5}
 for d,bs in days.items():
  cum=vol=0; ema=None; k=2/10
  for b in bs:
   cum+=(b["h"]+b["l"]+b["c"])/3*b["v"]; vol+=b["v"]
   b["vwap"]=cum/vol; b["ext"]=b["c"]/b["vwap"]-1
   ema=b["c"] if ema is None else b["c"]*k+ema*(1-k); b["ema9i"]=ema
 dclose={b["dt"].date():b for b in daily}; ddates=sorted(dclose); ema={}
 for span in (9,21,50,200):
  e=None; k=2/(span+1)
  for d in ddates:
   c=dclose[d]["c"]; e=c if e is None else c*k+e*(1-k); ema.setdefault(d,{})[span]=e
 return t,dict(days=days,dclose=dclose,ddates=ddates,ema=ema)
data={}; failures=[]
with ThreadPoolExecutor(max_workers=8) as ex:
 for fut in [ex.submit(load,t) for t in UNIVERSE]:
  try:
   t,d=fut.result(); data[t]=d
  except Exception as e: failures.append(str(e)[:120])
print("universe",len(UNIVERSE),"loaded",len(data),"failures",failures[:5],flush=True)
alldays=sorted(set().union(*[set(data[t]["days"]) for t in data]))
print("intraday days",alldays[0],alldays[-1],len(alldays))
IDX={}
for sym,code in [("VIX","%5EVIX"),("VIX3M","%5EVIX3M")]:
 bars=fetch(code,"1d","5y"); IDX[sym]={b["dt"].date():b["c"] for b in bars}
QQQ=data["QQQ"]; QC={d:b["c"] for d,b in QQQ["dclose"].items()}
def regime(day):
 pr=[d for d in QQQ["ddates"] if d<day]
 if len(pr)<210: return None
 pd=pr[-1]; q=QC[pd]
 hi60=max(QC[d] for d in pr[-60:]); dd=q/hi60-1; ret5=q/QC[pr[-6]]-1
 vix=IDX["VIX"].get(pd); v3=IDX["VIX3M"].get(pd)
 if vix is None or v3 is None: return None
 contango=vix<v3
 e50,e200=QQQ["ema"][pd][50],QQQ["ema"][pd][200]
 if vix>=25 and not contango: r="HIGHVIX_BACKWARDATION"
 elif q<e200 and e50<e200: r="BEAR"
 elif dd<=-0.07 and ret5<=0: r="CORRECTION"
 elif dd<=-0.05 and ret5>0 and contango: r="RECOVERY"
 elif q>e50 and dd>-0.05: r="BULL"
 else: r="SIDEWAYS"
 return dict(regime=r,vix=round(vix,2),vix3m=round(v3,2),contango=contango,
  qqq_dd60_pct=round(dd*100,2),qqq_ret5_pct=round(ret5*100,2))
REG={d:regime(d) for d in alldays}
from collections import Counter
print("regime days",Counter(v["regime"] for v in REG.values() if v))
def prior(t,day): return [d for d in data[t]["ddates"] if d<day]
def basket_ret(t,day,mins):
 vals=[]
 for p in PEERS.get(t,["QQQ"] if t!="QQQ" else []):
  if p not in data: continue
  pr=prior(p,day)
  cand=[b for b in data[p]["days"].get(day,[]) if b["dt"].hour*60+b["dt"].minute<=mins]
  if pr and cand: vals.append(cand[-1]["c"]/data[p]["dclose"][pr[-1]]["c"]-1)
 return statistics.mean(vals) if vals else None
events=[]
for t in sorted(data):
 if t=="QQQ": continue
 for day,bs in sorted(data[t]["days"].items()):
  rg=REG.get(day)
  if not rg: continue
  pr=prior(t,day)
  if len(pr)<25: continue
  pd=pr[-1]; pc=data[t]["dclose"][pd]["c"]
  if pc>=data[t]["ema"][pd][21]: continue  # daily DOWN gate
  lo20=min(data[t]["dclose"][d]["c"] for d in pr[-20:])
  trs=[]
  for i in range(max(1,len(pr)-14),len(pr)):
   b=data[t]["dclose"][pr[i]]; p=data[t]["dclose"][pr[i-1]]["c"]
   trs.append(max(b["h"]-b["l"],abs(b["h"]-p),abs(b["l"]-p)))
  atr=statistics.mean(trs)/pc
  fut=[d for d in data[t]["ddates"] if d>day]
  for i,b in enumerate(bs):
   import os as _o
   if b["ext"]<float(_o.environ.get("EXT","0.03")): continue
   if not(b["c"]>b["vwap"] and b["c"]>bs[0]["o"] and b["c"]>b["ema9i"]
          and (i==0 or b["vwap"]>bs[i-1]["vwap"])): continue
   mins=b["dt"].hour*60+b["dt"].minute
   bret=basket_ret(t,day,mins)
   if bret is None or bret<=0: continue
   if (b["c"]/lo20-1)/atr<1: continue  # support gate
   rb=None
   for bb in bs[i+1:]:
    if bb["ext"]<=0.005 and bb["c"]>=b["c"]-0.25*atr*pc: rb=bb; break
   after=bs[i+1:]
   fade=(min(x["l"] for x in after)/b["c"]-1) if after else None
   hz={}
   targets={"close":bs[-1]["c"]}
   if len(fut)>=1: targets["plus1"]=data[t]["dclose"][fut[0]]["c"]
   if len(fut)>=5: targets["plus5"]=data[t]["dclose"][fut[4]]["c"]
   for k,tgt in targets.items():
    hold=tgt/b["c"]-1; tc=-0.125*hold-0.0005*0.125
    tr=((0.125*b["c"]/rb["c"]*tgt-0.125*tgt)/b["c"]-0.001*0.125) if rb else tc
    hz[k]=dict(trim_cash_pp=round(tc*100,4),trim_rebuy_pp=round(tr*100,4))
   events.append(dict(ticker=t,day=str(day),time=b["dt"].strftime("%H:%M"),
    price=round(b["c"],2),ext_pct=round(b["ext"]*100,2),regime=rg["regime"],
    contango=rg["contango"],vix=rg["vix"],half=f"{day.year}H{1 if day.month<=6 else 2}",
    live_cell=rg["contango"],rebuy=rb is not None,
    roundtrip_gain_pct=round((b["c"]/rb["c"]-1)*100,2) if rb else None,
    fade_pct=round(fade*100,2) if fade is not None else None,
    missed_run=bool(bs[-1]["c"]>b["c"] and rb is None),
    false_pos=bool(fade is not None and fade>-0.01 and bs[-1]["c"]>b["c"]),
    horizons=hz))
   break  # first trigger per ticker-day
print("events ungated-contango",len(events),"live(contango)",sum(e["live_cell"] for e in events))
def agg(evs):
 if not evs: return dict(n=0)
 def st(xs):
  return dict(n=len(xs),mean_pp=round(statistics.mean(xs),3),
   win=round(sum(x>0 for x in xs)/len(xs)*100,1)) if xs else dict(n=0)
 fades=[e["fade_pct"] for e in evs if e["fade_pct"] is not None]
 rts=[e["roundtrip_gain_pct"] for e in evs if e["roundtrip_gain_pct"] is not None]
 out=dict(n=len(evs),tickers=len(set(e["ticker"] for e in evs)),
  days=len(set(e["day"] for e in evs)),
  fade_ge1=round(sum(x<=-1 for x in fades)/len(fades)*100,1) if fades else None,
  fade_ge2=round(sum(x<=-2 for x in fades)/len(fades)*100,1) if fades else None,
  median_fade=round(statistics.median(fades),2) if fades else None,
  rebuy_rate=round(sum(e["rebuy"] for e in evs)/len(evs)*100,1),
  roundtrip_win=round(sum(x>0 for x in rts)/len(rts)*100,1) if rts else None,
  median_roundtrip=round(statistics.median(rts),2) if rts else None,
  false_pos_rate=round(sum(e["false_pos"] for e in evs)/len(evs)*100,1),
  missed_rate=round(sum(e["missed_run"] for e in evs)/len(evs)*100,1))
 for hz in ("close","plus1","plus5"):
  out[hz+"_tr"]=st([e["horizons"][hz]["trim_rebuy_pp"] for e in evs if hz in e["horizons"]])
  out[hz+"_tc"]=st([e["horizons"][hz]["trim_cash_pp"] for e in evs if hz in e["horizons"]])
 return out
res=dict(universe=len(data),failures=failures,span=[str(alldays[0]),str(alldays[-1])],
 regime_days=dict(Counter(v["regime"] for v in REG.values() if v)),
 live_all=agg([e for e in events if e["live_cell"]]),ungated_all=agg(events),
 by_regime_live={},by_regime_ungated={},by_half_live={},by_vix_live={},
 contango=agg([e for e in events if e["contango"]]),
 backwardation=agg([e for e in events if not e["contango"]]),
 iren={},crwv={},events=events)
for r in sorted(set(e["regime"] for e in events)):
 res["by_regime_ungated"][r]=agg([e for e in events if e["regime"]==r])
 res["by_regime_live"][r]=agg([e for e in events if e["regime"]==r and e["live_cell"]])
for h in sorted(set(e["half"] for e in events)):
 res["by_half_live"][h]=agg([e for e in events if e["half"]==h and e["live_cell"]])
for lab,pred in [("vix<18",lambda e:e["vix"]<18),("vix18-25",lambda e:18<=e["vix"]<25),
                 ("vix>=25",lambda e:e["vix"]>=25)]:
 res["by_vix_live"][lab]=agg([e for e in events if pred(e) and e["live_cell"]])
for tk,key in (("IREN","iren"),("CRWV","crwv")):
 res[key]["live_all"]=agg([e for e in events if e["ticker"]==tk and e["live_cell"]])
 for r in sorted(set(e["regime"] for e in events if e["ticker"]==tk)):
  res[key][r]=agg([e for e in events if e["ticker"]==tk and e["regime"]==r])
# overlap: last 60d hourly live vs test135 5m live n=149
cut=str(alldays[-1]-datetime.timedelta(days=60))
res["overlap_last60d_hourly_live"]=agg([e for e in events if e["live_cell"] and e["day"]>=cut])
here=os.path.dirname(os.path.abspath(__file__))
json.dump(res,open(os.path.join(here,os.environ.get("OUT","results.json")),"w"),indent=1)
def show(name,a):
 if a.get("n"): print(f"{name:28s} n={a['n']:4d} days={a['days']:3d} fade1={a['fade_ge1']} medfade={a['median_fade']} rtwin={a['roundtrip_win']} closeTR={a['close_tr']} +5TR={a['plus5_tr']} +5TC={a['plus5_tc']} FP={a['false_pos_rate']} miss={a['missed_rate']}")
 else: print(name,"n=0")
show("LIVE all",res["live_all"]); show("UNGATED all",res["ungated_all"])
show("backwardation(ungated)",res["backwardation"])
print("-- by regime LIVE"); [show(k,v) for k,v in res["by_regime_live"].items()]
print("-- by regime UNGATED"); [show(k,v) for k,v in res["by_regime_ungated"].items()]
print("-- by half LIVE"); [show(k,v) for k,v in res["by_half_live"].items()]
print("-- by vix LIVE"); [show(k,v) for k,v in res["by_vix_live"].items()]
show("IREN live",res["iren"]["live_all"]); show("CRWV live",res["crwv"]["live_all"])
show("overlap60d hourly live",res["overlap_last60d_hourly_live"])
