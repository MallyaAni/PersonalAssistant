#!/usr/bin/env python3
"""Replay Dec 7-11 2026 IREN/SNDK through live delta-analyst system.
PIT: daily closes from cache (Yahoo), 1m bars Yahoo (available from
Dec 3), 5m for IREN Nov 30 fire. Support tops PIT from Dec 10 EOD
zones: IREN 12.50-12.97, SNDK 80.66-86.34. Hook formulas replicated
exactly (alignment proxies labeled). Premium modeled mid."""
import json, math, urllib.request, datetime, subprocess, sys, pathlib
from zoneinfo import ZoneInfo
ET=ZoneInfo("America/New_York")
SUP={"IREN":12.97,"SNDK":86.34}
RES_LO={"IREN":[14.95,16.72],"SNDK":[94.55,103.82]}  # Dec11 zones resistance lo
GRADE={"IREN":"B","SNDK":"A+"}  # Dec11 grades; selector drift input only

def daily(t):
    return json.load(open(f'/tmp/dra-ohlcv-cache/{t}.json'))
def bars(t,interval,rng):
    url=f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range={rng}&interval={interval}&includePrePost=true"
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    d=json.load(urllib.request.urlopen(req,timeout=30)); r=d["chart"]["result"][0]
    q=r["indicators"]["quote"][0]; out=[]
    for ts,o,h,l,c,v in zip(r["timestamp"],q["open"],q["high"],q["low"],q["close"],q["volume"]):
        if c is None: continue
        out.append((datetime.datetime.fromtimestamp(ts,ET),o,h,l,c,v or 0))
    return out
def ema_live(closes,price,n):
    k=2/(n+1); e=closes[0]
    for c in closes[1:]: e=c*k+e*(1-k)
    return price*k+e*(1-k)
def rv60(closes):
    rets=[math.log(closes[i]/closes[i-1]) for i in range(max(1,len(closes)-60),len(closes))]
    m=sum(rets)/len(rets); return math.sqrt(sum((x-m)**2 for x in rets)/(len(rets)-1)*252)
clip=lambda x:max(-1.0,min(1.0,x))
def state_at(t,closes_prior,price):
    """closes_prior: completed closes before today. Hook formulas."""
    e9,e21,e50=(ema_live(closes_prior,price,n) for n in (9,21,50))
    stack=int(price>e9)+int(e9>e21)+int(e21>e50)
    atr_frac=sum(abs(closes_prior[i]/closes_prior[i-1]-1) for i in range(len(closes_prior)-14,len(closes_prior)))/14
    res=[x for x in RES_LO[t] if x>price]; room=(min(res)/price-1) if res else None
    rv=rv60(closes_prior); ext9=price/e9-1
    comp={"c_vwap_proxy":round(clip(((price/(sum(closes_prior[-5:])/5)-1)/atr_frac)/1.5),3),
          "c_ext":round(clip((ext9/atr_frac)/2.0),3),
          "c_trend":round(clip((stack-1.5)/1.5),3),
          "c_res":round(clip((0.10-room)/0.10),3) if room is not None else None,
          "c_vol_proxy":round(clip((rv-0.50)/0.50),3)}
    score=round(sum(v for v in comp.values() if v is not None)/5,3) if room is not None else None
    return dict(price=round(price,2),dist_pct=round((price/SUP[t]-1)*100,2),
        ret5_pct=round((price/closes_prior[-5]-1)*100,2),
        ext9_pct=round(ext9*100,2),ext21_pct=round((price/e21-1)*100,2),
        stack=stack,room_pct=round(room*100,2) if room is not None else None,
        rv60=round(rv,3),atr_frac_pct=round(atr_frac*100,2),
        combined_score=score,components=comp,
        trigger=bool(price/SUP[t]-1>=0.10 and price/closes_prior[-5]-1>=0.05))

