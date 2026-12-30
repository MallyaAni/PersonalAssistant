#!/usr/bin/env python3
"""Test #138 21/50 cross + curvature. See ../test-138-registration.md"""
import json,urllib.request,datetime,statistics,collections
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
ET=ZoneInfo("America/New_York")  # clock repair Dec 29: fixed UTC-5 mis-timed EDT bars
GOAL="/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
def fetch(t):
    u=f"https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval=1d&range=10y"
    req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
    res=json.load(urllib.request.urlopen(req,timeout=30))["chart"]["result"][0]
    q=res["indicators"]["quote"][0]; out={}
    for ts,c in zip(res["timestamp"],q["close"]):
        if c is not None: out[datetime.datetime.fromtimestamp(ts,ET).date()]=c
    return out
g=json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
UNIVERSE=sorted({r["ticker"] for r in g["daily_grades"]}|set(json.load(open(f"{GOAL}/data/earnings_dates.json")))|{"QQQ","IREN","CRWV"})
data={};fail=[]
def load(t):
    try:return t,fetch(t)
    except Exception:return t,None
with ThreadPoolExecutor(max_workers=8) as ex:
    for t,d in ex.map(load,UNIVERSE):
        if d and len(d)>300:data[t]=d
        else:fail.append(t)
print("universe",len(UNIVERSE),"loaded",len(data),"fail",fail)
def ema_arr(closes,span):
    e=None;k=2/(span+1);a=[]
    for c in closes:e=c if e is None else c*k+e*(1-k);a.append(e)
    return a
events=collections.defaultdict(list); cases={}
for t,d in data.items():
    dates=sorted(d);closes=[d[x] for x in dates];n=len(dates)
    e21=ema_arr(closes,21);e50=ema_arr(closes,50)
    # weekly
    wk={}
    for dt,c in zip(dates,closes):wk[dt.isocalendar()[:2]]=(dt,c)
    wdates=[v[0] for k,v in sorted(wk.items())];wcloses=[v[1] for k,v in sorted(wk.items())]
    we21=ema_arr(wcloses,21);we50=ema_arr(wcloses,50)
    widx={dt:i for i,dt in enumerate(dates)}
    def outcome(i):
        o={}
        for h in (20,60,120):
            o[f"ret{h}"]=(closes[i+h]/closes[i]-1)*100 if i+h<n else None
        for h in (60,120):
            seg=closes[i+1:i+h+1]
            o[f"maxdd{h}"]=(min(seg)/closes[i]-1)*100 if len(seg)>=h//2 else None
        return o
    def slope(a,i,k=5):return (a[i]/a[i-k]-1)*100/k if i>=k else None
    dcross=[];wcross=[];dup=[];wup=[]
    for i in range(60,n):
        if e21[i-1]>=e50[i-1] and e21[i]<e50[i]:dcross.append(i)
        if e21[i-1]<=e50[i-1] and e21[i]>e50[i]:dup.append(i)
    for j in range(60,len(wdates)):
        if we21[j-1]>=we50[j-1] and we21[j]<we50[j]:wcross.append(widx[wdates[j]])
        if we21[j-1]<=we50[j-1] and we21[j]>we50[j]:wup.append(widx[wdates[j]])
    def add(name,i,up_list):
        ev=dict(ticker=t,date=str(dates[i]),price=round(closes[i],2),
            prior_ret120=round((closes[i]/closes[i-120]-1)*100,1) if i>=120 else None,
            dd_from_120high=round((closes[i]/max(closes[i-120:i+1])-1)*100,1) if i>=120 else None,**outcome(i))
        nxt=[u for u in up_list if u>i]
        if nxt:
            u=nxt[0];ev["days_out"]=u-i;ev["reentry_price"]=round(closes[u],2)
            ev["cycle_vs_hold_pp"]=round((1-closes[u]/closes[i])*100,2)  # cash while out vs hold to reentry
            ev["whipsaw"]=u-i<20
        events[name].append(ev)
    for i in dcross:
        add("D",i,dup)
        if slope(e21,i)<0 and slope(e50,i)<0:add("D_slope",i,dup)
        if closes[i]<e21[i] and closes[i]<e50[i]:add("D_price",i,dup)
    for i in wcross:add("W",i,wup)
    both=[]
    for i in dcross:
        near=[w for w in wcross if abs(w-i)<=20]
        if near:both.append(max(i,near[0]))
    for w in wcross:
        near=[i for i in dcross if abs(i-w)<=20]
        if near:both.append(max(w,near[0]))
    for i in sorted(set(both)):
        add("BOTH",i,sorted(dup+wup))
        if closes[i]<e50[i]:add("BOTH_price",i,sorted(dup+wup))
    # curvature, decluster 20d per name/signal
    last={}
    for i in range(80,n):
        s21=slope(e21,i);s21_old=slope(e21,i-10);s50=slope(e50,i);s50_old=slope(e50,i-20)
        spread=(e21[i]/e50[i]-1)*100
        spread_max=max((e21[j]/e50[j]-1)*100 for j in range(i-20,i))
        sigs={}
        sigs["CURVE21"]=s21_old and s21_old>0 and s21<=0 and closes[i]>e50[i] and e21[i]>e50[i]
        sigs["FLAT50"]=s50_old and s50_old>0 and s50<=0.5*s50_old and s50<=0.05 and e21[i]>e50[i]
        sigs["NARROW"]=spread>0 and spread_max>0.5 and spread<=0.5*spread_max
        sigs["CURVE_COMBO"]=sigs["CURVE21"] and sigs["NARROW"]
        for name,on in sigs.items():
            if on and i-last.get(name,-999)>=20:
                last[name]=i
                ev=dict(ticker=t,date=str(dates[i]),price=round(closes[i],2),**outcome(i))
                nxt=[c for c in dcross if c>i]
                ev["days_to_cross"]=nxt[0]-i if nxt and nxt[0]-i<=120 else None
                ev["cross_within_60"]=bool(nxt and nxt[0]-i<=60)
                events[name].append(ev)
    # weekly curvature mapped to daily index
    lastw={}
    for j in range(70,len(wdates)):
        def wslope(a,j,k=2):return (a[j]/a[j-k]-1)*100/k
        s21=wslope(we21,j);s21_old=wslope(we21,j-2)
        spread=(we21[j]/we50[j]-1)*100
        spread_max=max((we21[x]/we50[x]-1)*100 for x in range(j-4,j))
        sigs={"W_CURVE21":s21_old>0 and s21<=0 and we21[j]>we50[j],
              "W_NARROW":spread>0 and spread_max>0.5 and spread<=0.5*spread_max}
        for name,on in sigs.items():
            if on and j-lastw.get(name,-999)>=4:
                lastw[name]=j;i=widx[wdates[j]]
                ev=dict(ticker=t,date=str(dates[i]),price=round(closes[i],2),**outcome(i))
                nxt=[c for c in wcross if c>i]
                ev["days_to_cross"]=nxt[0]-i if nxt and nxt[0]-i<=120 else None
                ev["cross_within_60"]=bool(nxt and nxt[0]-i<=60)
                events[name].append(ev)
    if t in ("IREN","CRWV"):
        cases[t]={"daily_crosses":[dict(date=str(dates[i]),price=round(closes[i],2),**outcome(i)) for i in dcross],
                  "weekly_crosses":[dict(date=str(dates[i]),price=round(closes[i],2),**outcome(i)) for i in wcross],
                  "both":[dict(date=str(dates[i]),price=round(closes[i],2),**outcome(i)) for i in sorted(set(both))],
                  "max_close":round(max(closes),2),"max_date":str(dates[closes.index(max(closes))])}
