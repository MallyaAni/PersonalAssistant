#!/usr/bin/env python3
"""The main tables of analysis.md from files in this repository. Old years only (August 2011 to February 2017), so nothing here can leak into the unseen ones.

  python3 explore.py                 known by year, overlap, order by year and market state, the six groups
  python3 explore.py --importance    also what the learned grade leans on (some minutes)

Order: rank correlation on one date with the next 20 sessions per unit of swing. analysis.md also uses clean returns, which need price files outside the repository, so
levels differ. Please keep it to old years: a return after February 2017 that has been looked at is spent for the test.
"""
import argparse
import os

import figures as fg
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def t_value(v, step=4):
    """Average t of the series of windows that do not overlap."""
    parts = [x[np.isfinite(x)] for x in (v[k::step] for k in range(step))]
    return float(np.mean([x.mean() / (x.std(ddof=1) / len(x) ** 0.5) for x in parts if len(x) > 3]))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--importance", action="store_true")
    a = a.parse_args()
    one, two = np.load(os.path.join(HERE, "rows-old-1.npz")), np.load(os.path.join(HERE, "rows-old-2.npz"))
    X = np.hstack([one["ranks"], two["ranks"]])
    X, y, at, day = np.where(X == -128, np.nan, X / 250.0), one["y"] / 2e4, one["at"].astype(int), one["made"].astype(str)
    year, up = np.array([d[:4] for d in day]), one["state"][:, 0] > 0
    where = [np.where(at == k)[0] for k in range(len(day))]

    def order(v):
        out = np.full(len(day), np.nan)
        for k, s in enumerate(where):
            ok = np.isfinite(v[s])
            if ok.sum() >= 60:
                out[k] = np.corrcoef(pd.Series(v[s][ok]).rank(), pd.Series(y[s][ok]).rank())[0, 1]
        return out
    print(f"{len(y)} company-weeks, {len(day)} dates {day[0]} to {day[-1]}")
    noise = order(np.random.default_rng(0).normal(size=len(y)))
    print(f"yardstick, random numbers: order {noise.mean():+.3f} (t {t_value(noise):+.1f})\n")
    print(f"{'':15s} known 2012 2013 2016 | order    t  | to 2014 from 2015 | 2012  2013  2014  2015  2016 | above and below the 200-day average")

    def line(name, v):
        o, k = order(v), np.isfinite(v)
        print(f"{name:15s} " + " ".join(f"{k[np.isin(at, np.where(year == q)[0])].mean():5.0%}" for q in ("2012", "2013", "2016")) +
              f" | {np.nanmean(o):+.3f} {t_value(o):+5.1f} | {np.nanmean(o[year < '2015']):+.3f}  {np.nanmean(o[year >= '2015']):+.3f}  | " +
              " ".join(f"{np.nanmean(o[year == q]):+.2f}" for q in ("2012", "2013", "2014", "2015", "2016")) + f" | {np.nanmean(o[up]):+.3f} {np.nanmean(o[~up]):+.3f}")
    for j, name in enumerate(fg.INPUTS):
        line(name, X[:, j])
    G = np.vstack([fg.groups(X[s]) for s in where])                          # rows come sorted by date
    G = pd.DataFrame(G, columns=list(fg.GROUPS)).groupby(at).rank(pct=True) - 0.5
    print()
    for name in fg.GROUPS:
        line(name, G[name].to_numpy())
    line("simple grade", G.fillna(0).sum(axis=1).to_numpy())
    C = pd.DataFrame(X[::5], columns=fg.INPUTS).corr()
    print("\ninputs that overlap by 0.6 or more:", ", ".join(f"{a}/{b} {C.loc[a, b]:+.2f}" for i, a in enumerate(fg.INPUTS) for b in fg.INPUTS[i + 1:] if abs(C.loc[a, b]) >= 0.6))
    if a.importance:
        import grade_model as gm
        old = gm.past_rows(os.path.join(HERE, "rows-old"))
        rng, base, lost = np.random.default_rng(0), np.full(len(y), np.nan), {k: np.full(len(y), np.nan) for k in fg.INPUTS}
        for q in ("2013", "2014", "2015", "2016", "2017"):
            model, new = gm.fit([old], f"{int(q) - 1}-11-26")["predict"], [s for k, s in enumerate(where) if year[k] == q]
            for s in new:
                base[s] = model(old["X"][s])
                for j, name in enumerate(fg.INPUTS):
                    Z = old["X"][s].copy()
                    Z[:, j] = rng.permutation(Z[:, j])
                    lost[name][s] = model(Z)
        full = order(base)
        print(f"\nlearned grade, always predicting ahead from 2013: order {np.nanmean(full):+.3f} (t {t_value(full[year >= '2013']):+.1f}). Order lost when one input is shuffled:")
        for name, v in sorted(((k, full - order(v)) for k, v in lost.items()), key=lambda z: -np.nanmean(z[1])):
            print(f"  {name:15s} {np.nanmean(v):+.4f} (t {t_value(v[year >= '2013']):+.1f})")


if __name__ == "__main__":
    main()
