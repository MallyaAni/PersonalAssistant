#!/usr/bin/env python3
"""Test #134 ATR/sigma/beta-normalized VWAP extension. Pre-registered
../test-134-registration.md. Shadow/backtest only; no live change."""
import json, urllib.request, datetime, statistics, collections, os, math
from concurrent.futures import ThreadPoolExecutor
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
THR=[0.5,1.0,1.5,2.0]
def fetch(t,i,r):
    u=f"https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval={i}&range={r}&includePrePost=false"
    req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
    res=json.load(urllib.request.urlopen(req,timeout=25))["chart"]["result"][0]
    q=res["indicators"]["quote"][0]; bars=[]
    for ts,o,h,l,c,v in zip(res["timestamp"],q["open"],q["high"],q["low"],q["close"],q["volume"]):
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
ed=json.load(open(f"{GOAL}/data/earnings_dates.json"))
UNIVERSE=sorted(set(GRADES)|set(ed)|{"QQQ"})
print("universe",len(UNIVERSE),"board",len(GRADES),flush=True)
def load(t):
    intra,daily=fetch(t,"5m","60d"),fetch(t,"1d","1y")
    days=collections.defaultdict(list)
    for b in intra:
        if datetime.time(9,30)<=b["dt"].time()<datetime.time(16,0): days[b["dt"].date()].append(b)
    days={d:bs for d,bs in days.items() if bs and bs[-1]["dt"].time()>=datetime.time(15,55)}
    rv_day={}
    for d,bs in days.items():
        cum=vol=0; ss=0.0; prev=None
        for b in bs:
            cum+=(b["h"]+b["l"]+b["c"])/3*b["v"]; vol+=b["v"]
            b["vwap"]=cum/vol; b["ext"]=b["c"]/b["vwap"]-1; b["cumvol"]=vol
            if prev: ss+=(math.log(b["c"]/prev))**2
            prev=b["c"]
        rv_day[d]=math.sqrt(ss) if ss>0 else None
    dclose={b["dt"].date():b for b in daily}; ddates=sorted(dclose)
    ema={}
    for span in (9,21):
        e=None; k=2/(span+1)
        for d in ddates:
            c=dclose[d]["c"]; e=c if e is None else c*k+e*(1-k); ema.setdefault(d,{})[span]=e
    # daily log returns by date
    lret={}
    for i in range(1,len(ddates)):
        lret[ddates[i]]=math.log(dclose[ddates[i]]["c"]/dclose[ddates[i-1]]["c"])
    return t,dict(days=days,dclose=dclose,ddates=ddates,ema=ema,rv_day=rv_day,lret=lret)
data={}; failures=[]
with ThreadPoolExecutor(max_workers=8) as ex:
    for fut in [ex.submit(load,t) for t in UNIVERSE]:
        try:
            t,d=fut.result(); data[t]=d
        except Exception as e: failures.append(str(e))
print("loaded",len(data),"failures",len(failures),failures[:5],flush=True)
def prior(t,day): return [d for d in data[t]["ddates"] if d<day]
def fwd(t,day,price):
    fut=[d for d in data[t]["ddates"] if d>day]; out={}
    for name,k in (("plus1",1),("plus5",5)):
        if len(fut)>=k: out[name]=data[t]["dclose"][fut[k-1]]["c"]/price-1
    return out
