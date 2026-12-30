#!/usr/bin/env python3
"""Checks for Test #152 on made-up intraday paths.  python3 selftest.py"""
import warnings

import numpy as np
import pandas as pd

import entries as e

warnings.filterwarnings("ignore")
done = []


def check(name, ok, note=""):
    done.append(bool(ok))
    print(("ok    " if ok else "FAIL  ") + name + (f"   {note}" if note else ""))


def paths(seed, days=1000, n=260, drift=0.0004, bounce=0.0, slide=0.0):
    """Random walks with 26 steps a day and an overnight gap. `bounce` adds a gain over the five sessions after a touch in an uptrend."""
    g = np.random.default_rng(seed)
    beta, own = g.uniform(0.6, 1.6, n), g.uniform(0.012, 0.03, n)
    log_c = np.log(g.uniform(20, 120, n))
    O, H, L, C = (np.empty((days, n)) for _ in range(4))
    boost = np.zeros((days + 8, n))
    closes = []
    for d in range(days):
        start = log_c + drift * 0.3 + beta * 0.004 * g.normal() + own * 0.4 * g.normal(size=n)
        step = drift * 0.7 / 26 + (beta * 0.009 * g.normal(size=(26, 1)) + own * 0.9 * g.normal(size=(26, n))) / np.sqrt(26)
        path = np.vstack([start, start + np.cumsum(step, 0)])
        path[-1] += boost[d]
        # the true low and high between steps, so that an order at a price fills at that price
        var = ((beta * 0.009) ** 2 + (own * 0.9) ** 2) / 26
        wide_ = lambda: np.sqrt((path[1:] - path[:-1]) ** 2 - 2 * var * np.log(g.random((26, n))))
        low, high = ((path[1:] + path[:-1] - wide_()) / 2).min(0), ((path[1:] + path[:-1] + wide_()) / 2).max(0)
        O[d], H[d], L[d], C[d] = (np.exp(z) for z in (path[0], high, low, path[-1]))
        log_c = path[-1]
        closes.append(C[d])
        if bounce and d > 80:
            old = np.array(closes[-52:])
            trend = (closes[-2] > old[-51:-1].mean(0)) & (old[-51:-1].mean(0) > np.array(closes[-62:-12]).mean(0))
            boost[d + 1:d + 6, (L[d] <= L[d - 1]) & trend] += bounce / 5
    index, cols = pd.bdate_range("2009-06-01", periods=days), [f"S{k:03d}" for k in range(n)]
    C = pd.DataFrame(C, index, cols)
    R = C.pct_change()
    P = {"C": C, "V": pd.DataFrame(g.lognormal(15, 0.3, (days, n)), index, cols), "R": R, "J": pd.DataFrame(1.0, index, cols)}
    wide = pd.DataFrame(g.choice(["A", "B", "C"], (len(index[300::20]), n), p=[0.3, 0.2, 0.5]), index[300::20], cols)
    return P, [O, H, L], wide


# 1. a random walk has no good entry: no arm may show an edge, whatever the drift
got = {}
for s in range(24):
    t = e.features(*paths(s, drift=0.0008 if s % 2 else -0.0004), set())
    for k, r in e.run(t)[0].items():
        got.setdefault(k, []).append((r["edge"], r["t"]))
for k, v in got.items():
    m = np.array(v)
    check(f"random walk, {k}: no edge", abs(m[:, 0].mean()) < 3 * m[:, 0].std(ddof=1) / np.sqrt(len(m)) + 0.02 and (m[:, 1] >= 2.4).mean() <= 0.09,
          f"{m[:, 0].mean():+.3f}, t spread {m[:, 1].std():.2f}, over 2.4 {100 * (m[:, 1] >= 2.4).mean():.0f}%")

# 2. a planted bounce after a touch in an uptrend is found, and only where it was planted
t = e.features(*paths(77, bounce=0.01), set())
r = e.run(t)[0]
check("a planted 1 point bounce is found by level+trend", r["level+trend"]["edge"] > 0.5 and r["level+trend"]["t"] > 2.4, f"{r['level+trend']['edge']:+.2f}, t {r['level+trend']['t']:.1f}")

# 3. nothing later can change a decision
P, ohl, wide = paths(5)
base = e.features(P, ohl, wide, set())
cut, g = 700, np.random.default_rng(1)
Q = {k: v.copy() for k, v in P.items()}
for k in ("C", "V", "R"):
    Q[k].iloc[cut:] = Q[k].iloc[cut:].to_numpy() * g.uniform(0.5, 2, Q[k].iloc[cut:].shape)
alt = [x.copy() for x in ohl]
for x in alt:
    x[cut:] *= g.uniform(0.5, 2, x[cut:].shape)
late = wide.copy()
late.loc[late.index >= P["C"].index[cut + 1]] = "A"
other = e.features(Q, alt, late, set())
same = all(np.array_equal(base[k][:cut + 1], other[k][:cut + 1], equal_nan=True) for k in ("trend", "up_market", "grade_A", "level"))
check("list, trend, market, letter and level for a day do not use that day", same)
a, c = e.arms(base), e.arms(other)
check("and no trade before the cut moves", all(np.array_equal(a[k][0][:cut], c[k][0][:cut]) for k in a))

# 4. splits: a two-for-one split must not look like a touch
P, ohl, wide = paths(6)
t0 = e.arms(e.features(P, ohl, wide, set()))["level"][0]
Q = {k: v.copy() for k, v in P.items()}
Q["C"].iloc[600:, 3] /= 2
Q["V"].iloc[600:, 3] *= 2
Q["J"].iloc[600, 3] = 2.0
alt = [x.copy() for x in ohl]
for x in alt:
    x[600:, 3] /= 2
check("a split changes no trade", np.array_equal(t0, e.arms(e.features(Q, alt, wide, set()))["level"][0]))

print(f"\n{sum(done)} of {len(done)} checks pass")
raise SystemExit(0 if all(done) else 1)
