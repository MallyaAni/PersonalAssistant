#!/usr/bin/env python3
"""Test #126 destination filter stack. See ../test-126-registration.md"""
import json, csv, os, math, statistics as st
from bisect import bisect_left
BASE='/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files'
g=json.load(open(f'{BASE}/h3-paper-trading/grade_actions_history.json'))
earn=json.load(open(f'{BASE}/data/earnings_dates.json'))
prices={}
for t in g['universe']+['QQQ']:
    p=f'{BASE}/data/prices/{t}.csv'
    if not os.path.exists(p): continue
    rows=list(csv.DictReader(open(p)))
    prices[t]=[(r['Date'],float(r['Close']),float(r['Adj Close']),float(r['High']),float(r['Low'])) for r in rows]
idx={t:{d:i for i,(d,*_) in enumerate(v)} for t,v in prices.items()}
def atr(t,i,n=14):
    v=prices[t]; trs=[]
    for j in range(max(1,i-n+1),i+1):
        trs.append(max(v[j][3]-v[j][4],abs(v[j][3]-v[j-1][1]),abs(v[j][4]-v[j-1][1])))
    return sum(trs)/len(trs) if trs else None
def ema(t,i,n=21):
    v=prices[t]; k=2/(n+1); e=v[max(0,i-120)][1]
    for j in range(max(0,i-120)+1,i+1): e=v[j][1]*k+e*(1-k)
    return e
def fwd(t,i,n=20):
    v=prices[t]
    return v[i+n][2]/v[i][2]-1 if i+n<len(v) else None
def ret20(t,i):
    v=prices[t]; return v[i][2]/v[i-20][2]-1 if i>=20 else None
def earn_td(t,date):
    # trading days to next earnings using QQQ calendar approx: calendar days/1.4
    ds=[d for d in earn.get(t,{}).get('dates',[]) if d>date]
    if not ds: return None
    from datetime import date as D
    a=D.fromisoformat(date); b=D.fromisoformat(ds[0])
    return (b-a).days/1.4
resets=g['resets'][:-1]  # last has no fwd window in-sample check below
variants=['V0','V1','V2','V3','V4','V5']
series={v:[] for v in variants}; picks={v:[] for v in variants}
base={'cash':[],'randomA':[],'hold':[],'qqq':[]}
for date in resets:
    grades={}
    for t,acts in g['actions'].items():
        for a in acts:
            if a['reset_date']==date: grades[t]=a['grade']
    qi=idx['QQQ'].get(date)
    if qi is None or fwd('QQQ',qi) is None: continue
    qrs=ret20('QQQ',qi)
    cand=[]
    for t,gr in grades.items():
        if t not in prices or date not in idx[t]: continue
        i=idx[t][date]; f=fwd(t,i)
        if f is None or i<65: continue
        v=prices[t]; close=v[i][1]; a=atr(t,i)
        lo60=min(x[4] for x in v[i-60:i]); hi60=max(x[3] for x in v[i-60:i])
        cand.append(dict(t=t,gr=gr,f=f,rs=(ret20(t,i)-qrs) if ret20(t,i) is not None else None,
            room=(hi60-close)/a, safety=(close-lo60)/a, ext=(close-ema(t,i))/a,
            atsup=(close-lo60)/a<=1.0, breakout=close>hi60, earn=earn_td(t,date),
            earn_known=t in earn and bool(earn[t].get('dates'))))
    A=[c for c in cand if c['gr'] in ('A','A+') and c['rs'] is not None]
    below=[c for c in cand if c['gr'] not in ('A','A+')]
    if not A: continue
    ranked=sorted(cand,key=lambda c:-(c['rs'] if c['rs'] is not None else -9))
    rank={c['t']:i+1 for i,c in enumerate(ranked)}; decile=math.ceil(0.10*len(ranked))
    def pick(pool,key):
        return max(pool,key=key) if pool else None
    pools={
     'V0':[c for c in A if rank[c['t']]<=decile and c['room']>=1.5 and c['safety']>=0.5 and c['ext']<=1.0 and c['earn_known'] and c['earn'] is not None and c['earn']>5],
     'V1':[c for c in A if (c['atsup'] or c['breakout']) and (c['room']>=1.5 or c['breakout'])],
     'V3':[c for c in A if c['room']>=1.5],
     'V4':A,
    }
    pools['V2']=[c for c in pools['V1'] if c['earn'] is None or c['earn']>5]
    pools['V5']=pools['V2']
    keys={'V0':lambda c:c['rs'],'V1':lambda c:c['room'],'V2':lambda c:c['room'],
          'V3':lambda c:c['rs'],'V4':lambda c:c['rs'],'V5':lambda c:c['rs']}
    for v in variants:
        p=pick(pools[v],keys[v])
        series[v].append((p['f']-0.0015) if p else 0.0); picks[v].append(p['t'] if p else None)
    base['cash'].append(0.0); base['randomA'].append(st.mean(c['f'] for c in A))
    base['hold'].append(st.mean(c['f'] for c in below) if below else 0.0)
    base['qqq'].append(fwd('QQQ',qi))
def stats(s):
    eq=1; peak=1; dd=0
    for r in s: eq*=1+r; peak=max(peak,eq); dd=min(dd,eq/peak-1)
    h=len(s)//2
    return dict(n=len(s),mean=st.mean(s),median=st.median(s),total=eq-1,maxdd=dd,
                h1=st.mean(s[:h]),h2=st.mean(s[h:]))
out={'resets':len(base['cash']),'variants':{},'baselines':{k:stats(v) for k,v in base.items()}}
ra=out['baselines']['randomA']
for v in variants:
    s=stats(series[v]); s['picks']=sum(1 for p in picks[v] if p); s['pick_rate']=s['picks']/len(picks[v])
    s['bars']={'beat_cash':s['mean']>0,'beat_randomA':s['mean']>ra['mean'],
      'beat_hold':s['mean']>out['baselines']['hold']['mean'],
      'both_halves':s['h1']>ra['h1'] and s['h2']>ra['h2'],
      'dd_ok':s['maxdd']>=ra['maxdd']-0.05,'usable':s['pick_rate']>=0.30}
    s['pass']=all(s['bars'].values()); out['variants'][v]=s
    print(v,{k:(round(x,4) if isinstance(x,float) else x) for k,x in s.items()})
for k,v in out['baselines'].items(): print(k,{x:round(y,4) for x,y in v.items()})
json.dump(out,open(os.path.join(os.path.dirname(__file__),'summary.json'),'w'),indent=1)
