#!/usr/bin/env python3
"""Test #123 restoration by reclaim speed. Registration ../test-123-registration.md."""
import importlib.util, json, math, pathlib, sys
import numpy as np
BASE = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(BASE/"test-112")); sys.path.insert(0, str(BASE/"delta-analyst"))
from engine import historical, mc, run_arm, ret_dd, stats, subsets, bs_call, H
import selector as S
spec = importlib.util.spec_from_file_location("r115", BASE/"test-115/run.py")
r115 = importlib.util.module_from_spec(spec); spec.loader.exec_module(r115)

STRUCTS = {"primary_180_-30": (180,-0.30), "robust_365_-20": (365,-0.20)}
SH = 50.0
# arm: trigger, spread_days, wing ('entry'|0.20|0.30), stage2 ('full'|'partial'|'none')
ARMS = {
 "SPEED_COND":     dict(trig="lead", days=90, wing="entry", stage2="hybrid", size=2.0, roll_lvl=110.0, restore="speed"),
 "SPEED_AGG":      dict(trig="lead", days=90, wing="entry", stage2="hybrid", size=2.0, roll_lvl=110.0, restore="speedagg"),
 "STATE_COND":     dict(trig="lead", days=90, wing="entry", stage2="hybrid", size=2.0, roll_lvl=110.0, restore="state"),
 "STATE_ALIGN":    dict(trig="lead", days=90, wing="entry", stage2="hybrid", size=2.0, roll_lvl=110.0, restore="align"),
 "STATE_VOL":      dict(trig="lead", days=90, wing="entry", stage2="hybrid", size=2.0, roll_lvl=110.0, restore="vol"),
 "STATE_AGG":      dict(trig="lead", days=90, wing="entry", stage2="hybrid", size=2.0, roll_lvl=110.0, restore="agg"),
 "HYBRID_QTR":     dict(trig="lead", days=90, wing="entry", stage2="hybrid", size=2.0, roll_lvl=110.0, restore=0.25),
 "HYBRID_HALF":    dict(trig="lead", days=90, wing="entry", stage2="hybrid", size=2.0, roll_lvl=110.0, restore=0.50),
 "SELF_FIN_2X":    dict(trig="lead", days=90, wing="entry", stage2="selffin", size=2.0, roll_lvl=110.0),
 "BENCH117":       dict(trig="lead", days=90, wing="entry", stage2="gated", gate=0.20),
 "SPREAD_ONLY_1X": dict(trig="lead", days=90, wing="entry", stage2="none"),
 "BENCH115":       dict(trig="t115", days=180, wing=0.30,    stage2="full"),
}
clip = lambda x: np.clip(x, -1, 1)

def alignment(d, arm_level=90.0):
    """Continuous alignment state (memo). Returns score, comps, arm_t."""
    P,E9,E21,VW,AT,IV,VOL,OP = (d[k] for k in
        ("P","E9","E21","VW","AT","IV","VOL","OP"))
    n = d["n"]
    support = (np.array([100/(1+(r["dist"] or 0.10)) for r in d["rows"]])
               if d["rows"] else np.full(n, 100/1.15))
    atr = AT.copy().astype(float)
    for j in range(n):
        m = np.isfinite(atr[j]) & (atr[j] > 0)
        if m.any(): atr[j] = np.interp(np.arange(H+1), np.where(m)[0], atr[j,m])
        else: atr[j] = 1.0
    comps = {}
    comps["vwap"] = clip((P-VW)/atr/1.5)
    comps["ema"] = clip((P-E9)/atr/2.0)
    e9lag = np.hstack([np.repeat(E9[:,:1],5,axis=1), E9[:,:-5]])
    comps["slope"] = clip((E9-e9lag)/atr/1.5)
    comps["trend"] = clip((E9-E21)/atr/3.0)
    plag = np.hstack([np.repeat(P[:,:1],5,axis=1), P[:,:-5]])
    comps["thrust"] = clip((P/plag-1)/(2*(atr/P)*np.sqrt(5)))
    comps["vol"] = np.zeros_like(P)
    for t in range(5, H+1):
        base = VOL[:, max(0,t-20):t].mean(axis=1)
        lr = np.log(np.where((VOL[:,t]>1)&(base>1),
                             VOL[:,t]/np.maximum(base,1), 1.0))
        comps["vol"][:,t] = clip(lr/np.log(1.5))*np.where(P[:,t]>OP[:,t],1,-0.5)
    comps["level"] = clip(((P-support[:,None])/atr-1)/2)
    comps["iv"] = np.zeros_like(P)
    arm_t = np.full(n,-1)
    for j in range(n):
        a = np.where(P[j,1:] <= arm_level)[0]
        if len(a): arm_t[j] = a[0]+1
        if arm_t[j] > 0:
            peak = np.maximum.accumulate(IV[j,arm_t[j]:])
            comps["iv"][j,arm_t[j]:] = np.where(
                peak >= 1.05*IV[j,0],
                clip((peak-IV[j,arm_t[j]:])/(0.12*peak)), 0.0)
    w = dict(thrust=2.0, vwap=1.5, ema=1.5, slope=1.0, vol=1.0,
             trend=0.5, level=0.5, iv=0.5)
    score = sum(w[k]*comps[k] for k in w)/sum(w.values())
    return score, comps, arm_t

