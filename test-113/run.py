#!/usr/bin/env python3
"""Test #113 covered-call side. Registration ../test-113-registration.md"""
import json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent/"test-112"))
from engine import historical, mc, run_arm, ret_dd, stats, subsets

PUT=(180,-0.30)
ARMS = {
 "PUT": dict(put=PUT),
 "CALL10": dict(call=(180,0.10)),
 "CALL20": dict(call=(180,0.20)),
 "CALL30": dict(call=(180,0.30)),
 "CALL_GATED": dict(call=(180,0.20), gate_call=True),
 "BOTH_GATED": dict(put=PUT, call=(180,0.20), gate_call=True),
 "UNCOVER_BREAKOUT": dict(call=(180,0.20), gate_call=True, uncover="BREAKOUT"),
 "UNCOVER_ENTRY10": dict(call=(180,0.20), gate_call=True, uncover="ENTRY10"),
 "UNCOVER_ALIGN0": dict(call=(180,0.20), gate_call=True, uncover="ALIGN0"),
 "UNCOVER_EMA9": dict(call=(180,0.20), gate_call=True, uncover="EMA9"),
 "CALL20_NOREBUY": dict(call=(180,0.20), call_rebuy=False),
}

def evaluate(d,label):
    subs=subsets(d["P"]); out={"label":label,"n":d["n"],"gate_rate":float(d["GATE"].mean()),
        "subset_n":{k:int(v.sum()) for k,v in subs.items()},"arms":{}}
    Wh,_,_=run_arm(d); out["hold"]=stats(Wh)
    print(f"\n== {label} n={d['n']} gate {100*out['gate_rate']:.0f}% subsets "+
          " ".join(f"{k}={int(v.sum())}" for k,v in subs.items()))
    print(f"HOLD ret {100*out['hold']['mean_ret']:+.1f}% DD {100*out['hold']['mean_dd']:.1f}%")
    Ws={}
    for name,kw in ARMS.items():
        W,tt,tpx=run_arm(d,**kw); Ws[name]=W
        a=stats(W,Wh); r,dd=ret_dd(W); rh,ddh=ret_dd(Wh)
        a["trigger_rate"]=float((tt>=0).mean())
        a["subsets"]={}
        for k,m in subs.items():
            if m.sum(): a["subsets"][k]=dict(n=int(m.sum()),
                ret_diff_pp=float(100*(r[m]-rh[m]).mean()),
                dd_diff_pp=float(100*(dd[m]-ddh[m]).mean()))
        out["arms"][name]=a
        print(f"{name:18s} ret {100*a['mean_ret']:+7.1f}% DD {100*a['mean_dd']:6.1f}% "
              f"vsHold ret {100*a['ret_diff']:+.2f}pp dd {100*a['dd_diff']:+.2f}pp "
              f"rallyRet {a['subsets'].get('rally',{}).get('ret_diff_pp',float('nan')):+.2f}pp "
              f"snapRet {a['subsets'].get('snapback',{}).get('ret_diff_pp',float('nan')):+.2f}pp "
              f"trig {100*a['trigger_rate']:.0f}%")
    # paired vs PUT and vs CALL_GATED
    for name in ("BOTH_GATED",):
        out["arms"][name]["vs_put"]=stats(Ws[name],Ws["PUT"])
    for name in ARMS:
        if name.startswith("UNCOVER"):
            out["arms"][name]["vs_call_gated"]=stats(Ws[name],Ws["CALL_GATED"])
    return out

def selector_diag():
    """Call grid on MC: aligned-into-resistance vs upside-expected."""
    out={}
    for label,state in [("aligned",dict(spot=100,dist_to_support=0.20,room_to_resistance=0.01,rv60=0.60,grade="B",catalyst_days=60)),
                        ("upside_expected",dict(spot=100,dist_to_support=0.11,room_to_resistance=0.25,rv60=0.60,grade="A",catalyst_days=60))]:
        d=mc(0.60,state=state,n=3000,seed=113)
        Wh,_,_=run_arm(d); rh,ddh=ret_dd(Wh); rally=rh>0.30
        rows=[]
        for expiry in (7,14,30,45,90,180,365,730,1095):
            for sd in (0.10,0.20,0.30,0.40):
                for sleeve in (0.30,0.50):
                    W,_,_=run_arm(d,call=(expiry,sd),sleeve=sleeve)
                    r,dd=ret_dd(W)
                    score=(100*(dd-ddh).mean()+0.4*(np.median(W[:,252])-np.median(Wh[:,252]))
                           +0.4*(W[:,252].mean()-Wh[:,252].mean())
                           +0.2*(W[rally,252].mean()-Wh[rally,252].mean()))
                    rows.append(dict(expiry=expiry,strike=sd,sleeve=sleeve,score=float(score),
                        dd_imp_pp=float(100*(dd-ddh).mean()),
                        rally_diff_pts=float(W[rally,252].mean()-Wh[rally,252].mean())))
        rows.sort(key=lambda x:-x["score"]); out[label]=rows[:5]
        print(label,"best",rows[0],"runner",rows[1])
    return out

def main():
    d=historical(); summary={"historical":evaluate(d,"historical")}
    h=summary["historical"]["arms"]
    cg=h["CALL_GATED"]
    summary["bar1"]=bool(cg["dd_diff"]>=0.01 and cg["ret_diff"]>=-0.02
        and cg["subsets"]["rally"]["ret_diff_pp"]>=-5)
    bg=h["BOTH_GATED"]["vs_put"]
    summary["bar2"]=bool(bg["dd_diff"]>=0.01 and bg["ret_diff"]>=-0.02)
    unc=[k for k in ARMS if k.startswith("UNCOVER")]
    best=max(unc,key=lambda k:h[k]["subsets"]["rally"]["ret_diff_pp"])
    summary["best_uncover"]=best
    summary["bar3"]=bool(h[best]["subsets"]["rally"]["ret_diff_pp"]
        -cg["subsets"]["rally"]["ret_diff_pp"]>=2
        and h[best]["vs_call_gated"]["dd_diff"]>=-0.01
        and h[best]["subsets"]["rally"]["ret_diff_pp"]>h["CALL20"]["subsets"]["rally"]["ret_diff_pp"])
    summary["mc"]={}
    for sigma in (0.60,1.00):
        summary["mc"][str(sigma)]=evaluate(mc(sigma),f"MC sigma {sigma}")
    summary["selector_diag"]=selector_diag()
    up=summary["selector_diag"]["upside_expected"][0]
    summary["bar4"]=bool(up["strike"]>=0.30 or up["score"]<=0)
    print("\nBARS",json.dumps({k:summary[k] for k in
        ("bar1","bar2","best_uncover","bar3","bar4")},indent=1))
    (pathlib.Path(__file__).parent/"summary.json").write_text(
        json.dumps(summary,indent=1,default=str))
    print("written summary.json")

if __name__=="__main__": main()