def norms(t,day,pc):
    """point-in-time vol/beta normalizers as of prior close"""
    pr=prior(t,day)
    # ATR14 simple mean TR
    trs=[]
    for i in range(max(1,len(pr)-14),len(pr)):
        b=data[t]["dclose"][pr[i]]; p=data[t]["dclose"][pr[i-1]]["c"]
        trs.append(max(b["h"]-b["l"],abs(b["h"]-p),abs(b["l"]-p)))
    atr_pct=statistics.mean(trs)/pc if trs else None
    rets=[data[t]["lret"][d] for d in pr[-20:] if d in data[t]["lret"]]
    sigma=statistics.pstdev(rets) if len(rets)>=10 else None
    rvs=[data[t]["rv_day"][d] for d in sorted(data[t]["rv_day"]) if d<day and data[t]["rv_day"][d]][-20:]
    rv=statistics.mean(rvs) if rvs else None
    beta=None
    if t!="QQQ" and "QQQ" in data:
        pairs=[(data["QQQ"]["lret"][d],data[t]["lret"][d]) for d in pr[-60:]
               if d in data[t]["lret"] and d in data["QQQ"]["lret"]]
        if len(pairs)>=40:
            mx=statistics.mean(x for x,y in pairs); my=statistics.mean(y for x,y in pairs)
            den=sum((x-mx)**2 for x,y in pairs)
            if den>0: beta=sum((x-mx)*(y-my) for x,y in pairs)/den
    return atr_pct,sigma,rv,beta
def qqq_at(day,mins):
    cand=[b for b in data.get("QQQ",{}).get("days",{}).get(day,[])
          if b["dt"].hour*60+b["dt"].minute<=mins]
    return cand[-1] if cand else None
def basket_ext(t,day,minutes):
    vals=[]
    for p in PEERS.get(t,[]):
        cand=[b for b in data.get(p,{}).get("days",{}).get(day,[])
              if b["dt"].hour*60+b["dt"].minute<=minutes]
        if cand: vals.append(cand[-1]["ext"])
    return statistics.mean(vals) if vals else None
def basket_dayret(t,day,minutes):
    vals=[]
    for p in PEERS.get(t,[]):
        pr=prior(p,day)
        cand=[b for b in data.get(p,{}).get("days",{}).get(day,[])
              if b["dt"].hour*60+b["dt"].minute<=minutes]
        if pr and cand: vals.append(cand[-1]["c"]/data[p]["dclose"][pr[-1]]["c"]-1)
    return statistics.mean(vals) if vals else None
events=collections.defaultdict(list)
def add(scen,t,day,bar,kind,ctx,extra=None):
    pc,hi20,lo20,atr_pct,sigma,rv,beta=ctx
    f=fwd(t,day,bar["c"]); mins=bar["dt"].hour*60+bar["dt"].minute
    qb=qqq_at(day,mins); q=fwd("QQQ",day,qb["c"]) if qb else {}
    vals={}; bvals={}
    for hz,r in f.items():
        vals[hz]=r-0.001 if kind=="buy" else (-0.125*r if kind=="trim" else r)
        if beta is not None and hz in q:
            adj=r-beta*q[hz]
            bvals[hz]=adj-0.001 if kind=="buy" else (-0.125*adj if kind=="trim" else adj)
    pr=prior(t,day); pd=pr[-1]
    e9=data[t]["ema"][pd][9]; e21=data[t]["ema"][pd][21]
    trend="UP" if pc>e21 and pc>e9 else ("DOWN" if pc<e21 else "MIXED")
    fut=[d for d in data[t]["ddates"] if d>day][:5]
    bounce=max((data[t]["dclose"][d]["h"]/bar["c"]-1 for d in fut),default=None)
    dd=min((data[t]["dclose"][d]["l"]/bar["c"]-1 for d in fut),default=None)
    ev=dict(ticker=t,board=t in GRADES,day=str(day),time=bar["dt"].strftime("%H:%M"),
        price=round(bar["c"],2),kind=kind,trend=trend,grade=GRADES.get(t,"-"),
        ext_pct=round(bar["ext"]*100,3),
        atr_pct=round(atr_pct*100,3) if atr_pct else None,
        ext_atr=round(bar["ext"]/atr_pct,3) if atr_pct else None,
        ext_sigma=round(bar["ext"]/sigma,3) if sigma else None,
        ext_rv=round(bar["ext"]/rv,3) if rv else None,
        beta=round(beta,3) if beta is not None else None,
        beta_adj_ext_pct=round((bar["ext"]-beta*qb["ext"])*100,3) if (beta is not None and qb) else None,
        gap_pct=round((data[t]["days"][day][0]["o"]/pc-1)*100,3),
        gap_atr=round((data[t]["days"][day][0]["o"]/pc-1)/atr_pct,3) if atr_pct else None,
        ret5_pct=round((pc/data[t]["dclose"][pr[-6]]["c"]-1)*100,2) if len(pr)>=6 else None,
        ret20_pct=round((pc/data[t]["dclose"][pr[-21]]["c"]-1)*100,2) if len(pr)>=21 else None,
        dist_support_pct=round((bar["c"]/lo20-1)*100,2),
        dist_support_atr=round((bar["c"]/lo20-1)/atr_pct,2) if atr_pct else None,
        dist_ceiling_pct=round((bar["c"]/hi20-1)*100,2),
        bounce5=bounce,dd5=dd,fwd=vals,beta_fwd=bvals,hold_fwd=f,qqq_fwd=q)
    if extra: ev.update(extra)
    events[scen].append(ev)
