#!/usr/bin/env python3
"""
Test #32: day-trade rotation system (D1).

Pre-registered design: see day-trade-rotation-test-2026-11-09.md (written before
this run). Intraday entries/exits on 60m bars, all positions closed by end of day,
guard scoped to overnight positions only (day trades blocked ONLY on the catalyst
day itself). Paper only -- no trades, no orders.

Data: Yahoo 60m bars (the only intraday source here; 5m/15m/30m go back only
~60 days, 60m goes back ~2 years -- verified 2026-11-09). Daily bars from
data/prices/ for the 9 EMA level and prior closes. Catalyst days from
h3-paper-trading/catalyst_calendar.json (Fed/BLS) + data/earnings_dates.json.

Method: exits evaluated on 60m bar closes only (no intrabar high/low fills --
avoids the sell-at-the-high trap). Account curve built day by day from trade
P&L, never re-sliced (no evaluate() -- the #27 window-bug class does not apply).
"""
import json, os, sys, math
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
CACHE = os.path.join(DATA, "intraday60m")
os.makedirs(CACHE, exist_ok=True)

TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
UNIVERSE = [t for t in TICKERS if t not in ("SPY", "VIXY")]  # 54 tradeable

START_CAP = 10000.0
WIN_A, WIN_B = pd.Timestamp("2024-11-11"), pd.Timestamp("2026-11-06")
H1 = ("2024-11-11", "2025-10-31")
H2 = ("2025-11-03", "2026-11-06")

# ---------------- data ----------------

def load_60m(t):
    path = os.path.join(CACHE, f"{t}.csv")
    if os.path.exists(path) and os.path.getsize(path) > 2000:
        df = pd.read_csv(path, index_col=0)
        df.index = pd.to_datetime(df.index, utc=True)
    else:
        import yfinance as yf
        df = yf.download(t, interval="60m", period="max", auto_adjust=False,
                         prepost=False, progress=False, threads=False)
        if df is None or len(df) == 0:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[["Open", "High", "Low", "Close", "Volume"]]
        df.to_csv(path)
    df.index = df.index.tz_convert("America/New_York")
    return df

def load_daily(t):
    df = pd.read_csv(os.path.join(DATA, "prices", f"{t}.csv"), index_col=0, parse_dates=True)
    df.index = pd.DatetimeIndex(df.index).normalize()
    return df

print("loading 60m bars...", flush=True)
BARS = {}          # ticker -> {date: [(start 'HH:MM', open, high, low, close, vol), ...]}
FHVOL = {}         # ticker -> {date: first-hour (09:30 bar) volume}
COVERAGE = {}
for t in TICKERS:
    df = load_60m(t)
    if df is None or len(df) == 0:
        COVERAGE[t] = {"bars": 0}
        continue
    d = {}
    fh = {}
    for ts, row in df.iterrows():
        day = pd.Timestamp(ts.date())   # tz-naive ET calendar date
        hhmm = ts.strftime("%H:%M")
        d.setdefault(day, []).append((hhmm, float(row["Open"]), float(row["High"]),
                                       float(row["Low"]), float(row["Close"]), float(row["Volume"])))
        if hhmm == "09:30":
            fh[day] = float(row["Volume"])
    for day in d:
        d[day].sort(key=lambda x: x[0])
    BARS[t] = d
    FHVOL[t] = fh
    COVERAGE[t] = {"bars": int(len(df)),
                   "first": str(min(d.keys()).date()) if d else None,
                   "last": str(max(d.keys()).date()) if d else None,
                   "days": len(d)}
    print(f"  {t}: {len(df)} bars, {len(d)} days, {COVERAGE[t]['first']}..{COVERAGE[t]['last']}", flush=True)

