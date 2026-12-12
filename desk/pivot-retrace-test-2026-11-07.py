#!/usr/bin/env python3
"""
Pivot-retrace test — Ani's idea, approved 2026-11-08. Paper only. No trades placed.

Her idea, in her words: when the trend changes, the stock breaks the 9 EMA,
hits the 21 or 50 EMA or a key level, then retraces back to a pivot point
before continuing the trend — that retrace-to-pivot should be the best entry
(in an uptrend) or exit (in a downtrend).

This test is broader than the pullback test (volatile-only + Strong Buy only,
9 trades from 165 triggers): ALL watchlist tickers, Balanced Buy trigger,
retrace to the 21 OR 50 EMA (the "pivot"). A "key level" here is one of those
EMAs only — no per-ticker horizontal pivots invented from chart reading.

DEFINITIONS — fixed in advance, do not tune after seeing results:
- Trigger (long): Balanced Buy — daily close above 9 EMA (reclaim: prev close
  <= prev 9 EMA) + confluence >=2 + weekly NOT in downtrend + QQQ above its
  pivot + volume above 20-day average + no catalyst guard in 2026-10-27->11-06.
  Same 5-condition definition as the decisive test; trendline gate OMITTED
  from the proxy, as documented in the decisive test (dashboard trendline was
  'not in force' on most sampled Balanced buys; a swing-high approximation
  over-fired and blocked the known 2026-09-17 IREN buy).
- R21 entry: after the trigger, price must REACH the 21 EMA (daily close >=
  21 EMA) within 5 trading days of the trigger (trigger day = day 0; if the
  trigger close is already >= 21 EMA, reached on day 0), then PULL BACK to it
  (daily close <= 21 EMA) within 10 trading days of the trigger, then RECLAIM
  it (next daily close > 21 EMA, also within 10 trading days). Enter at that
  reclaim close. If no reach/pullback/reclaim in window, trigger expires.
  A fresh Balanced Buy while a watch is active resets the watch.
- R50 entry: same, with the 50 EMA instead of the 21 EMA.
- Exit (both): weekly close below the entry EMA (21 for R21, 50 for R50),
  exit Friday close. Weekly EMA computed from Friday weekly closes,
  reindexed to the daily calendar (same as V6b / pullback test). No exit on
  the entry day. This is also the downtrend exit: a break of the 9 EMA down,
  retrace to the EMA/pivot, and failure to reclaim it (weekly close below it)
  is the exit, not a new short — no short positions are taken in this test.
- Park: 100% in SPY (Adj Close, total return) when flat. Single-position,
  tie-break FIXED in advance: highest 20-day momentum.
- Blends: R21-blend and R50-blend, 80% SPY buy-hold / 20% retrace sleeve
  (cash when flat), daily rebalanced — same method as the blended test.

Universe: all 55 watchlist tickers EXCEPT SPY (the park asset — buying it
would be circular) and VIXY (inverse-volatility ETF, not a long trend name):
53 tradeable names, including QQQ.
Window: 2022-10-03 to 2026-11-06. Start capital $10,000. Costs 7.5 bps/side,
no slippage/tax, no look-ahead, entry/exit at signal close.
No fundamental data used (price/volume only) — fundamental score left blank
per the skill, not filled with a neutral placeholder.
"""
import pandas as pd, numpy as np, os, json

DATA = "/tmp/pullback/prices"
OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST = 0.00075
START_CAP = 10000.0
GUARD_START = pd.Timestamp("2026-10-27"); GUARD_END = pd.Timestamp("2026-11-06")
TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
UNIVERSE = [t for t in TICKERS if t not in ("SPY", "VIXY")]
REACH_DAYS = 5
WINDOW_DAYS = 10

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
      "-> 2026-11-06", float(prices["SPY"].loc["2026-11-06"]),
      "| tickers:", len(prices), "| universe:", len(UNIVERSE))

qqq_close = prices["QQQ"].reindex(cal)

def weekly_ema(t, n):
    c = prices[t].reindex(cal)
    wk = c.resample("W-FRI").last()
    return ema(wk, n).reindex(cal, method="ffill")

