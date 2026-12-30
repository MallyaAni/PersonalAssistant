#!/usr/bin/env python3
"""Second calculation of stage 1 from the rows file. Shares no code with score.py.

  python3 recheck.py rows.csv.gz
"""
import collections
import csv
import gzip
import math
import sys

import numpy as np
from scipy.stats import rankdata

rows = collections.defaultdict(list)
for r in csv.DictReader(gzip.open(sys.argv[1], "rt")):
    rows[r["date"]].append(r)


def col(day, name):
    return np.array([float(r[name]) if r[name] not in ("", "nan") else math.nan for r in day])


def centred(x):
    q = rankdata(x)
    return q - q.mean()


def run(idea):
    held, net = {}, []
    for date in sorted(rows):
        day = rows[date]
        beta, vol, y = col(day, "beta"), col(day, "vol"), 100 * np.minimum(col(day, "ret20"), 1.0)
        q, _ = np.linalg.qr(np.c_[np.ones(len(day)), beta, vol, beta * vol])
        left = y - q @ (q.T @ y)
        if idea == "share count":
            x = col(day, "share_growth")
            ok = np.isfinite(x)
            heavy = rankdata(-x[ok]) <= 0.2 * ok.sum()
            w = np.where(heavy, -1 / heavy.sum(), 1 / (~heavy).sum())
        else:
            v = col(day, "value")
            p = col(day, "profit") if idea == "profitability" else v
            ok = np.isfinite(v) & np.isfinite(p)
            w = centred(p[ok])
            if idea == "profitability":
                c = centred(v[ok])
                w = w - c * (w @ c) / (c @ c)
                w = w - w.mean()
            w = 2 * w / np.abs(w).sum()
        now = dict(zip([r["ticker"] for r, k in zip(day, ok) if k], w))
        traded = sum(abs(now.get(t, 0) - held.get(t, 0)) for t in set(now) | set(held))
        held = now
        net.append(float(w @ left[ok]) - 0.10 * traded)
    return np.array(net)


for idea in ("value", "share count", "profitability"):
    n = run(idea)
    k = len(n)
    print(f"{idea:14s} {k} dates   after cost {n.mean():+.4f}   t {n.mean() / (n.std(ddof=1) / k ** 0.5):+.3f}   "
          f"halves {n[:k // 2].mean():+.3f} {n[k // 2:].mean():+.3f}")
