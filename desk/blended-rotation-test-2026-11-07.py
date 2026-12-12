#!/usr/bin/env python3
"""
Blended rotation test — Ani-approved follow-up to the decisive test.
Paper only. No trades placed.
Data: yfinance daily closes 2022-01-03..2026-11-06, split-adjusted Close for
signals, Adj Close for total-return benchmarks. Reuses the decisive-test
Balanced proxy signals (dashboard only serves 1Y, so dashboard signals
cannot be used for longer history).
TIE-BREAK FIXED IN ADVANCE: highest 20-day momentum, for every rotation
sleeve. This is the CONSERVATIVE momentum tie-break from the decisive
report (1Y +18.7% vs Sharpe tie-break +107.1% vs dashboard +10.09%).
Do NOT switch tie-breaks.
Costs 7.5 bps/side, no look-ahead, entry/exit at signal close.
Window: 2022-10-03 to 2026-11-06. Start capital $10,000.
Blends are daily-rebalanced to target weights: each day portfolio return =
w_spy * r_spy + w_sleeve * r_sleeve, so the allocation stays at target.
"""
import pandas as pd, numpy as np, os, json

DATA = "/tmp/blended/prices"
OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST = 0.00075
START_CAP = 10000.0
GUARD_START = pd.Timestamp("2026-10-27"); GUARD_END = pd.Timestamp("2026-11-06")
TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
VOLATILE = ["IREN","CRWV","NBIS","APLD","CIFR","WULF","CORZ","MU","WDC","STX","SNDK","AMD","COHR","CRDO","LRCX","NVDA","PLTR"]
UNIVERSE = [t for t in TICKERS if t not in ("SPY","QQQ","VIXY")]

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
qqq_close = prices["QQQ"].reindex(cal)
qqq_ema9 = ema(qqq_close,9); qqq_sma200 = qqq_close.rolling(200).mean()
qqq_ret3y = qqq_close/qqq_close.shift(756)-1

def atr14(t):
    h=highs[t].reindex(cal); l=lows[t].reindex(cal); c=prices[t].reindex(cal)
    prev=c.shift(1)
    tr=pd.concat([(h-l).abs(), (h-prev).abs(), (l-prev).abs()], axis=1).max(axis=1)
    return tr.ewm(span=14, adjust=False).mean()

ATR={t: atr14(t) for t in TICKERS}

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
    reclaim=(c>e9)&(c.shift(1)<=e9.shift(1))
    balanced_buy=reclaim&(conf>=2)&weekly_ok&qqq_gate&(~guard)
    two_up=(c>e9)&(c.shift(1)>e9.shift(1))&(c.shift(2)<=e9.shift(2))
    ret12m=c/c.shift(252)-1
    hurst=((e9>e21).astype(int)+(ret12m>0).astype(int)+(e50>sma200).astype(int))
    regime_up=(qqq_ret3y>0)|(qqq_close/qqq_close.shift(252)-1>0)
    strict_buy=two_up&(conf>=2)&weekly_ok&qqq_gate&(~guard)&(v>vol20)&(c>sma200)&(qqq_close>qqq_sma200)&(hurst>=2)&regime_up
    sell=c<e9
    return pd.DataFrame({"close":c,"adj":adj[t].reindex(cal),"ema9":e9,"sma200":sma200,
                         "balanced_buy":balanced_buy.fillna(False),"strict_buy":strict_buy.fillna(False),
                         "sell":sell.fillna(False)})

SIG={t: build_signals(t) for t in prices}
# momentum tie-break: 20d momentum at day i, no look-ahead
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

# ---- single-position sleeve, momentum tie-break ----
def run_single_momentum(buy_col, universe, cost=COST):
    value=START_CAP; holding=None; entry_px=None; entry_val=None; entry_date=None
    values=[]; trades=[]; in_days=0
    for i,dt in enumerate(cal):
        if holding:
            s=SIG[holding]
            prev=float(s["close"].iloc[i-1]) if i>0 else float(s["close"].iloc[i])
            cur=float(s["close"].iloc[i])
            value=value*(cur/prev); in_days+= (1 if i>=start_idx else 0)
            if bool(s["sell"].iloc[i]):
                exit_val=value*(1-cost)
                trades.append({"ticker":holding,"in":str(entry_date.date()),"out":str(dt.date()),
                               "in_px":entry_px,"out_px":cur,"net":exit_val/entry_val-1})
                value=exit_val; holding=None; entry_px=None; entry_val=None
        if holding is None:
            cands=[]
            for t in universe:
                if t not in SIG: continue
                if bool(SIG[t][buy_col].iloc[i]):
                    cands.append((momentum(t,i), t))
            if cands:
                cands.sort(reverse=True); t=cands[0][1]
                px=float(SIG[t]["close"].iloc[i])
                invest=value*(1-cost)
                holding=t; entry_px=px; entry_val=invest; entry_date=dt; value=invest
        values.append(value)
    return {"values":values,"trades":trades,"in_days":in_days,"open":holding}