WK_E21 = {t: weekly_ema(t, 21) for t in TICKERS}
WK_E50 = {t: weekly_ema(t, 50) for t in TICKERS}
week_end = set()
for i, dt in enumerate(cal):
    if i == len(cal)-1 or cal[i+1].isocalendar().week != dt.isocalendar().week or cal[i+1].year != dt.year:
        week_end.add(i)

def build_signals(t):
    c = prices[t].reindex(cal); h = highs[t].reindex(cal); l = lows[t].reindex(cal); v = vols[t].reindex(cal)
    e9 = ema(c, 9); e21 = ema(c, 21); e50 = ema(c, 50)
    vol20 = v.rolling(20).mean()
    pivot = ((h.shift(1)+l.shift(1)+c.shift(1))/3)
    wk = c.resample("W-FRI").last(); wk_h = h.resample("W-FRI").max(); wk_l = l.resample("W-FRI").min()
    lh = (wk_h < wk_h.shift(1)) & (wk_h.shift(1) < wk_h.shift(2))
    ll = (wk_l < wk_l.shift(1)) & (wk_l.shift(1) < wk_l.shift(2))
    downtrend_wk = (lh & ll).reindex(cal, method="ffill")
    weekly_ok = ~downtrend_wk.fillna(False)
    conf = ((c > pivot).astype(int) + (c > e21).astype(int) + (v > vol20).astype(int) + (e9 > e21).astype(int))
    qqq_h = highs["QQQ"].reindex(cal); qqq_l = lows["QQQ"].reindex(cal)
    qqq_pivot = ((qqq_h.shift(1)+qqq_l.shift(1)+qqq_close.shift(1))/3)
    qqq_gate = qqq_close > qqq_pivot
    guard = (cal >= GUARD_START) & (cal <= GUARD_END)
    reclaim = (c > e9) & (c.shift(1) <= e9.shift(1))
    balanced_buy = reclaim & (conf >= 2) & weekly_ok & qqq_gate & (v > vol20) & (~guard)
    return pd.DataFrame({"close": c, "adj": adj[t].reindex(cal), "ema9": e9, "ema21": e21,
                         "ema50": e50, "balanced_buy": balanced_buy.fillna(False)})

SIG = {t: build_signals(t) for t in prices}
def momentum(t, i):
    c = SIG[t]["close"]
    return float(c.iloc[i]/c.iloc[i-20]-1) if i >= 20 else 0.0

def stats(values, dates):
    v = np.array(values, dtype=float); d = pd.DatetimeIndex(dates)
    total = v[-1]/v[0]-1
    rets = np.diff(v)/v[:-1]
    sharpe = float(np.mean(rets)/np.std(rets)*np.sqrt(252)) if np.std(rets) > 0 else 0.0
    peak = np.maximum.accumulate(v); dd = v/peak-1; mdd = float(dd.min())
    yrs = (d[-1]-d[0]).days/365.25
    ann = (1+total)**(1/yrs)-1 if yrs > 0 else 0
    calmar = float(ann/abs(mdd)) if mdd != 0 else 0.0
    return {"total": float(total), "final": float(v[-1]), "ann": float(ann),
            "sharpe": float(sharpe), "maxDD": float(mdd), "calmar": float(calmar)}

PERIODS_GATE = {
 "G1 2022-10-03-2023-12-29": ("2022-10-03", "2023-12-29"),
 "G2 2024-01-02-2025-10-24": ("2024-01-02", "2025-10-24"),
 "G3 2025-10-27-2026-11-06": ("2025-10-27", "2026-11-06"),
}
def subperiod_stats(values, dates):
    out = {}; v = pd.Series(values, index=pd.DatetimeIndex(dates))
    for name, (a, b) in PERIODS_GATE.items():
        s = v.loc[a:b]
        out[name] = stats(s.values, s.index) if len(s) >= 2 else None
    return out

start_idx = cal.get_loc("2022-10-03")
cal_w = cal[start_idx:]
spy_adj = adj["SPY"].reindex(cal)

