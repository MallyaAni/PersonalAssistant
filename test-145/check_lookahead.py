#!/usr/bin/env python3
"""Scramble everything dated after a signal on the real archive; the signal must not move.

  python3 check_lookahead.py --archive DIR --sic cik_ticker.csv
"""
import argparse
import warnings

import numpy as np

import build_archive as b

warnings.filterwarnings("ignore")
a = argparse.ArgumentParser()
a.add_argument("--archive", required=True)
a.add_argument("--sic", required=True)
a = a.parse_args()
rng = np.random.default_rng(145)
reports = b.read_reports(a.archive)
P = b.read_prices(a.archive, set(reports.symbol))
world = b.prepare(P, reports, a.sic)
index, good = P["C"].index, True
for n in (3, 30, 47, 64):
    i = b.grid(index)[n]
    base = b.signals_at(i, *world)
    Q, r = {k: P[k].copy() for k in ("C", "V", "R", "J")}, reports.copy()
    for k in ("C", "V"):                    # the entry close itself only decides whether the stock traded
        x = Q[k].iloc[i + 1:]
        Q[k].iloc[i + 1:] = x.to_numpy() * rng.uniform(0.2, 5, x.shape)
    Q["R"].iloc[i:] = Q["R"].iloc[i:].to_numpy() * -2
    Q["J"].iloc[i:] = 3.0
    late = (r.known > index[i - 1]).to_numpy()
    for c in ("revenues", "op_income", "net_income", "assets", "eps_basic"):
        r.loc[late, c] = r.loc[late, c] * rng.uniform(-3, 3, late.sum())
    same = base.equals(b.signals_at(i, *b.prepare(Q, r, a.sic)))
    good &= same
    print(index[i].date(), f"{len(base)} stocks, {int(late.sum())} later filings scrambled, signals identical: {same}")
raise SystemExit(0 if good else 1)
