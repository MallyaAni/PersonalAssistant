#!/usr/bin/env python3
"""
Test #101 — mechanism diagnostic (post-backtest, explanatory only).
Question: CAND's portfolio beats CUR by +135pp at 10 bps, yet the static
20d pool-forward returns tie (+3.00% vs +3.03%). Where does the portfolio
gain come from? Hypotheses: (a) entry timing — the edge is front-loaded on
pool-entry days; (b) pool churn — CAND's pool rotates faster, harvesting
shorter-horizon moves; (c) a few big days. Reports entry-day vs all-days
forward returns and pool churn. Does NOT change the verdict or the bar.
"""
import json
import os
import sys
from datetime import date

import numpy as np

FILES = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(FILES)
sys.path.insert(0, FILES)
sys.path.insert(0, f"{BASE}/h3-paper-trading")
sys.path.insert(0, BASE)
sys.path.insert(0, f"{BASE}/test-100-grade-fix")

import importlib.util
_spec = importlib.util.spec_from_file_location(
    "cand101_grades", os.path.join(FILES, "candidate_grades.py"))
cand = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cand)

import completed_grades as cg  # noqa: E402
import h3_paper_update as h  # noqa: E402

ARCHIVE = f"{BASE}/h3-paper-trading/grade_actions_daily.json"


def main():
    arch = json.load(open(ARCHIVE))
    sessions = [date.fromisoformat(s) for s in arch["sessions"]]
    uni = list(arch["universe"])
    uix = {t: j for j, t in enumerate(uni)}
    T, N = len(sessions), len(uni)
    ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
    close_mat = np.full((T, N), np.nan)
    for t, rows in arch["actions"].items():
        j = uix[t]
        by_date = {r["date"]: r for r in rows}
        for i, d in enumerate(sessions):
            r = by_date.get(d.isoformat())
            if r:
                close_mat[i, j] = r["close_adj"]
    h.UNIVERSE = list(uni)
    cal0 = h.trading_calendar()
    latest = cal0.max()
    cal2, grades_ns, _conv_ns, uix2 = h.build_panels(latest)
    records, _cov = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal2, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    fp = h.LAST_ANALYST_PANELS
    st5 = {"fundamental": fp["fund_stance"], "technical": fp["tech_stance"],
           "value": fp["value_stance"], "rotation": fp["rot_stance"],
           "sentiment": comp["s_st"]}
    cv5 = {"fundamental": h.conviction_from_ranks(h.percentile_rank(fp["fund_score"])),
           "technical": h.conviction_from_ranks(h.percentile_rank(fp["tech_score"])),
           "value": h.conviction_from_ranks(h.percentile_rank(fp["value_score"])),
           "rotation": h.conviction_from_ranks(h.percentile_rank(fp["rot_score"])),
           "sentiment": comp["s_cv"]}
    cal_dates = [d.date() for d in cal2]
    date_idx_full = {d: i for i, d in enumerate(cal_dates)}
    i0 = date_idx_full[date(2022, 10, 3)]
    keep = [i0 + k for k, d in enumerate(cal_dates[i0:]) if d in set(sessions)]
    st5_s = {k: v[keep] for k, v in st5.items()}
    cv5_s = {k: v[keep] for k, v in cv5.items()}
    g_cur, _v, c_cur, _w = cand.current_grades(st5_s, cv5_s)
    g_cand, _v, c_cand, _w = cand.candidate_grades(st5_s, cv5_s)
    pool_names = [t for t in uni if t not in {"QQQ", "SCHD", "XLE"}]
    pool_j = [uix[t] for t in pool_names]
    valid = cand.eligible_mask(pool_names)
    pools = {
        "CUR": cand.letter_pool_matrix(g_cur[:, pool_j], c_cur[:, pool_j]),
        "CAND": cand.candidate_pool_matrix(c_cand[:, pool_j], pool_names, valid),
    }
    jq = uix["QQQ"]
    print(f"{'arm':6} {'horizon':>4} {'all pool':>9} {'entry-day':>9} {'n_entry':>8} {'pool churn/d':>12}")
    for name, p in pools.items():
        # pool churn: mean fraction of pool replaced per day
        churn = []
        for i in range(1, T):
            a, b = p[i - 1], p[i]
            churn.append(float((a != b).sum()) / max(b.sum(), 1))
        for hz in (5, 10, 20):
            fwd = np.full((T, len(pool_names)), np.nan)
            fwd[:-hz, :] = close_mat[hz:, :][:, pool_j] / close_mat[:-hz, :][:, pool_j] - 1.0
            # market-adj: subtract QQQ forward over same window
            qfwd = np.full(T, np.nan)
            qfwd[:-hz] = close_mat[hz:, jq] / close_mat[:-hz, jq] - 1.0
            fwd = fwd - qfwd[:, None]
            allv, entv = [], []
            for i in range(T - hz):
                row = p[i]
                f = fwd[i][row]
                f = f[np.isfinite(f)]
                if len(f) >= 3:
                    allv.append(float(f.mean()))
                if i == 0:
                    continue
                ent = row & ~p[i - 1]
                fe = fwd[i][ent]
                fe = fe[np.isfinite(fe)]
                if len(fe) >= 1:
                    entv.append(float(fe.mean()))
            print(f"{name:6} {hz:>4}d {np.mean(allv):>+9.4f} {np.mean(entv):>+9.4f} "
                  f"{len(entv):>8} {np.mean(churn):>12.3f}")
    # concentration: which days drive the CAND-CUR spread? use sim rets from results
    res = json.load(open(f"{BASE}/test-101-grade-repair-results.json"))
    print("note: entry-day forward uses the pool as of close t, forward from t.")


if __name__ == "__main__":
    main()