def run_retrace(ema_n, park="SPY", cost=COST):
    """Single-position pivot-retrace barbell for EMA ema_n (21 or 50).
    park='SPY': hold SPY Adj when flat. park=None: cash when flat (sleeve)."""
    ema_col = f"ema{ema_n}"
    wk_ema = WK_E21 if ema_n == 21 else WK_E50
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; trigger_px = None; trigger_date = None
    touch_px = None; reach_px = None
    park_shares = 0.0
    values = []; trades = []; triggers = []
    watches = {}  # t -> {trigger_idx, trigger_px, trigger_date, reached, reach_idx, reach_px, touched, touch_idx, touch_px}
    vol_days = 0; park_days = 0; cash_days = 0
    n_triggers = 0; n_entries = 0; n_expired = 0; n_skipped_holding = 0
    for i, dt in enumerate(cal):
        in_window = i >= start_idx
        # 1) holding: mark to market, weekly-EMA exit (not on entry day)
        if holding:
            s = SIG[holding]
            prev = float(s["close"].iloc[i-1]) if i > 0 else float(s["close"].iloc[i])
            cur = float(s["close"].iloc[i])
            value = value * (cur/prev)
            if in_window: vol_days += 1
            if i != entry_idx and i in week_end:
                w = wk_ema[holding].iloc[i]
                if not np.isnan(w) and cur < float(w):
                    exit_val = value * (1-cost)
                    trades.append({"ticker": holding,
                                   "trigger": str(trigger_date.date()) if trigger_date is not None else "",
                                   "trigger_px": trigger_px,
                                   "in": str(entry_date.date()), "out": str(dt.date()),
                                   "in_px": entry_px, "out_px": cur,
                                   "net": exit_val/entry_val-1,
                                   "hold_days": i-entry_idx,
                                   "entry_vs_trigger_pct": (entry_px-trigger_px)/trigger_px*100 if trigger_px else None,
                                   "touch_px": touch_px, "reach_px": reach_px})
                    value = exit_val; holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None; trigger_px = None
                    trigger_date = None; touch_px = None; reach_px = None
        elif park and park_shares > 0:
            value = park_shares * float(spy_adj.iloc[i])
            if in_window: park_days += 1
        elif park is None:
            if in_window: cash_days += 1
        # 2) watches: new triggers (reset if active), reach/touch/expiry
        if in_window:
            for t in UNIVERSE:
                if t not in SIG: continue
                if bool(SIG[t]["balanced_buy"].iloc[i]):
                    n_triggers += 1
                    cur = float(SIG[t]["close"].iloc[i]); e = float(SIG[t][ema_col].iloc[i])
                    if t in watches:
                        # fresh trigger resets the active watch: the old trigger
                        # row is superseded, not left pending forever
                        old = watches[t]
                        for row in reversed(triggers):
                            if row["ticker"] == t and row["trigger_date"] == str(old["trigger_date"].date()) and row["outcome"] == "pending":
                                row["outcome"] = "superseded-reset"; break
                    watches[t] = {"trigger_idx": i, "trigger_px": cur, "trigger_date": dt,
                                  "reached": cur >= e, "reach_idx": i if cur >= e else None,
                                  "reach_px": cur if cur >= e else None,
                                  "touched": False, "touch_idx": None, "touch_px": None}
                    triggers.append({"ticker": t, "trigger_date": str(dt.date()),
                                     "trigger_px": cur, "outcome": "pending"})
            for t in list(watches.keys()):
                w = watches[t]
                age = i - w["trigger_idx"]
                if age > WINDOW_DAYS:
                    n_expired += 1
                    for row in reversed(triggers):
                        if row["ticker"] == t and row["trigger_date"] == str(w["trigger_date"].date()) and row["outcome"] == "pending":
                            row["outcome"] = "expired"; break
                    del watches[t]; continue
                if age == 0: continue  # reach already evaluated at creation
                s = SIG[t]; cur = float(s["close"].iloc[i]); e = float(s[ema_col].iloc[i])
                if not w["reached"]:
                    if age <= REACH_DAYS and cur >= e:
                        w["reached"] = True; w["reach_idx"] = i; w["reach_px"] = cur
                    elif age > REACH_DAYS:
                        # never reached within 5 days: expires on the 10-day clock
                        pass
                    continue
                if not w["touched"] and cur <= e:
                    w["touched"] = True; w["touch_idx"] = i; w["touch_px"] = cur
        # 3) entry candidates: touched + reclaim today
        cands = []
        if in_window:
            for t in list(watches.keys()):
                w = watches[t]
                age = i - w["trigger_idx"]
                if age < 1 or age > WINDOW_DAYS: continue
                if not w["reached"] or not w["touched"]: continue
                s = SIG[t]; cur = float(s["close"].iloc[i]); e = float(s[ema_col].iloc[i])
                if cur > e:
                    cands.append((momentum(t, i), t))
        if cands and holding is None and in_window:
            cands.sort(reverse=True); t = cands[0][1]
            w = watches[t]
            px = float(SIG[t]["close"].iloc[i])
            if park and park_shares > 0:
                value = park_shares * float(spy_adj.iloc[i]) * (1-cost); park_shares = 0.0
            invest = value * (1-cost)
            holding = t; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
            trigger_px = w["trigger_px"]; trigger_date = w["trigger_date"]
            touch_px = w["touch_px"]; reach_px = w["reach_px"]
            n_entries += 1
            for row in reversed(triggers):
                if row["ticker"] == t and row["trigger_date"] == str(trigger_date.date()) and row["outcome"] == "pending":
                    row["outcome"] = "entered"; row["entry_date"] = str(dt.date()); row["entry_px"] = px; break
            del watches[t]
            for _mom, t2 in cands[1:]:
                n_skipped_holding += 1
                for row in reversed(triggers):
                    if row["ticker"] == t2 and row["outcome"] == "pending":
                        row["outcome"] = "skipped-holding"; break
                if t2 in watches: del watches[t2]
        elif cands and holding is not None and in_window:
            for _mom, t2 in cands:
                n_skipped_holding += 1
                for row in reversed(triggers):
                    if row["ticker"] == t2 and row["outcome"] == "pending":
                        row["outcome"] = "skipped-holding"; break
                if t2 in watches: del watches[t2]
        # 4) park entry if flat and not holding
        if holding is None and park and park_shares == 0 and in_window:
            park_shares = (value * (1-cost)) / float(spy_adj.iloc[i])
            value = park_shares * float(spy_adj.iloc[i])
        values.append(value)
    n_pending = sum(1 for r in triggers if r["outcome"] == "pending")
    return {"values": values, "trades": trades, "triggers": triggers,
            "vol_days": vol_days, "park_days": park_days, "cash_days": cash_days,
            "open": holding, "n_triggers": n_triggers, "n_entries": n_entries,
            "n_expired": n_expired, "n_skipped_holding": n_skipped_holding,
            "n_pending": n_pending}

