#!/usr/bin/env python3
"""
Test #100 — Part 2: per-analyst decomposition, regime + group breakdowns, gates.
Rebuilds the frozen stance panel (same path as #92/#93) and scores each analyst.
RESEARCH ONLY. Writes nothing live. Appends to test-100-grade-reliability-results.json.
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

ARCHIVE = f"{FILES}/h3-paper-trading/grade_actions_daily.json"
OUT = f"{FILES}/test-100-grade-reliability-results.json"
VIX_PATH = f"{FILES}/challenger-paper-trading/data/vix.csv"
ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
BASKETS = {
    "Builders": ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"],
    "Chips": ["NVDA", "AMD", "AVGO", "ARM", "TSM", "ASML", "AMAT", "KLAC",
              "LRCX", "ANET", "CRDO"],
    "Memory": ["MU", "SNDK", "WDC", "STX"],
}
NEOCLOUDS = ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"]
ETF = {"QQQ", "SCHD", "XLE"}


def nw_t(x, lag):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 10:
        return float("nan"), float("nan"), n
    m = float(x.mean())
    xc = x - m
    s = float(np.dot(xc, xc)) / n
    for k in range(1, lag + 1):
        gk = float(np.dot(xc[k:], xc[:-k])) / n
        s += 2.0 * (1.0 - k / (lag + 1.0)) * gk
    se = math.sqrt(max(s, 0.0) / n)
    return m, (m / se if se > 0 else float("nan")), n


def main():
    res = json.load(open(OUT))
    arch = json.load(open(ARCHIVE))
    sessions = [date.fromisoformat(s) for s in arch["sessions"]]
    uni = list(arch["universe"])
    uix = {t: j for j, t in enumerate(uni)}
    T, N = len(sessions), len(uni)

    grade_mat = np.full((T, N), np.nan)
    conv_mat = np.full((T, N), np.nan)
    close_mat = np.full((T, N), np.nan)
    for t, rows in arch["actions"].items():
        j = uix[t]
        by_date = {r["date"]: r for r in rows}
        for i, d in enumerate(sessions):
            r = by_date.get(d.isoformat())
            if r is None:
                continue
            grade_mat[i, j] = ORD[r["grade"]]
            conv_mat[i, j] = r["conviction"]
            close_mat[i, j] = r["close_adj"]

    # ---- panel rebuild (same path as #93) ----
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
    f_cv = h.conviction_from_ranks(h.percentile_rank(fp["fund_score"]))
    t_cv = h.conviction_from_ranks(h.percentile_rank(fp["tech_score"]))
    v_cv = h.conviction_from_ranks(h.percentile_rank(fp["value_score"]))
    r_cv = h.conviction_from_ranks(h.percentile_rank(fp["rot_score"]))
    cv5 = {"fundamental": f_cv, "technical": t_cv, "value": v_cv,
           "rotation": r_cv, "sentiment": comp["s_cv"]}
    # align panel (cal2) to archive sessions
    cal_dates = [d.date() for d in cal2]
    pidx = {d: i for i, d in enumerate(cal_dates)}
    sidx = [pidx[d] for d in sessions]
    st = {k: v[sidx, :][:, [uix2[t] for t in uni]] for k, v in st5.items()}
    cv = {k: v[sidx, :][:, [uix2[t] for t in uni]] for k, v in cv5.items()}
    print("panel aligned:", {k: v.shape for k, v in st.items()}, flush=True)
    for k in st:
        print(f"  {k}: stance values {np.unique(st[k][np.isfinite(st[k])])} "
              f"nan frac {float(np.isnan(st[k]).mean()):.3f}", flush=True)

    # ---- fidelity: production-consistency gate (see registration amendment) --
    # The archive was restated wholesale with soft veto on Dec 10 00:14, so the
    # pre-registered archive-fidelity gate cannot pass as written. The gate that
    # matters for the paired backtest is internal consistency: recomputed soft
    # veto == production C5-V3 from the same panel build. Archive mismatch is
    # recorded as a diagnostic only.
    def soft_veto_grades(stances, convs, weights):
        g, v, c, w = cg.grade_stances_gen(stances, convs, weights,
                                          veto=False, veto_names=())
        g = g.copy()
        n_bear = np.zeros(g.shape, dtype=int)
        for name in ("fundamental", "technical", "sentiment", "value"):
            n_bear = n_bear + (stances[name] == -1).astype(int)
        g[(n_bear == 1) & (g > ORD["A"])] = ORD["A"]
        g[(n_bear >= 2) & (g > ORD["B"])] = ORD["B"]
        return g
    g_soft = soft_veto_grades(st, cv, cg.V3_W)
    g_prod, _c_prod, _v_prod = comp["C5-V3"]
    g_prod_a = g_prod[sidx, :][:, [uix2[t] for t in uni]]
    prod_mism = int((g_soft != g_prod_a).sum())
    arch_mism = int((g_soft != grade_mat).sum())
    cells = int(np.isfinite(grade_mat).sum())
    print(f"production-consistency: soft recomputed vs C5-V3: "
          f"{prod_mism} mismatches (gate: 0)", flush=True)
    print(f"archive diagnostic: soft vs archive: {arch_mism}/{cells} "
          f"({arch_mism / cells:.3%})", flush=True)
    res["fidelity"] = {"production_consistency_mismatches": prod_mism,
                       "archive_mismatches_soft": arch_mism, "cells": cells,
                       "archive_match_rate": (cells - arch_mism) / cells}
    assert prod_mism == 0, "PRODUCTION-CONSISTENCY GATE FAILED"

    jq = uix["QQQ"]
    fwd = {}
    for hz in (10, 20):
        fwd_raw = np.full((T, N), np.nan)
        fwd_raw[:-hz, :] = close_mat[hz:, :] / close_mat[:-hz, :] - 1.0
        fwd[hz] = fwd_raw - fwd_raw[:, jq][:, None]

    # ---- per-analyst ----
    res["analysts"] = {}
    for name in ("fundamental", "technical", "value", "rotation", "sentiment"):
        a = {}
        for hz in (10, 20):
            fm = fwd[hz]
            entry = {}
            for s in (1, 0, -1):
                m = st[name] == s
                r = fm[m]
                r = r[np.isfinite(r)]
                entry[f"stance_{s:+d}"] = {
                    "n": int(len(r)),
                    "mean_madj": float(r.mean()) if len(r) else float("nan")}
            # +1 minus -1 per-date spread
            spreads = []
            for i in range(T - hz):
                p = fm[i][st[name][i] == 1]
                q = fm[i][st[name][i] == -1]
                p = p[np.isfinite(p)]; q = q[np.isfinite(q)]
                if len(p) >= 2 and len(q) >= 2:
                    spreads.append(float(p.mean() - q.mean()))
            m_sp, t_sp, n_sp = nw_t(np.array(spreads), lag=hz)
            entry["plus1_minus_minus1_per_date"] = {
                "mean": m_sp, "nw_t": t_sp, "n_dates": n_sp}
            # analyst-conviction IC
            ic_rows = []
            for i in range(T - hz):
                ok = np.isfinite(cv[name][i]) & np.isfinite(fm[i])
                if ok.sum() >= 10:
                    ic_rows.append(stats.spearmanr(cv[name][i][ok], fm[i][ok]).statistic)
            m_ic, t_ic, n_ic = nw_t(np.array(ic_rows), lag=hz)
            flat_ok = np.isfinite(cv[name][:-hz]) & np.isfinite(fm[:-hz])
            pooled = float(stats.spearmanr(cv[name][:-hz][flat_ok],
                                           fm[:-hz][flat_ok]).statistic)
            entry["conviction_ic"] = {"pooled_spearman": pooled,
                                      "mean_per_date": m_ic, "nw_t": t_ic,
                                      "n_dates": n_ic}
            a[f"h{hz}"] = entry
        res["analysts"][name] = a
        print(f"{name}: h20 +1 {a['h20']['stance_+1']['mean_madj']:+.4f} "
              f"0 {a['h20']['stance_+0']['mean_madj']:+.4f} "
              f"-1 {a['h20']['stance_-1']['mean_madj']:+.4f} | "
              f"+1/-1 spread t={a['h20']['plus1_minus_minus1_per_date']['nw_t']:+.2f} | "
              f"IC pooled {a['h20']['conviction_ic']['pooled_spearman']:+.3f} "
              f"per-date t={a['h20']['conviction_ic']['nw_t']:+.2f}", flush=True)

    # ---- Fama-MacBeth: fwd madj on 5 stances (+ conviction spec) ----
    res["fama_macbeth"] = {}
    for hz in (10, 20):
        fm = fwd[hz]
        for spec, use_conv in (("stances", False), ("stances+conv", True)):
            coefs = {k: [] for k in
                     ("fundamental", "technical", "value", "rotation", "sentiment")}
            if use_conv:
                coefs["conviction"] = []
            for i in range(T - hz):
                X = np.column_stack([np.ones(N)] +
                                    [st[k][i] for k in
                                     ("fundamental", "technical", "value",
                                      "rotation", "sentiment")] +
                                    ([conv_mat[i]] if use_conv else []))
                y = fm[i]
                ok = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
                if ok.sum() < 25:
                    continue
                beta, *_ = np.linalg.lstsq(X[ok], y[ok], rcond=None)
                for j, k in enumerate(coefs):
                    coefs[k].append(beta[j + 1])
            entry = {}
            for k, v in coefs.items():
                m, t, n = nw_t(np.array(v), lag=hz)
                entry[k] = {"mean_coef": m, "nw_t": t, "n_dates": n}
            res["fama_macbeth"][f"h{hz}_{spec}"] = entry
            print(f"FM h{hz} {spec}: " +
                  " ".join(f"{k} {v['mean_coef']:+.4f} (t {v['nw_t']:+.2f})"
                           for k, v in entry.items()), flush=True)

    # ---- regime: brake on/off at signal date ----
    vix = pd.read_csv(VIX_PATH, parse_dates=["Date"])
    vix_map = {d.date(): float(v) for d, v in zip(vix["Date"], vix["VIX_close"])}
    qqq_close = close_mat[:, jq]
    sma200 = pd.Series(qqq_close).rolling(200).mean().values
    brake = np.zeros(T, dtype=bool)
    for i, d in enumerate(sessions):
        prev = sessions[i - 1] if i > 0 else None
        vix_prev = vix_map.get(prev) if prev else np.nan
        brake[i] = bool((np.isfinite(sma200[i]) and qqq_close[i] < sma200[i])
                        or (np.isfinite(vix_prev) and vix_prev >= 30))
    print(f"brake-on signal dates: {int(brake.sum())}/{T}", flush=True)
    res["regime"] = {}
    for hz in (10, 20):
        fm = fwd[hz]
        entry = {}
        for label, mask in (("brake_on", brake), ("brake_off", ~brake)):
            sub = fm[mask]
            top = grade_mat[mask] >= 2
            bot = grade_mat[mask] == 0
            rt = sub[top]; rt = rt[np.isfinite(rt)]
            rb = sub[bot]; rb = rb[np.isfinite(rb)]
            spreads = []
            idxs = np.where(mask)[0]
            for i in idxs:
                if i > T - hz - 1:
                    continue
                p = fm[i][grade_mat[i] >= 2]
                q = fm[i][grade_mat[i] == 0]
                p = p[np.isfinite(p)]; q = q[np.isfinite(q)]
                if len(p) >= 3 and len(q) >= 3:
                    spreads.append(float(p.mean() - q.mean()))
            m_sp, t_sp, n_sp = nw_t(np.array(spreads), lag=hz)
            entry[label] = {"pooled_spread": float(rt.mean() - rb.mean()),
                            "n_top": int(len(rt)), "n_bot": int(len(rb)),
                            "per_date_mean": m_sp, "nw_t": t_sp,
                            "n_dates": n_sp}
        res["regime"][f"h{hz}"] = entry
        print(f"regime h{hz}: brake-on spread {entry['brake_on']['pooled_spread']:+.4f} "
              f"(t {entry['brake_on']['nw_t']:+.2f}) | brake-off "
              f"{entry['brake_off']['pooled_spread']:+.4f} "
              f"(t {entry['brake_off']['nw_t']:+.2f})", flush=True)

    # ---- groups ----
    groups = dict(BASKETS)
    groups["Neoclouds"] = NEOCLOUDS
    groups["Other"] = [t for t in uni if t not in ETF and
                       not any(t in v for v in BASKETS.values())]
    res["groups"] = {}
    for gname, members in groups.items():
        js = [uix[t] for t in members if t in uix]
        entry = {}
        for hz in (10, 20):
            fm = fwd[hz][:, js]
            gm = grade_mat[:, js]
            top = gm >= 2
            bot = gm == 0
            rt = fm[top]; rt = rt[np.isfinite(rt)]
            rb = fm[bot]; rb = rb[np.isfinite(rb)]
            entry[f"h{hz}"] = {
                "n_top": int(len(rt)), "n_bot": int(len(rb)),
                "top_mean_madj": float(rt.mean()) if len(rt) else float("nan"),
                "bot_mean_madj": float(rb.mean()) if len(rb) else float("nan"),
                "spread": float(rt.mean() - rb.mean()) if len(rt) and len(rb) else float("nan")}
        res["groups"][gname] = entry
        print(f"group {gname}: h20 spread {entry['h20']['spread']:+.4f} "
              f"(top {entry['h20']['top_mean_madj']:+.4f} n={entry['h20']['n_top']}, "
              f"bot {entry['h20']['bot_mean_madj']:+.4f} n={entry['h20']['n_bot']})", flush=True)

    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("part 2 appended:", OUT, flush=True)


if __name__ == "__main__":
    main()
