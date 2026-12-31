#!/usr/bin/env python3
"""Would the dial have helped a book of two jumpy stocks? Old years only. Needs the two price tables of Test #155, which are not in the repository.

  python3 two_stocks.py bars-old.npz bars-design.npz | tee two-stocks.txt

Every book: two names drawn at random from the jumpiest third of the list, equal money, held two years. With the dial half of the book is sold at the close after the whole
list fell more than 1% below its 200-day average and bought back the same way. 0.10% on what is traded. The first table holds only companies that lived to 2017.
"""
import sys

import numpy as np
import pandas as pd


def study(path, start, stop, title, books=3000, hold=504, seed=164):
    z, rng = np.load(path), np.random.default_rng(seed)
    days, R = z["days"].astype(str), z["total"].astype(float)
    R[:, z["lookalike"]] = np.nan
    x = np.log1p(np.clip(np.nan_to_num(R), -0.95, 20))
    after = np.vstack([x[1:], np.zeros((1, x.shape[1]))])
    for i, j in zip(*np.where((np.abs(x) > 0.35) & (np.abs(x + after) < 0.3 * np.abs(x)))):
        if i + 1 < len(R):
            R[i + 1, j], R[i, j] = np.expm1(x[i, j] + x[i + 1, j]), 0.0
    swing = pd.DataFrame(np.log1p(np.clip(R, -0.95, 3))).rolling(60, min_periods=50).std().to_numpy()
    on = (pd.DataFrame(z["c"].astype(float) * z["v"]).rolling(20, min_periods=15).median().to_numpy() >= 20e6) & np.isfinite(swing) & np.isfinite(R)
    with np.errstate(all="ignore"):
        market = np.nan_to_num(np.nanmean(np.where(on, np.clip(R, -0.5, 0.5), np.nan), axis=1))
    level = pd.Series(np.cumprod(1 + market))
    gap = level / level.rolling(200).mean() - 1
    state = pd.Series(np.where(gap > 0.01, 1.0, np.where(gap < -0.01, 0.0, np.nan))).ffill().shift(2).to_numpy()
    a, b = np.searchsorted(days, start), np.searchsorted(days, stop, side="right") - 1
    out = []
    for _ in range(books):
        i = int(rng.integers(a, b - hold))
        names = np.where(on[i])[0]
        if len(names) < 150 or np.isnan(state[i]):
            continue
        wild = names[swing[i][names] >= np.quantile(swing[i][names], 2 / 3)]
        r = np.nan_to_num(np.clip(R[i + 2:i + 2 + hold][:, rng.choice(wild, 2, replace=False)], -0.95, 3)).mean(axis=1)
        own = np.where(state[i + 2:i + 2 + hold] == 0, 0.5, 1.0)
        with_dial = own * r - 0.001 * np.abs(np.diff(np.concatenate([[1.0], own])))
        fall = lambda q: 100 * (1 - (np.cumprod(1 + q) / np.maximum.accumulate(np.concatenate([[1.0], np.cumprod(1 + q)]))[1:]).min())      # noqa: E731
        out.append((100 * (np.prod(1 + r) ** (252 / hold) - 1), 100 * (np.prod(1 + with_dial) ** (252 / hold) - 1), fall(r), fall(with_dial), i < (a + b) / 2))
    q = np.array(out, float)
    for name, k in (("whole", q[:, 4] >= 0), ("first half", q[:, 4] == 1), ("second half", q[:, 4] == 0)):
        v = q[k]
        print(f"{title}, {name:11s}: {len(v)} books | left alone {v[:, 0].mean():+.1f}% a year, middle fall {np.median(v[:, 2]):.0f}% | with the dial {v[:, 1].mean():+.1f}%, middle fall {np.median(v[:, 3]):.0f}% | dial ahead in {100 * (v[:, 1] > v[:, 0]).mean():.0f}%")


if __name__ == "__main__":
    study(sys.argv[1], "2001-01-01", "2009-12-31", "2001 to 2009")
    study(sys.argv[2], "2010-02-01", "2017-03-31", "2010 to 2017")
