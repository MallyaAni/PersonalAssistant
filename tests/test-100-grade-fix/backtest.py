#!/usr/bin/env python3
"""
Test #100 — Part 3: paired backtest of the candidate fix vs the live rule.
Pre-registration: files/test-100-grade-reliability-registration.md
RESEARCH ONLY. Writes nothing live.
Arms (same frozen 54-name panel, same dates, same costs):
  HARD  — pre-Dec-9 hard veto (HARNESS CONTROL: #93's arm A returned
          +384.0% at 10 bps; this run must reproduce it within 1pp).
  CUR   — the live rule: soft veto, all five analysts.
  CAND  — the fix: technical analyst removed (candidate_grades.py).
  DIAG  — diagnostic only: technical sign-flipped (inverted_grades).
Simulation follows #93 exactly: grade-gated equal-weight rotation, pool =
A/A+ at close t (excl. QQQ/SCHD/XLE), max 20%/name, remainder QQQ,
rebalance only on pool-membership or brake-state change at next adjusted
open (opens from test-93-opens-aligned.csv), live brake (QQQ below 200-day
SMA or VIX >= 30 -> park in QQQ), costs 0/5/10/25 bps one-way, primary
10 bps. Each arm uses its OWN conviction for the top-20 pool guard (the
candidate changes conviction, so its own ranking is the correct paired
design; #93 used arm A's conviction for all arms — deviation disclosed).
Outputs: test-100-grade-reliability-results.json (backtest section).
"""
import json
import math
import os
import sys
from datetime import date

import numpy as np
import pandas as pd
from scipy import stats

FILES = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(FILES)
sys.path.insert(0, FILES)
sys.path.insert(0, f"{BASE}/h3-paper-trading")
sys.path.insert(0, BASE)

import completed_grades as cg  # noqa: E402
import h3_paper_update as h  # noqa: E402
import candidate_grades as cand  # noqa: E402

ARCHIVE = f"{BASE}/h3-paper-trading/grade_actions_daily.json"
OPEN_CSV = f"{BASE}/test-93-opens-aligned.csv"
OPEN_REPORT = f"{BASE}/test-93-opens-alignment-report.json"
VIX_PATH = f"{BASE}/challenger-paper-trading/data/vix.csv"
OUT = f"{BASE}/test-100-grade-reliability-results.json"

ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
COSTS = (0.0, 0.0005, 0.0010, 0.0025)
PRIMARY_COST = 0.0010
ETF_POOL_EXCLUDE = {"QQQ", "SCHD", "XLE"}
MAX_W = 0.20
NW_LAG = 10
BOOT_REPS = 2000
BOOT_BLOCK = 10
SPLIT_DATE = date(2025, 1, 1)
SUB_PERIODS = {
    "P1_2022-10_to_2023": (date(2022, 10, 3), date(2023, 12, 29)),
    "P2_2024": (date(2024, 1, 2), date(2024, 12, 31)),
    "P3_2025_to_2026-12-09": (date(2025, 1, 2), date(2026, 12, 9)),
}
rng = np.random.default_rng(42)


def load_price_series(ticker):
    frames = []
    for p in (f"{BASE}/data/prices/{ticker}.csv",
              f"{BASE}/h3-paper-trading/data/prices_fwd/{ticker}.csv"):
        if os.path.exists(p):
            frames.append(pd.read_csv(p, index_col=0, parse_dates=True))
    if not frames:
        return None
    df = pd.concat(frames)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df


def nw_se(x, lag):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    mu = x.mean()
    xc = x - mu
    g0 = float(np.dot(xc, xc) / n)
    var = g0
    for j in range(1, lag + 1):
        gj = float(np.dot(xc[j:], xc[:-j]) / n)
        var += 2.0 * (1.0 - j / (lag + 1.0)) * gj
    return math.sqrt(max(var, 0.0) / n), mu


def nw_t(x, lag):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 10:
        return float("nan"), float("nan"), len(x)
    m = float(x.mean())
    se, _ = nw_se(x, lag)
    return m, (m / se if se > 0 else float("nan")), len(x)


