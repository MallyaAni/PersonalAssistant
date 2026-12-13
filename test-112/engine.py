#!/usr/bin/env python3
"""Shared engine for Tests #112 (snapback RECONVERT) and #113
(covered-call side / uncover). Vectorized over episodes or MC
paths. Wealth per 100 start; spot normalized to 100 at t0;
50% sleeve unless stated; modeled mid fills, no haircut."""
import datetime, json, math, pathlib, sys, urllib.request
import numpy as np
BASE = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(BASE / "delta-analyst")); sys.path.insert(0, str(BASE / "test-110"))
import selector as S
from run import ema, atr14, boot_ci  # test-110 helpers
from scipy.special import ndtr
CACHE = pathlib.Path("/tmp/dra-ohlcv-cache"); CACHE.mkdir(exist_ok=True)
CALL_SKEW = {0.10: 0.02, 0.20: 0.03, 0.30: 0.04, 0.40: 0.05}
H = 252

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

def bs_call(spot, K, T, sigma):
    T = np.maximum(T, 1e-6); sigma = np.maximum(sigma, 1e-4)
    d1 = (np.log(spot/K) + (S.R + 0.5*sigma**2)*T) / (sigma*np.sqrt(T))
    d2 = d1 - sigma*np.sqrt(T)
    return spot*ndtr(d1) - K*np.exp(-S.R*T)*ndtr(d2)

def indicators(c, h=None, l=None, v=None):
    """EMA9/21/50, ATR14, VWAP5 proxy, stack, slope on raw series."""
    e9, e21, e50 = ema(c,9), ema(c,21), ema(c,50)
    if h is not None:
        at = atr14(h,l,c)
        typ = (h+l+c)/3
        vwap5 = np.array([np.sum(typ[j-4:j+1]*v[j-4:j+1])/max(np.sum(v[j-4:j+1]),1)
                          if j>=4 else np.nan for j in range(len(c))])
    else:  # MC closes only: ATR = 14d mean abs move, VWAP5 = 5d mean
        at = np.full(len(c), np.nan)
        mv = np.abs(np.diff(c, prepend=c[0]))
        for j in range(14, len(c)): at[j] = mv[j-13:j+1].mean()
        vwap5 = np.array([c[j-4:j+1].mean() if j>=4 else np.nan for j in range(len(c))])
    stack = (c>e9).astype(int) + (e9>e21).astype(int) + (e21>e50).astype(int)
    slope = np.full(len(c), 0.0); slope[10:] = e21[10:]/e21[:-10]-1
    return e9, e21, e50, at, vwap5, stack, slope

def score_series(P, E9, VW, AT, STACK, SLOPE, RES, c_vol):
    clip = lambda x: np.clip(x,-1,1)
    room = RES[:,None]/P - 1
    return (clip(((P-VW)/AT)/1.5) + clip(((P-E9)/AT)/2.0)
            + clip((STACK-1.5)/1.5 + np.where(SLOPE>0,0.25,-0.25))
            + clip((0.10-room)/0.10) + c_vol[:,None]) / 5.0

def pad(a, n=H+1):
    a = np.asarray(a, float)
    if len(a) >= n: return a[:n]
    return np.concatenate([a, np.full(n-len(a), a[-1])])