for t in sorted(data):
    if t=="QQQ": continue
    for day,bs in sorted(data[t]["days"].items()):
        pr=prior(t,day)
        if len(pr)<25: continue
        pc=data[t]["dclose"][pr[-1]]["c"]; ema9=data[t]["ema"][pr[-1]][9]
        hi20=max(data[t]["dclose"][d]["c"] for d in pr[-20:])
        lo20=min(data[t]["dclose"][d]["c"] for d in pr[-20:])
        lo_prev=data[t]["dclose"][pr[-1]]["l"]; hi_prev=data[t]["dclose"][pr[-1]]["h"]
        avgvol=statistics.mean(data[t]["dclose"][d]["v"] for d in pr[-20:])
        atr_pct,sigma,rv,beta=norms(t,day,pc)
        if not atr_pct: continue
        ctx=(pc,hi20,lo20,atr_pct,sigma,rv,beta)
        def pace(b):
            mins=b["dt"].hour*60+b["dt"].minute-570
            return b["cumvol"]/(avgvol*max(mins,15)/390) if avgvol else 0
        A=lambda scen,bar,kind,extra=None: add(scen,t,day,bar,kind,ctx,extra)
        # A raw + ATR variants
        i=next((i for i,b in enumerate(bs) if b["ext"]>=0.03 and b["c"]>=0.98*hi20),None)
        if i is not None: A("A_raw3",bs[i],"trim")
        for T in THR:
            i=next((i for i,b in enumerate(bs) if b["ext"]/atr_pct>=T and b["c"]>=0.98*hi20),None)
            if i is not None: A(f"A_atr{T}",bs[i],"trim")
        # B board gated + pooled, raw flush -2% and ATR flush
        def b_event(flush_pred):
            si=next((i for i,b in enumerate(bs) if flush_pred(b)),None)
            if si is None: return None
            ri=next((i for i in range(si+1,len(bs)) if bs[i]["c"]>bs[i]["vwap"]),None)
            if ri is None: return None
            ei=next((i for i in range(ri,len(bs)) if bs[i]["c"]>ema9),None)
            if ei is None: return None
            lows=[b["l"] for b in bs[si:ri+1]]
            higher=len(lows)>2 and min(lows[1:])>lows[0] if lows else False
            return ei,si,higher
        for label,pred in [("raw2",lambda b:b["ext"]<=-0.02)]+[(f"atr{T}",(lambda T:lambda b:b["ext"]/atr_pct<=-T)(T)) for T in THR]:
            r=b_event(pred)
            if r:
                ei,si,higher=r
                extra=dict(flush_ext_atr=round(bs[si]["ext"]/atr_pct,2),flush_ext_pct=round(bs[si]["ext"]*100,2))
                A(f"B_all_{label}",bs[ei],"buy",extra)
                if GRADES.get(t) in ("A","A+") and higher:
                    be=basket_ext(t,day,bs[ei]["dt"].hour*60+bs[ei]["dt"].minute)
                    if be is not None and be>=0: A(f"B_{label}",bs[ei],"buy",extra)
        # C board + pooled lagger vs QQQ
        ret20=pc/data[t]["dclose"][pr[-21]]["c"]-1
        if GRADES.get(t)=="B":
            peer=[]
            for p in PEERS.get(t,[]):
                pp=prior(p,day)
                if len(pp)>=21: peer.append(data[p]["dclose"][pp[-1]]["c"]/data[p]["dclose"][pp[-21]]["c"]-1)
            if peer and ret20<statistics.mean(peer):
                i=next((i for i,b in enumerate(bs) if b["c"]>hi_prev and b["ext"]>0 and pace(b)>1.2
                        and (basket_dayret(t,day,b["dt"].hour*60+b["dt"].minute) or -1)>0),None)
                if i is not None: A("C_catchup",bs[i],"buy")
        qpr=prior("QQQ",day)
        if len(qpr)>=21:
            qret20=data["QQQ"]["dclose"][qpr[-1]]["c"]/data["QQQ"]["dclose"][qpr[-21]]["c"]-1
            if ret20<qret20:
                def qday(b):
                    qb=qqq_at(day,b["dt"].hour*60+b["dt"].minute)
                    return qb["c"]/data["QQQ"]["dclose"][qpr[-1]]["c"]-1 if qb else -1
                i=next((i for i,b in enumerate(bs) if b["c"]>hi_prev and b["ext"]>0 and pace(b)>1.2 and qday(b)>0),None)
                if i is not None: A("C_all_lagger_qqq",bs[i],"buy")
        # F raw + ATR gap variants (+F* near low)
        gap=bs[0]["o"]/pc-1
        def f_event():
            return next((i for i,b in enumerate(bs) if i>0 and b["c"]>bs[0]["o"] and b["c"]>b["vwap"]),None)
        if gap<=-0.01:
            i=f_event()
            if i is not None:
                A("F_raw1",bs[i],"buy")
                if pc<=1.05*lo20 and pace(bs[i])>=1: A("Fstar_raw1",bs[i],"buy")
        for T in THR:
            if gap/atr_pct<=-T:
                i=f_event()
                if i is not None:
                    A(f"F_atr{T}",bs[i],"buy")
                    if pc<=1.05*lo20 and pace(bs[i])>=1: A(f"Fstar_atr{T}",bs[i],"buy")
        # G bull trap
        bi=next((i for i,b in enumerate(bs) if b["h"]>hi20),None)
        if bi is not None:
            i=next((i for i in range(bi+1,len(bs)) if bs[i]["c"]<hi20),None)
            if i is not None: A("G_bull_trap",bs[i],"trim")
        # H ceiling rejection x2
        touches=[i for i,b in enumerate(bs) if b["h"]>=0.995*hi20 and b["c"]<hi20]
        if len(touches)>=2 and touches[1]>touches[0]+2 and pace(bs[touches[1]])>1.2:
            A("H_ceiling_rejection2",bs[touches[1]],"trim")
        # O support loss
        if min(b["l"] for b in bs)<lo_prev:
            if bs[-1]["c"]>lo_prev: A("O_support_reclaimed",bs[-1],"hold")
            else: A("O_support_not_reclaimed",bs[-1],"trim")
