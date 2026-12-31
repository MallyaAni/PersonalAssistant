#!/usr/bin/env python3
"""After #170 was read, no bar: the region that came closest, strong charts among jumpy stocks, put through old years, missing companies, costs and shaking.
  python3 closest.py --bars bars-fair.npz --rows rows-fair"""
import argparse

import numpy as np

import fair as f

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--bars", required=True)
p.add_argument("--rows", required=True)
a = p.parse_args()
s, K = f.s, 100 * 252 / f.s.WEEK
L, O, V = s.cached("fair-later", None), f.era("old", a.bars, a.rows), f.era("old", a.bars, a.rows, f.alive())


def run(E, score, exit_, cost=s.COST, shake=None):
    G, q, _ = s.market(E)
    tie = np.random.default_rng(169).random(len(E["w"]["names"]))
    if shake is not None:
        r = np.random.default_rng(shake)
        for d in E["dates"]:
            d["shaken"] = d[score] + r.normal(0, 0.004, len(d["list"]))
        score = "shaken"
    W = s.holdings(E, score, exit_, "jumpy", "20", "equal", tie)
    r, t = s.result(W, G, q, np.ones(len(W)), cost)
    return r, q, t, W, G


def lead(x):
    m, t = s.t_values(np.asarray(x)[:, None])
    return f"{m[0]:+5.1f} (t {t[0]:+.1f})"


for score in ("charts weekly", "charts monthly", "charts all"):
    for exit_ in ("score", "20"):
        x = {}
        for n, E in (("2011 to 2017", O), ("2011 to 2017, survivors only", V), ("2017 to 2026", L)):
            r, q, t, W, G = run(E, score, exit_)
            x[n] = K * (r - q)
            h = len(r) // 2
            print(f"{score}, exit {exit_}, {n:28s}: {s.yearly(r):5.1f}% a year, QQQ {s.yearly(q):5.1f}% | lead {lead(x[n])}, halves {x[n][:h].mean():+5.1f} {x[n][h:].mean():+5.1f} | deepest fall {s.fall(r):.0f}%, QQQ {s.fall(q):.0f}% | traded a week {t.mean():.2f}")
        print(f"   both eras together: {lead(np.concatenate([x['2011 to 2017'], x['2017 to 2026']]))}")
r, q, t, W, G = run(L, "charts weekly", "score")
day, n = np.array([d["day"][:4] for d in L["dates"]])[: len(r)], L["w"]["names"]
print("\ncharts weekly, exit score, 2017 to 2026. Lead by year:", {y: round(float(100 * (np.prod(1 + r[day == y]) - np.prod(1 + q[day == y])))) for y in np.unique(day).tolist()})
b = K * (W[: len(G)] * (G - q[:, None])).mean(0)
print("best helpers, points a year:", {str(n[j]): round(float(b[j]), 1) for j in np.argsort(-b)[:8]}, f"| without the best three {K * (r - q).mean() - np.sort(b)[-3:].sum():+.1f} | board companies held {100 * W[:, np.isin(n, f.BACK)].sum(1).mean():.0f}%")
g = [K * (run(L, "charts weekly", "score", shake=k)[0] - q).mean() for k in range(40)]
print(f"twice the cost {K * (run(L, 'charts weekly', 'score', 2 * s.COST)[0] - q).mean():+.1f} | scores shaken by less than one place in a hundred, 40 times: lead from {min(g):+.1f} to {max(g):+.1f}, middle {np.median(g):+.1f}")
