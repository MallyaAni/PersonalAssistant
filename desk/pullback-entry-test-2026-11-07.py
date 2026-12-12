#!/usr/bin/env python3
"""
Pullback-entry test (Track A of the combined Strong-Buy handling) — Ani-approved.
Paper only. No trades placed.

Finding being handled: Strong Buy on a volatile name fires at a peak, so buying
there is chasing. V5m +2.8% maxDD -63.6%; V6b (weekly-21-EMA exit) +97.7%
maxDD -69.4%, 12 trades. Wider exit did not fix it.

Combined rule, fixed in advance, no tuning after seeing results:
  1. Strict 8-condition Strong Buy on a volatile name = WATCH, not a buy.
     No shares bought on the trigger day.
  2. Entry only on a pullback + reclaim within the next 10 trading days:
     - Pullback touch: daily CLOSE <= daily 21 EMA (close-based, chosen for
       consistency with the close-based signals; intraday low is NOT used).
     - Reclaim: a later daily CLOSE back above the daily 21 EMA, within
       10 trading days of the trigger. Enter at that reclaim close.
     - If no pullback+reclaim within 10 trading days, the trigger expires.
     - A fresh Strong Buy while a watch is active resets the watch (new
       trigger, new 10-day window, touched reset).
  3. Exit: weekly close below the 21 EMA (Friday close, exit Friday close —
     same as V6b, the best exit so far). No exit on the entry day itself.
  4. Park: 100% in SPY (Adj Close, total return) when flat. Single-position.
     Tie-break FIXED in advance: highest 20-day momentum if two names
     reclaim on the same day.
  Blend: 80% SPY buy-hold / 20% pullback sleeve (cash when flat), daily
     rebalanced — same method as blended test B1-B3 and V6 blends.

Universe: volatile/high-beta names only (17, same as V5/V6).
Window: 2022-10-03 to 2026-11-06. Start capital $10,000. Costs 7.5 bps/side,
no slippage/tax, no look-ahead, entry/exit at signal close.
Catalyst guard: only the known 2026-10-27->11-06 midterm window, as in prior
runs (it is inside the strict_buy definition). Earlier years guard OFF.
No fundamental data used (price/volume only) — fundamental score left blank
per the skill, not filled with a neutral placeholder.
The put-selling leg (Track B) is NOT part of this backtest: historical options
premiums/IV are not in price data and must not be approximated/invented. It is
tracked forward on paper only, separately (put-paper-tracking.md).
"""
import pandas as pd, numpy as np, os, json

DATA = "/tmp/pullback/prices"
OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST = 0.00075
START_CAP = 10000.0
GUARD_START = pd.Timestamp("2026-10-27"); GUARD_END = pd.Timestamp("2026-11-06")
TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
VOLATILE = ["IREN","CRWV","NBIS","APLD","CIFR","WULF","CORZ","MU","WDC","STX","SNDK","AMD","COHR","CRDO","LRCX","NVDA","PLTR"]
PULLBACK_DAYS = 10

def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()

def load(t):
    df = pd.read_csv(f"{DATA}/{t}.csv", index_col=0, parse_dates=True)
    return df[~df.index.duplicated(keep="last")].sort_index()

prices={}; adj={}; vols={}; highs={}; lows={}
for t in TICKERS:
    try:
        df=load(t); prices[t]=df["Close"]; adj[t]=df["Adj Close"] if "Adj Close" in df else df["Close"]
        vols[t]=df["Volume"]; highs[t]=df["High"]; lows[t]=df["Low"]
    except Exception as e:
        print("skip", t, e)
cal = prices["SPY"].index
assert abs(float(prices["SPY"].loc["2025-10-27"]) - 685.24) < 0.05
assert abs(float(prices["SPY"].loc["2026-11-06"]) - 735.29) < 0.05
assert abs(float(prices["QQQ"].loc["2025-10-27"]) - 628.09) < 0.05
assert abs(float(prices["QQQ"].loc["2026-11-06"]) - 656.10) < 0.05
print("data OK: SPY 2025-10-27", float(prices["SPY"].loc["2025-10-27"]),
      "-> 2026-11-06", float(prices["SPY"].loc["2026-11-06"]))

