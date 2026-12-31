#!/usr/bin/env python3
"""Test #162, part A computed a second way. Uses nothing from market_dial.py.   python3 recheck.py"""
import numpy as np
import pandas as pd

q = pd.read_csv("qqq.csv.gz", parse_dates=["day"]).set_index("day").total
rate = pd.read_csv("bills.csv")
rate = pd.Series(rate.rate.to_numpy() / 25200, pd.PeriodIndex(rate.month, freq="M"))
bill = pd.Series([rate.get(p, rate.iloc[-1]) for p in q.index.to_period("M")], q.index)
price = (1 + q).cumprod()
gap = price / price.rolling(200).mean() - 1

# walk through the days with a cash book instead of arrays: a trade order given at one close is filled at the next one
state, order, own, held, value, path, first = None, None, None, [], 1.0, [], None
for day in q.index:
    r, b = q[day], bill[day]
    if own is not None and day >= pd.Timestamp("2000-01-01"):
        first = first or day
        paid = 0.0010 * abs(own - held[-1]) if held else 0.0
        value *= 1 + b + own * (r - b) - paid - max(own - 1, 0) * 0.015 / 252
        held.append(own)
        path.append((day, value))
    if order is not None:
        own = order                                                           # filled at today's close, earns from tomorrow
    g = gap[day]
    if np.isfinite(g):
        state = "up" if g > 0.01 else "down" if g < -0.01 else state or ("up" if g > 0 else "down")
        order = 1.5 if state == "up" else 0.5
v = pd.Series(dict(path))
m = q[v.index]
b = bill[v.index]
a = pd.Series(held, v.index)
years = len(v) / 252
print(f"{first.date()} to {v.index[-1].date()}: rule {100 * (v.iloc[-1] ** (1 / years) - 1):.1f}% a year, holding {100 * ((1 + m).prod() ** (1 / years) - 1):.1f}%, one dollar became {v.iloc[-1]:.1f} and {(1 + m).prod():.1f}")
r = v.pct_change().fillna(v.iloc[0] - 1)
for x, y in ((2000, 2008), (2009, 2017), (2018, 2026)):
    k = (v.index.year >= x) & (v.index.year <= y)
    print(f"  {x} to {y}: rule {100 * ((1 + r[k]).prod() ** (252 / k.sum()) - 1):.1f}%, holding {100 * ((1 + m[k]).prod() ** (252 / k.sum()) - 1):.1f}%")
print("  deepest fall: rule %.0f%%, holding %.0f%%" % tuple(100 * (1 - (c / c.cummax()).min()) for c in (v, (1 + m).cumprod())))

# every possible shift instead of a sample, and the usual regression with an allowance for overlap
x, y, o = (m - b).to_numpy(), (r - b).to_numpy(), a.to_numpy()
n = len(o)
every = np.array([np.log1p(b.to_numpy() + s * x - np.clip(s - 1, 0, None) * 0.015 / 252 - 0.001 * np.abs(np.diff(np.concatenate([s[:1], s])))).sum() for s in (np.roll(o, k) for k in range(250, n - 250))])
print(f"  above {100 * (every < np.log1p(r).sum()).mean():.1f}% of all {len(every)} shifts")
beta = np.cov(y, x)[0, 1] / x.var(ddof=1)
e = y - beta * x
c = e - e.mean()
var = (c @ c + 2 * sum((1 - k / 61) * (c[k:] @ c[:-k]) for k in range(1, 61))) / n
print(f"  beyond its market exposure of {beta:.2f}: {25200 * e.mean():+.1f}% a year, t {e.mean() / (var / n) ** 0.5:.1f}")
