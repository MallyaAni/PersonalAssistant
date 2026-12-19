import json,csv,urllib.request,statistics,os,bisect
from datetime import date,datetime,timezone
G=os.path.expanduser("~/workspace/goals/daily-end-of-day-stock-analysis")
def bars(t,rng,iv):
    u=f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range={rng}&interval={iv}"
    req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
    d=json.load(urllib.request.urlopen(req,timeout=30))["chart"]["result"][0]
    ts=d["timestamp"]; q=d["indicators"]["quote"][0]; out=[]
    for i,tm in enumerate(ts):
        if q["close"][i] is None: continue
        out.append((tm,q["close"][i],q["volume"][i] or 0))
    return out
cache={}
def intra(t):
    if t not in cache:
        try: cache[t]=bars(t,"60d","5m")
        except Exception as e: cache[t]=[]
    return cache[t]
def daily(t):
    k=t+"d"
    if k not in cache:
        try: cache[k]=bars(t,"1y","1d")
        except: cache[k]=[]
    return cache[k]
def ema(v,n):
    k=2/(n+1); e=v[0]
    for x in v[1:]: e=x*k+e*(1-k)
    return e
# events last 60d approx >=2026-10-20
events=[]  # (scenario,ticker,date)
ed=json.load(open(f"{G}/files/data/earnings_dates.json"))
for t,info in ed.items():
    for d in info.get("dates",[]):
        if "2026-10-20"<=d<="2026-12-18": events.append(("QK_earnings",t,d))
cal=json.load(open(f"{G}/files/h3-paper-trading/catalyst_calendar.json"))
for ev in ["fomc","cpi","jobs"]:
    for d in cal.get(ev,[]):
        if "2026-10-20"<=d<="2026-12-18": events.append((f"M_{ev}","QQQ",d))
si=list(csv.DictReader(open(f"{G}/files/group7_short_interest.csv")))
for r in si:
    if r["publication_date"]>="2026-10-01":
        try:
            if float(r["days_to_cover"])>=5: events.append(("P_hiDTC",r["ticker"],r["publication_date"]))
        except: pass
# expiry Fridays
for d in ["2026-10-16","2026-11-20","2026-12-18"]:
    events.append(("L_expiry","QQQ",d))
print("events",len(events))
cells={}
for scen,t,d in events:
    b=intra(t); db=daily(t)
    if not b or len(db)<30: continue
    # trend: daily close before d vs 21ema
    prior=[c for tm,c,v in db if date.fromtimestamp(tm).isoformat()<d]
    if len(prior)<25: continue
    trend_up=prior[-1]>ema(prior[-60:],21)
    day=[x for x in b if date.fromtimestamp(x[0]).isoformat()==d]
    if len(day)<30: continue
    # VWAP cumulative, check at bar ~10:00 ET approx index 6 (9:30 start, UTC offset unknown; use index)
    for label,idx in [("early",6),("mid",36)]:
        if idx+6>=len(day): continue
        seg=day[:idx+1]; vwap=sum(c*v for _,c,v in seg)/max(1,sum(v for _,c,v in seg))
        px=day[idx][1]; ext=(px/vwap-1)*100
        r30=(day[idx+6][1]/px-1)*100; rclose=(day[-1][1]/px-1)*100
        bucket="stretched" if ext>=1 else "flushed" if ext<=-1 else "near"
        key=f"{scen}|{label}|{'up' if trend_up else 'down'}|{bucket}"
        cells.setdefault(key,[]).append((ext,r30,rclose))
res={}
for k,v in sorted(cells.items()):
    if len(v)<3: continue
    res[k]={"n":len(v),"ext":round(statistics.mean(x[0] for x in v),2),
      "r30_hold":round(statistics.mean(x[1] for x in v),2),
      "rclose_hold":round(statistics.mean(x[2] for x in v),2),
      "trim_benefit_close":round(-statistics.mean(x[2] for x in v),2)}
    print(k,res[k])
json.dump(res,open(os.path.expanduser("~/workspace/stock-system/test-133/intraday-results.json"),"w"),indent=1)