def block_bootstrap_ci(x, reps=BOOT_REPS, block=BOOT_BLOCK):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    nblocks = int(math.ceil(n / block))
    padded = np.concatenate([x, np.full(nblocks * block - n, np.nan)])
    blocks = padded.reshape(nblocks, block)
    means = np.empty(reps)
    for r in range(reps):
        idx = rng.integers(0, nblocks, size=nblocks)
        sample = blocks[idx].ravel()[:n]
        means[r] = np.nanmean(sample)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def deflated_sharpe(sr, n_obs, n_trials, skew=0.0, kurt=3.0):
    from scipy.stats import norm
    var_sr = (1.0 / n_obs) * (1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr * sr)
    var_sr = max(var_sr, 1e-12)
    gamma = 0.5772156649
    sr_star = math.sqrt(var_sr) * (
        (1.0 - gamma) * norm.ppf(1.0 - 1.0 / n_trials)
        + gamma * norm.ppf(1.0 - 1.0 / (n_trials * math.e)))
    dsr = float(norm.cdf((sr - sr_star) / math.sqrt(var_sr)))
    return dsr, sr_star


def portfolio_stats(rets):
    r = np.asarray(rets, dtype=float)
    r = r[np.isfinite(r)]
    n = len(r)
    years = n / 252.0
    total = float(np.prod(1.0 + r) - 1.0)
    cagr = float((1.0 + total) ** (1.0 / years) - 1.0) if years > 0 else float("nan")
    mu = float(r.mean()) * 252.0
    vol = float(r.std(ddof=1)) * math.sqrt(252.0)
    sharpe = mu / vol if vol > 0 else float("nan")
    down = r[r < 0]
    dd_vol = float(np.sqrt(np.mean(down ** 2))) * math.sqrt(252.0) if len(down) else 0.0
    sortino = mu / dd_vol if dd_vol > 0 else float("nan")
    eq = np.cumprod(1.0 + r)
    peak = np.maximum.accumulate(eq)
    mdd = float(np.min(eq / peak - 1.0))
    calmar = cagr / abs(mdd) if mdd < 0 else float("nan")
    return {"total_return": total, "cagr": cagr, "sharpe": sharpe,
            "sortino": sortino, "max_drawdown": mdd, "calmar": calmar,
            "volatility": vol, "n_days": int(n)}


