#!/usr/bin/env python3
"""Second calculation of Test #146: own code, own random baskets. Shares only the price reader.

  python3 recheck.py --archive DIR --sic cik_ticker.csv
"""
import argparse
import random
import warnings

import numpy as np

import equal_risk as e

warnings.filterwarnings("ignore")
a = argparse.ArgumentParser()
a.add_argument("--archive", required=True)
a.add_argument("--sic", required=True)
a = a.parse_args()
P, firms, banned = e.tables(a.archive, a.sic)
tick = [t for t in P["C"].columns]
C, V, R = (P[k].to_numpy(float) for k in ("C", "V", "R"))
firm = firms.firm.reindex(tick).tolist()
days = P["C"].index
R = np.where(np.isfinite(C), R, np.nan)
# a print that the next day undoes is not a return
clean = np.nan_to_num(R)
for j in range(clean.shape[1]):
    x = np.log(1 + np.clip(clean[:, j], -0.99, None))
    for t in np.where(np.abs(x) > 0.35)[0]:
        if t + 1 < len(x) and abs(x[t] + x[t + 1]) < 0.3 * abs(x[t]):
            x[t], x[t + 1] = 0.0, x[t] + x[t + 1]
    clean[:, j] = np.exp(x) - 1
growth = np.cumprod(1 + clean, axis=0)
grow_known = np.cumprod(1 + np.clip(np.nan_to_num(R), np.exp(-0.7) - 1, np.exp(0.7) - 1), axis=0)
first = int(np.searchsorted(days.to_numpy(), np.datetime64("2009-07-15")))
when = list(range(first, len(days) - 20, 20))


def look(t):
    """Swing for every stock with enough data, and the liquid list, from sessions before t."""
    lr = np.log(1 + R[t - 120:t])
    lr = np.clip(lr, -0.7, 0.7)
    swing, best = {}, {}
    for j in range(len(tick)):
        z = lr[:, j][np.isfinite(lr[:, j])]
        y = lr[60:, j][np.isfinite(lr[60:, j])]
        if len(z) < 100 or len(y) < 50 or not np.isfinite(C[t, j]) or y.std(ddof=1) <= 0:
            continue
        swing[j] = y.std(ddof=1)
        money = C[t - 20:t, j] * V[t - 20:t, j]
        money = np.median(money[np.isfinite(money)]) if np.isfinite(money).any() else 0
        if np.isfinite(C[t - 1, j]) and C[t - 1, j] >= 5 and money >= 20e6 and tick[j] not in banned:
            if firm[j] not in best or money > best[firm[j]][0]:
                best[firm[j]] = (money, j)
    return swing, sorted(j for _, j in best.values())


random.seed(20261229)
seen = [look(t) for t in when]
hold, risk = [], []
for k, t in enumerate(when):
    h, r = [], []
    for _ in range(600):
        back = random.randint(0, min(12, k))
        pool = seen[k - back][1]
        pick = random.sample(pool, 8)
        if any(j not in seen[k][0] for j in pick):
            pick = random.sample([j for j in pool if j in seen[k][0]], 8)
        s = when[k - back]
        w0 = np.array([grow_known[t - 1, j] / grow_known[s - 1, j] for j in pick])
        w0 /= w0.sum()
        w1 = np.array([1 / seen[k][0][j] for j in pick])
        w1 /= w1.sum()
        y = np.array([100 * (growth[t + 20, j] / growth[t, j] - 1) for j in pick])
        h.append(w0 @ y)
        r.append(w1 @ y - 0.10 * np.abs(w1 - w0).sum())
    hold.append(h)
    risk.append(r)
hold, risk = np.array(hold), np.array(risk)
worst = lambda x: np.sort(x.ravel())[:int(0.05 * x.size)].mean()
ratio = worst(risk) / worst(hold)
gen = np.random.default_rng(1)
extra = []
for _ in range(1500):
    d = gen.integers(0, len(hold), len(hold))
    extra.append(risk[d].mean() - hold[d].mean() * worst(risk[d]) / worst(hold[d]))
print(f"{len(when)} dates, 600 baskets each: hold {hold.mean():+.3f}, resized {risk.mean():+.3f}, bad windows {worst(hold):.2f} and "
      f"{worst(risk):.2f}, ratio {ratio:.3f}, extra {risk.mean() - hold.mean() * ratio:+.3f} "
      f"(95% {np.quantile(extra, 0.025):+.3f} to {np.quantile(extra, 0.975):+.3f})")