def lead_trigger(d, thr=0.20, arm_level=90.0, window=40):
    score, comps, arm_t = alignment(d, arm_level)
    P, E9 = d["P"], d["E9"]; n = d["n"]
    trig = np.zeros((n,H+1), bool)
    for j in range(n):
        if arm_t[j] < 0: continue
        for t in range(arm_t[j]+1, min(H, arm_t[j]+window)+1):
            if P[j,t] > E9[j,t] and comps["thrust"][j,t] > 0 and score[j,t] >= thr:
                trig[j,t] = True; break
    return trig, arm_t

def trigger_for(d, name, cache):
    if name not in cache:
        if name == "t115":
            trig, _ = r115.trigger_mask(d)
            arm_t = np.full(d["n"],-1)
            for j in range(d["n"]):
                a = np.where(d["P"][j,1:] <= 90.0)[0]
                if len(a): arm_t[j] = a[0]+1
            cache[name] = (trig, arm_t)
        elif name == "lead":    cache[name] = lead_trigger(d, 0.20, 90.0, 40)
        elif name == "lead10":  cache[name] = lead_trigger(d, 0.10, 90.0, 40)
        elif name == "lead30":  cache[name] = lead_trigger(d, 0.30, 90.0, 40)
        elif name == "lead95":  cache[name] = lead_trigger(d, 0.20, 95.0, 40)
        elif name == "leadw20": cache[name] = lead_trigger(d, 0.20, 90.0, 20)
        else: raise ValueError(name)
    return cache[name]

