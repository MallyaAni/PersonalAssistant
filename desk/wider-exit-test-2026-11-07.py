#!/usr/bin/env python3
"""
Wider-exit test for the high-beta / volatile barbell — Ani-approved follow-up.
Paper only. No trades placed.
Hypothesis: V5 failed because the 9-EMA exit was too tight for high-beta names
(it cut winners early and churned). Test wider exits, entry unchanged.

Entry (all variants, fixed): volatile/high-beta names only, on strict 8-condition
Strong Buy, otherwise park 100% in SPY (full barbell) or cash (sleeve for blends).
Tie-break FIXED in advance: highest 20-day momentum. Do NOT tune it.
Exits (fixed in advance, no tuning after seeing results):
  V6a: 2x ATR(14) trailing stop only. Stop = highest close since entry - 2*ATR14,
       updated daily at the close; exit at the close if close < stop.
  V6b: weekly close below 21 EMA only. Checked on the last trading day of each
       week; weekly EMA21 is computed on Friday weekly closes (incl. that week);
       exit at that Friday close if close < weekly EMA21.
  V6c: whichever of V6a / V6b comes first.
  V5m: reproduction baseline — same entry/tie-break, exit = daily close below 9 EMA
       (decisive V5 used a Sharpe tie-break and got -1.3%; V5m is the momentum
       tie-break version, for an apples-to-apples comparison with V6).
Blends: V6a-blend / V6b-blend = 80% SPY buy-hold + 20% volatile-only sleeve
  (cash when flat, no internal SPY park), daily rebalanced — same method as
  blended test B1-B3. This isolates the wider-exit volatile trades at small size.

Data: yfinance daily closes 2022-01-03..2026-11-06, split-adjusted Close for
signals, Adj Close for total-return benchmarks / parked SPY. Reuses
/tmp/blended/prices (verified: SPY/QQQ closes match dashboard).
Window: 2022-10-03 to 2026-11-06. Start capital $10,000. Costs 7.5 bps/side,
no slippage/tax, no look-ahead, entry/exit at signal close.
Catalyst guard: only known 2026-10-27->11-06 midterm window, as in prior runs.
Earlier years guard OFF (dates not reliably dated), stated not invented.
No fundamental data used (price/volume only) — fundamental score left blank,
per the skill, not filled with a neutral placeholder.
"""
import pandas as pd, numpy as np, os, json

DATA = "/tmp/blended/prices"
OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST = 0.00075
START_CAP = 10000.0
GUARD_START = pd.Timestamp("2026-10-27"); GUARD_END = pd.Timestamp("2026-11-06")
TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
VOLATILE = ["IREN","CRWV","NBIS","APLD","CIFR","WULF","CORZ","MU","WDC","STX","SNDK","AMD","COHR","CRDO","LRCX","NVDA","PLTR"]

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
# sanity: closes must match dashboard benchmarks
assert abs(float(prices["SPY"].loc["2025-10-27"]) - 685.24) < 0.05, prices["SPY"].loc["2025-10-27"]
assert abs(float(prices["SPY"].loc["2026-11-06"]) - 735.29) < 0.05
assert abs(float(prices["QQQ"].loc["2025-10-27"]) - 628.09) < 0.05
assert abs(float(prices["QQQ"].loc["2026-11-06"]) - 656.10) < 0.05
print("data OK: SPY 2025-10-27", float(prices["SPY"].loc["2025-10-27"]),
      "-> 2026-11-06", float(prices["SPY"].loc["2026-11-06"]))

qqq_close = prices["QQQ"].reindex(cal)
qqq_sma200 = qqq_close.rolling(200).mean()
qqq_ret3y = qqq_close/qqq_close.shift(756)-1

def atr14(t):
    h=highs[t].reindex(cal); l=lows[t].reindex(cal); c=prices[t].reindex(cal)
    prev=c.shift(1)
    tr=pd.concat([(h-l).abs(), (h-prev).abs(), (l-prev).abs()], axis=1).max(axis=1)
    return tr.ewm(span=14, adjust=False).mean()

