#!/usr/bin/env python3
"""Test #132 VWAP x trend. Pre-registered ../test-132-registration.md.
Shadow/backtest only; no live change. Grades = lookahead proxy."""
import json, urllib.request, datetime, statistics, collections, os, math
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")  # DST-correct; fixed UTC-5 dropped pre-Nov sessions (Claude Dec 29)
GOAL = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
BASKETS = {"builders":"IREN CRWV NBIS APLD CIFR WULF CORZ".split(),
 "memory":"MU SNDK WDC STX DRAM".split(),
 "chips":"NVDA AMD AVGO ARM TSM ASML LRCX AMAT KLAC".split(),
 "hyperscalers":"MSFT AAPL GOOGL META AMZN".split()}
PEERS={}
for ms in BASKETS.values():
    for m in ms: PEERS[m]=[x for x in ms if x!=m]
def fetch(t,i,r):
    u=f"https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval={i}&range={r}&includePrePost=false"
    req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
    r=json.load(urllib.request.urlopen(req,timeout=20))["chart"]["result"][0]
    q=r["indicators"]["quote"][0]; bars=[]
    for ts,o,h,l,c,v in zip(r["timestamp"],q["open"],q["high"],q["low"],q["close"],q["volume"]):
        if None in (o,h,l,c) or not v: continue
        bars.append(dict(dt=datetime.datetime.fromtimestamp(ts,ET),o=o,h=h,l=l,c=c,v=v))
    return bars
def stats(xs):
    if not xs: return dict(n=0)
    s=sorted(xs); k=max(0,int(0.1*len(s))-1)
    return dict(n=len(xs),mean=round(statistics.mean(xs)*100,3),
      median=round(statistics.median(xs)*100,3),
      win=round(sum(1 for x in xs if x>0)/len(xs)*100,1),
      worst_decile=round(s[k]*100,3))
g=json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
GRADES={r["ticker"]:r["grade"] for r in g["daily_grades"]}
data={}; failures=[]
for t in list(GRADES)+(["QQQ"] if "QQQ" not in GRADES else []):
    try: intra,daily=fetch(t,"5m","60d"),fetch(t,"1d","1y")
    except Exception as e: failures.append(f"{t}: {e}"); continue
    days=collections.defaultdict(list)
    for b in intra:
        if datetime.time(9,30)<=b["dt"].time()<datetime.time(16,0): days[b["dt"].date()].append(b)
    days={d:bs for d,bs in days.items() if bs[-1]["dt"].time()>=datetime.time(15,55)}
    for bs in days.values():
        cum=vol=0
        for b in bs:
            cum+=(b["h"]+b["l"]+b["c"])/3*b["v"]; vol+=b["v"]
            b["vwap"]=cum/vol; b["ext"]=b["c"]/b["vwap"]-1; b["cumvol"]=vol
    dclose={b["dt"].date():b for b in daily}; ddates=sorted(dclose)
    ema={}
    for span in (9,21):
        e=None; k=2/(span+1)
        for d in ddates:
            c=dclose[d]["c"]; e=c if e is None else c*k+e*(1-k); ema.setdefault(d,{})[span]=e
    # weekly closes (last close per ISO week), 10w EMA as of each date using completed weeks
    wk={}
    for d in ddates: wk[d.isocalendar()[:2]]=(d,dclose[d]["c"])
    weeks=sorted(wk.values()); wema={}; e=None; k=2/11
    wi=0
    for d in ddates:
        while wi<len(weeks) and weeks[wi][0]<d and weeks[wi][0].isocalendar()[:2]!=d.isocalendar()[:2]:
            c=weeks[wi][1]; e=c if e is None else c*k+e*(1-k); wi+=1
        wema[d]=e
    data[t]=dict(days=days,dclose=dclose,ddates=ddates,ema=ema,wema=wema)
    print(t,len(days),flush=True)
def prior(t,day): return [d for d in data[t]["ddates"] if d<day]
def fwd(t,day,price):
    fut=[d for d in data[t]["ddates"] if d>day]; out={}
    for name,k in (("plus1",1),("plus5",5)):
        if len(fut)>=k: out[name]=data[t]["dclose"][fut[k-1]]["c"]/price-1
    return out
