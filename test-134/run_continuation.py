#!/usr/bin/env python3
"""Test #134 continuation risk addendum. Pre-registered in
../test-134-registration.md. Shadow only."""
import json, urllib.request, datetime, statistics, collections, os, math
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")  # DST-correct; fixed UTC-5 dropped pre-Nov sessions (Claude Dec 29)
GOAL="/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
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
            b["vwap"]=cum/vol; b["ext"]=b["c"]/b["vwap"]-1; b["cumvol"]=vol
    dclose={b["dt"].date():b for b in daily}; ddates=sorted(dclose)
    ema={}
    for span in (9,21):
        e=None; k=2/(span+1)
        for d in ddates:
            c=dclose[d]["c"]; e=c if e is None else c*k+e*(1-k); ema.setdefault(d,{})[span]=e
    return t,dict(days=days,dclose=dclose,ddates=ddates,ema=ema)
data={}; failures=[]
with ThreadPoolExecutor(max_workers=8) as ex:
    for fut in [ex.submit(load,t) for t in UNIVERSE]:
        try:
            t,d=fut.result(); data[t]=d
        except Exception as e: failures.append(str(e))
print("loaded",len(data),"fail",len(failures),flush=True)
def prior(t,day): return [d for d in data[t]["ddates"] if d<day]
def pctile(xs,p):
    if not xs: return None
    s=sorted(xs); return round(s[min(len(s)-1,int(p*len(s)))]*100,2)
def agg(evs):
    if not evs: return dict(n=0)
    def rate(k): return round(sum(1 for e in evs if e[k])/len(evs)*100,1)
    def mean(k):
        xs=[e[k] for e in evs if e[k] is not None]
        return round(statistics.mean(xs)*100,3) if xs else None
    def med(k):
        xs=[e[k] for e in evs if e[k] is not None]
        return round(statistics.median(xs)*100,3) if xs else None
    return dict(n=len(evs),
      p_run_1atr_intraday=rate("run1_intra"),p_run_2atr_intraday=rate("run2_intra"),
      p_run_1atr_5d_before_revert=rate("run1_5d"),p_run_2atr_5d_before_revert=rate("run2_5d"),
      mae_intra_mean=mean("mae_intra"),mae_intra_p90=pctile([e["mae_intra"] for e in evs],0.9),
      mae_5d_mean=mean("mae_5d"),mae_5d_median=med("mae_5d"),mae_5d_p90=pctile([e["mae_5d"] for e in evs],0.9),
      mfe_5d_mean=mean("mfe_5d"),
      all_at_once_benefit5=mean("benefit_all"),staged_benefit5=mean("benefit_staged"),
      reentry_vwap_benefit5=mean("reentry_vwap5"),reentry_vwap_rate=rate("reentry_vwap_fired"),
      reentry_pullback_benefit5=mean("reentry_pb5"),reentry_pullback_rate=rate("reentry_pb_fired"),
      hold5_mean=mean("hold5"))
