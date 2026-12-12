"""Test #33 — Hybrid regime-switch system (Ani's design, 2026-11-09).

"on worse days stay in index and in expected good days be volatile stocks."

Pre-registration lives in hybrid-regime-test-2026-11-09.md (written before
this run). Summary of the frozen design:

  RISK-ON for day t (decided at the open, point-in-time only) iff ALL of:
    1. QQQ adjusted open gap_t >= 0.00%
    2. VIX_{t-1} < 25.0 AND VIX 1-day change at t-1 <= +10%
    3. QQQ AdjClose_{t-1} > EMA21_{t-1}
  else RISK-OFF.

  Volatile leg: FIXED basket [IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR],
  equal weight across members valid on both t-1 and t; <3 valid -> basket
  return = index return that day.
  Index leg: QQQ.
  Accounting: overnight (close->open) earned by the leg held into the day;
  intraday (open->close) earned by the leg chosen at the open. Equity = 1.0
  at the 2022-10-03 close, starting in the index leg.
  PRICE ONLY — no trading costs (Ani's standing direction, 2026-11-09).
  Corrected evaluation: equity built from the strategy's own daily returns
  inside the exact window; no re-slicing (test #27 window bug cannot occur).

Outputs: hybrid_regime_results.json, hybrid_regime_daily.csv, and the OHLC
cache under data/hybrid_ohlc/ for reproducibility.
"""
import json
import os

import numpy as np
import pandas as pd
import yfinance as yf

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = BASE
CACHE = os.path.join(BASE, "data", "hybrid_ohlc")
os.makedirs(CACHE, exist_ok=True)

WIN_START, WIN_END = "2022-10-03", "2026-11-06"
FETCH_START = "2021-06-01"          # warm-up for EMA21 / SMA200
FETCH_END = "2026-11-10"
BASKET = ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"]
INDEX = "QQQ"

GATE_PERIODS = {
    "G1": ("2022-10-03", "2023-12-29"),
    "G2": ("2024-01-02", "2025-10-24"),
    "G3": ("2025-10-27", "2026-11-06"),
}
TUNE = ("2022-10-03", "2024-12-31")
TEST = ("2025-01-02", "2026-11-06")


# ---------------------------------------------------------------- data ----
def fetch(sym):
    path = os.path.join(CACHE, f"{sym}.csv")
    if os.path.exists(path):
        df = pd.read_csv(path, index_col=0, parse_dates=True)
    else:
        df = yf.Ticker(sym).history(start=FETCH_START, end=FETCH_END,
                                    auto_adjust=False)
        df.index = pd.to_datetime(df.index).tz_localize(None)
        df.to_csv(path)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    df["AdjOpen"] = df["Open"] * df["Adj Close"] / df["Close"]
    return df


qqq = fetch("QQQ")
spy = fetch("SPY")
basket = {s: fetch(s) for s in BASKET}

cal = qqq.loc[WIN_START:WIN_END].index          # US sessions in the window
T = len(cal)
print(f"window sessions: {T} ({cal[0].date()} .. {cal[-1].date()})", flush=True)

vix_raw = pd.read_csv(os.path.join(BASE, "data", "vix_close.csv"),
                      index_col=0, parse_dates=True)
vix_raw.index = pd.to_datetime(vix_raw.index).tz_localize(None)
vix_full = vix_raw["VIX_close"]

# QQQ signal series on the FULL fetched history (warm indicators), then
# aligned so that for window day t we read values at t-1 / t-2.
q_adj = qqq["Adj Close"]
q_ema21 = q_adj.ewm(span=21, adjust=False, min_periods=21).mean()
q_sma200 = q_adj.rolling(200).mean()


def stats_from_returns(dates, rets):
    """Total return / Sharpe / maxDD from a daily simple-return series."""
    rets = np.asarray(rets, dtype=float)
    eq = np.cumprod(1.0 + rets)
    total = float(eq[-1] - 1.0) if len(eq) else 0.0
    sharpe = float(np.mean(rets) / np.std(rets, ddof=1) * np.sqrt(252)) \
        if len(rets) > 2 and np.std(rets, ddof=1) > 0 else 0.0
    curve = np.concatenate([[1.0], eq])
    dd = curve / np.maximum.accumulate(curve) - 1.0
    return {"total": total, "sharpe": sharpe, "maxDD": float(dd.min()),
            "n": int(len(rets))}