# ---- diversified sleeve: up to 5 names, weekly rebalance, vol-scaled weights ----
def run_diversified(buy_col, universe, max_names=5, weighting="vol", cost=COST):
    """Share-based sleeve. Cash + positions, correct cash accounting.
    Exits at Sell close. Entries: new Balanced/Strict buys today, ranked by
    20d momentum, up to max_names open. Funding for a new name: equal share
    of available cash among new names added that day.
    Friday rebalance to target weights among open names:
      vol: weight ∝ 1/ATR14 (vol-scaled exposure, fully invested)
      equal: 1/n each
    Trading the rebalance diff pays/receives cash, cost on traded amount.
    Vol-scaled ABSOLUTE sizing (1% risk / 2x ATR stop) was NOT used as the
    position size: it would leave most of the sleeve in cash for volatile
    names (position = 1% * price/(2*ATR) of sleeve, ~3-8% per name), so the
    result would be a cash-drag test, not a diversification test. Instead
    vol-scaling is applied to the RELATIVE weights, and the 2x ATR stop is
    the Sell rule itself (close below 9 EMA, which is the system's exit).
    This is stated in the report; an equal-weight sensitivity is also run.
    """
    cash=START_CAP; pos={}  # ticker -> shares
    values=[]; trades=[]; events=0; in_days=0
    for i,dt in enumerate(cal):
        # mark to market total
        total=cash+sum(sh*float(SIG[t]["close"].iloc[i]) for t,sh in pos.items())
        # exits
        for t in list(pos):
            if bool(SIG[t]["sell"].iloc[i]):
                px=float(SIG[t]["close"].iloc[i])
                cash+=pos[t]*px*(1-cost); events+=1
                trades.append({"ticker":t,"out":str(dt.date()),"out_px":px,"action":"sell"})
                del pos[t]
        # entries, momentum-ranked, cap at max_names
        slots=max_names-len(pos)
        if slots>0:
            cands=[]
            for t in universe:
                if t in pos or t not in SIG: continue
                if bool(SIG[t][buy_col].iloc[i]):
                    cands.append((momentum(t,i), t))
            cands.sort(reverse=True)
            new=[t for _,t in cands[:slots]]
            if new and cash>0:
                per=cash/len(new)
                for t in new:
                    px=float(SIG[t]["close"].iloc[i])
                    if px>0 and per>0:
                        sh=(per*(1-cost))/px; pos[t]=pos.get(t,0)+sh; cash-=per; events+=1
                        trades.append({"ticker":t,"in":str(dt.date()),"in_px":px,"action":"buy"})
        # Friday rebalance to target weights
        if dt.weekday()==4 and pos:
            total=cash+sum(sh*float(SIG[t]["close"].iloc[i]) for t,sh in pos.items())
            if weighting=="vol":
                w={}
                for t in pos:
                    a=float(ATR[t].iloc[i]) if not np.isnan(float(ATR[t].iloc[i])) else 0.0
                    w[t]=(1.0/a) if a>0 else 1.0
                ssum=sum(w.values()); w={t:v/ssum for t,v in w.items()}
            else:
                w={t:1.0/len(pos) for t in pos}
            for t in list(pos):
                px=float(SIG[t]["close"].iloc[i])
                target=total*w[t]; cur=pos[t]*px; diff=target-cur
                if abs(diff)>1e-9:
                    cash-=diff; cash-=abs(diff)*cost
                    pos[t]=target/px; events+=1
        total=cash+sum(sh*float(SIG[t]["close"].iloc[i]) for t,sh in pos.items())
        if pos and i>=start_idx: in_days+=1
        values.append(total)
    return {"values":values,"trades":trades,"events":events,"in_days":in_days,"open":list(pos.keys())}

def slice_norm(res):
    v=res["values"][start_idx:]; d=cal_w
    scale=START_CAP/v[0]
    return [x*scale for x in v], d

def daily_rets(values):
    v=np.array(values,dtype=float); return np.concatenate([[0.0], np.diff(v)/v[:-1]])

# benchmarks (Adj Close total return)
spy_adj=adj["SPY"].reindex(cal); qqq_adj=adj["QQQ"].reindex(cal)
def bench_curve(adj_series):
    s=adj_series.loc["2022-10-03":"2026-11-06"]
    return [x*(START_CAP/s.iloc[0]) for x in s.values], s.index

spy_v, spy_d = bench_curve(spy_adj); qqq_v, qqq_d = bench_curve(qqq_adj)
spy_r=daily_rets(spy_v); qqq_r=daily_rets(qqq_v)

results={}
def record(name, values, dates, extra=None):
    st=stats(values, dates)
    rec={"overall":st, "gate":subperiod_stats(values, dates)}
    if extra: rec.update(extra)
    results[name]=rec
    print(name, f"total {st['total']*100:.2f}% final ${st['final']:,.0f} ann {st['ann']*100:.1f}% Sharpe {st['sharpe']:.2f} maxDD {st['maxDD']*100:.1f}% Calmar {st['calmar']:.2f}")
    return rec