def historical():
    events = json.loads((BASE/"test-107/results_raw.json").read_text())["events"]
    rows, P,E9,E21,VW,AT,STACK,SLOPE,RES,CVOL,SIG,GATE,VOL,OP = [],[],[],[],[],[],[],[],[],[],[],[],[],[]
    for e in events:
        ohlc = fetch(e["sym"]); dates = [r[0] for r in ohlc]
        if e["date"] not in dates: continue
        i = dates.index(e["date"])
        o=np.array([r[1] for r in ohlc]);h=np.array([r[2] for r in ohlc])
        l=np.array([r[3] for r in ohlc]);c=np.array([r[4] for r in ohlc])
        v=np.array([r[5] for r in ohlc],float)
        if i<80 or len(c)-i<200: continue
        e9,e21,e50,at,vw,stack,slope = indicators(c,h,l,v)
        k = 100.0/c[i]
        P.append(pad(c[i:]*k)); E9.append(pad(e9[i:]*k)); E21.append(pad(e21[i:]*k)); VW.append(pad(vw[i:]*k))
        AT.append(pad(at[i:]*k)); STACK.append(pad(stack[i:])); SLOPE.append(pad(slope[i:])); VOL.append(pad(v[i:])); OP.append(pad(o[i:]*k))
        RES.append(100.0*(1+(e.get("room") if e.get("room") is not None else 0.10)))
        CVOL.append(np.clip(((e.get("iv_pct") or 50)-50)/50,-1,1))
        SIG.append(max((e["atm"] or 0.575)/1.15,0.15))
        GATE.append(bool((e.get("room") or 1) <= 0.10 and (e.get("iv_pct") or 0) >= 50))
        rows.append(dict(sym=e["sym"],date=e["date"],room=e.get("room"),
                         iv_pct=e.get("iv_pct"),dist=e["dist"]))
    P,E9,E21,VW,AT,STACK,SLOPE = [np.array(x) for x in (P,E9,E21,VW,AT,STACK,SLOPE)]
    RES,CVOL,SIG,GATE = np.array(RES),np.array(CVOL),np.array(SIG),np.array(GATE)
    IV = np.array([S.iv_path(P[j:j+1], SIG[j], 1.15)[0,:H+1] for j in range(len(P))])
    SCORE = score_series(P,E9,VW,AT,STACK,SLOPE,RES,CVOL)
    return dict(rows=rows,P=P,E9=E9,E21=E21,VW=VW,AT=AT,STACK=STACK,SLOPE=SLOPE,VOL=np.array(VOL),OP=np.array(OP),SCORE=SCORE,
                RES=RES,IV=IV,GATE=GATE,n=len(P))

def mc(sigma, state=None, n=6000, seed=112):
    state = state or dict(spot=100,dist_to_support=0.15,room_to_resistance=0.05,
                          rv60=sigma,grade="B",catalyst_days=60)
    price,_ = S.gen_paths(sigma, state, n=n, seed=seed)
    P = price[:,:H+1]
    E9,E21,VW,AT,STACK,SLOPE = [],[],[],[],[],[]
    for j in range(n):
        c = np.concatenate([np.full(80,100.0), P[j]])
        e9,e21,_,at,vw,stack,slope = indicators(c)
        E9.append(e9[80:]); E21.append(e21[80:]); VW.append(vw[80:]); AT.append(at[80:])
        STACK.append(stack[80:]); SLOPE.append(slope[80:])
    E9,E21,VW,AT,STACK,SLOPE = [np.array(x) for x in (E9,E21,VW,AT,STACK,SLOPE)]
    RES = np.full(n, 100*(1+(state.get("room_to_resistance") or 0.05)))
    CVOL = np.full(n, 0.5)
    IV = S.iv_path(P, sigma, 1.15)
    SCORE = score_series(P,E9,VW,AT,STACK,SLOPE,RES,CVOL)
    return dict(rows=None,P=P,E9=E9,E21=E21,VW=VW,AT=AT,STACK=STACK,SLOPE=np.array(SLOPE),VOL=np.ones_like(P),OP=P.copy(),SCORE=SCORE,
                RES=RES,IV=IV,GATE=np.ones(n,bool),n=n)