def bench_series(sym_df):
    """Close-to-close daily returns of an ETF over the window (Adj Close)."""
    a = sym_df["Adj Close"]
    r = a.loc[cal].pct_change()
    # first window day return is vs the close before the window (2022-09-30);
    # benchmarks in the register are measured close 2022-10-03 -> close
    # 2026-11-06, so drop the first day to match exactly.
    return r.iloc[1:]


BENCH = {}
for name, df in [("SPY", spy), ("QQQ", qqq)]:
    r = bench_series(df)
    b = {"overall": stats_from_returns(r.index, r.values)}
    for g, (a, bnd) in GATE_PERIODS.items():
        rr = r.loc[a:bnd]
        b[g] = stats_from_returns(rr.index, rr.values)
    for nm, (a, bnd) in [("tune", TUNE), ("test", TEST)]:
        rr = r.loc[a:bnd]
        b[nm] = stats_from_returns(rr.index, rr.values)
    BENCH[name] = b
print(f"BENCH SPY overall {BENCH['SPY']['overall']['total']*100:+.1f}% "
      f"Sh {BENCH['SPY']['overall']['sharpe']:.2f} "
      f"DD {BENCH['SPY']['overall']['maxDD']*100:.1f}% | "
      f"QQQ overall {BENCH['QQQ']['overall']['total']*100:+.1f}% "
      f"Sh {BENCH['QQQ']['overall']['sharpe']:.2f} "
      f"DD {BENCH['QQQ']['overall']['maxDD']*100:.1f}%", flush=True)


# ------------------------------------------------------- leg returns ------
def leg_day_returns(df):
    """(overnight, intraday) simple returns indexed by date, Adj prices."""
    ao, ac = df["AdjOpen"], df["Adj Close"]
    over = ao / ac.shift(1) - 1.0
    intra = ac / ao - 1.0
    return over, intra


q_over, q_intra = leg_day_returns(qqq)

b_over_parts, b_intra_parts, b_c2c_parts = [], [], []
for s, df in basket.items():
    o, i = leg_day_returns(df)
    b_over_parts.append(o.rename(s))
    b_intra_parts.append(i.rename(s))
    b_c2c_parts.append(df["Adj Close"].pct_change().rename(s))
B_OVER = pd.concat(b_over_parts, axis=1)
B_INTRA = pd.concat(b_intra_parts, axis=1)
B_C2C = pd.concat(b_c2c_parts, axis=1)
n_valid = B_OVER.notna().sum(axis=1)
b_over = B_OVER.mean(axis=1)
b_intra = B_INTRA.mean(axis=1)
b_c2c = B_C2C.mean(axis=1)
low_members = n_valid < 3
b_over = b_over.where(~low_members, q_over)
b_intra = b_intra.where(~low_members, q_intra)
b_c2c = b_c2c.where(~low_members, qqq["Adj Close"].pct_change())
print(f"basket members valid: min {int(n_valid.loc[cal].min())}, "
      f"days with <3 valid in window: {int(low_members.loc[cal].sum())}",
      flush=True)

q_c2c = qqq["Adj Close"].pct_change()


# ------------------------------------------------------------- signals ----
def build_signal(gap_min=0.0, vix_max=25.0, dvix_max=0.10, trend="ema21"):
    """RISK-ON boolean per window date (the date being allocated)."""
    sig = {}
    qdates = qqq.index
    pos = {d: i for i, d in enumerate(qdates)}
    for d in cal:
        i = pos[d]
        if i < 2:
            sig[d] = False
            continue
        d1, d2 = qdates[i - 1], qdates[i - 2]
        gap = qqq["AdjOpen"].loc[d] / q_adj.loc[d1] - 1.0
        v1 = vix_full.reindex([d1]).ffill().iloc[0] if d1 in vix_full.index \
            else vix_full.loc[:d1].iloc[-1]
        v2 = vix_full.loc[:d2].iloc[-1]
        dvix = v1 / v2 - 1.0
        if trend == "ema21":
            trend_ok = q_adj.loc[d1] > q_ema21.loc[d1]
        elif trend == "sma200":
            trend_ok = q_adj.loc[d1] > q_sma200.loc[d1]
        else:  # both
            trend_ok = (q_adj.loc[d1] > q_ema21.loc[d1]) and \
                       (q_adj.loc[d1] > q_sma200.loc[d1])
        sig[d] = bool(gap >= gap_min and v1 < vix_max and dvix <= dvix_max
                      and trend_ok)
    return pd.Series(sig).reindex(cal)


