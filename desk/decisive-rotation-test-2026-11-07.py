#!/usr/bin/env python3
"""
Decisive rotation test — Ani-approved decision gate.
Data: yfinance daily closes 2022-01-03..2026-11-06, split-adjusted Close for signals,
Adj Close for total-return benchmarks / parked SPY/QQQ.
Signals recomputed from price data (dashboard only serves 1Y, so dashboard signals
cannot be used for longer history). Balanced proxy defined below, calibrated on
the 1Y window vs dashboard Portfolio A (+10.09%).
Costs 7.5 bps/side, no look-ahead, entry/exit at signal close.
"""
import pandas as pd, numpy as np, os, json, math
from datetime import date

DATA="/tmp/decisive/prices"
COST=0.00075
START_CAP=10000.0
GUARD_START=pd.Timestamp("2026-10-27"); GUARD_END=pd.Timestamp("2026-11-06")

TICKERS=["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
VOLATILE=["IREN","CRWV","NBIS","APLD","CIFR","WULF","CORZ","MU","WDC","STX","SNDK","AMD","COHR","CRDO","LRCX","NVDA","PLTR"]

def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()

def load(t):
    df=pd.read_csv(f"{DATA}/{t}.csv", index_col=0, parse_dates=True)
    df=df[~df.index.duplicated(keep="last")].sort_index()
    return df

# --- load & align ---
prices={}; adj={}; vols={}; highs={}; lows={}
for t in TICKERS:
    try:
        df=load(t)
        prices[t]=df["Close"]; adj[t]=df["Adj Close"] if "Adj Close" in df else df["Close"]
        vols[t]=df["Volume"]; highs[t]=df["High"]; lows[t]=df["Low"]
    except Exception as e:
        print("skip", t, e)
cal = prices["SPY"].index  # trading calendar
# QQQ series for gate
qqq_close=prices["QQQ"].reindex(cal)
qqq_ema9=ema(qqq_close,9); qqq_sma200=qqq_close.rolling(200).mean()
qqq_ret3y=qqq_close/qqq_close.shift(756)-1  # ~3y trading days

def build_signals(t):
    c=prices[t].reindex(cal)
    h=highs[t].reindex(cal); l=lows[t].reindex(cal); v=vols[t].reindex(cal)
    e9=ema(c,9); e21=ema(c,21); e50=ema(c,50); sma200=c.rolling(200).mean()
    vol20=v.rolling(20).mean()
    pivot=((h.shift(1)+l.shift(1)+c.shift(1))/3)
    # weekly: Friday close, weekly EMA9
    wk=c.resample("W-FRI").last()
    wk_h=h.resample("W-FRI").max(); wk_l=l.resample("W-FRI").min()
    # weekly NOT in downtrend = NOT (3 consecutive weeks of lower highs AND lower lows)
    lh = (wk_h < wk_h.shift(1)) & (wk_h.shift(1) < wk_h.shift(2))
    ll = (wk_l < wk_l.shift(1)) & (wk_l.shift(1) < wk_l.shift(2))
    downtrend_wk = (lh & ll).reindex(cal, method="ffill")
    weekly_ok = ~downtrend_wk.fillna(False)
    # trendline: highest high prior 60d excl last 5 vs highest high last 20d
    # compute line value at each day: anchor A = max high in [t-60, t-21], anchor B = max high in [t-20, t-1]
    # if B < A, line slopes down from A to B extended; pass if close >= line extrapolated 1 day past B
    # Trendline gate OMITTED from proxy (see report): dashboard's own trendline was
    # 'not in force' on most sampled Balanced buys, and a swing-high approximation
    # over-fired (it blocked the known 2026-09-17 IREN buy). Reclaim + confluence +
    # weekly-structure + QQQ-pivot gates below are the proxy.
    trend_pass=pd.Series(True, index=cal)
    conf = ((c>pivot).astype(int)+(c>e21).astype(int)+(v>vol20).astype(int)+(e9>e21).astype(int))
    qqq_h=highs["QQQ"].reindex(cal); qqq_l=lows["QQQ"].reindex(cal)
    qqq_pivot=((qqq_h.shift(1)+qqq_l.shift(1)+qqq_close.shift(1))/3)
    qqq_gate = qqq_close > qqq_pivot
    guard = (cal>=GUARD_START)&(cal<=GUARD_END)
    reclaim = (c>e9)&(c.shift(1)<=e9.shift(1))
    balanced_buy = reclaim & trend_pass & (conf>=2) & weekly_ok & qqq_gate & (~guard)
    # strict: 2 consecutive closes above EMA9, second day is entry
    two_up = (c>e9)&(c.shift(1)>e9.shift(1))&(c.shift(2)<=e9.shift(2))
    ret12m = c/c.shift(252)-1
    hurst = ((e9>e21).astype(int)+(ret12m>0).astype(int)+(e50>sma200).astype(int))
    regime_up = (qqq_ret3y>0) | (qqq_close/qqq_close.shift(252)-1>0)  # fall back to 12m if 3y n/a
    strict_buy = two_up & trend_pass & (conf>=2) & weekly_ok & qqq_gate & (~guard) & (v>vol20) & (c>sma200) & (qqq_close>qqq_sma200) & (hurst>=2) & regime_up
    sell = c < e9  # close below 9 EMA only (dashboard's main sell; pivot-with-volume sells were rare and exit winners early in testing)
    return pd.DataFrame({"close":c,"adj":adj[t].reindex(cal),"ema9":e9,"sma200":sma200,
                         "balanced_buy":balanced_buy.fillna(False),"strict_buy":strict_buy.fillna(False),
                         "sell":sell.fillna(False),"conf":conf,"hurst":hurst})

SIG={t: build_signals(t) for t in prices}
# save signal counts for calibration
calib={}
for t,s in SIG.items():
    w=s.loc["2025-10-27":"2026-11-06"]
    calib[t]={"balanced_buys_1y":int(w["balanced_buy"].sum()),"strict_buys_1y":int(w["strict_buy"].sum())}
print("CALIB 1y balanced buys (dashboard counts in brackets):")
for t in ["IREN","QQQ","SPY","WDC","CRWV","AAPL","MSFT","NVDA"]:
    print(t, calib[t])

# --- portfolio helpers ---
def stats(values, dates):
    v=np.array(values, dtype=float); d=pd.DatetimeIndex(dates)
    total=v[-1]/v[0]-1
    rets=np.diff(v)/v[:-1]
    sharpe=float(np.mean(rets)/np.std(rets)*np.sqrt(252)) if np.std(rets)>0 else 0.0
    peak=np.maximum.accumulate(v); dd=v/peak-1; mdd=float(dd.min())
    yrs=(d[-1]-d[0]).days/365.25
    ann=(1+total)**(1/yrs)-1 if yrs>0 else 0
    calmar=float(ann/abs(mdd)) if mdd!=0 else 0.0
    return {"total":total,"final":float(v[-1]),"ann":float(ann),"sharpe":sharpe,"maxDD":mdd,"calmar":calmar}

def subperiod_stats(values, dates, periods):
    out={}
    v=pd.Series(values, index=pd.DatetimeIndex(dates))
    for name,(a,b) in periods.items():
        s=v.loc[a:b]
        if len(s)<2: continue
        out[name]=stats(s.values, s.index)
    return out

PERIODS_GATE={
 "G1 2022-10-03-2023-12-29": ("2022-10-03","2023-12-29"),
 "G2 2024-01-02-2025-10-24": ("2024-01-02","2025-10-24"),
 "G3 2025-10-27-2026-11-06": ("2025-10-27","2026-11-06"),
}
PERIODS_DETAIL={
 "2022 bear/recovery": ("2022-10-03","2022-12-30"),
 "2023 recovery": ("2023-01-03","2023-12-29"),
 "2024 rally": ("2024-01-02","2024-12-31"),
 "2025 Jan-Oct hype": ("2025-01-02","2025-10-24"),
 "P1 chop 2025-10-27-2026-03-31": ("2025-10-27","2026-03-31"),
 "P2 rally 2026-04-01-2026-07-31": ("2026-04-01","2026-07-31"),
 "P3 crash 2026-08-03-2026-11-06": ("2026-08-03","2026-11-06"),
}

def bench(t):
    a=adj[t].reindex(cal)
    return a

def bench_stats(t):
    a=bench(t)
    # total return from adj close, start at first valid (2022-10-03 for gate comparability, and full)
    return a

# single-position simulation
def run_single(buy_col, universe, park=None, park_ticker="SPY"):
    # park: None=cash, else ticker adj series to hold when flat
    value=START_CAP; cash=START_CAP; holding=None; entry_price=None; entry_date=None
    values=[]; trades=[]; in_market_days=0; park_days=0
    park_adj=adj[park_ticker].reindex(cal) if park else None
    park_shares=0.0
    for i,dt in enumerate(cal):
        # if holding, check sell first (sell at close today)
        if holding:
            s=SIG[holding]
            if bool(s["sell"].iloc[i]):
                out_price=float(s["close"].iloc[i])
                proceeds=value*(out_price/entry_price)  # value tracks position value; simplified below
                # Actually track properly: value is current position value; sell cost
                cash=value*(1-COST)
                trades.append({"ticker":holding,"in":str(entry_date.date()),"out":str(dt.date()),
                               "in_px":entry_price,"out_px":out_price,
                               "net":(out_price/entry_price)*(1-COST)**2-1 if False else None})
                # recompute net properly from entry: we stored entry value
                holding=None; entry_price=None
                value=cash
            else:
                # mark to market
                value=value*(float(s["close"].iloc[i])/float(s["close"].iloc[i-1])) if i>0 else value
                in_market_days+=1
        if holding is None:
            # if parked, mark SPY
            if park and park_shares>0:
                value=park_shares*float(park_adj.iloc[i])
                park_days+=1
            # look for a buy today (only if not already holding; buys fire at close, so entry today at close)
            cands=[]
            for t in universe:
                if t==park_ticker and park: continue
                if bool(SIG[t][buy_col].iloc[i]):
                    # strength: 20d momentum, no look-ahead
                    c=SIG[t]["close"]
                    mom=float(c.iloc[i]/c.iloc[i-20]-1) if i>=20 else 0
                    cands.append((mom,t))
            if cands:
                cands.sort(reverse=True)
                t=cands[0][1]
                px=float(SIG[t]["close"].iloc[i])
                # exit park
                if park and park_shares>0:
                    cash=park_shares*float(park_adj.iloc[i])*(1-COST)
                    park_shares=0.0
                else:
                    cash=value
                # buy at close, pay cost
                invest=cash*(1-COST)
                holding=t; entry_price=px; entry_date=dt; entry_value=invest
                value=invest
                trades[-1:]  # noop
                # store entry value for trade net calc: patch last trade placeholder via dict
                # we record trade on exit using entry_value
                # keep a stack
                # use attribute
                run_single._entry_value=invest
                # attach to trades list on exit: use a pending dict
                pending={"ticker":t,"in":str(dt.date()),"in_px":px,"entry_value":invest}
                run_single._pending=pending
            elif park:
                # enter park if not already
                if park_shares==0:
                    # buy SPY at adj close today (cost)
                    park_shares=(value*(1-COST))/float(park_adj.iloc[i])
                    value=park_shares*float(park_adj.iloc[i])
        values.append(value)
        # fix trade net on exit: when a trade was closed this day, the last appended trade lacks net
        # (handled below by recomputing from pending)
    # The above trade-net logic is messy; recompute trades from a clean second pass instead (see run_single_clean)
    return values, trades

# --- cleaner single-position engine (used for all results) ---
def run_single_clean(buy_col, universe, park=None, park_ticker="SPY"):
    value=START_CAP
    holding=None; entry_px=None; entry_val=None; entry_date=None
    park_shares=0.0
    park_adj=adj[park_ticker].reindex(cal) if park else None
    values=[]; trades=[]; in_days=0; park_days=0; vol_days=0
    for i,dt in enumerate(cal):
        if holding:
            s=SIG[holding]
            prev_close=float(s["close"].iloc[i-1]) if i>0 else float(s["close"].iloc[i])
            cur_close=float(s["close"].iloc[i])
            value=value*(cur_close/prev_close)
            in_days+=1
            if holding in VOLATILE: vol_days+=1
            if bool(s["sell"].iloc[i]):
                exit_val=value*(1-COST)
                trades.append({"ticker":holding,"in":str(entry_date.date()),"out":str(dt.date()),
                               "in_px":entry_px,"out_px":cur_close,
                               "net":exit_val/entry_val-1})
                value=exit_val; holding=None; entry_px=None; entry_val=None
        elif park and park_shares>0:
            value=park_shares*float(park_adj.iloc[i]); park_days+=1
        if holding is None:
            cands=[]
            for t in universe:
                if park and t==park_ticker: continue
                if t not in SIG: continue
                if bool(SIG[t][buy_col].iloc[i]):
                    # tie-break: trailing 252-day Sharpe up to yesterday (no look-ahead),
                    # approximating the dashboard's highest-Sharpe tie-break
                    c=SIG[t]["close"]
                    rets=c.pct_change().iloc[max(0,i-252):i]
                    sh=float(rets.mean()/rets.std()*np.sqrt(252)) if len(rets)>50 and rets.std()>0 else 0.0
                    cands.append((sh,t))
            if cands:
                cands.sort(reverse=True); t=cands[0][1]
                px=float(SIG[t]["close"].iloc[i])
                if park and park_shares>0:
                    value=park_shares*float(park_adj.iloc[i])*(1-COST); park_shares=0.0
                invest=value*(1-COST)
                holding=t; entry_px=px; entry_val=invest; entry_date=dt; value=invest
            elif park and park_shares==0:
                park_shares=(value*(1-COST))/float(park_adj.iloc[i])
                value=park_shares*float(park_adj.iloc[i])
        values.append(value)
    # open position at end: mark to market already in values; count as open
    open_pos = holding
    return {"values":values,"trades":trades,"in_days":in_days,"park_days":park_days,
            "vol_days":vol_days,"open":open_pos}

def run_single_frictionless(buy_col, universe, park=None, park_ticker="SPY"):
    # same engine with COST=0: hack by temporarily setting global
    global COST
    old=COST; COST=0.0
    try:
        return run_single_clean(buy_col, universe, park, park_ticker)
    finally:
        COST=old

def run_equal_weekly(buy_col):
    # equal-weight open Balanced positions, rebalance to equal weight Fridays only
    # positions: dict ticker -> shares; cash
    cash=START_CAP; pos={}  # ticker -> shares
    values=[]; events=0
    for i,dt in enumerate(cal):
        # mark to market
        total=cash+sum(sh*float(SIG[t]["close"].iloc[i]) for t,sh in pos.items())
        # exits at sell close today
        for t in list(pos):
            if bool(SIG[t]["sell"].iloc[i]):
                cash+=pos[t]*float(SIG[t]["close"].iloc[i])*(1-COST); del pos[t]; events+=1
        # entries at buy close today: invest cash equally? Use cash split among new buys today + existing?
        # Simplify: new buys today get an equal share of (cash + total open value) / (n_open_after) at next Friday rebalance;
        # for intra-week entry, buy with a pro-rata cash slice: cash / max(1, n_new) capped
        new=[t for t in SIG if t not in pos and bool(SIG[t][buy_col].iloc[i])]
        # exclude VIXY? keep as in B (dashboard B included VIXY) - keep all
        if new:
            # allocate cash equally among new names (cash only, not selling existing)
            per=cash/len(new) if cash>0 else 0
            for t in new:
                px=float(SIG[t]["close"].iloc[i])
                if per>0 and px>0:
                    sh=(per*(1-COST))/px; pos[t]=pos.get(t,0)+sh; cash-=per; events+=1
        # Friday rebalance to equal weight among open names
        if dt.weekday()==4:  # Friday
            total=cash+sum(sh*float(SIG[t]["close"].iloc[i]) for t,sh in pos.items())
            if pos:
                target=total/len(pos)
                for t in list(pos):
                    cur=pos[t]*float(SIG[t]["close"].iloc[i])
                    diff=target-cur
                    if abs(diff)>1e-9:
                        # trade diff: buy if diff>0 (pay cash), sell if diff<0 (receive cash), cost on traded amount
                        cash-=diff
                        cash-=abs(diff)*COST
                        pos[t]=target/float(SIG[t]["close"].iloc[i])
        total=cash+sum(sh*float(SIG[t]["close"].iloc[i]) for t,sh in pos.items())
        values.append(total)
    return {"values":values,"events":events,"open":list(pos.keys())}

# --- run ---
# Warm-up: signals are NaN/False before EMA200 etc; start simulation at 2022-10-03 (index of that date)
start_idx = cal.get_loc("2022-10-03")
def slice_res(res):
    v=res["values"][start_idx:]; d=cal[start_idx:]
    return v,d

results={}
for name, kwargs in [
    ("V1_balanced_single", dict(buy_col="balanced_buy", universe=[t for t in TICKERS if t not in ("SPY","QQQ","VIXY")], park=None)),
    ("V2_strict_single", dict(buy_col="strict_buy", universe=[t for t in TICKERS if t not in ("SPY","QQQ","VIXY")], park=None)),
    ("V3_balanced_parkSPY", dict(buy_col="balanced_buy", universe=[t for t in TICKERS if t not in ("SPY","QQQ","VIXY")], park=True, park_ticker="SPY")),
    ("V5_strong_volatile_parkSPY", dict(buy_col="strict_buy", universe=VOLATILE, park=True, park_ticker="SPY")),
    ("V5b_strong_volatile_parkQQQ", dict(buy_col="strict_buy", universe=VOLATILE, park=True, park_ticker="QQQ")),
]:
    r=run_single_clean(**kwargs)
    v,d=slice_res(r)
    # renormalise to $10k at start_idx
    scale=START_CAP/v[0]; v=[x*scale for x in v]
    st=stats(v,d)
    # frictionless
    rf=run_single_frictionless(kwargs["buy_col"], kwargs["universe"], kwargs.get("park"), kwargs.get("park_ticker","SPY"))
    vf,_=slice_res(rf); vf=[x*(START_CAP/vf[0]) for x in vf]
    st_f=stats(vf,d)
    wins=[tr for tr in r["trades"] if tr["net"]>0]
    results[name]={"overall":st,"frictionless_total":st_f["total"],
                   "trades":len(r["trades"]),"win_rate":len(wins)/len(r["trades"]) if r["trades"] else None,
                   "avg_win":float(np.mean([tr["net"] for tr in wins])) if wins else None,
                   "avg_loss":float(np.mean([tr["net"] for tr in r["trades"] if tr["net"]<=0])) if r["trades"] else None,
                   "in_days":r["in_days"],"park_days":r["park_days"],"vol_days":r["vol_days"],
                   "open":r["open"],"gate":subperiod_stats(v,d,PERIODS_GATE),
                   "detail":subperiod_stats(v,d,PERIODS_DETAIL),
                   "trade_log":r["trades"]}
    print(name, st, "trades", len(r["trades"]), "open", r["open"])

# V4 weekly equal-weight
r4=run_equal_weekly("balanced_buy")
v4,d4=slice_res(r4); v4=[x*(START_CAP/v4[0]) for x in v4]
st4=stats(v4,d4)
results["V4_equal_weekly"]={"overall":st4,"events":r4["events"],"open":r4["open"],
    "gate":subperiod_stats(v4,d4,PERIODS_GATE),"detail":subperiod_stats(v4,d4,PERIODS_DETAIL),
    "frictionless_total":None}
print("V4", st4, "events", r4["events"])

# Benchmarks total return (Adj Close)
for t in ["SPY","QQQ"]:
    a=adj[t].reindex(cal)
    v=a.loc["2022-10-03":"2026-11-06"]
    vv=[x*(START_CAP/v.iloc[0]) for x in v.values]
    st=stats(vv, v.index)
    results[f"BENCH_{t}"]={"overall":st,"gate":subperiod_stats(vv, v.index, PERIODS_GATE),
                           "detail":subperiod_stats(vv, v.index, PERIODS_DETAIL)}
    print(t, st)

# 1Y calibration: V1 on 2025-10-27..2026-11-06 vs dashboard A +10.09%
for name in ["V1_balanced_single","V2_strict_single","V3_balanced_parkSPY","V5_strong_volatile_parkSPY","V5b_strong_volatile_parkQQQ","V4_equal_weekly"]:
    g=results[name]["gate"]["G3 2025-10-27-2026-11-06"]
    print("1Y", name, round(g["total"]*100,2), "% Sharpe", round(g["sharpe"],2), "maxDD", round(g["maxDD"]*100,1))

json.dump({k:{kk:vv for kk,vv in v.items() if kk not in ("trade_log",)} for k,v in results.items()},
          open("/tmp/decisive/results_summary.json","w"), indent=1, default=str)
# save trade logs
for name in results:
    if "trade_log" in results[name]:
        pd.DataFrame(results[name]["trade_log"]).to_csv(f"/tmp/decisive/trades_{name}.csv", index=False)
print("done")
