#!/usr/bin/env python3
"""Test #149 scorer, locked at registration before signal joined to returns.
Input rows csv[.gz]: date,ticker,sic,beta,vol,size,mom,ret60,insiders
Cohorts: every third sorted date from the first. Flag: insiders>=2.
"""
import argparse, json
import numpy as np, pandas as pd
COST=0.20; BAR_T=2.4; BAR_SIZE=0.90; STOP_T=0.5
def matched(d, extra=()):
    x=d.dropna(subset=["beta","vol","ret60",*extra])
    y=100*x.ret60.clip(-1,2.0)
    X=[np.ones(len(x)),x.beta,x.vol,x.beta*x.vol,*(x[c] for c in extra)]
    X=np.column_stack([np.asarray(c,float) for c in X])
    X[:,1:]=(X[:,1:]-X[:,1:].mean(0))/X[:,1:].std(0)
    return y-X@np.linalg.lstsq(X,y.to_numpy(),rcond=None)[0]
def stat(x):
    x=np.asarray(x,float)
    if len(x)<2: return {"dates":len(x),"mean":float(x.mean()) if len(x) else None,"t":None}
    m,se=x.mean(),x.std(ddof=1)/np.sqrt(len(x))
    return {"dates":len(x),"mean":float(m),"se":float(se),"t":float(m/se),
            "low90":float(m-1.645*se),"high90":float(m+1.645*se)}
def cohorts(rows):
    dates=sorted(rows.date.unique())[::3]
    return [(d,rows[rows.date==d]) for d in dates]
def series(rows,cost=COST,extra=(),drop_best=False):
    out=[]; best=None
    for day,d in cohorts(rows):
        if d.ret60.notna().sum()<50: continue
        e=matched(d,extra); dd=d.loc[e.index]
        flag=dd.insiders>=2
        if flag.sum()<1: continue
        vals=e[flag]
        if drop_best and len(vals)>1:
            vals=vals.drop(vals.idxmax()) if day==best[0] else vals
        out.append((day,float(vals.mean()-e.mean()-cost),int(flag.sum()),len(dd)))
    return out
def main():
    a=argparse.ArgumentParser(); a.add_argument("rows"); a.add_argument("--stage",choices=["1","final"],default="1")
    a.add_argument("--out",default="results-stage-1.json"); a=a.parse_args()
    rows=pd.read_csv(a.rows,dtype={"sic":str,"ticker":str})
    s=series(rows); net=[x[1] for x in s]; r=stat(net)
    # best flagged stock-cohort overall, for bar 6
    contrib=[]
    for day,d in cohorts(rows):
        if d.ret60.notna().sum()<50: continue
        e=matched(d); dd=d.loc[e.index]; f=dd.insiders>=2
        if f.sum(): contrib.append((day,e[f].idxmax(),float(e[f].max())))
    bday=max(contrib,key=lambda z:z[2])[0]
    s2=[]
    for day,d in cohorts(rows):
        if d.ret60.notna().sum()<50: continue
        e=matched(d); dd=d.loc[e.index]; f=dd.insiders>=2
        if not f.sum(): continue
        vals=e[f]
        if day==bday and len(vals)>1: vals=vals.drop(vals.idxmax())
        s2.append(float(vals.mean()-e.mean()-COST))
    rng=np.random.default_rng(149); noise=[]
    pre=[]
    for day,d in cohorts(rows):
        if d.ret60.notna().sum()<50: continue
        e=matched(d); dd=d.loc[e.index]; k=int((dd.insiders>=2).sum())
        if k: pre.append((e.to_numpy(),k))
    for _ in range(1000):
        vals=[float(v[rng.choice(len(v),k,replace=False)].mean()-v.mean()-COST) for v,k in pre]
        noise.append(stat(vals)["t"])
    cut=len(net)//2
    r.update(flagged_per_cohort=float(np.mean([x[2] for x in s])),
             names_per_cohort=float(np.mean([x[3] for x in s])),
             halves=[stat(net[:cut]),stat(net[cut:])],
             cost_2p5x=stat([x[1]-1.5*COST for x in s]),
             size_mom_matched=stat([x[1] for x in series(rows,extra=("size","mom"))]),
             without_best=stat(s2),
             noise_t_p99=float(np.quantile(noise,0.99)),
             cohorts=[{"date":str(d),"net":n,"flagged":f,"names":m} for d,n,f,m in s])
    if a.stage=="1":
        r["outcome"]="CLOSED" if (r["t"] is not None and r["t"]<STOP_T) else "GOES TO STAGE 2"
    else:
        bars={"t":r["t"]>=BAR_T,"size":r["mean"]>=BAR_SIZE,
              "halves":all(h["mean"]>0 for h in r["halves"]),
              "flagged10":r["flagged_per_cohort"]>=10,
              "size_mom":r["size_mom_matched"]["mean"]>0,
              "without_best":r["without_best"]["mean"]>0}
        r["bars"]=bars
        r["outcome"]="PASS" if all(bars.values()) else ("FAIL: no useful edge" if r["high90"]<BAR_SIZE else "FAIL: not proven")
    json.dump(r,open(a.out,"w"),indent=1)
    print(f"{r['outcome']}: {r['mean']:+.2f}pp/60 t {r['t']:+.2f} cohorts {r['dates']} flagged/cohort {r['flagged_per_cohort']:.1f}")
if __name__=="__main__": main()
