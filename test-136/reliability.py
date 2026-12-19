#!/usr/bin/env python3
"""Reliability: walk-forward, slippage haircuts, sleeve drawdown, grades."""
import json,statistics,os,collections
here=os.path.dirname(os.path.abspath(__file__))
r=json.load(open(os.path.join(here,"results.json")))
ev=[e for e in r["events"] if e["live_cell"]]
def agg(evs,hz="plus5",key="trim_rebuy_pp",haircut_pp=0.0):
 xs=[e["horizons"][hz][key]-haircut_pp for e in evs if hz in e["horizons"]]
 if not xs: return dict(n=0)
 xs_s=sorted(xs)
 return dict(n=len(xs),mean_pp=round(statistics.mean(xs),3),
  median_pp=round(statistics.median(xs),3),
  win=round(sum(x>0 for x in xs)/len(xs)*100,1),
  worst_decile_pp=round(xs_s[max(0,int(0.1*len(xs))-1)],3),
  worst_pp=round(xs_s[0],3))
out={}
# walk-forward: rule fixed; expanding train / next-year test
out["walk_forward"]={}
for yr in ("2024","2025","2026"):
 out["walk_forward"][f"test_{yr}"]=agg([e for e in ev if e["day"].startswith(yr)])
 out["walk_forward"][f"test_{yr}_close"]=agg([e for e in ev if e["day"].startswith(yr)],"close")
for half in sorted(set(e["half"] for e in ev)):
 out["walk_forward"][half]=agg([e for e in ev if e["half"]==half])
# slippage/latency haircuts: extra cost per leg on 12.5% sleeve, 2 legs if rebuy else 1
out["haircuts_plus5"]={}
for extra in (0.0,0.001,0.0025,0.005,0.01):
 xs=[]
 for e in ev:
  if "plus5" not in e["horizons"]: continue
  legs=2 if e["rebuy"] else 1
  xs.append(e["horizons"]["plus5"]["trim_rebuy_pp"]-0.125*extra*legs*100)
 out["haircuts_plus5"][f"extra_{extra*100:.2f}pct_per_leg"]=dict(
  n=len(xs),mean_pp=round(statistics.mean(xs),3),
  win=round(sum(x>0 for x in xs)/len(xs)*100,1))
# sleeve cumulative drawdown (events in date order, equal sleeve, overlapping ignored)
xs=[(e["day"],e["horizons"]["plus5"]["trim_rebuy_pp"]) for e in
    sorted(ev,key=lambda x:x["day"]) if "plus5" in e["horizons"]]
cum=peak=mdd=0; worst_run=[]
for d,x in xs:
 cum+=x; peak=max(peak,cum); mdd=min(mdd,cum-peak)
out["sleeve_plus5"]=dict(events=len(xs),cum_pp=round(cum,2),
 max_drawdown_pp=round(mdd,2),worst_event_pp=round(min(x for _,x in xs),3),
 best_event_pp=round(max(x for _,x in xs),3))
# per-regime reliability grade: n, distinct days, +5 mean/win, fade
out["regime_grades"]={}
for reg,a in r["by_regime_live"].items():
 if not a.get("n"): grade="NO LIVE EVENTS (gate blocks)"
 elif a["days"]<10 or a["n"]<30: grade="UNRELIABLE small/clustered"
 elif a["plus5_tr"]["mean_pp"]>0.3 and a["plus5_tr"]["win"]>=65: grade="BEST"
 elif a["plus5_tr"]["mean_pp"]>0 and a["plus5_tr"]["win"]>=55: grade="MODERATE"
 else: grade="WEAK/NEGATIVE"
 out["regime_grades"][reg]=dict(grade=grade,n=a.get("n",0),days=a.get("days",0),
  plus5=a.get("plus5_tr"),fade_ge1=a.get("fade_ge1"))
out["backwardation_ungated_grade"]="DO NOT TRADE: close mean -0.302pp win27.6 FP49.4"
json.dump(out,open(os.path.join(here,"reliability.json"),"w"),indent=1)
print(json.dumps(out,indent=1))
