#!/usr/bin/env python3
"""Scramble everything after a cut date on the real archive; earlier decisions must not move.

  python3 check_lookahead.py --archive DIR --sic cik_ticker.csv
"""
import argparse
import warnings

import numpy as np

import equal_risk as e

warnings.filterwarnings("ignore")
a = argparse.ArgumentParser()
a.add_argument("--archive", required=True)
a.add_argument("--sic", required=True)
a = a.parse_args()
P, firms, banned = e.tables(a.archive, a.sic)
rng = np.random.default_rng(146)
base, index, good = e.plans(P, firms, banned), P["C"].index, True
print("decisions sha256", e.fingerprint(base))
g = e.grid(index)
for n in (10, 40, 80):
    i = g[n]
    Q = {k: P[k].copy() for k in ("C", "V", "R", "J")}
    for k in ("C", "V", "R"):                  # from the entry session on; blanks stay blank
        x = Q[k].iloc[i:]
        Q[k].iloc[i:] = x.to_numpy() * rng.uniform(0.3, 3, x.shape) * (-1 if k == "R" else 1)
    other = e.plans(Q, firms, banned)
    same = all(np.array_equal(u[1], v[1]) and np.allclose(u[2], v[2], atol=1e-12) and np.allclose(u[3], v[3], atol=1e-12)
               for label in base for u, v in zip(base[label][:n + 1], other[label][:n + 1]))
    moved = not np.array_equal(base["main"][n + 5][3], other["main"][n + 5][3])
    good &= same and moved
    print(f"cut at {index[i].date()}: {n + 1} earlier dates identical: {same}; later dates do change: {moved}")
raise SystemExit(0 if good else 1)
