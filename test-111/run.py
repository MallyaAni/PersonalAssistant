#!/usr/bin/env python3
"""Test #111 combined-state signal. Registration ../test-111-registration.md"""
import datetime, json, pathlib, sys, urllib.request
import numpy as np
BASE = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(BASE / "delta-analyst")); sys.path.insert(0, str(BASE / "test-110"))
import selector as S
from run import wealth_arm, ret_dd, boot_ci, ema, atr14  # test-110 helpers
CACHE = pathlib.Path("/tmp/dra-ohlcv-cache"); CACHE.mkdir(exist_ok=True)

def fetch(sym):
    f = CACHE / f"{sym}.json"
    if f.exists(): return json.loads(f.read_text())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=10y&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r: d = json.load(r)
    res = d["chart"]["result"][0]; q = res["indicators"]["quote"][0]
    out = []
    for t,o,h,l,c,v in zip(res["timestamp"],q["open"],q["high"],q["low"],q["close"],q["volume"]):
        if None in (o,h,l,c): continue
        out.append([datetime.datetime.utcfromtimestamp(t).date().isoformat(),o,h,l,c,v or 0])
    f.write_text(json.dumps(out)); return out

def rsi(c, n=14):
    d = np.diff(c); up = np.maximum(d,0); dn = np.maximum(-d,0)
    ru = np.full(len(c), np.nan); rd = np.full(len(c), np.nan)
    ru[n]=up[:n].mean(); rd[n]=dn[:n].mean()
    for i in range(n+1,len(c)):
        ru[i]=(ru[i-1]*(n-1)+up[i-1])/n; rd[i]=(rd[i-1]*(n-1)+dn[i-1])/n
    return 100-100/(1+ru/np.maximum(rd,1e-12))

clip = lambda x: float(np.clip(x,-1,1))
STRUCTS = {"weekly":(14,-0.10),"long":(365,-0.20)}

def spearman(x,y):
    from scipy.stats import rankdata
    return float(np.corrcoef(rankdata(x),rankdata(y))[0,1])

