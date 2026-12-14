#!/usr/bin/env python3
"""Test #124 downside VWAP stretch + reclaim. See registration."""
import json, urllib.request, datetime, statistics, collections, os
TICKERS="IREN CRWV NBIS APLD CIFR WULF CORZ HUT NVDA AMD AVGO MRVL MU SNDK CLS SMCI ALAB CRDO ANET VRT ASTS AVAV QQQ".split()
ET=datetime.timezone(datetime.timedelta(hours=-5))
def fetch(t,interval,range_):
    u=f'https://query1.finance.yahoo.com/v8/finance/chart/{t}?interval={interval}&range={range_}&includePrePost=false'
    req=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
    r=json.load(urllib.request.urlopen(req))['chart']['result'][0]
    q=r['indicators']['quote'][0]; bars=[]
    for ts,o,h,l,c,v in zip(r['timestamp'],q['open'],q['high'],q['low'],q['close'],q['volume']):
        if None in (o,h,l,c) or not v: continue
        dt=datetime.datetime.fromtimestamp(ts,ET)
        bars.append(dict(dt=dt,o=o,h=h,l=l,c=c,v=v))
    return bars

def stats(xs):
    if not xs: return dict(n=0)
    return dict(n=len(xs),mean=round(statistics.mean(xs)*100,3),
        median=round(statistics.median(xs)*100,3),
        hit=round(sum(1 for x in xs if x>0)/len(xs)*100,1))

data={}
for t in TICKERS:
    intra=fetch(t,'5m','60d'); daily=fetch(t,'1d','1y')
    # daily closes list + 9ema prior
    days=collections.defaultdict(list)
    for b in intra:
        if datetime.time(9,30)<=b['dt'].time()<datetime.time(16,0):
            days[b['dt'].date()].append(b)
    # exclude today incomplete? keep only days with bar >=15:55
    days={d:bs for d,bs in days.items() if bs[-1]['dt'].time()>=datetime.time(15,55)}
    dclose={b['dt'].date():b for b in daily}
    ddates=sorted(dclose)
    ema={}; e=None
    for d in ddates:
        c=dclose[d]['c']; e=c if e is None else c*0.2+e*0.8; ema[d]=e
    data[t]=dict(days=days,dclose=dclose,ddates=ddates,ema=ema)
    print(t,len(days),'sessions',min(days),max(days))

def forward(t,day,entry_price,entry_idx,bars):
    """returns dict horizon->(ret,drawdown)"""
    dclose,ddates=data[t]['dclose'],data[t]['ddates']
    out={}
    lows=[b['l'] for b in bars[entry_idx:]]
    out['close']=(bars[-1]['c']/entry_price-1, min(lows)/entry_price-1)
    future=[d for d in ddates if d>day]
    for name,k in [('next',1),('plus5',5)]:
        if len(future)>=k:
            fd=future[k-1]
            dl=[dclose[d]['l'] for d in future[:k]]
            out[name]=(dclose[fd]['c']/entry_price-1,
                       min(min(lows),min(dl))/entry_price-1)
    return out

results={}
for thr in (-0.03,-0.04,-0.05):
    events=[]  # reclaim events with stretch comparison
    censored=0; stretch_only=[]
    for t in TICKERS:
        for day,bars in sorted(data[t]['days'].items()):
            cum=vol=0; vwap=[]
            for b in bars:
                cum+=(b['h']+b['l']+b['c'])/3*b['v']; vol+=b['v']; vwap.append(cum/vol)
            si=next((i for i,b in enumerate(bars) if b['c']/vwap[i]-1<=thr),None)
            if si is None: continue
            prior=[d for d in data[t]['ddates'] if d<day]
            regime='up' if prior and data[t]['dclose'][prior[-1]]['c']>data[t]['ema'][prior[-1]] else 'down'
            ri=next((i for i in range(si+1,len(bars)) if bars[i]['c']>vwap[i]),None)
            sf=forward(t,day,bars[si]['c'],si,bars)
            stretch_only.append(dict(ticker=t,day=str(day),regime=regime,fwd=sf))
            if ri is None: censored+=1; continue
            rf=forward(t,day,bars[ri]['c'],ri,bars)
            events.append(dict(ticker=t,day=str(day),regime=regime,
                stretch_time=bars[si]['dt'].strftime('%H:%M'),
                reclaim_time=bars[ri]['dt'].strftime('%H:%M'),
                stretch_ext=round((bars[si]['c']/vwap[si]-1)*100,2),
                reclaim_fwd=rf,stretch_fwd=sf))
    # matched baseline: all ticker-days entered at reclaim clock time
    base=collections.defaultdict(list)
    for ev in events:
        hh,mm=map(int,ev['reclaim_time'].split(':'))
        for t in TICKERS:
            for day,bars in data[t]['days'].items():
                idx=[i for i,b in enumerate(bars) if b['dt'].hour==hh and b['dt'].minute==mm]
                if not idx: continue
                f=forward(t,day,bars[idx[0]]['c'],idx[0],bars)
                for hz in f: base[hz].append(f[hz][0])
    def agg(evs,key):
        o={}
        for hz in ('close','next','plus5'):
            o[hz]=dict(ret=stats([e[key][hz][0] for e in evs if hz in e[key]]),
                       dd_mean=round(statistics.mean([e[key][hz][1] for e in evs if hz in e[key]])*100,3) if any(hz in e[key] for e in evs) else None)
        return o
    pooled=dict(reclaim=agg(events,'reclaim_fwd'),stretch=agg(events,'stretch_fwd'),
        baseline={hz:stats(v) for hz,v in base.items()},
        excess_next_mean=round((statistics.mean([e['reclaim_fwd']['next'][0] for e in events if 'next' in e['reclaim_fwd']])
            -statistics.mean(base['next']))*100,3) if events and base['next'] else None)
    per={}
    for t in TICKERS:
        evs=[e for e in events if e['ticker']==t]
        if evs: per[t]=dict(n=len(evs),reclaim=agg(evs,'reclaim_fwd'),stretch=agg(evs,'stretch_fwd'))
    regimes={r:dict(n=len([e for e in events if e['regime']==r]),
        reclaim=agg([e for e in events if e['regime']==r],'reclaim_fwd')) for r in ('up','down')}
    unc={}
    for hz in ('close','next','plus5'):
        xs=[e['fwd'][hz][0] for e in stretch_only if hz in e['fwd']]
        unc[hz]=dict(ret=stats(xs),dd_mean=round(statistics.mean([e['fwd'][hz][1] for e in stretch_only if hz in e['fwd']])*100,3))
    results[str(thr)]=dict(n_events=len(events),censored_no_reclaim=censored,
        stretch_unconditional=unc,
        n_stretch_days=len(stretch_only),pooled=pooled,per_ticker=per,regimes=regimes,
        events=[{k:v for k,v in e.items() if k not in ('reclaim_fwd','stretch_fwd')} for e in events])
    print(thr,'events',len(events),'censored',censored,json.dumps(pooled))

json.dump(results,open(os.path.join(os.path.dirname(__file__),'summary.json'),'w'),indent=1)
print('written summary.json')