# -------------------------------------------------------------- engine ----
def run_strategy(signal):
    """Returns (daily_df, summary). signal: bool Series on cal (True=vol)."""
    rows = []
    prev_leg = "INDEX"                       # start in index at 10-03 close
    equity = 1.0
    for d in cal[1:]:                        # first return day: 2022-10-04
        leg = "VOL" if signal.loc[d] else "INDEX"
        if prev_leg == "VOL":
            over = b_over.loc[d]
        else:
            over = q_over.loc[d]
        intra = b_intra.loc[d] if leg == "VOL" else q_intra.loc[d]
        r = (1.0 + over) * (1.0 + intra) - 1.0
        equity *= (1.0 + r)
        rows.append({"date": d, "leg": leg, "prev_leg": prev_leg,
                     "switch": leg != prev_leg, "overnight": over,
                     "intraday": intra, "ret": r, "equity": equity,
                     "basket_c2c": b_c2c.loc[d], "qqq_c2c": q_c2c.loc[d],
                     "n_members": int(n_valid.loc[d])})
        prev_leg = leg
    return pd.DataFrame(rows).set_index("date")


def gate_check(daily):
    r = daily["ret"]
    out = {"overall": stats_from_returns(daily.index, r.values)}
    for g, (a, b) in GATE_PERIODS.items():
        rr = r.loc[a:b]
        out[g] = stats_from_returns(rr.index, rr.values)
    for nm, (a, b) in [("tune", TUNE), ("test", TEST)]:
        rr = r.loc[a:b]
        out[nm] = stats_from_returns(rr.index, rr.values)
    beats_overall = out["overall"]["total"] > BENCH["SPY"]["overall"]["total"] \
        and out["overall"]["total"] > BENCH["QQQ"]["overall"]["total"]
    subs = sum(1 for g in GATE_PERIODS
               if out[g]["total"] > BENCH["SPY"][g]["total"]
               and out[g]["total"] > BENCH["QQQ"][g]["total"])
    dd_ok = out["overall"]["maxDD"] >= BENCH["SPY"]["overall"]["maxDD"] - 0.05
    sh_ok = out["overall"]["sharpe"] >= BENCH["SPY"]["overall"]["sharpe"]
    out["gate"] = {"beats_both_overall": bool(beats_overall),
                   "subperiods_beaten": int(subs),
                   "consistency_ok": bool(subs >= 2),
                   "drawdown_ok": bool(dd_ok), "sharpe_ok": bool(sh_ok),
                   "PASS": bool(beats_overall and subs >= 2 and dd_ok and sh_ok)}
    return out


# --------------------------------------------------------- primary run ----
signal = build_signal()
daily = run_strategy(signal)
res_primary = gate_check(daily)

# NOTE (amendment, 2026-11-09 14:13 ET): `daily` / `res_primary` above are
# the PLAIN hybrid — re-designated the ABLATION by Ani's amendment. The
# PRIMARY variant is the profit-lock hybrid below. Both were pre-registered
# before the amended primary was run (see report).


