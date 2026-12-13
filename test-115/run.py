#!/usr/bin/env python3
"""Test #115 convex staged snapback. Registration ../test-115-registration.md"""
import json, math, pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent/"test-112"))
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent/"delta-analyst"))
from engine import historical, mc, run_arm, ret_dd, stats, subsets, bs_call, H
import selector as S

STRUCTS = {"primary_180_-30": (180,-0.30), "robust_365_-20": (365,-0.20)}
ARMS = ["CONVEX_STAGE","REV_FULL","STAGED50","STAGED25","CALL_ATM",
        "SPREAD_ONLY","DELTA_BAND75","FIXED20_STAGED"]
SH = 50.0  # sleeve shares per 100

def trigger_mask(d):
    """Reversal trigger sessions per episode (first only handled in loop)."""
    P,E9,E21,VW,STACK,IV,VOL,OP = (d[k] for k in
        ("P","E9","E21","VW","STACK","IV","VOL","OP"))
    n = d["n"]; trig = np.zeros((n,H+1),bool); score = np.zeros((n,H+1),int)
    for j in range(n):
        arm_t = None; iv_peak = 0.0
        for t in range(1,H+1):
            if arm_t is None and P[j,t] <= 90.0:
                arm_t = t; iv_peak = IV[j,t]
            if arm_t is None or t <= arm_t: continue
            iv_peak = max(iv_peak, IV[j,t])
            if t - arm_t > 40: continue
            ret5 = P[j,t]/P[j,t-5]-1 if t >= 5 else 0.0
            vavg = VOL[j,max(0,t-20):t].mean() if t >= 5 else np.inf
            comps = [
                P[j,t] > E9[j,t],
                P[j,t] > VW[j,t],
                ret5 >= 0.08,
                VOL[j,t] >= 1.5*vavg and P[j,t] > OP[j,t] and VOL[j,t] > 1,
                E9[j,t] > E21[j,t] or STACK[j,t] >= 2,
                IV[j,t] <= 0.88*iv_peak and iv_peak >= 1.05*IV[j,0],
            ]
            score[j,t] = sum(comps)
            trig[j,t] = comps[0] and sum(comps) >= 4
    return trig, score