ATR={t: atr14(t) for t in TICKERS}

# weekly EMA21 per ticker, evaluated on last trading day of each week
def weekly_ema21(t):
    c=prices[t].reindex(cal)
    wk=c.resample("W-FRI").last()
    wk_e21=ema(wk,21)
    # map back: value valid on the Friday (week-end) it was computed on
    return wk_e21.reindex(cal)  # NaN on non-Fridays; only read on week-end days

WK_E21={t: weekly_ema21(t) for t in TICKERS}
# week-end indices: last trading day of each ISO calendar week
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
    sell9=c<e9
    return pd.DataFrame({"close":c,"adj":adj[t].reindex(cal),"ema9":e9,"ema21":e21,
                         "strict_buy":strict_buy.fillna(False),
                         "sell9":sell9.fillna(False)})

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

def exit_signal(variant, t, i, peak, entry_px):
    """Return True if the position in t should exit at today's close. No look-ahead:
    all inputs are today's close / values computed from closes up to today."""
    s = SIG[t]
    cur = float(s["close"].iloc[i])
    if variant == "V5m":  # 9-EMA exit, baseline reproduction
        return bool(s["sell9"].iloc[i])
    atr_exit = False
    if variant in ("V6a","V6c"):
        a = float(ATR[t].iloc[i])
        if not np.isnan(a):
            peak = max(peak, cur)
            stop = peak - 2.0*a
            atr_exit = cur < stop
    wk_exit = False
    if variant in ("V6b","V6c"):
        if i in week_end:
            w = WK_E21[t].iloc[i]
            if not np.isnan(w):
                wk_exit = cur < float(w)
    return atr_exit or wk_exit

def run_barbell(variant, park="SPY", cost=COST):
    """Single-position volatile barbell. park='SPY': hold SPY Adj when flat.
    park=None: cash when flat (volatile-only sleeve for blends)."""
    value=START_CAP; holding=None; entry_px=None; entry_val=None; entry_date=None
    entry_idx=None; peak=None
    park_shares=0.0
    values=[]; trades=[]; vol_days=0; park_days=0; cash_days=0
    for i,dt in enumerate(cal):
        if holding:
            s=SIG[holding]
            prev=float(s["close"].iloc[i-1]) if i>0 else float(s["close"].iloc[i])
            cur=float(s["close"].iloc[i])
            value=value*(cur/prev)
            if i>=start_idx: vol_days+=1
            peak = max(peak, cur) if peak is not None else cur
            if exit_signal(variant, holding, i, peak, entry_px):
                exit_val=value*(1-cost)
                trades.append({"ticker":holding,"in":str(entry_date.date()),"out":str(dt.date()),
                               "in_px":entry_px,"out_px":cur,"net":exit_val/entry_val-1,
                               "hold_days":i-entry_idx})
                value=exit_val; holding=None; entry_px=None; entry_val=None; entry_date=None; peak=None
        elif park and park_shares>0:
            value=park_shares*float(spy_adj.iloc[i])
            if i>=start_idx: park_days+=1
        elif park is None:
            if i>=start_idx: cash_days+=1
        if holding is None:
            cands=[]
            for t in VOLATILE:
                if t not in SIG: continue
                if bool(SIG[t]["strict_buy"].iloc[i]):
                    cands.append((momentum(t,i), t))
            if cands:
                cands.sort(reverse=True); t=cands[0][1]
                px=float(SIG[t]["close"].iloc[i])
                if park and park_shares>0:
                    value=park_shares*float(spy_adj.iloc[i])*(1-cost); park_shares=0.0
                invest=value*(1-cost)
                holding=t; entry_px=px; entry_val=invest; entry_date=dt; entry_idx=i; peak=px; value=invest
            elif park and park_shares==0:
                park_shares=(value*(1-cost))/float(spy_adj.iloc[i])
                value=park_shares*float(spy_adj.iloc[i])
        values.append(value)
    return {"values":values,"trades":trades,"vol_days":vol_days,"park_days":park_days,
            "cash_days":cash_days,"open":holding}

