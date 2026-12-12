#!/usr/bin/env python3
"""Fundamental-gated test — approved 2026-11-08. Paper only. No trades placed.
A different rule family: Balanced/Strong Buy + a fundamental gate, weekly-21
EMA exit, park SPY. Full gate (a)-(c): TTM/FY revenue growth > 0, net income
> 0, gross margin > 20%, point-in-time only (latest filing available before
the signal date; quarterly lag 45d, annual lag 90d). No valid entry before
the signal date => gate FAIL ("missing"), never a neutral placeholder.
Comparison gate: hard exclusion of verified loss-making neoclouds
(IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ).
Variants: F1 Balanced+full gate, F2 Strong+full gate, F3 Balanced+exclusion,
F4 Strong+exclusion, F5 best-of-F1-F4 on TUNE only as an 80/20 blend.
Engine, signals, costs ($10k, 7.5 bps/side), window (2022-10-03-2026-11-06)
and walk-forward (tune 2022-10-03-2024-12-31, test 2025-01-02-2026-11-06)
are the same as systematic-sweep-2026-11-07.py. Price data re-fetched via
yfinance 2022-01-03-2026-11-06 and saved under data/prices/; fundamentals
fetched 2026-11-08 and saved under data/fundamentals/<TICKER>.json.
DATA LIMITATION (stated, not hidden): yfinance returns only the most recent
5-7 quarters and its annual statements have a null earliest-year column for
many names, so the first valid gate entry for most tickers is the FY2023
filing, available Mar-Sep 2024. The full gate therefore could not be
evaluated for 2022-early-2024 signals; those triggers count as
"missing" and were not bought. F1/F2 are effectively a 2024-2026 test.
The exclusion variants (F3/F4) need no financials and are unaffected."""
import pandas as pd, numpy as np, os, json

DATA = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/prices"
FUND_DIR = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/fundamentals"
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

# ---------------- fundamental gate (point-in-time, no look-ahead) ----------------
# Source: yfinance quarterly + annual income statements, fetched 2026-11-08 and
# saved under data/fundamentals/<TICKER>.json (rows: Total Revenue, Gross
# Profit, Net Income). yfinance returns only the most recent 5-7 quarters, so
# quarterly TTM entries exist only for 2025-2026; earlier signals fall back
# to annual FY data, exactly as the task specified.
# Quarterly entry: for the k-th quarter (k>=4), TTM = sum of quarters k-3..k,
# prior TTM = sum of quarters k-4..k-1 (rolling 4-quarter windows shifted by
# one quarter). Available = quarter end + 45 days (10-Q filing lag).
# Annual entry: latest FY vs prior FY. Available = FY end + 90 days (10-K lag).
# Gate PASS requires ALL: TTM/FY revenue growth > 0, net income > 0,
# gross margin > 20%. No valid entry before the signal date => gate FAIL
# ("missing"), never a neutral placeholder. Latest valid entry available
# on/before the signal date governs (quarterly supersedes annual when newer).
NEOCLOUD_EXCLUDE = {"IREN","CRWV","NBIS","APLD","CIFR","WULF","CORZ"}
def build_gate_timeline(t):
    try:
        raw = json.load(open(f"{FUND_DIR}/{t}.json"))
    except Exception:
        return []
    entries = []  # (available_date, pass_bool, source, detail)
    q = raw.get("quarterly") or {}
    if q and q.get("Total Revenue"):
        dates = sorted(pd.Timestamp(d) for d in q["Total Revenue"].keys())
        rev = [q["Total Revenue"].get(str(d.date())) for d in dates]
        gp  = [q["Gross Profit"].get(str(d.date())) if q.get("Gross Profit") else None for d in dates]
        ni  = [q["Net Income"].get(str(d.date())) if q.get("Net Income") else None for d in dates]
        for k in range(4, len(dates)):
            vals = rev[k-3:k+1] + rev[k-4:k] + gp[k-3:k+1] + ni[k-3:k+1]
            if any(v is None for v in vals): continue
            ttm_rev = sum(rev[k-3:k+1]); prior_rev = sum(rev[k-4:k])
            ttm_gp = sum(gp[k-3:k+1]); ttm_ni = sum(ni[k-3:k+1])
            if ttm_rev <= 0 or prior_rev <= 0: continue
            growth = ttm_rev/prior_rev - 1
            gm = ttm_gp/ttm_rev
            entries.append((dates[k] + pd.Timedelta(days=45),
                            bool(growth > 0 and ttm_ni > 0 and gm > 0.20),
                            "quarterly-TTM",
                            {"rev_growth": growth, "net_income_ttm": ttm_ni, "gross_margin": gm}))
    a = raw.get("annual") or {}
    if a and a.get("Total Revenue"):
        dates = sorted(pd.Timestamp(d) for d in a["Total Revenue"].keys())
        rev = [a["Total Revenue"].get(str(d.date())) for d in dates]
        gp  = [a["Gross Profit"].get(str(d.date())) if a.get("Gross Profit") else None for d in dates]
        ni  = [a["Net Income"].get(str(d.date())) if a.get("Net Income") else None for d in dates]
        for j in range(1, len(dates)):
            if any(v is None for v in [rev[j], rev[j-1], gp[j], ni[j]]): continue
            if rev[j] <= 0 or rev[j-1] <= 0: continue
            growth = rev[j]/rev[j-1] - 1
            gm = gp[j]/rev[j]
            entries.append((dates[j] + pd.Timedelta(days=90),
                            bool(growth > 0 and ni[j] > 0 and gm > 0.20),
                            "annual-FY",
                            {"rev_growth": growth, "net_income_ttm": ni[j], "gross_margin": gm}))
    entries.sort(key=lambda e: e[0])
    return entries
