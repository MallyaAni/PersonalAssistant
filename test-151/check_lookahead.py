#!/usr/bin/env python3
"""Scramble everything dated after a letter on the real archive; the letter must not move.

  python3 check_lookahead.py --archive DIR --sic cik_ticker.csv
"""
import argparse
import warnings

import numpy as np

import grade_changes as g

warnings.filterwarnings("ignore")
a = argparse.ArgumentParser()
a.add_argument("--archive", required=True)
a.add_argument("--sic", required=True)
a = a.parse_args()
b, rng = g.b, np.random.default_rng(151)
reports = b.read_reports(a.archive)
P = b.read_prices(a.archive, set(reports.symbol))
world, qs = b.prepare(P, reports, a.sic), g.quarters(reports)
index, good = P["C"].index, True
for n in (5, 35, 62):
    i = b.grid(index)[n]
    base = g.letters_at(i, world, qs)
    Q, r = {k: P[k].copy() for k in ("C", "V", "R", "J")}, reports.copy()
    for k in ("C", "V"):
        x = Q[k].iloc[i + 1:]
        Q[k].iloc[i + 1:] = x.to_numpy() * rng.uniform(0.2, 5, x.shape)
    Q["R"].iloc[i:] = Q["R"].iloc[i:].to_numpy() * -2
    Q["J"].iloc[i:] = 3.0
    late = (r.known > index[i - 1]).to_numpy()
    for c in ("revenues", "op_income", "net_income", "assets", "eps_basic"):
        r.loc[late, c] = r.loc[late, c] * rng.uniform(-3, 3, late.sum())
    same = base.equals(g.letters_at(i, b.prepare(Q, r, a.sic), g.quarters(r)))
    good &= same
    print(index[i].date(), f"{len(base)} letters, {int(late.sum())} later filings scrambled, identical: {same}")
raise SystemExit(0 if good else 1)