def slice_norm(res):
    v = res["values"][start_idx:]; d = cal_w
    scale = START_CAP / v[0]
    return [x*scale for x in v], d

def daily_rets(values):
    v = np.array(values, dtype=float)
    return np.concatenate([[0.0], np.diff(v)/v[:-1]])

results = {}
def record(name, values, dates, extra=None):
    st = stats(values, dates)
    rec = {"overall": st, "gate": subperiod_stats(values, dates)}
    if extra: rec.update(extra)
    results[name] = rec
    print(name, f"total {st['total']*100:.2f}% final ${st['final']:,.0f} ann {st['ann']*100:.1f}% "
          f"Sharpe {st['sharpe']:.2f} maxDD {st['maxDD']*100:.1f}% Calmar {st['calmar']:.2f}")
    return rec

def bench_curve(t):
    s = adj[t].reindex(cal).loc["2022-10-03":"2026-11-06"]
    return [x*(START_CAP/s.iloc[0]) for x in s.values], s.index
spy_v, spy_d = bench_curve("SPY"); qqq_v, qqq_d = bench_curve("QQQ")
record("BENCH_SPY", spy_v, spy_d)
record("BENCH_QQQ", qqq_v, qqq_d)
spy_r = daily_rets(spy_v)

for t in UNIVERSE:
    n = int(SIG[t]["balanced_buy"].loc["2022-10-03":"2026-11-06"].sum())
    if n: print("balanced buys", t, n)