def basket_dayret(t,day,minutes):
    vals=[]
    for p in PEERS.get(t,["QQQ"]):
        pr=prior(p,day); bs=data.get(p,{}).get("days",{}).get(day,[])
        cand=[b for b in bs if b["dt"].hour*60+b["dt"].minute<=minutes]
        if pr and cand: vals.append(cand[-1]["c"]/data[p]["dclose"][pr[-1]]["c"]-1)
    return statistics.mean(vals) if vals else None
def basket_ext(t,day,minutes):
    vals=[]
    for p in PEERS.get(t,["QQQ"]):
        bs=data.get(p,{}).get("days",{}).get(day,[])
        cand=[b for b in bs if b["dt"].hour*60+b["dt"].minute<=minutes]
        if cand: vals.append(cand[-1]["ext"])
    return statistics.mean(vals) if vals else None
def trend_feats(t,day,bar,pc,hi20,lo20):
    pr=prior(t,day); pd=pr[-1]
    e9=data[t]["ema"][pd][9]; e21=data[t]["ema"][pd][21]
    trend="UP" if pc>e21 and pc>e9 else ("DOWN" if pc<e21 else "MIXED")
    we=data[t]["wema"].get(pd)
    week="WEEK_UP" if we and pc>we else "WEEK_DOWN"
    # 20d log regression
    ys=[math.log(data[t]["dclose"][d]["c"]) for d in pr[-20:]]; xs=list(range(len(ys)))
    mx=statistics.mean(xs); my=statistics.mean(ys)
    slope=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sum((x-mx)**2 for x in xs)
    line=math.exp(my+slope*(len(ys)-1-mx))
    tl="TL_UP" if slope>0 and pc>line else "TL_DOWN"
    price=bar["c"]
    zone="NEAR_CEILING" if price>=0.98*hi20 else ("NEAR_SUPPORT" if price<=1.05*lo20 else "MID")
    # basket trend: mean peer ret20
    rets=[]
    for p in PEERS.get(t,["QQQ"]):
        pp=prior(p,day)
        if len(pp)>=21: rets.append(data[p]["dclose"][pp[-1]]["c"]/data[p]["dclose"][pp[-21]]["c"]-1)
    btrend="BASKET_TREND_UP" if rets and statistics.mean(rets)>0 else "BASKET_TREND_DOWN"
    mins=bar["dt"].hour*60+bar["dt"].minute
    bd=basket_dayret(t,day,mins)
    bday="BASKET_DAY_UP" if bd is not None and bd>0 else "BASKET_DAY_DOWN"
    above21=pc>e21
    if above21 and bday=="BASKET_DAY_UP": syscell="ABOVE21+BASKET_UP"
    elif not above21: syscell="BELOW21"
    else: syscell="ABOVE21+BASKET_DOWN"
    full="FULL_SYSTEM_UP" if trend=="UP" and week=="WEEK_UP" and btrend=="BASKET_TREND_UP" else "NOT_FULL_UP"
    return dict(trend=trend,week=week,tl=tl,zone=zone,btrend=btrend,bday=bday,
                syscell=syscell,full=full,grade=GRADES.get(t,"?"))
events=collections.defaultdict(list)
def add(scen,t,day,bar,kind,pc,hi20,lo20):
    f=fwd(t,day,bar["c"]); vals={}
    for hz,r in f.items():
        vals[hz]=r-0.001 if kind=="buy" else (-0.125*r if kind=="trim" else r)
    # QQQ matched + random-time (11:00 same ticker-day) controls, raw hold returns
    q={}; mins=bar["dt"].hour*60+bar["dt"].minute
    if "QQQ" in data:
        cand=[b for b in data["QQQ"]["days"].get(day,[]) if b["dt"].hour*60+b["dt"].minute<=mins]
        if cand: q=fwd("QQQ",day,cand[-1]["c"])
    cand11=[b for b in data[t]["days"].get(day,[]) if b["dt"].hour*60+b["dt"].minute<=660]
    rnd=fwd(t,day,cand11[-1]["c"]) if cand11 else {}
    ev=dict(ticker=t,day=str(day),time=bar["dt"].strftime("%H:%M"),price=round(bar["c"],2),
        ext_pct=round(bar["ext"]*100,2),kind=kind,fwd=vals,hold_fwd=f,qqq_fwd=q,rnd_fwd=rnd)
    ev.update(trend_feats(t,day,bar,pc,hi20,lo20))
    events[scen].append(ev)