record("BENCH_SPY", spy_v, spy_d)
record("BENCH_QQQ", qqq_v, qqq_d)

# V1 momentum sleeve (reproduction check vs decisive +196.3%)
r1=run_single_momentum("balanced_buy", UNIVERSE)
v1,_=slice_norm(r1)
wins=[t for t in r1["trades"] if t["net"]>0]
r1f=run_single_momentum("balanced_buy", UNIVERSE, cost=0.0)
v1f,_=slice_norm(r1f)
record("SLEEVE_V1_momentum_single", v1, cal_w, extra={
    "trades":len(r1["trades"]), "win_rate":len(wins)/len(r1["trades"]) if r1["trades"] else None,
    "avg_win":float(np.mean([t["net"] for t in wins])) if wins else None,
    "avg_loss":float(np.mean([t["net"] for t in r1["trades"] if t["net"]<=0])) if r1["trades"] else None,
    "in_days":r1["in_days"], "pct_time_invested":r1["in_days"]/len(cal_w),
    "frictionless_total":stats(v1f, cal_w)["total"], "open":r1["open"]})
pd.DataFrame(r1["trades"]).to_csv(f"{OUT}/trades_blended_V1_momentum.csv", index=False)

# V2 momentum sleeve (for B5 sleeve comparison)
r2=run_single_momentum("strict_buy", UNIVERSE)
v2,_=slice_norm(r2)
record("SLEEVE_V2_momentum_single", v2, cal_w, extra={"trades":len(r2["trades"]), "in_days":r2["in_days"]})

# Diversified sleeves
for label, buy_col, weighting in [
    ("DIV_balanced_vol", "balanced_buy", "vol"),
    ("DIV_balanced_equal", "balanced_buy", "equal"),
    ("DIV_strict_vol", "strict_buy", "vol"),
    ("DIV_strict_equal", "strict_buy", "equal"),
]:
    rd=run_diversified(buy_col, UNIVERSE, max_names=5, weighting=weighting)
    vd,_=slice_norm(rd)
    # frictionless diversified: rerun with cost 0
    rdf=run_diversified(buy_col, UNIVERSE, max_names=5, weighting=weighting, cost=0.0)
    vdf,_=slice_norm(rdf)
    record(label, vd, cal_w, extra={
        "events":rd["events"], "in_days":rd["in_days"], "pct_time_invested":rd["in_days"]/len(cal_w),
        "frictionless_total":stats(vdf, cal_w)["total"], "open":rd["open"]})
    pd.DataFrame(rd["trades"]).to_csv(f"{OUT}/trades_blended_{label}.csv", index=False)

# Blends: daily-rebalanced to target weights
def blend(name, w_spy, sleeve_values, sleeve_label):
    sr=daily_rets(sleeve_values)
    port=[START_CAP]
    for k in range(1, len(spy_v)):
        ret=w_spy*spy_r[k] + (1-w_spy)*sr[k]
        port.append(port[-1]*(1+ret))
    record(name, port, cal_w, extra={"w_spy":w_spy, "sleeve":sleeve_label,
        "frictionless_total":None})
    return port

# B1-B3 use V1 momentum sleeve
for w, nm in [(0.80,"B1_80SPY_20V1"), (0.70,"B2_70SPY_30V1"), (0.50,"B3_50SPY_50V1")]:
    blend(nm, w, v1, "V1_momentum_single")
# Diversified sleeve curves (recomputed explicitly for the blends)
def get_curve(label, buy_col, weighting):
    rd=run_diversified(buy_col, UNIVERSE, max_names=5, weighting=weighting)
    vd,_=slice_norm(rd); return vd
div_bal_vol = get_curve("DIV_balanced_vol","balanced_buy","vol")
div_str_vol = get_curve("DIV_strict_vol","strict_buy","vol")
blend("B4_80SPY_20DIV_balanced_vol", 0.80, div_bal_vol, "DIV_balanced_vol")
blend("B5_80SPY_20DIV_strict_vol", 0.80, div_str_vol, "DIV_strict_vol")
# Pure diversified sleeve alone, for comparison (already recorded as DIV_*)
# Also 80/20 with equal-weight diversified as sensitivity
div_bal_eq = get_curve("DIV_balanced_equal","balanced_buy","equal")
blend("B4eq_80SPY_20DIV_balanced_equal", 0.80, div_bal_eq, "DIV_balanced_equal")

# $523k dollar drawdown / final value for each blend + benchmarks
for name, rec in results.items():
    o=rec["overall"]
    rec["on_523k"]={"final_523k":523000*(1+o["total"]), "maxDD_dollars_523k":523000*abs(o["maxDD"])}

json.dump(results, open("/tmp/blended/results_summary.json","w"), indent=1, default=str)
print("done")