out={}
for t in ("IREN","SNDK"):
    d=daily(t); dates=[r[0] for r in d]; closes=[r[4] for r in d]
    rows=[]
    for day in ["2026-12-07","2026-12-08","2026-12-09","2026-12-10","2026-12-11"]:
        i=dates.index(day); s=state_at(t,closes[:i],closes[i]); s["date"]=day
        s["high"]=round(d[i][2],2); rows.append(s)
    # intraday scan Dec7-11, 1m
    b1=bars(t,"1m","7d")
    scan={"bars":len([b for b in b1 if "2026-12-07"<=b[0].date().isoformat()<="2026-12-11"]),
          "first_trigger_minute":None,"closest":None}
    best=None
    for dt,o,h,l,c,v in b1:
        day=dt.date().isoformat()
        if not ("2026-12-07"<=day<="2026-12-11"): continue
        i=dates.index(day); prior=closes[:i]
        dist=c/SUP[t]-1; ret5=c/prior[-5]-1
        margin=min(dist-0.10,ret5-0.05)
        if best is None or margin>best[0]: best=(margin,dt,c,dist,ret5)
        if dist>=0.10 and ret5>=0.05 and scan["first_trigger_minute"] is None:
            scan["first_trigger_minute"]=dt.isoformat()
    scan["closest"]=dict(margin_pp=round(best[0]*100,2),time=best[1].isoformat(),
        price=round(best[2],2),dist_pct=round(best[3]*100,2),ret5_pct=round(best[4]*100,2))
    # episode fire before the week: SNDK Dec3 (1m), IREN Nov30 (5m; 1m starts Dec3)
    fire_day="2026-12-03" if t=="SNDK" else "2026-11-30"
    fb=bars(t,"1m","7d") if t=="SNDK" else bars(t,"5m","1mo")
    i=dates.index(fire_day); prior=closes[:i]; fire=None
    # intraday VWAP (regular session, typical price) up to fire minute
    cum_pv=cum_v=0.0
    for dt,o,h,l,c,v in fb:
        if dt.date().isoformat()!=fire_day: continue
        if dt.hour*60+dt.minute>=570 and dt.hour*60+dt.minute<960:
            cum_pv+=(h+l+c)/3*v; cum_v+=v
        if c/SUP[t]-1>=0.10 and c/prior[-5]-1>=0.05:
            vwap=cum_pv/cum_v if cum_v else None
            fire=dict(time=dt.isoformat(),granularity="1m" if t=="SNDK" else "5m",
                price=round(c,2),vwap_to_minute=round(vwap,2) if vwap else None,
                vwap_stretch_pct=round((c/vwap-1)*100,2) if vwap else None,
                state=state_at(t,prior,c)); break
    out[t]=dict(support_top=SUP[t],trigger_price=round(SUP[t]*1.1,2),
                daily=rows,intraday_scan_dec7_11=scan,episode_fire=fire)
    print(t,json.dumps(out[t],indent=1))

# selector + P&L through Dec11 close for each episode fire
def bs_put(S,K,T,sig,r=0.04):
    d1=(math.log(S/K)+(r+0.5*sig*sig)*T)/(sig*math.sqrt(T)); d2=d1-sig*math.sqrt(T)
    cdf=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
    return K*math.exp(-r*T)*cdf(-d2)-S*cdf(-d1)
for t in ("IREN","SNDK"):
    f=out[t]["episode_fire"]; s=f["state"]
    sleeve=0.50 if (s["combined_score"] or 0)>=0.20 else 0.30
    sel_state=dict(spot=f["price"],dist_to_support=round(s["dist_pct"]/100,4),
        room_to_resistance=round(s["room_pct"]/100,4) if s["room_pct"] is not None else None,
        rv60=s["rv60"],grade=GRADE[t],catalyst_days=None,
        ext9=round(s["ext9_pct"]/100,4),combined_score=s["combined_score"])
    proc=subprocess.run([sys.executable,str(pathlib.Path(__file__).parent.parent/"delta-analyst/selector.py"),
        "--state",json.dumps(sel_state),"--sleeve",str(sleeve),"--paths","2000"],
        capture_output=True,text=True,timeout=300)
    sel=json.loads(proc.stdout); best=sel["best"]
    d=daily(t); dates=[r[0] for r in d]; closes=[r[4] for r in d]
    p_fire=f["price"]; p11=closes[dates.index("2026-12-11")]
    p_dec4=closes[dates.index("2026-12-04")]
    K=p_fire*(1+best["strike_dist"]); prem=best["premium_mid_pct_spot"]/100*p_fire
    days=(datetime.date(2026,12,11)-datetime.date.fromisoformat(f["time"][:10])).days
    T_left=max(best["expiry_days"]-days,0)/365
    put11=bs_put(p11,K,T_left,best["iv_entry"]) if T_left>0 else max(K-p11,0)
    # wealth per 1 share of position at fire, sleeve converted
    conv=(1-sleeve)*p11+sleeve*(p_fire*0.99925+prem-put11)
    hold=p11
    conv_dec4=(1-sleeve)*p_dec4+sleeve*(p_fire*0.99925+prem-
        bs_put(p_dec4,K,max(best["expiry_days"]-(datetime.date(2026,12,4)-datetime.date.fromisoformat(f["time"][:10])).days,0)/365,best["iv_entry"]))
    out[t]["selector"]=dict(sleeve=sleeve,best=best,runner_up=sel["runner_up"],state=sel_state)
    out[t]["pnl_through_dec11"]=dict(strike=round(K,2),premium_modeled_mid=round(prem,2),
        put_mark_dec11=round(put11,2),days_held=days,
        hold_ret_pct=round((p11/p_fire-1)*100,2),
        converted_ret_pct=round((conv/p_fire-1)*100,2),
        diff_pp_of_position_at_fire=round((conv-hold)/p_fire*100,2),
        week_segment_dec4_to_dec11=dict(
            hold_ret_pct=round((p11/p_dec4-1)*100,2),
            converted_ret_pct=round((conv/conv_dec4-1)*100,2)))
    print(t,"SELECTOR",sleeve,best); print(t,"PNL",out[t]["pnl_through_dec11"])
pathlib.Path(__file__).with_name("results.json").write_text(json.dumps(out,indent=1))
