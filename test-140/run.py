#!/usr/bin/env python3
"""Test #140 multi-timeframe conflict gate. Pre-registered ../test-140-registration.md.
TEST ONLY: no live rule/alert/grade/level/dashboard change, no trades."""
import json, urllib.request, datetime, statistics, collections, os
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")  # DST-correct; fixed UTC-5 dropped pre-Nov sessions (Claude Dec 29)
GOAL="/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
SLEEVE=0.15; COST=0.0005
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

def ema_series(vals,span):
 k=2/(span+1); e=None; out=[]
 for v in vals:
  e=v if e is None else v*k+e*(1-k); out.append(e)
 return out

def load(t):
 daily=fetch(t,"1d","5y"); intra=fetch(t,"5m","60d")
 # dedupe daily by date keep last
 dd={}
 for b in daily: dd[b["dt"].date()]=b
 dates=sorted(dd); bars=[dd[d] for d in dates]
 closes=[b["c"] for b in bars]
 ema={s:ema_series(closes,s) for s in (9,21,50)}
 atr=[None]*len(bars)
 for i in range(14,len(bars)):
  trs=[]
  for j in range(i-13,i+1):
   trs.append(max(bars[j]["h"]-bars[j]["l"],abs(bars[j]["h"]-bars[j-1]["c"]),abs(bars[j]["l"]-bars[j-1]["c"])))
  atr[i]=statistics.mean(trs)/closes[i]
 # weekly/monthly completed aggregates: key -> (last_date, low, close)
 def agg(keyfn):
  groups=collections.OrderedDict()
  for d,b in zip(dates,bars):
   k=keyfn(d); groups.setdefault(k,[]).append((d,b))
  out=[]
  for k,items in groups.items():
   out.append(dict(key=k,last=items[-1][0],low=min(b["l"] for _,b in items),close=items[-1][1]["c"]))
  return out
 weekly=agg(lambda d:d.isocalendar()[:2])
 monthly=agg(lambda d:(d.year,d.month))
 for tf in (weekly,monthly):
  cs=[x["close"] for x in tf]
  for s in (21,50):
   es=ema_series(cs,s)
   for x,e in zip(tf,es): x[f"ema{s}"]=e
 # intraday by day
 days=collections.defaultdict(list)
 for b in intra:
  if datetime.time(9,30)<=b["dt"].time()<datetime.time(16,0): days[b["dt"].date()].append(b)
 days={d:bs for d,bs in days.items() if bs[-1]["dt"].hour*60+bs[-1]["dt"].minute>=955}
 for bs in days.values():
  cum=vol=0
  for b in bs:
   cum+=(b["h"]+b["l"]+b["c"])/3*b["v"]; vol+=b["v"]; b["vwap"]=cum/vol
 return t,dict(dates=dates,bars=bars,ema=ema,atr=atr,weekly=weekly,monthly=monthly,
               didx={d:i for i,d in enumerate(dates)},days=days)

data={}; failures=[]
with ThreadPoolExecutor(max_workers=8) as ex:
 for fut in [ex.submit(load,t) for t in UNIVERSE]:
  try:
   t,d=fut.result(); data[t]=d
  except Exception as e: failures.append(str(e))
print("loaded",len(data),"failures",len(failures),failures[:3],flush=True)

IDX={}
for sym,code in [("VIX","%5EVIX"),("VIX3M","%5EVIX3M")]:
 try: IDX[sym]={b["dt"].date():b["c"] for b in fetch(code,"1d","5y")}
 except Exception: IDX[sym]={}
def contango(day):
 pr=[d for d in sorted(IDX["VIX"]) if d<day]
 if not pr: return None
 pd=pr[-1]; v,v3=IDX["VIX"].get(pd),IDX["VIX3M"].get(pd)
 return (v<v3) if (v and v3) else None

def regime(day):
 q=data.get("QQQ")
 if not q: return "unknown"
 pr=[d for d in q["dates"] if d<day]
 if len(pr)<60: return "unknown"
 i=q["didx"][pr[-1]]; c=q["bars"][i]["c"]
 dd=c/max(b["c"] for b in q["bars"][max(0,i-60):i+1])-1
 if contango(day) is False: return "backwardation"
 if c<q["ema"][50][i] and dd<-0.10: return "bear"
 if c<q["ema"][50][i]: return "correction"
 if dd<-0.05: return "recovery"
 return "bull"