def diagnostics_for(dd, gate_fn):
    sw = dd["switch"]
    sw_pos = [dd.index.get_loc(d) for d in dd.index[sw]]
    whips = 0
    for j, p in enumerate(sw_pos):
        for p2 in sw_pos[j + 1:]:
            if p2 - p <= 2:
                whips += 1
                break
    stints = []
    cur, cnt = dd["leg"].iloc[0], 1
    for x in dd["leg"].iloc[1:]:
        if x == cur:
            cnt += 1
        else:
            stints.append(cnt)
            cur, cnt = x, 1
    stints.append(cnt)
    riskon = dd[dd["leg"] == "VOL"]
    lr = np.log1p(dd["ret"])
    monthly = lr.groupby(dd.index.to_period("M")).sum()
    bm = monthly.idxmax()
    sens = gate_fn(dd[dd.index.to_period("M") != bm])
    return {
        "days_total": int(len(dd)),
        "days_vol": int((dd["leg"] == "VOL").sum()),
        "days_index": int((dd["leg"] == "INDEX").sum()),
        "switches": int(sw.sum()),
        "implied_oneway_turnover_x": float(2 * sw.sum()),
        "whipsaws_flipback_within_2d": int(whips),
        "avg_stint_days": float(np.mean(stints)),
        "median_stint_days": float(np.median(stints)),
        "riskon_hit_rate_basket_beats_qqq_c2c":
            float((riskon["basket_c2c"] > riskon["qqq_c2c"]).mean()),
        "riskon_mean_excess_c2c":
            float((riskon["basket_c2c"] - riskon["qqq_c2c"]).mean()),
        "log_return_contribution":
            {"VOL": float(lr[dd["leg"] == "VOL"].sum()),
             "INDEX": float(lr[dd["leg"] == "INDEX"].sum())},
        "best_month_removed": {"month": str(bm),
                               "month_log_contrib": float(monthly.max()),
                               "overall_after": sens["overall"],
                               "gate_after": sens["gate"]},
    }


diag_ablation = diagnostics_for(daily, gate_check)

# context: always-basket (same accounting, always VOL)
ctx_basket = gate_check(run_strategy(pd.Series(True, index=cal)))

# ============================================================ AMENDMENT ===
# PRIMARY: hybrid + profit-lock on the volatile leg (threshold +10%,
# fixed by the amendment). Per-name slot series aligned to the calendar.
B_OVER_DF = B_OVER.reindex(cal)
B_INTRA_DF = B_INTRA.reindex(cal)
B_C2C_DF = B_C2C.reindex(cal)
Q_OVER_S = q_over.reindex(cal)
Q_INTRA_S = q_intra.reindex(cal)
LOCK_THRESH = 0.10
CAL_LIST = list(cal)
CAL_POS = {d: i for i, d in enumerate(CAL_LIST)}


def run_strategy_lock(signal, lock_thresh=LOCK_THRESH):
    """Hybrid with profit-lock. A basket name that closes up >= lock_thresh
    on a VOL day exits at that close; its slot earns QQQ returns until it
    re-enters at a risk-on open at least 2 trading days later (>= 1 full
    day out). Lock state persists across regime flips."""
    locked = set()
    locked_until = {}
    rows, events = [], []
    prev_leg, equity = "INDEX", 1.0
    for d in CAL_LIST[1:]:
        j = CAL_POS[d]
        leg = "VOL" if signal.loc[d] else "INDEX"
        # overnight: earned by slots as held INTO the day (pre-re-entry)
        if prev_leg == "VOL":
            parts = [Q_OVER_S.loc[d] if nm in locked else B_OVER_DF.loc[d, nm]
                     for nm in BASKET if pd.notna(B_OVER_DF.loc[d, nm])]
            over = float(np.mean(parts)) if parts else Q_OVER_S.loc[d]
        else:
            over = Q_OVER_S.loc[d]
        # re-entry at the open (risk-on day + >= 1 full day out)
        if leg == "VOL":
            for nm in list(locked):
                if j >= locked_until[nm]:
                    locked.discard(nm)
        # intraday
        if leg == "VOL":
            parts = [Q_INTRA_S.loc[d] if nm in locked
                     else B_INTRA_DF.loc[d, nm]
                     for nm in BASKET if pd.notna(B_INTRA_DF.loc[d, nm])]
            intra = float(np.mean(parts)) if parts else Q_INTRA_S.loc[d]
        else:
            intra = Q_INTRA_S.loc[d]
        r = (1.0 + over) * (1.0 + intra) - 1.0
        equity *= (1.0 + r)
        # locks at the close (VOL days, active names only)
        new_locks = 0
        if leg == "VOL":
            for nm in BASKET:
                if nm in locked:
                    continue
                c = B_C2C_DF.loc[d, nm]
                if pd.notna(c) and c >= lock_thresh:
                    locked.add(nm)
                    locked_until[nm] = j + 2
                    new_locks += 1
                    events.append({"date": str(d.date()), "name": nm,
                                   "ret": float(c)})
        rows.append({"date": d, "leg": leg, "prev_leg": prev_leg,
                     "switch": leg != prev_leg, "overnight": over,
                     "intraday": intra, "ret": r, "equity": equity,
                     "basket_c2c": b_c2c.loc[d], "qqq_c2c": q_c2c.loc[d],
                     "n_members": int(n_valid.loc[d]),
                     "n_locked": len(locked), "locks_today": new_locks})
        prev_leg = leg
    return pd.DataFrame(rows).set_index("date"), events