GATE = {t: build_gate_timeline(t) for t in TICKERS}
def gate_status(t, dt):
    """Return (pass_bool, reason) for ticker t on date dt. reason in
    'pass' / 'fail-criteria' / 'missing'."""
    tl = GATE.get(t, [])
    cur = None
    for avail, ok, src, det in tl:
        if avail <= dt: cur = (ok, src, det)
        else: break
    if cur is None: return False, "missing"
    return cur[0], ("pass" if cur[0] else "fail-criteria")
GATE_COVERAGE = {}
for t in TICKERS:
    tl = GATE.get(t, [])
    GATE_COVERAGE[t] = {"n_entries": len(tl),
                        "first_available": str(tl[0][0].date()) if tl else None,
                        "sources": sorted(set(e[2] for e in tl)),
                        "latest_pass": (tl[-1][1] if tl else None)}
print("gate coverage: tickers with any valid fundamental entry:",
      sum(1 for t in TICKERS if GATE_COVERAGE[t]["n_entries"] > 0), "of", len(TICKERS))
print("gate coverage: no-data tickers:",
      [t for t in TICKERS if GATE_COVERAGE[t]["n_entries"] == 0])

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

def run_direct(buy_col, universe, exit_mode, park="SPY", cost=COST, gate=None):
    # gate: None (no gate), "full" (fundamental gate a-c), or "neocloud"
    # (hard exclusion of verified loss-making neoclouds).
    """Single-position direct entry at the trigger close.
    exit_mode: 'ema9' (daily close < 9 EMA) or 'weekly21' (Friday close <
    weekly 21 EMA). park='SPY': hold SPY Adj when flat. park=None: cash."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0; cash_days = 0
    n_trig = 0; n_pass = 0; n_blocked = 0; n_blocked_missing = 0; n_blocked_fail = 0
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
                    n_trig += 1
                    if gate == "full":
                        ok, reason = gate_status(t, dt)
                        if ok: n_pass += 1
                        else:
                            n_blocked += 1
                            if reason == "missing": n_blocked_missing += 1
                            else: n_blocked_fail += 1
                            continue
                    elif gate == "neocloud":
                        if t in NEOCLOUD_EXCLUDE:
                            n_blocked += 1; n_blocked_fail += 1; continue
                        n_pass += 1
                    else:
                        n_pass += 1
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
            "park_days": park_days, "cash_days": cash_days, "open": holding,
            "n_triggers": n_trig, "n_gate_pass": n_pass, "n_gate_blocked": n_blocked,
            "n_blocked_missing": n_blocked_missing, "n_blocked_fail": n_blocked_fail}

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

# ---------------- run F1-F5 ----------------
# F1-F4: direct entry at trigger close, weekly-21 exit, park SPY, single
# position, tie-break highest 20-day momentum. F5: best of F1-F4 on the TUNE
# period only, run as an 80% SPY / 20% sleeve blend (sleeve holds cash flat).
COMBOS = [
    ("F1", "Balanced Buy + full fundamental gate, weekly-21 exit, all, full, park SPY",
     "direct", dict(buy_col="balanced_buy", universe=UNIVERSE, exit_mode="weekly21", park="SPY", gate="full")),
    ("F2", "Strong Buy + full fundamental gate, weekly-21 exit, all, full, park SPY",
     "direct", dict(buy_col="strict_buy", universe=UNIVERSE, exit_mode="weekly21", park="SPY", gate="full")),
    ("F3", "Balanced Buy + neocloud-exclusion gate, weekly-21 exit, all, full, park SPY",
     "direct", dict(buy_col="balanced_buy", universe=UNIVERSE, exit_mode="weekly21", park="SPY", gate="neocloud")),
    ("F4", "Strong Buy + neocloud-exclusion gate, weekly-21 exit, all, full, park SPY",
     "direct", dict(buy_col="strict_buy", universe=UNIVERSE, exit_mode="weekly21", park="SPY", gate="neocloud")),
]

def run_combo(kind, kw, cost=COST):
    if kind == "direct":
        return run_direct(cost=cost, **kw)
    raise ValueError(kind)

def blend_curve(sleeve_values):
    vs, _ = slice_norm(sleeve_values, cal)
    sr = daily_rets(vs)
    spy_r = daily_rets(spy_v)
    port = [START_CAP]
    for k in range(1, len(spy_v)):
        port.append(port[-1]*(1 + 0.80*spy_r[k] + 0.20*sr[k]))
    return port, spy_d

def evaluate(v, d, base, cid, label, kind):
    rec = {"id": cid, "label": label, "kind": kind}
    for pname, (a, b) in PERIODS.items():
        rec[pname] = sub_stats(v, d, a, b)
    rec["gate_periods"] = {}
    for gname, (a, b) in GATE_PERIODS.items():
        st = sub_stats(v, d, a, b)
        rec["gate_periods"][gname] = st
        rec["gate_periods"][gname + "__beats_both"] = beats_both(st["total"], BENCH[gname]["SPY"]["total"], BENCH[gname]["QQQ"]["total"]) if st else False
    rec["gates_beaten"] = sum(1 for g in GATE_PERIODS if rec["gate_periods"][g + "__beats_both"])
    rec["tune_subs"] = {}
    for sname, (a, b) in TUNE_SUBS.items():
        st = sub_stats(v, d, a, b)
        rec["tune_subs"][sname] = st
        rec["tune_subs"][sname + "__beats_both"] = beats_both(st["total"], BENCH[sname]["SPY"]["total"], BENCH[sname]["QQQ"]["total"]) if st else False
    rec["test_subs"] = {}
    for sname, (a, b) in TEST_SUBS.items():
        st = sub_stats(v, d, a, b)
        rec["test_subs"][sname] = st
        rec["test_subs"][sname + "__beats_both"] = beats_both(st["total"], BENCH[sname]["SPY"]["total"], BENCH[sname]["QQQ"]["total"]) if st else False
    o, tu, te = rec["overall"], rec["tune"], rec["test"]
    bs, bq = BENCH["overall"]["SPY"], BENCH["overall"]["QQQ"]
    rec["overall_gate"] = {
        "beats_both_overall": beats_both(o["total"], bs["total"], bq["total"]),
        "gates_beaten": rec["gates_beaten"],
        "consistency_ok": rec["gates_beaten"] >= 2,
        "drawdown_ok": dd_ok(o["maxDD"], bs["maxDD"]),
        "sharpe_ok": sharpe_ok(o["sharpe"], bs["sharpe"]),
    }
    rec["overall_gate"]["PASS"] = (rec["overall_gate"]["beats_both_overall"] and rec["overall_gate"]["consistency_ok"]
                                   and rec["overall_gate"]["drawdown_ok"] and rec["overall_gate"]["sharpe_ok"])
    ts, tq = BENCH["test"]["SPY"], BENCH["test"]["QQQ"]
    test_beats_subs = sum(1 for s in TEST_SUBS if rec["test_subs"][s + "__beats_both"])
    rec["test_gate"] = {
        "beats_both_test": beats_both(te["total"], ts["total"], tq["total"]),
        "test_subs_beaten": test_beats_subs,
        "consistency_ok": test_beats_subs == 2,
        "drawdown_ok": dd_ok(te["maxDD"], ts["maxDD"]),
        "sharpe_ok": sharpe_ok(te["sharpe"], ts["sharpe"]),
    }
    rec["test_gate"]["PASS"] = (rec["test_gate"]["beats_both_test"] and rec["test_gate"]["consistency_ok"]
                                and rec["test_gate"]["drawdown_ok"] and rec["test_gate"]["sharpe_ok"])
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
    in_days = base.get("in_days", base.get("vol_days", 0))
    rec["pct_time_invested"] = in_days/tot_days if tot_days else None
    rec["park_days"] = base.get("park_days"); rec["cash_days"] = base.get("cash_days")
    rec["open_position"] = base.get("open")
    rec["frictionless_total"] = sub_stats(vf, d, "2022-10-03", "2026-11-06")["total"]
    rec["friction_drag_pp"] = (rec["frictionless_total"] - o["total"])*100
    rec["maxDD_dollars_523k"] = 523000*abs(o["maxDD"])
    rec["final_523k"] = 523000*(1+o["total"])
    rec["n_triggers"] = base.get("n_triggers"); rec["n_gate_pass"] = base.get("n_gate_pass")
    rec["n_gate_blocked"] = base.get("n_gate_blocked")
    rec["n_blocked_missing"] = base.get("n_blocked_missing"); rec["n_blocked_fail"] = base.get("n_blocked_fail")
    return rec

results = {}
tot_days = len(cal_w)
sleeve_runs = {}
for cid, label, kind, kw in COMBOS:
    print(f"\n=== {cid} {label} ===", flush=True)
    r = run_combo(kind, kw, cost=COST)
    v, d = slice_norm(r["values"], cal)
    rf = run_combo(kind, kw, cost=0.0)
    vf, _ = slice_norm(rf["values"], cal)
    rec = evaluate(v, d, r, cid, label, kind)
    results[cid] = rec
    sleeve_runs[cid] = kw
    pd.DataFrame(r["trades"]).to_csv(f"{OUT}/trades_fundgated_{cid}.csv", index=False)
    print(f"{cid}: overall {rec['overall']['total']*100:.1f}% Sharpe {rec['overall']['sharpe']:.2f} maxDD {rec['overall']['maxDD']*100:.1f}% "
          f"| tune {rec['tune']['total']*100:.1f}% legs {rec['tune_legs_passed']}/3 "
          f"| test {rec['test']['total']*100:.1f}% | gates {rec['gates_beaten']}/3 "
          f"| trades {rec['trades']} trig {rec['n_triggers']} pass {rec['n_gate_pass']} blocked {rec['n_gate_blocked']} (missing {rec['n_blocked_missing']}) | PASS={rec['PASS']}", flush=True)

# F5: best of F1-F4 on TUNE only (legs passed, tie-break tune total), as 80/20 blend
ranking = sorted(results.values(), key=lambda r: (-r["tune_legs_passed"], -r["tune"]["total"]))
for pos, r in enumerate(ranking, 1):
    r["tune_rank"] = pos
best = ranking[0]
print(f"\nF5 pick (tune only): {best['id']} {best['label']} — tune legs {best['tune_legs_passed']}/3, tune total {best['tune']['total']*100:.1f}%", flush=True)
kw5 = dict(sleeve_runs[best["id"]]); kw5["park"] = None
sleeve = run_direct(cost=COST, **kw5)
v, d = blend_curve(sleeve["values"])
sleeve_f = run_direct(cost=0.0, **kw5)
vf, _ = blend_curve(sleeve_f["values"])
rec5 = evaluate(v, d, sleeve, "F5", f"80% SPY / 20% {best['id']} sleeve ({best['label']})", "blend")
rec5["tune_rank"] = None
results["F5"] = rec5
pd.DataFrame(sleeve["trades"]).to_csv(f"{OUT}/trades_fundgated_F5.csv", index=False)
print(f"F5: overall {rec5['overall']['total']*100:.1f}% Sharpe {rec5['overall']['sharpe']:.2f} maxDD {rec5['overall']['maxDD']*100:.1f}% "
      f"| tune {rec5['tune']['total']*100:.1f}% | test {rec5['test']['total']*100:.1f}% | gates {rec5['gates_beaten']}/3 "
      f"| trades {rec5['trades']} | PASS={rec5['PASS']}", flush=True)

json.dump({"results": results, "bench": BENCH, "gate_coverage": GATE_COVERAGE,
           "spy_overall": BENCH["overall"]["SPY"], "qqq_overall": BENCH["overall"]["QQQ"],
           "spy_tune": BENCH["tune"]["SPY"], "qqq_tune": BENCH["tune"]["QQQ"],
           "spy_test": BENCH["test"]["SPY"], "qqq_test": BENCH["test"]["QQQ"]},
          open(f"{OUT}/fundamental_gated_results.json", "w"), indent=1, default=str)
print("\nDONE — benchmarks:")
for pname in PERIODS:
    print(pname, "SPY", f"{BENCH[pname]['SPY']['total']*100:.1f}% Sharpe {BENCH[pname]['SPY']['sharpe']:.2f} maxDD {BENCH[pname]['SPY']['maxDD']*100:.1f}%",
          "| QQQ", f"{BENCH[pname]['QQQ']['total']*100:.1f}% Sharpe {BENCH[pname]['QQQ']['sharpe']:.2f} maxDD {BENCH[pname]['QQQ']['maxDD']*100:.1f}%")