DAILY = {t: load_daily(t) for t in TICKERS}
EMA9 = {}
PRIOR = {}   # ticker -> {date: (prior_close, prior_ema9)} for each 60m date in window
for t in TICKERS:
    dd = DAILY[t]
    ema = dd["Close"].ewm(span=9, adjust=False).mean()
    EMA9[t] = ema
    m = {}
    idx = dd.index
    for day in BARS.get(t, {}):
        if day < WIN_A or day > WIN_B:
            continue
        pos = idx.searchsorted(day) - 1
        if pos >= 0:
            pd_day = idx[pos]
            m[day] = (float(dd["Close"].loc[pd_day]), float(ema.loc[pd_day]))
    PRIOR[t] = m

# catalyst days
cal = json.load(open(os.path.join(BASE, "h3-paper-trading", "catalyst_calendar.json")))
MKT_CATALYST = set()
for k in ("cpi", "fomc", "jobs", "elections"):
    for s in cal.get(k, []):
        MKT_CATALYST.add(pd.Timestamp(s))
earn = json.load(open(os.path.join(DATA, "earnings_dates.json")))
EARN = {t: set(pd.Timestamp(x) for x in earn.get(t, {}).get("dates", [])) for t in TICKERS}

# trading calendar = union of 60m dates in window (from QQQ, the filter name)
CAL = sorted(d for d in BARS["QQQ"] if WIN_A <= d <= WIN_B)
print(f"window trading days: {len(CAL)} ({CAL[0].date()}..{CAL[-1].date()})", flush=True)

def bar_at(t, day, hhmm):
    for b in BARS.get(t, {}).get(day, []):
        if b[0] == hhmm:
            return b
    return None

def stats_from_series(dates, values, a, b):
    d = pd.DatetimeIndex(dates)
    v = np.array(values, dtype=float)
    m = (d >= pd.Timestamp(a)) & (d <= pd.Timestamp(b))
    if m.sum() < 2:
        return None
    vv = v[m]
    total = vv[-1] / vv[0] - 1.0
    rets = np.diff(vv) / vv[:-1]
    sd = rets.std(ddof=1) if len(rets) > 1 else 0.0
    sharpe = (rets.mean() / sd * math.sqrt(252)) if sd > 0 else 0.0
    peak = np.maximum.accumulate(vv)
    maxdd = float((vv / peak - 1.0).min())
    return {"total": float(total), "sharpe": float(sharpe), "maxDD": maxdd, "n_days": int(m.sum())}

# benchmarks over the identical calendar
BENCH_SERIES = {}
for t in ("SPY", "QQQ"):
    adj = DAILY[t]["Adj Close"]
    vals = [float(adj.loc[d]) if d in adj.index else np.nan for d in CAL]
    s = pd.Series(vals).ffill()
    BENCH_SERIES[t] = list(s.values)
BENCH = {}
for lbl, (a, b) in {"overall": (str(WIN_A.date()), str(WIN_B.date())), "H1": H1, "H2": H2}.items():
    BENCH[lbl] = {t: stats_from_series(CAL, BENCH_SERIES[t], a, b) for t in ("SPY", "QQQ")}
    print(f"bench {lbl}: SPY {BENCH[lbl]['SPY']['total']*100:+.1f}% Sh {BENCH[lbl]['SPY']['sharpe']:.2f} DD {BENCH[lbl]['SPY']['maxDD']*100:.1f}% | "
          f"QQQ {BENCH[lbl]['QQQ']['total']*100:+.1f}% Sh {BENCH[lbl]['QQQ']['sharpe']:.2f} DD {BENCH[lbl]['QQQ']['maxDD']*100:.1f}%", flush=True)

# ---------------- engine ----------------

ENTRY_BAR = "10:30"          # entry at the open of this bar
FIRST_BAR = "09:30"          # trigger bar (closes 10:30 ET)
LAST_EXIT_START = "14:30"    # last bar whose close can exit (closes 15:30 ET)