def tf_support(d,day,n):
 """min low of prior n completed TF bars (last date < day's TF start approx: last<day and not current partial).
 Current TF bar has last>=day possibly; require last < day and also exclude bar containing day by last<day plus
 bar's period ended before day: approximated by last < day and next bar exists with last>=day -> prior bar completed."""
 done=[x for x in d if x["last"]<day]
 # last done bar may be current partial week if day is after its last trading day but same week (weekend) - events are trading days, so if same week, last would be >=day? No: partial week last = latest trading day <= day; if event day itself included in daily bars, last==day. If daily bar for event day missing (intraday arm), last<day same week -> exclude it.
 return done

def supports(t,day):
 d=data[t]
 wk=[x for x in d["weekly"] if x["last"]<day]
 mo=[x for x in d["monthly"] if x["last"]<day]
 # drop possibly-partial current period: if last weekly bar's week == day's week, drop; same month
 if wk and wk[-1]["key"]==day.isocalendar()[:2]: wk=wk[:-1]
 if mo and mo[-1]["key"]==(day.year,day.month): mo=mo[:-1]
 wsup=min(x["low"] for x in wk[-4:]) if len(wk)>=4 else None
 msup=min(x["low"] for x in mo[-3:]) if len(mo)>=3 else None
 # v2 zone: lo=min TF low (8wk/6mo), hi=highest TF low within 1 ATR above lo
 atr_d=data[t]["atr"][data[t]["didx"][[d for d in data[t]["dates"] if d<day][-1]]] if any(d<day for d in data[t]["dates"]) else None
 def zone(tf,n):
  if len(tf)<n or not atr_d: return (None,None)
  lows=[x["low"] for x in tf[-n:]]; lo=min(lows)
  hi=max([l for l in lows if (l/lo-1)/atr_d<=1.0] or [lo])
  return (lo,hi)
 wz=zone(wk,8); mz=zone(mo,6)
 wcurve=(wk[-1]["ema21"]>wk[-1]["ema50"]) if len(wk)>=50 else None
 mcurve=(mo[-1]["ema21"]>mo[-1]["ema50"]) if len(mo)>=50 else None
 return wsup,msup,wcurve,mcurve,wz,mz

def basket_ret5(t,day):
 vals=[]
 for p in PEERS.get(t,["QQQ"]):
  if p not in data: continue
  pr=[d for d in data[p]["dates"] if d<day]
  if len(pr)>=6:
   i=data[p]["didx"][pr[-1]]
   vals.append(data[p]["bars"][i]["c"]/data[p]["bars"][i-5]["c"]-1)
 return statistics.mean(vals) if vals else None

def policy_outcomes(t,i,exec_price,trigger_close,atr_frac,sup,gate,width,window):
 """Arm D: i = event index. Returns dict horizon->pp vs hold, plus path info.
 P0 trim at exec_price (next open). Gate: defer per registration."""
 d=data[t]; bars=d["bars"]
 horizons={"plus1":1,"plus5":5,"plus20":20}
 out={}
 # determine deferred trim price/index
 trim_price=exec_price; trim_idx=i+1; mode="immediate"
 if gate:
  mode="never"; trim_price=None
  for j in range(i+1,min(len(bars),i+1+window)):
   if bars[j]["c"]>=trigger_close*(1+0.5*atr_frac):
    if j+1<len(bars): trim_price=bars[j+1]["o"]; trim_idx=j+1; mode="bounce"
    break
   if sup and bars[j]["c"]<sup:
    if j+1<len(bars): trim_price=bars[j+1]["o"]; trim_idx=j+1; mode="break"
    break
 for name,h in horizons.items():
  j=i+h
  if j>=len(bars): continue
  tgt=bars[j]["c"]
  if trim_price is None or trim_idx>j:
   pp=0.0  # not yet trimmed by horizon = hold
  else:
   pp=SLEEVE*(1-tgt/trim_price)-SLEEVE*COST
  out[name]=round(pp*100,4)
 mae=None
 if i+1<len(bars):
  mae=round((max(b["h"] for b in bars[i+1:i+6])/exec_price-1)*100,2)
 return out,mode,mae

