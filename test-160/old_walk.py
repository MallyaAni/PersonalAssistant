#!/usr/bin/env python3
"""Test #160: the locked code walked through the old years, January 2013 to February 2017, always predicting ahead. This is what the design was chosen on.

  python3 old_walk.py --bars bars-2010-2017.npz        the price file of Tests #155 and #158; everything else is in the repository

It ends with a check on companies the system never graded: what happens to a grade's measured order when its board is picked knowing who won.
"""
import argparse
import os

import grade_model as gm
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def hindsight(w, S, boards=60):
    """The order a grade shows among fifty companies, picked at random or picked by what they went on to earn."""
    path, listed = np.cumsum(w["log"], axis=0), np.concatenate([d["list"] for d in S])
    there = np.where(np.bincount(listed, minlength=path.shape[1]) >= 0.7 * len(S))[0]          # listed most of the time
    gain = (path[S[-1]["i"]] - path[S[0]["i"]])[there]
    risen, calm = there[np.argsort(-gain)], there[np.argsort(np.median([w["x"]["swing"][d["i"]][there] for d in S[::20]], axis=0))][: len(there) // 3]
    rng = np.random.default_rng(160)
    draw = lambda x, n: rng.choice(x, n, replace=False)                      # noqa: E731
    ways = {"50 at random": lambda: draw(there, 50), "25 that rose most, 25 calm ones": lambda: np.union1d(risen[:25], draw(calm, 25)),
            "25 of the best fifth, 25 calm ones": lambda: np.union1d(draw(risen[: len(risen) // 5], 25), draw(calm, 25)),
            "25 of the best fifth, 25 at random": lambda: np.union1d(draw(risen[: len(risen) // 5], 25), draw(there, 25))}
    print(f"== order within a board of 50, {len(there)} companies to choose from, average of {boards} boards")
    for name, way in ways.items():
        found = {k: [] for k in ("full", "company", "price", "formula")}
        for _ in range(boards):
            board = way()
            for k in found:
                row = []
                for d in S:
                    m = np.isin(d["list"], board)
                    r = (path[d["i"] + 1 + gm.AHEAD] - path[d["i"] + 1])[d["list"][m]]
                    row.append(np.corrcoef(d["list_scores"][k][m].argsort(kind="stable").argsort(), r.argsort().argsort())[0, 1] if m.sum() >= 15 else np.nan)
                found[k].append(row)
        print(f"  {name:36s}", ", ".join(f"{k} {np.nanmean(v):+.3f} ({np.mean(np.nanmean(v, axis=1) < 0):.0%} of boards below zero)" for k, v in found.items()), flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--bars", required=True)
    x = a.parse_args()
    w = gm.bare(gm.pm.load(x.bars, os.path.join(HERE, "vix.csv")))
    q = np.load(os.path.join(HERE, "rows-old.npz"))
    L, first = gm.prepare(w, {k: q[k] for k in gm.COLUMNS}), "2013-01-02"
    prices = [gm.past_price_rows(os.path.join(HERE, "..", "test-158", f"rows-{y}.npz")) for y in ("2001-2009", "2010-2017")]
    prices[1] = {k: v[prices[1]["made"] < first] for k, v in prices[1].items()}        # from here on the walk makes its own rows
    kept = {}
    S = gm.scores([], prices, w, L, first, "2017-03-01", kept=kept)
    for scope in gm.SCOPES:
        print("==", scope)
        gm.show(gm.verdict(w, S, scope)[0])
    hindsight(w, S)
    for name, how in gm.WAYS:
        T = gm.scores([], prices, w, L, first, "2017-03-01", kept=kept, **how)
        print(f"company half, {name}:", {s: f"{m['net']:+.2f} (t {m['t']:+.1f})" for s in gm.SCOPES for m in [gm.pm.measure(gm.pm.series(w, gm.picks(T, "company", s)), "best")]}, flush=True)


if __name__ == "__main__":
    main()
