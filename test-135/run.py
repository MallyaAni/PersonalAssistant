#!/usr/bin/env python3
"""Test #135 daily-down/intraday-up stretched trim. Pre-registered
../test-135-registration.md. Shadow only; no live change."""
import json, urllib.request, datetime, statistics, collections, math, os
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")  # DST-correct; fixed UTC-5 dropped pre-Nov sessions (Claude Dec 29)
GOAL="/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
BASKETS={"builders":"IREN CRWV NBIS APLD CIFR WULF CORZ".split(),
 "memory":"MU SNDK WDC STX DRAM".split(),
 "chips":"NVDA AMD AVGO ARM TSM ASML LRCX AMAT KLAC".split(),
 "hyperscalers":"MSFT AAPL GOOGL META AMZN".split()}
PEERS={}; BNAME={}
for n,ms in BASKETS.items():
 for m in ms: PEERS[m]=[x for x in ms if x!=m]; BNAME[m]=n
def fetch(t,i,r):
 u=f"https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval={i}&range={r}&includePrePost=false"
 req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
 res=json.load(urllib.request.urlopen(req,timeout=25))["chart"]["result"][0]
 q=res["indicators"]["quote"][0]; bars=[]
 for ts,o,h,l,c,v in zip(res["timestamp"],q["open"],q["high"],q["low"],q["close"],q["volume"]):
  if None in (o,h,l,c): continue
  v=v or 1
  bars.append(dict(dt=datetime.datetime.fromtimestamp(ts,ET),o=o,h=h,l=l,c=c,v=v))
 return bars
def stats(xs):
 if not xs: return dict(n=0)
 s=sorted(xs)
 return dict(n=len(xs),mean_pp=round(statistics.mean(xs)*100,3),
  median_pp=round(statistics.median(xs)*100,3),
  win=round(sum(1 for x in xs if x>0)/len(xs)*100,1))
g=json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
GRADES={r["ticker"]:r["grade"] for r in g["daily_grades"]}
ed=json.load(open(f"{GOAL}/data/earnings_dates.json"))
UNIVERSE=sorted(set(GRADES)|set(ed)|{"QQQ"})
print("universe",len(UNIVERSE),flush=True)
def load(t):
 intra,daily=fetch(t,"5m","60d"),fetch(t,"1d","1y")
 days=collections.defaultdict(list)
 for b in intra:
  if datetime.time(9,30)<=b["dt"].time()<datetime.time(16,0): days[b["dt"].date()].append(b)
 days={d:bs for d,bs in days.items() if bs and bs[-1]["dt"].time()>=datetime.time(15,55)}
 rv_day={}
 for d,bs in days.items():
  cum=vol=0; ss=0; prev=None; ema=None; k=2/10
  for b in bs:
   cum+=(b["h"]+b["l"]+b["c"])/3*b["v"]; vol+=b["v"]
   b["vwap"]=cum/vol; b["ext"]=b["c"]/b["vwap"]-1; b["cumvol"]=vol
   ema=b["c"] if ema is None else b["c"]*k+ema*(1-k); b["ema9i"]=ema
   if prev: ss+=math.log(b["c"]/prev)**2
   prev=b["c"]
  rv_day[d]=math.sqrt(ss) if ss>0 else None
 dclose={b["dt"].date():b for b in daily}; ddates=sorted(dclose); ema={}
 for span in (9,21):
  e=None; k=2/(span+1)
  for d in ddates:
   c=dclose[d]["c"]; e=c if e is None else c*k+e*(1-k); ema.setdefault(d,{})[span]=e
 return t,dict(days=days,dclose=dclose,ddates=ddates,ema=ema,rv_day=rv_day)
data={}; failures=[]
with ThreadPoolExecutor(max_workers=8) as ex:
 for fut in [ex.submit(load,t) for t in UNIVERSE]:
  try:
   t,d=fut.result(); data[t]=d
  except Exception as e: failures.append(str(e))