def run_engine(target=0.03, stop=0.015, trail=0.015, cost_bps=5.0,
               partial=0.5, size_frac=0.20, max_pos=3):
    """Returns (curve_dates, curve_values, trades, diag). Trades are dicts with
    net P&L at the given cost. Selection is cost-independent."""
    acct = START_CAP
    curve_v = []
    trades = []
    diag = {"days": 0, "catalyst_days": 0, "qqq_down_days": 0, "days_with_entry": 0,
            "earnings_blocked_triggers": 0, "trigger_names_total": 0}
    day_pnl_frac = []   # (date, pnl, acct_start) for the sensitivity rebuild
    for day in CAL:
        acct_start = acct
        diag["days"] += 1
        day_trades = []
        if day in MKT_CATALYST:
            diag["catalyst_days"] += 1
            curve_v.append(acct); day_pnl_frac.append((day, 0.0, acct_start)); continue
        qb = bar_at("QQQ", day, FIRST_BAR)
        qp = PRIOR["QQQ"].get(day)
        if qb is None or qp is None or not (qb[4] > qp[0]):
            diag["qqq_down_days"] += 1
            curve_v.append(acct); day_pnl_frac.append((day, 0.0, acct_start)); continue
        # --- trigger scan ---
        cands = []
        for t in UNIVERSE:
            bars = BARS.get(t, {}).get(day)
            if not bars:
                continue
            fb = bar_at(t, day, FIRST_BAR)
            eb = bar_at(t, day, ENTRY_BAR)
            pr = PRIOR[t].get(day)
            if fb is None or eb is None or pr is None:
                continue
            prior_close, ema9 = pr
            price = fb[4]
            if not (price > ema9 and price > prior_close):
                continue
            fh_hist = [FHVOL[t][d] for d in sorted(FHVOL[t]) if d < day][-20:]
            if len(fh_hist) < 20:
                continue
            if not (fb[5] > float(np.mean(fh_hist))):
                continue
            if day in EARN.get(t, set()):
                diag["earnings_blocked_triggers"] += 1
                continue
            cands.append((t, price / prior_close - 1.0))
        diag["trigger_names_total"] += len(cands)
        cands.sort(key=lambda x: -x[1])
        chosen = cands[:max_pos]
        if chosen:
            diag["days_with_entry"] += 1
        c = cost_bps / 10000.0
        for t, gain in chosen:
            bars = BARS[t][day]
            eb = bar_at(t, day, ENTRY_BAR)
            entry = eb[1]
            if not (entry > 0):
                continue
            notional = size_frac * acct_start
            shares = notional / entry
            exit_bars = [b for b in bars if ENTRY_BAR <= b[0] <= LAST_EXIT_START]
            legs = []
            remaining = 1.0
            partial_taken = False
            exit_time_min = None
            for b in exit_bars:
                close = b[4]
                hh, mm = int(b[0][:2]), int(b[0][3:5])
                close_min = hh * 60 + mm + 60
                if not partial_taken and close >= entry * (1 + target):
                    legs.append((close_min, close, partial, "target"))
                    remaining -= partial
                    partial_taken = True
                if remaining > 0 and partial_taken and close <= entry * (1 + trail):
                    legs.append((close_min, close, remaining, "trail"))
                    remaining = 0.0
                elif remaining > 0 and not partial_taken and close <= entry * (1 - stop):
                    legs.append((close_min, close, remaining, "stop"))
                    remaining = 0.0
                if remaining <= 0:
                    exit_time_min = close_min
                    break
            if remaining > 0 and exit_bars:
                b = exit_bars[-1]
                hh, mm = int(b[0][:2]), int(b[0][3:5])
                close_min = hh * 60 + mm + 60
                legs.append((close_min, b[4], remaining, "time"))
                exit_time_min = close_min
                remaining = 0.0
            if not legs:
                continue
            gross = sum(shares * f * (px - entry) for _, px, f, _ in legs)
            cost = notional * c + sum(shares * f * px * c for _, px, f, _ in legs)
            net = gross - cost
            entry_min = 10 * 60 + 30
            hold_h = (exit_time_min - entry_min) / 60.0 if exit_time_min else 0.0
            tr = {"date": str(day.date()), "ticker": t, "entry_time": "10:30",
                  "entry_price": round(entry, 4), "notional": round(notional, 2),
                  "legs": [{"exit_min": m, "exit_price": round(px, 4), "frac": f, "reason": r}
                           for m, px, f, r in legs],
                  "exit_time": f"{exit_time_min // 60:02d}:{exit_time_min % 60:02d}" if exit_time_min else None,
                  "hold_hours": round(hold_h, 2), "gross_pnl": round(gross, 2),
                  "cost": round(cost, 2), "net_pnl": round(net, 2),
                  "net_ret_on_notional": round(net / notional, 5),
                  "exit_reason": legs[-1][3]}
            trades.append(tr)
            day_trades.append(tr)
        day_pnl = sum(tr["net_pnl"] for tr in day_trades)
        acct = acct_start + day_pnl
        curve_v.append(acct)
        day_pnl_frac.append((day, day_pnl, acct_start))
    return CAL, curve_v, trades, diag, day_pnl_frac

