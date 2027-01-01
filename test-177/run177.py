#!/usr/bin/env python3
"""Test #177 runner (amendment 2027-01-01). One run, no live change.
Data: ~/test-177-work/{answers/*.json.gz, filings.csv.gz, ciks-used.csv} + QQQ Yahoo.
Scores: piece1 per-share level, piece4 business level, combo (equal places),
chart learned score (frozen weights), avoid weekly downtrend among jumpy.
"""
import gzip, json, os, sys, urllib.request, urllib.parse
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.join(HERE,"..")
sys.path[:0]=[os.path.join(ROOT,d) for d in ("test-171","test-172","test-175","test-169","test-160","test-158","test-155","test-151","test-145","test-170","test-173","test-174","test-165","test-162")]
import figures as fg, grade_model as gm, per_share as ps, business as biz, analyst as an, space as s
place, zero = s.place, s.zero
W=os.path.expanduser("~/test-177-work")

def yahoo(path):
    d=json.load(gzip.open(path,"rt"))["chart"]["result"][0]
    ts=pd.to_datetime(d["timestamp"],unit="s",utc=True).tz_convert("America/New_York").normalize().tz_localize(None)
    q=d["indicators"]["quote"][0]; adj=d["indicators"].get("adjclose",[{}])[0].get("adjclose",q["close"])
    splits=[]
    for v in (d.get("events",{}).get("splits",{}) or {}).values():
        splits.append((pd.Timestamp(v["date"],unit="s",tz="UTC").tz_convert("America/New_York").normalize().tz_localize(None), v["numerator"]/v["denominator"]))
    return pd.DataFrame({"close":q["close"],"adj":adj,"vol":q["volume"]},index=ts), splits