def run115(d, put, arm):
    P,E9,IV = d["P"],d["E9"],d["IV"]; n = d["n"]
    exp_days, sd = put; Kp = 100*(1+sd); T0p = exp_days/365
    exp_p = min(H, max(1, round(exp_days*252/365)))
    skew_p = S.SKEW[sd]*min(1.0, math.sqrt(180/exp_days))
    prem = S.bs_put(100.0, Kp, T0p, IV[:,0]+skew_p)
    shares = np.full(n,100.0-SH); cash = SH*100*(1-0.00075) + prem*SH - 0.65*0.5
    put_qty = np.full(n,SH)          # sleeve shares still converted
    overlay = np.zeros(n)            # delta-band margin shares
    # long call / spread state
    lc_qty = np.zeros(n); lc_K = np.zeros(n); lc_exp = np.full(n,-1)
    sc_K = np.zeros(n)               # short wing strike, 0 = outright
    trig,_ = trigger_mask(d)
    fired = np.zeros(n,bool); stage = np.zeros(n,int)
    trig_t = np.full(n,-1); trig_px = np.full(n,np.nan); stage2_t = np.full(n,-1)
    W = np.empty((n,H+1))
    def put_val(t):
        tau = max((exp_p-t)*365/252/365,1e-6)
        ivt = IV[:,t] + skew_p*math.sqrt(max(tau,0.01)/T0p)
        return S.bs_put(P[:,t],Kp,tau,ivt), tau, ivt
    def call_val(t):
        tau = np.maximum((lc_exp-t)*365/252/365,1e-6)
        long_v = bs_call(P[:,t],np.maximum(lc_K,1e-6),tau,IV[:,t])
        short_v = np.where(sc_K>0, bs_call(P[:,t],np.maximum(sc_K,1e-6),tau,IV[:,t]-0.03), 0.0)
        return long_v-short_v
    def mark(t):
        w = cash + (shares+overlay)*P[:,t]
        pv,_,_ = put_val(t); w = w - put_qty*pv
        w = w + lc_qty*call_val(t)
        return w/100.0
    W[:,0] = mark(0)
    def reconvert(m, frac):
        """Buy back frac of remaining put, rebuy frac sleeve shares."""
        q = np.where(m, put_qty*frac, 0.0)
        pv,_,_ = put_val(t)
        cash[:] -= q*pv + q*P[:,t]*(1+0.00075)
        shares[:] += q; put_qty[:] -= q
    def buy_convex(m, spread):
        q = np.where(m, SH, 0.0)
        lc_qty[:] += q; lc_K[:] = np.where(m, P[:,t], lc_K)
        sc_K[:] = np.where(m, 1.30*P[:,t] if spread else 0.0, sc_K)
        lc_exp[:] = np.where(m, min(H, t+round(180*252/365)), lc_exp)
        cash[:] -= q*call_val(t) + np.where(m, 0.65*0.5*(2 if spread else 1), 0.0)
    def sell_convex(m):
        cash[:] += np.where(m, lc_qty*call_val(t) - 0.65*0.5, 0.0)
        lc_qty[:] = np.where(m, 0.0, lc_qty); lc_exp[:] = np.where(m,-1,lc_exp)
    for t in range(1,H+1):
        s = P[:,t]
        # put expiry / early assignment on remaining qty
        if t >= exp_p and (put_qty>0).any():
            q = put_qty.copy()
            itm = s < Kp
            cash[:] -= np.where(itm, q*Kp, q*s*(1+0.00075))
            shares[:] += q; put_qty[:] = 0.0
            if arm=="DELTA_BAND75":
                cash[:] += overlay*s*(1-0.00075); overlay[:] = 0.0
        elif (put_qty>0).any():
            pv,tau,ivt = put_val(t)
            early = (put_qty>0)&(s<Kp)&((pv-np.maximum(Kp-s,0)) < Kp*(1-math.exp(-S.R*max(tau,0))))
            if early.any():
                cash[:] -= np.where(early, put_qty*Kp, 0.0)
                shares[:] += np.where(early, put_qty, 0.0)
                put_qty[:] = np.where(early, 0.0, put_qty)
        # convex expiry cash-settle
        expc = (lc_qty>0)&(t>=lc_exp)
        if expc.any():
            payoff = np.maximum(s-lc_K,0) - np.where(sc_K>0,np.maximum(s-sc_K,0),0.0)
            cash[:] += np.where(expc, lc_qty*payoff, 0.0)
            lc_qty[:] = np.where(expc,0.0,lc_qty); lc_exp[:] = np.where(expc,-1,lc_exp)
        # delta band
        if arm=="DELTA_BAND75" and t < exp_p:
            _,tau,ivt = put_val(t)
            pdelta = -S.bs_put_delta(s,Kp,tau,ivt)  # short put delta per share
            total = shares + overlay + put_qty*pdelta
            adj = np.where((total<70)|(total>80), 75.0-total, 0.0)
            cash[:] -= adj*s*(1+np.sign(adj)*0.00075); overlay[:] += adj
        # triggers / stages
        if arm=="FIXED20_STAGED":
            m = (t==20)&(put_qty>0)
            if m.any():
                reconvert(m,0.5); fired|=m; trig_t[m]=t; trig_px[m]=s[m]; stage[m]=1
            m2 = fired&(stage==1)&(s>=100)&(put_qty>0)
            if m2.any(): reconvert(m2,1.0); stage[m2]=2; stage2_t[m2]=t
        elif arm!="DELTA_BAND75":
            m = (~fired)&trig[:,t]&(put_qty>0)
            if m.any():
                fired|=m; trig_t[m]=t; trig_px[m]=s[m]; stage[m]=1
                if arm=="REV_FULL": reconvert(m,1.0)
                elif arm=="STAGED50": reconvert(m,0.5)
                elif arm=="STAGED25": reconvert(m,0.25)
                elif arm in ("CONVEX_STAGE","SPREAD_ONLY"): buy_convex(m,True)
                elif arm=="CALL_ATM": buy_convex(m,False)
            if arm=="STAGED50":
                m2 = fired&(stage==1)&(s>=100)&(put_qty>0)
                if m2.any(): reconvert(m2,1.0); stage[m2]=2; stage2_t[m2]=t
            elif arm=="STAGED25":
                for lvl,st in ((1.075,1),(None,2),(1.10,3)):
                    thr = np.where(np.isnan(trig_px),np.inf,trig_px*lvl) if lvl else 100.0
                    if st==2: thr = 100.0
                    m2 = fired&(stage==st)&(s>=thr)&(put_qty>0)
                    if m2.any():
                        reconvert(m2, 1.0 if st==3 else (0.25/ (1-0.25*st)))
                        stage[m2]=st+1
                        if st==2: stage2_t[m2]=t
            elif arm in ("CONVEX_STAGE","CALL_ATM"):
                m2 = fired&(stage==1)&(s>=100)&(put_qty>0)&(lc_qty>0)
                if m2.any():
                    sell_convex(m2); reconvert(m2,1.0); stage[m2]=2; stage2_t[m2]=t
        W[:,t] = mark(t)
    return W, trig_t, trig_px, stage2_t

