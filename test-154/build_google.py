# 30-year daily bars to one compact table (names that were ever liquid). Quality checks only, no results.
import glob,os,numpy as np,pandas as pd,json
D="/home/claude/work/ext/fulifeng_Temporal_Relational_Stock_Ranking/data/google_finance"
cal=None; keep={}; bad=0; twice=0; START="1994-01-01"
for f in sorted(glob.glob(D+"/*.csv")):
    ex,rest=os.path.basename(f)[:-8].split("_",1)
    try: x=pd.read_csv(f,dtype={1:"float32",2:"float32",3:"float32",4:"float32",5:"float64"})
    except Exception: bad+=1; continue
    if len(x)<200 or x.shape[1]!=6: bad+=1; continue
    x.columns=["date","o","h","l","c","v"]; x["date"]=x.date.str[:10]; x=x[(x.date>=START)&(x.c>0)].drop_duplicates("date")
    if len(x)<200: continue
    dv=(x.c*x.v).rolling(20,min_periods=15).median().max()
    if not dv>=20e6: continue
    if rest in keep:
        twice+=1
        if len(x)<=len(keep[rest][1]): continue
    keep[rest]=(ex,x.set_index("date").astype("float32"))
names=sorted(keep); days=sorted(set().union(*(set(keep[n][1].index) for n in names)))
n_day=pd.Series(0,index=days)
for n in names: n_day[keep[n][1].index]+=1
print(bad,"unreadable or short;",twice,"on two exchanges;",len(names),"ever liquid;",len(days),"dates")
smooth=n_day.rolling(21,center=True,min_periods=1).median(); good=n_day>=0.5*smooth; print("odd dates dropped",int((~good).sum()),list(n_day.index[~good])[:8]); days=list(n_day.index[good])
at={d:i for i,d in enumerate(days)}
A={k:np.full((len(days),len(names)),np.nan,"float32") for k in "ohlcv"}
for j,n in enumerate(names):
    x=keep[n][1]; x=x[x.index.isin(at)]; i=[at[d] for d in x.index]
    for k in "ohlcv": A[k][i,j]=x[k].to_numpy()
    keep[n]=(keep[n][0],None)
np.savez_compressed("google.npz",days=np.array(days),names=np.array(names),ex=np.array([keep[n][0] for n in names]),**A)
o,c,v=A["o"],A["c"],A["v"]; yr=np.array([int(d[:4]) for d in days])
print("year  names trading, with an open, open outside low-high")
for y in range(1994,2018):
    m=yr==y; ok=np.isfinite(c[m]); op=ok&(o[m]>0); out=op&((o[m]<A["l"][m]*0.9999)|(o[m]>A["h"][m]*1.0001))
    print(y,int(ok.sum(1).mean()),f"{op.sum()/ok.sum():.3f}",f"{out.sum()/max(op.sum(),1):.5f}")