def run116(d, put, arm, cache):
    cfg = ARMS[arm]
    P, IV = d["P"], d["IV"]; n = d["n"]
    exp_days, sd = put; Kp = 100*(1+sd); T0p = exp_days/365
    exp_p = min(H, max(1, round(exp_days*252/365)))
    skew_p = S.SKEW[sd]*min(1.0, math.sqrt(180/exp_days))
    prem = S.bs_put(100.0, Kp, T0p, IV[:,0]+skew_p)
    shares = np.full(n, 100.0-SH)
    cash = SH*100*(1-0.00075) + prem*SH - 0.65*0.5
    put_qty = np.full(n, SH)
    lc_qty = np.zeros(n); lc_K = np.zeros(n); lc_exp = np.full(n,-1)
    sc_K = np.zeros(n)
    trig, arm_t = trigger_for(d, cfg["trig"], cache)
    if "align" not in cache: cache["align"] = alignment(d, 90.0)
    gscore, gcomps, _ = cache["align"]
    gate_thr = cfg.get("gate", 0.20)
    def gate_ok(t):
        return (gscore[:,t] >= gate_thr) & (P[:,t] > d["E9"][:,t]) & (gcomps["thrust"][:,t] > 0)
    reclaim_t = np.full(n,-1); gate_delay = np.full(n,np.nan)
    restore_frac = np.full(n,np.nan)
    fired = np.zeros(n,bool); stage = np.zeros(n,int)
    roll_count = np.zeros(n,int); time_rolls = np.zeros(n,int)
    trig_t = np.full(n,-1); trig_px = np.full(n,np.nan)
    s2a_t = np.full(n,-1); s2b_t = np.full(n,-1); debit = np.full(n,np.nan)
    W = np.empty((n,H+1))
    def put_val(t):
        tau = max((exp_p-t)*365/252/365, 1e-6)
        ivt = IV[:,t] + skew_p*math.sqrt(max(tau,0.01)/T0p)
        return S.bs_put(P[:,t],Kp,tau,ivt), tau
    def call_val(t):
        tau = np.maximum((lc_exp-t)*365/252/365, 1e-6)
        return (bs_call(P[:,t],np.maximum(lc_K,1e-6),tau,IV[:,t])
                - np.where(sc_K>0, bs_call(P[:,t],np.maximum(sc_K,1e-6),tau,IV[:,t]-0.03), 0.0))
    def mark(t):
        pv,_ = put_val(t)
        return (cash + shares*P[:,t] - put_qty*pv + lc_qty*call_val(t))/100.0
    W[:,0] = mark(0)
    for t in range(1, H+1):
        s = P[:,t]
        if t >= exp_p and (put_qty>0).any():
            q = put_qty.copy(); itm = s < Kp
            cash[:] -= np.where(itm, q*Kp, q*s*(1+0.00075))
            shares[:] += q; put_qty[:] = 0.0
        elif (put_qty>0).any():
            pv,tau = put_val(t)
            early = (put_qty>0)&(s<Kp)&((pv-np.maximum(Kp-s,0))
                                         < Kp*(1-math.exp(-S.R*max(tau,0))))
            if early.any():
                cash[:] -= np.where(early, put_qty*Kp, 0.0)
                shares[:] += np.where(early, put_qty, 0.0)
                put_qty[:] = np.where(early, 0.0, put_qty)
        expc = (lc_qty>0)&(t>=lc_exp)
        if expc.any():
            payoff = np.maximum(s-lc_K,0) - np.where(sc_K>0,np.maximum(s-sc_K,0),0.0)
            cash[:] += np.where(expc, lc_qty*payoff, 0.0)
            lc_qty[:] = np.where(expc,0.0,lc_qty); lc_exp[:] = np.where(expc,-1,lc_exp)
        def reconvert(m, frac):
            q = np.where(m, put_qty*frac, 0.0)
            pv,_ = put_val(t)
            cash[:] -= q*pv + q*s*(1+0.00075)
            shares[:] += q; put_qty[:] -= q
        def sell_spread(m):
            cash[:] += np.where(m, lc_qty*call_val(t) - 0.65*0.5, 0.0)
            lc_qty[:] = np.where(m,0.0,lc_qty); lc_exp[:] = np.where(m,-1,lc_exp)
        m = (~fired)&trig[:,t]&(put_qty>0)
        if m.any():
            fired|=m; trig_t[m]=t; trig_px[m]=s[m]; stage[m]=1
            wing = cfg["wing"]
            short_K = (np.where(s>=100.0, 1.05*s, 100.0) if wing=="entry"
                       else (1+wing)*s)
            qty = SH*cfg.get("size",1.0)
            lc_qty[:] = np.where(m, qty, lc_qty)
            lc_K[:] = np.where(m, s, lc_K)
            sc_K[:] = np.where(m, short_K, sc_K)
            lc_exp[:] = np.where(m, min(H, t+round(cfg["days"]*252/365)), lc_exp)
            dv = call_val(t)
            debit[m] = dv[m]*qty/100.0  # pts per 100 start
            cash[:] -= np.where(m, qty*dv + 0.65*0.5*2*cfg.get("size",1.0), 0.0)
        if cfg["stage2"] in ("hybrid","hybrid_noroll"):
            m = fired&(stage==1)&(s>=cfg["roll_lvl"])&(put_qty>0)&(lc_qty>0)
            if m.any():
                if cfg["stage2"]=="hybrid":
                    proceeds = lc_qty*call_val(t)
                    cash[:] += np.where(m, proceeds - 0.65*0.5*cfg.get("size",1.0), 0.0)
                    lc_K[:] = np.where(m, s, lc_K)
                    sc_K[:] = np.where(m, 1.25*s, sc_K)
                    lc_exp[:] = np.where(m, min(H, t+round(90*252/365)), lc_exp)
                    unit = np.maximum(call_val(t), 1e-6)
                    newqty = np.minimum(lc_qty, np.maximum(proceeds,0.0)/unit)
                    lc_qty[:] = np.where(m, newqty, lc_qty)
                    cash[:] -= np.where(m, newqty*unit + 0.65*0.5*2*cfg.get("size",1.0), 0.0)
                if isinstance(cfg["restore"], str):
                    sc = gscore[:,t]; r = IV[:,t]/np.maximum(IV[:,0],1e-6)
                    lag = t - np.maximum(trig_t,0)
                    if cfg["restore"]=="speed":
                        frac = np.where(lag<=20,0.50,np.where(lag<=40,0.25,0.0))
                    elif cfg["restore"]=="speedagg":
                        frac = np.where(lag<=30,0.50,np.where(lag<=60,0.25,0.0))
                    elif cfg["restore"]=="state":
                        frac = np.where((sc>=0.50)&(r<=1.10),0.50,
                               np.where(((sc>=0.25)&(r<=1.10))|((sc>=0.50)&(r>1.10)),0.25,0.0))
                    elif cfg["restore"]=="agg":
                        frac = np.where((sc>=0.35)&(r<=1.10),0.50,
                               np.where(((sc>=0.20)&(r<=1.10))|((sc>=0.35)&(r>1.10)),0.25,0.0))
                    elif cfg["restore"]=="align":
                        frac = np.where(sc>=0.50,0.50,np.where(sc>=0.25,0.25,0.0))
                    else:  # vol
                        frac = np.where(r<0.90,0.50,np.where(r<=1.10,0.25,0.0))
                    restore_frac[m] = frac[m]
                    q = np.where(m, SH*frac, 0.0)
                else:
                    restore_frac[m] = cfg["restore"]
                    q = np.where(m, SH*cfg["restore"], 0.0)
                q = np.minimum(q, put_qty)
                pv,_ = put_val(t)
                cash[:] -= q*pv + q*s*(1+0.00075)
                shares[:] += q; put_qty[:] -= q
                stage[m]=2; s2a_t[m]=t; roll_count[:] += np.where(m,1,0)
        elif cfg["stage2"] == "selffin":
            m = fired&(stage==1)&(s>=cfg["roll_lvl"])&(put_qty>0)&(lc_qty>0)
            if m.any():
                proceeds = lc_qty*call_val(t)
                cash[:] += np.where(m, proceeds - 0.65*0.5*cfg.get("size",1.0), 0.0)
                lc_K[:] = np.where(m, s, lc_K)
                sc_K[:] = np.where(m, 1.25*s, sc_K)
                lc_exp[:] = np.where(m, min(H, t+round(90*252/365)), lc_exp)
                unit = np.maximum(call_val(t), 1e-6)
                newqty = np.minimum(SH*cfg.get("size",1.0), np.maximum(proceeds,0.0)/unit)
                lc_qty[:] = np.where(m, newqty, lc_qty)
                cash[:] -= np.where(m, newqty*unit + 0.65*0.5*2*cfg.get("size",1.0), 0.0)
                stage[m]=2; s2a_t[m]=t; roll_count[:] += np.where(m,1,0)
        elif cfg["stage2"] == "ramp":
            qty = SH*cfg.get("size",1.0)
            def roll(m):
                if not m.any(): return
                cash[:] += np.where(m, lc_qty*call_val(t) - 0.65*0.5*cfg.get("size",1.0), 0.0)
                lc_qty[:] = np.where(m, qty, lc_qty)
                lc_K[:] = np.where(m, s, lc_K)
                sc_K[:] = np.where(m, 1.25*s, sc_K)
                lc_exp[:] = np.where(m, min(H, t+round(90*252/365)), lc_exp)
                cash[:] -= np.where(m, qty*call_val(t) + 0.65*0.5*2*cfg.get("size",1.0), 0.0)
                roll_count[:] += np.where(m,1,0)
            target = np.where(s>=125,4,np.where(s>=110,3,np.where(s>=100,2,1)))
            m = fired&(stage>=1)&(stage<target)&(put_qty>0)&(lc_qty>0)
            if m.any():
                roll(m)
                s2a_t[m&(s2a_t<0)]=t
                s2b_t[m&(target>=3)&(s2b_t<0)]=t
                stage[m]=target[m]
            mt = fired&(stage>=1)&(lc_qty>0)&(put_qty>0)&(lc_exp-t<=15)&(s>lc_K)&(time_rolls<4)
            if mt.any():
                roll(mt); time_rolls[:] += np.where(mt,1,0)
        elif cfg["stage2"] in ("gated","gated_qtr"):
            g = gate_ok(t)
            rec = fired&(stage>=1)&(s>=100)&(reclaim_t<0)
            reclaim_t[rec]=t
            if cfg["stage2"] == "gated":
                mj = fired&(stage==1)&(s>=110)&(put_qty>0)&(lc_qty>0)&g
                if mj.any():
                    sell_spread(mj); reconvert(mj,1.0); stage[mj]=3
                    s2a_t[mj]=t; s2b_t[mj]=t
                    gate_delay[mj]=t-reclaim_t[mj]
                m2 = fired&(stage==1)&(s>=100)&(put_qty>0)&(lc_qty>0)&g
                if m2.any():
                    sell_spread(m2); reconvert(m2,0.5); stage[m2]=2; s2a_t[m2]=t
                    gate_delay[m2]=t-reclaim_t[m2]
                m3 = fired&(stage==2)&(s>=110)&(put_qty>0)&g
                if m3.any():
                    reconvert(m3,1.0); stage[m3]=3; s2b_t[m3]=t
            else:  # quarter steps: 25% @100, 25% of original @105, rest @110
                m2 = fired&(stage==1)&(s>=100)&(put_qty>0)&(lc_qty>0)&g
                if m2.any():
                    sell_spread(m2); reconvert(m2,0.25); stage[m2]=2; s2a_t[m2]=t
                    gate_delay[m2]=t-reclaim_t[m2]
                m25 = fired&(stage==2)&(s>=105)&(put_qty>0)&g
                if m25.any():
                    reconvert(m25,1/3); stage[m25]=25
                m3 = fired&(stage>=2)&(s>=110)&(put_qty>0)&g
                if m3.any():
                    reconvert(m3,1.0); stage[m3]=3; s2b_t[m3]=t
        elif cfg["stage2"] == "full":
            m2 = fired&(stage==1)&(s>=100)&(put_qty>0)&(lc_qty>0)
            if m2.any():
                sell_spread(m2); reconvert(m2,1.0); stage[m2]=2; s2a_t[m2]=t
        elif cfg["stage2"] == "partial":
            mj = fired&(stage==1)&(s>=110)&(put_qty>0)&(lc_qty>0)
            if mj.any():
                sell_spread(mj); reconvert(mj,1.0); stage[mj]=3
                s2a_t[mj]=t; s2b_t[mj]=t
            m2 = fired&(stage==1)&(s>=100)&(put_qty>0)&(lc_qty>0)
            if m2.any():
                sell_spread(m2); reconvert(m2,0.5); stage[m2]=2; s2a_t[m2]=t
            m3 = fired&(stage==2)&(s>=110)&(put_qty>0)
            if m3.any():
                reconvert(m3,1.0); stage[m3]=3; s2b_t[m3]=t
        W[:,t] = mark(t)
    gd = np.where(np.isfinite(gate_delay), gate_delay, roll_count.astype(float)) if cfg["stage2"] in ("ramp","selffin","hybrid","hybrid_noroll") else gate_delay
    return W, trig_t, trig_px, s2a_t, s2b_t, debit, arm_t, gd, restore_frac

