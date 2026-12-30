#!/usr/bin/env python3
"""Test #139 opening-rejection trim. Pre-registered ../test-139-registration.md.
TEST ONLY: no live rule/alert/hook/dashboard change, no trades."""
import json, urllib.request, datetime, statistics, collections, math, os
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")  # DST-correct; fixed UTC-5 dropped pre-Nov sessions (Claude Dec 29)
GOAL="/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
SLEEVE=0.15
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
  if None in (o,h,l,c): continue
  bars.append(dict(dt=datetime.datetime.fromtimestamp(ts,ET),o=o,h=h,l=l,c=c,v=v or 1))
 return bars

def pctile(xs,q):
 if not xs: return None
 s=sorted(xs); return round(s[min(len(s)-1,int(q*len(s)))],3)
def stats(xs):
 if not xs: return dict(n=0)
 return dict(n=len(xs),mean_pp=round(statistics.mean(xs),3),
  median_pp=round(statistics.median(xs),3),win=round(sum(x>0 for x in xs)/len(xs)*100,1),
  p10_pp=pctile(xs,.10),worst_pp=round(min(xs),3))

g=json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
GRADES={r["ticker"]:r["grade"] for r in g["daily_grades"]}
ed=json.load(open(f"{GOAL}/data/earnings_dates.json"))
UNIVERSE=sorted(set(GRADES)|set(ed)|{"QQQ"})
print("universe",len(UNIVERSE),flush=True)

def load(t):
 intra5,daily,intra1=fetch(t,"5m","60d"),fetch(t,"1d","1y"),fetch(t,"1m","7d")
 def byday(bars,lastmin):
  days=collections.defaultdict(list)
  for b in bars:
   if datetime.time(9,30)<=b["dt"].time()<datetime.time(16,0): days[b["dt"].date()].append(b)
  out={}
  for d,bs in days.items():
   if bs[-1]["dt"].hour*60+bs[-1]["dt"].minute<lastmin: continue
   cum=vol=0; ema=None; k=2/10
   for b in bs:
    cum+=(b["h"]+b["l"]+b["c"])/3*b["v"]; vol+=b["v"]
    b["vwap"]=cum/vol; b["ext"]=b["c"]/b["vwap"]-1
    ema=b["c"] if ema is None else b["c"]*k+ema*(1-k); b["ema9i"]=ema
   out[d]=bs
  return out
 dclose={b["dt"].date():b for b in daily}; ddates=sorted(dclose); ema={}
 for span in (9,21):
  e=None;k=2/(span+1)
  for d in ddates:
   c=dclose[d]["c"]; e=c if e is None else c*k+e*(1-k); ema.setdefault(d,{})[span]=e
 return t,dict(days5=byday(intra5,955),days1=byday(intra1,959),dclose=dclose,ddates=ddates,ema=ema)

data={}; failures=[]
with ThreadPoolExecutor(max_workers=8) as ex:
 for fut in [ex.submit(load,t) for t in UNIVERSE]:
  try:
   t,d=fut.result(); data[t]=d
  except Exception as e: failures.append(str(e))
print("loaded",len(data),"failures",len(failures),failures[:3],flush=True)

IDX={}
for sym,code in [("VIX","%5EVIX"),("VIX3M","%5EVIX3M")]:
 try: IDX[sym]={b["dt"].date():b["c"] for b in fetch(code,"1d","1y")}
 except Exception: IDX[sym]={}
def contango(day):
 pr=[d for d in sorted(IDX["VIX"]) if d<day]
 if not pr: return None
 pd=pr[-1]; v,v3=IDX["VIX"].get(pd),IDX["VIX3M"].get(pd)
 return (v<v3) if (v and v3) else None

def prior(t,day): return [d for d in data[t]["ddates"] if d<day]
def basket_ret(t,day,win_bars_count,key):
 vals=[]
 for p in PEERS.get(t,["QQQ"] if t!="QQQ" else []):
  if p not in data: continue
  pr=prior(p,day); bs=data[p][key].get(day,[])
  if pr and len(bs)>=win_bars_count:
   vals.append(bs[win_bars_count-1]["c"]/data[p]["dclose"][pr[-1]]["c"]-1)
 return statistics.mean(vals) if vals else None
