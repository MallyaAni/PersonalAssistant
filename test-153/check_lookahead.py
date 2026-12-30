#!/usr/bin/env python3
"""Scramble everything from a cut date on in the real archive; earlier decisions must not move.

  python3 check_lookahead.py --archive DIR --sic cik_ticker.csv
"""
import argparse
import warnings

import numpy as np

import shared_risk as s

warnings.filterwarnings("ignore")
a = argparse.ArgumentParser()
a.add_argument("--archive", required=True)
a.add_argument("--sic", required=True)
a = a.parse_args()
P, firms, banned = s.e.tables(a.archive, a.sic)
rng = np.random.default_rng(153)
w0 = s.prepare(P, firms, banned)
base, good = s.plans_b(w0), True
print("decisions sha256", s.fingerprint(base))
for n in (20, 70):
    i = w0["g"][n]
    Q = {k: P[k].copy() for k in ("C", "V", "R", "J")}
    for k in ("C", "V", "R"):
        x = Q[k].iloc[i:]
        Q[k].iloc[i:] = x.to_numpy() * rng.uniform(0.3, 3, x.shape) * (-1 if k == "R" else 1)
    other = s.plans_b(s.prepare(Q, firms, banned))
    same = all(np.array_equal(u[1], v[1]) and all(np.allclose(u[j], v[j], atol=1e-12) for j in (2, 3, 4))
               for label in base for u, v in zip(base[label][:n + 1], other[label][:n + 1]))
    good &= same
    print(f"cut at {w0['index'][i].date()}: {n + 1} earlier dates identical: {same}")
raise SystemExit(0 if good else 1)