def arm_stats(d, W, Wc, tt, tpx, s2a, s2b, debit, arm_t, gate_delay=None):
    a = stats(W,Wc); r,dd = ret_dd(W); rc,ddc = ret_dd(Wc)
    subs = subsets(d["P"]); fired = tt>=0
    a["trigger_rate"] = float(fired.mean())
    a["median_trigger_session"] = float(np.median(tt[fired])) if fired.any() else None
    a["median_lag_from_arm"] = float(np.median(tt[fired]-arm_t[fired])) if fired.any() else None
    a["median_trigger_price"] = float(np.median(tpx[fired])) if fired.any() else None
    a["median_trough_to_trigger_pct"] = float(100*np.median(
        [d["P"][j,tt[j]]/d["P"][j,:tt[j]+1].min()-1 for j in np.where(fired)[0]])) if fired.any() else None
    a["mean_debit_pts"] = float(np.nanmean(debit[fired])) if fired.any() else None
    a["stage2a_rate_of_triggers"] = float((s2a[fired]>=0).mean()) if fired.any() else None
    a["median_rolls_or_gate_delay"] = float(np.nanmedian(gate_delay[fired])) if gate_delay is not None and np.isfinite(gate_delay[fired]).any() else None
    a["stage2b_rate_of_triggers"] = float((s2b[fired]>=0).mean()) if fired.any() else None
    whip = np.zeros(d["n"],bool)
    for j in np.where(fired)[0]:
        seg = d["P"][j,tt[j]+1:tt[j]+21]
        whip[j] = len(seg)>0 and seg.min() <= 0.90*tpx[j]
    a["whipsaw_rate_of_triggers"] = float(whip[fired].mean()) if fired.any() else None
    a["whipsaw_ret_diff_pp"] = float(100*(r[whip]-rc[whip]).mean()) if whip.any() else None
    a["log_wealth_diff"] = float((np.log(np.maximum(W[:,H],1e-9))
                                   -np.log(np.maximum(Wc[:,H],1e-9))).mean())
    a["p_wealth_ge_200"] = float((W[:,H]>=200).mean())
    a["p_wealth_ge_200_control"] = float((Wc[:,H]>=200).mean())
    a["p200_diff"] = a["p_wealth_ge_200"]-a["p_wealth_ge_200_control"]
    a["subsets"] = {k:dict(n=int(m.sum()),
        ret_diff_pp=float(100*(r[m]-rc[m]).mean()),
        dd_diff_pp=float(100*(dd[m]-ddc[m]).mean()))
        for k,m in subs.items() if m.sum()>0}
    a["snapback_median_wealth_diff_pts"] = float(
        np.median(W[subs["snapback"],H])-np.median(Wc[subs["snapback"],H])) \
        if subs["snapback"].sum()>0 else None
    return a