def build_arm_d():
 evs=[]
 for t in sorted(data):
  if t=="QQQ": continue
  d=data[t]; bars=d["bars"]; dates=d["dates"]
  last_event=-10
  for i in range(60,len(bars)-1):
   if i-last_event<5: continue  # one event per name per week, avoid overlap stacking
   c=bars[i]["c"]
   if not (c<bars[i-1]["l"] and c<d["ema"][21][i]): continue
   atr=d["atr"][i]
   if not atr: continue
   last_event=i
   day=dates[i]
   wsup,msup,wcurve,mcurve,wz,mz=supports(t,day)
   def prox(sup): return round((c/sup-1)/atr,3) if sup else None
   wp,mp=prox(wsup),prox(msup)
   exec_price=bars[i+1]["o"]
   ev=dict(ticker=t,day=str(day),grade=GRADES.get(t,"-"),close=round(c,2),
     exec_price=round(exec_price,2),atr_pct=round(atr*100,2),
     weekly_prox_atr=wp,monthly_prox_atr=mp,
     weekly_curve_up=wcurve,monthly_curve_up=mcurve,
     dist_ema21_atr=round((c/d["ema"][21][i]-1)/atr,3),
     daily_21_50_up=d["ema"][21][i]>d["ema"][50][i],
     ret20_pct=round((c/bars[i-20]["c"]-1)*100,2),
     basket_ret5_pct=round(basket_ret5(t,day)*100,2) if basket_ret5(t,day) is not None else None,
     contango=contango(day),regime=regime(day))
   # policies
   pol={}
   o,mode,mae=policy_outcomes(t,i,exec_price,c,atr,None,False,0,10)
   pol["P0_current"]=o; ev["mae5_pct"]=mae
   for label,width,sups,window in [
     ("gate0.5",0.5,(wsup,msup),10),("gate0.25",0.25,(wsup,msup),10),
     ("gate1.0",1.0,(wsup,msup),10),("gate0.5_weekly",0.5,(wsup,),10),
     ("gate0.5_monthly",0.5,(msup,),10),("gate0.5_w5",0.5,(wsup,msup),5)]:
    conflict=False; sup_used=None
    for sup in sups:
     if sup:
      p=(c/sup-1)/atr
      if -0.5<=p<=width: conflict=True; sup_used=sup; break
    o,mode,_=policy_outcomes(t,i,exec_price,c,atr,sup_used,conflict,width,window)
    pol[label]=o
    if label=="gate0.5":
     ev["conflict"]=conflict; ev["gate_mode"]=mode if conflict else "immediate"
   # v2 zone gate
   zconflict=False; zlo=None
   for lo,hi in (wz,mz):
    if hi and -0.5<=(c/hi-1)/atr<=0.5: zconflict=True; zlo=lo; break
   o,zmode,_=policy_outcomes(t,i,exec_price,c,atr,zlo,zconflict,0.5,10)
   pol["gate_zone0.5"]=o; ev["zone_conflict"]=zconflict; ev["zone_mode"]=zmode if zconflict else "immediate"
   ev["weekly_zone"]=wz; ev["monthly_zone"]=mz
   ev["policies"]=pol
   evs.append(ev)
 return evs

