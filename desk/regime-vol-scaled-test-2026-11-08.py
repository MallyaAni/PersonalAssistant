#!/usr/bin/env python3
"""
Systematic sweep — the last rotation test in this series, approved 2026-11-08.
Paper only. No trades placed.

Purpose: one-off tweaks have all failed the gate (V1/V2/V3/V4/V5, blended,
wider-exit, pullback, pivot-retrace). Trying combinations one by one risks
data-mining a lucky pass. This sweep pre-registers 12 combos ONLY, runs them
all, reports ALL of them, and requires a combo to pass on an UNSEEN test
period (2025-01-02 to 2026-11-06) as well as overall. No combos are added or
dropped after seeing results.

GRID (fixed in advance):
 1. Balanced direct, no retrace, 9-EMA exit, all 55 tradeable, full, park SPY
 2. Balanced direct, weekly-21 exit, all 55 tradeable, full, park SPY
 3. Balanced retrace-21, weekly-21 exit, all 55 tradeable, full, park SPY (R21)
 4. Balanced retrace-50, weekly-50 exit, all 55 tradeable, full, park SPY (R50)
 5. Strong retrace-21, weekly-21 exit, volatile only (17), full, park SPY
 6. Strong retrace-21, weekly-21 exit, all 55 tradeable, full, park SPY
 7. Strong retrace-50, weekly-50 exit, volatile only, full, park SPY
 8. Strong retrace-21, 2x ATR trailing exit, volatile only, full, park SPY
 9. Balanced retrace-21, weekly-21 exit, all 55 tradeable, 80% SPY / 20% sleeve
10. Strong retrace-21, weekly-21 exit, volatile only, 80% SPY / 20% sleeve
11. Strong direct, weekly-21 exit, volatile only, full, park SPY (V6b)
12. Faber slow rule, SPY/QQQ only, monthly

DEFINITIONS (as in prior reports; trendline gate omitted from the proxy, as
documented in the decisive test):
- Balanced Buy (5-condition): daily close above 9 EMA (reclaim: prev close
  <= prev 9 EMA) + confluence >=2 of [close > pivot, close > 21 EMA,
  volume > 20-day avg, 9 EMA > 21 EMA] + weekly NOT in downtrend + QQQ close
  above its pivot + volume > 20-day average + no catalyst guard 2026-10-27
  -> 2026-11-06.
- Strong Buy (8-condition): two consecutive closes above 9 EMA + confluence
  >=2 + weekly OK + QQQ gate + no guard + volume > 20-day avg + close above
  200-day SMA (ticker and QQQ) + Hurst 2-of-3 + regime UP (QQQ trailing
  3-year or 12-month return > 0). Same definition as the pullback / wider-exit
  scripts.
- Retrace: after a trigger, price must REACH the EMA (daily close >= EMA)
  within 5 trading days of the trigger (trigger day = day 0), then PULL BACK
  (daily close <= EMA) within 10 trading days, then RECLAIM (next daily
  close > EMA, also within 10 days). Enter at the reclaim close. A fresh
  trigger while a watch is active resets the watch. NOTE: this is the pivot
  test's retrace definition, applied uniformly to combos 3-10. It is NOT the
  pullback test's definition (which had no reach-in-5 requirement), so combo 5
  will not exactly reproduce the pullback test's +233.5% — that difference is
  stated here, not hidden.
- Direct: enter at the trigger close.
- Exits: 9-EMA = daily close below 9 EMA; weekly-21/50 = Friday close below
  the weekly EMA of that length (weekly EMA from Friday weekly closes,
  forward-filled); 2x ATR trailing = stop = highest close since entry minus
  2 x ATR(14), exit at a daily close below the stop. Exits are checked from
  the day after entry (same as the pivot / pullback engines). No shorts.
- Tie-break FIXED in advance: highest 20-day momentum. Single position.
- Universe "all 55 tradeable": 53 names — all 55 watchlist tickers EXCEPT
  SPY (the park asset; buying it would be circular) and VIXY (inverse-vol
  ETF, not a long trend name). Same universe as the pivot test. The decisive
  test's V1 additionally excluded QQQ; that difference is noted in the report.
- Volatile universe (17): IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, MU, WDC,
  STX, SNDK, AMD, COHR, CRDO, LRCX, NVDA, PLTR.
- Park: full barbells hold SPY (Adj Close, total return) when flat. Blends
  are 80% SPY buy-hold + 20% sleeve (cash when flat), daily rebalanced to
  target weights — same method as the blended test.
- Costs: 7.5 bps/side, no slippage/tax, no look-ahead, entry/exit at signal
  close. $10,000 start. Window 2022-10-03 to 2026-11-06 (signals computed
  from 2022-01-03, 200-day warm-up).
- No fundamental data used (price/volume only) — fundamental score left blank
  per the skill, not filled with a neutral placeholder.
- Faber (combo 12): at each month-end, hold SPY if SPY close > its 200-day
  SMA, else hold QQQ if QQQ close > its 200-day SMA, else cash. Rebalance
  monthly only; a switch pays 7.5 bps on each side (sell + buy); holding the
  same asset costs nothing. Initial position set at the 2022-09-30 month-end
  decision, held from 2022-10-03.

WALK-FORWARD:
- Tune period: 2022-10-03 to 2024-12-31. Combos are ranked there by number
  of tune gate legs passed (return beats both benchmarks / drawdown within
  5pp of SPY / Sharpe >= SPY), tie-break tune total return.
- Test period (unseen): 2025-01-02 to 2026-11-06.
- A combo "passes" only if it passes the gate on the TEST period AND
  overall. Test gate: test total beats both benchmarks' test totals; beats
  both in both test sub-slices (2025-01-02 to 2025-10-24, and G3
  2025-10-27 to 2026-11-06); test maxDD no worse than SPY's test maxDD by
  more than 5pp; test Sharpe >= SPY's test Sharpe. Overall gate: overall
  total beats both benchmarks; beats both in at least 2 of 3 gate sub-periods
  G1/G2/G3; overall maxDD no worse than SPY's overall maxDD by more than
  5pp; overall Sharpe >= SPY's overall Sharpe (1.24).
"""
import pandas as pd, numpy as np, os, json