print("total Balanced Buy triggers (universe, window):",
      sum(int(SIG[t]["balanced_buy"].loc["2022-10-03":"2026-11-06"].sum()) for t in UNIVERSE))

tot_days = len(cal_w)
for ema_n, label in [(21, "R21"), (50, "R50")]:
    r = run_retrace(ema_n, park="SPY")
    v, _ = slice_norm(r)
    rf = run_retrace(ema_n, park="SPY", cost=0.0)
    vf, _ = slice_norm(rf)
    wins = [t for t in r["trades"] if t["net"] > 0]
    losses = [t for t in r["trades"] if t["net"] <= 0]
    top_wins = sorted(r["trades"], key=lambda t: t["net"], reverse=True)[:3]
    top_losses = sorted(r["trades"], key=lambda t: t["net"])[:3]
    record(label, v, cal_w, extra={
        "trades": len(r["trades"]),
        "n_triggers": r["n_triggers"], "n_entries": r["n_entries"],
        "n_expired": r["n_expired"], "n_skipped_holding": r["n_skipped_holding"],
        "n_pending_end": r["n_pending"],
        "pct_triggers_entered": r["n_entries"]/r["n_triggers"] if r["n_triggers"] else None,
        "win_rate": len(wins)/len(r["trades"]) if r["trades"] else None,
        "avg_win": float(np.mean([t["net"] for t in wins])) if wins else None,
        "avg_loss": float(np.mean([t["net"] for t in losses])) if losses else None,
        "avg_hold_days": float(np.mean([t["hold_days"] for t in r["trades"]])) if r["trades"] else None,
        "median_hold_days": float(np.median([t["hold_days"] for t in r["trades"]])) if r["trades"] else None,
        "avg_entry_vs_trigger_pct": float(np.mean([t["entry_vs_trigger_pct"] for t in r["trades"] if t["entry_vs_trigger_pct"] is not None])) if r["trades"] else None,
        "vol_days": r["vol_days"], "park_days": r["park_days"],
        "pct_time_invested": r["vol_days"]/tot_days if tot_days else None,
        "pct_time_parked_SPY": r["park_days"]/tot_days if tot_days else None,
        "frictionless_total": stats(vf, cal_w)["total"],
        "open": r["open"],
        "top_3_wins": top_wins, "top_3_losses": top_losses})
    pd.DataFrame(r["trades"]).to_csv(f"{OUT}/trades_pivot_R{ema_n}.csv", index=False)
    pd.DataFrame(r["triggers"]).to_csv(f"{OUT}/triggers_pivot_R{ema_n}.csv", index=False)
    # blend: 80% SPY + 20% retrace sleeve (cash when flat)
    rs = run_retrace(ema_n, park=None)
    vs, _ = slice_norm(rs)
    sr = daily_rets(vs)
    port = [START_CAP]
    for k in range(1, len(spy_v)):
        port.append(port[-1]*(1 + 0.80*spy_r[k] + 0.20*sr[k]))
    record(f"{label}-blend_80SPY_20sleeve", port, cal_w,
           extra={"w_spy": 0.80, "sleeve_trades": len(rs["trades"]),
                  "sleeve_triggers": rs["n_triggers"], "sleeve_entries": rs["n_entries"]})
    pd.DataFrame(rs["trades"]).to_csv(f"{OUT}/trades_pivot_R{ema_n}_sleeve.csv", index=False)

for name, rec in results.items():
    o = rec["overall"]
    rec["on_523k"] = {"final_523k": 523000*(1+o["total"]), "maxDD_dollars_523k": 523000*abs(o["maxDD"])}

json.dump(results, open("/tmp/pivot_retrace_results.json", "w"), indent=1, default=str)
print("done")