def build_arm_i():
 evs=[]
 for t in sorted(data):
  if t=="QQQ": continue
  d=data[t]
  for day,bs in sorted(d["days"].items()):
   # decision bar: last completed 5m bar ending <=15:00 -> bar starting 14:55
   dec=[b for b in bs if b["dt"].hour*60+b["dt"].minute<=895]
   if len(dec)<60: continue
   bar=dec[-1]; price=bar["c"]; vwap=bar["vwap"]
   pr=[x for x in d["dates"] if x<day]
   if len(pr)<60: continue
   pi=d["didx"][pr[-1]]; pc=d["bars"][pi]["c"]; pdl=d["bars"][pi]["l"]
   atr=d["atr"][pi]
   if not atr: continue
   if not (price<pdl and price<vwap): continue
   wsup,msup,wcurve,mcurve,wz,mz=supports(t,day)
   def prox(sup): return round((price/sup-1)/atr,3) if sup else None
   # intraday TF trend: 15m = last 3 bars, 1H = last 12, 4H = session halves
   def trend(n):
    seg=dec[-n:] if len(dec)>=n else dec
    return seg[-1]["c"]>seg[0]["o"]
   exec_bars=[b for b in bs if b["dt"].hour*60+b["dt"].minute>895]
   if not exec_bars: continue
   exec_price=exec_bars[0]["o"]
   # outcomes: close, +1, +5 sessions (daily closes after day)
   fut=[x for x in d["dates"] if x>day]
   targets={"close":bs[-1]["c"]}
   if len(fut)>=1: targets["plus1"]=d["bars"][d["didx"][fut[0]]]["c"]
   if len(fut)>=5: targets["plus5"]=d["bars"][d["didx"][fut[4]]]["c"]
   def pol_out(gate,sup):
    trim_price=exec_price; mode="immediate"; trim_day=day
    if gate:
     mode="never"; trim_price=None
     # same-session bounce check on remaining bars
     for b in exec_bars:
      if b["c"]>=price*(1+0.5*atr): trim_price=b["c"]; mode="bounce"; break
     if trim_price is None:
      for fd in fut[:5]:
       fb=d["bars"][d["didx"][fd]]
       if fb["c"]>=price*(1+0.5*atr):
        nxt=[x for x in d["dates"] if x>fd]
        if nxt: trim_price=d["bars"][d["didx"][nxt[0]]]["o"]; trim_day=nxt[0]; mode="bounce"
        break
       if sup and fb["c"]<sup:
        nxt=[x for x in d["dates"] if x>fd]
        if nxt: trim_price=d["bars"][d["didx"][nxt[0]]]["o"]; trim_day=nxt[0]; mode="break"
        break
    out={}
    for name,tgt in targets.items():
     hday=day if name=="close" else fut[0] if name=="plus1" else fut[4]
     if trim_price is None or trim_day>hday: pp=0.0
     else: pp=SLEEVE*(1-tgt/trim_price)-SLEEVE*COST
     out[name]=round(pp*100,4)
    return out,mode
   pol={}; o,_=pol_out(False,None); pol["P0_current"]=o
   conflict=False; sup_used=None
   for sup in (wsup,msup):
    if sup and -0.5<=(price/sup-1)/atr<=0.5: conflict=True; sup_used=sup; break
   o,mode=pol_out(conflict,sup_used); pol["gate0.5"]=o
   zconflict=False; zlo=None
   for lo,hi in (wz,mz):
    if hi and -0.5<=(price/hi-1)/atr<=0.5: zconflict=True; zlo=lo; break
   o,zmode=pol_out(zconflict,zlo); pol["gate_zone0.5"]=o
   bret=None
   vals=[]
   for p in PEERS.get(t,["QQQ"]):
    if p in data and day in data[p]["days"]:
     pbs=[b for b in data[p]["days"][day] if b["dt"].hour*60+b["dt"].minute<=895]
     ppr=[x for x in data[p]["dates"] if x<day]
     if pbs and ppr: vals.append(pbs[-1]["c"]/data[p]["bars"][data[p]["didx"][ppr[-1]]]["c"]-1)
   if vals: bret=round(statistics.mean(vals)*100,2)
   evs.append(dict(ticker=t,day=str(day),grade=GRADES.get(t,"-"),price=round(price,2),
     vwap=round(vwap,2),vwap_ext_atr=round((price/vwap-1)/atr,3),
     weekly_prox_atr=prox(wsup),monthly_prox_atr=prox(msup),
     trend15m=trend(3),trend1h=trend(12),trend4h=trend(48),
     daily_down=pc<d["ema"][21][pi],basket_ret_pct=bret,
     contango=contango(day),regime=regime(day),conflict=conflict,
     zone_conflict=zconflict,zone_mode=zmode if zconflict else "immediate",
     weekly_zone=wz,monthly_zone=mz,
     gate_mode=mode if conflict else "immediate",policies=pol))
 return evs

def agg(evs,policies,horizons):
 out=dict(n_events=len(evs),n_days=len(set(e["day"] for e in evs)),
          tickers=len(set(e["ticker"] for e in evs)))
 for p in policies:
  out[p]={h:stats([e["policies"][p][h] for e in evs if h in e["policies"][p]]) for h in horizons}
 # gate vs P0 paired diff
 for gp in ("gate0.5","gate_zone0.5"):
  if gp in policies:
   out[f"{gp}_minus_P0"]={h:stats([round(e["policies"][gp][h]-e["policies"]["P0_current"][h],4)
     for e in evs if h in e["policies"][gp] and h in e["policies"]["P0_current"]]) for h in horizons}
 out["gate_minus_P0"]=out.get("gate0.5_minus_P0")
 return out

evD=build_arm_d(); evI=build_arm_i()
print("armD events",len(evD),"conflict",sum(e["conflict"] for e in evD),"zone_conflict",sum(e["zone_conflict"] for e in evD),
      "armI events",len(evI),"conflict",sum(e["conflict"] for e in evI),flush=True)
