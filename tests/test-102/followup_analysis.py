"""Decomposition + timing buckets from followup_results.json (exploratory)."""
import json, math, pathlib
import numpy as np
BASE = pathlib.Path(__file__).parent
ev = json.loads((BASE / "followup_results.json").read_text())["events"]
def nw_t(x, lag=5):
    x=np.asarray(x,float); n=len(x); mu=x.mean(); e=x-mu; var=(e@e)/n
    for l in range(1,lag+1): var+=2*(1-l/(lag+1))*(e[l:]@e[:-l])/n
    se=math.sqrt(max(var,0)/n); return mu/se if se>0 else float('nan')
def pp(x): return round(100*float(x),2)
out={}
# 1. DD diff decomposition
for nm in ["C","D"]:
    d=np.array([e["arms"][nm]["maxdd"]-e["arms"]["A"]["maxdd"] for e in ev])
    r=np.array([e["arms"][nm]["ret60"]-e["arms"]["A"]["ret60"] for e in ev])
    order=np.argsort(d)
    out[f"{nm}_dd_diff"]={"mean_pp":pp(d.mean()),"median_pp":pp(np.median(d)),
      "n_worse":int((d<-0.001).sum()),"n_same":int((abs(d)<=0.001).sum()),"n_better":int((d>0.001).sum()),
      "worst10_share_of_total":round(float(d[order[:10]].sum()/d.sum()),3) if d.sum() else None,
      "ret_spread_pp":pp(r.mean()),"ret_nw_t":round(float(nw_t(r)),2)}
    print(nm, out[f"{nm}_dd_diff"])
    for i in order[:10]:
        e=ev[i]; print(f"  worstDD {e['sym']} {e['trigger']} DDdiff {pp(d[i])}pp retdiff {pp(r[i])}pp "
          f"A_DD {pp(e['arms']['A']['maxdd'])} {nm}_DD {pp(e['arms'][nm]['maxdd'])} trough d{e['trough_day']} {pp(e['trough_ret'])}% "
          f"end {pp(e['end_ret'])}% choice {e['dmeta']['D']['choice']} sw {e['arms']['D']['switches']}")
# D vs C
d=np.array([e["arms"]["D"]["maxdd"]-e["arms"]["C"]["maxdd"] for e in ev])
r=np.array([e["arms"]["D"]["ret60"]-e["arms"]["C"]["ret60"] for e in ev])
print("D-C DD mean pp",pp(d.mean()),"ret pp",pp(r.mean()),"t",round(float(nw_t(r)),2))
# churn attribution: D - D_no_restore, D_no_restore - A
for x,y in [("D","D_no_restore"),("D_no_restore","A"),("D_restore_strong","D"),("C_zone_gated","C"),("C_zone_gated","A")]:
    r=np.array([e["arms"][x]["ret60"]-e["arms"][y]["ret60"] for e in ev])
    dd=np.array([e["arms"][x]["maxdd"]-e["arms"][y]["maxdd"] for e in ev])
    print(f"{x}-{y}: ret {pp(r.mean()):+}pp t={nw_t(r):.2f} DDdiff {pp(dd.mean()):+}pp medianDD {pp(np.median(dd)):+}")
# switches: restore fwd returns
sw=[s for e in ev for s in e["dmeta"]["D"]["switch_list"]]
for kind in ["restore","recut"]:
    ss=[s for s in sw if s["kind"]==kind]
    print(kind,"n",len(ss),{h:(len([s for s in ss if h in s]),pp(np.mean([s[h] for s in ss if h in s])),
          round(float(np.mean([s[h]>0 for s in ss if h in s])),3)) for h in ["fwd5","fwd10","fwd20"]})
# restore then drop: fwd10 < -5%
bad=[(e,s) for e in ev for s in e["dmeta"]["D"]["switch_list"] if s["kind"]=="restore" and s.get("fwd10",0)<-0.05]
print("restores followed by <-5% in 10d:",len(bad),"of",len([s for s in sw if s['kind']=='restore']))
for e,s in sorted(bad,key=lambda t:t[1]["fwd10"])[:8]:
    print(f"  {e['sym']} {e['trigger']} restore day{s['day']} {s['signal_date']} @{s['exec_price']:.2f} fwd10 {pp(s['fwd10'])}% D_DDdiff {pp(e['arms']['D']['maxdd']-e['arms']['A']['maxdd'])}pp")
# exposure: delta at trough, mean delta
for nm,src in [("A","delta_paths"),("C","delta_paths"),("Hold","delta_paths")]:
    dt=[e[src][nm][e["trough_day"]] for e in ev]; dm=[np.mean(e[src][nm]) for e in ev]
    d0=[e[src][nm][0] for e in ev]
    print(nm,"delta day0 mean",round(float(np.mean(d0)),1),"mean-over-window",round(float(np.mean(dm)),1),
          "at trough mean",round(float(np.mean(dt)),1),"median",round(float(np.median(dt)),1))