def arm_stats(d, W, Wc, tt, tpx, s2):
    a = stats(W,Wc); r,dd = ret_dd(W); rc,ddc = ret_dd(Wc)
    subs = subsets(d["P"]); fired = tt>=0
    a["trigger_rate"] = float(fired.mean())
    a["median_trigger_session"] = float(np.median(tt[fired])) if fired.any() else None
    a["stage2_rate_of_triggers"] = float((s2[fired]>=0).mean()) if fired.any() else None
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
    a["subsets"] = {k:dict(n=int(m.sum()),
        ret_diff_pp=float(100*(r[m]-rc[m]).mean()),
        dd_diff_pp=float(100*(dd[m]-ddc[m]).mean()))
        for k,m in subs.items() if m.sum()>0}
    a["snapback_median_wealth_diff_pts"] = float(
        np.median(W[subs["snapback"],H])-np.median(Wc[subs["snapback"],H])) \
        if subs["snapback"].sum()>0 else None
    return a

def evaluate(d,label):
    subs = subsets(d["P"])
    out = {"label":label,"n":d["n"],
           "subset_n":{k:int(v.sum()) for k,v in subs.items()},"structs":{}}
    print(f"\n== {label} n={d['n']} " + " ".join(f"{k}={int(v.sum())}" for k,v in subs.items()))
    Wh,_,_ = run_arm(d); out["hold"]=stats(Wh)
    for sname,put in STRUCTS.items():
        Wc,_,_ = run_arm(d,put=put)
        so = {"control_hold_exp":stats(Wc,Wh),"arms":{}}
        print(f"-- {sname} control ret {100*so['control_hold_exp']['mean_ret']:+.1f}% DD {100*so['control_hold_exp']['mean_dd']:.1f}%")
        # DEEP_EMA9 benchmark via #112 engine
        Wd,tt,tpx = run_arm(d,put=put,reconvert="DEEP_EMA9")
        so["arms"]["DEEP_EMA9"] = arm_stats(d,Wd,Wc,tt,tpx,np.full(d["n"],-1))
        for arm in ARMS:
            W,tt,tpx,s2 = run115(d,put,arm)
            so["arms"][arm] = arm_stats(d,W,Wc,tt,tpx,s2)
        for arm,a in so["arms"].items():
            print(f"  {arm:15s} trig {100*a['trigger_rate']:4.0f}% med_t {a['median_trigger_session']} "
                  f"s2 {a['stage2_rate_of_triggers']} retDiff {100*a['ret_diff']:+.2f}pp "
                  f"ddDiff {100*a['dd_diff']:+.2f}pp snap {a['subsets'].get('snapback',{}).get('ret_diff_pp',float('nan')):+.2f}pp "
                  f"snapMedW {a['snapback_median_wealth_diff_pts']:+.2f} whip {a['whipsaw_rate_of_triggers']} "
                  f"whipRet {a['whipsaw_ret_diff_pp']} logW {a['log_wealth_diff']:+.4f} p200 {a['p_wealth_ge_200']:.3f}")
        out["structs"][sname]=so
    return out

def main():
    summary = {"historical":evaluate(historical(),"historical 39 episodes"),"mc":{}}
    for sigma in (0.60,1.00):
        summary["mc"][str(sigma)] = evaluate(mc(sigma),f"MC sigma {sigma}")
    hp = summary["historical"]["structs"]["primary_180_-30"]["arms"]
    hr = summary["historical"]["structs"]["robust_365_-20"]["arms"]
    P = hp["CONVEX_STAGE"]
    bar1 = bool(P["subsets"]["snapback"]["ret_diff_pp"]>=3 and P["ret_diff"]>=0
        and P["dd_diff"]>=-0.02 and (P["whipsaw_ret_diff_pp"] is None or P["whipsaw_ret_diff_pp"]>=-4))
    bar2 = bool(hr["CONVEX_STAGE"]["subsets"]["snapback"]["ret_diff_pp"]>=2
        and hr["CONVEX_STAGE"]["dd_diff"]>=-0.02)
    bar3 = True; bar4 = bool(P["subsets"]["snapback"]["ret_diff_pp"]
        > hp["FIXED20_STAGED"]["subsets"]["snapback"]["ret_diff_pp"]
        and P["dd_diff"] > hp["DEEP_EMA9"]["dd_diff"])
    for sigma in ("0.6","1.0"):
        a = summary["mc"][sigma]["structs"]["primary_180_-30"]["arms"]
        c = a["CONVEX_STAGE"]
        bar3 = bar3 and bool(c["snapback_median_wealth_diff_pts"]>=2
            and c["ret_diff"]>=-0.01 and c["dd_diff"]>=-0.02 and c["log_wealth_diff"]>=0)
        bar4 = bar4 and bool(c["dd_diff"] > a["DEEP_EMA9"]["dd_diff"])
    summary["bars"] = dict(bar1_hist=bar1,bar2_robust=bar2,bar3_mc=bar3,
                           bar4_dumb=bar4,pass_=bool(bar1 and bar2 and bar3 and bar4))
    print("\nBARS",json.dumps(summary["bars"],indent=1))
    (pathlib.Path(__file__).parent/"summary.json").write_text(
        json.dumps(summary,indent=1,default=str))
    print("written summary.json")

if __name__=="__main__": main()
