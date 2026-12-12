#!/usr/bin/env python3
"""
Test #93 — paired full-system simulation of the technical-analyst veto.
Pre-registration: files/test-93-technical-veto-registration.md
RESEARCH ONLY. Writes nothing live: no grades.json, no zones file, no cron,
no dashboard file. Outputs: test-93-technical-veto-results.json (results .md
is written from it by hand after the run, against the frozen bars).

Procedure (frozen):
  1. Rebuild the production daily grade panel (build_panels + completed_
     from_panels, frozen local caches only — no fetch_new_bars, no
     refresh_edgar, no network), on the frozen 54-name universe.
  2. Gates: stance_check + ctrl_match; arm-A grades vs
     grade_actions_daily.json on the archived span; SNDK Dec 8 sanity
     check; Open-data gate (aligned opens validated, fallback dates
     listed).
  3. Three arms via grade_stances_gen (identical weights/thresholds, veto
     only differs); arm C = #92's frozen soft veto.
  4. Paired simulation: grade-gated equal-weight rotation portfolio,
     max 20%/name, remainder in QQQ; rebalance only on pool-membership
     or brake-state change, at next adjusted open; live brake (QQQ below
     200-day SMA or VIX >= 30 -> park in QQQ). Costs 0/5/10/25 bps
     one-way, primary 10 bps.
  5. Paired-spread statistics (Newey-West lag 10 + block bootstrap),
     Deflated Sharpe, Holm, split-sample; veto-exit counterfactual;
     panel regression diagnostic (Fama-MacBeth + two-way clustered OLS).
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
sys.path.insert(0, FILES + "/h3-paper-trading")
sys.path.insert(0, FILES + "/repo_port")

import completed_grades as cg  # noqa: E402
import h3_paper_update as h  # noqa: E402

ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
GRADES = ("A+", "A", "B", "C")
ARCHIVE = f"{FILES}/h3-paper-trading/grade_actions_daily.json"
VIX_PATH = f"{FILES}/challenger-paper-trading/data/vix.csv"
OPEN_CSV = f"{FILES}/test-93-opens-aligned.csv"
OPEN_REPORT = f"{FILES}/test-93-opens-alignment-report.json"
COSTS = (0.0, 0.0005, 0.0010, 0.0025)  # one-way, primary = 10 bps
PRIMARY_COST = 0.0010
HORIZONS = (1, 5, 10, 20)
ETF_POOL_EXCLUDE = {"QQQ", "SCHD", "XLE"}
MAX_W = 0.20
NW_LAG = 10
BOOT_REPS = 2000
BOOT_BLOCK = 10
SPLIT_DATE = date(2025, 1, 1)
rng = np.random.default_rng(42)


def letter(g):
    return GRADES[3 - int(g)]


def soft_veto_grades(stances, convs, weights):
    """No-veto grades, then: exactly one bearish veto analyst caps at A;
    two or more bearish veto analysts cap at B. (Frozen arm-C definition,
    same as #92.)"""
    g, v, c, w = cg.grade_stances_gen(stances, convs, weights,
                                      veto=False, veto_names=())
    g = g.copy()
    veto_names = ("fundamental", "technical", "sentiment", "value")
    n_bear = np.zeros(g.shape, dtype=int)
    for name in veto_names:
        n_bear = n_bear + (stances[name] == -1).astype(int)
    g[(n_bear == 1) & (g > ORD["A"])] = ORD["A"]
    g[(n_bear >= 2) & (g > ORD["B"])] = ORD["B"]
    return g, v, c, w


def load_price_series(ticker):
    """Frozen local caches only (shared + forward). Returns df indexed by
    date with Open/High/Low/Close/Adj Close/Volume."""
    frames = []
    for p in (f"{FILES}/data/prices/{ticker}.csv",
              f"{FILES}/h3-paper-trading/data/prices_fwd/{ticker}.csv"):
        if os.path.exists(p):
            frames.append(pd.read_csv(p, index_col=0, parse_dates=True))
    if not frames:
        return None
    df = pd.concat(frames)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df


def nw_se(x, lag):
    """Newey-West SE of the mean of x (Bartlett weights, lag L)."""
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


def block_bootstrap_ci(x, reps=BOOT_REPS, block=BOOT_BLOCK):
    """Block-bootstrap 95% CI for the mean of x (non-overlapping blocks
    resampled with replacement, fixed seed)."""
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
    """Bailey & Lopez de Prado Deflated Sharpe Ratio. Returns the DSR
    (probability the true Sharpe exceeds 0 given the trials) and the
    benchmark Sharpe SR* under the null."""
    from scipy.stats import norm
    var_sr = (1.0 / n_obs) * (1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr * sr)
    var_sr = max(var_sr, 1e-12)
    gamma = 0.5772156649  # Euler-Mascheroni
    sr_star = math.sqrt(var_sr) * (
        (1.0 - gamma) * norm.ppf(1.0 - 1.0 / n_trials)
        + gamma * norm.ppf(1.0 - 1.0 / (n_trials * math.e)))
    dsr = float(norm.cdf((sr - sr_star) / math.sqrt(var_sr)))
    return dsr, sr_star


def portfolio_stats(rets):
    """Total return, CAGR, Sharpe (rf=0), Sortino (MAR=0), maxDD, Calmar,
    volatility — all annualized on 252 sessions. rets: daily simple returns."""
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
    # ---- 1. panel build (frozen inputs only, same path as #92) ----------
    arch54 = json.load(open(ARCHIVE))["universe"]
    h.UNIVERSE = list(arch54)
    cal0 = h.trading_calendar()
    latest = cal0.max()
    print(f"panel upto: {latest.date()}", flush=True)
    cal2, grades_ns, _conv_ns, uix = h.build_panels(latest)
    records, _cov = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal2, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    gates = {"stance_check": bool(comp["stance_check"]),
             "ctrl_match": bool(comp["ctrl_match"] is True)}
    print("control gates:", gates, flush=True)
    if not gates["stance_check"] or not gates["ctrl_match"]:
        print("CONTROL GATE FAILED — writing nothing")
        return 1

    fp = h.LAST_ANALYST_PANELS
    f_cv = h.conviction_from_ranks(h.percentile_rank(fp["fund_score"]))
    t_cv = h.conviction_from_ranks(h.percentile_rank(fp["tech_score"]))
    v_cv = h.conviction_from_ranks(h.percentile_rank(fp["value_score"]))
    r_cv = h.conviction_from_ranks(h.percentile_rank(fp["rot_score"]))
    st5 = {"fundamental": fp["fund_stance"], "technical": fp["tech_stance"],
           "value": fp["value_stance"], "rotation": fp["rot_stance"],
           "sentiment": comp["s_st"]}
    cv5 = {"fundamental": f_cv, "technical": t_cv, "value": v_cv,
           "rotation": r_cv, "sentiment": comp["s_cv"]}

    g_a, _v, c_a, _w = cg.grade_stances_gen(st5, cv5, cg.V3_W,
                                            veto=True, veto_names=cg.VETO5)
    g_b, _v, c_b, _w = cg.grade_stances_gen(st5, cv5, cg.V3_W,
                                            veto=False, veto_names=())
    g_c, _v, c_c, _w = soft_veto_grades(st5, cv5, cg.V3_W)
    g_prod, c_prod, _v_prod = comp["C5-V3"]
    assert np.array_equal(g_a, g_prod), "arm A != production C5-V3 grades"
    assert np.allclose(c_a, c_prod, equal_nan=True), "arm A conviction mismatch"
    print("arm A == production C5-V3: OK", flush=True)

    dates = [d.date() for d in cal2]
    date_idx = {d: i for i, d in enumerate(dates)}
    N = len(cal2)
    uni54 = list(h.UNIVERSE)

    # ---- 2. fidelity gate vs archived daily actions -----------------------
    arch = json.load(open(ARCHIVE))
    uni54a = arch["universe"]
    arch_actions = arch["actions"]
    arch_sessions = [date.fromisoformat(s) for s in arch["sessions"]]
    mism = []
    cells = 0
    for t in uni54a:
        j = uix[t]
        rows = {date.fromisoformat(r["date"]): r for r in arch_actions[t]}
        for d in arch_sessions:
            if d not in date_idx:
                continue
            cells += 1
            if letter(g_a[date_idx[d], j]) != rows[d]["grade"]:
                mism.append({"ticker": t, "date": str(d),
                             "mine": letter(g_a[date_idx[d], j]),
                             "archived": rows[d]["grade"]})
    print(f"fidelity: {cells - len(mism)}/{cells} cells match "
          f"({len(mism)} mismatches)", flush=True)
    if mism:
        print("mismatches (first 20):", json.dumps(mism[:20], indent=1))
        print("FIDELITY GATE FAILED — stopping")
        json.dump(mism, open(f"{FILES}/test-93-fidelity-mismatches.json", "w"),
                  indent=1)
        return 1

    # ---- 3. SNDK sanity check ----------------------------------------------
    j_sndk = uix["SNDK"]
    i_dec8 = date_idx[date(2026, 12, 8)]
    i_dec4 = date_idx[date(2026, 12, 4)]
    snd = {"dec4_armA": letter(g_a[i_dec4, j_sndk]),
           "dec8_armA": letter(g_a[i_dec8, j_sndk]),
           "dec8_armB": letter(g_b[i_dec8, j_sndk]),
           "dec8_conviction": float(c_a[i_dec8, j_sndk]),
           "dec4_tech": int(st5["technical"][i_dec4, j_sndk]),
           "dec8_tech": int(st5["technical"][i_dec8, j_sndk])}
    print("SNDK sanity:", json.dumps(snd), flush=True)
    if not (snd["dec8_armA"] == "B" and snd["dec8_armB"] in ("A", "A+")
            and snd["dec4_tech"] == 0 and snd["dec8_tech"] == -1):
        print("SNDK SANITY CHECK FAILED — stopping")
        return 1

    # ---- 4. prices / opens / VIX / brake ------------------------------------
    # Slice session-indexed objects to the REGISTERED span 2022-10-03 ->
    # 2026-12-09. The panel calendar itself starts 2022-01-03 (1,239
    # sessions); the archived daily file and the registered span start
    # 2022-10-03. The panel build above runs on the full panel (needed
    # for the fidelity gate and correct cross-sectional ranks); everything
    # below uses the sliced span. The brake's SMA200 is computed from the
    # FULL QQQ close history (Jan 2022 onward) before slicing, so it is
    # computable from the first sliced session.
    i0 = date_idx[date(2022, 10, 3)]
    cal2_full = cal2
    cal2 = cal2[i0:]
    dates = dates[i0:]
    N = len(cal2)
    date_idx = {d: i for i, d in enumerate(dates)}
    g_a, g_b, g_c = g_a[i0:], g_b[i0:], g_c[i0:]
    c_a, c_b, c_c = c_a[i0:], c_b[i0:], c_c[i0:]
    for k in st5:
        st5[k] = st5[k][i0:]
    for k in cv5:
        cv5[k] = cv5[k][i0:]
    print(f"registered span: {dates[0]} -> {dates[-1]} ({N} sessions)",
          flush=True)
    adj_close = {}
    adj_open = {}
    close_raw = {}
    for t in uni54 + ["SPY"]:
        df = load_price_series(t)
        adj_close[t] = df["Adj Close"].reindex(cal2)
        close_raw[t] = df["Close"].reindex(cal2)
    # aligned opens (archive-basis), reindexed to the panel calendar
    opens_df = pd.read_csv(OPEN_CSV, parse_dates=["Date"])
    opens_df["Date"] = pd.to_datetime(opens_df["Date"]).dt.tz_localize(None)
    cal2_naive = pd.DatetimeIndex([pd.Timestamp(d) for d in dates])
    for t in uni54:
        sub = opens_df[opens_df["ticker"] == t].set_index("Date")["Open"]
        sub.index = pd.to_datetime(sub.index)
        o = sub.reindex(cal2_naive)
        # adjusted open = archive-basis open x (AdjClose/Close)
        factor = adj_close[t] / close_raw[t]
        adj_open[t] = (o.values * factor.values)
        adj_open[t] = pd.Series(adj_open[t], index=cal2)
    adj_close = {t: s for t, s in adj_close.items()}
    # fallback dates: aligned-open validation violations -> close t+1 exec
    open_rep = json.load(open(OPEN_REPORT))
    fallback = {}  # (ticker, session idx) -> True
    for t, r in open_rep.items():
        for dstr in r.get("fallback_dates_open_out_of_range", []):
            d = date.fromisoformat(dstr)
            if d in date_idx:
                fallback[(t, date_idx[d])] = True
    n_fallback = len(fallback)
    print(f"open fallback dates (close t+1 execution): {n_fallback}", flush=True)
    # open coverage check (in-span only; pre-listing gaps are expected)
    for t in uni54:
        miss = int(pd.isna(adj_open[t]).sum())
        if miss > 0:
            print(f"  open coverage: {t} missing {miss}/{N} opens", flush=True)

    vix = pd.read_csv(VIX_PATH, index_col=0, parse_dates=True)["VIX_close"]
    vix = vix.reindex(cal2)
    qqq_close_full = load_price_series("QQQ")["Close"]
    qqq_sma200_full = qqq_close_full.rolling(200).mean()
    qqq_close = close_raw["QQQ"]
    qqq_sma200 = qqq_sma200_full.reindex(cal2)
    brake = np.zeros(N, dtype=bool)
    for i in range(N):
        sma = qqq_sma200.iloc[i]
        vx = vix.iloc[i]
        if pd.isna(sma) or pd.isna(vx):
            brake[i] = True  # fail closed
        elif qqq_close.iloc[i] < sma or vx >= 30.0:
            brake[i] = True
    print(f"brake on: {int(brake.sum())}/{N} sessions", flush=True)

    # matrices: grades (N x 54), adj closes/opens (N x names)
    pool_names = [t for t in uni54 if t not in ETF_POOL_EXCLUDE]
    pool_j = [uix[t] for t in pool_names]
    adjC = np.column_stack([adj_close[t].values for t in pool_names])
    adjO = np.column_stack([adj_open[t].values for t in pool_names])
    adjC_qqq = adj_close["QQQ"].values
    adjO_qqq = adj_open["QQQ"].values
    adjC_spy = adj_close["SPY"].values
    # conviction (arm A production) for the top-20 pool guard
    conv_mat = c_a[:, pool_j]

    # ---- 5. paired simulation ----------------------------------------------
    def simulate(g_mat, cost_bps, exec_mode="open"):
        """Grade-gated equal-weight rotation portfolio.
        g_mat: (N x 54) grade ordinals. exec_mode: 'open' (next open) or
        'close' (close t+1). Returns dict with equity curve, daily returns,
        trades, turnover, veto-exit log (filled by caller for arm A)."""
        shares = {"QQQ": 1.0 / adjC_qqq[0]}  # start 100% QQQ, value 1.0
        V = 1.0
        V_open_arr = np.full(N, np.nan)
        V_close_arr = np.full(N, np.nan)
        V_close_arr[0] = V
        stock_w_arr = np.full(N, np.nan)
        stock_w_arr[0] = 0.0
        rets = np.full(N, np.nan)
        trades = 0
        traded_notional = 0.0
        turnover_w = 0.0
        n_rebalances = 0
        exits_veto = []  # (close idx i, ticker) — veto-driven exits
        exits_all = []
        cur_set = set()
        for i in range(N - 1):
            # target set at close i
            if brake[i]:
                target = set()
            else:
                gi = g_mat[i, pool_j]
                idx = np.where(gi >= ORD["A"])[0]
                if len(idx) > 20:
                    order = idx[np.argsort(-conv_mat[i, idx])]
                    idx = order[:20]
                target = {pool_names[k] for k in idx}
                # only names executable at i+1 (finite close; open fallback
                # is handled in the rebalance branch)
                target = {t for t in target
                          if np.isfinite(adjC[i + 1, pool_names.index(t)])}
            if target == cur_set:
                # hold: mark to open i+1, then to close i+1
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
            # rebalance at open i+1 (or close i+1 on fallback)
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
            # value at execution prices
            V_exec = 0.0
            cur_val = {}
            for t, sh in shares.items():
                px = exec_px(t, i + 1)
                if not np.isfinite(px):
                    raise RuntimeError(
                        f"non-finite execution price for held {t} at "
                        f"session {i + 1} ({dates[i + 1]})")
                cur_val[t] = sh * px
                V_exec += cur_val[t]
            V_open_arr[i + 1] = V_exec  # set to post-cost value below
            # target weights on (V_exec - cost); iterate cost to convergence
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
            # apply trades
            new_shares = {}
            for t, dv in tgt_val.items():
                if dv <= 0:
                    continue
                px = exec_px(t, i + 1)
                if not np.isfinite(px):
                    raise RuntimeError(
                        f"non-finite execution price for target {t} at "
                        f"session {i + 1} ({dates[i + 1]})")
                new_shares[t] = dv / px
            V_open_arr[i + 1] = V_exec - cost  # post-trade, post-cost open value
            trades += sum(1 for v in delta.values() if abs(v) > 1e-9)
            traded_notional += sum(abs(v) for v in delta.values())
            turnover_w += sum(abs(v) for v in delta.values()) / V_exec
            n_rebalances += 1
            # log exits
            for t in cur_set - target:
                exits_all.append((i, t))
                jj = uix[t]
                if g_mat is g_a and g_a[i, jj] < ORD["A"] and g_b[i, jj] >= ORD["A"]:
                    exits_veto.append((i, t))
            shares = new_shares
            cur_set = set(target)
            # mark to close i+1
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
        # exposure: fraction of days holding any stock
        return {"rets": rets, "V_close": V_close_arr, "V_open": V_open_arr,
                "stock_w": stock_w_arr,
                "trades": trades, "traded_notional": traded_notional,
                "turnover_w": turnover_w, "n_rebalances": n_rebalances,
                "exits_veto": exits_veto, "exits_all": exits_all}

    arms = {"A": g_a, "B": g_b, "C": g_c}
    sims = {}
    for arm, g in arms.items():
        for c in COSTS:
            key = f"{arm}_{int(c * 10000)}bps"
            sims[key] = simulate(g, c, exec_mode="open")
            print(f"sim {key}: total {sims[key]['V_close'][-1] - 1:+.2%}, "
                  f"trades {sims[key]['trades']}, rebalances "
                  f"{sims[key]['n_rebalances']}", flush=True)
    # close t+1 sensitivity (primary arms, 10 bps)
    sims_close = {}
    for arm, g in arms.items():
        sims_close[arm] = simulate(g, PRIMARY_COST, exec_mode="close")
        print(f"sim close-t+1 {arm}_10bps: total "
              f"{sims_close[arm]['V_close'][-1] - 1:+.2%}", flush=True)

    # benchmarks
    bench = {}
    for name, series in (("QQQ", adjC_qqq), ("SPY", adjC_spy)):
        r = series[1:] / series[:-1] - 1.0
        bench[name] = portfolio_stats(np.concatenate([[np.nan], r]))

    # ---- 6. paired-spread statistics ---------------------------------------
    def spread_stats(r1, r2, label):
        s_full = r1 - r2
        keep = np.isfinite(s_full)
        s = s_full[keep]
        se, mu = nw_se(s, NW_LAG)
        t = mu / se if se > 0 else float("nan")
        lo, hi = block_bootstrap_ci(s)
        n = len(s)
        # annualized spread
        ann = mu * 252.0
        # split-sample (dates masked identically to the spread)
        idx_dates = np.array(dates)[keep]
        h1 = s[idx_dates < SPLIT_DATE]
        h2 = s[idx_dates >= SPLIT_DATE]
        se1, mu1 = nw_se(h1, NW_LAG)
        se2, mu2 = nw_se(h2, NW_LAG)
        # deflated sharpe of the spread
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
        st["round_trips_per_year"] = float(
            (sim["traded_notional"] / 2.0) / years)  # in units of portfolio value
        st["trades"] = int(sim["trades"])
        st["n_rebalances"] = int(sim["n_rebalances"])
        st["n_veto_exits"] = int(len(sim["exits_veto"]))
        st["n_exits_all"] = int(len(sim["exits_all"]))
        sw = np.asarray(sim["stock_w"], dtype=float)
        sw = sw[np.isfinite(sw)]
        st["exposure_mean_pct_in_stocks"] = float(sw.mean())
        st["exposure_frac_days_with_stock"] = float((sw > 0.01).mean())
        return st

    pairs = [("A-B", "A_10bps", "B_10bps"),
             ("C-A", "C_10bps", "A_10bps"),
             ("C-B", "C_10bps", "B_10bps")]
    spread_res = {}
    pvals = []
    for label, k1, k2 in pairs:
        st = spread_stats(sims[k1]["rets"], sims[k2]["rets"], label)
        spread_res[label] = st
        pvals.append((label, 2.0 * (1.0 - stats.norm.cdf(abs(st["t"])))))
    # Holm across the three pairwise comparisons
    order = sorted(pvals, key=lambda x: x[1])
    holm = {}
    m = len(order)
    for k, (label, p) in enumerate(order):
        holm[label] = float(min(1.0, p * (m - k)))
    for label in spread_res:
        spread_res[label]["p_two_sided"] = float(dict(pvals)[label])
        spread_res[label]["p_holm"] = holm[label]
    # cost grid: primary spread at each cost
    cost_grid = {}
    for c in COSTS:
        k1, k2 = f"A_{int(c * 10000)}bps", f"B_{int(c * 10000)}bps"
        cost_grid[f"{int(c * 10000)}bps"] = spread_stats(
            sims[k1]["rets"], sims[k2]["rets"], f"A-B@{int(c * 10000)}bps")

    # ---- 7. veto-exit counterfactual (arm A, 10 bps) ------------------------
    simA = sims["A_10bps"]
    cf_rows = []
    for (i, t) in simA["exits_veto"]:
        j = i + 1
        h_idx = i + 20
        if h_idx >= N or j >= N:
            continue
        hold = float(adjC[h_idx, pool_names.index(t)] / adjO[j, pool_names.index(t)] - 1.0)
        re_inv = float(simA["V_close"][h_idx] / simA["V_open"][j] - 1.0)
        cf_rows.append({"ticker": t, "close_date": str(dates[i]),
                        "exit_open_date": str(dates[j]),
                        "hold_20d": hold, "reinvest_20d": re_inv,
                        "reinvest_minus_hold": re_inv - hold})
    cf = {}
    if cf_rows:
        d = np.array([r["reinvest_minus_hold"] for r in cf_rows])
        cf = {"n": len(cf_rows), "mean": float(d.mean()),
              "median": float(np.median(d)),
              "win_rate": float((d > 0).mean()),
              "hold_mean_20d": float(np.mean([r["hold_20d"] for r in cf_rows])),
              "reinvest_mean_20d": float(np.mean([r["reinvest_20d"] for r in cf_rows]))}

    # ---- 8. panel regression diagnostic -------------------------------------
    # sample: 51 stocks, all sessions; y = forward market-adjusted return
    # (name minus QQQ) over h sessions; X: veto-binding, conviction,
    # stance dummies, momentum, volatility.
    logret = np.log(adjC / np.roll(adjC, 1, axis=0))
    logret[0, :] = np.nan
    mom20 = adjC / np.roll(adjC, 20, axis=0) - 1.0
    mom20[:20, :] = np.nan
    vol20 = pd.DataFrame(logret).rolling(20).std().values
    qqq_fwd = {}
    for hz in HORIZONS:
        qqq_fwd[hz] = adjC_qqq[hz:] / adjC_qqq[:-hz] - 1.0
    veto_bind = ((g_a[:, pool_j] == ORD["B"]) & (g_b[:, pool_j] >= ORD["A"])).astype(float)
    lone_src = {}
    for nm, st in (("fundamental", st5["fundamental"]),
                   ("technical", st5["technical"]),
                   ("sentiment", st5["sentiment"]),
                   ("value", st5["value"])):
        lone_src[nm] = ((st[:, pool_j] == -1)).astype(float)
    n_bear = sum(lone_src.values())
    veto_lone = veto_bind * (n_bear == 1)
    veto_multi = veto_bind * (n_bear >= 2)
    conv_b = c_b[:, pool_j]
    # conviction terciles (on veto-binding days' conviction distribution)
    conv_flat = conv_b[np.isfinite(conv_b)]
    t33, t67 = np.percentile(conv_flat, [33.333, 66.667])

    def fm_and_pooled(hz):
        y = adjC[hz:, :] / adjC[:-hz, :] - 1.0 - qqq_fwd[hz][:, None]
        X_base = np.column_stack([
            np.ones(y.shape[0] * y.shape[1]),
        ])
        # build per (date, name) rows
        rows_y, rows_X, rows_meta = [], [], []
        n_dates = y.shape[0]
        for ii in range(n_dates):
            i = ii  # signal date index in panel coords
            for jj in range(len(pool_names)):
                yv = y[ii, jj]
                if not np.isfinite(yv):
                    continue
                if not np.isfinite(conv_b[i, jj]) or not np.isfinite(mom20[i, jj]) \
                        or not np.isfinite(vol20[i, jj]):
                    continue
                x = [1.0, veto_bind[i, jj], conv_b[i, jj],
                     lone_src["fundamental"][i, jj], lone_src["technical"][i, jj],
                     lone_src["sentiment"][i, jj], lone_src["value"][i, jj],
                     mom20[i, jj], vol20[i, jj]]
                rows_y.append(yv)
                rows_X.append(x)
                rows_meta.append((i, jj))
        Y = np.array(rows_y)
        X = np.array(rows_X)
        meta = np.array(rows_meta)
        # --- Fama-MacBeth: daily cross-sectional OLS ---
        dates_u = np.unique(meta[:, 0])
        betas = []
        for d in dates_u:
            sel = meta[:, 0] == d
            if sel.sum() < 15:
                continue
            Xd, Yd = X[sel], Y[sel]
            try:
                b, *_ = np.linalg.lstsq(Xd, Yd, rcond=None)
            except np.linalg.LinAlgError:
                continue
            betas.append(b)
        betas = np.array(betas)
        fm = {}
        for k, nm in enumerate(["intercept", "veto_bind", "conviction", "fund_-1",
                                "tech_-1", "sent_-1", "value_-1", "momentum20",
                                "vol20"]):
            series = betas[:, k]
            se, mu = nw_se(series, hz - 1)
            fm[nm] = {"mean": float(mu), "nw_se": float(se),
                      "t": float(mu / se) if se > 0 else float("nan"),
                      "n_days": int(len(series))}
        # --- pooled OLS with two-way clustering (ticker + date) ---
        XtX_inv = np.linalg.inv(X.T @ X)
        beta = XtX_inv @ (X.T @ Y)
        resid = Y - X @ beta
        k = X.shape[1]
        # cluster meat matrices
        def meat(groups):
            M = np.zeros((k, k))
            for g in np.unique(groups):
                sel = groups == g
                Xg = X[sel]
                eg = resid[sel]
                s = Xg.T @ eg
                M += np.outer(s, s)
            return M
        M_tick = meat(meta[:, 1])
        M_date = meat(meta[:, 0])
        M_both = meat(meta[:, 0] * 1000 + meta[:, 1])
        V = XtX_inv @ (M_tick + M_date - M_both) @ XtX_inv
        se2 = np.sqrt(np.maximum(np.diag(V), 0))
        pooled = {}
        for kk, nm in enumerate(["intercept", "veto_bind", "conviction", "fund_-1",
                                 "tech_-1", "sent_-1", "value_-1", "momentum20",
                                 "vol20"]):
            pooled[nm] = {"coef": float(beta[kk]), "se_twoway": float(se2[kk]),
                          "t": float(beta[kk] / se2[kk]) if se2[kk] > 0 else float("nan")}
        # heterogeneity: veto effect by lone source (replace veto_bind with
        # source-specific dummies) — FM only, veto coefficient per source
        het = {}
        for src in ("fundamental", "technical", "sentiment", "value"):
            src_d = veto_lone * lone_src[src]
            multi_d = veto_multi
            # rerun FM with veto_bind replaced by src_d + multi_d
            X2 = X.copy()
            X2[:, 1] = np.array([src_d[i, jj] for (i, jj) in meta])
            X2 = np.column_stack([X2, np.array([multi_d[i, jj] for (i, jj) in meta])])
            betas2 = []
            for d in dates_u:
                sel = meta[:, 0] == d
                if sel.sum() < 15:
                    continue
                try:
                    b2, *_ = np.linalg.lstsq(X2[sel], Y[sel], rcond=None)
                except np.linalg.LinAlgError:
                    continue
                betas2.append(b2)
            betas2 = np.array(betas2)
            se_s, mu_s = nw_se(betas2[:, 1], hz - 1)
            se_m, mu_m = nw_se(betas2[:, -1], hz - 1)
            het[src] = {"veto_lone_coef": float(mu_s),
                        "t": float(mu_s / se_s) if se_s > 0 else float("nan")}
            het["multi_bearish"] = {"veto_multi_coef": float(mu_m),
                                    "t": float(mu_m / se_m) if se_m > 0 else float("nan")}
        # heterogeneity by conviction tercile (veto_bind x tercile), FM
        terc = {}
        for lab, lo, hi in (("low", -np.inf, t33), ("mid", t33, t67),
                            ("high", t67, np.inf)):
            td = veto_bind * ((conv_b >= lo) & (conv_b < hi)).astype(float)
            X3 = X.copy()
            X3[:, 1] = np.array([td[i, jj] for (i, jj) in meta])
            betas3 = []
            for d in dates_u:
                sel = meta[:, 0] == d
                if sel.sum() < 15:
                    continue
                try:
                    b3, *_ = np.linalg.lstsq(X3[sel], Y[sel], rcond=None)
                except np.linalg.LinAlgError:
                    continue
                betas3.append(b3)
            betas3 = np.array(betas3)
            se_t, mu_t = nw_se(betas3[:, 1], hz - 1)
            terc[lab] = {"coef": float(mu_t),
                         "t": float(mu_t / se_t) if se_t > 0 else float("nan")}
        return {"horizon": hz, "n_obs": int(len(Y)), "n_days": int(len(dates_u)),
                "fama_macbeth": fm, "pooled_twoway": pooled,
                "heterogeneity_by_source": het, "heterogeneity_by_conviction": terc}

    panel_res = {}
    for hz in HORIZONS:
        panel_res[f"h{hz}"] = fm_and_pooled(hz)
        print(f"panel h{hz}: n={panel_res[f'h{hz}']['n_obs']}, "
              f"FM veto coef "
              f"{panel_res[f'h{hz}']['fama_macbeth']['veto_bind']['mean']:+.4f} "
              f"(t={panel_res[f'h{hz}']['fama_macbeth']['veto_bind']['t']:+.2f})",
              flush=True)

    # ---- 9. outputs ----------------------------------------------------------
    out = {
        "panel_latest": str(latest.date()),
        "sessions": N,
        "universe54": uni54,
        "pool_names": pool_names,
        "gates": gates,
        "fidelity_mismatches": len(mism),
        "fidelity_cells": cells,
        "sndk_sanity": snd,
        "brake_on_sessions": int(brake.sum()),
        "open_fallback_dates": n_fallback,
        "arm_stats": {k: arm_stats(v) for k, v in sims.items()},
        "arm_stats_close_exec": {k: arm_stats(v) for k, v in sims_close.items()},
        "benchmarks": bench,
        "paired_spreads": spread_res,
        "cost_grid_A_minus_B": cost_grid,
        "veto_exit_counterfactual_20d": cf,
        "veto_exit_events": cf_rows,
        "panel_regression": panel_res,
    }
    json.dump(out, open(f"{FILES}/test-93-technical-veto-results.json", "w"),
              indent=1, default=str)
    print("wrote results json", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
