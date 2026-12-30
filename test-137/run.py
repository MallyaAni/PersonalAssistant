#!/usr/bin/env python3
"""Test #137 bull-exit early warning. See ../test-137-registration.md"""
import json,urllib.request,datetime,statistics,collections,os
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
        if c is None: continue
        out[datetime.datetime.fromtimestamp(ts,ET).date()]=c
    return out
g=json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
GRADES={r["ticker"] for r in g["daily_grades"]}
ed=json.load(open(f"{GOAL}/data/earnings_dates.json"))
UNIVERSE=sorted(GRADES|set(ed)|{"QQQ"})
data={}; failures=[]
def load(t):
    try: return t,fetch(t)
    except Exception as e: return t,None
with ThreadPoolExecutor(max_workers=8) as ex:
    for t,d in ex.map(load,UNIVERSE):
        if d and len(d)>300: data[t]=d
        else: failures.append(t)
IDX={}
for sym,code in [("VIX","%5EVIX"),("VIX3M","%5EVIX3M"),("VIX9D","%5EVIX9D")]:
    try: IDX[sym]=fetch(code)
    except Exception as e: IDX[sym]={}; print(sym,"fail",e)
print("universe",len(UNIVERSE),"loaded",len(data),"fail",failures)
for k,v in IDX.items(): print(k,len(v),min(v) if v else None,max(v) if v else None)

def series(d):
    dates=sorted(d); closes=[d[x] for x in dates]
    ema={}
    for span in (9,21,50,200):
        e=None;k=2/(span+1); arr=[]
        for c in closes:
            e=c if e is None else c*k+e*(1-k); arr.append(e)
        ema[span]=arr
    return dates,closes,ema
S={t:series(d) for t,d in data.items()}
# VIX aligned to QQQ dates
qdates,qcloses,qema=S["QQQ"]; qidx={d:i for i,d in enumerate(qdates)}
def aligned(idx):
    out=[]; last=None
    for d in qdates:
        if d in idx: last=idx[d]
        out.append(last)
    return out
VIX=aligned(IDX["VIX"]); VIX3M=aligned(IDX["VIX3M"]); VIX9D=aligned(IDX["VIX9D"])
vema=[]; e=None
for v in VIX:
    if v is None: vema.append(None); continue
    k=2/22; e=v if e is None else v*k+e*(1-k); vema.append(e)
# breadth per QQQ date: % universe >EMA50 / >EMA21 (names with >=60 bars)
breadth50={}; breadth21={}
pos={t:{d:i for i,d in enumerate(S[t][0])} for t in data if t!="QQQ"}
for d in qdates:
    a=b=n=0
    for t,p in pos.items():
        i=p.get(d)
        if i is None or i<60: continue
        n+=1; c=S[t][1][i]
        if c>S[t][2][50][i]: a+=1
        if c>S[t][2][21][i]: b+=1
    if n>=30: breadth50[d]=a/n*100; breadth21[d]=b/n*100

def slope(arr,i,n):
    if i-n<0 or arr[i-n] in (None,0): return None
    return (arr[i]/arr[i-n]-1)*100/n  # %/day
def ema_signals(closes,ema,i):
    if i<70: return {}
    c=closes[i]; s={}
    sl21=slope(ema[21],i,5); sl21_old=slope(ema[21],i-20,5)
    s["E1_flatten"]=bool(sl21 is not None and sl21_old and sl21>0 and sl21<0.5*sl21_old)
    sl9=slope(ema[9],i,5)
    s["E2_curve_neg"]=bool(sl9 is not None and sl9<0 and c>ema[50][i])
    s["E3_stack_break"]=bool(ema[9][i]<ema[21][i] and ema[9][i-5]>=ema[21][i-5] and c>ema[50][i])
    dist=(c/ema[21][i]-1)*100
    dist_max=max((closes[j]/ema[21][j]-1)*100 for j in range(i-20,i))
    s["E4_dist_compress"]=bool(0<=dist<=1 and dist_max>3)
    sl50=slope(ema[50],i,10)
    s["E5_slope50_flat"]=bool(sl50 is not None and sl50<=0 and c>ema[50][i])
    s["_dist21"]=dist; s["_slope21"]=sl21; s["_slope9"]=sl9
    return s
