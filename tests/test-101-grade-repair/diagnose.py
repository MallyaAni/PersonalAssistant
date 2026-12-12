#!/usr/bin/env python3
"""
Test #101 — design-selection diagnostics. RESEARCH ONLY. Writes nothing live.

Runs BEFORE the registration is frozen. Purpose: decide the repair's design
from the frozen panel, so the registration can freeze a design that actually
addresses the #100 failure modes instead of guessing one.

Questions:
  D1. Brake-on regime: are the 91 brake-on days a few episodes (fragile) or
      spread out? Per-episode 20d A-C spread. Is P3's +3.94pp driven by
      brake-on days, or is the edge present on brake-off days in P3 too?
  D2. Per-analyst x regime: does the analyst mix that predicts differ
      between brake-on and brake-off days (Fama-MacBeth, h20)?
  D3. Group x regime: is the Builders/neoclouds anti-signal in both
      regimes, or confined to one?
  D4. Conviction signal by regime: top-quartile minus bottom-quartile 20d
      market-adj spread, brake-on vs brake-off.
  D5. Candidate conviction (technical removed): distribution, and the
      top-K pool — how many names, group mix, conviction floor binding?
  D6. CUR pool size (A/A+ count) distribution — calibrates K for the
      conviction-rank pool.

Output: files/test-101-grade-repair/diagnose.json (plus stdout).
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
sys.path.insert(0, f"{BASE}/test-100-grade-fix")

import completed_grades as cg  # noqa: E402
import h3_paper_update as h  # noqa: E402
import candidate_grades as cand100  # noqa: E402

ARCHIVE = f"{BASE}/h3-paper-trading/grade_actions_daily.json"
VIX_PATH = f"{BASE}/challenger-paper-trading/data/vix.csv"
OUT = f"{FILES}/diagnose.json"
ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
BASKETS = {
    "Builders": ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"],
    "Chips": ["NVDA", "AMD", "AVGO", "ARM", "TSM", "ASML", "AMAT", "KLAC",
              "LRCX", "ANET", "CRDO"],
    "Memory": ["MU", "SNDK", "WDC", "STX"],
}
NEOCLOUDS = ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"]
ETF = {"QQQ", "SCHD", "XLE"}
GROUP_OF = {}
for g, ms in BASKETS.items():
    for t in ms:
        GROUP_OF[t] = g
GROUP_OF.update({t: "Neoclouds" for t in NEOCLOUDS})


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

    # ---- panel rebuild (same path as #92/#93/#100) ----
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
    cal_dates = [d.date() for d in cal2]
    pidx = {d: i for i, d in enumerate(cal_dates)}
    sidx = [pidx[d] for d in sessions]
    st = {k: v[sidx, :][:, [uix2[t] for t in uni]] for k, v in st5.items()}
    cv = {k: v[sidx, :][:, [uix2[t] for t in uni]] for k, v in cv5.items()}
    print("panel aligned:", {k: v.shape for k, v in st.items()}, flush=True)

    # candidate conviction (technical removed, #100 CAND) + current
    _g_cur, _v, c_cur, _w = cand100.current_grades(st, cv)
    _g_cand, _v, c_cand, _w = cand100.candidate_grades(st, cv)

    jq = uix["QQQ"]
    hz = 20
    fwd_raw = np.full((T, N), np.nan)
    fwd_raw[:-hz, :] = close_mat[hz:, :] / close_mat[:-hz, :] - 1.0
    fm = fwd_raw - fwd_raw[:, jq][:, None]

    # ---- brake (same definition as #100 part 2: signal-date brake) ----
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
    res = {"brake_on_days": int(brake.sum()), "sessions": T}

    # D1: brake-on days by year + episodes
    by_year = {}
    for i, d in enumerate(sessions):
        if brake[i]:
            by_year.setdefault(d.year, 0)
            by_year[d.year] += 1
    res["brake_on_by_year"] = {str(k): v for k, v in sorted(by_year.items())}
    print("brake-on by year:", res["brake_on_by_year"], flush=True)
    # episodes: maximal runs of consecutive sessions with brake on
    eps = []
    i = 0
    while i < T:
        if brake[i]:
            j = i
            while j + 1 < T and brake[j + 1]:
                j += 1
            eps.append((sessions[i], sessions[j], j - i + 1))
            i = j + 1
        else:
            i += 1
    res["brake_episodes"] = [{"start": str(a), "end": str(b), "days": n}
                             for a, b, n in eps]
    print(f"brake episodes: {len(eps)}; lengths: {[n for _, _, n in eps]}",
          flush=True)
    # per-episode 20d A-C spread (pooled within episode signal dates)
    ep_spreads = []
    for a, b, n in eps:
        ia, ib = sessions.index(a), sessions.index(b)
        idxs = [k for k in range(ia, ib + 1) if k <= T - hz - 1]
        if not idxs:
            continue
        sp = []
        for k in idxs:
            p = fm[k][grade_mat[k] >= 2]
            q = fm[k][grade_mat[k] == 0]
            p = p[np.isfinite(p)]
            q = q[np.isfinite(q)]
            if len(p) >= 3 and len(q) >= 3:
                sp.append(float(p.mean() - q.mean()))
        if sp:
            ep_spreads.append({"start": str(a), "end": str(b), "days": n,
                               "n_dates": len(sp),
                               "mean_spread": float(np.mean(sp))})
    res["brake_episode_spreads"] = ep_spreads
    for e in ep_spreads:
        print(f"  episode {e['start']}..{e['end']} ({e['days']}d): "
              f"20d A-C spread {e['mean_spread']:+.4f} over {e['n_dates']} dates",
              flush=True)

    # D1b: sub-period x regime cross-tab of the A-C spread
    sub_periods = {
        "P1_2022-10_to_2023": (date(2022, 10, 3), date(2023, 12, 29)),
        "P2_2024": (date(2024, 1, 2), date(2024, 12, 31)),
        "P3_2025_to_2026-12-09": (date(2025, 1, 2), date(2026, 12, 9)),
    }
    res["subperiod_x_regime"] = {}
    for pname, (d0, d1) in sub_periods.items():
        entry = {}
        for label, mask in (("brake_on", brake), ("brake_off", ~brake)):
            idxs = [i for i, d in enumerate(sessions)
                    if d0 <= d <= d1 and mask[i] and i <= T - hz - 1]
            sp = []
            for k in idxs:
                p = fm[k][grade_mat[k] >= 2]
                q = fm[k][grade_mat[k] == 0]
                p = p[np.isfinite(p)]
                q = q[np.isfinite(q)]
                if len(p) >= 3 and len(q) >= 3:
                    sp.append(float(p.mean() - q.mean()))
            m, t, n = nw_t(np.array(sp), lag=hz)
            entry[label] = {"mean": m, "nw_t": t, "n_dates": n}
        res["subperiod_x_regime"][pname] = entry
        print(f"{pname}: brake-on {entry['brake_on']['mean']:+.4f} "
              f"(t {entry['brake_on']['nw_t']:+.2f}, n={entry['brake_on']['n_dates']}) | "
              f"brake-off {entry['brake_off']['mean']:+.4f} "
              f"(t {entry['brake_off']['nw_t']:+.2f}, n={entry['brake_off']['n_dates']})",
              flush=True)

    # D2: Fama-MacBeth stances+conv, split by regime (h20)
    res["fm_by_regime"] = {}
    for label, mask in (("brake_on", brake), ("brake_off", ~brake)):
        coefs = {k: [] for k in ("fundamental", "technical", "value",
                                 "rotation", "sentiment", "conviction")}
        for i in range(T - hz):
            if not mask[i]:
                continue
            X = np.column_stack([np.ones(N)] +
                                [st[k][i] for k in
                                 ("fundamental", "technical", "value",
                                  "rotation", "sentiment")] + [conv_mat[i]])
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
        res["fm_by_regime"][label] = entry
        print(f"FM h20 {label}: " +
              " ".join(f"{k} {v['mean_coef']:+.4f} (t {v['nw_t']:+.2f})"
                       for k, v in entry.items()), flush=True)

    # D3: group spreads by regime (h20, published letters)
    groups = dict(BASKETS)
    groups["Neoclouds"] = NEOCLOUDS
    groups["Other"] = [t for t in uni if t not in ETF and
                       not any(t in v for v in BASKETS.values())]
    res["groups_by_regime"] = {}
    for gname, members in groups.items():
        js = [uix[t] for t in members if t in uix]
        entry = {}
        for label, mask in (("brake_on", brake), ("brake_off", ~brake)):
            sub = fm[mask][:, js]
            gm = grade_mat[mask][:, js]
            rt = sub[gm >= 2]
            rb = sub[gm == 0]
            rt = rt[np.isfinite(rt)]
            rb = rb[np.isfinite(rb)]
            entry[label] = {
                "spread": float(rt.mean() - rb.mean()) if len(rt) and len(rb) else float("nan"),
                "top_mean": float(rt.mean()) if len(rt) else float("nan"),
                "bot_mean": float(rb.mean()) if len(rb) else float("nan"),
                "n_top": int(len(rt)), "n_bot": int(len(rb))}
        res["groups_by_regime"][gname] = entry
        print(f"group {gname}: brake-on spread {entry['brake_on']['spread']:+.4f} | "
              f"brake-off {entry['brake_off']['spread']:+.4f}", flush=True)

    # D4: conviction quartile spread by regime (h20), current + candidate conv
    res["conv_quartile_by_regime"] = {}
    for cname, cmat in (("current", conv_mat), ("candidate_no_tech", c_cand)):
        entry = {}
        for label, mask in (("brake_on", brake), ("brake_off", ~brake)):
            sp = []
            for i in range(T - hz):
                if not mask[i]:
                    continue
                c = cmat[i]
                f = fm[i]
                ok = np.isfinite(c) & np.isfinite(f)
                if ok.sum() < 10:
                    continue
                q75, q25 = np.nanpercentile(c[ok], [75, 25])
                top = f[ok][c[ok] >= q75]
                bot = f[ok][c[ok] <= q25]
                if len(top) >= 3 and len(bot) >= 3:
                    sp.append(float(top.mean() - bot.mean()))
            m, t, n = nw_t(np.array(sp), lag=hz)
            entry[label] = {"mean": m, "nw_t": t, "n_dates": n}
        res["conv_quartile_by_regime"][cname] = entry
        print(f"conv quartile spread h20 {cname}: brake-on "
              f"{entry['brake_on']['mean']:+.4f} (t {entry['brake_on']['nw_t']:+.2f}) | "
              f"brake-off {entry['brake_off']['mean']:+.4f} "
              f"(t {entry['brake_off']['nw_t']:+.2f})", flush=True)

    # D5: candidate conviction distribution + top-K pool diagnostics
    pool_names = [t for t in uni if t not in ETF]
    pool_j = [uix[t] for t in pool_names]
    valid = np.array([GROUP_OF.get(t, "Other") not in ("Builders", "Neoclouds")
                      for t in pool_names])
    print(f"eligible (ex-Builders) names: {int(valid.sum())}/{len(pool_names)}",
          flush=True)
    res["eligible_names"] = int(valid.sum())
    res["eligible_list"] = [t for t, v in zip(pool_names, valid) if v]
    cc = c_cand[:, pool_j]
    res["candidate_conviction"] = {
        "mean": float(np.nanmean(cc)), "std": float(np.nanstd(cc)),
        "p10": float(np.nanpercentile(cc, 10)), "p25": float(np.nanpercentile(cc, 25)),
        "p50": float(np.nanpercentile(cc, 50)), "p75": float(np.nanpercentile(cc, 75)),
        "p90": float(np.nanpercentile(cc, 90))}
    print("candidate conviction percentiles:", res["candidate_conviction"], flush=True)
    # top-K pool composition over time (K=10): group mix + how often floor binds
    for K in (8, 10, 12, 15):
        n_pool, floor_bind, group_mix = [], [], {}
        for i in range(T):
            row = cc[i].copy()
            row[~valid] = -np.inf
            order = np.argsort(-row)
            top = [k for k in order[:K] if np.isfinite(row[k]) and row[k] > 0]
            n_pool.append(len(top))
            floor_bind.append(len(top) < K)
            for k in top:
                g = GROUP_OF.get(pool_names[k], "Other")
                group_mix[g] = group_mix.get(g, 0) + 1
        res[f"top{K}_pool"] = {
            "mean_size": float(np.mean(n_pool)),
            "min_size": int(np.min(n_pool)),
            "frac_days_full": float(np.mean([n == K for n in n_pool])),
            "frac_days_floor_binds": float(np.mean(floor_bind)),
            "group_mix": group_mix}
        print(f"top-{K} pool: mean size {np.mean(n_pool):.1f}, full on "
              f"{np.mean([n == K for n in n_pool]):.0%} of days, "
              f"floor binds {np.mean(floor_bind):.1%}, mix {group_mix}", flush=True)

    # D6: CUR pool size (A/A+ count) distribution
    pool_cur = (grade_mat[:, pool_j] >= 2)
    cnt = pool_cur.sum(axis=1)
    res["cur_pool_size"] = {"mean": float(cnt.mean()), "p10": float(np.percentile(cnt, 10)),
                            "p50": float(np.percentile(cnt, 50)),
                            "p90": float(np.percentile(cnt, 90)),
                            "frac_days_empty": float(np.mean(cnt == 0))}
    print(f"CUR A/A+ pool size: mean {cnt.mean():.1f}, p10 {np.percentile(cnt,10):.0f}, "
          f"p50 {np.percentile(cnt,50):.0f}, p90 {np.percentile(cnt,90):.0f}, "
          f"empty {np.mean(cnt==0):.1%} of days", flush=True)

    json.dump(res, open(OUT, "w"), indent=1, default=str)
    print("diagnostics written:", OUT, flush=True)


if __name__ == "__main__":
    main()