print("loaded",len(data),"failures",len(failures),failures[:3],flush=True)

# regime indices (prior-close features)
IDX={}
for sym,code in [("VIX","%5EVIX"),("VIX9D","%5EVIX9D"),("VIX3M","%5EVIX3M")]:
 try:
  bars=fetch(code,"1d","1y"); IDX[sym]={b["dt"].date():b["c"] for b in bars}
 except Exception as e: IDX[sym]={}; print("idx fail",sym,e)
def ema_series(dmap,span):
 e=None;k=2/(span+1);out={}
 for d in sorted(dmap):
  e=dmap[d] if e is None else dmap[d]*k+e*(1-k);out[d]=e
 return out
VIXE9=ema_series(IDX["VIX"],9); VIXE21=ema_series(IDX["VIX"],21)
QQQC={d:b["c"] for d,b in data["QQQ"]["dclose"].items()} if "QQQ" in data else {}
QQQE21=ema_series(QQQC,21); QQQE50=ema_series(QQQC,50)
BREADTH={}
_alldays=sorted(set().union(*[set(data[t]["ddates"]) for t in data])) if data else []
for d in _alldays:
 vals=[data[t]["dclose"][d]["c"]>data[t]["ema"][d][21] for t in data if d in data[t]["dclose"] and d in data[t]["ema"]]
 if len(vals)>=50: BREADTH[d]=round(sum(vals)/len(vals)*100,1)
def regime(day):
 pr=[d for d in sorted(QQQC) if d<day]
 if len(pr)<60: return {}
 pd=pr[-1]; q=QQQC[pd]
 low60=min(QQQC[d] for d in pr[-60:]); lowday=min(pr[-60:],key=lambda d:QQQC[d])
 vix=IDX["VIX"].get(pd); v9=IDX["VIX9D"].get(pd); v3=IDX["VIX3M"].get(pd)
 vd=[d for d in sorted(IDX["VIX"]) if d<day]
 roc=lambda n: round((vix/IDX["VIX"][vd[-1-n]]-1)*100,1) if vix and len(vd)>n else None
 e9=VIXE9.get(pd); e9_5=VIXE9.get(vd[-6]) if len(vd)>5 else None
 ret5=q/QQQC[pr[-6]]-1
 contango=(vix<v3) if (vix and v3) else None
 return dict(qqq_vs21=round((q/QQQE21[pd]-1)*100,2),qqq_vs50=round((q/QQQE50[pd]-1)*100,2),
  qqq_recovery_from60low_pct=round((q/low60-1)*100,2),days_since60low=(pd-lowday).days,
  qqq_ret5_pct=round(ret5*100,2),qqq_ret20_pct=round((q/QQQC[pr[-21]]-1)*100,2),
  vix=round(vix,2) if vix else None,vix9d=round(v9,2) if v9 else None,vix3m=round(v3,2) if v3 else None,
  vix_vs_vix9d=round(vix/v9,3) if vix and v9 else None,vix_vs_vix3m=round(vix/v3,3) if vix and v3 else None,
  vix9d_vs_vix3m=round(v9/v3,3) if v9 and v3 else None,contango=contango,
  vix_vs_ema9_pct=round((vix/e9-1)*100,1) if vix and e9 else None,
  vix_vs_ema21_pct=round((vix/VIXE21[pd]-1)*100,1) if vix and pd in VIXE21 else None,
  vix_ema9_slope5_pct=round((e9/e9_5-1)*100,1) if e9 and e9_5 else None,
  vix_roc1_pct=roc(1),vix_roc5_pct=roc(5),breadth_pct=BREADTH.get(pd),
  regime=("RECOVERY" if ret5>0 and contango else "STILL_FALLING"))