qqq_close = prices["QQQ"].reindex(cal)
qqq_sma200 = qqq_close.rolling(200).mean()
qqq_ret3y = qqq_close/qqq_close.shift(756)-1

def weekly_ema21(t):
    c=prices[t].reindex(cal)
    wk=c.resample("W-FRI").last()
    return ema(wk,21).reindex(cal)

WK_E21={t: weekly_ema21(t) for t in TICKERS}
week_end=set()
for i,dt in enumerate(cal):
    if i==len(cal)-1 or cal[i+1].isocalendar().week != dt.isocalendar().week or cal[i+1].year != dt.year:
        week_end.add(i)

def build_signals(t):
    c=prices[t].reindex(cal); h=highs[t].reindex(cal); l=lows[t].reindex(cal); v=vols[t].reindex(cal)
    e9=ema(c,9); e21=ema(c,21); e50=ema(c,50); sma200=c.rolling(200).mean()
    vol20=v.rolling(20).mean()
    pivot=((h.shift(1)+l.shift(1)+c.shift(1))/3)
    wk=c.resample("W-FRI").last(); wk_h=h.resample("W-FRI").max(); wk_l=l.resample("W-FRI").min()
    lh=(wk_h<wk_h.shift(1))&(wk_h.shift(1)<wk_h.shift(2))
    ll=(wk_l<wk_l.shift(1))&(wk_l.shift(1)<wk_l.shift(2))
    downtrend_wk=(lh&ll).reindex(cal, method="ffill")
    weekly_ok=~downtrend_wk.fillna(False)
    conf=((c>pivot).astype(int)+(c>e21).astype(int)+(v>vol20).astype(int)+(e9>e21).astype(int))
    qqq_h=highs["QQQ"].reindex(cal); qqq_l=lows["QQQ"].reindex(cal)
    qqq_pivot=((qqq_h.shift(1)+qqq_l.shift(1)+qqq_close.shift(1))/3)
    qqq_gate=qqq_close>qqq_pivot
    guard=(cal>=GUARD_START)&(cal<=GUARD_END)
    two_up=(c>e9)&(c.shift(1)>e9.shift(1))&(c.shift(2)<=e9.shift(2))
    ret12m=c/c.shift(252)-1
    hurst=((e9>e21).astype(int)+(ret12m>0).astype(int)+(e50>sma200).astype(int))
    regime_up=(qqq_ret3y>0)|(qqq_close/qqq_close.shift(252)-1>0)
    strict_buy=two_up&(conf>=2)&weekly_ok&qqq_gate&(~guard)&(v>vol20)&(c>sma200)&(qqq_close>qqq_sma200)&(hurst>=2)&regime_up
    return pd.DataFrame({"close":c,"adj":adj[t].reindex(cal),"ema9":e9,"ema21":e21,
                         "strict_buy":strict_buy.fillna(False)})

SIG={t: build_signals(t) for t in prices}
def momentum(t,i):
    c=SIG[t]["close"]
    return float(c.iloc[i]/c.iloc[i-20]-1) if i>=20 else 0.0

def stats(values, dates):
    v=np.array(values,dtype=float); d=pd.DatetimeIndex(dates)
    total=v[-1]/v[0]-1
    rets=np.diff(v)/v[:-1]
    sharpe=float(np.mean(rets)/np.std(rets)*np.sqrt(252)) if np.std(rets)>0 else 0.0
    peak=np.maximum.accumulate(v); dd=v/peak-1; mdd=float(dd.min())
    yrs=(d[-1]-d[0]).days/365.25
    ann=(1+total)**(1/yrs)-1 if yrs>0 else 0
    calmar=float(ann/abs(mdd)) if mdd!=0 else 0.0
    return {"total":float(total),"final":float(v[-1]),"ann":float(ann),"sharpe":float(sharpe),"maxDD":float(mdd),"calmar":float(calmar)}