events=collections.defaultdict(list)
for t in sorted(data):
    if t=="QQQ": continue
    for day,bs in sorted(data[t]["days"].items()):
        pr=prior(t,day)
        if len(pr)<25: continue
        pc=data[t]["dclose"][pr[-1]]["c"]
        hi20=max(data[t]["dclose"][d]["c"] for d in pr[-20:])
        lo_prev=data[t]["dclose"][pr[-1]]["l"]
        avgvol=statistics.mean(data[t]["dclose"][d]["v"] for d in pr[-20:])
        trs=[]
        for i in range(max(1,len(pr)-14),len(pr)):
            b=data[t]["dclose"][pr[i]]; p=data[t]["dclose"][pr[i-1]]["c"]
            trs.append(max(b["h"]-b["l"],abs(b["h"]-p),abs(b["l"]-p)))
        atr_pct=statistics.mean(trs)/pc
        atr_abs=atr_pct*pc
        e9=data[t]["ema"][pr[-1]][9]; e21=data[t]["ema"][pr[-1]][21]
        trend="UP" if pc>e21 and pc>e9 else ("DOWN" if pc<e21 else "MIXED")
        def pace(b):
            mins=b["dt"].hour*60+b["dt"].minute-570
            return b["cumvol"]/(avgvol*max(mins,15)/390) if avgvol else 0
        trig={}
        i=next((i for i,b in enumerate(bs) if b["ext"]>=0.03 and b["c"]>=0.98*hi20),None)
        if i is not None: trig["A_raw3"]=i
        i=next((i for i,b in enumerate(bs) if b["ext"]/atr_pct>=0.5 and b["c"]>=0.98*hi20),None)
        if i is not None: trig["A_atr0.5"]=i
        bi=next((i for i,b in enumerate(bs) if b["h"]>hi20),None)
        if bi is not None:
            i=next((i for i in range(bi+1,len(bs)) if bs[i]["c"]<hi20),None)
            if i is not None: trig["G_bull_trap"]=i
        touches=[i for i,b in enumerate(bs) if b["h"]>=0.995*hi20 and b["c"]<hi20]
        if len(touches)>=2 and touches[1]>touches[0]+2 and pace(bs[touches[1]])>1.2:
            trig["H_ceiling_rejection2"]=touches[1]
        if min(b["l"] for b in bs)<lo_prev and bs[-1]["c"]<=lo_prev:
            trig["O_support_not_reclaimed"]=len(bs)-1
        fut=[d for d in data[t]["ddates"] if d>day]
        if len(fut)<5: continue
        for scen,i in trig.items():
            bar=bs[i]; p0=bar["c"]; vwap0=bar["vwap"]
            rest=bs[i+1:]
            mae_intra=max([b["h"]/p0-1 for b in rest],default=0.0)
            # path: intraday rest bars then daily closes/highs next 5
            run1_5d=run2_5d=False; reverted=False
            # intraday: revert = close <= vwap0
            for b in rest:
                if not reverted:
                    if b["h"]>=p0+1*atr_abs: run1_5d=True
                    if b["h"]>=p0+2*atr_abs: run2_5d=True
                    if b["c"]<=vwap0: reverted=True
            for d in fut[:5]:
                db=data[t]["dclose"][d]
                if not reverted:
                    if db["h"]>=p0+1*atr_abs: run1_5d=True
                    if db["h"]>=p0+2*atr_abs: run2_5d=True
                    if db["c"]<=vwap0: reverted=True
            mae_5d=max([mae_intra]+[data[t]["dclose"][d]["h"]/p0-1 for d in fut[:5]])
            mfe_5d=min([min([b["l"]/p0-1 for b in rest],default=0.0)]+
                       [data[t]["dclose"][d]["l"]/p0-1 for d in fut[:5]])
            close5=data[t]["dclose"][fut[4]]["c"]; hold5=close5/p0-1
            benefit_all=-0.125*hold5-0.0005*0.125
            # staged: half now, half at +0.5ATR intraday/next close or +5 close
            p2=None
            for b in rest:
                if b["h"]>=p0+0.5*atr_abs: p2=p0+0.5*atr_abs; break
            if p2 is None:
                c1=data[t]["dclose"][fut[0]]["c"]
                p2=c1  # +1 session close leg (pre-registered whichever first; intraday checked first)
            # benefit vs holding sleeve to close5: sold fractions avoid hold return from sale price
            benefit_staged=0.125*(0.5*(1-close5/p0)+0.5*(1-close5/p2))-0.0005*0.125
            # re-entry: first daily close <= vwap0 within 5, or intraday/daily low <= p0-0.5ATR
            def reentry(price_pred,low_pred):
                # returns benefit vs cash to close5 on sleeve, fired bool
                for b in rest:
                    if low_pred(b["l"]):
                        rp=b["l"] if low_pred.__name__=="pb" else b["c"]
                        return 0.125*(close5/rp-1)-0.0005*0.125,True
                for d in fut[:5]:
                    db=data[t]["dclose"][d]
                    if price_pred(db):
                        rp=db["l"] if low_pred.__name__=="pb" else db["c"]
                        return 0.125*(close5/rp-1)-0.0005*0.125,True
                return 0.0,False
            def vw(db): return db["c"]<=vwap0
            def pb(x): return x<=p0-0.5*atr_abs
            rv,rvf=reentry(vw,lambda x: False)
            # pullback uses lows
            rp=None
            for b in rest:
                if b["l"]<=p0-0.5*atr_abs: rp=p0-0.5*atr_abs; break
            if rp is None:
                for d in fut[:5]:
                    if data[t]["dclose"][d]["l"]<=p0-0.5*atr_abs: rp=p0-0.5*atr_abs; break
            rpb=0.125*(close5/rp-1)-0.0005*0.125 if rp else 0.0
            ext_atr=bar["ext"]/atr_pct
            bucket="<0.5" if ext_atr<0.5 else ("0.5-1" if ext_atr<1 else ">=1")
            events[scen].append(dict(ticker=t,day=str(day),trend=trend,bucket=bucket,
                ext_atr=round(ext_atr,2),ext_pct=round(bar["ext"]*100,2),atr_pct=round(atr_pct*100,2),
                run1_intra=mae_intra>=atr_pct,run2_intra=mae_intra>=2*atr_pct,
                run1_5d=run1_5d,run2_5d=run2_5d,mae_intra=mae_intra,mae_5d=mae_5d,mfe_5d=mfe_5d,
                benefit_all=benefit_all,benefit_staged=benefit_staged,
                reentry_vwap5=rv,reentry_vwap_fired=rvf,
                reentry_pb5=rpb,reentry_pb_fired=rp is not None,hold5=hold5))
results=dict(test="134-continuation",generated=str(datetime.datetime.now(ET)),
  universe_loaded=len(data),failures=len(failures),scenarios={})
for scen,evs in sorted(events.items()):
    entry=dict(all=agg(evs),by_bucket={},by_trend={},by_trend_bucket={})
    for dim in ("bucket","trend"):
        groups=collections.defaultdict(list)
        for e in evs: groups[e[dim]].append(e)
        entry["by_"+dim]={k:agg(v) for k,v in sorted(groups.items())}
    groups=collections.defaultdict(list)
    for e in evs: groups[e["trend"]+"|"+e["bucket"]].append(e)
    entry["by_trend_bucket"]={k:agg(v) for k,v in sorted(groups.items()) if len(v)>=5}
    results["scenarios"][scen]=entry
    print(scen,json.dumps(entry["all"]))
    print(" bucket",json.dumps(entry["by_bucket"]))
    print(" trend",json.dumps(entry["by_trend"]))
out=os.path.join(os.path.dirname(__file__),"continuation-results.json")
json.dump(results,open(out,"w"),indent=1); print("written",out)