def run_arm(d, put=None, call=None, reconvert=None, uncover=None,
            gate_call=False, sleeve=0.50, call_rebuy=True):
    """put=(expiry_days,strike_dist<0), call=(expiry_days,strike_dist>0).
    reconvert/uncover: trigger name or None. Returns wealth(n,253)
    per 100, trigger session (-1 none), trigger price."""
    P,E9,E21,VW,STACK,SCORE,RES,IV = d["P"],d["E9"],d["E21"],d["VW"],d["STACK"],d["SCORE"],d["RES"],d["IV"]
    n = d["n"]; sh = sleeve*100.0; contracts = sleeve
    shares = np.full(n,100.0); cash = np.zeros(n)
    put_on = np.zeros(n,bool); call_on = np.zeros(n,bool)
    Kp = Kc = None; exp_p = exp_c = None; skew_p = skew_c = 0.0; T0p = T0c = 1.0
    if put:
        exp_days, sd = put; Kp = 100*(1+sd); T0p = exp_days/365
        exp_p = min(H, max(1, round(exp_days*252/365)))
        skew_p = S.SKEW[sd]*min(1.0, math.sqrt(180/exp_days))
        prem = S.bs_put(100.0, Kp, T0p, IV[:,0]+skew_p)
        shares -= sh; cash += sh*100*(1-0.00075) + prem*sh - 0.65*contracts
        put_on[:] = True
    if call:
        exp_days, sd = call; Kc = 100*(1+sd); T0c = exp_days/365
        exp_c = min(H, max(1, round(exp_days*252/365)))
        skew_c = CALL_SKEW[sd]*min(1.0, math.sqrt(180/exp_days))
        prem = bs_call(100.0, Kc, T0c, IV[:,0]+skew_c)
        take = d["GATE"] if gate_call else np.ones(n,bool)
        cash += take*(prem*sh - 0.65*contracts); call_on = take.copy()
    W = np.empty((n,H+1))
    def mark(t):
        w = cash + shares*P[:,t]
        if put_on.any():
            tau = max((exp_p-t)*365/252/365, 1e-6) if exp_p else 1e-6
            ivt = IV[:,t] + skew_p*math.sqrt(max(tau,0.01)/T0p)
            w = w - put_on*sh*S.bs_put(P[:,t],Kp,tau,ivt)
        if call_on.any():
            tau = max((exp_c-t)*365/252/365, 1e-6) if exp_c else 1e-6
            ivt = IV[:,t] + skew_c*math.sqrt(max(tau,0.01)/T0c)
            w = w - call_on*sh*bs_call(P[:,t],Kc,tau,ivt)
        return w/100.0
    W[:,0] = mark(0)
    armed_ema = np.zeros(n,bool); armed_vw = np.zeros(n,bool)
    stack_below = np.zeros(n,bool); consec_vw = np.zeros(n,int)
    armed_deep = np.zeros(n,bool); armed_half = np.zeros(n,bool)
    trig_t = np.full(n,-1); trig_px = np.full(n,np.nan)
    for t in range(1,H+1):
        s = P[:,t]
        # expiry settlement first
        if put_on.any() and t >= exp_p:
            m = put_on.copy()
            itm = m & (s < Kp); otm = m & (s >= Kp)
            shares[itm] += sh; cash[itm] -= sh*Kp
            shares[otm] += sh; cash[otm] -= sh*s[otm]*(1+0.00075)
            put_on[:] = False
        if call_on.any() and t >= exp_c:
            m = call_on.copy(); itm = m & (s > Kc)
            shares[itm] -= sh; cash[itm] += sh*Kc
            if call_rebuy:
                shares[itm] += sh; cash[itm] -= sh*s[itm]*(1+0.00075)
            call_on[:] = False
        # early put assignment (selector rule)
        if put_on.any():
            tau = max((exp_p-t)*365/252/365, 0.0)
            ivt = IV[:,t] + skew_p*math.sqrt(max(tau,0.01)/T0p)
            val = S.bs_put(s,Kp,max(tau,1e-6),ivt)
            early = put_on & (s < Kp) & ((val-np.maximum(Kp-s,0)) < Kp*(1-math.exp(-S.R*max(tau,0))))
            if early.any():
                shares[early] += sh; cash[early] -= sh*Kp; put_on[early] = False
        # trigger state
        armed_ema |= s < E9[:,t]; armed_vw |= s < VW[:,t]
        deep_prev = armed_deep.copy(); half_prev = armed_half.copy()
        armed_deep |= s <= 90.0; armed_half |= s <= 95.0
        stack_below |= STACK[:,t] < 3
        consec_vw = np.where(s > VW[:,t], consec_vw+1, 0)
        def trigger(name):
            if name is None: return np.zeros(n,bool)
            if name=="EMA9": return armed_ema & (s > E9[:,t])
            if name=="VWAP2": return armed_vw & (consec_vw >= 2)
            if name=="TRENDUP": return stack_below & (STACK[:,t] >= 3)
            if name=="ALIGN0": return (t>5) & (SCORE[:,t] <= 0)
            if name=="ENTRY": return armed_ema & (s >= 100.0)
            if name=="FIXED20": return np.full(n, t==20)
            if name=="DEEP_EMA9": return deep_prev & (s > E9[:,t])
            if name=="DEEP_VWAP2": return deep_prev & (consec_vw >= 2)
            if name=="DEEP_TRENDUP": return deep_prev & (STACK[:,t] >= 3)
            if name=="DEEP_ENTRY": return deep_prev & (s >= 100.0)
            if name=="DEEP_EMA9_21": return deep_prev & (s > E9[:,t]) & (E9[:,t] > E21[:,t])
            if name=="HALF_EMA9": return half_prev & (s > E9[:,t])
            if name=="BREAKOUT": return s >= RES
            if name=="ENTRY10": return s >= 110.0
            if name=="DELTA10":
                if not put_on.any() or t<=5: return np.zeros(n,bool)
                tau = max((exp_p-t)*365/252/365, 1e-6)
                ivt = IV[:,t] + skew_p*math.sqrt(max(tau,0.01)/T0p)
                return np.abs(S.bs_put_delta(s,Kp,tau,ivt)) <= 0.10
            raise ValueError(name)
        if reconvert and put_on.any():
            m = put_on & trigger(reconvert)
            if m.any():
                tau = max((exp_p-t)*365/252/365, 1e-6)
                ivt = IV[:,t] + skew_p*math.sqrt(max(tau,0.01)/T0p)
                val = S.bs_put(s,Kp,tau,ivt)
                cash[m] -= sh*val[m] + sh*s[m]*(1+0.00075)
                shares[m] += sh; put_on[m] = False
                trig_t[m] = t; trig_px[m] = s[m]
        if uncover and call_on.any():
            m = call_on & trigger(uncover)
            if m.any():
                tau = max((exp_c-t)*365/252/365, 1e-6)
                ivt = IV[:,t] + skew_c*math.sqrt(max(tau,0.01)/T0c)
                val = bs_call(s,Kc,tau,ivt)
                cash[m] -= sh*val[m]; call_on[m] = False
                trig_t[m] = t; trig_px[m] = s[m]
        W[:,t] = mark(t)
    return W, trig_t, trig_px

def ret_dd(W):
    return W[:,H]/100-1, S.maxdd(W)

def stats(W, Wc=None):
    r,dd = ret_dd(W)
    out = dict(mean_ret=float(r.mean()),median_ret=float(np.median(r)),
               mean_dd=float(dd.mean()))
    if Wc is not None:
        rc,ddc = ret_dd(Wc)
        out.update(ret_diff=float((r-rc).mean()),dd_diff=float((dd-ddc).mean()),
                   median_ret_diff=float(np.median(r-rc)),
                   ret_diff_ci=boot_ci(r-rc,112),dd_diff_ci=boot_ci(dd-ddc,113))
    return out

def subsets(P):
    trough60 = P[:,:61].min(axis=1)
    snap = (trough60 <= 90)
    # recover to >=100 after trough within horizon
    rec = np.zeros(len(P),bool)
    for j in range(len(P)):
        tj = int(np.argmin(P[j,:61]))
        rec[j] = P[j,tj:].max() >= 100
    return dict(snapback=snap&rec, rally=P.max(axis=1)>=130,
                drawdown=P.min(axis=1)<=80, all=np.ones(len(P),bool))