def vix_signals(i):
    if VIX[i] is None or VIX3M[i] is None or i<15: return {}
    ratio=VIX[i]/VIX3M[i]; s={}
    s["V1_contango_flat"]=bool(0.95<=ratio<1.0)
    s["V2_flip"]=bool(ratio>=1.0 and VIX[i-5] is not None and VIX3M[i-5] and VIX[i-5]/VIX3M[i-5]<1.0)
    roc5=(VIX[i]/VIX[i-5]-1)*100 if VIX[i-5] else None
    roc10=(VIX[i]/VIX[i-10]-1)*100 if VIX[i-10] else None
    s["V3_vix_roc"]=bool((roc5 is not None and roc5>=20) or (roc10 is not None and roc10>=30))
    s["V4_vix_ema"]=bool(vema[i] and VIX[i]>vema[i] and roc5 is not None and roc5>0)
    s["V5_front_steepen"]=bool(VIX9D[i] and VIX9D[i]/VIX[i]>=1.0)
    s["_ratio"]=ratio; s["_roc5"]=roc5
    return s
def breadth_signals(d,i):
    s={}; b=breadth50.get(d)
    if b is None: return s
    d10=qdates[i-10] if i>=10 else None
    b10=breadth50.get(d10) if d10 else None
    s["B1_breadth_fall"]=bool(b10 is not None and b-b10<=-10)
    s["B2_breadth_low"]=bool(b<55)
    s["_breadth50"]=b
    return s
def combos(es,vs,bs):
    E123=any(es.get(k) for k in ("E1_flatten","E2_curve_neg","E3_stack_break"))
    Eany=any(v for k,v in es.items() if k.startswith("E"))
    V123=any(vs.get(k) for k in ("V1_contango_flat","V2_flip","V3_vix_roc"))
    Vany=any(v for k,v in vs.items() if k.startswith("V"))
    Bany=any(v for k,v in bs.items() if k.startswith("B"))
    return {"EMA_only":E123,"VIX_only":V123,"BREADTH_only":Bany,
      "C1_ema_vix":bool(E123 and V123),
      "C2_ema_vix_breadth":bool(E123 and V123 and Bany),
      "C3_hard_flip":bool(es.get("E3_stack_break") and vs.get("V2_flip")),
      "C4_broad":bool(Eany and Vany and Bany)}
def outcome(closes,i):
    c=closes[i]; out={}
    for h in (10,20):
        fut=closes[i+1:i+1+h]
        if len(fut)<h: out[h]=None; continue
        out[h]=dict(ret=(fut[-1]/c-1)*100, mindd=(min(fut)/c-1)*100,
                    corr5=min(fut)/c-1<=-0.05, corr10=min(fut)/c-1<=-0.10)
    # days to -5 within 20
    d5=None
    for j in range(1,21):
        if i+j<len(closes) and closes[i+j]/c-1<=-0.05: d5=j; break
    out["days_to_5"]=d5
    return out

def collect(series_name,closes,ema,dates,bull_mask):
    """bull_mask: list bool per index. Returns episodes per signal."""
    eps=collections.defaultdict(list); raw=collections.Counter(); last={}
    base=[]
    for i,d in enumerate(dates):
        if not bull_mask[i] or i<70 or i+20>=len(closes): continue
        qi=qidx.get(d)
        if qi is None: continue
        es=ema_signals(closes,ema,i); vs=vix_signals(qi); bs=breadth_signals(d,qi)
        if not vs: continue
        sigs={**{k:v for k,v in es.items() if k.startswith("E")},
              **{k:v for k,v in vs.items() if k.startswith("V")},
              **{k:v for k,v in bs.items() if k.startswith("B")},
              **combos(es,vs,bs),
              "CTRL_price_below21":closes[i]<ema[21][i]}
        oc=outcome(closes,i)
        base.append((d,oc))
        for name,on in sigs.items():
            if not on: continue
            raw[name]+=1
            if name in last and i-last[name]<20: continue
            last[name]=i
            eps[name].append(dict(series=series_name,day=str(d),year=d.year,
                ret10=oc[10]["ret"],mindd10=oc[10]["mindd"],corr5_10=oc[10]["corr5"],
                ret20=oc[20]["ret"],mindd20=oc[20]["mindd"],corr10_20=oc[20]["corr10"],
                corr5_20=oc[20]["corr5"],days_to_5=oc["days_to_5"],
                vix=VIX[qi],ratio=vs.get("_ratio"),breadth50=bs.get("_breadth50")))
    return eps,raw,base

# QQQ bull mask
qbull=[]
for i,d in enumerate(qdates):
    if i<210: qbull.append(False); continue
    hi60=max(qcloses[i-60:i]); dd=qcloses[i]/hi60-1
    qbull.append(bool(qcloses[i]>qema[50][i] and qcloses[i]>qema[200][i] and dd>-0.05))
qeps,qraw,qbase=collect("QQQ",qcloses,qema,qdates,qbull)
# pooled
peps=collections.defaultdict(list); praw=collections.Counter(); pbase=[]
for t in sorted(data):
    if t=="QQQ": continue
    dates,closes,ema=S[t]
    mask=[]
    for i,d in enumerate(dates):
        qi=qidx.get(d)
        mask.append(bool(qi is not None and qbull[qi] and i>=60 and closes[i]>ema[50][i]))
    e,r,b=collect(t,closes,ema,dates,mask)
    for k,v in e.items(): peps[k].extend(v)
    praw.update(r); pbase.extend(b)