daily_pl, lock_events = run_strategy_lock(signal)
res_pl = gate_check(daily_pl)
diag_pl = diagnostics_for(daily_pl, gate_check)

# lock diagnostics: what did locked names do on their first day out?
first_out = []
for ev in lock_events:
    j = CAL_POS[pd.Timestamp(ev["date"])]
    if j + 1 < len(CAL_LIST):
        nxt = B_C2C_DF.loc[CAL_LIST[j + 1], ev["name"]]
        if pd.notna(nxt):
            first_out.append(float(nxt))
lock_diag = {
    "lock_events": int(len(lock_events)),
    "lock_events_by_name": pd.Series([e["name"] for e in lock_events])
        .value_counts().to_dict() if lock_events else {},
    "name_days_locked_out": int(daily_pl["n_locked"].sum()),
    "first_day_out_mean_ret": float(np.mean(first_out)) if first_out else None,
    "first_day_out_median_ret":
        float(np.median(first_out)) if first_out else None,
    "first_day_out_share_negative":
        float(np.mean([x < 0 for x in first_out])) if first_out else None,
    "n_first_day_out": len(first_out),
}
print(f"PRIMARY HYB+PL: overall {res_pl['overall']['total']*100:+.1f}% "
      f"Sh {res_pl['overall']['sharpe']:.2f} "
      f"DD {res_pl['overall']['maxDD']*100:.1f}% "
      f"gate PASS={res_pl['gate']['PASS']} "
      f"(subs {res_pl['gate']['subperiods_beaten']}/3) | "
      f"locks {lock_diag['lock_events']}, "
      f"first-day-out mean "
      f"{(lock_diag['first_day_out_mean_ret'] or 0)*100:+.2f}%", flush=True)
print(f"ABLATION plain HYB: overall {res_primary['overall']['total']*100:+.1f}% "
      f"Sh {res_primary['overall']['sharpe']:.2f} "
      f"DD {res_primary['overall']['maxDD']*100:.1f}% "
      f"gate PASS={res_primary['gate']['PASS']}", flush=True)

# robustness of the PRIMARY (profit-lock), 8 nearby regime variants
ROB = {
    "R-a gap>=-0.25%": dict(gap_min=-0.0025),
    "R-b gap>=+0.25%": dict(gap_min=0.0025),
    "R-c VIX<20": dict(vix_max=20.0),
    "R-d VIX<30": dict(vix_max=30.0),
    "R-e dVIX<=+5%": dict(dvix_max=0.05),
    "R-f dVIX<=+20%": dict(dvix_max=0.20),
    "R-g trend SMA200": dict(trend="sma200"),
    "R-h trend EMA21&SMA200": dict(trend="both"),
}
rob = {}
for name, kw in ROB.items():
    dd, _ = run_strategy_lock(build_signal(**kw))
    rr = gate_check(dd)
    rob[name] = {"overall": rr["overall"], "gate": rr["gate"],
                 "switches": int(dd["switch"].sum()),
                 "days_vol": int((dd["leg"] == "VOL").sum()),
                 "locks": int(dd["locks_today"].sum())}
    print(f"{name} (+lock): {rr['overall']['total']*100:+.1f}% "
          f"Sh {rr['overall']['sharpe']:.2f} DD {rr['overall']['maxDD']*100:.1f}% "
          f"PASS={rr['gate']['PASS']}", flush=True)
rob_pass = sum(1 for v in rob.values() if v["gate"]["PASS"])

