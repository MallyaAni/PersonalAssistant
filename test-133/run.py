import json,csv,urllib.request,statistics,os
from datetime import date
G=os.path.expanduser("~/workspace/goals/daily-end-of-day-stock-analysis")
def bars(t):
    u=f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range=5y&interval=1d"
    req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
    d=json.load(urllib.request.urlopen(req,timeout=30))["chart"]["result"][0]
    ts=d["timestamp"]; q=d["indicators"]["quote"][0]
    out=[]
    for i,tm in enumerate(ts):
        if q["close"][i] is None: continue
        out.append((date.fromtimestamp(tm).isoformat(),q["close"][i],q["volume"][i] or 0))
    return out
cache={}
def B(t):
    if t not in cache:
        try: cache[t]=bars(t)
        except Exception as e: cache[t]=[]; print("fail",t,e)
    return cache[t]
def idx(b,d):
    # first index >= d
    import bisect
    ds=[x[0] for x in b]; i=bisect.bisect_left(ds,d)
    return i if i<len(b) else None
def ema(vals,n):
    k=2/(n+1); e=vals[0]
    for v in vals[1:]: e=v*k+e*(1-k)
    return e
qqq=B("QQQ"); qmap={d:i for i,(d,_,_) in enumerate(qqq)}
def qret(d0,h):
    i=qmap.get(d0)
    if i is None or i+h>=len(qqq): return None
    return (qqq[i+h][1]/qqq[i][1]-1)*100
def summ(name,rows):
    # rows: (r1,r5,qr1,qr5)
    out={}
    for h,ri,qi in [(1,0,2),(5,1,3)]:
        v=[r[ri]- (r[qi] or 0) for r in rows if r[ri] is not None]
        if v: out[h]=(round(statistics.mean(v),2),round(100*sum(x>0 for x in v)/len(v),1),len(v))
    print(name,out); return out
res={}
# Q + K proxy from earnings_dates
ed=json.load(open(f"{G}/files/data/earnings_dates.json"))
cells={k:[] for k in ["Q_runup","Q_norunup","Q_ext21","Q_below21","K_big_up","K_big_down","K_small"]}
for t,info in ed.items():
    if t in ("QQQ","SPY"): continue
    b=B(t)
    if len(b)<60: continue
    closes=[x[1] for x in b]
    for d in info.get("dates",[]):
        if d<"2022-01-01" or d>"2026-12-18": continue
        i=idx(b,d)
        if i is None or i<25 or i+6>=len(b): continue
        # assume reaction = session i (date may be AMC/BMO unknown, labeled)
        pre=b[i-1][1]; ret5=(pre/b[i-6][1]-1)*100
        e21=ema(closes[max(0,i-60):i],21)
        r1=(b[i+1][1]/b[i][1]-1)*100; r5=(b[i+5][1]/b[i][1]-1)*100
        row=(r1,r5,qret(b[i][0],1),qret(b[i][0],5))
        cells["Q_runup" if ret5>5 else "Q_norunup"].append(row)
        cells["Q_ext21" if pre>e21 else "Q_below21"].append(row)
        react=(b[i][1]/pre-1)*100
        cells["K_big_up" if react>5 else "K_big_down" if react<-5 else "K_small"].append(row)
for k,v in cells.items(): res[k]=summ(k,v)
# M macro
cal=json.load(open(f"{G}/files/h3-paper-trading/catalyst_calendar.json"))
for ev in ["fomc","cpi","jobs"]:
    rows=[]; fade=[]
    for d in cal.get(ev,[]):
        if d<"2022-01-01" or d>"2026-12-18": continue
        i=idx(qqq,d)
        if i is None or i<1 or i+5>=len(qqq): continue
        day=(qqq[i][1]/qqq[i-1][1]-1)*100
        r1=(qqq[i+1][1]/qqq[i][1]-1)*100; r5=(qqq[i+5][1]/qqq[i][1]-1)*100
        rows.append((r1,r5,0,0))
        fade.append(((-r1 if day>0 else r1),(-r5 if day>0 else r5),0,0))
    res[f"M_{ev}_follow"]=summ(f"M_{ev}_follow_next",rows)
    res[f"M_{ev}_fade"]=summ(f"M_{ev}_fade_next",fade)
# P squeeze
si=list(csv.DictReader(open(f"{G}/files/group7_short_interest.csv")))
pcells={k:[] for k in ["P_hiDTC_break","P_hiDTC_nobreak","P_loDTC_break"]}
for r in si:
    try: dtc=float(r["days_to_cover"])
    except: continue
    t=r["ticker"]; b=B(t)
    if len(b)<60: continue
    i=idx(b,r["publication_date"])
    if i is None or i<25 or i+5>=len(b): continue
    brk=b[i][1]>max(x[1] for x in b[i-20:i])
    r1=(b[i+1][1]/b[i][1]-1)*100; r5=(b[i+5][1]/b[i][1]-1)*100
    row=(r1,r5,qret(b[i][0],1),qret(b[i][0],5))
    if dtc>=5 and brk: pcells["P_hiDTC_break"].append(row)
    elif dtc>=5: pcells["P_hiDTC_nobreak"].append(row)
    elif brk: pcells["P_loDTC_break"].append(row)
for k,v in pcells.items(): res[k]=summ(k,v)
# L expiry Fridays
import datetime
exp=[]; other=[]
for i,(d,c,v) in enumerate(qqq):
    if i<1 or i+5>=len(qqq): continue
    dt=date.fromisoformat(d)
    if dt.weekday()!=4: continue
    isexp=15<=dt.day<=21
    r1=(qqq[i+1][1]/c-1)*100; r5=(qqq[i+5][1]/c-1)*100
    (exp if isexp else other).append((r1,r5,0,0))
res["L_expiryFri"]=summ("L_expiryFri_QQQnext",exp)
res["L_otherFri"]=summ("L_otherFri_QQQnext",other)
json.dump({k:{str(h):v for h,v in val.items()} for k,val in res.items()},open(os.path.expanduser("~/workspace/stock-system/test-133/results.json"),"w"),indent=1)
print("done tickers cached",len(cache))