DATA = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/prices"
OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST = 0.00075
START_CAP = 10000.0
GUARD_START = pd.Timestamp("2026-10-27"); GUARD_END = pd.Timestamp("2026-11-06")
TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
UNIVERSE = [t for t in TICKERS if t not in ("SPY", "VIXY")]
VOLATILE = ["IREN","CRWV","NBIS","APLD","CIFR","WULF","CORZ","MU","WDC","STX","SNDK","AMD","COHR","CRDO","LRCX","NVDA","PLTR"]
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
      "| tickers:", len(prices), "| tradeable universe:", len(UNIVERSE),
      "| volatile:", len(VOLATILE))

qqq_close = prices["QQQ"].reindex(cal)
qqq_sma200 = qqq_close.rolling(200).mean()
qqq_ret3y = qqq_close/qqq_close.shift(756)-1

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

def atr14(t):
    h=highs[t].reindex(cal); l=lows[t].reindex(cal); c=prices[t].reindex(cal)
    prev=c.shift(1)
    tr=pd.concat([(h-l).abs(), (h-prev).abs(), (l-prev).abs()], axis=1).max(axis=1)
    return tr.ewm(span=14, adjust=False).mean()
ATR = {t: atr14(t) for t in TICKERS}

def build_signals(t):
    c = prices[t].reindex(cal); h = highs[t].reindex(cal); l = lows[t].reindex(cal); v = vols[t].reindex(cal)
    e9 = ema(c, 9); e21 = ema(c, 21); e50 = ema(c, 50); sma200 = c.rolling(200).mean()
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
    two_up = (c > e9) & (c.shift(1) > e9.shift(1)) & (c.shift(2) <= e9.shift(2))
    ret12m = c/c.shift(252)-1
    hurst = ((e9 > e21).astype(int) + (ret12m > 0).astype(int) + (e50 > sma200).astype(int))
    regime_up = (qqq_ret3y > 0) | (qqq_close/qqq_close.shift(252)-1 > 0)
    strict_buy = two_up & (conf >= 2) & weekly_ok & qqq_gate & (~guard) & (v > vol20) & (c > sma200) & (qqq_close > qqq_sma200) & (hurst >= 2) & regime_up
    sell9 = c < e9
    return pd.DataFrame({"close": c, "adj": adj[t].reindex(cal), "ema9": e9, "ema21": e21,
                         "ema50": e50, "balanced_buy": balanced_buy.fillna(False),
                         "strict_buy": strict_buy.fillna(False), "sell9": sell9.fillna(False)})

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

start_idx = cal.get_loc("2022-10-03")
cal_w = cal[start_idx:]
spy_adj = adj["SPY"].reindex(cal)
qqq_adj = adj["QQQ"].reindex(cal)

# ---------------- engines ----------------