# robustness of the ABLATION (plain), kept for attribution completeness
rob_plain = {}
for name, kw in ROB.items():
    dd = run_strategy(build_signal(**kw))
    rr = gate_check(dd)
    rob_plain[name] = {"overall": rr["overall"], "gate": rr["gate"],
                       "switches": int(dd["switch"].sum()),
                       "days_vol": int((dd["leg"] == "VOL").sum())}
rob_plain_pass = sum(1 for v in rob_plain.values() if v["gate"]["PASS"])

# ==================================================== INTRADAY (60m) =====
# Secondary form: same regime signal + profit-lock, exits executed at 60m
# bar closes inside the day. Window 2024-11-11..2026-11-06 (test #32 cache).
IWIN = ("2024-11-11", "2026-11-06")


def load60(sym):
    df = pd.read_csv(os.path.join(BASE, "data", "intraday60m", f"{sym}.csv"),
                     index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index, utc=True) \
        .tz_convert("America/New_York")
    dates = df.index.normalize().tz_localize(None)
    ratio = {}
    src = qqq if sym == "QQQ" else basket.get(sym)
    if src is not None:
        ratio = (src["Adj Close"] / src["Close"]).to_dict()
    day_ratio = pd.Series(dates).map(
        lambda x: ratio.get(pd.Timestamp(x), 1.0)).values
    df["AdjClose"] = df["Close"].values * day_ratio
    df["AdjOpen"] = df["Open"].values * day_ratio
    df["day"] = dates
    return df


bars = {s: load60(s) for s in BASKET + ["QQQ"]}
q60 = bars["QQQ"]
cal60 = sorted(set(q60["day"]))
cal60 = [d for d in cal60 if IWIN[0] <= str(d.date()) <= IWIN[1]]
cal60 = [pd.Timestamp(d) for d in cal60]
pos60 = {d: i for i, d in enumerate(cal60)}
q60_by_day = {d: g for d, g in q60.groupby("day")}
name60_by_day = {s: {d: g for d, g in bars[s].groupby("day")} for s in BASKET}

# benchmarks over the intraday window, same daily code path
BENCH_I = {}
for nm, df in [("SPY", spy), ("QQQ", qqq)]:
    a = df["Adj Close"].loc[IWIN[0]:IWIN[1]]
    r = a.pct_change().iloc[1:]
    BENCH_I[nm] = stats_from_returns(r.index, r.values)
print(f"60m window benchmarks: SPY {BENCH_I['SPY']['total']*100:+.1f}% "
      f"Sh {BENCH_I['SPY']['sharpe']:.2f} DD {BENCH_I['SPY']['maxDD']*100:.1f}% | "
      f"QQQ {BENCH_I['QQQ']['total']*100:+.1f}% "
      f"Sh {BENCH_I['QQQ']['sharpe']:.2f}", flush=True)


def qqq_bar_path(day):
    g = q60_by_day.get(day)
    if g is None or len(g) == 0:
        return None
    return g["AdjOpen"].iloc[0], list(g["AdjClose"].values), \
        list(g.index)