PERIODS_GATE={
 "G1 2022-10-03-2023-12-29": ("2022-10-03","2023-12-29"),
 "G2 2024-01-02-2025-10-24": ("2024-01-02","2025-10-24"),
 "G3 2025-10-27-2026-11-06": ("2025-10-27","2026-11-06"),
}
def subperiod_stats(values, dates):
    out={}; v=pd.Series(values, index=pd.DatetimeIndex(dates))
    for name,(a,b) in PERIODS_GATE.items():
        s=v.loc[a:b]
        out[name]=stats(s.values, s.index) if len(s)>=2 else None
    return out

start_idx = cal.get_loc("2022-10-03")
cal_w = cal[start_idx:]
spy_adj = adj["SPY"].reindex(cal)

def run_pullback(park="SPY", cost=COST):
    """Single-position pullback barbell. park='SPY': hold SPY Adj when flat.
    park=None: cash when flat (sleeve for the blend)."""
    value=START_CAP; holding=None; entry_px=None; entry_val=None; entry_date=None
    entry_idx=None; trigger_px=None; trigger_date=None; touch_px=None
    park_shares=0.0
    values=[]; trades=[]; triggers=[]  # trigger log
    watches={}  # t -> dict(trigger_idx, trigger_px, trigger_date, touched, touch_idx, touch_px)
    vol_days=0; park_days=0; cash_days=0
    n_triggers=0; n_entries=0; n_expired=0; n_skipped_holding=0
    for i,dt in enumerate(cal):
        in_window = i >= start_idx
        # 1) holding: mark to market, check weekly-21-EMA exit (not on entry day)
        if holding:
            s=SIG[holding]
            prev=float(s["close"].iloc[i-1]) if i>0 else float(s["close"].iloc[i])
            cur=float(s["close"].iloc[i])
            value=value*(cur/prev)
            if in_window: vol_days+=1
            if i != entry_idx and i in week_end:
                w = WK_E21[holding].iloc[i]
                if not np.isnan(w) and cur < float(w):
                    exit_val=value*(1-cost)
                    trades.append({"ticker":holding,"trigger":str(trigger_date.date()) if trigger_date is not None else "",
                                   "trigger_px":trigger_px,"in":str(entry_date.date()),"out":str(dt.date()),
                                   "in_px":entry_px,"out_px":cur,"net":exit_val/entry_val-1,
                                   "hold_days":i-entry_idx,
                                   "pullback_depth_pct":(trigger_px-entry_px)/trigger_px*100 if trigger_px else None,
                                   "touch_px":touch_px})
                    value=exit_val; holding=None; entry_px=None; entry_val=None; entry_date=None
                    entry_idx=None; trigger_px=None; trigger_date=None; touch_px=None
        elif park and park_shares>0:
            value=park_shares*float(spy_adj.iloc[i])
            if in_window: park_days+=1
        elif park is None:
            if in_window: cash_days+=1
        # 2) watches: new triggers, pullback touch, expiry — tracked even while
        #    holding (a reclaim while holding is counted as skipped-holding)
        if in_window:
            for t in VOLATILE:
                if t not in SIG: continue
                if bool(SIG[t]["strict_buy"].iloc[i]):
                    n_triggers+=1
                    watches[t]={"trigger_idx":i,"trigger_px":float(SIG[t]["close"].iloc[i]),
                                "trigger_date":dt,"touched":False,"touch_idx":None,"touch_px":None,
                                "outcome":"pending"}
                    triggers.append({"ticker":t,"trigger_date":str(dt.date()),
                                     "trigger_px":float(SIG[t]["close"].iloc[i]),"outcome":"pending"})
            # expiry + touch, evaluated for every active watch
            for t in list(watches.keys()):
                w=watches[t]
                age=i-w["trigger_idx"]
                if age> PULLBACK_DAYS:
                    n_expired+=1
                    w["outcome"]="expired"
                    # mark the latest matching pending trigger row expired
                    for row in reversed(triggers):
                        if row["ticker"]==t and row["trigger_date"]==str(w["trigger_date"].date()) and row["outcome"]=="pending":
                            row["outcome"]="expired"; break
                    del watches[t]
        # 3) entry candidates: watches that touched the 21 EMA and reclaim today
        if holding is None and in_window:
            cands=[]
            for t in list(watches.keys()):
                w=watches[t]
                age=i-w["trigger_idx"]
                if age<1 or age> PULLBACK_DAYS: continue
                s=SIG[t]; cur=float(s["close"].iloc[i]); e21=float(s["ema21"].iloc[i])
                if not w["touched"]:
                    if cur<=e21:
                        w["touched"]=True; w["touch_idx"]=i; w["touch_px"]=cur
                    continue
                # touched earlier, reclaim today?
                if cur>e21:
                    cands.append((momentum(t,i), t))
            if cands:
                cands.sort(reverse=True); t=cands[0][1]
                w=watches[t]
                px=float(SIG[t]["close"].iloc[i])
                if park and park_shares>0:
                    value=park_shares*float(spy_adj.iloc[i])*(1-cost); park_shares=0.0
                invest=value*(1-cost)
                holding=t; entry_px=px; entry_val=invest; entry_date=dt; entry_idx=i
                trigger_px=w["trigger_px"]; trigger_date=w["trigger_date"]; touch_px=w["touch_px"]
                n_entries+=1
                for row in reversed(triggers):
                    if row["ticker"]==t and row["trigger_date"]==str(trigger_date.date()) and row["outcome"]=="pending":
                        row["outcome"]="entered"; row["entry_date"]=str(dt.date()); row["entry_px"]=px; break
                del watches[t]
                # other reclaim candidates today are skipped (single position)
                for _mom, t2 in cands[1:]:
                    n_skipped_holding+=1
                    for row in reversed(triggers):
                        if row["ticker"]==t2 and row["outcome"]=="pending":
                            row["outcome"]="skipped-holding"; break
                    if t2 in watches: del watches[t2]
            elif park and park_shares==0:
                park_shares=(value*(1-cost))/float(spy_adj.iloc[i])
                value=park_shares*float(spy_adj.iloc[i])
        # reclaim while holding: count as skipped (watch expires on its own clock)
        if holding is not None and in_window:
            for t in list(watches.keys()):
                w=watches[t]
                age=i-w["trigger_idx"]
                if age<1 or age> PULLBACK_DAYS: continue
                s=SIG[t]; cur=float(s["close"].iloc[i]); e21=float(s["ema21"].iloc[i])
                if not w["touched"]:
                    if cur<=e21:
                        w["touched"]=True; w["touch_idx"]=i; w["touch_px"]=cur
                elif cur>e21:
                    n_skipped_holding+=1
                    for row in reversed(triggers):
                        if row["ticker"]==t and row["outcome"]=="pending":
                            row["outcome"]="skipped-holding"; break
                    del watches[t]
        values.append(value)
    # watches still pending at end of window
    n_pending=sum(1 for r in triggers if r["outcome"]=="pending")
    return {"values":values,"trades":trades,"triggers":triggers,"vol_days":vol_days,
            "park_days":park_days,"cash_days":cash_days,"open":holding,
            "n_triggers":n_triggers,"n_entries":n_entries,"n_expired":n_expired,
            "n_skipped_holding":n_skipped_holding,"n_pending":n_pending}