def main():
    arch = json.load(open(ARCHIVE))
    sessions = [date.fromisoformat(s) for s in arch["sessions"]]
    uni = list(arch["universe"])
    uix = {t: j for j, t in enumerate(uni)}
    T, N = len(sessions), len(uni)

    # ---- panel rebuild (same path as #92/#93) ----
    h.UNIVERSE = list(uni)
    cal0 = h.trading_calendar()
    latest = cal0.max()
    cal2, grades_ns, _conv_ns, uix2 = h.build_panels(latest)
    records, _cov = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal2, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    gates = {"stance_check": bool(comp["stance_check"]),
             "ctrl_match": bool(comp["ctrl_match"] is True)}
    print("gates:", gates, flush=True)
    assert gates["stance_check"] and gates["ctrl_match"], "CONTROL GATE FAILED"
    fp = h.LAST_ANALYST_PANELS
    st5 = {"fundamental": fp["fund_stance"], "technical": fp["tech_stance"],
           "value": fp["value_stance"], "rotation": fp["rot_stance"],
           "sentiment": comp["s_st"]}
    cv5 = {"fundamental": h.conviction_from_ranks(h.percentile_rank(fp["fund_score"])),
           "technical": h.conviction_from_ranks(h.percentile_rank(fp["tech_score"])),
           "value": h.conviction_from_ranks(h.percentile_rank(fp["value_score"])),
           "rotation": h.conviction_from_ranks(h.percentile_rank(fp["rot_score"])),
           "sentiment": comp["s_cv"]}

    # slice to the registered span 2022-10-03 -> 2026-12-09. The panel build
    # runs on the live calendar, which now extends one session past the
    # archive (Dec 10, from today's 07:39 refresh); restrict to the archive
    # sessions by explicit date mapping so arms and prices stay aligned.
    cal_dates = [d.date() for d in cal2]
    date_idx_full = {d: i for i, d in enumerate(cal_dates)}
    i0 = date_idx_full[date(2022, 10, 3)]
    keep = [i0 + k for k, d in enumerate(cal_dates[i0:])
            if d in set(sessions)]
    assert [cal_dates[i] for i in keep] == sessions, "panel/archive date mismatch"
    cal2_s = cal2[keep]
    dates = sessions
    Ns = len(dates)
    date_idx = {d: i for i, d in enumerate(dates)}
    st5_s = {k: v[keep] for k, v in st5.items()}
    cv5_s = {k: v[keep] for k, v in cv5.items()}
    print(f"registered span: {dates[0]} -> {dates[-1]} ({Ns} sessions)", flush=True)

    # ---- arms ----
    g_hard, _v, c_hard, _w = cand.hard_veto_grades(st5_s, cv5_s)
    g_cur, _v, c_cur, _w = cand.current_grades(st5_s, cv5_s)
    g_cand, _v, c_cand, _w = cand.candidate_grades(st5_s, cv5_s)
    g_diag, _v, c_diag, _w = cand.inverted_grades(st5_s, cv5_s)
    arms = {"HARD": (g_hard, c_hard), "CUR": (g_cur, c_cur),
            "CAND": (g_cand, c_cand), "DIAG": (g_diag, c_diag)}
    for name, (g, _c) in arms.items():
        print(f"arm {name}: A/A+ cells {int((g >= 2).sum())}, "
              f"A+ {int((g == 3).sum())}, B {int((g == 1).sum())}, "
              f"C {int((g == 0).sum())}", flush=True)
    # grade-change counts vs current
    print(f"CAND vs CUR grade changes: {int((g_cand != g_cur).sum())} cells; "
          f"DIAG vs CUR: {int((g_diag != g_cur).sum())} cells", flush=True)

    # ---- bucket spreads per arm (archive closes) ----
    close_mat = np.full((T, N), np.nan)
    for t, rows in arch["actions"].items():
        j = uix[t]
        by_date = {r["date"]: r for r in rows}
        for i, d in enumerate(sessions):
            r = by_date.get(d.isoformat())
            if r:
                close_mat[i, j] = r["close_adj"]
    jq = uix["QQQ"]
    res = json.load(open(OUT))
    res["backtest"] = {"arms": {}, "spreads": {}, "paired": {}, "sub_periods": {}}
    for hz in (10, 20):
        fwd_raw = np.full((T, N), np.nan)
        fwd_raw[:-hz, :] = close_mat[hz:, :] / close_mat[:-hz, :] - 1.0
        fwd_madj = fwd_raw - fwd_raw[:, jq][:, None]
        for name, (g, _c) in arms.items():
            top = g >= 2
            bot = g == 0
            rt = fwd_madj[top]; rt = rt[np.isfinite(rt)]
            rb = fwd_madj[bot]; rb = rb[np.isfinite(rb)]
            spreads = []
            for i in range(T - hz):
                p = fwd_madj[i][top[i]]
                q = fwd_madj[i][bot[i]]
                p = p[np.isfinite(p)]; q = q[np.isfinite(q)]
                if len(p) >= 3 and len(q) >= 3:
                    spreads.append(float(p.mean() - q.mean()))
            m_sp, t_sp, n_sp = nw_t(np.array(spreads), lag=hz)
            res["backtest"]["spreads"].setdefault(name, {})[f"h{hz}"] = {
                "pooled_spread": float(rt.mean() - rb.mean()),
                "per_date_mean": m_sp, "nw_t": t_sp, "n_dates": n_sp,
                "top_mean_madj": float(rt.mean()), "bot_mean_madj": float(rb.mean())}
            print(f"bucket h{hz} {name}: spread pooled "
                  f"{float(rt.mean() - rb.mean()):+.4f} per-date "
                  f"{m_sp:+.4f} t={t_sp:+.2f}", flush=True)

    # ---- prices / opens / brake (same as #93) ----
    adj_close, adj_open, close_raw = {}, {}, {}
    for t in uni + ["SPY"]:
        df = load_price_series(t)
        adj_close[t] = df["Adj Close"].reindex(cal2_s)
        close_raw[t] = df["Close"].reindex(cal2_s)
    opens_df = pd.read_csv(OPEN_CSV, parse_dates=["Date"])
    opens_df["Date"] = pd.to_datetime(opens_df["Date"]).dt.tz_localize(None)
    cal2_naive = pd.DatetimeIndex([pd.Timestamp(d) for d in dates])
    for t in uni:
        sub = opens_df[opens_df["ticker"] == t].set_index("Date")["Open"]
        sub.index = pd.to_datetime(sub.index)
        o = sub.reindex(cal2_naive)
        factor = adj_close[t] / close_raw[t]
        adj_open[t] = pd.Series((o.values * factor.values), index=cal2_s)
    open_rep = json.load(open(OPEN_REPORT))
    fallback = {}
    for t, r in open_rep.items():
        for dstr in r.get("fallback_dates_open_out_of_range", []):
            d = date.fromisoformat(dstr)
            if d in date_idx:
                fallback[(t, date_idx[d])] = True
    print(f"open fallback dates: {len(fallback)}", flush=True)

    vix = pd.read_csv(VIX_PATH, index_col=0, parse_dates=True)["VIX_close"]
    vix = vix.reindex(cal2_s)
    qqq_close_full = load_price_series("QQQ")["Close"]
    qqq_sma200_full = qqq_close_full.rolling(200).mean()
    qqq_close = close_raw["QQQ"]
    qqq_sma200 = qqq_sma200_full.reindex(cal2_s)
    brake = np.zeros(Ns, dtype=bool)
    for i in range(Ns):
        sma = qqq_sma200.iloc[i]
        vx = vix.iloc[i]
        if pd.isna(sma) or pd.isna(vx):
            brake[i] = True
        elif qqq_close.iloc[i] < sma or vx >= 30.0:
            brake[i] = True
    print(f"brake on: {int(brake.sum())}/{Ns} sessions", flush=True)

    pool_names = [t for t in uni if t not in ETF_POOL_EXCLUDE]
    pool_j = [uix[t] for t in pool_names]
    adjC = np.column_stack([adj_close[t].values for t in pool_names])
    adjO = np.column_stack([adj_open[t].values for t in pool_names])
    adjC_qqq = adj_close["QQQ"].values
    adjO_qqq = adj_open["QQQ"].values
    adjC_spy = adj_close["SPY"].values

    def simulate(g_mat, conv_arm, cost_bps, exec_mode="open"):
        shares = {"QQQ": 1.0 / adjC_qqq[0]}
        V = 1.0
        V_open_arr = np.full(Ns, np.nan)
        V_close_arr = np.full(Ns, np.nan)
        V_close_arr[0] = V
        stock_w_arr = np.full(Ns, np.nan)
        stock_w_arr[0] = 0.0
        rets = np.full(Ns, np.nan)
        trades = 0
        traded_notional = 0.0
        turnover_w = 0.0
        n_rebalances = 0
        cur_set = set()
        conv_pool = conv_arm[:, pool_j]
        for i in range(Ns - 1):
            if brake[i]:
                target = set()
            else:
                gi = g_mat[i, pool_j]
                idx = np.where(gi >= ORD["A"])[0]
                if len(idx) > 20:
                    order = idx[np.argsort(-conv_pool[i, idx])]
                    idx = order[:20]
                target = {pool_names[k] for k in idx}
                target = {t for t in target
                          if np.isfinite(adjC[i + 1, pool_names.index(t)])}
            if target == cur_set:
                v_open = 0.0
                v_next = 0.0
                for t, sh in shares.items():
                    if t == "QQQ":
                        px_o, px_c = adjO_qqq[i + 1], adjC_qqq[i + 1]
                    else:
                        px_o = adjO[i + 1, pool_names.index(t)]
                        px_c = adjC[i + 1, pool_names.index(t)]
                    v_open += sh * (px_o if np.isfinite(px_o) else px_c)
                    v_next += sh * px_c
                V_open_arr[i + 1] = v_open
                V_close_arr[i + 1] = v_next
                stock_w_arr[i + 1] = (
                    sum(sh * adjC[i + 1, pool_names.index(t)]
                        for t, sh in shares.items() if t != "QQQ") / v_next
                    if v_next > 0 else 0.0)
                rets[i + 1] = v_next / V - 1.0
                V = v_next
                continue
            use_close = (exec_mode == "close")
            if not use_close:
                for t in list(target | cur_set):
                    if (t, i + 1) in fallback:
                        use_close = True
                        break
                    px = adjO_qqq[i + 1] if t == "QQQ" else adjO[i + 1, pool_names.index(t)]
                    if not np.isfinite(px):
                        use_close = True
                        break

            def exec_px(t, j):
                if use_close:
                    return adjC_qqq[j] if t == "QQQ" else adjC[j, pool_names.index(t)]
                return adjO_qqq[j] if t == "QQQ" else adjO[j, pool_names.index(t)]

            V_exec = 0.0
            cur_val = {}
            for t, sh in shares.items():
                px = exec_px(t, i + 1)
                if not np.isfinite(px):
                    raise RuntimeError(f"non-finite exec price held {t} {dates[i+1]}")
                cur_val[t] = sh * px
                V_exec += cur_val[t]
            V_open_arr[i + 1] = V_exec
            n_t = len(target)
            w = {}
            if n_t == 0:
                w = {"QQQ": 1.0}
            else:
                each = min(MAX_W, 1.0 / n_t)
                for t in target:
                    w[t] = each
                w["QQQ"] = max(0.0, 1.0 - each * n_t)
            cost = 0.0
            for _ in range(5):
                tgt_val = {t: w[t] * (V_exec - cost) for t in w}
                delta = {t: tgt_val.get(t, 0.0) - cur_val.get(t, 0.0)
                         for t in set(tgt_val) | set(cur_val)}
                new_cost = cost_bps * sum(abs(v) for v in delta.values())
                if abs(new_cost - cost) < 1e-12:
                    cost = new_cost
                    break
                cost = new_cost
            tgt_val = {t: w[t] * (V_exec - cost) for t in w}
            delta = {t: tgt_val.get(t, 0.0) - cur_val.get(t, 0.0)
                     for t in set(tgt_val) | set(cur_val)}
            new_shares = {}
            for t, dv in tgt_val.items():
                if dv <= 0:
                    continue
                px = exec_px(t, i + 1)
                if not np.isfinite(px):
                    raise RuntimeError(f"non-finite exec price target {t} {dates[i+1]}")
                new_shares[t] = dv / px
            V_open_arr[i + 1] = V_exec - cost
            trades += sum(1 for v in delta.values() if abs(v) > 1e-9)
            traded_notional += sum(abs(v) for v in delta.values())
            turnover_w += sum(abs(v) for v in delta.values()) / V_exec
            n_rebalances += 1
            shares = new_shares
            cur_set = set(target)
            v_next = 0.0
            for t, sh in shares.items():
                px = adjC_qqq[i + 1] if t == "QQQ" else adjC[i + 1, pool_names.index(t)]
                v_next += sh * px
            V_close_arr[i + 1] = v_next
            stock_w_arr[i + 1] = (
                sum(sh * adjC[i + 1, pool_names.index(t)]
                    for t, sh in shares.items() if t != "QQQ") / v_next
                if v_next > 0 else 0.0)
            rets[i + 1] = v_next / V - 1.0
            V = v_next
        return {"rets": rets, "V_close": V_close_arr, "V_open": V_open_arr,
                "stock_w": stock_w_arr, "trades": trades,
                "traded_notional": traded_notional, "turnover_w": turnover_w,
                "n_rebalances": n_rebalances}

    sims = {}
    for arm, (g, c) in arms.items():
        for cst in COSTS:
            key = f"{arm}_{int(cst * 10000)}bps"
            sims[key] = simulate(g, c, cst, exec_mode="open")
            print(f"sim {key}: total {sims[key]['V_close'][-1] - 1:+.2%}, "
                  f"trades {sims[key]['trades']}, rebalances "
                  f"{sims[key]['n_rebalances']}", flush=True)
    # HARNESS VALIDATION: #93 arm A (hard veto) was +384.0% at 10 bps
    hard10 = sims["HARD_10bps"]["V_close"][-1] - 1
    print(f"HARNESS CHECK: HARD 10bps total {hard10:+.2%} vs #93 +384.0% "
          f"(diff {100 * (hard10 - 3.840):+.2f}pp)", flush=True)
    res["backtest"]["harness_check"] = {
        "hard_10bps_total": float(hard10), "expected_93": 3.840,
        "diff_pp": float(100 * (hard10 - 3.840))}
    assert abs(hard10 - 3.840) < 0.01, "HARNESS REPRODUCTION FAILED"

    # close t+1 sensitivity (CUR / CAND / DIAG at 10 bps)
    sims_close = {}
    for arm, (g, c) in (("CUR", arms["CUR"]), ("CAND", arms["CAND"]),
                        ("DIAG", arms["DIAG"])):
        sims_close[arm] = simulate(g, c, PRIMARY_COST, exec_mode="close")
        print(f"sim close-t+1 {arm}_10bps: total "
              f"{sims_close[arm]['V_close'][-1] - 1:+.2%}", flush=True)

    bench = {}
    for name, series in (("QQQ", adjC_qqq), ("SPY", adjC_spy)):
        r = series[1:] / series[:-1] - 1.0
        bench[name] = portfolio_stats(np.concatenate([[np.nan], r]))
    res["backtest"]["benchmarks"] = bench

    def spread_stats(r1, r2, label):
        s_full = r1 - r2
        keep = np.isfinite(s_full)
        s = s_full[keep]
        se, mu = nw_se(s, NW_LAG)
        t = mu / se if se > 0 else float("nan")
        lo, hi = block_bootstrap_ci(s)
        n = len(s)
        ann = mu * 252.0
        idx_dates = np.array(dates)[keep]
        h1 = s[idx_dates < SPLIT_DATE]
        h2 = s[idx_dates >= SPLIT_DATE]
        se1, mu1 = nw_se(h1, NW_LAG)
        se2, mu2 = nw_se(h2, NW_LAG)
        sr = (mu / s.std(ddof=1)) * math.sqrt(252.0) if s.std(ddof=1) > 0 else float("nan")
        sk = float(stats.skew(s))
        ku = float(stats.kurtosis(s)) + 3.0
        dsr, sr_star = deflated_sharpe(sr, n, 3, sk, ku)
        return {"label": label, "n_days": int(n), "mean_daily": float(mu),
                "mean_annualized": float(ann), "nw_se_daily": float(se),
                "t": float(t), "boot_ci_95": [lo, hi],
                "split_2022_24": {"mean_daily": float(mu1),
                                  "t": float(mu1 / se1) if se1 > 0 else float("nan"),
                                  "n": int(len(h1))},
                "split_2025_26": {"mean_daily": float(mu2),
                                  "t": float(mu2 / se2) if se2 > 0 else float("nan"),
                                  "n": int(len(h2))},
                "spread_sharpe": float(sr), "deflated_sharpe": float(dsr),
                "dsr_benchmark_sr": float(sr_star)}

    def arm_stats(sim):
        st = portfolio_stats(sim["rets"])
        years = st["n_days"] / 252.0
        st["turnover_per_year"] = float(sim["turnover_w"] / years)
        st["trades"] = int(sim["trades"])
        st["n_rebalances"] = int(sim["n_rebalances"])
        sw = np.asarray(sim["stock_w"], dtype=float)
        sw = sw[np.isfinite(sw)]
        st["exposure_mean_pct_in_stocks"] = float(sw.mean())
        st["exposure_frac_days_with_stock"] = float((sw > 0.01).mean())
        return st

    for arm in ("HARD", "CUR", "CAND", "DIAG"):
        res["backtest"]["arms"][arm] = {}
        for cst in COSTS:
            key = f"{arm}_{int(cst * 10000)}bps"
            res["backtest"]["arms"][arm][f"{int(cst * 10000)}bps"] = arm_stats(sims[key])
        res["backtest"]["arms"][arm]["close_t+1_10bps"] = arm_stats(sims_close[arm]) \
            if arm in sims_close else None

    for label, k1, k2 in (("CAND-CUR", "CAND_10bps", "CUR_10bps"),
                          ("DIAG-CUR", "DIAG_10bps", "CUR_10bps"),
                          ("CAND-HARD", "CAND_10bps", "HARD_10bps")):
        st = spread_stats(sims[k1]["rets"], sims[k2]["rets"], label)
        st["p_two_sided"] = float(2.0 * (1.0 - stats.norm.cdf(abs(st["t"]))))
        res["backtest"]["paired"][label] = st
        print(f"paired {label}: ann {st['mean_annualized']:+.2%} "
              f"t={st['t']:+.2f} CI [{st['boot_ci_95'][0]:+.4f}, "
              f"{st['boot_ci_95'][1]:+.4f}] split {st['split_2022_24']['mean_daily'] * 252:+.2%}/yr "
              f"vs {st['split_2025_26']['mean_daily'] * 252:+.2%}/yr", flush=True)

    # sub-period totals (costed, 10 bps) per arm
    for arm in ("HARD", "CUR", "CAND", "DIAG"):
        entry = {}
        vc = sims[f"{arm}_10bps"]["V_close"]
        for pname, (d0, d1) in SUB_PERIODS.items():
            i_a = date_idx[d0]
            i_b = date_idx[d1]
            entry[pname] = float(vc[i_b] / vc[i_a] - 1.0)
        res["backtest"]["sub_periods"][arm] = entry
        print(f"sub-periods {arm}: " +
              " ".join(f"{k} {v:+.2%}" for k, v in entry.items()), flush=True)

    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("backtest written:", OUT, flush=True)


if __name__ == "__main__":
    main()