def prior(t,day): return [d for d in data[t]["ddates"] if d<day]
def basket(t,day,mins):
 vals=[]; exts=[]
 peers=PEERS.get(t,["QQQ"] if t!="QQQ" else [])
 for p in peers:
  if p not in data: continue
  pr=prior(p,day)
  cand=[b for b in data[p]["days"].get(day,[]) if b["dt"].hour*60+b["dt"].minute<=mins]
  if pr and cand:
   vals.append(cand[-1]["c"]/data[p]["dclose"][pr[-1]]["c"]-1); exts.append(cand[-1]["ext"])
 if not vals: return None,None
 return statistics.mean(vals),statistics.mean(exts)

def weekly(t,day,bar):
 iso=day.isocalendar(); wk=(iso[0],iso[1])
 pr=[d for d in data[t]["ddates"] if d<day]
 this=[d for d in pr if (d.isocalendar()[0],d.isocalendar()[1])==wk]
 lows={d:data[t]["dclose"][d]["l"] for d in this}
 # include today intraday low so far approximated by bar low (conservative)
 wlow=min(list(lows.values())+[bar["l"]]) if lows else bar["l"]
 wopen=data[t]["dclose"][this[0]]["o"] if this else bar["o"]
 whigh=max([data[t]["dclose"][d]["h"] for d in this]+[bar["h"]]) if this else bar["h"]
 db_days=[d for d,l in lows.items() if l<=wlow*1.005]
 body=abs(bar["c"]-wopen); shadow=min(wopen,bar["c"])-wlow
 prior_wk=[d for d in pr if (d.isocalendar()[0],d.isocalendar()[1])!=wk]
 pw=None
 if prior_wk:
  lastwk=(prior_wk[-1].isocalendar()[0],prior_wk[-1].isocalendar()[1])
  pdays=[d for d in prior_wk if (d.isocalendar()[0],d.isocalendar()[1])==lastwk]
  pw=round((data[t]["dclose"][pdays[-1]]["c"]/data[t]["dclose"][pdays[0]]["o"]-1)*100,2)
 lowday=min(lows,key=lambda d:lows[d]) if lows else day
 return dict(week_open=round(wopen,2),week_low=round(wlow,2),week_high=round(whigh,2),
  dist_week_low_pct=round((bar["c"]/wlow-1)*100,2),double_bottom=len(db_days)>=2,
  double_bottom_days=[str(d) for d in db_days],weekly_hammer=bool(body>0 and shadow>=2*body),
  prior_week_ret_pct=pw,week_low_day=str(lowday),dow=day.strftime("%a"),
  friday_reversal=bool(day.weekday()==4 and lowday.weekday() in (2,3) and bar["c"]>wopen))