def slice_norm(res):
    v=res["values"][start_idx:]; d=cal_w
    scale=START_CAP/v[0]
    return [x*scale for x in v], d

def daily_rets(values):
    v=np.array(values,dtype=float); return np.concatenate([[0.0], np.diff(v)/v[:-1]])

def spy_vs_trade_windows(trades):
    vol_comp=1.0; spy_comp=1.0
    for tr in trades:
        vol_comp *= (1+tr["net"])
        a=float(spy_adj.loc[tr["in"]]); b=float(spy_adj.loc[tr["out"]])
        spy_comp *= (b/a)
    return vol_comp-1, spy_comp-1

results={}
def record(name, values, dates, extra=None):
    st=stats(values, dates)
    rec={"overall":st, "gate":subperiod_stats(values, dates)}
    if extra: rec.update(extra)
    results[name]=rec
    print(name, f"total {st['total']*100:.2f}% final ${st['final']:,.0f} ann {st['ann']*100:.1f}% "
          f"Sharpe {st['sharpe']:.2f} maxDD {st['maxDD']*100:.1f}% Calmar {st['calmar']:.2f}")
    return rec

def bench_curve(t):
    s=adj[t].reindex(cal).loc["2022-10-03":"2026-11-06"]
    return [x*(START_CAP/s.iloc[0]) for x in s.values], s.index