def run_intraday(signal_daily):
    locked, locked_until, rows, events = set(), {}, [], []
    prev_leg, equity = "INDEX", 1.0
    for d in cal60[1:]:
        j = pos60[d]
        prev_d = cal60[j - 1]
        riskon = bool(signal_daily.get(d, False))
        leg = "VOL" if riskon else "INDEX"
        # overnight from DAILY data (same as daily form)
        if prev_leg == "VOL":
            parts = []
            for nm in BASKET:
                o = B_OVER_DF.loc[d, nm] if d in B_OVER_DF.index else np.nan
                if pd.notna(o):
                    parts.append(Q_OVER_S.loc[d] if nm in locked else o)
            over = float(np.mean(parts)) if parts else Q_OVER_S.loc[d]
        else:
            over = Q_OVER_S.loc[d]
        # re-entry at the open
        if leg == "VOL":
            for nm in list(locked):
                if j >= locked_until[nm]:
                    locked.discard(nm)
        qp = qqq_bar_path(d)
        q_open, q_closes, q_times = qp
        q_day_ret = q_closes[-1] / q_open - 1.0
        if leg == "VOL":
            slot_rets = []
            for nm in BASKET:
                g = name60_by_day[nm].get(d)
                if g is None or len(g) == 0:
                    continue
                if nm in locked:
                    slot_rets.append(q_day_ret)
                    continue
                opens = list(g["AdjOpen"].values)
                closes = list(g["AdjClose"].values)
                times = list(g.index)
                q_by_time = dict(zip(q_times, q_closes))
                prior_close = basket[nm]["Adj Close"].loc[:prev_d].iloc[-1]
                slot = closes[-1] / opens[0] - 1.0
                for k, c in enumerate(closes):
                    if c / prior_close - 1.0 >= LOCK_THRESH:
                        # exit at this bar close; remainder in QQQ bars
                        into = c / opens[0]
                        rest = q_closes[-1] / q_by_time[times[k]] \
                            if times[k] in q_by_time else 1.0
                        slot = into * rest - 1.0
                        locked.add(nm)
                        locked_until[nm] = j + 2
                        events.append({"date": str(d.date()), "name": nm,
                                       "bar": str(times[k]),
                                       "ret_at_exit": float(c / prior_close - 1.0)})
                        break
                slot_rets.append(slot)
            intra = float(np.mean(slot_rets)) if slot_rets else q_day_ret
        else:
            intra = Q_INTRA_S.loc[d]
        r = (1.0 + over) * (1.0 + intra) - 1.0
        equity *= (1.0 + r)
        rows.append({"date": d, "leg": leg, "switch": leg != prev_leg,
                     "ret": r, "equity": equity})
        prev_leg = leg
    return pd.DataFrame(rows).set_index("date"), events


sig60 = {d: bool(signal.get(d, False)) for d in cal60}
daily_i, events_i = run_intraday(sig60)
ov_i = stats_from_returns(daily_i.index, daily_i["ret"].values)
half = len(daily_i) // 2
h1 = stats_from_returns(daily_i.index[:half], daily_i["ret"].values[:half])
h2 = stats_from_returns(daily_i.index[half:], daily_i["ret"].values[half:])
gate_i = {
    "beats_both": bool(ov_i["total"] > BENCH_I["SPY"]["total"]
                       and ov_i["total"] > BENCH_I["QQQ"]["total"]),
    "drawdown_ok": bool(ov_i["maxDD"] >= BENCH_I["SPY"]["maxDD"] - 0.05),
    "sharpe_ok": bool(ov_i["sharpe"] >= BENCH_I["SPY"]["sharpe"]),
}
gate_i["PASS"] = bool(gate_i["beats_both"] and gate_i["drawdown_ok"]
                      and gate_i["sharpe_ok"])
intra_res = {"overall": ov_i, "first_half": h1, "second_half": h2,
             "gate_vs_window_benchmarks": gate_i,
             "exit_events": int(len(events_i)),
             "switches": int(daily_i["switch"].sum()),
             "days_vol": int((daily_i["leg"] == "VOL").sum()),
             "days_total": int(len(daily_i))}
print(f"INTRADAY HYB+PL (60m): overall {ov_i['total']*100:+.1f}% "
      f"Sh {ov_i['sharpe']:.2f} DD {ov_i['maxDD']*100:.1f}% "
      f"exits {len(events_i)} gate PASS={gate_i['PASS']}", flush=True)

# --------------------------------- diagnostic: Ani's intraday-shape claim
diag_rows = []
for nm in BASKET:
    g_all = bars[nm]
    prev_close = None
    for day, g in g_all.groupby("day"):
        d = pd.Timestamp(day)
        if not (IWIN[0] <= str(d.date()) <= IWIN[1]) or prev_close is None \
                or len(g) < 7:
            if len(g):
                prev_close = g["AdjClose"].iloc[-1]
            continue
        opens = list(g["AdjOpen"].values)
        closes = list(g["AdjClose"].values)
        times = [t.strftime("%H:%M") for t in g.index]
        if "11:30" not in times or "13:30" not in times:
            prev_close = closes[-1]
            continue
        mid_i = times.index("11:30")
        mid = closes[mid_i]
        up_mid = mid / prev_close - 1.0 > 0
        post_max = max(closes[mid_i:])
        diag_rows.append({
            "name": nm, "day": d, "up_at_midday": up_mid,
            "first_hour": closes[0] / opens[0] - 1.0,
            "final_90m": closes[-1] / closes[times.index("13:30")] - 1.0,
            "final_30m": closes[-1] / opens[-1] - 1.0,
            "mid_to_close": closes[-1] / mid - 1.0,
            "faded_from_postmid_high": bool(closes[-1] < post_max),
            "giveback_vs_postmid_high": closes[-1] / post_max - 1.0,
        })
        prev_close = closes[-1]