def evaluate(d, label):
    subs = subsets(d["P"]); cache = {}
    out = {"label":label,"n":d["n"],
           "subset_n":{k:int(v.sum()) for k,v in subs.items()},"structs":{}}
    print(f"\n== {label} n={d['n']} " + " ".join(f"{k}={int(v.sum())}" for k,v in subs.items()), flush=True)
    Wh,_,_ = run_arm(d); out["hold"] = stats(Wh)
    for sname,put in STRUCTS.items():
        Wc,_,_ = run_arm(d,put=put)
        so = {"control_hold_exp":stats(Wc,Wh),"arms":{}}
        print(f"-- {sname} control ret {100*so['control_hold_exp']['mean_ret']:+.1f}% DD {100*so['control_hold_exp']['mean_dd']:.1f}%", flush=True)
        Wd,tt,tpx = run_arm(d,put=put,reconvert="DEEP_EMA9")
        _,arm_t = trigger_for(d,"t115",cache)
        so["arms"]["DEEP_EMA9"] = arm_stats(d,Wd,Wc,tt,tpx,np.full(d["n"],-1),
                                            np.full(d["n"],-1),np.full(d["n"],np.nan),arm_t)
        # FIXED20_STAGED via #115 runner
        Wf,tt,tpx,s2 = r115.run115(d,put,"FIXED20_STAGED")
        so["arms"]["FIXED20_STAGED"] = arm_stats(d,Wf,Wc,tt,tpx,s2,
                                                 np.full(d["n"],-1),np.full(d["n"],np.nan),arm_t)
        for arm in ARMS:
            W,tt,tpx,s2a,s2b,debit,at,gd,rf = run116(d,put,arm,cache)
            so["arms"][arm+"_restore_frac"] = {str(k):float(v) for k,v in zip(*np.unique(rf[np.isfinite(rf)],return_counts=True))} if np.isfinite(rf).any() else {}
            so["arms"][arm] = arm_stats(d,W,Wc,tt,tpx,s2a,s2b,debit,at,gd)
        so["bar_coherence"] = {}
        for arm in ("SPEED_COND","SELF_FIN_2X","HYBRID_QTR"):
            W,tt,tpx,s2a,s2b,debit,at,gd,rf = run116(d,put,arm,cache)
            snap = subs["snapback"]; diff = W[snap,H]-Wc[snap,H]
            so["bar_coherence"][arm] = dict(
                snap_n=int(snap.sum()), diff_mean=float(diff.mean()),
                diff_median=float(np.median(diff)),
                diff_deciles=[float(x) for x in np.percentile(diff,[10,25,50,75,90])],
                p_diff_pos=float((diff>0).mean()),
                mean_debit_pts=float(np.nanmean(debit[tt>=0])) if (tt>=0).any() else None)
        for arm,a in so["arms"].items():
            if not isinstance(a,dict) or "trigger_rate" not in a: continue
            print(f"  {arm:17s} trig {100*a['trigger_rate']:4.0f}% med_t {a['median_trigger_session']} "
                  f"lag {a['median_lag_from_arm']} px {a['median_trigger_price']} debit {a['mean_debit_pts']} "
                  f"s2a {a['stage2a_rate_of_triggers']} retDiff {100*a['ret_diff']:+.2f}pp "
                  f"ddDiff {100*a['dd_diff']:+.2f}pp snap {a['subsets'].get('snapback',{}).get('ret_diff_pp',float('nan')):+.2f}pp "
                  f"snapMedW {a['snapback_median_wealth_diff_pts']:+.2f} whipRet {a['whipsaw_ret_diff_pp']} "
                  f"logW {a['log_wealth_diff']:+.4f} p200d {a['p200_diff']:+.3f}", flush=True)
        out["structs"][sname] = so
    return out