def main():
    events = json.loads((BASE/"test-107/results_raw.json").read_text())["events"]
    rows=[]
    for e in events:
        ohlc=fetch(e["sym"]); dates=[r[0] for r in ohlc]
        if e["date"] not in dates: continue
        i=dates.index(e["date"])
        o=np.array([r[1] for r in ohlc]);h=np.array([r[2] for r in ohlc])
        l=np.array([r[3] for r in ohlc]);c=np.array([r[4] for r in ohlc])
        v=np.array([r[5] for r in ohlc],float)
        if i<80 or len(c)-i<200: continue
        e9,e21,e50=ema(c,9),ema(c,21),ema(c,50); at=atr14(h,l,c)
        typ=(h+l+c)/3
        vwap5=np.array([np.sum(typ[j-4:j+1]*v[j-4:j+1])/max(np.sum(v[j-4:j+1]),1)
                        if j>=4 else np.nan for j in range(len(c))])
        stack=int(c[i]>e9[i])+int(e9[i]>e21[i])+int(e21[i]>e50[i])
        slope=float(e21[i]/e21[i-10]-1)
        volz=float((v[i]-v[i-20:i].mean())/max(v[i-20:i].std(),1))
        comp=dict(
            c_vwap=clip(((c[i]-vwap5[i])/at[i])/1.5),
            c_ext=clip(((c[i]-e9[i])/at[i])/2.0),
            c_trend=clip((stack-1.5)/1.5 + (0.25 if slope>0 else -0.25)),
            c_res=clip((0.10-(e.get("room") or 0.10))/0.10),
            c_vol=clip(((e.get("iv_pct") or 50)-50)/50))
        extras=dict(
            x_volume=clip(volz/2), x_gap=clip((o[i]/c[i-1]-1)/0.05),
            x_rsi=clip((rsi(c)[i]-60)/25), x_vix=clip(((e.get("vix") or 18)-18)/12),
            x_earn=1.0 if e.get("earn") else -0.25,
            x_closeloc=clip(((c[i]-l[i])/max(h[i]-l[i],1e-9)-0.5)*2),
            x_skew=clip((e.get("skew") or 0)/4))
        score=float(np.mean(list(comp.values())))
        fwd=c[i:i+253]
        if len(fwd)<253: fwd=np.concatenate([fwd,np.full(253-len(fwd),fwd[-1])])
        sigma=max((e["atm"] or 0.575)/1.15,0.15)
        floor=100.0/(1+e["dist"])*1.10
        hr,hd=ret_dd(fwd/fwd[0]*100)
        row=dict(sym=e["sym"],date=e["date"],score=score,comp=comp,extras=extras,
                 ext9=float(c[i]/e9[i]-1),dist=e["dist"],room=e.get("room"),
                 stack=stack,hold=dict(ret=hr,dd=hd),arms={})
        for sname,(expiry,strike) in STRUCTS.items():
            w=wealth_arm(list(fwd),0,expiry,strike,sigma,floor)
            r,dd=ret_dd(w); row["arms"][sname]=dict(ret=r,dd=dd,
                dd_benefit=dd-hd,ret_delta=r-hr)
        rows.append(row)
        print(f"{e['sym']:6s} {e['date']} score {score:+.2f} ext9 {100*row['ext9']:+.1f}% "
              f"stack{stack} holdDD {100*hd:.0f}% longBen {100*row['arms']['long']['dd_benefit']:+.1f}pp",flush=True)
    n=len(rows); print(f"\nn={n}")
    def terciles(key):
        vals=np.array([key(r) for r in rows]); q1,q2=np.percentile(vals,[33.3,66.7])
        groups=[[r for r in rows if key(r)<q1],[r for r in rows if q1<=key(r)<q2],
                [r for r in rows if key(r)>=q2]]
        return groups,(float(q1),float(q2))
    def bucket_stats(groups):
        out=[]
        for g in groups:
            b=dict(n=len(g),hold_ret=float(np.mean([r["hold"]["ret"] for r in g])),
                   hold_dd=float(np.mean([r["hold"]["dd"] for r in g])))
            for s in STRUCTS:
                b[s]=dict(dd_benefit=float(np.mean([r["arms"][s]["dd_benefit"] for r in g])),
                          ret_delta=float(np.mean([r["arms"][s]["ret_delta"] for r in g])))
            b["wk_minus_long"]=b["weekly"]["dd_benefit"]-b["long"]["dd_benefit"]
            out.append(b)
        return out
    summary=dict(n=n)
    factors={"combined":lambda r:r["score"],"ext9":lambda r:r["ext9"],
             "dist":lambda r:r["dist"],"vwap":lambda r:r["comp"]["c_vwap"]}
    for name,key in factors.items():
        groups,cuts=terciles(key); bs=bucket_stats(groups)
        spread=bs[2]["long"]["dd_benefit"]-bs[0]["long"]["dd_benefit"]
        summary[name]=dict(cuts=cuts,buckets=bs,long_spread_pp=100*spread,
            rho_benefit=spearman([key(r) for r in rows],[r["arms"]["long"]["dd_benefit"] for r in rows]),
            rho_holddd=spearman([key(r) for r in rows],[r["hold"]["dd"] for r in rows]))
        print(f"{name:9s} longDDben low/mid/high " +
              "/".join(f"{100*b['long']['dd_benefit']:+.1f}" for b in bs) +
              f" spread {100*spread:+.2f}pp rhoBen {summary[name]['rho_benefit']:+.2f} "
              f"rhoHoldDD {summary[name]['rho_holddd']:+.2f} holdDD " +
              "/".join(f"{100*b['hold_dd']:.0f}" for b in bs))
    # gating top tercile (long)
    groups,_=terciles(lambda r:r["score"]); top={id(r) for r in groups[2]}
    gated=[(r["arms"]["long"] if id(r) in top else r["hold"]) for r in rows]
    conv=[r["arms"]["long"] for r in rows]; hold=[r["hold"] for r in rows]
    for label,arm in [("gated",gated),("convert-all",conv),("hold-all",hold)]:
        summary[label]=dict(mean_ret=float(np.mean([a["ret"] for a in arm])),
                            mean_dd=float(np.mean([a["dd"] for a in arm])))
        print(f"{label:12s} ret {100*summary[label]['mean_ret']:+.1f}% DD {100*summary[label]['mean_dd']:.1f}%")
    summary["gated_vs_conv"]=dict(
        dd_diff=float(np.mean([g["dd"]-c["dd"] for g,c in zip(gated,conv)])),
        dd_ci=boot_ci([g["dd"]-c["dd"] for g,c in zip(gated,conv)],111),
        ret_diff=float(np.mean([g["ret"]-c["ret"] for g,c in zip(gated,conv)])),
        ret_ci=boot_ci([g["ret"]-c["ret"] for g,c in zip(gated,conv)],112))
    print("gated-conv DD",100*summary["gated_vs_conv"]["dd_diff"],"ret",100*summary["gated_vs_conv"]["ret_diff"])
    # incremental extras + leave-one-out
    base_spread=summary["combined"]["long_spread_pp"]
    summary["incremental"]={}
    for x in rows[0]["extras"]:
        key=lambda r,x=x:(5*r["score"]+r["extras"][x])/6
        groups,_=terciles(key); bs=bucket_stats(groups)
        sp=100*(bs[2]["long"]["dd_benefit"]-bs[0]["long"]["dd_benefit"])
        summary["incremental"][x]=dict(spread_pp=sp,delta_pp=sp-base_spread,
            rho=spearman([key(r) for r in rows],[r["arms"]["long"]["dd_benefit"] for r in rows]))
        print(f"+{x:10s} spread {sp:+.2f}pp (delta {sp-base_spread:+.2f})")
    for comp_name in rows[0]["comp"]:
        key=lambda r,cn=comp_name:(5*r["score"]-r["comp"][cn])/4
        groups,_=terciles(key); bs=bucket_stats(groups)
        sp=100*(bs[2]["long"]["dd_benefit"]-bs[0]["long"]["dd_benefit"])
        summary["incremental"][f"minus_{comp_name}"]=dict(spread_pp=sp,delta_pp=sp-base_spread)
        print(f"-{comp_name:10s} spread {sp:+.2f}pp (delta {sp-base_spread:+.2f})")
    # simulation diagnostic: aligned vs unaligned selector
    sim={}
    for label,state in [("aligned",dict(spot=100,dist_to_support=0.20,room_to_resistance=0.01,
                                        rv60=0.90,grade="B",catalyst_days=5)),
                        ("unaligned",dict(spot=100,dist_to_support=0.11,room_to_resistance=0.15,
                                          rv60=0.50,grade="A",catalyst_days=60))]:
        res=S.select(state,n_paths=3000,seed=111)
        sim[label]=dict(best=res["best"],runner_up=res["runner_up"])
        print(label,"best",res["best"]["expiry_days"],"d strike",res["best"]["strike_dist"],
              "runner",res["runner_up"]["expiry_days"],"d")
    summary["simulation"]=sim
    # bars
    best_single=max(summary[f]["long_spread_pp"] for f in ["ext9","dist","vwap"])
    bs=summary["combined"]["buckets"]
    bars=dict(
        bar1=bool(summary["combined"]["long_spread_pp"]>=best_single+2 and
                  summary["combined"]["rho_holddd"]<=-0.25),
        combined_spread_pp=summary["combined"]["long_spread_pp"],
        best_single_spread_pp=best_single,
        bar2=bool((summary["gated_vs_conv"]["dd_diff"]>=-0.01 and summary["gated_vs_conv"]["ret_diff"]>=0.02)
                  or (summary["gated_vs_conv"]["dd_diff"]>=0.01 and summary["gated_vs_conv"]["ret_diff"]>=-0.02)),
        differentiation_pp=100*(bs[2]["wk_minus_long"]-bs[0]["wk_minus_long"]))
    bars["bar3"]=bool(bars["differentiation_pp"]>=2)
    summary["bars"]=bars; print("\nBARS",json.dumps(bars,indent=1))
    (pathlib.Path(__file__).parent/"summary.json").write_text(
        json.dumps(dict(summary=summary,rows=rows),indent=1,default=str))
    print("written summary.json")

if __name__=="__main__": main()