ddf = pd.DataFrame(diag_rows)
up = ddf[ddf["up_at_midday"]]
shape = {
    "n_name_days": int(len(ddf)),
    "n_up_at_midday": int(len(up)),
    "share_up_at_midday": float(len(up) / max(len(ddf), 1)),
    "on_up_at_midday_days": {
        "mean_first_hour_ret": float(up["first_hour"].mean()),
        "mean_final_90m_ret": float(up["final_90m"].mean()),
        "mean_final_30m_ret": float(up["final_30m"].mean()),
        "mean_mid_to_close_ret": float(up["mid_to_close"].mean()),
        "share_faded_from_postmid_high":
            float(up["faded_from_postmid_high"].mean()),
        "mean_giveback_vs_postmid_high":
            float(up["giveback_vs_postmid_high"].mean()),
        "share_down_mid_to_close": float((up["mid_to_close"] < 0).mean()),
    },
    "on_all_days": {
        "mean_first_hour_ret": float(ddf["first_hour"].mean()),
        "mean_final_90m_ret": float(ddf["final_90m"].mean()),
        "mean_final_30m_ret": float(ddf["final_30m"].mean()),
    },
    "definitions": "midday = close of the 11:30-start bar (12:30 ET); "
                   "first hour = 09:30->10:30 bar; final_90m = close vs "
                   "close of the 13:30-start bar (14:30 ET) — 60m bars do "
                   "not split at 15:00; final_30m = last bar (15:30->16:00); "
                   "up at midday = midday price above prior day close.",
}
print(f"SHAPE: n={shape['n_name_days']} up@mid={shape['n_up_at_midday']} "
      f"first-hour {shape['on_up_at_midday_days']['mean_first_hour_ret']*100:+.2f}% "
      f"final90 {shape['on_up_at_midday_days']['mean_final_90m_ret']*100:+.2f}% "
      f"faded {shape['on_up_at_midday_days']['share_faded_from_postmid_high']*100:.0f}%",
      flush=True)

# ------------------------------------------------------------- outputs ----
results = {
    "test": 33, "amended": "2026-11-09 14:13 ET — profit-lock primary "
                           "(Ani); plain hybrid = ablation",
    "primary_variant": "HYB+PL (hybrid + profit-lock, daily form)",
    "lock_threshold": LOCK_THRESH, "window": [WIN_START, WIN_END],
    "price_only": True, "benchmarks": BENCH,
    "primary_profitlock": res_pl, "primary_diagnostics": diag_pl,
    "lock_diagnostics": lock_diag, "lock_events": lock_events,
    "robustness_primary": rob, "robustness_pass_count": int(rob_pass),
    "robustness_bar": ">=5 of 8",
    "ablation_plain_hybrid": res_primary,
    "ablation_diagnostics": diag_ablation,
    "robustness_ablation": rob_plain,
    "robustness_ablation_pass_count": int(rob_plain_pass),
    "context_always_basket": ctx_basket["overall"],
    "intraday_window": list(IWIN), "intraday_benchmarks": BENCH_I,
    "intraday_profitlock": intra_res,
    "intraday_exit_events_sample": events_i[:20],
    "intraday_shape_diagnostic": shape,
}
with open(os.path.join(OUT, "hybrid_regime_results.json"), "w") as f:
    json.dump(results, f, indent=2, default=str)

out_pl = daily_pl.copy()
out_pl["signal_riskon"] = signal.reindex(daily_pl.index)
out_pl.to_csv(os.path.join(OUT, "hybrid_regime_daily.csv"))
out_ab = daily.copy()
out_ab["signal_riskon"] = signal.reindex(daily.index)
out_ab.to_csv(os.path.join(OUT, "hybrid_regime_daily_ablation.csv"))
print("WROTE hybrid_regime_results.json + hybrid_regime_daily.csv "
      "(primary +PL) + hybrid_regime_daily_ablation.csv", flush=True)