events=[]
for t in sorted(data):
 if t=="QQQ": continue
 for day,bs in sorted(data[t]["days"].items()):
  pr=prior(t,day)
  if len(pr)<25: continue
  pd=pr[-1]; pc=data[t]["dclose"][pd]["c"]
  e9=data[t]["ema"][pd][9]; e21=data[t]["ema"][pd][21]
  daily="DOWN" if pc<e21 else ("UP" if pc>e21 and pc>e9 else "MIXED")
  hi20=max(data[t]["dclose"][d]["c"] for d in pr[-20:])
  lo20=min(data[t]["dclose"][d]["c"] for d in pr[-20:])
  avgvol=statistics.mean(data[t]["dclose"][d]["v"] for d in pr[-20:])
  trs=[]
  for i in range(max(1,len(pr)-14),len(pr)):
   b=data[t]["dclose"][pr[i]]; p=data[t]["dclose"][pr[i-1]]["c"]
   trs.append(max(b["h"]-b["l"],abs(b["h"]-p),abs(b["l"]-p)))
  atr=statistics.mean(trs)/pc
  rvs=[data[t]["rv_day"][d] for d in sorted(data[t]["rv_day"]) if d<day and data[t]["rv_day"][d]][-20:]
  rv=statistics.mean(rvs) if rvs else None
  gap=bs[0]["o"]/pc-1
  fut=[d for d in data[t]["ddates"] if d>day]
  def intra_up(i):
   b=bs[i]; j=max(0,i-6)
   return b["c"]>b["vwap"] and b["c"]>bs[0]["o"] and b["c"]>b["ema9i"] and b["vwap"]>bs[j]["vwap"]
  variants={"raw3":lambda b:b["ext"]>=0.03,
            "atr0.5":lambda b:b["ext"]/atr>=0.5,
            "rv0.5":lambda b:rv and b["ext"]/rv>=0.5}
  for vname,pred in variants.items():
   # first stretched bar in each cell combo, to allow controls
   seen=set()
   for i,b in enumerate(bs):
    if not pred(b): continue
    mins=b["dt"].hour*60+b["dt"].minute
    bret,bext=basket(t,day,mins)
    if bret is None: continue
    iu=intra_up(i); bup=bret>0
    cell=f"{daily}|{'IU' if iu else 'notIU'}|{'Bup' if bup else 'Bdown'}"
    if cell in seen: continue
    seen.add(cell)
    pace=b["cumvol"]/(avgvol*max(mins-570,15)/390) if avgvol else 0
    catalyst=pace>1.5 or abs(gap)/atr>=0.5
    # policies sleeve pp vs hold-all
    horizons={}
    targets={"close":bs[-1]["c"]}
    if len(fut)>=1: targets["plus1"]=data[t]["dclose"][fut[0]]["c"]
    if len(fut)>=5: targets["plus5"]=data[t]["dclose"][fut[4]]["c"]
    # rebuy strict
    rb=None
    for bb in bs[i+1:]:
     if bb["ext"]<=0.005 and bb["c"]>=b["c"]-0.25*atr*pc:
      rb=bb; break
    after=bs[i+1:]
    trough=min(after,key=lambda x:x["l"]) if after else None
    fade_pct=(trough["l"]/b["c"]-1) if trough else None
    fade_mins=(trough["dt"]-b["dt"]).seconds//60 if trough else None
    comp_mins=(rb["dt"]-b["dt"]).seconds//60 if rb else None
    for hz,tgt in targets.items():
     hold=tgt/b["c"]-1
     trim_cash=-0.125*hold-0.0005*0.125
     if rb is not None:
      # sleeve: sold at trigger, rebought rb, then to target; vs hold sleeve
      seq=0.125*((b["c"]/rb["c"])*(tgt/b["c"])-1)  # approx share-count restored? use cash method below
      # cash method: proceeds 0.125*b.c, buy shares=proceeds/rb.c, value at tgt, relative to hold sleeve 0.125*tgt, normalized by initial sleeve value 0.125*b.c
      seq=(0.125*b["c"]/rb["c"]*tgt-0.125*tgt)/b["c"]-0.001*0.125
     else:
      seq=trim_cash
     horizons[hz]=dict(hold_ret=round(hold*100,3),trim_cash_pp=round(trim_cash*100,4),
                       trim_rebuy_pp=round(seq*100,4))
    run1=any(data[t]["dclose"][d]["h"]>=b["c"]*(1+atr) for d in fut[:5]) or \
         any(bb["h"]>=b["c"]*(1+atr) for bb in bs[i:])
    events.append(dict(variant=vname,cell=cell,ticker=t,board=t in GRADES,
      basket_name=BNAME.get(t,"QQQproxy"),day=str(day),time=b["dt"].strftime("%H:%M"),
      price=round(b["c"],2),grade=GRADES.get(t,"-"),daily=daily,intra_up=iu,basket_up=bup,
      basket_ret_pct=round(bret*100,2),basket_ext_pct=round(bext*100,2) if bext is not None else None,
      ext_pct=round(b["ext"]*100,2),ext_atr=round(b["ext"]/atr,3),
      ext_rv=round(b["ext"]/rv,3) if rv else None,atr_pct=round(atr*100,2),
      dist_support_atr=round((b["c"]/lo20-1)/atr,2),dist_ceiling_pct=round((b["c"]/hi20-1)*100,2),
      pace=round(pace,2),gap_atr=round(gap/atr,2),catalyst_proxy=catalyst,
      rebuy_fired=rb is not None,rebuy_time=rb["dt"].strftime("%H:%M") if rb else None,
      rebuy_price=round(rb["c"],2) if rb else None,
      missed_run=bool(bs[-1]["c"]>b["c"] and rb is None),run_plus1atr_5d=bool(run1),fade_pct=round(fade_pct*100,2) if fade_pct is not None else None,fade_atr=round(fade_pct/atr,3) if fade_pct is not None else None,fade_mins=fade_mins,trough_time=trough["dt"].strftime("%H:%M") if trough else None,trough_ext_pct=round(trough["ext"]*100,2) if trough else None,comp_mins=comp_mins,roundtrip_gain_pct=round((b["c"]/rb["c"]-1)*100,2) if rb else None,
      horizons=horizons,regime=regime(day),weekly=weekly(t,day,b)))