def main():
    summary = {"historical":evaluate(historical(),"historical 39 episodes"),"mc":{}}
    for sigma in (0.60,1.00):
        summary["mc"][str(sigma)] = evaluate(mc(sigma),f"MC sigma {sigma}")
    hp = summary["historical"]["structs"]["primary_180_-30"]["arms"]
    hr = summary["historical"]["structs"]["robust_365_-20"]["arms"]
    P, B = hp["SPEED_COND"], hp["BENCH115"]
    bar1 = bool(P["subsets"]["snapback"]["ret_diff_pp"]>=3 and P["ret_diff"]>=0
        and P["dd_diff"]>=-0.02 and (P["whipsaw_ret_diff_pp"] is None or P["whipsaw_ret_diff_pp"]>=-4))
    bar2 = bool(hr["SPEED_COND"]["subsets"]["snapback"]["ret_diff_pp"]>=2
        and hr["SPEED_COND"]["dd_diff"]>=-0.02)
    bar3 = True
    bar4 = bool(P["subsets"]["snapback"]["ret_diff_pp"]
        > hp["FIXED20_STAGED"]["subsets"]["snapback"]["ret_diff_pp"]
        and P["dd_diff"] > hp["DEEP_EMA9"]["dd_diff"])
    bar5 = bool(P["median_lag_from_arm"] <= B["median_lag_from_arm"]-5
        and P["median_trigger_price"] <= B["median_trigger_price"])
    for sigma in ("0.6","1.0"):
        a = summary["mc"][sigma]["structs"]["primary_180_-30"]["arms"]
        c, b = a["SPEED_COND"], a["BENCH115"]
        bar3 = bar3 and bool(c["snapback_median_wealth_diff_pts"]>=2
            and c["ret_diff"]>=-0.01 and c["dd_diff"]>=-0.02 and c["log_wealth_diff"]>=0)
        bar4 = bar4 and bool(c["dd_diff"] > a["DEEP_EMA9"]["dd_diff"])
        bar5 = bar5 and bool(c["median_lag_from_arm"] <= b["median_lag_from_arm"]-5
            and c["median_trigger_price"] <= b["median_trigger_price"])
    summary["bars"] = dict(bar1_hist=bar1,bar2_robust=bar2,bar3_mc=bar3,
                           bar4_dumb=bar4,bar5_leading=bar5,
                           pass_=bool(bar1 and bar2 and bar3 and bar4 and bar5))
    print("\nBARS", json.dumps(summary["bars"],indent=1))
    (pathlib.Path(__file__).parent/"summary.json").write_text(
        json.dumps(summary,indent=1,default=str))
    print("written summary.json")

if __name__=="__main__": main()