for nm in ["D","D_no_restore"]:
    dt=[e["dmeta"][nm]["delta_path"][e["trough_day"]] for e in ev]
    dm=[np.mean(e["dmeta"][nm]["delta_path"]) for e in ev]
    print(nm,"delta mean-over-window",round(float(np.mean(dm)),1),"at trough mean",round(float(np.mean(dt)),1))
# C contracts / initial delta add
puts=[e for e in ev if e["put"] and e["put"]["contracts"]>0]
print("C traded",len(puts),"contracts dist",{n:sum(e['put']['contracts']==n for e in puts) for n in range(1,8)},
      "put delta mean",round(float(np.mean([abs(e['put']['delta']) for e in puts])),3),
      "strike/spot mean",round(float(np.mean([e['put']['strike_over_spot'] for e in puts])),3),
      "premium %spot mean",pp(np.mean([e['put']['premium_pct_spot'] for e in puts])),
      "assigned",sum(e['arms']['C']['assigned'] for e in ev))
# 2. Timing buckets C-A (traded only + all)
def bucket(label, keyfn, bins):
    print("\nBUCKET",label)
    rows=[]
    for lo,hi,name in bins:
        sel=[e for e in ev if keyfn(e) is not None and lo<=keyfn(e)<hi]
        if not sel: continue
        r=np.array([e["arms"]["C"]["ret60"]-e["arms"]["A"]["ret60"] for e in sel])
        dd=np.array([e["arms"]["C"]["maxdd"]-e["arms"]["A"]["maxdd"] for e in sel])
        traded=sum(1 for e in sel if e["put"] and e["put"]["contracts"]>0)
        rows.append({"bucket":name,"n":len(sel),"traded":traded,"C_A_pp":pp(r.mean()),
                     "nw_t":round(float(nw_t(r)),2) if len(sel)>4 else None,"DDdiff_pp":pp(dd.mean()),
                     "win_rate":round(float(np.mean(r>0)),3)})
        print(f"  {name:22s} n={len(sel):3d} traded={traded:3d} C-A {pp(r.mean()):+.2f}pp t={nw_t(r):.2f} DDdiff {pp(dd.mean()):+.2f}pp win {np.mean(r>0):.2f}")
    out[label]=rows
bucket("trough_day",lambda e:e["trough_day"],[(0,1,"trough day0 (at low)"),(1,6,"trough d1-5"),(6,16,"trough d6-15"),(16,31,"trough d16-30"),(31,61,"trough d31-60")])
bucket("trough_depth",lambda e:e["trough_ret"],[(-1,-0.20,"drop >20%"),(-0.20,-0.10,"drop 10-20%"),(-0.10,-0.05,"drop 5-10%"),(-0.05,0,"drop <5%"),(0,1,"never below exec")])
bucket("rebound",lambda e:e["rebound_from_trough"],[(-1,0.05,"rebound <5%"),(0.05,0.15,"rebound 5-15%"),(0.15,0.30,"rebound 15-30%"),(0.30,9,"rebound >30%")])
bucket("end_ret",lambda e:e["end_ret"],[(-1,-0.10,"end <-10%"),(-0.10,0,"end -10..0%"),(0,0.15,"end 0..15%"),(0.15,9,"end >15%")])
bucket("iv_pct",lambda e:e["iv_pct"],[(0,40,"iv_pct <40"),(40,60,"iv_pct 40-60"),(60,80,"iv_pct 60-80"),(80,101,"iv_pct 80+")])
bucket("spot_over_sup",lambda e:e["spot_over_sup"],[(-1,0,"below support"),(0,0.02,"0-2% above sup"),(0.02,0.05,"2-5% above sup"),(0.05,0.10,"5-10% above sup"),(0.10,9,">10% above sup")])
bucket("spot_vs_mean20",lambda e:e["spot_vs_mean20"],[(-1,-0.05,"<-5% vs m20"),(-0.05,0,"-5..0 vs m20"),(0,0.05,"0..5 vs m20"),(0.05,9,">5 vs m20")])
bucket("prior20",lambda e:e["prior20_ret"],[(-1,-0.10,"prior20 <-10%"),(-0.10,0,"prior20 -10..0"),(0,0.10,"prior20 0..10"),(0.10,9,"prior20 >10")])
bucket("prior5",lambda e:e["prior5_ret"],[(-1,-0.05,"prior5 <-5%"),(-0.05,0,"prior5 -5..0"),(0,0.05,"prior5 0..5"),(0.05,9,"prior5 >5")])
# D choice split
for ch in "ABC":
    sel=[e for e in ev if e["dmeta"]["D"]["choice"]==ch]
    r=np.array([e["arms"]["D"]["ret60"]-e["arms"]["A"]["ret60"] for e in sel])
    dd=np.array([e["arms"]["D"]["maxdd"]-e["arms"]["A"]["maxdd"] for e in ev if e["dmeta"]["D"]["choice"]==ch])
    print(f"D choice {ch} n={len(sel)} D-A {pp(r.mean()):+.2f}pp DDdiff {pp(dd.mean()):+.2f}pp")
(BASE/"followup_buckets.json").write_text(json.dumps(out,indent=1,default=str))