def agg(evs):
 out={}
 for hz in ("close","plus1","plus5"):
  tc=[e["horizons"][hz]["trim_cash_pp"]/100 for e in evs if hz in e["horizons"]]
  tr=[e["horizons"][hz]["trim_rebuy_pp"]/100 for e in evs if hz in e["horizons"]]
  hold=[e["horizons"][hz]["hold_ret"]/100 for e in evs if hz in e["horizons"]]
  out[hz]=dict(trim_cash=stats(tc),trim_rebuy=stats(tr),hold_ret=stats(hold))
 out["n_events"]=len(evs)
 out["rebuy_rate"]=round(sum(e["rebuy_fired"] for e in evs)/len(evs)*100,1) if evs else None
 out["missed_run_rate"]=round(sum(e["missed_run"] for e in evs)/len(evs)*100,1) if evs else None
 out["run_plus1atr_rate"]=round(sum(e["run_plus1atr_5d"] for e in evs)/len(evs)*100,1) if evs else None
 def pctile(xs,q):
  if not xs: return None
  xs=sorted(xs); return round(xs[min(len(xs)-1,int(q*len(xs)))],2)
 fades=[e["fade_pct"] for e in evs if e.get("fade_pct") is not None]
 out["fade"]=dict(median_pct=pctile(fades,.5),p25_pct=pctile(fades,.25),p75_pct=pctile(fades,.75),
  share_fade_ge1pct=round(sum(x<=-1 for x in fades)/len(fades)*100,1) if fades else None,
  share_fade_ge2pct=round(sum(x<=-2 for x in fades)/len(fades)*100,1) if fades else None,
  median_mins_to_trough=pctile([e["fade_mins"] for e in evs if e.get("fade_mins") is not None],.5),
  median_comp_mins=pctile([e["comp_mins"] for e in evs if e.get("comp_mins") is not None],.5),
  share_comp_30m=round(sum(1 for e in evs if e.get("comp_mins") is not None and e["comp_mins"]<=30)/len(evs)*100,1) if evs else None,
  share_comp_60m=round(sum(1 for e in evs if e.get("comp_mins") is not None and e["comp_mins"]<=60)/len(evs)*100,1) if evs else None,
  share_comp_120m=round(sum(1 for e in evs if e.get("comp_mins") is not None and e["comp_mins"]<=120)/len(evs)*100,1) if evs else None,
  median_roundtrip_gain_pct=pctile([e["roundtrip_gain_pct"] for e in evs if e.get("roundtrip_gain_pct") is not None],.5))
 return out
