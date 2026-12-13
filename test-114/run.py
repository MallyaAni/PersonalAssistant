#!/usr/bin/env python3
"""Test #114 deep-dip snapback RECONVERT. Registration ../test-114-registration.md"""
import json, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent/"test-112"))
from engine import historical, mc, run_arm, ret_dd, stats, subsets

ARMS = ["DEEP_EMA9","DEEP_VWAP2","DEEP_TRENDUP","DEEP_ENTRY","DEEP_EMA9_21","HALF_EMA9","FIXED20"]
STRUCTS = {"primary_180_-30": (180,-0.30), "robust_365_-20": (365,-0.20)}

def evaluate(d, label):
    subs = subsets(d["P"]); out = {"label":label,"n":d["n"],
        "subset_n":{k:int(v.sum()) for k,v in subs.items()},"structs":{}}
    print(f"\n== {label} n={d['n']} subsets " +
          " ".join(f"{k}={int(v.sum())}" for k,v in subs.items()))
    Wh,_,_ = run_arm(d)  # hold shares
    out["hold"] = stats(Wh)
    print(f"hold shares ret {100*out['hold']['mean_ret']:+.1f}% DD {100*out['hold']['mean_dd']:.1f}%")
    for sname, put in STRUCTS.items():
        Wc,_,_ = run_arm(d, put=put)
        so = {"control_hold_exp": stats(Wc, Wh), "arms":{}}
        print(f"-- {sname} control ret {100*so['control_hold_exp']['mean_ret']:+.1f}% "
              f"DD {100*so['control_hold_exp']['mean_dd']:.1f}%")
        for arm in ARMS:
            W,tt,tpx = run_arm(d, put=put, reconvert=arm)
            a = stats(W, Wc)
            fired = tt>=0
            a["trigger_rate"] = float(fired.mean())
            a["median_trigger_session"] = float(np.median(tt[fired])) if fired.any() else None
            # whipsaw: fall >=10% below trigger px within 20 sessions
            whip = np.zeros(d["n"],bool)
            for j in np.where(fired)[0]:
                seg = d["P"][j, tt[j]+1:tt[j]+21]
                whip[j] = len(seg)>0 and seg.min() <= 0.90*tpx[j]
            a["whipsaw_rate_of_triggers"] = float(whip[fired].mean()) if fired.any() else None
            r,dd = ret_dd(W); rc,ddc = ret_dd(Wc)
            a["whipsaw_ret_cost_pp"] = float(100*(r[whip]-rc[whip]).mean()) if whip.any() else None
            a["subsets"] = {}
            for k,m in subs.items():
                if m.sum()==0: continue
                a["subsets"][k] = dict(n=int(m.sum()),
                    ret_diff_pp=float(100*(r[m]-rc[m]).mean()),
                    dd_diff_pp=float(100*(dd[m]-ddc[m]).mean()))
            so["arms"][arm] = a
            print(f"  {arm:8s} trig {100*a['trigger_rate']:4.0f}% med_t "
                  f"{a['median_trigger_session']} retDiff {100*a['ret_diff']:+.2f}pp "
                  f"CI[{100*a['ret_diff_ci'][0]:+.2f},{100*a['ret_diff_ci'][1]:+.2f}] "
                  f"ddDiff {100*a['dd_diff']:+.2f}pp medDiff {100*a['median_ret_diff']:+.2f}pp "
                  f"snap {a['subsets'].get('snapback',{}).get('ret_diff_pp',float('nan')):+.2f}pp "
                  f"whip {a['whipsaw_rate_of_triggers']}")
        out["structs"][sname] = so
    return out

def main():
    d = historical()
    summary = {"historical": evaluate(d,"historical 39 episodes"),
               "gate_rate": float(d["GATE"].mean())}
    # bars on historical primary
    prim = summary["historical"]["structs"]["primary_180_-30"]["arms"]
    best = max(ARMS, key=lambda a: prim[a]["ret_diff"])
    rob = summary["historical"]["structs"]["robust_365_-20"]["arms"][best]
    summary["best_arm"] = best
    summary["bar1"] = bool(prim[best]["ret_diff"]>=0.02 and prim[best]["dd_diff"]>=-0.01
        and prim[best]["median_ret_diff"]>0
        and prim[best]["ret_diff"]>prim["FIXED20"]["ret_diff"]
        and rob["ret_diff"]>=-0.01)
    summary["bar3_whipsaw"] = bool((prim[best]["whipsaw_rate_of_triggers"] or 1) <= 0.40)
    print(f"\nbest arm {best} bar1={summary['bar1']} bar3={summary['bar3_whipsaw']}")
    # MC both sigmas, primary structure focus (evaluate does both structs)
    summary["mc"] = {}
    bar2 = True
    for sigma in (0.60,1.00):
        m = mc(sigma)
        ev = evaluate(m, f"MC sigma {sigma}")
        summary["mc"][str(sigma)] = ev
        # snapback median wealth diff for best arm, primary
        Wc,_,_ = run_arm(m, put=STRUCTS["primary_180_-30"])
        W,_,_ = run_arm(m, put=STRUCTS["primary_180_-30"], reconvert=best)
        subs = subsets(m["P"]); snap = subs["snapback"]
        med_diff = float(np.median(W[snap,H if False else 252])-np.median(Wc[snap,252]))
        dd_diff = ev["structs"]["primary_180_-30"]["arms"][best]["dd_diff"]
        summary["mc"][str(sigma)]["snapback_median_wealth_diff_pts"] = med_diff
        print(f"MC {sigma} {best} snapback median wealth diff {med_diff:+.2f}pts ddDiff {100*dd_diff:+.2f}pp")
        bar2 = bar2 and med_diff>=1.0 and dd_diff>=-0.01
    summary["bar2_mc"] = bool(bar2)
    summary["pass"] = bool(summary["bar1"] and summary["bar2_mc"] and summary["bar3_whipsaw"])
    print("\nBARS", json.dumps({k:summary[k] for k in
          ("best_arm","bar1","bar2_mc","bar3_whipsaw","pass")},indent=1))
    (pathlib.Path(__file__).parent/"summary.json").write_text(
        json.dumps(summary,indent=1,default=str))
    print("written summary.json")

if __name__=="__main__": main()
