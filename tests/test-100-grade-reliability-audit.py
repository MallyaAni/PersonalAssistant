#!/usr/bin/env python3
"""
Test #100 — Part 1: forward audit of the grade's reliability at its own horizon.
Pre-registration: files/test-100-grade-reliability-registration.md
RESEARCH ONLY. Writes nothing live. Reads the published daily grade archive
(grade_actions_daily.json) as the point-in-time grade history and the frozen
stance panel (same build path as #92/#93) for per-analyst decomposition.
Outputs: test-100-grade-reliability-results.json (audit section) + stdout summary.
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

ARCHIVE = f"{FILES}/h3-paper-trading/grade_actions_daily.json"
OUT = f"{FILES}/test-100-grade-reliability-results.json"

ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
GRADES = ("A+", "A", "B", "C")
HORIZONS = (5, 10, 20)
SUB_PERIODS = {
    "P1_2022-10_to_2023": (date(2022, 10, 3), date(2023, 12, 29)),
    "P2_2024": (date(2024, 1, 2), date(2024, 12, 31)),
    "P3_2025_to_2026-12-09": (date(2025, 1, 2), date(2026, 12, 9)),
}
BASKETS = {
    "Builders": ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"],
    "Chips": ["NVDA", "AMD", "AVGO", "ARM", "TSM", "ASML", "AMAT", "KLAC",
              "LRCX", "ANET", "CRDO"],
    "Memory": ["MU", "SNDK", "WDC", "STX"],
}
NEOCLOUDS = ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"]


def nw_t(x, lag):
    """Newey-West t-stat of the mean of x (Bartlett weights, lag L)."""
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


def date_spread_stats(fwd_madj, mask_top, mask_bot, dates, lag):
    """Per-date spread series: mean(top) - mean(bot) per date; NW t + win rate."""
    spreads = []
    for i in range(fwd_madj.shape[0]):
        a = fwd_madj[i][mask_top[i]]
        b = fwd_madj[i][mask_bot[i]]
        a = a[np.isfinite(a)]
        b = b[np.isfinite(b)]
        if len(a) >= 3 and len(b) >= 3:
            spreads.append(float(a.mean() - b.mean()))
    spreads = np.array(spreads)
    m, t, n = nw_t(spreads, lag)
    win = float(np.mean(spreads > 0)) if len(spreads) else float("nan")
    return {"n_dates": int(len(spreads)), "mean_spread": m, "nw_t": t,
            "win_rate": win}


def bucket_stats(fwd_madj, fwd_raw, grade_mat):
    """Per-bucket forward stats at one horizon."""
    out = {}
    for gname, gval in (("A+", 3), ("A", 2), ("B", 1), ("C", 0)):
        m = grade_mat == gval
        r = fwd_madj[m]
        r = r[np.isfinite(r)]
        rr = fwd_raw[m]
        rr = rr[np.isfinite(rr)]
        out[gname] = {
            "n": int(len(r)),
            "mean_madj": float(r.mean()) if len(r) else float("nan"),
            "median_madj": float(np.median(r)) if len(r) else float("nan"),
            "mean_raw": float(rr.mean()) if len(rr) else float("nan"),
            "hit_madj_pos": float(np.mean(r > 0)) if len(r) else float("nan"),
            "hit_raw_pos": float(np.mean(rr > 0)) if len(rr) else float("nan"),
        }
    top = grade_mat >= 2
    bot = grade_mat == 0
    r_top = fwd_madj[top]; r_top = r_top[np.isfinite(r_top)]
    r_bot = fwd_madj[bot]; r_bot = r_bot[np.isfinite(r_bot)]
    out["A/A+_pooled"] = {"n": int(len(r_top)),
                          "mean_madj": float(r_top.mean()) if len(r_top) else float("nan")}
    out["C_pooled"] = {"n": int(len(r_bot)),
                       "mean_madj": float(r_bot.mean()) if len(r_bot) else float("nan")}
    out["A/A+_minus_C_pooled"] = float(r_top.mean() - r_bot.mean()) if len(r_top) and len(r_bot) else float("nan")
    return out


def main():
    arch = json.load(open(ARCHIVE))
    sessions = [date.fromisoformat(s) for s in arch["sessions"]]
    uni = list(arch["universe"])
    uix = {t: j for j, t in enumerate(uni)}
    T, N = len(sessions), len(uni)
    print(f"archive: {T} sessions {sessions[0]} -> {sessions[-1]}, {N} names", flush=True)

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
    print(f"grade cells filled: {int(np.isfinite(grade_mat).sum())}/{T*N}", flush=True)

    jq = uix["QQQ"]
    res = {"span": [str(sessions[0]), str(sessions[-1])], "n_sessions": T,
           "universe": uni, "horizons": {}}
    fwd_cache = {}
    for h in HORIZONS:
        fwd_raw = np.full((T, N), np.nan)
        fwd_raw[:-h, :] = close_mat[h:, :] / close_mat[:-h, :] - 1.0
        fwd_q = fwd_raw[:, jq][:, None]
        fwd_madj = fwd_raw - fwd_q
        fwd_cache[h] = (fwd_raw, fwd_madj)
        hb = {"buckets": bucket_stats(fwd_madj, fwd_raw, grade_mat)}
        hb["spread_per_date"] = date_spread_stats(
            fwd_madj, grade_mat >= 2, grade_mat == 0, sessions, lag=h)
        # sub-periods: pooled spread + per-date spread within period
        hb["sub_periods"] = {}
        for pname, (d0, d1) in SUB_PERIODS.items():
            idx = [i for i, d in enumerate(sessions) if d0 <= d <= d1]
            top = grade_mat[idx, :][:, :] >= 2
            bot = grade_mat[idx, :, ] == 0
            sub_m = fwd_madj[idx, :]
            rt = sub_m[top]; rt = rt[np.isfinite(rt)]
            rb = sub_m[bot]; rb = rb[np.isfinite(rb)]
            pooled = float(rt.mean() - rb.mean()) if len(rt) and len(rb) else float("nan")
            per_date = date_spread_stats(sub_m, top, bot, [sessions[i] for i in idx], lag=h)
            hb["sub_periods"][pname] = {"pooled_spread": pooled,
                                        "n_top": int(len(rt)), "n_bot": int(len(rb)),
                                        "per_date": per_date}
        # conviction quartiles (within-date ranks) top vs bottom
        ranks = np.full((T, N), np.nan)
        for i in range(T):
            row = conv_mat[i]
            ok = np.isfinite(row)
            if ok.sum() >= 8:
                ranks[i, ok] = pd.Series(row[ok]).rank(pct=True).values
        top_q = ranks >= 0.75
        bot_q = ranks <= 0.25
        hb["conviction_topQ_minus_botQ_pooled"] = float(
            np.nanmean(fwd_madj[top_q]) - np.nanmean(fwd_madj[bot_q]))
        hb["conviction_quartiles_per_date"] = date_spread_stats(
            fwd_madj, top_q, bot_q, sessions, lag=h)
        # conviction IC (pooled Spearman + mean per-date Spearman)
        ic_rows = []
        for i in range(T - h):
            ok = np.isfinite(conv_mat[i]) & np.isfinite(fwd_madj[i])
            if ok.sum() >= 10:
                ic_rows.append(stats.spearmanr(conv_mat[i][ok], fwd_madj[i][ok]).statistic)
        ic_rows = np.array(ic_rows)
        m_ic, t_ic, n_ic = nw_t(ic_rows, lag=h)
        flat_ok = np.isfinite(conv_mat[:-h]) & np.isfinite(fwd_madj[:-h])
        pooled_ic = float(stats.spearmanr(conv_mat[:-h][flat_ok],
                                          fwd_madj[:-h][flat_ok]).statistic)
        hb["conviction_ic"] = {"pooled_spearman": pooled_ic,
                               "mean_per_date_spearman": m_ic,
                               "nw_t_per_date": t_ic, "n_dates": n_ic}
        res["horizons"][f"h{h}"] = hb
        print(f"h{h}: A/A+ mean madj {hb['buckets']['A/A+_pooled']['mean_madj']:+.4f} "
              f"C {hb['buckets']['C_pooled']['mean_madj']:+.4f} "
              f"spread pooled {hb['buckets']['A/A+_minus_C_pooled']:+.4f} | "
              f"per-date mean {hb['spread_per_date']['mean_spread']:+.4f} "
              f"t={hb['spread_per_date']['nw_t']:+.2f} "
              f"win {hb['spread_per_date']['win_rate']:.3f}", flush=True)

    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("part 1 written:", OUT, flush=True)
    return res, fwd_cache, grade_mat, conv_mat, close_mat, sessions, uni, uix


if __name__ == "__main__":
    main()