def bin_signed(x,edges=(0.5,1,1.5,2)):
    if x is None: return "na"
    a=abs(x); s="-" if x<0 else "+"
    if a<edges[0]: return f"{s}<{edges[0]}"
    for lo,hi in zip(edges,edges[1:]):
        if lo<=a<hi: return f"{s}{lo}-{hi}"
    return f"{s}>={edges[-1]}"
def cell(evs):
    out={}
    for hz in ("plus1","plus5"):
        out[hz]=stats([e["fwd"][hz] for e in evs if hz in e["fwd"]])
        out[hz+"_beta_adj"]=stats([e["beta_fwd"][hz] for e in evs if hz in e["beta_fwd"]])
        out[hz+"_hold"]=stats([e["hold_fwd"][hz] for e in evs if hz in e["hold_fwd"]])
    return out
def diag(evs):
    def m(key):
        xs=[e[key] for e in evs if e.get(key) is not None]
        return round(statistics.mean(xs),2) if xs else None
    out=dict(n=len(evs),ret5=m("ret5_pct"),ret20=m("ret20_pct"),
        dist_support_pct=m("dist_support_pct"),dist_support_atr=m("dist_support_atr"),
        dist_ceiling_pct=m("dist_ceiling_pct"),ext_atr=m("ext_atr"),ext_pct=m("ext_pct"),
        gap_atr=m("gap_atr"),atr_pct=m("atr_pct"),beta=m("beta"),
        bounce5_pct=round(statistics.mean([e["bounce5"] for e in evs if e["bounce5"] is not None])*100,2) if evs else None,
        dd5_pct=round(statistics.mean([e["dd5"] for e in evs if e["dd5"] is not None])*100,2) if evs else None)
    for hz in ("plus1","plus5"):
        hs=[e["hold_fwd"][hz] for e in evs if hz in e["hold_fwd"]]
        out[f"bounce_rate_{hz}"]=round(sum(1 for x in hs if x>0)/len(hs)*100,1) if hs else None
        out[f"hold_mean_{hz}"]=round(statistics.mean(hs)*100,3) if hs else None
    return out