def agg(eps):
    if not eps: return dict(n=0)
    def mean(k): return round(statistics.mean(e[k] for e in eps),2)
    def med(k): return round(statistics.median(e[k] for e in eps),2)
    def rate(k): return round(sum(e[k] for e in eps)/len(eps)*100,1)
    fp=[e for e in eps if not e["corr5_10"]]
    return dict(n=len(eps),days=len(set(e["day"] for e in eps)),
      corr5_10_rate=rate("corr5_10"),corr5_20_rate=rate("corr5_20"),
      corr10_20_rate=rate("corr10_20"),
      mean_ret10=mean("ret10"),med_ret10=med("ret10"),mean_ret20=mean("ret20"),
      mean_mindd10=mean("mindd10"),mean_mindd20=mean("mindd20"),
      exit_benefit10_pp=round(-statistics.mean(e["ret10"] for e in eps)-0.05,3),
      exit_benefit20_pp=round(-statistics.mean(e["ret20"] for e in eps)-0.05,3),
      trim25_benefit10_pp=round((-statistics.mean(e["ret10"] for e in eps)-0.05)/4,3),
      fp_rate=round(len(fp)/len(eps)*100,1),
      fp_forgone10_mean=round(statistics.mean(e["ret10"] for e in fp),2) if fp else None,
      fp_forgone20_mean=round(statistics.mean(e["ret20"] for e in fp),2) if fp else None,
      med_days_to_5=statistics.median([e["days_to_5"] for e in eps if e["days_to_5"]]) if any(e["days_to_5"] for e in eps) else None)
def base_agg(base):
    eps=[dict(ret10=o[10]["ret"],mindd10=o[10]["mindd"],corr5_10=o[10]["corr5"],
              ret20=o[20]["ret"],mindd20=o[20]["mindd"],corr10_20=o[20]["corr10"],
              corr5_20=o[20]["corr5"],days_to_5=o["days_to_5"],day=str(d))
         for d,o in base if o[10] and o[20]]
    return agg(eps)
res=dict(universe=len(data),failures=failures,
  qqq_span=[str(qdates[0]),str(qdates[-1])],qqq_bull_days=sum(qbull),
  vix9d_days=sum(1 for v in IDX["VIX9D"].values()),
  qqq_base=base_agg(qbase),pooled_base=base_agg(pbase),
  qqq={},pooled={},qqq_by_year={},episodes_qqq={},episodes_pooled_counts={})
for name in sorted(set(qeps)|set(peps)):
    res["qqq"][name]=dict(raw_days=qraw.get(name,0),**agg(qeps.get(name,[])))
    res["pooled"][name]=dict(raw_days=praw.get(name,0),**agg(peps.get(name,[])))
    res["episodes_qqq"][name]=qeps.get(name,[])
    res["episodes_pooled_counts"][name]=len(peps.get(name,[]))
    yrs={}
    for y in sorted(set(e["year"] for e in qeps.get(name,[]))):
        yrs[str(y)]=agg([e for e in qeps[name] if e["year"]==y])
    if yrs: res["qqq_by_year"][name]=yrs
here=os.path.dirname(os.path.abspath(__file__))
json.dump(res,open(os.path.join(here,"results.json"),"w"),indent=1)
def show(scope,name,a):
    if not a.get("n"): print(scope,name,"n=0 raw",a.get("raw_days")); return
    print(f"{scope} {name:22s} n={a['n']:4d} days={a['days']:4d} corr5/10={a['corr5_10_rate']:5.1f}% corr10/20={a['corr10_20_rate']:5.1f}% ret10={a['mean_ret10']:+.2f} ret20={a['mean_ret20']:+.2f} exitBen10={a['exit_benefit10_pp']:+.3f}pp exitBen20={a['exit_benefit20_pp']:+.3f}pp FP={a['fp_rate']}% fpForgone10={a['fp_forgone10_mean']}")
print("QQQ span",res["qqq_span"],"bull days",res["qqq_bull_days"])
show("QQQ","BASE_all_bull",res["qqq_base"]); show("POOL","BASE_all_bull",res["pooled_base"])
for name in sorted(res["qqq"]): show("QQQ",name,res["qqq"][name])
for name in sorted(res["pooled"]): show("POOL",name,res["pooled"][name])
for name in ("C1_ema_vix","C2_ema_vix_breadth","C3_hard_flip","EMA_only","VIX_only"):
    print(name,"by year",{y:(v.get("n"),v.get("corr5_10_rate"),v.get("exit_benefit10_pp")) for y,v in res["qqq_by_year"].get(name,{}).items()})