res={"universe_loaded":len(data),"failures":failures,"cells":{},"slices":{},"iren":[],"crwv":[]}
MAIN="DOWN|IU|Bup"
for v in ("raw3","atr0.5","rv0.5"):
 for cell in sorted(set(e["cell"] for e in events if e["variant"]==v)):
  evs=[e for e in events if e["variant"]==v and e["cell"]==cell]
  res["cells"][f"{v} {cell}"]=agg(evs)
 main=[e for e in events if e["variant"]==v and e["cell"]==MAIN]
 for label,pred in [("board",lambda e:e["board"]),("builders",lambda e:e["basket_name"]=="builders"),
   ("support>=1ATR",lambda e:e["dist_support_atr"]>=1),("support<1ATR",lambda e:e["dist_support_atr"]<1),
   ("catalyst",lambda e:e["catalyst_proxy"]),("no_catalyst",lambda e:not e["catalyst_proxy"]),
   ("morning<11:30",lambda e:e["time"]<"11:30"),("gradeB",lambda e:e["grade"]=="B"),
   ("RECOVERY",lambda e:e["regime"].get("regime")=="RECOVERY"),
   ("STILL_FALLING",lambda e:e["regime"].get("regime")=="STILL_FALLING"),
   ("contango",lambda e:e["regime"].get("contango")==True),
   ("backwardation",lambda e:e["regime"].get("contango")==False),
   ("vixROC5_down",lambda e:(e["regime"].get("vix_roc5_pct") or 0)<0),
   ("vixROC5_up",lambda e:(e["regime"].get("vix_roc5_pct") or 0)>=0),
   ("breadth<40",lambda e:(e["regime"].get("breadth_pct") or 99)<40),
   ("breadth40-60",lambda e:40<=(e["regime"].get("breadth_pct") or -1)<=60),
   ("breadth>60",lambda e:(e["regime"].get("breadth_pct") or -1)>60),
   ("weekly_double_bottom",lambda e:e["weekly"].get("double_bottom")),
   ("weekly_hammer",lambda e:e["weekly"].get("weekly_hammer")),
   ("friday_reversal",lambda e:e["weekly"].get("friday_reversal")),
   ("dist_weeklow>=2pct",lambda e:(e["weekly"].get("dist_week_low_pct") or 0)>=2),
   ("dist_weeklow<2pct",lambda e:(e["weekly"].get("dist_week_low_pct") or 99)<2)]:
  res["slices"][f"{v} MAIN {label}"]=agg([e for e in main if pred(e)])
for tk,key in (("IREN","iren"),("CRWV","crwv")):
 res[key]=[e for e in events if e["ticker"]==tk and e["cell"]==MAIN]
 res[key+"_all_cells"]=[e for e in events if e["ticker"]==tk]
os.makedirs(os.path.dirname(os.path.abspath(__file__)),exist_ok=True)
json.dump(res,open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"results.json"),"w"),indent=1)
for k in sorted(res["cells"]):
 c=res["cells"][k]
 if "IU|Bup" in k or "notIU|Bup" in k:
  print(k,"n",c["n_events"],"rebuy",c["rebuy_rate"],"missed",c["missed_run_rate"],
   "close tc/tr",c["close"]["trim_cash"],c["close"]["trim_rebuy"],
   "+5 tc/tr",c["plus5"]["trim_cash"],c["plus5"]["trim_rebuy"])
print("\nSLICES main")
for k,c in res["slices"].items():
 print(k,"n",c["n_events"],"+5 tc",c["plus5"]["trim_cash"],"+5 tr",c["plus5"]["trim_rebuy"],"close tr",c["close"]["trim_rebuy"])
for tk in ("iren","crwv"):
 print("\n",tk.upper(),"MAIN events",len(res[tk]))
 for e in res[tk]:
  print(e["variant"],e["day"],e["time"],e["price"],"ext",e["ext_pct"],"atr",e["ext_atr"],
   "supATR",e["dist_support_atr"],"pace",e["pace"],"cat",e["catalyst_proxy"],
   "rebuy",e["rebuy_time"],e["rebuy_price"],"horiz",e["horizons"])