polD=["P0_current","gate0.5","gate_zone0.5","gate0.25","gate1.0","gate0.5_weekly","gate0.5_monthly","gate0.5_w5"]
res=dict(universe_loaded=len(data),failures=failures,armD={},armI={})
res["armD"]["all"]=agg(evD,polD,["plus1","plus5","plus20"])
res["armD"]["conflict"]=agg([e for e in evD if e["conflict"]],polD,["plus1","plus5","plus20"])
res["armD"]["nonconflict"]=agg([e for e in evD if not e["conflict"]],polD,["plus1","plus5","plus20"])
for r in sorted(set(e["regime"] for e in evD)):
 res["armD"][f"regime_{r}"]=agg([e for e in evD if e["regime"]==r],["P0_current","gate0.5"],["plus5","plus20"])
 res["armD"][f"regime_{r}_conflict"]=agg([e for e in evD if e["regime"]==r and e["conflict"]],["P0_current","gate0.5"],["plus5","plus20"])
days_sorted=sorted(set(e["day"] for e in evD)); mid=days_sorted[len(days_sorted)//2] if days_sorted else ""
res["armD"]["walkforward_first"]=agg([e for e in evD if e["day"]<mid],["P0_current","gate0.5"],["plus5","plus20"])
res["armD"]["walkforward_second"]=agg([e for e in evD if e["day"]>=mid],["P0_current","gate0.5"],["plus5","plus20"])
res["armD"]["iren"]=agg([e for e in evD if e["ticker"]=="IREN"],["P0_current","gate0.5"],["plus5","plus20"])
res["armD"]["gate_modes"]=dict(collections.Counter(e["gate_mode"] for e in evD if e["conflict"]))
res["armD"]["zone_conflict"]=agg([e for e in evD if e["zone_conflict"]],polD,["plus1","plus5","plus20"])
res["armD"]["zone_gate_modes"]=dict(collections.Counter(e["zone_mode"] for e in evD if e["zone_conflict"]))
for r in sorted(set(e["regime"] for e in evD)):
 res["armD"][f"regime_{r}_zone_conflict"]=agg([e for e in evD if e["regime"]==r and e["zone_conflict"]],["P0_current","gate_zone0.5"],["plus5","plus20"])
# slippage sensitivity on gate-P0 diff (extra cost only when gate trims; approx subtract sleeve*extra when mode != never)
for extra in (0.001,0.0025):
 xs=[]
 for e in evD:
  if "plus5" in e["policies"]["gate0.5"]:
   d=e["policies"]["gate0.5"]["plus5"]-e["policies"]["P0_current"]["plus5"]
   if e["conflict"] and e["gate_mode"]!="never": d-=SLEEVE*extra*100
   xs.append(round(d,4))
 res["armD"][f"gate_minus_P0_plus5_slip{extra}"]=stats(xs)
res["armI"]["all"]=agg(evI,["P0_current","gate0.5","gate_zone0.5"],["close","plus1","plus5"])
res["armI"]["conflict"]=agg([e for e in evI if e["conflict"]],["P0_current","gate0.5","gate_zone0.5"],["close","plus1","plus5"])
res["armI"]["zone_conflict"]=agg([e for e in evI if e["zone_conflict"]],["P0_current","gate_zone0.5"],["close","plus1","plus5"])
res["armI"]["zone_gate_modes"]=dict(collections.Counter(e["zone_mode"] for e in evI if e["zone_conflict"]))
res["armI"]["gate_modes"]=dict(collections.Counter(e["gate_mode"] for e in evI if e["conflict"]))
for r in sorted(set(e["regime"] for e in evI)):
 res["armI"][f"regime_{r}_conflict"]=agg([e for e in evI if e["regime"]==r and e["conflict"]],["P0_current","gate0.5"],["close","plus5"])
res["iren_dec22_case"]=[e for e in evI if e["ticker"]=="IREN" and e["day"]>="2026-12-18"]
res["events_sample_D"]=evD[-5:]
os.makedirs(os.path.dirname(os.path.abspath(__file__)),exist_ok=True)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"results.json"),"w") as f:
 json.dump(res,f,indent=1)
print(json.dumps({k:res["armD"][k] for k in ("all","conflict")},indent=1))
print(json.dumps(res["armI"],indent=1)[:3000])
print("gate modes D",res["armD"]["gate_modes"],"I",res["armI"]["gate_modes"])
print("IREN case",json.dumps(res["iren_dec22_case"],indent=1))