def gate_check(st, lbl):
    spy, qqq = BENCH[lbl]["SPY"], BENCH[lbl]["QQQ"]
    return {"beat_spy": st["total"] > spy["total"], "beat_qqq": st["total"] > qqq["total"],
            "beat_cash": st["total"] > 0.0,
            "dd_ok": st["maxDD"] >= spy["maxDD"] - 0.05,
            "sharpe_ok": st["sharpe"] >= spy["sharpe"]}

def full_eval(curve_v, label=""):
    out = {}
    for lbl, (a, b) in {"overall": (str(WIN_A.date()), str(WIN_B.date())), "H1": H1, "H2": H2}.items():
        st = stats_from_series(CAL, curve_v, a, b)
        out[lbl] = {**st, "gate": gate_check(st, lbl)}
        out[lbl]["PASS"] = all(out[lbl]["gate"].values())
    return out

def diagnostics(trades):
    if not trades:
        return {"n_trades": 0}
    pnls = [tr["net_pnl"] for tr in trades]
    wins = [p for p in pnls if p > 0]; losses = [p for p in pnls if p <= 0]
    max_consec = 0; run = 0
    for p in pnls:
        run = run + 1 if p <= 0 else 0
        max_consec = max(max_consec, run)
    from collections import Counter
    return {"n_trades": len(trades), "win_rate": round(len(wins) / len(trades), 4),
            "avg_win": round(float(np.mean(wins)), 2) if wins else 0.0,
            "avg_loss": round(float(np.mean(losses)), 2) if losses else 0.0,
            "avg_win_ret": round(float(np.mean([tr["net_ret_on_notional"] for tr in trades if tr["net_pnl"] > 0])), 5) if wins else 0.0,
            "avg_loss_ret": round(float(np.mean([tr["net_ret_on_notional"] for tr in trades if tr["net_pnl"] <= 0])), 5) if losses else 0.0,
            "max_consecutive_losers": max_consec,
            "avg_hold_hours": round(float(np.mean([tr["hold_hours"] for tr in trades])), 2),
            "best_trade": max(trades, key=lambda x: x["net_pnl"])["ticker"] + " " + max(trades, key=lambda x: x["net_pnl"])["date"],
            "best_trade_pnl": max(pnls), "worst_trade_pnl": min(pnls),
            "exit_reasons": dict(Counter(tr["exit_reason"] for tr in trades)),
            "trades_per_ticker": dict(Counter(tr["ticker"] for tr in trades))}

# ---------------- run D1 ----------------

print("running D1 @5bps...", flush=True)
_, curve5, trades5, diag, dpf = run_engine(cost_bps=5.0)
ev5 = full_eval(curve5)
print("running D1 @10bps...", flush=True)
_, curve10, trades10, _, _ = run_engine(cost_bps=10.0)
ev10 = full_eval(curve10)
for lbl in ("overall", "H1", "H2"):
    print(f"D1@5 {lbl}: {ev5[lbl]['total']*100:+.2f}% Sh {ev5[lbl]['sharpe']:.2f} DD {ev5[lbl]['maxDD']*100:.1f}% gate {ev5[lbl]['gate']} PASS={ev5[lbl]['PASS']}", flush=True)
    print(f"D1@10 {lbl}: {ev10[lbl]['total']*100:+.2f}% Sh {ev10[lbl]['sharpe']:.2f} DD {ev10[lbl]['maxDD']*100:.1f}% PASS={ev10[lbl]['PASS']}", flush=True)