def qqq_ret(day,n,key):
 if "QQQ" not in data: return None
 pr=prior("QQQ",day); bs=data["QQQ"][key].get(day,[])
 if pr and len(bs)>=n: return bs[n-1]["c"]/data["QQQ"]["dclose"][pr[-1]]["c"]-1
 return None

def outcomes(t,day,bs,exec_i,exec_price,cost=0.0005):
 """pp vs hold-all for 15% sleeve. Rebuy = strict VWAP reclaim, next bar open."""
 fut=[d for d in data[t]["ddates"] if d>day]
 targets={"close":bs[-1]["c"]}
 if len(fut)>=1: targets["plus1"]=data[t]["dclose"][fut[0]]["c"]
 if len(fut)>=5: targets["plus5"]=data[t]["dclose"][fut[4]]["c"]
 rb=None; rb_i=None
 for i in range(exec_i,len(bs)-1):
  if bs[i]["c"]>bs[i]["vwap"]:
   rb=bs[i+1]["o"]; rb_i=i+1; break
 hz={}
 for name,tgt in targets.items():
  trim_cash=SLEEVE*(1-tgt/exec_price)-SLEEVE*cost
  if rb: trim_rb=SLEEVE*(tgt/rb-tgt/exec_price)-SLEEVE*2*cost
  else: trim_rb=trim_cash
  hz[name]=dict(trim_cash_pp=round(trim_cash*100,4),trim_rebuy_pp=round(trim_rb*100,4),
                hold_ret_pct=round((tgt/exec_price-1)*100,3))
 after=bs[exec_i:]
 trough=min(after,key=lambda x:x["l"]); peak=max(after,key=lambda x:x["h"])
 return hz,dict(rebuy_fired=rb is not None,rebuy_price=round(rb,2) if rb else None,
  rebuy_time=bs[rb_i]["dt"].strftime("%H:%M") if rb_i else None,
  fade_pct=round((trough["l"]/exec_price-1)*100,2),
  fade_mins=int((trough["dt"]-bs[exec_i]["dt"]).total_seconds()//60),
  mae_pct=round((peak["h"]/exec_price-1)*100,2),
  false_positive=bool(rb and bs[-1]["c"]>exec_price),
  missed_run=bool(bs[-1]["c"]>exec_price and not rb))

def build_events(key,win,vol_key=None,vol_win=None,vol_div=1):
 """All ticker-days with opening-window features; gates applied later."""
 evs=[]
 for t in sorted(data):
  if t=="QQQ": continue
  days=data[t][key]
  # same-window volume history (point-in-time)
  vdays=data[t][vol_key or key]; vw=vol_win or win
  winvol={d:sum(b["v"] for b in bs[:vw])/vol_div for d,bs in vdays.items() if len(bs)>vw}
  for day,bs in sorted(days.items()):
   if len(bs)<=win: continue
   pr=prior(t,day)
   if len(pr)<25: continue
   pd=pr[-1]; pc=data[t]["dclose"][pd]["c"]; e21=data[t]["ema"][pd][21]
   hi20=max(data[t]["dclose"][d]["c"] for d in pr[-20:])
   lo20=min(data[t]["dclose"][d]["c"] for d in pr[-20:])
   trs=[]
   for i in range(max(1,len(pr)-14),len(pr)):
    b=data[t]["dclose"][pr[i]]; p=data[t]["dclose"][pr[i-1]]["c"]
    trs.append(max(b["h"]-b["l"],abs(b["h"]-p),abs(b["l"]-p)))
   atr=statistics.mean(trs)/pc
   w=bs[:win]; wh=max(b["h"] for b in w); wc=w[-1]["c"]; wo=bs[0]["o"]
   hist=[winvol[d] for d in sorted(winvol) if d<day][-20:]
   vol_ratio=(winvol[day]/statistics.median(hist)) if len(hist)>=10 and statistics.median(hist)>0 else None
   bret=basket_ret(t,day,win,key); qret=qqq_ret(day,win,key)
   exec_price=bs[win]["o"]
   hz,extra=outcomes(t,day,bs,win,exec_price)
   hz_open,_=outcomes(t,day,bs,0,wo)
   ev=dict(ticker=t,day=str(day),grade=GRADES.get(t,"-"),window_min=win*(5 if key=="days5" else 1),
    open=round(wo,2),win_high=round(wh,2),win_close=round(wc,2),exec_price=round(exec_price,2),
    prior_close=round(pc,2),ema21=round(e21,2),atr_pct=round(atr*100,2),
    gap_atr=round((wo/pc-1)/atr,3),strength_atr=round((wh/pc-1)/atr,3),
    rejection_atr=round(((wh-wc)/pc)/atr,3),
    close_below_open=wc<wo,close_below_vwap=wc<w[-1]["vwap"],
    win_vwap=round(w[-1]["vwap"],2),vol_ratio=round(vol_ratio,2) if vol_ratio else None,
    basket_ret_pct=round(bret*100,2) if bret is not None else None,
    qqq_ret_pct=round(qret*100,2) if qret is not None else None,
    daily_down=pc<e21,contango=contango(day),
    support_dist_atr=round((wc/lo20-1)/atr,2),
    touched_ema21=wh>=e21-0.10*atr*pc,touched_ceiling=wh>=hi20-0.10*atr*pc,
    day_close=round(bs[-1]["c"],2),horizons=hz,
    sell_open_close_pp=hz_open["close"]["trim_cash_pp"],
    sell_open_plus5_pp=hz_open.get("plus5",{}).get("trim_cash_pp"),**extra)
   evs.append(ev)
 return evs

def primary(e,rej=0.25,vol=1.5,basket_down=True,trend_down=True,cont=True,support=True):
 return ((e["gap_atr"]>=0.20 or e["touched_ema21"] or e["touched_ceiling"])
  and e["rejection_atr"]>=rej and e["close_below_open"] and e["close_below_vwap"]
  and (vol is None or (e["vol_ratio"] is not None and e["vol_ratio"]>=vol))
  and (not basket_down or (e["basket_ret_pct"] is not None and e["basket_ret_pct"]<=0))
  and (not trend_down or e["daily_down"])
  and (not cont or e["contango"] is True)
  and (not support or e["support_dist_atr"]>=0.5))

def agg(evs):
 out=dict(n_events=len(evs),n_days=len(set(e["day"] for e in evs)),
  tickers=len(set(e["ticker"] for e in evs)))
 for hz in ("close","plus1","plus5"):
  out[hz]=dict(
   trim_cash=stats([e["horizons"][hz]["trim_cash_pp"] for e in evs if hz in e["horizons"]]),
   trim_rebuy=stats([e["horizons"][hz]["trim_rebuy_pp"] for e in evs if hz in e["horizons"]]),
   hold_ret=stats([e["horizons"][hz]["hold_ret_pct"] for e in evs if hz in e["horizons"]]))
 if evs:
  out["rebuy_rate"]=round(sum(e["rebuy_fired"] for e in evs)/len(evs)*100,1)
  out["false_positive_rate"]=round(sum(e["false_positive"] for e in evs)/len(evs)*100,1)
  out["missed_run_rate"]=round(sum(e["missed_run"] for e in evs)/len(evs)*100,1)
  out["fade_median_pct"]=pctile([e["fade_pct"] for e in evs],.5)
  out["fade_median_mins"]=pctile([e["fade_mins"] for e in evs],.5)
  out["mae_median_pct"]=pctile([e["mae_pct"] for e in evs],.5)
  out["sell_open_close"]=stats([e["sell_open_close_pp"] for e in evs])
  out["sell_open_plus5"]=stats([e["sell_open_plus5_pp"] for e in evs if e["sell_open_plus5_pp"] is not None])
  # slippage sensitivity: extra cost per leg on trim-cash close/+5
  out["slippage"]={}
  for extra_cost in (0.001,0.0025):
   out["slippage"][str(extra_cost)]={
    hz:round(statistics.mean([e["horizons"][hz]["trim_cash_pp"]-SLEEVE*extra_cost*100
      for e in evs if hz in e["horizons"]]),3) if any(hz in e["horizons"] for e in evs) else None
    for hz in ("close","plus5")}
 return out

ev5_15=build_events("days5",3)
ev5_5=build_events("days5",1)
ev1_1=build_events("days1",1,vol_key="days5",vol_win=1,vol_div=5)
ev1_5=build_events("days1",5,vol_key="days5",vol_win=1,vol_div=1)
print("ticker-days 5m15",len(ev5_15),"5m5",len(ev5_5),"1m1",len(ev1_1),"1m5",len(ev1_5),flush=True)

res=dict(universe_loaded=len(data),failures=failures,
 ticker_days=dict(m5_w15=len(ev5_15),m5_w5=len(ev5_5),m1_w1=len(ev1_1),m1_w5=len(ev1_5)),
 variants={},baselines={},slices={},iren_primary=[],dec21_iren=None)
prim=[e for e in ev5_15 if primary(e)]
res["variants"]["primary_5m_w15"]=agg(prim)
res["variants"]["w5_5m"]=agg([e for e in ev5_5 if primary(e)])
for label,kw in [("rej0.15",dict(rej=0.15)),("rej0.35",dict(rej=0.35)),
  ("vol_none",dict(vol=None)),("vol2.5",dict(vol=2.5)),
  ("basket_any",dict(basket_down=False)),("trend_any",dict(trend_down=False)),
  ("contango_any",dict(cont=False)),("support_any",dict(support=False))]:
 res["variants"][label]=agg([e for e in ev5_15 if primary(e,**kw)])
res["variants"]["primary_1m_w1"]=agg([e for e in ev1_1 if primary(e)])
res["variants"]["primary_1m_w5"]=agg([e for e in ev1_5 if primary(e)])
# baselines
res["baselines"]["simple_first15_fade_all"]=agg([e for e in ev5_15 if e["close_below_open"]])
res["baselines"]["all_ticker_days_sell_w15"]=agg(ev5_15)
# close-based proxy on primary days: trim next open only if close<prior20 low.
# support_dist_atr uses lo20; recover lo20 approx from wc and dist: use day_close vs lo20 via stored fields is lossy;
# instead recompute flag in build: close_below_lo20 not stored -> approximate with support gate fields unavailable.
# (Reported as not run if flag missing.)
res["baselines"]["close_based_proxy"]="see close_based_events"
cb=[]
for t in sorted(data):
 if t=="QQQ": continue
 for day,bs in sorted(data[t]["days5"].items()):
  pr=prior(t,day)
  if len(pr)<25: continue
  lo20=min(data[t]["dclose"][d]["c"] for d in pr[-20:])
  if bs[-1]["c"]<lo20:
   fut=[d for d in data[t]["ddates"] if d>day]
   if not fut: continue
   # exec next session open (daily bar open), horizons from exec
   execp=data[t]["dclose"][fut[0]]["o"]
   hz={}
   tg={"plus1":data[t]["dclose"][fut[0]]["c"]}
   if len(fut)>=5: tg["plus5"]=data[t]["dclose"][fut[4]]["c"]
   for name,tgt in tg.items():
    hz[name]=dict(trim_cash_pp=round((SLEEVE*(1-tgt/execp)-SLEEVE*0.0005)*100,4),
                  trim_rebuy_pp=round((SLEEVE*(1-tgt/execp)-SLEEVE*0.0005)*100,4),
                  hold_ret_pct=round((tgt/execp-1)*100,3))
   cb.append(dict(ticker=t,day=str(day),horizons=hz,rebuy_fired=False,false_positive=False,
                  missed_run=False,fade_pct=0,fade_mins=0,mae_pct=0,
                  sell_open_close_pp=0,sell_open_plus5_pp=None))
res["baselines"]["close_based_events"]=agg(cb) if cb else dict(n_events=0)
# main-cell stretch baseline (5m, #135 definition, sell next bar)
mc=[]
for t in sorted(data):
 if t=="QQQ": continue
 for day,bs in sorted(data[t]["days5"].items()):
  pr=prior(t,day)
  if len(pr)<25: continue
  pc=data[t]["dclose"][pr[-1]]["c"]
  if pc>=data[t]["ema"][pr[-1]][21]: continue
  for i,b in enumerate(bs[:-1]):
   if b["ext"]>=0.03 and b["c"]>bs[0]["o"] and b["c"]>b["ema9i"]:
    mins=b["dt"].hour*60+b["dt"].minute
    # basket up at that bar: peers ext>0 proxy via basket_ret at bar index
    bret=basket_ret(t,day,i+1,"days5")
    if bret is None or bret<=0: continue
    hz,extra=outcomes(t,day,bs,i+1,bs[i+1]["o"])
    mc.append(dict(ticker=t,day=str(day),horizons=hz,sell_open_close_pp=0,
                   sell_open_plus5_pp=None,**extra))
    break
res["baselines"]["main_cell_stretch"]=agg(mc) if mc else dict(n_events=0)
# slices of primary
days_sorted=sorted(set(e["day"] for e in prim))
half=days_sorted[len(days_sorted)//2] if days_sorted else None
for label,pred in [("iren",lambda e:e["ticker"]=="IREN"),
  ("builders",lambda e:e["ticker"] in PEERS and e["ticker"] in BASKETS["builders"]),
  ("gradeB_lookahead",lambda e:e["grade"]=="B"),
  ("qqq_down",lambda e:(e["qqq_ret_pct"] or 0)<=0),
  ("qqq_up",lambda e:(e["qqq_ret_pct"] or 0)>0),
  ("first_half_days",lambda e:half and e["day"]<half),
  ("second_half_days",lambda e:half and e["day"]>=half)]:
 res["slices"][label]=agg([e for e in prim if pred(e)])
# backwardation counterpart (primary gates but contango False)
res["slices"]["backwardation_counterpart"]=agg(
 [e for e in ev5_15 if primary(e,cont=False) and e["contango"] is False])
volnone=[e for e in ev5_15 if primary(e,vol=None)]
res["vol_none_events"]=volnone
vdays=sorted(set(e["day"] for e in volnone)); vhalf=vdays[len(vdays)//2] if vdays else None
res["vol_none_slices"]={}
for label,pred in [("iren",lambda e:e["ticker"]=="IREN"),
  ("builders",lambda e:e["ticker"] in BASKETS["builders"]),
  ("first_half_days",lambda e:vhalf and e["day"]<vhalf),
  ("second_half_days",lambda e:vhalf and e["day"]>=vhalf),
  ("vol_ratio_ge1.5",lambda e:(e["vol_ratio"] or 0)>=1.5),
  ("vol_ratio_lt1.5",lambda e:(e["vol_ratio"] or 0)<1.5)]:
 res["vol_none_slices"][label]=agg([e for e in volnone if pred(e)])
res["vol_none_by_day"]={d:sum(1 for e in volnone if e["day"]==d) for d in vdays}
res["iren_primary"]=[e for e in prim if e["ticker"]=="IREN"]
res["primary_events"]=prim
res["dec21_iren_1m"]=[e for e in ev1_1 if e["ticker"]=="IREN" and e["day"]=="2026-12-21"]
for e in ev5_15:
 if e["ticker"]=="IREN" and e["day"]=="2026-12-21":
  res["dec21_iren"]=e
json.dump(res,open(os.path.join(os.path.dirname(__file__),"results.json"),"w"),indent=1,default=str)
for k,v in res["variants"].items():
 c=v.get("close",{}).get("trim_cash",{}); p5=v.get("plus5",{}).get("trim_cash",{})
 print(k,"n",v["n_events"],"days",v["n_days"],"close",c,"+5",p5)
for k,v in res["baselines"].items():
 if isinstance(v,dict):
  print("BASE",k,"n",v.get("n_events"),"close",v.get("close",{}).get("trim_cash"),"+5",v.get("plus5",{}).get("trim_cash"))
print("IREN primary n",len(res["iren_primary"]))
print("Dec21 IREN",json.dumps(res["dec21_iren"],default=str)[:800])
