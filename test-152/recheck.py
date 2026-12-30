#!/usr/bin/env python3
"""Second calculation of Test #152's first two arms and the plain level rule, stock by stock. Shares only the price readers.

  python3 recheck.py --archive DIR
"""
import argparse
import warnings

import numpy as np
import pandas as pd

import entries as e

warnings.filterwarnings("ignore")
a = argparse.ArgumentParser()
a.add_argument("--archive", required=True)
a = a.parse_args()
reports = e.b.read_reports(a.archive)
P = e.b.read_prices(a.archive, set(reports.symbol))
O, H, L = (pd.DataFrame(x, P["C"].index, P["C"].columns) for x in e.read_ohl(a.archive, P["C"]))
banned = {w for line in open(f"{e.HERE}/../test-145/graded_names.txt") if not line.startswith("#") for w in line.split()}
days = P["C"].index
lr_all = np.log(1 + P["R"].clip(lower=-0.99))
mk = lr_all.where(P["C"].shift(1) >= 5).median(axis=1).fillna(0)
rows = []
for name in P["C"].columns:
    if name in banned:
        continue
    d = pd.DataFrame({"o": O[name], "h": H[name], "l": L[name], "c": P["C"][name], "v": P["V"][name], "j": P["J"][name], "r": lr_all[name]})
    split = d.j.fillna(1).cumprod()
    for c in "ohlc":
        d[c + "a"] = d[c] * split
    ma = d.ca.rolling(50, min_periods=45).mean()
    money = (d.c * d.v).rolling(20, min_periods=15).median().shift(1)
    fine = (d.l > 0) & (d.l <= d.o * 1.0001) & (d.o <= d.h * 1.0001) & (d.l <= d.c * 1.0001) & (d.c <= d.h * 1.0001) & (d.h < 2 * d.l)
    d["listed"] = (d.c.shift(1) >= 5) & (money >= 20e6) & (d.r.notna().rolling(120).sum().shift(1) >= 100) & fine & d.la.shift(1).notna() & ma.shift(11).notna()
    if not d.listed.any():
        continue
    r = d.r.fillna(0)
    undone = (r.abs() > 0.35) & ((r + r.shift(-1).fillna(0)).abs() < 0.3 * r.abs())
    good = r.mask(undone, 0.0)
    good[undone.shift(1, fill_value=False)] = (r + r.shift(1).fillna(0))[undone.shift(1, fill_value=False)]
    x = r.where(d.r.notna(), 0.0).clip(-0.7, 0.7)
    cov = (x * mk).rolling(120).mean() - x.rolling(120).mean() * mk.rolling(120).mean()
    d["beta"] = (cov / mk.rolling(120).var()).shift(1).clip(0, 3).fillna(1.0)
    d["later"] = good[::-1].rolling(5).sum()[::-1].shift(-1)
    level = d.la.shift(1)
    d["touch"] = d.listed & (d.la <= level)
    d["trend"] = (d.ca.shift(1) > ma.shift(1)) & (ma.shift(1) > ma.shift(11))
    d["hold"] = d.touch & (d.ca > level) & (d.ca > (d.ha + d.la + d.ca) / 3)
    d["from_open"] = 100 * (d.ca / d.oa * np.exp(d.later) - 1)
    d["from_level"] = 100 * (d.ca / np.minimum(d.oa, level) * np.exp(d.later) - 1)
    gap = np.log(d.oa.shift(-1) / d.ca)
    d["from_next"] = 100 * (np.exp(d.later - gap.where(gap.abs() < 0.5, 0.0).fillna(0)) - 1)
    d["later"] = 100 * (np.exp(d.later) - 1)
    rows.append(d.loc[d.listed, ["touch", "trend", "hold", "beta", "later", "from_open", "from_level", "from_next"]])
x = pd.concat(rows).rename_axis("day").reset_index()
x = x[(x.day >= "2010-01-04") & (x.day <= days[len(days) - 22])]
g = x.groupby("day")
x["list_later"], x["list_next"] = g.later.transform("mean"), g.from_next.transform("mean")
for name, on, col, base, market in (("level", x.touch, "from_level", "from_open", "list_later"),
                                    ("level+trend", x.touch & x.trend, "from_level", "from_open", "list_later"),
                                    ("level+trend+reclaim", x.hold & x.trend, "from_next", "from_next", "list_next")):
    arm = (x[col] - x.beta * x[market]).fillna(0).where(on, 0.0).groupby(x.day).mean()
    ref = (x[base] - x.beta * x[market]).fillna(0).groupby(x.day).mean()
    share = on.mean()
    m, t = e.corrected((arm - share * ref) / share)
    print(f"{name:22s} {int(on.sum())} trades, {arm.size} days, edge {m:+.4f}, t {t:+.2f}")