for t in data:
    if t not in GRADES: continue
    for day,bs in sorted(data[t]["days"].items()):
        pr=prior(t,day)
        if len(pr)<21: continue
        pc=data[t]["dclose"][pr[-1]]["c"]; ema=data[t]["ema"][pr[-1]][9]
        hi20=max(data[t]["dclose"][d]["c"] for d in pr[-20:])
        lo20=min(data[t]["dclose"][d]["c"] for d in pr[-20:])
        lo_prev=data[t]["dclose"][pr[-1]]["l"]; hi_prev=data[t]["dclose"][pr[-1]]["h"]
        avgvol=statistics.mean(data[t]["dclose"][d]["v"] for d in pr[-20:])
        def pace(b):
            mins=b["dt"].hour*60+b["dt"].minute-570
            return b["cumvol"]/(avgvol*max(mins,15)/390) if avgvol else 0
        A=lambda scen,bar,kind: add(scen,t,day,bar,kind,pc,hi20,lo20)
        i=next((i for i,b in enumerate(bs) if b["ext"]>=0.03 and b["c"]>=0.98*hi20),None)
        if i is not None: A("A_extended_trim",bs[i],"trim")
        if GRADES[t] in ("A","A+"):
            si=next((i for i,b in enumerate(bs) if b["ext"]<=-0.02),None)
            if si is not None:
                ri=next((i for i in range(si+1,len(bs)) if bs[i]["c"]>bs[i]["vwap"]),None)
                if ri is not None:
                    A("B2_flush_vwap_reclaim",bs[ri],"buy")
                    ei=next((i for i in range(ri,len(bs)) if bs[i]["c"]>ema),None)
                    lows=[b["l"] for b in bs[si:ri+1]]
                    higher=len(lows)>2 and min(lows[1:])>lows[0] if lows else False
                    be=basket_ext(t,day,bs[ei]["dt"].hour*60+bs[ei]["dt"].minute) if ei else None
                    if ei is not None and higher and be is not None and be>=0:
                        A("B_flush_reclaim",bs[ei],"buy")
        if GRADES[t]=="B":
            ret20=pc/data[t]["dclose"][pr[-21]]["c"]-1; peer=[]
            for p in PEERS.get(t,[]):
                pp=prior(p,day)
                if len(pp)>=21: peer.append(data[p]["dclose"][pp[-1]]["c"]/data[p]["dclose"][pp[-21]]["c"]-1)
            if peer and ret20<statistics.mean(peer):
                i=next((i for i,b in enumerate(bs) if b["c"]>hi_prev and b["ext"]>0 and pace(b)>1.2
                        and (basket_dayret(t,day,b["dt"].hour*60+b["dt"].minute) or -1)>0),None)
                if i is not None: A("C_catchup_breakout",bs[i],"buy")
                i=next((i for i,b in enumerate(bs) if b["c"]>hi20 and b["ext"]>0 and pace(b)>1.2
                        and (basket_dayret(t,day,b["dt"].hour*60+b["dt"].minute) or -1)>0),None)
                if i is not None: A("C2_catchup_ceiling_break",bs[i],"buy")
        if bs[0]["o"]/pc-1>=0.01:
            i=next((i for i,b in enumerate(bs[:6]) if b["c"]<ema and b["c"]<bs[0]["o"]),None)
            if i is not None: A("E_gapup_fade_proxy",bs[i],"trim")
        if bs[0]["o"]/pc-1<=-0.01:
            i=next((i for i,b in enumerate(bs) if i>0 and b["c"]>bs[0]["o"] and b["c"]>b["vwap"]),None)
            if i is not None: A("F_gapdown_reclaim",bs[i],"buy")
        bi=next((i for i,b in enumerate(bs) if b["h"]>hi20),None)
        if bi is not None:
            i=next((i for i in range(bi+1,len(bs)) if bs[i]["c"]<hi20),None)
            if i is not None: A("G_bull_trap",bs[i],"trim")
        touches=[i for i,b in enumerate(bs) if b["h"]>=0.995*hi20 and b["c"]<hi20]
        if len(touches)>=2 and touches[1]>touches[0]+2 and pace(bs[touches[1]])>1.2:
            A("H_ceiling_rejection2",bs[touches[1]],"trim")
        cand=[b for b in bs if b["dt"].hour*60+b["dt"].minute<=660]
        if cand:
            b=cand[-1]; mine=b["c"]/pc-1; theirs=basket_dayret(t,day,660)
            if theirs is not None and mine-theirs>=0.02: A("I_divergence_strength",b,"hold")
            if theirs is not None and mine-theirs<=-0.02: A("I_divergence_weakness",b,"trim")
        for i,b in enumerate(bs):
            if i<6: continue
            if b["v"]>=3*statistics.mean(x["v"] for x in bs[:i]) and b["l"]<=min(x["l"] for x in bs[:i]):
                ri=next((j for j in range(i+1,len(bs)) if bs[j]["c"]>bs[j]["vwap"]),None)
                if ri is not None: A("N_climax_low_reclaim",bs[ri],"buy")
                break
        for i,b in enumerate(bs):
            if i<6: continue
            if b["v"]>=3*statistics.mean(x["v"] for x in bs[:i]) and b["h"]>=max(x["h"] for x in bs[:i]):
                fi=next((j for j in range(i+1,len(bs)) if bs[j]["c"]<bs[j]["vwap"]),None)
                if fi is not None: A("N_climax_high_fade",bs[fi],"trim")
                break
        if min(b["l"] for b in bs)<lo_prev:
            if bs[-1]["c"]>lo_prev: A("O_support_loss_reclaimed",bs[-1],"hold")
            else: A("O_support_loss_not_reclaimed",bs[-1],"trim")
        c10=[b for b in bs if b["dt"].hour*60+b["dt"].minute<=600]
        c12=[b for b in bs if b["dt"].hour*60+b["dt"].minute<=720]
        if c10 and c12:
            b=c12[-1]
            if 0<=b["ext"]<=0.01 and b["vwap"]>c10[-1]["vwap"] and b["c"]>pc:
                A("R_quiet_drift",b,"buy")