spy_v, spy_d = bench_curve("SPY"); qqq_v, qqq_d = bench_curve("QQQ")
record("BENCH_SPY", spy_v, spy_d)
record("BENCH_QQQ", qqq_v, qqq_d)
spy_r=daily_rets(spy_v)

for t in VOLATILE:
    n=int(SIG[t]["strict_buy"].loc["2022-10-03":"2026-11-06"].sum())
    print("strict buys", t, n)
print("total strict buys (volatile universe, window):",
      sum(int(SIG[t]["strict_buy"].loc["2022-10-03":"2026-11-06"].sum()) for t in VOLATILE))

# full pullback barbell, park in SPY
r=run_pullback(park="SPY")
v,_=slice_norm(r)
rf=run_pullback(park="SPY", cost=0.0)
vf,_=slice_norm(rf)
wins=[t for t in r["trades"] if t["net"]>0]
losses=[t for t in r["trades"] if t["net"]<=0]
vol_c, spy_c = spy_vs_trade_windows(r["trades"])
tot_days=len(cal_w)
record("PULLBACK", v, cal_w, extra={
    "trades":len(r["trades"]),
    "n_triggers":r["n_triggers"], "n_entries":r["n_entries"],
    "n_expired":r["n_expired"], "n_skipped_holding":r["n_skipped_holding"],
    "n_pending_end":r["n_pending"],
    "pct_triggers_entered":r["n_entries"]/r["n_triggers"] if r["n_triggers"] else None,
    "win_rate":len(wins)/len(r["trades"]) if r["trades"] else None,
    "avg_win":float(np.mean([t["net"] for t in wins])) if wins else None,
    "avg_loss":float(np.mean([t["net"] for t in losses])) if losses else None,
    "avg_hold_days":float(np.mean([t["hold_days"] for t in r["trades"]])) if r["trades"] else None,
    "median_hold_days":float(np.median([t["hold_days"] for t in r["trades"]])) if r["trades"] else None,
    "avg_pullback_depth_pct":float(np.mean([t["pullback_depth_pct"] for t in r["trades"] if t["pullback_depth_pct"] is not None])) if r["trades"] else None,
    "vol_days":r["vol_days"], "park_days":r["park_days"],
    "pct_time_volatile":r["vol_days"]/tot_days if tot_days else None,
    "pct_time_parked_SPY":r["park_days"]/tot_days if tot_days else None,
    "frictionless_total":stats(vf, cal_w)["total"],
    "volatile_trades_compounded":vol_c, "spy_over_same_windows":spy_c,
    "open":r["open"]})
pd.DataFrame(r["trades"]).to_csv(f"{OUT}/trades_pullback.csv", index=False)
pd.DataFrame(r["triggers"]).to_csv(f"{OUT}/triggers_pullback.csv", index=False)

# blend: 80% SPY + 20% pullback sleeve (cash when flat), daily rebalanced
rs=run_pullback(park=None)
vs,_=slice_norm(rs)
sr=daily_rets(vs)
port=[START_CAP]
for k in range(1, len(spy_v)):
    port.append(port[-1]*(1+0.80*spy_r[k]+0.20*sr[k]))
record("PULLBACK-blend_80SPY_20sleeve", port, cal_w,
       extra={"w_spy":0.80, "sleeve_trades":len(rs["trades"]),
              "sleeve_triggers":rs["n_triggers"], "sleeve_entries":rs["n_entries"]})
pd.DataFrame(rs["trades"]).to_csv(f"{OUT}/trades_pullback_sleeve.csv", index=False)

for name, rec in results.items():
    o=rec["overall"]
    rec["on_523k"]={"final_523k":523000*(1+o["total"]), "maxDD_dollars_523k":523000*abs(o["maxDD"])}

json.dump(results, open("/tmp/pullback_results.json","w"), indent=1, default=str)
print("done")
