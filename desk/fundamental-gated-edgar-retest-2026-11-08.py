#!/usr/bin/env python3
"""Fundamental-gated EDGAR re-test — approved 2026-11-08. Paper only.
Re-tests the full fundamental gate with complete SEC EDGAR filing history
(company facts API, filed dates as availability) instead of yfinance
fundamentals, which could only supply 5-7 quarters and left the gate
unevaluable before ~Mar 2024 (F1: 514 triggers, 470 blocked on missing
data, only 12 on criteria).

Gate (same, fixed in advance): PASS requires ALL of (a) TTM revenue growth
> 0% vs prior TTM, (b) TTM net income > 0, (c) TTM gross margin > 20%.
Point-in-time ONLY: a filing counts from its actual `filed` date, never
its period end. No filing before the signal date => FAIL ("missing"),
never a neutral placeholder, never current fundamentals judging old trades.

Variants: G1 Balanced+EDGAR gate, G2 Strong+EDGAR gate, G3 best of G1/G2
on TUNE only as an 80% SPY / 20% sleeve blend. All weekly-21 EMA exit,
park SPY, tie-break highest 20-day momentum, $10k, 7.5 bps/side,
window 2022-10-03-2026-11-06, walk-forward tune 2022-2024 / test 2025-2026.
Engine/signals identical to fundamental-gated-test-2026-11-08.py (same
price data under data/prices/). EDGAR facts cached under data/edgar/."""
import pandas as pd, numpy as np, os, json

DATA = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/prices"
EDGAR_DIR = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/edgar"
OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST = 0.00075
START_CAP = 10000.0
GUARD_START = pd.Timestamp("2026-10-27"); GUARD_END = pd.Timestamp("2026-11-06")
TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
UNIVERSE = [t for t in TICKERS if t not in ("SPY", "VIXY")]
NEOCLOUD_EXCLUDE = {"IREN","CRWV","NBIS","APLD","CIFR","WULF","CORZ"}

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
      "| tickers:", len(prices), "| tradeable universe:", len(UNIVERSE))

qqq_close = prices["QQQ"].reindex(cal)
qqq_sma200 = qqq_close.rolling(200).mean()
qqq_ret3y = qqq_close/qqq_close.shift(756)-1

def weekly_ema(t, n):
    c = prices[t].reindex(cal)
    wk = c.resample("W-FRI").last()
    return ema(wk, n).reindex(cal, method="ffill")

WK_E21 = {t: weekly_ema(t, 21) for t in TICKERS}
week_end = set()
for i, dt in enumerate(cal):
    if i == len(cal)-1 or cal[i+1].isocalendar().week != dt.isocalendar().week or cal[i+1].year != dt.year:
        week_end.add(i)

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

# ---------------- EDGAR fundamental gate ----------------
# Gate timelines are built by build_edgar_gate.py from SEC EDGAR company
# facts (data.sec.gov/api/xbrl/companyfacts), cached raw under
# data/edgar/<TICKER>.json and built into data/edgar_gate/<TICKER>.json.
# Parsing rules are documented in build_edgar_gate.py: quarterly values
# are 3-month durations identified by `start` (10-Qs also report YTD
# values under the same tag); Q4 = FY minus the three 10-Q quarters;
# availability is the actual `filed` date (earliest periodic filing,
# 8-Ks ignored); GrossProfit is tagged where present, else derived as
# Revenue - Cost (validated against tagged GP; excluded for UNH/CIFR/SLB
# where the derivation demonstrably does not match the filer's own gross
# profit). No filing before the signal date => FAIL ("missing").
EDGAR_GATE_DIR = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/edgar_gate"
GATE = {}; GATE_COVERAGE = json.load(open(f"{EDGAR_GATE_DIR}/_coverage.json"))
for t in TICKERS:
    try:
        raw_entries = json.load(open(f"{EDGAR_GATE_DIR}/{t}.json"))
        GATE[t] = [(pd.Timestamp(e[0]), bool(e[1]), e[2], e[3]) for e in raw_entries]
    except Exception:
        GATE[t] = []
print("gate coverage: tickers with any valid EDGAR gate entry:",
      sum(1 for t in TICKERS if GATE_COVERAGE[t]["n_entries"] > 0), "of", len(TICKERS))
print("gate coverage: no-data tickers:",
      [t for t in TICKERS if GATE_COVERAGE[t]["n_entries"] == 0])
print("gate coverage: IFRS fallback tickers:",
      [t for t in TICKERS if GATE_COVERAGE[t].get("taxonomy") == "ifrs-full"])
print("gate coverage: stale tickers (last entry before 2024-11-06):",
      [t for t in TICKERS if GATE_COVERAGE[t].get("stale")])

