#!/usr/bin/env python3
"""Independent recheck of #177 combo/piece1: raw Spearman (no cleaning),
simple weekly best-fifth books. Separate code path from run177.py money/order."""
import gzip, json, os, sys
import numpy as np, pandas as pd
from scipy.stats import spearmanr
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.join(HERE,"..")
sys.path[:0]=[os.path.join(ROOT,d) for d in ("test-171","test-172","test-169","test-160","test-158","test-155","test-151","test-145","test-170","test-165","test-162")]
import figures as fg, grade_model as gm, per_share as ps, business as biz, space as s
place=s.place; W=os.path.expanduser("~/test-177-work")
def yahoo(p):
    d=json.load(gzip.open(p,"rt"))["chart"]["result"][0]
    ts=pd.to_datetime(d["timestamp"],unit="s",utc=True).tz_convert("America/New_York").normalize().tz_localize(None)
    q=d["indicators"]["quote"][0]; adj=d["indicators"].get("adjclose",[{}])[0].get("adjclose",q["close"])
    sp=[(pd.Timestamp(v["date"],unit="s",tz="UTC").tz_convert("America/New_York").normalize().tz_localize(None),v["numerator"]/v["denominator"]) for v in (d.get("events",{}).get("splits",{}) or {}).values()]
    return pd.DataFrame({"close":q["close"],"adj":adj,"vol":q["volume"]},index=ts),sp
names=open(os.path.join(HERE,"names.txt")).read().split(); frames={}; splits={}
for t in names:
    p=os.path.join(W,"answers",t+".json.gz")
    if os.path.exists(p):
        try:
            f,sp=yahoo(p)
            if len(f)>250: frames[t]=f[~f.index.duplicated()]; splits[t]=sp
        except Exception: pass
days=pd.DatetimeIndex(sorted(set().union(*[set(f.index) for f in frames.values()])))
days=days[days>=pd.Timestamp("2016-07-01")]; cols=sorted(frames)
close=pd.DataFrame({t:frames[t]["close"].reindex(days) for t in cols})
adj=pd.DataFrame({t:frames[t]["adj"].reindex(days) for t in cols})
vol=pd.DataFrame({t:frames[t]["vol"].reindex(days) for t in cols})
dollar=(close*vol).rolling(20,min_periods=15).median()
swing=np.log(adj.where(adj>0)).diff().rolling(60,min_periods=40).std()
d=fg.from_sec(os.path.join(W,"filings.csv.gz"),os.path.join(W,"ciks-used.csv")); d=d[d.symbol.isin(cols)]
F,_=gm.raw_table(d,splits); M1,M4=ps.by_filing(F),biz.by_filing(F)
assert (F.known>=F.end).all()
start=int(np.searchsorted(days.values,np.datetime64("2017-04-01")))
rows=[]
for i in range(start,len(days)-62,5):
    elig=[j for j in range(len(cols)) if 2e6<=dollar.iloc[i,j]<=20e6 and close.iloc[i,j]>=5 and np.isfinite(adj.iloc[i,j]) and np.isfinite(swing.iloc[i,j])]
    if len(elig)<200: continue
    nm=[cols[j] for j in elig]; day=days[i]
    k1,k4=fg.latest(M1,day,nm),fg.latest(M4,day,nm)
    assert (k1.known.dropna()<=day).all() and (k4.known.dropna()<=day).all(), "future filing used"
    price=close.iloc[i].to_numpy()[elig]
    z1=np.column_stack([place(k1["free a share level"].to_numpy(float)/price if n=="cash flow level" else k1[n].to_numpy(float)) for n in ps.LEVEL])
    p1=place(np.where(np.isfinite(z1).sum(1)>=3,np.nanmean(np.where(np.isfinite(z1),z1,np.nan),1),np.nan))
    z4=np.column_stack([place(k4[n].to_numpy(float)) for n in biz.LEVEL])
    p4=place(np.where(np.isfinite(z4).sum(1)>=3,np.nanmean(np.where(np.isfinite(z4),z4,np.nan),1),np.nan))
    combo=np.where(np.isfinite(p1)&np.isfinite(p4),(p1+p4)/2,np.nan)
    rows.append((i,elig,p1,combo))
print(f"recheck dates {len(rows)} {days[rows[0][0]].date()}..{days[rows[-1][0]].date()}")
for label,si in (("piece1",2),("combo",3)):
    for h in (20,60):
        v=[]
        for i,elig,p1,combo in rows:
            x=(p1,combo)[si-2]; y=(adj.iloc[i+1+h].to_numpy()[elig]/adj.iloc[i+1].to_numpy()[elig]-1)
            ok=np.isfinite(x)&np.isfinite(y)
            v.append(spearmanr(x[ok],y[ok]).statistic if ok.sum()>60 else np.nan)
        v=np.array(v); half=len(v)//2
        print(f"{label} {h}: raw order {np.nanmean(v):+.4f} halves {np.nanmean(v[:half]):+.3f} {np.nanmean(v[half:]):+.3f}")