def slice_norm(res):
    v=res["values"][start_idx:]; d=cal_w
    scale=START_CAP/v[0]
    return [x*scale for x in v], d

def daily_rets(values):
    v=np.array(values,dtype=float); return np.concatenate([[0.0], np.diff(v)/v[:-1]])

def spy_vs_trade_windows(trades):
    """Compound the volatile trades sequentially vs SPY Adj over the same windows."""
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

# benchmarks
def bench_curve(t):
    s=adj[t].reindex(cal).loc["2022-10-03":"2026-11-06"]
    return [x*(START_CAP/s.iloc[0]) for x in s.values], s.index
spy_v, spy_d = bench_curve("SPY"); qqq_v, qqq_d = bench_curve("QQQ")
record("BENCH_SPY", spy_v, spy_d)
record("BENCH_QQQ", qqq_v, qqq_d)
spy_r=daily_rets(spy_v)

# strict-buy counts (entry universe sanity)
for t in VOLATILE:
    n=int(SIG[t]["strict_buy"].loc["2022-10-03":"2026-11-06"].sum())
    print("strict buys", t, n)
print("total strict buys (volatile universe, window):",
      sum(int(SIG[t]["strict_buy"].loc["2022-10-03":"2026-11-06"].sum()) for t in VOLATILE))

# full barbells, park in SPY
for variant in ["V5m","V6a","V6b","V6c"]:
    r=run_barbell(variant, park="SPY")
    v,_=slice_norm(r)
    rf=run_barbell(variant, park="SPY", cost=0.0)
    vf,_=slice_norm(rf)
    wins=[t for t in r["trades"] if t["net"]>0]
    losses=[t for t in r["trades"] if t["net"]<=0]
    vol_c, spy_c = spy_vs_trade_windows(r["trades"])
    tot_days=len(cal_w)
    record(variant, v, cal_w, extra={
        "trades":len(r["trades"]),
        "win_rate":len(wins)/len(r["trades"]) if r["trades"] else None,
        "avg_win":float(np.mean([t["net"] for t in wins])) if wins else None,
        "avg_loss":float(np.mean([t["net"] for t in losses])) if losses else None,
        "avg_hold_days":float(np.mean([t["hold_days"] for t in r["trades"]])) if r["trades"] else None,
        "median_hold_days":float(np.median([t["hold_days"] for t in r["trades"]])) if r["trades"] else None,
        "vol_days":r["vol_days"], "park_days":r["park_days"],
        "pct_time_volatile":r["vol_days"]/tot_days if tot_days else None,
        "pct_time_parked_SPY":r["park_days"]/tot_days if tot_days else None,
        "frictionless_total":stats(vf, cal_w)["total"],
        "volatile_trades_compounded":vol_c, "spy_over_same_windows":spy_c,
        "open":r["open"]})
    pd.DataFrame(r["trades"]).to_csv(f"{OUT}/trades_wider_exit_{variant}.csv", index=False)

# blends: 80% SPY + 20% volatile-only sleeve (cash when flat), daily rebalanced
sleeve_curves={}
for variant in ["V6a","V6b"]:
    r=run_barbell(variant, park=None)
    v,_=slice_norm(r); sleeve_curves[variant]=v
    sr=daily_rets(v)
    port=[START_CAP]
    for k in range(1, len(spy_v)):
        port.append(port[-1]*(1+0.80*spy_r[k]+0.20*sr[k]))
    record(f"{variant}-blend_80SPY_20sleeve", port, cal_w,
           extra={"w_spy":0.80, "sleeve":variant, "frictionless_total":None})

# $523k dollar figures
for name, rec in results.items():
    o=rec["overall"]
    rec["on_523k"]={"final_523k":523000*(1+o["total"]), "maxDD_dollars_523k":523000*abs(o["maxDD"])}

json.dump(results, open("/tmp/wider_exit_results.json","w"), indent=1, default=str)
print("done")