def gate_status(t, dt):
    tl = GATE.get(t, [])
    cur = None
    for avail, ok, src, det in tl:
        if avail <= dt: cur = (ok, src, det)
        else: break
    if cur is None: return False, "missing"
    return cur[0], ("pass" if cur[0] else "fail-criteria")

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

def run_direct(buy_col, universe, exit_mode, park="SPY", cost=COST, gate=None):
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

COMBOS = [
    ("G1", "Balanced Buy + full EDGAR fundamental gate, weekly-21 exit, all, park SPY",
     dict(buy_col="balanced_buy", universe=UNIVERSE, exit_mode="weekly21", park="SPY", gate="full")),
    ("G2", "Strong Buy + full EDGAR fundamental gate, weekly-21 exit, all, park SPY",
     dict(buy_col="strict_buy", universe=UNIVERSE, exit_mode="weekly21", park="SPY", gate="full")),
]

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
for cid, label, kw in COMBOS:
    print(f"\n=== {cid} {label} ===", flush=True)
    r = run_direct(cost=COST, **kw)
    v, d = slice_norm(r["values"], cal)
    rf = run_direct(cost=0.0, **kw)
    vf, _ = slice_norm(rf["values"], cal)
    rec = evaluate(v, d, r, cid, label, "direct")
    results[cid] = rec
    sleeve_runs[cid] = kw
    pd.DataFrame(r["trades"]).to_csv(f"{OUT}/trades_fundgated_edgar_{cid}.csv", index=False)
    print(f"{cid}: overall {rec['overall']['total']*100:.1f}% Sharpe {rec['overall']['sharpe']:.2f} maxDD {rec['overall']['maxDD']*100:.1f}% "
          f"| tune {rec['tune']['total']*100:.1f}% legs {rec['tune_legs_passed']}/3 "
          f"| test {rec['test']['total']*100:.1f}% | gates {rec['gates_beaten']}/3 "
          f"| trades {rec['trades']} trig {rec['n_triggers']} pass {rec['n_gate_pass']} blocked {rec['n_gate_blocked']} (missing {rec['n_blocked_missing']} fail {rec['n_blocked_fail']}) | PASS={rec['PASS']}", flush=True)

ranking = sorted(results.values(), key=lambda r: (-r["tune_legs_passed"], -r["tune"]["total"]))
for pos, r in enumerate(ranking, 1):
    r["tune_rank"] = pos
best = ranking[0]
print(f"\nG3 pick (tune only): {best['id']} {best['label']} — tune legs {best['tune_legs_passed']}/3, tune total {best['tune']['total']*100:.1f}%", flush=True)
kw3 = dict(sleeve_runs[best["id"]]); kw3["park"] = None
sleeve = run_direct(cost=COST, **kw3)
v, d = blend_curve(sleeve["values"])
sleeve_f = run_direct(cost=0.0, **kw3)
vf, _ = blend_curve(sleeve_f["values"])
rec3 = evaluate(v, d, sleeve, "G3", f"80% SPY / 20% {best['id']} sleeve ({best['label']})", "blend")
rec3["tune_rank"] = None
results["G3"] = rec3
pd.DataFrame(sleeve["trades"]).to_csv(f"{OUT}/trades_fundgated_edgar_G3.csv", index=False)
print(f"G3: overall {rec3['overall']['total']*100:.1f}% Sharpe {rec3['overall']['sharpe']:.2f} maxDD {rec3['overall']['maxDD']*100:.1f}% "
      f"| tune {rec3['tune']['total']*100:.1f}% | test {rec3['test']['total']*100:.1f}% | gates {rec3['gates_beaten']}/3 "
      f"| trades {rec3['trades']} | PASS={rec3['PASS']}", flush=True)

json.dump({"results": results, "bench": BENCH, "gate_coverage": GATE_COVERAGE,
           "spy_overall": BENCH["overall"]["SPY"], "qqq_overall": BENCH["overall"]["QQQ"],
           "spy_tune": BENCH["tune"]["SPY"], "qqq_tune": BENCH["tune"]["QQQ"],
           "spy_test": BENCH["test"]["SPY"], "qqq_test": BENCH["test"]["QQQ"]},
          open(f"{OUT}/fundamental_gated_edgar_results.json", "w"), indent=1, default=str)
print("\nDONE — benchmarks:")
for pname in PERIODS:
    print(pname, "SPY", f"{BENCH[pname]['SPY']['total']*100:.1f}% Sharpe {BENCH[pname]['SPY']['sharpe']:.2f} maxDD {BENCH[pname]['SPY']['maxDD']*100:.1f}%",
          "| QQQ", f"{BENCH[pname]['QQQ']['total']*100:.1f}% Sharpe {BENCH[pname]['QQQ']['sharpe']:.2f} maxDD {BENCH[pname]['QQQ']['maxDD']*100:.1f}%")