def main():
    names=open(os.path.join(HERE,"names.txt")).read().split()
    frames={}; splits={}
    for t in names:
        p=os.path.join(W,"answers",t+".json.gz")
        if os.path.exists(p):
            try:
                f,sp=yahoo(p)
                if len(f)>250: frames[t]=f[~f.index.duplicated()]; splits[t]=sp
            except Exception as e: print("bad",t,e)
    print(f"prices: {len(frames)} of {len(names)} (rest not on Yahoo / too short)")
    days=sorted(set().union(*[set(f.index) for f in frames.values()]))
    days=pd.DatetimeIndex([d for d in days if d>=pd.Timestamp("2016-07-01")])
    cols=sorted(frames)
    close=pd.DataFrame({t:frames[t]["close"].reindex(days) for t in cols})
    adj=pd.DataFrame({t:frames[t]["adj"].reindex(days) for t in cols})
    vol=pd.DataFrame({t:frames[t]["vol"].reindex(days) for t in cols})
    # QQQ
    qp=os.path.join(W,"QQQ.json.gz")
    if not os.path.exists(qp):
        url="https://query2.finance.yahoo.com/v8/finance/chart/QQQ?interval=1d&period1=1467331200&period2=1798675200&events=div%2Csplits"
        body=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=30).read()
        with gzip.open(qp,"wb") as fh: fh.write(body)
    qf,_=yahoo(qp); qqq=qf["adj"].reindex(days).ffill()
    logp=np.log(adj.where(adj>0)).to_numpy(float)
    rets=np.diff(logp,axis=0,prepend=logp[:1])
    swing=pd.DataFrame(rets,index=days,columns=cols).rolling(60,min_periods=40).std().to_numpy()
    dollar=(close*vol).rolling(20,min_periods=15).median()
    # filings exact
    d=fg.from_sec(os.path.join(W,"filings.csv.gz"), os.path.join(W,"ciks-used.csv"))
    d=d[d.symbol.isin(cols)]
    F,sic=gm.raw_table(d,splits)
    M1=ps.by_filing(F); M4=biz.by_filing(F)
    print(f"filings rows {len(F)}, companies {F.symbol.nunique()}")
    weights=json.load(open(os.path.join(ROOT,"test-175","weights-by-year.json")))
    feats=weights["features"]
    # weekly formation: every 5th session from first >=2017-04-01, need i+61 < len
    start=int(np.searchsorted(days.values,np.datetime64("2017-04-01")))
    idx=list(range(start,len(days)-62,5))
    dates=[]
    first=np.array([int(np.argmax(np.isfinite(logp[:,j]))) if np.isfinite(logp[:,j]).any() else 10**9 for j in range(len(cols))])
    for i in idx:
        elig=np.where((dollar.iloc[i].to_numpy()>=2e6)&(dollar.iloc[i].to_numpy()<=20e6)&(close.iloc[i].to_numpy()>=5)&np.isfinite(adj.iloc[i].to_numpy())&np.isfinite(swing[i]))[0]
        if len(elig)<200: continue
        nm=[cols[j] for j in elig]; day=days[i]
        k1=fg.latest(M1,day,nm); k4=fg.latest(M4,day,nm); kf=fg.latest(F,day,nm)
        price=close.iloc[i].to_numpy()[elig]
        # piece1 level measures (places)
        raw1={}
        for name in ps.LEVEL:
            raw1[name]=(k1["free a share level"].to_numpy(float)/price if name=="cash flow level" else k1[name].to_numpy(float))
        z1=np.column_stack([place(raw1[n]) for n in ps.LEVEL])
        piece1=place(np.where(np.isfinite(z1).sum(1)>=3,np.nanmean(np.where(np.isfinite(z1),z1,np.nan),1),np.nan))
        raw4={n:k4[n].to_numpy(float) for n in biz.LEVEL}
        z4=np.column_stack([place(raw4[n]) for n in biz.LEVEL])
        piece4=place(np.where(np.isfinite(z4).sum(1)>=3,np.nanmean(np.where(np.isfinite(z4),z4,np.nan),1),np.nan))
        combo=place(np.where(np.isfinite(piece1)&np.isfinite(piece4),(piece1+piece4)/2,np.nan))
        # chart learned
        dd={"raw_swing":swing[i][elig]}
        for fr,(step,use,need) in an.FRAMES.items():
            v=an.frame(logp,first,i,elig,swing[i][elig],step,use,need)
            for q in (*an.LINES,*an.EARLY): dd[f"{fr} {q}"]=place(v[q])
            if fr=="week": g50=v["g50"]
        r=np.diff(logp,axis=0,prepend=logp[:1])
        dd["range shrinking"]=place(-np.log(np.maximum(r[i-9:i+1][:,elig].std(0),1e-6)/swing[i][elig]))
        X=np.column_stack([zero(dd[k]) for k in feats])
        w=weights["weights"].get(str(day.year)) or weights["weights"][max(weights["weights"])]
        chart=place(X@np.array(w))
        jumpy=swing[i][elig]>=np.nanquantile(swing[i][elig],2/3)
        avoid=np.where(jumpy,place(np.where(jumpy,g50,np.nan)),np.nan)
        dates.append(dict(i=i,day=str(day.date()),elig=elig,piece1=piece1,piece4=piece4,combo=combo,chart=chart,avoid=avoid,
                          swing=swing[i][elig],sector=np.array([fg.sector(x) for x in sic.reindex(nm).fillna("9999")]),
                          cap=np.log(np.where(price*kf.shares.to_numpy(float)>0,price*kf.shares.to_numpy(float),np.nan))))
    print(f"formation dates {len(dates)} {dates[0]['day']}..{dates[-1]['day']}, median companies {int(np.median([len(d['elig']) for d in dates]))}")
    # forward answers, cleaned
    def answer(d,h):
        i,n=d["i"],d["elig"]
        y=np.expm1(logp[i+1+h][n]-logp[i+1][n])/d["swing"]
        ok=np.isfinite(y)
        yy=np.full(len(n),np.nan)
        if ok.sum()>60:
            fake={"beta":np.zeros(ok.sum()),"size":zero(place(d["cap"][ok])),"swing":zero(place(d["swing"][ok])),"sector":d["sector"][ok]}
            yy[ok]=gm.clean(fake,y[ok])
        return yy
    tries={}  # name -> (scorekey,h)
    for k,h in [("piece1",20),("piece1",60),("chart",5),("chart",20),("avoid",20),("avoid",60),("combo",20),("combo",60)]:
        tries[f"{k}, {h}"]=(k,h)
    order={}
    for name,(k,h) in tries.items():
        v=[]
        for d in dates:
            x,y=d[k],answer(d,h); ok=np.isfinite(x)&np.isfinite(y)
            v.append(s.corr(zero(place(x[ok])),zero(place(y[ok]))) if ok.sum()>60 else np.nan)
        order[name]=np.array(v)
    D=np.column_stack(list(order.values()))
    # family luck: sign-flip max t
    max_t,_=s.best_by_luck(D,draws=4000,seed=177)
    half=len(dates)//2
    # money books
    G=np.full((len(days),len(cols)),np.nan); G[1:]=np.expm1(rets[1:])
    qret=np.full(len(days),np.nan); qret[1:]=np.expm1(np.diff(np.log(qqq.to_numpy(float))))
    def books(k,h):
        P=[]
        for d in dates:
            x=d[k]; ok=np.isfinite(x); n=d["elig"][ok]; xx=x[ok]
            o=n[np.argsort(-xx)]; m=int(round(.2*len(o)))
            P.append((d["i"],o[:m],o[-m:],n) if len(o)>=40 else None)
        # daily series: overlapping books bought i+1 held h sessions, weekly renewal
        series={j:np.full(len(days),np.nan) for j in range(3)}; Wbest=np.zeros((len(days),len(cols)))
        active=[]
        pmap={p[0]:p for p in P if p}
        for t in range(len(days)):
            if t-1 in pmap: active.append(pmap[t-1])
            active=[p for p in active if t-(p[0]+1)<h]
            if active:
                for j in range(3):
                    vals=[np.nanmean(G[t][p[j+1]]) for p in active]
                    series[j][t]=np.nanmean(vals)
                for p in active: Wbest[t][p[1]]+=1/len(active)/len(p[1])
        traded=np.concatenate([[0],np.abs(np.diff(Wbest,axis=0)).sum(1)])  # fraction traded each day (buy+sell)
        return series,traded
    out={"dates":len(dates),"first":dates[0]["day"],"last":dates[-1]["day"],
         "median_companies":int(np.median([len(d['elig']) for d in dates])),"prices":len(frames),"names":len(names),"tries":{}}
    for name,(k,h) in tries.items():
        v=order[name]; m,t=s.t_values(v[:,None]); p=float(np.mean(max_t>=t[0]))
        ser,traded=books(k,h)
        # restrict money window to formation span
        lo,hi=dates[0]["i"]+1,dates[-1]["i"]+1+h
        def ann(x): 
            x=x[lo:hi]; x=x[np.isfinite(x)]; return float(100*((1+x).prod()**(252/len(x))-1)) if len(x) else float("nan")
        diff=100*252*(ser[0]-ser[1]); dl=100*252*(ser[0]-qret)
        cost25=100*252*0.0025*traded; cost10=100*252*0.0010*traded
        net25=100*252*(ser[0]-ser[2])-cost25; net10=100*252*(ser[0]-ser[2])-cost10
        def halves(x):
            x=x[lo:hi]; mid=len(x)//2; return [float(np.nanmean(x[:mid])),float(np.nanmean(x[mid:]))]
        def tt(x):
            x=x[lo:hi]; x=x[np.isfinite(x)]
            # 13-week blocks approx: chunk 65 sessions
            b=np.add.reduceat(x-x.mean(),np.arange(0,len(x),65))
            return float(x.mean()*len(x)/np.sqrt((b**2).sum())) if len(x)>65 else float("nan")
        bars={"knows luck<=2.5% (8 tries)":bool(p<=0.025 and m[0]>0),
              "knows both halves":bool(min(np.nanmean(v[:half]),np.nanmean(v[half:]))>0),
              "best>worst both halves":bool(min(halves(diff))>0),
              "best beats list after 0.25%/side":bool(np.nanmean(net25[lo:hi])>0)}
        out["tries"][name]=dict(order=float(m[0]),t=float(t[0]),luck=p,halves=[float(np.nanmean(v[:half])),float(np.nanmean(v[half:]))],
            best_worst=float(np.nanmean(diff[lo:hi])),best_worst_t=tt(diff),best_worst_halves=halves(diff),
            best_vs_list_25=float(np.nanmean(net25[lo:hi])),best_vs_list_10=float(np.nanmean(net10[lo:hi])),
            best_vs_qqq=float(np.nanmean(dl[lo:hi])-np.nanmean(cost25[lo:hi])),
            growth_best=ann(ser[0]-0.0025*traded),growth_list=ann(ser[2]),growth_qqq=ann(qret),
            bars=bars,pass_=bool(all(bars.values())))
        print(name, json.dumps(out["tries"][name],indent=1))
    # piece4 alone shown
    print("piece4 alone (shown, no bar):")
    for h in (20,60):
        v=[]
        for d in dates:
            x,y=d["piece4"],answer(d,h); ok=np.isfinite(x)&np.isfinite(y)
            v.append(s.corr(zero(place(x[ok])),zero(place(y[ok]))) if ok.sum()>60 else np.nan)
        m,t=s.t_values(np.array(v)[:,None]); print(f" piece4 {h}: order {m[0]:+.4f} t {t[0]:+.1f} halves {np.nanmean(v[:half]):+.3f} {np.nanmean(v[half:]):+.3f}")
        out[f"piece4_{h}"]=dict(order=float(m[0]),t=float(t[0]))
    json.dump(out,open(os.path.join(HERE,"results.json"),"w"),indent=1)
    print("wrote results.json")
if __name__=="__main__": main()