diag5 = diagnostics(trades5)
print("diag @5bps:", json.dumps(diag5), flush=True)
print("run diag:", json.dumps(diag), flush=True)

# without-top-trade sensitivity (return-contribution removal, selection/sizing as-run)
sens = None
if trades5:
    top = max(trades5, key=lambda x: x["net_pnl"])
    rets = []
    for day, pnl, astart in dpf:
        # subtract the top trade's pnl only on its own day
        adj = pnl - top["net_pnl"] if day == pd.Timestamp(top["date"]) else pnl
        rets.append(adj / astart if astart > 0 else 0.0)
    v = [START_CAP]
    for r in rets:
        v.append(v[-1] * (1 + r))
    sens_curve = v[1:]  # end-of-day values aligned to CAL
    sens = {"removed": {"ticker": top["ticker"], "date": top["date"], "net_pnl": top["net_pnl"]},
            "eval": full_eval(sens_curve)}
    for lbl in ("overall", "H2"):
        print(f"no-top {lbl}: {sens['eval'][lbl]['total']*100:+.2f}% Sh {sens['eval'][lbl]['sharpe']:.2f} DD {sens['eval'][lbl]['maxDD']*100:.1f}% PASS={sens['eval'][lbl]['PASS']}", flush=True)

# robustness ONLY if D1 passes the gate (pre-registered)
robust = None
if ev5["overall"]["PASS"] and ev5["H2"]["PASS"]:
    robust = {}
    for name, kw in {"target+2%": {"target": 0.02}, "target+4%": {"target": 0.04},
                     "stop-1.0%": {"stop": 0.010}, "stop-2.0%": {"stop": 0.020}}.items():
        _, cv, tr, _, _ = run_engine(cost_bps=5.0, **kw)
        e = full_eval(cv)
        robust[name] = {"overall": e["overall"], "H2": e["H2"], "n_trades": len(tr)}
        print(f"robust {name}: overall {e['overall']['total']*100:+.2f}% PASS={e['overall']['PASS']} | H2 {e['H2']['total']*100:+.2f}% PASS={e['H2']['PASS']} n={len(tr)}", flush=True)

results = {"test": 32, "variant": "D1", "window": [str(WIN_A.date()), str(WIN_B.date())],
           "coverage": COVERAGE, "benchmarks": BENCH, "diag_run": diag,
           "D1_5bps": {"eval": ev5, "diagnostics": diag5, "final_value": curve5[-1]},
           "D1_10bps": {"eval": ev10, "diagnostics": diagnostics(trades10), "final_value": curve10[-1]},
           "without_top_trade": sens, "robustness": robust}
json.dump(results, open(os.path.join(BASE, "day_trade_rotation_results.json"), "w"), indent=1, default=str)

rows = []
for tr in trades5:
    rows.append({"date": tr["date"], "ticker": tr["ticker"], "entry_time": tr["entry_time"],
                 "entry_price": tr["entry_price"], "notional": tr["notional"],
                 "exit_time": tr["exit_time"], "exit_reason": tr["exit_reason"],
                 "legs": "; ".join(f"{l['frac']}@{l['exit_price']}({l['reason']})" for l in tr["legs"]),
                 "hold_hours": tr["hold_hours"], "gross_pnl": tr["gross_pnl"],
                 "cost_5bps": tr["cost"], "net_pnl_5bps": tr["net_pnl"],
                 "net_ret_on_notional": tr["net_ret_on_notional"]})
pd.DataFrame(rows).to_csv(os.path.join(BASE, "trades_daytrade_D1.csv"), index=False)
print(f"saved: day_trade_rotation_results.json, trades_daytrade_D1.csv ({len(rows)} trades)", flush=True)
print("DONE", flush=True)