def run_direct(buy_col, universe, exit_mode, park="SPY", cost=COST):
    """Single-position direct entry at the trigger close.
    exit_mode: 'ema9' (daily close < 9 EMA) or 'weekly21' (Friday close <
    weekly 21 EMA). park='SPY': hold SPY Adj when flat. park=None: cash."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0; cash_days = 0
    for i, dt in enumerate(cal):
        if holding:
            s = SIG[holding]
            prev = float(s["close"].iloc[i-1]) if i > 0 else float(s["close"].iloc[i])
            cur = float(s["close"].iloc[i])
            value = value * (cur/prev)
            if i >= start_idx: in_days += 1
            do_exit = False
            if i != entry_idx:
                if exit_mode == "ema9":
                    do_exit = bool(s["sell9"].iloc[i])
                elif exit_mode == "weekly21":
                    if i in week_end:
                        w = WK_E21[holding].iloc[i]
                        do_exit = (not np.isnan(w)) and cur < float(w)
            if do_exit:
                exit_val = value * (1-cost)
                trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                               "in_px": entry_px, "out_px": cur, "net": exit_val/entry_val-1,
                               "hold_days": i-entry_idx})
                value = exit_val; holding = None; entry_px = None; entry_val = None
                entry_date = None; entry_idx = None
        elif park and park_shares > 0:
            value = park_shares * float(spy_adj.iloc[i])
            if i >= start_idx: park_days += 1
        elif park is None:
            if i >= start_idx: cash_days += 1
        if holding is None and i >= start_idx:
            cands = []
            for t in universe:
                if t not in SIG: continue
                if bool(SIG[t][buy_col].iloc[i]):
                    cands.append((momentum(t, i), t))
            if cands:
                cands.sort(reverse=True); t = cands[0][1]
                px = float(SIG[t]["close"].iloc[i])
                if park and park_shares > 0:
                    value = park_shares * float(spy_adj.iloc[i]) * (1-cost); park_shares = 0.0
                invest = value * (1-cost)
                holding = t; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
                value = invest
            elif park and park_shares == 0:
                park_shares = (value * (1-cost)) / float(spy_adj.iloc[i])
                value = park_shares * float(spy_adj.iloc[i])
        values.append(value)
    return {"values": values, "trades": trades, "in_days": in_days,
            "park_days": park_days, "cash_days": cash_days, "open": holding}

def run_retrace(buy_col, universe, ema_n, exit_mode, park="SPY", cost=COST):
    """Single-position retrace entry (pivot engine, parameterised).
    buy_col: 'balanced_buy' or 'strict_buy'. ema_n: 21 or 50.
    exit_mode: 'weekly' (Friday close < weekly EMA of ema_n) or 'atr'
    (2x ATR(14) trailing stop, daily close below stop)."""
    ema_col = f"ema{ema_n}"
    wk_ema = WK_E21 if ema_n == 21 else WK_E50
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; trigger_px = None; trigger_date = None
    touch_px = None; reach_px = None; peak = None
    park_shares = 0.0
    values = []; trades = []; triggers = []
    watches = {}
    vol_days = 0; park_days = 0; cash_days = 0
    n_triggers = 0; n_entries = 0; n_expired = 0; n_skipped_holding = 0
    for i, dt in enumerate(cal):
        in_window = i >= start_idx
        # 1) holding: mark to market, exit (not on entry day)
        if holding:
            s = SIG[holding]
            prev = float(s["close"].iloc[i-1]) if i > 0 else float(s["close"].iloc[i])
            cur = float(s["close"].iloc[i])
            value = value * (cur/prev)
            if in_window: vol_days += 1
            peak = max(peak, cur) if peak is not None else cur
            do_exit = False
            if i != entry_idx:
                if exit_mode == "weekly":
                    if i in week_end:
                        w = wk_ema[holding].iloc[i]
                        do_exit = (not np.isnan(w)) and cur < float(w)
                elif exit_mode == "atr":
                    a = float(ATR[holding].iloc[i])
                    if not np.isnan(a):
                        do_exit = cur < (peak - 2.0*a)
            if do_exit:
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
                trigger_date = None; touch_px = None; reach_px = None; peak = None
        elif park and park_shares > 0:
            value = park_shares * float(spy_adj.iloc[i])
            if in_window: park_days += 1
        elif park is None:
            if in_window: cash_days += 1
        # 2) watches: new triggers (fresh trigger resets an active watch),
        #    reach / pullback-touch / expiry
        if in_window:
            for t in universe:
                if t not in SIG: continue
                if bool(SIG[t][buy_col].iloc[i]):
                    n_triggers += 1
                    cur = float(SIG[t]["close"].iloc[i]); e = float(SIG[t][ema_col].iloc[i])
                    if t in watches:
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
                if age == 0: continue
                s = SIG[t]; cur = float(s["close"].iloc[i]); e = float(s[ema_col].iloc[i])
                if not w["reached"]:
                    if age <= REACH_DAYS and cur >= e:
                        w["reached"] = True; w["reach_idx"] = i; w["reach_px"] = cur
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
            touch_px = w["touch_px"]; reach_px = w["reach_px"]; peak = px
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
        # 4) park entry if flat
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

def run_faber(cost=COST):
    """Monthly Faber rule on SPY/QQQ only. Position decided at month-end
    close, held from the next trading day. A switch pays cost on each side."""
    spy_c = prices["SPY"].reindex(cal); qqq_c = prices["QQQ"].reindex(cal)
    spy_sma = spy_c.rolling(200).mean(); qqq_sma = qqq_c.rolling(200).mean()
    month_end = set()
    for i, dt in enumerate(cal):
        if i == len(cal)-1 or cal[i+1].month != dt.month or cal[i+1].year != dt.year:
            month_end.add(i)
    def target(i):
        if float(spy_c.iloc[i]) > float(spy_sma.iloc[i]): return "SPY"
        if float(qqq_c.iloc[i]) > float(qqq_sma.iloc[i]): return "QQQ"
        return "CASH"
    value = START_CAP; holding = None; shares = 0.0
    entry_px = None; entry_val = None; entry_date = None
    values = []; trades = []; in_days = 0; spy_days = 0; qqq_days = 0; cash_days = 0
    for i, dt in enumerate(cal):
        if holding == "SPY":
            a = float(spy_adj.iloc[i]); prev = float(spy_adj.iloc[i-1]) if i > 0 else a
            value = value * (a/prev)
            if i >= start_idx: in_days += 1; spy_days += 1
        elif holding == "QQQ":
            a = float(qqq_adj.iloc[i]); prev = float(qqq_adj.iloc[i-1]) if i > 0 else a
            value = value * (a/prev)
            if i >= start_idx: in_days += 1; qqq_days += 1
        else:
            if i >= start_idx: cash_days += 1
        if i in month_end:
            tgt = target(i)
            if tgt != holding:
                # sell current at today's adj close
                if holding in ("SPY", "QQQ"):
                    a = float(spy_adj.iloc[i]) if holding == "SPY" else float(qqq_adj.iloc[i])
                    exit_val = shares * a * (1-cost)
                    trades.append({"ticker": holding, "in": str(entry_date.date()) if entry_date is not None else "",
                                   "out": str(dt.date()), "in_px": entry_px, "out_px": a,
                                   "net": exit_val/entry_val-1 if entry_val else None,
                                   "hold_days": i - (cal.get_loc(entry_date) if entry_date is not None else i)})
                    value = exit_val; shares = 0.0
                holding = tgt
                if tgt in ("SPY", "QQQ"):
                    a = float(spy_adj.iloc[i]) if tgt == "SPY" else float(qqq_adj.iloc[i])
                    invest = value * (1-cost)
                    shares = invest / a
                    entry_px = a; entry_val = invest; entry_date = dt; value = invest
                else:
                    entry_px = None; entry_val = None; entry_date = None
        values.append(value)
    return {"values": values, "trades": trades, "in_days": in_days,
            "spy_days": spy_days, "qqq_days": qqq_days, "cash_days": cash_days,
            "open": holding}

# ---------------- evaluation helpers ----------------

PERIODS = {
    "overall": ("2022-10-03", "2026-11-06"),
    "tune": ("2022-10-03", "2024-12-31"),
    "test": ("2025-01-02", "2026-11-06"),
}
GATE_PERIODS = {
    "G1 2022-10-03-2023-12-29": ("2022-10-03", "2023-12-29"),
    "G2 2024-01-02-2025-10-24": ("2024-01-02", "2025-10-24"),
    "G3 2025-10-27-2026-11-06": ("2025-10-27", "2026-11-06"),
}
TUNE_SUBS = {
    "G1 2022-10-03-2023-12-29": ("2022-10-03", "2023-12-29"),
    "2024 2024-01-02-2024-12-31": ("2024-01-02", "2024-12-31"),
}
TEST_SUBS = {
    "2025 Jan-Oct 2025-01-02-2025-10-24": ("2025-01-02", "2025-10-24"),
    "G3 2025-10-27-2026-11-06": ("2025-10-27", "2026-11-06"),
}

def slice_norm(values, dates):
    """Window slice (2022-10-03..2026-11-06) rescaled to $10,000 at start."""
    v = list(values[start_idx:]); d = list(dates[start_idx:])
    scale = START_CAP / v[0]
    return [x*scale for x in v], pd.DatetimeIndex(d)

def sub_stats(values, dates, a, b):
    s = pd.Series(values, index=pd.DatetimeIndex(dates)).loc[a:b]
    if len(s) < 2: return None
    return stats(list(s.values), s.index)

def daily_rets(values):
    v = np.array(values, dtype=float)
    return np.concatenate([[0.0], np.diff(v)/v[:-1]])

def beats_both(total, spy_total, qqq_total):
    return total > spy_total and total > qqq_total

def dd_ok(maxdd, spy_maxdd):
    return maxdd >= spy_maxdd - 0.05

def sharpe_ok(sharpe, spy_sharpe):
    return sharpe >= spy_sharpe

def bench_curve(t):
    s = adj[t].reindex(cal).loc["2022-10-03":"2026-11-06"]
    return [x*(START_CAP/s.iloc[0]) for x in s.values], s.index

spy_v, spy_d = bench_curve("SPY"); qqq_v, qqq_d = bench_curve("QQQ")
BENCH = {}
for label, (a, b) in {**PERIODS, **GATE_PERIODS, **TUNE_SUBS, **TEST_SUBS}.items():
    BENCH[label] = {
        "SPY": sub_stats(spy_v, spy_d, a, b),
        "QQQ": sub_stats(qqq_v, qqq_d, a, b),
    }

def summarise_trades(trades):
    if not trades:
        return {"trades": 0, "win_rate": None, "avg_win": None, "avg_loss": None,
                "avg_hold_days": None, "median_hold_days": None,
                "top_3_wins": [], "top_3_losses": []}
    wins = [t for t in trades if t.get("net") is not None and t["net"] > 0]
    losses = [t for t in trades if t.get("net") is not None and t["net"] <= 0]
    holds = [t["hold_days"] for t in trades if t.get("hold_days") is not None]
    return {"trades": len(trades),
            "win_rate": len(wins)/len(trades) if trades else None,
            "avg_win": float(np.mean([t["net"] for t in wins])) if wins else None,
            "avg_loss": float(np.mean([t["net"] for t in losses])) if losses else None,
            "avg_hold_days": float(np.mean(holds)) if holds else None,
            "median_hold_days": float(np.median(holds)) if holds else None,
            "top_3_wins": sorted(wins, key=lambda t: t["net"], reverse=True)[:3],
            "top_3_losses": sorted(losses, key=lambda t: t["net"])[:3]}


# ---------------- regime / vol definitions ----------------

spy_c = prices["SPY"].reindex(cal)
qqq_c = prices["QQQ"].reindex(cal)
spy_sma200 = spy_c.rolling(200).mean()
qqq_sma200 = qqq_c.rolling(200).mean()
# First valid SMA200 date (for the edge-effect note)
first_sma200 = spy_sma200.first_valid_index()

def regime_at(i):
    s = (not np.isnan(spy_sma200.iloc[i])) and float(spy_c.iloc[i]) > float(spy_sma200.iloc[i])
    q = (not np.isnan(qqq_sma200.iloc[i])) and float(qqq_c.iloc[i]) > float(qqq_sma200.iloc[i])
    if s and q:
        return "UP"
    if not s:
        return "DOWN"
    return "MIXED"

def realised_vol_ann(t, i, n=20):
    c = SIG[t]["close"]
    if i < n:
        return None
    r = c.iloc[i - n + 1:i + 1].pct_change().dropna()
    if len(r) < n - 1:
        return None
    v = float(r.std(ddof=1) * np.sqrt(252))
    return v if v > 0 else None

def exposure_for(vol, target=0.15, floor=0.25):
    if vol is None or vol <= 0:
        return 1.0
    return max(floor, min(1.0, target / vol))

# ---------------- regime / vol engine ----------------

def run_rv(regime_gate=False, down_park="SPY", vol_scale=False, park="SPY", cost=COST):
    """General engine for R1-R5.
    regime_gate: trade only in UP; exit existing at next Friday close otherwise.
    down_park: 'SPY' or 'CASH' — flat park asset in a DOWN regime (only used
      when park == 'REGIME'; R2). MIXED always parks SPY.
    vol_scale: weekly (Friday close) 1/vol exposure scaling, floor 0.25.
    park: 'SPY' (flat remainder in SPY), None (cash when flat — blend sleeves),
      'REGIME' (flat park follows the regime: cash in DOWN, SPY otherwise).
    Entry/exit costs apply to the rotation leg only (exposure * value * cost);
    weekly rebalancing pays cost on |delta exposure| * value. Per-trade net
    in the log is the leg return: (out_px/in_px) * (1-cost)^2 - 1."""
    value = START_CAP
    holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None
    park_shares = 0.0
    exposure = 1.0
    values = []; trades = []
    in_days = 0; park_days = 0; cash_days = 0
    exp_sum = 0.0; exp_days = 0
    regime_counts = {"UP": 0, "DOWN": 0, "MIXED": 0}
    n_regime_exits = 0; n_entries_blocked_regime = 0
    for i, dt in enumerate(cal):
        in_window = i >= start_idx
        reg = regime_at(i)
        if in_window:
            regime_counts[reg] += 1
        # 1) mark to market
        if holding:
            s = SIG[holding]
            prev = float(s["close"].iloc[i - 1]) if i > 0 else float(s["close"].iloc[i])
            cur = float(s["close"].iloc[i])
            r_t = cur / prev - 1
            if park == "SPY":
                r_p = float(spy_adj.iloc[i] / spy_adj.iloc[i - 1] - 1) if i > 0 else 0.0
            else:
                r_p = 0.0  # park None or REGIME: remainder leg is cash in the sleeve
            value = value * (1 + exposure * r_t + (1 - exposure) * r_p)
            if in_window:
                in_days += 1; exp_sum += exposure; exp_days += 1
            # 2) exits (only from the day after entry; weekly-21 and regime exits
            #    both fire on Friday closes)
            do_exit = False; exit_reason = None
            if i != entry_idx and i in week_end:
                w = WK_E21[holding].iloc[i]
                if (not np.isnan(w)) and cur < float(w):
                    do_exit = True; exit_reason = "weekly21"
                if regime_gate and reg != "UP":
                    do_exit = True; exit_reason = "regime"
            if do_exit:
                if exit_reason == "regime":
                    n_regime_exits += 1
                exit_val = value * (1 - exposure * cost)
                trades.append({"ticker": holding, "in": str(entry_date.date()),
                               "out": str(dt.date()), "in_px": entry_px,
                               "out_px": cur,
                               "net": (cur / entry_px) * (1 - cost) ** 2 - 1,
                               "hold_days": i - entry_idx,
                               "exit_reason": exit_reason,
                               "exposure_at_exit": exposure})
                value = exit_val
                holding = None; entry_px = None; entry_val = None
                entry_date = None; entry_idx = None
        elif park_shares > 0:
            value = park_shares * float(spy_adj.iloc[i])
            if in_window:
                park_days += 1
        else:
            if in_window:
                cash_days += 1
        # 3) flat park-mode switch for REGIME park (R2)
        if holding is None and park == "REGIME" and in_window:
            want_cash = (reg == "DOWN" and down_park == "CASH")
            if want_cash and park_shares > 0:
                value = park_shares * float(spy_adj.iloc[i]) * (1 - cost)
                park_shares = 0.0
            elif (not want_cash) and park_shares == 0:
                park_shares = (value * (1 - cost)) / float(spy_adj.iloc[i])
                value = park_shares * float(spy_adj.iloc[i])
        # 4) entry (only when flat, in window, and UP if regime-gated)
        if holding is None and in_window:
            allowed = (not regime_gate) or reg == "UP"
            if not allowed:
                n_entries_blocked_regime += 1
            if allowed:
                cands = []
                for t in UNIVERSE:
                    if t not in SIG:
                        continue
                    if bool(SIG[t]["balanced_buy"].iloc[i]):
                        cands.append((momentum(t, i), t))
                if cands:
                    cands.sort(reverse=True)
                    t = cands[0][1]
                    px = float(SIG[t]["close"].iloc[i])
                    if park_shares > 0:
                        value = park_shares * float(spy_adj.iloc[i])
                        park_shares = 0.0
                    invest = value * (1 - exposure * cost)
                    holding = t; entry_px = px; entry_val = invest
                    entry_date = dt; entry_idx = i; value = invest
            if holding is None and park == "SPY" and park_shares == 0:
                park_shares = (value * (1 - cost)) / float(spy_adj.iloc[i])
                value = park_shares * float(spy_adj.iloc[i])
        # 5) Friday exposure update (vol scaling)
        if vol_scale and i in week_end:
            if holding:
                vol = realised_vol_ann(holding, i)
                e_new = exposure_for(vol)
                if e_new != exposure:
                    value = value * (1 - abs(e_new - exposure) * cost)
                    exposure = e_new
            else:
                exposure = 1.0
        values.append(value)
    return {"values": values, "trades": trades, "in_days": in_days,
            "park_days": park_days, "cash_days": cash_days, "open": holding,
            "regime_counts": regime_counts,
            "avg_exposure": (exp_sum / exp_days) if exp_days else None,
            "n_regime_exits": n_regime_exits,
            "n_entries_blocked_regime": n_entries_blocked_regime}

def blend_curve(sleeve_values):
    vs, _ = slice_norm(sleeve_values, cal)
    sr = daily_rets(vs)
    spy_r = daily_rets(spy_v)
    port = [START_CAP]
    for k in range(1, len(spy_v)):
        port.append(port[-1] * (1 + 0.80 * spy_r[k] + 0.20 * sr[k]))
    return port, spy_d

# ---------------- C02 baseline (for the drawdown decomposition) ----------------

print("=== C02 baseline (reproduction check) ===", flush=True)
c02 = run_direct(buy_col="balanced_buy", universe=UNIVERSE, exit_mode="weekly21", park="SPY")
c02_v, c02_d = slice_norm(c02["values"], cal)
c02_stats = sub_stats(c02_v, c02_d, "2022-10-03", "2026-11-06")
print(f"C02: overall {c02_stats['total']*100:.1f}% Sharpe {c02_stats['sharpe']:.2f} "
      f"maxDD {c02_stats['maxDD']*100:.1f}% trades {len(c02['trades'])} "
      f"(sweep reported +708.7% / 1.25 / -51.8% / 11 trades)", flush=True)

# C02 max-drawdown window, decomposed by regime (log returns)
_cv = np.array(c02_v)
_peak = np.maximum.accumulate(_cv)
_dd = _cv / _peak - 1
_trough = int(np.argmin(_dd))
_peak_i = int(np.argmax(_cv[:_trough + 1]))
_win_dates = c02_d[_peak_i:_trough + 1]
_logr = np.log(_cv[_peak_i + 1:_trough + 1] / _cv[_peak_i:_trough])
_reg_win = [regime_at(cal.get_loc(d)) for d in _win_dates[1:]]
_decomp = {}
for _r in ("UP", "DOWN", "MIXED"):
    _sel = [x for x, rr in zip(_logr, _reg_win) if rr == _r]
    _decomp[_r] = {"days": len(_sel), "log_ret_sum": float(np.sum(_sel)) if _sel else 0.0,
                   "compounded_pct": (float(np.exp(np.sum(_sel))) - 1) * 100 if _sel else 0.0}
# C02 log return by regime over the whole window
_all_logr = np.log(_cv[1:] / _cv[:-1])
_all_reg = [regime_at(cal.get_loc(d)) for d in c02_d[1:]]
_all_decomp = {}
for _r in ("UP", "DOWN", "MIXED"):
    _sel = [x for x, rr in zip(_all_logr, _all_reg) if rr == _r]
    _all_decomp[_r] = {"days": len(_sel), "log_ret_sum": float(np.sum(_sel)) if _sel else 0.0}
# Largest drawdown of the C02 curve restricted to DOWN/MIXED days only
# (subseries maxDD — indicative, gaps ignored)
def _subseries_maxdd(mask_days):
    _idx = [k for k in range(len(_cv)) if mask_days[k]]
    if len(_idx) < 2:
        return None
    _s = _cv[_idx]
    _p = np.maximum.accumulate(_s)
    return float((_s / _p - 1).min())
_down_mixed_mask = [regime_at(cal.get_loc(d)) in ("DOWN", "MIXED") for d in c02_d]
_up_mask = [regime_at(cal.get_loc(d)) == "UP" for d in c02_d]
c02_decomp = {
    "peak_date": str(c02_d[_peak_i].date()), "trough_date": str(c02_d[_trough].date()),
    "peak_value": float(_cv[_peak_i]), "trough_value": float(_cv[_trough]),
    "maxDD": float(_dd[_trough]), "window_days": _trough - _peak_i,
    "by_regime_in_window": _decomp,
    "overall_log_return_by_regime": _all_decomp,
    "subseries_maxDD_down_mixed_days": _subseries_maxdd(_down_mixed_mask),
    "subseries_maxDD_up_days": _subseries_maxdd(_up_mask),
}
print(f"C02 maxDD window: {c02_decomp['peak_date']} -> {c02_decomp['trough_date']} "
      f"({_decomp and c02_decomp['window_days']} days, {c02_decomp['maxDD']*100:.1f}%)", flush=True)
for _r, _v in _decomp.items():
    print(f"  in-window {_r}: {_v['days']} days, compounded {_v['compounded_pct']:.1f}%", flush=True)

# ---------------- run R1-R5 ----------------

VARIANTS = [
    ("R1", "Regime-gated C02, park SPY",
     dict(regime_gate=True, down_park="SPY", vol_scale=False, park="SPY")),
    ("R2", "Regime-gated C02, DOWN parks CASH, MIXED parks SPY",
     dict(regime_gate=True, down_park="CASH", vol_scale=False, park="REGIME")),
    ("R3", "Vol-scaled C02 (15% target, floor 25%), remainder SPY",
     dict(regime_gate=False, down_park="SPY", vol_scale=True, park="SPY")),
    ("R4", "Regime gate + vol scaling",
     dict(regime_gate=True, down_park="SPY", vol_scale=True, park="SPY")),
]

tot_days = len(cal_w)
results = {}

def evaluate(vid, label, values, dates, base, kind="full", already_window=False):
    if already_window:
        # values/dates are already the window slice (blend output): just rescale
        v = [x * (START_CAP / values[0]) for x in values]
        d = pd.DatetimeIndex(dates)
    else:
        v, d = slice_norm(values, dates)
    rec = {"id": vid, "label": label, "kind": kind}
    for pname, (a, b) in PERIODS.items():
        rec[pname] = sub_stats(v, d, a, b)
    rec["gate_periods"] = {}
    for gname, (a, b) in GATE_PERIODS.items():
        s = sub_stats(v, d, a, b)
        rec["gate_periods"][gname] = s
        rec["gate_periods"][gname + "__beats_both"] = beats_both(
            s["total"], BENCH[gname]["SPY"]["total"], BENCH[gname]["QQQ"]["total"]) if s else False
    rec["gates_beaten"] = sum(1 for g in GATE_PERIODS if rec["gate_periods"][g + "__beats_both"])
    rec["tune_subs"] = {}
    for sname, (a, b) in TUNE_SUBS.items():
        s = sub_stats(v, d, a, b)
        rec["tune_subs"][sname] = s
        rec["tune_subs"][sname + "__beats_both"] = beats_both(
            s["total"], BENCH[sname]["SPY"]["total"], BENCH[sname]["QQQ"]["total"]) if s else False
    rec["test_subs"] = {}
    for sname, (a, b) in TEST_SUBS.items():
        s = sub_stats(v, d, a, b)
        rec["test_subs"][sname] = s
        rec["test_subs"][sname + "__beats_both"] = beats_both(
            s["total"], BENCH[sname]["SPY"]["total"], BENCH[sname]["QQQ"]["total"]) if s else False
    o, tu, te = rec["overall"], rec["tune"], rec["test"]
    bs, bq = BENCH["overall"]["SPY"], BENCH["overall"]["QQQ"]
    rec["overall_gate"] = {
        "beats_both_overall": beats_both(o["total"], bs["total"], bq["total"]),
        "gates_beaten": rec["gates_beaten"],
        "consistency_ok": rec["gates_beaten"] >= 2,
        "drawdown_ok": dd_ok(o["maxDD"], bs["maxDD"]),
        "sharpe_ok": sharpe_ok(o["sharpe"], bs["sharpe"]),
    }
    rec["overall_gate"]["PASS"] = (rec["overall_gate"]["beats_both_overall"]
                                   and rec["overall_gate"]["consistency_ok"]
                                   and rec["overall_gate"]["drawdown_ok"]
                                   and rec["overall_gate"]["sharpe_ok"])
    ts, tq = BENCH["test"]["SPY"], BENCH["test"]["QQQ"]
    test_beats_subs = sum(1 for s in TEST_SUBS if rec["test_subs"][s + "__beats_both"])
    rec["test_gate"] = {
        "beats_both_test": beats_both(te["total"], ts["total"], tq["total"]),
        "test_subs_beaten": test_beats_subs,
        "consistency_ok": test_beats_subs == 2,
        "drawdown_ok": dd_ok(te["maxDD"], ts["maxDD"]),
        "sharpe_ok": sharpe_ok(te["sharpe"], ts["sharpe"]),
    }
    rec["test_gate"]["PASS"] = (rec["test_gate"]["beats_both_test"]
                                and rec["test_gate"]["consistency_ok"]
                                and rec["test_gate"]["drawdown_ok"]
                                and rec["test_gate"]["sharpe_ok"])
    tus, tuq = BENCH["tune"]["SPY"], BENCH["tune"]["QQQ"]
    rec["tune_legs"] = {
        "beats_both": beats_both(tu["total"], tus["total"], tuq["total"]),
        "drawdown_ok": dd_ok(tu["maxDD"], tus["maxDD"]),
        "sharpe_ok": sharpe_ok(tu["sharpe"], tus["sharpe"]),
    }
    rec["tune_legs_passed"] = sum(1 for x in rec["tune_legs"].values() if x)
    rec["PASS"] = bool(rec["overall_gate"]["PASS"] and rec["test_gate"]["PASS"])
    trades = base.get("trades", [])
    rec.update(summarise_trades(trades))
    rec["pct_time_invested"] = base.get("in_days", 0) / tot_days if tot_days else None
    rec["park_days"] = base.get("park_days"); rec["cash_days"] = base.get("cash_days")
    rec["avg_exposure"] = base.get("avg_exposure")
    rec["n_regime_exits"] = base.get("n_regime_exits")
    rec["n_entries_blocked_regime"] = base.get("n_entries_blocked_regime")
    rec["regime_counts"] = base.get("regime_counts")
    rec["open_position"] = base.get("open")
    rec["maxDD_dollars_523k"] = 523000 * abs(o["maxDD"])
    rec["final_523k"] = 523000 * (1 + o["total"])
    return rec, v, d

for vid, label, kw in VARIANTS:
    print(f"\n=== {vid} {label} ===", flush=True)
    r = run_rv(cost=COST, **kw)
    rf = run_rv(cost=0.0, **kw)
    rec, v, d = evaluate(vid, label, r["values"], cal, r)
    vf, _ = slice_norm(rf["values"], cal)
    rec["frictionless_total"] = sub_stats(vf, d, "2022-10-03", "2026-11-06")["total"]
    rec["friction_drag_pp"] = (rec["frictionless_total"] - rec["overall"]["total"]) * 100
    results[vid] = rec
    pd.DataFrame(r["trades"]).to_csv(f"{OUT}/trades_regimevol_{vid}.csv", index=False)
    o, tu, te = rec["overall"], rec["tune"], rec["test"]
    print(f"{vid}: overall {o['total']*100:.1f}% Sharpe {o['sharpe']:.2f} maxDD {o['maxDD']*100:.1f}% "
          f"| tune {tu['total']*100:.1f}% legs {rec['tune_legs_passed']}/3 "
          f"| test {te['total']*100:.1f}% | gates {rec['gates_beaten']}/3 "
          f"| trades {rec['trades']} | avg exposure {rec['avg_exposure']} | PASS={rec['PASS']}", flush=True)

# tune ranking of R1-R4 (legs passed, tie-break tune total) -> R5 pick
ranking = sorted((results[v] for v in ("R1", "R2", "R3", "R4")),
                 key=lambda r: (-r["tune_legs_passed"], -r["tune"]["total"]))
for pos, r in enumerate(ranking, 1):
    r["tune_rank"] = pos
best = ranking[0]
best_kw = dict([v for v in VARIANTS if v[0] == best["id"]][0][2])
print(f"\nR5 pick (tune only): {best['id']} {best['label']} "
      f"(tune rank #{best['tune_rank']}, {best['tune_legs_passed']}/3 legs, "
      f"tune total {best['tune']['total']*100:.1f}%)", flush=True)

# R5: 80% SPY / 20% sleeve, sleeve = best variant with park=None (cash when flat)
sleeve = run_rv(cost=COST, park=None, **{k: v for k, v in best_kw.items() if k != "park"})
sleeve_f = run_rv(cost=0.0, park=None, **{k: v for k, v in best_kw.items() if k != "park"})
v5, d5 = blend_curve(sleeve["values"])
vf5, _ = blend_curve(sleeve_f["values"])
rec5, _, _ = evaluate("R5", f"80% SPY / 20% {best['id']} sleeve (best on tune only)",
                      v5, d5, sleeve, kind="blend", already_window=True)
rec5["frictionless_total"] = sub_stats(vf5, d5, "2022-10-03", "2026-11-06")["total"]
rec5["friction_drag_pp"] = (rec5["frictionless_total"] - rec5["overall"]["total"]) * 100
rec5["sleeve_id"] = best["id"]
results["R5"] = rec5
pd.DataFrame(sleeve["trades"]).to_csv(f"{OUT}/trades_regimevol_R5.csv", index=False)
o, tu, te = rec5["overall"], rec5["tune"], rec5["test"]
print(f"R5: overall {o['total']*100:.1f}% Sharpe {o['sharpe']:.2f} maxDD {o['maxDD']*100:.1f}% "
      f"| tune {tu['total']*100:.1f}% | test {te['total']*100:.1f}% "
      f"| gates {rec5['gates_beaten']}/3 | trades {rec5['trades']} (sleeve) | PASS={rec5['PASS']}", flush=True)

# regime day counts (window) and regime on 2026-11-06
win_counts = {"UP": 0, "DOWN": 0, "MIXED": 0}
for i in range(start_idx, len(cal)):
    win_counts[regime_at(i)] += 1
regime_on_last = regime_at(len(cal) - 1)
print(f"\nRegime days in window (2022-10-03-2026-11-06, {sum(win_counts.values())} days): {win_counts}")
print(f"First valid SMA200: {first_sma200.date()}; regime on 2026-11-06: {regime_on_last}")
print(f"SPY 2026-11-06 close {float(spy_c.iloc[-1]):.2f} vs SMA200 {float(spy_sma200.iloc[-1]):.2f}; "
      f"QQQ {float(qqq_c.iloc[-1]):.2f} vs SMA200 {float(qqq_sma200.iloc[-1]):.2f}")

json.dump({"results": results,
           "bench": BENCH,
           "c02_baseline": c02_stats,
           "c02_drawdown_decomp": c02_decomp,
           "regime_days_window": win_counts,
           "regime_on_2026_11_06": regime_on_last,
           "first_valid_sma200": str(first_sma200.date()),
           "spy_overall": BENCH["overall"]["SPY"], "qqq_overall": BENCH["overall"]["QQQ"],
           "spy_tune": BENCH["tune"]["SPY"], "qqq_tune": BENCH["tune"]["QQQ"],
           "spy_test": BENCH["test"]["SPY"], "qqq_test": BENCH["test"]["QQQ"]},
          open(f"{OUT}/regime_vol_scaled_results.json", "w"), indent=1, default=str)
print("\nDONE — benchmarks:")
for pname in PERIODS:
    print(pname, "SPY", f"{BENCH[pname]['SPY']['total']*100:.1f}% Sharpe {BENCH[pname]['SPY']['sharpe']:.2f} maxDD {BENCH[pname]['SPY']['maxDD']*100:.1f}%",
          "| QQQ", f"{BENCH[pname]['QQQ']['total']*100:.1f}% Sharpe {BENCH[pname]['QQQ']['sharpe']:.2f} maxDD {BENCH[pname]['QQQ']['maxDD']*100:.1f}%")