# D/J rotation by destination trend cell
seq=[]
for a in events["A_extended_trim"]:
    for d in events["B_flush_reclaim"]+events["C_catchup_breakout"]:
        if (a["day"]==d["day"] and d["time"]>a["time"]) or \
           (d["day"]>a["day"] and (datetime.date.fromisoformat(d["day"])-datetime.date.fromisoformat(a["day"])).days<=3):
            vals={}
            for hz in ("plus1","plus5"):
                if hz in d["fwd"] and hz in a["hold_fwd"]:
                    vals[hz]=0.125*(d["fwd"][hz]-a["hold_fwd"][hz])
            if vals:
                e=dict(d); e["fwd"]=vals; e["src"]=a["ticker"]
                events["J_leader_to_lagger" if d["ticker"] in PEERS.get(a["ticker"],[]) else "D_rotation"].append(e)
            break
DIMS=["trend","week","tl","zone","btrend","bday","syscell","full","grade"]
def cell(evs):
    out={}
    for hz in ("plus1","plus5"):
        out[hz]=stats([e["fwd"][hz] for e in evs if hz in e["fwd"]])
        exc=[e["fwd"][hz]-e["qqq_fwd"][hz] for e in evs if hz in e["fwd"] and hz in e.get("qqq_fwd",{})]
        out[hz+"_excess_vs_qqq"]=stats(exc)
    out["rnd11_plus1"]=stats([e["rnd_fwd"]["plus1"] for e in evs if "plus1" in e.get("rnd_fwd",{})])
    return out
results=dict(test=132,generated=str(datetime.datetime.now(ET)),
  data="Yahoo 5m 60d + daily 1y; grades lookahead proxy; trendline/zone proxies labeled",
  universe=len([t for t in data if t in GRADES]),failures=failures,scenarios={})
for scen,evs in sorted(events.items()):
    entry=dict(n=len(evs),all=cell(evs),cells={})
    for dim in DIMS:
        groups=collections.defaultdict(list)
        for e in evs: groups[e[dim]].append(e)
        entry["cells"][dim]={k:cell(v) for k,v in sorted(groups.items())}
    results["scenarios"][scen]=entry
    print(scen,"n=",len(evs),json.dumps(entry["all"]["plus1"]),json.dumps(entry["all"]["plus5"]))
    for dim in ("trend","syscell","full"):
        for k,v in entry["cells"][dim].items():
            print("  ",dim,k,json.dumps(v["plus1"]),json.dumps(v["plus5"]))
out=os.path.join(os.path.dirname(__file__),"results.json")
json.dump(results,open(out,"w"),indent=1)
print("written",out)
