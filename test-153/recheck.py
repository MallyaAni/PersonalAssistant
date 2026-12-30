#!/usr/bin/env python3
"""Second calculation of Test #153, idea B, stage 1: own code, own random baskets. Shares only the price reader.

  python3 recheck.py --archive DIR --sic cik_ticker.csv
"""
import argparse
import os
import sys
import warnings

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "test-146"))
import equal_risk as e  # noqa: E402

warnings.filterwarnings("ignore")
a = argparse.ArgumentParser()
a.add_argument("--archive", required=True)
a.add_argument("--sic", required=True)
a = a.parse_args()
P, firms, banned = e.tables(a.archive, a.sic)
C, V, R = (P[k].to_numpy(float) for k in ("C", "V", "R"))
tick, firm = list(P["C"].columns), firms.firm.tolist()
lr = np.clip(np.log(1 + np.where(np.isfinite(C), R, np.nan)), -0.7, 0.7)
zero = np.nan_to_num(lr)
mk = np.nan_to_num(np.nanmedian(np.where(C >= 5, lr, np.nan), axis=1))
raw = np.log(1 + np.clip(np.nan_to_num(R), -0.99, None))
for j in range(raw.shape[1]):
    for t in np.where(np.abs(raw[:-1, j]) > 0.35)[0]:
        if abs(raw[t, j] + raw[t + 1, j]) < 0.3 * abs(raw[t, j]):
            raw[t, j], raw[t + 1, j] = 0.0, raw[t, j] + raw[t + 1, j]
true, known = np.cumsum(raw, 0), np.cumsum(zero, 0)
when = list(range(int(np.searchsorted(P["C"].index.to_numpy(), np.datetime64("2009-07-15"))), len(C) - 20, 20))


def look(t):
    w, z = lr[t - 120:t], lr[t - 60:t]
    ok = (np.isfinite(w).sum(0) >= 100) & (np.isfinite(z).sum(0) >= 50) & np.isfinite(C[t])
    swing = np.where(ok, np.nanstd(z, axis=0, ddof=1), np.nan)
    money = np.nanmedian(C[t - 20:t] * V[t - 20:t], axis=0)
    best = {}
    for j in np.where(ok & (C[t - 1] >= 5) & (money >= 20e6))[0]:
        if tick[j] not in banned and (firm[j] not in best or money[j] > money[best[firm[j]]]):
            best[firm[j]] = j
    return swing, np.array(sorted(best.values()))


def unmarket(t, cols):
    x, m = zero[t - 120:t][:, cols], mk[t - 120:t]
    b = np.array([np.cov(x[:, k], m)[0, 1] / m.var(ddof=1) for k in range(x.shape[1])])
    return x, x - np.outer(m, b)


rng, seen = np.random.default_rng(20261230), [look(t) for t in when]
hold, single, one = [], [], []
for k, t in enumerate(when):
    rows = []
    for back in rng.integers(0, min(12, k) + 1, 12):
        s = when[k - back]
        pool = np.array([j for j in seen[k - back][1] if np.isfinite(seen[k][0][j])])
        c = np.corrcoef(unmarket(s, pool)[1].T)
        for _ in range(12):
            first = rng.integers(len(pool))
            near = [j for j in np.argsort(-c[first]) if j != first][:4]
            rest = rng.choice([j for j in range(len(pool)) if j not in near and j != first], 3, replace=False)
            pick = pool[[first, *near, *rest]]
            w0 = np.exp(known[t - 1, pick] - known[s - 1, pick])
            w0 /= w0.sum()
            sw = seen[k][0][pick]
            x, left = unmarket(t, pick)
            link, corr = np.corrcoef(left.T), np.corrcoef(x.T)
            g = [[i] for i in range(8)]
            while len(g) > 1:
                pairs = [(np.mean([link[i, j] for i in g[p] for j in g[q]]), p, q) for p in range(len(g)) for q in range(p + 1, len(g))]
                v, p, q = max(pairs, key=lambda z: z[0])
                if v < 0.30:
                    break
                g[p] += g.pop(q)
            w1 = np.zeros(8)
            for m in g:
                inside = (1 / sw[m]) / (1 / sw[m]).sum()
                u = inside * sw[m]
                w1[m] = inside / np.sqrt(sum(u[i] * u[j] * corr[m[i], m[j]] for i in range(len(m)) for j in range(len(m))))
            w1 /= w1.sum()
            w2 = (1 / sw) / (1 / sw).sum()
            y = 100 * (np.exp(true[t + 20, pick] - true[t, pick]) - 1)
            rows.append((w0 @ y, w2 @ y - 0.1 * abs(w2 - w0).sum(), w1 @ y - 0.1 * abs(w1 - w0).sum()))
    h, q, o = np.array(rows).T
    hold.append(h), single.append(q), one.append(o)
hold, single, one = map(np.array, (hold, single, one))
bad = lambda x: np.sort(x.ravel())[:int(0.05 * x.size)].mean()
for name, ref in (("equal-risk sizes", single), ("holding", hold)):
    print(f"one bet against {name}: bad windows {bad(ref):.2f} and {bad(one):.2f}, ratio {bad(one) / bad(ref):.3f}, "
          f"extra {one.mean() - ref.mean() * bad(one) / bad(ref):+.3f}   ({one.size} baskets)")