def agg(evs):
    r={"n":len(evs)}
    for h in (20,60,120):
        v=[e[f"ret{h}"] for e in evs if e.get(f"ret{h}") is not None]
        if v:r[f"ret{h}"]={"n":len(v),"mean":round(statistics.mean(v),2),"median":round(statistics.median(v),2),
                           "exit_win_pct":round(100*sum(1 for x in v if x<0)/len(v),1)}
    for h in (60,120):
        v=[e[f"maxdd{h}"] for e in evs if e.get(f"maxdd{h}") is not None]
        if v:r[f"maxdd{h}_median"]=round(statistics.median(v),2)
    cyc=[e for e in evs if "cycle_vs_hold_pp" in e]
    if cyc:
        v=[e["cycle_vs_hold_pp"] for e in cyc]
        r["cycle"]={"n":len(v),"mean_pp":round(statistics.mean(v),2),"median_pp":round(statistics.median(v),2),
                    "win_pct":round(100*sum(1 for x in v if x>0)/len(v),1),
                    "median_days_out":statistics.median([e["days_out"] for e in cyc]),
                    "whipsaw_pct":round(100*sum(1 for e in cyc if e["whipsaw"])/len(cyc),1)}
    if evs and "cross_within_60" in evs[0]:
        r["cross_within_60_pct"]=round(100*sum(1 for e in evs if e["cross_within_60"])/len(evs),1)
        lead=[e["days_to_cross"] for e in evs if e["days_to_cross"] is not None]
        if lead:r["median_lead_days"]=statistics.median(lead)
    return r
summary={k:agg(v) for k,v in sorted(events.items())}
# exploratory slices (not pre-registered): cross after big run-up, as in Ani IREN-at-42 case
for base in ("D","W","BOTH","CURVE21","CURVE_COMBO"):
    evs=events.get(base,[])
    for thr in (50,100):
        sub=[e for e in evs if e.get("prior_ret120") is not None and e["prior_ret120"]>=thr]
        if sub: summary[f"{base}_runup{thr}"]=agg(sub)
out={"loaded":len(data),"failures":fail,"summary":summary,"cases":cases}
json.dump(out,open("/home/hatch/workspace/stock-system/test-138/results.json","w"),indent=1)
print(json.dumps(summary,indent=1));print(json.dumps(cases,indent=1))