results=dict(test=134,generated=str(datetime.datetime.now(ET)),
  data="Yahoo 5m 60d + daily 1y; pooled expanded union board+earnings-log; grades lookahead proxy",
  universe_loaded=len(data),board=len(GRADES),failures=failures[:20],n_failures=len(failures),
  scenarios={})
for scen,evs in sorted(events.items()):
    entry=dict(n=len(evs),n_board=sum(1 for e in evs if e["board"]),
        pooled=cell(evs),board_only=cell([e for e in evs if e["board"]]),cells={})
    for dim,fn in [("trend",lambda e:e["trend"]),
                   ("ext_atr_bin",lambda e:bin_signed(e["ext_atr"])),
                   ("ext_sigma_bin",lambda e:bin_signed(e["ext_sigma"])),
                   ("ext_rv_bin",lambda e:bin_signed(e["ext_rv"])),
                   ("raw_ext_bin",lambda e:bin_signed(e["ext_pct"]/100,(0.01,0.02,0.03))),
                   ("beta_adj_ext_bin",lambda e:bin_signed((e["beta_adj_ext_pct"] or 0)/100,(0.01,0.02,0.03)) if e["beta_adj_ext_pct"] is not None else "na"),
                   ("trend_x_ext_atr_bin",lambda e:e["trend"]+"|"+bin_signed(e["ext_atr"]))]:
        groups=collections.defaultdict(list)
        for e in evs: groups[fn(e)].append(e)
        entry["cells"][dim]={k:cell(v) for k,v in sorted(groups.items())}
    if evs and evs[0]["kind"]=="trim":
        entry["downtrend_diag"]={tr:diag([e for e in evs if e["trend"]==tr])
                                 for tr in ("UP","MIXED","DOWN")}
    results["scenarios"][scen]=entry
    print(scen,"n=",len(evs),"board",entry["n_board"],
          json.dumps(entry["pooled"]["plus1"]),json.dumps(entry["pooled"]["plus5"]),
          "beta5",json.dumps(entry["pooled"]["plus5_beta_adj"]),flush=True)
out=os.path.join(os.path.dirname(__file__),"results.json")
json.dump(results,open(out,"w"),indent=1)
print("written",out)
