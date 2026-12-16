import json,urllib.request,datetime,statistics,os
G=json.load(open('/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/grade_actions_daily.json'))
uni=[t for t in G['universe'] if t not in ('QQQ','SCHD','XLE')]
def fetch(t):
 cache=f'/tmp/ohlc_{t}.json'
 if os.path.exists(cache): return json.load(open(cache))
 u=f'https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval=1d&range=6y'
 req=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
 r=json.load(urllib.request.urlopen(req,timeout=20))['chart']['result'][0]
 q=r['indicators']['quote'][0]; rows=[]
 for ts,c,v in zip(r['timestamp'],q['close'],q['volume']):
  if c and v: rows.append([str(datetime.datetime.fromtimestamp(ts,datetime.timezone.utc).date()),c,v])
 json.dump(rows,open(cache,'w')); return rows
prices={t:fetch(t) for t in uni+['QQQ']}
grades={t:{a['date']:a['grade'] for a in G['actions'].get(t,[])} for t in uni}
events=[]
for t in uni:
 rows=prices[t]; last=-99
 for i in range(21,len(rows)-20):
  d,c,v=rows[i]
  if grades[t].get(rows[i-1][0]) not in ('A','A+'): continue
  prior=rows[i-20:i]; lvl=max(x[1] for x in prior); av=sum(x[2] for x in prior)/20
  if c>lvl and v>1.2*av and i-last>20:
   last=i
   dip=None
   for j in range(i+1,i+11):
    if rows[j][1]<=lvl: dip=rows[j][1]; break
   out=rows[i+20][1]
   events.append(dict(t=t,date=d,grade=grades[t][rows[i-1][0]],entry=c,lvl=lvl,volx=v/av,
     r5=rows[i+5][1]/c-1-.001,r10=rows[i+10][1]/c-1-.001,r20=out/c-1-.001,
     dip_fill=dip is not None, dip_r20=(out/dip-1-.001) if dip else 0.0,
     dd=min(x[1] for x in rows[i+1:i+21])/c-1,
     dip_dd=(min(x[1] for x in rows[i+1:i+21])/dip-1) if dip else 0.0))
# QQQ same dates
qq={r[0]:r[1] for r in prices['QQQ']}; qdates=[r[0] for r in prices['QQQ']]
for e in events:
 i=qdates.index(e['date']) if e['date'] in qdates else None
 e['qqq20']=(prices['QQQ'][i+20][1]/prices['QQQ'][i][1]-1) if i is not None and i+20<len(qdates) else None
def stats(xs): return dict(n=len(xs),mean=round(statistics.mean(xs)*100,2),median=round(statistics.median(xs)*100,2),win=round(sum(x>0 for x in xs)/len(xs)*100,1))
ev=[e for e in events if e['qqq20'] is not None]
half=len(ev)//2
res=dict(n=len(ev),breakout20=stats([e['r20'] for e in ev]),breakout5=stats([e['r5'] for e in ev]),breakout10=stats([e['r10'] for e in ev]),
 dip_paired20=stats([e['dip_r20'] for e in ev]),dip_fill_rate=round(sum(e['dip_fill'] for e in ev)/len(ev)*100,1),
 dip_cond20=stats([e['dip_r20'] for e in ev if e['dip_fill']]),qqq20=stats([e['qqq20'] for e in ev]),
 dd_breakout=round(statistics.mean([e['dd'] for e in ev])*100,2),dd_dip=round(statistics.mean([e['dip_dd'] for e in ev])*100,2),
 halves=[dict(n=len(h),spread_pp=round((statistics.mean([e['r20'] for e in h])-statistics.mean([e['dip_r20'] for e in h]))*100,2),
   breakout_mean=round(statistics.mean([e['r20'] for e in h])*100,2),dip_mean=round(statistics.mean([e['dip_r20'] for e in h])*100,2)) for h in (ev[:half],ev[half:])],
 by_grade={g:stats([e['r20'] for e in ev if e['grade']==g]) for g in ('A','A+') if any(e['grade']==g for e in ev)},
 cls_events=[e for e in ev if e['t']=='CLS'][-3:])
# dumb: all A/A+ days non-event forward20 (sample every day, overlapping noted)
allr=[]
for t in uni:
 rows=prices[t]
 for i in range(21,len(rows)-20):
  if grades[t].get(rows[i-1][0]) in ('A','A+'): allr.append(rows[i+20][1]/rows[i][1]-1-.001)
res['all_AA_days20']=stats(allr)
json.dump(dict(results=res,events=ev),open('/home/hatch/workspace/stock-system/test-128/results.json','w'),indent=1)
print(json.dumps(res,indent=1))
