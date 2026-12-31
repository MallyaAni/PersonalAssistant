#!/usr/bin/env python3
"""Test #168 again with separate code: is the turn of the month alive after 2008, and what did the extra earn? Nothing is taken from turn_of_month.py. python3 recheck.py [results.json]"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
at = lambda *p: os.path.join(HERE, "..", *p)                                 # noqa: E731
d = pd.read_csv(at("test-163", "world.csv.gz"), parse_dates=["day"])
q = pd.read_csv(at("test-162", "qqq.csv.gz"), parse_dates=["day"], index_col="day").total
bills = pd.read_csv(at("test-162", "bills.csv"), index_col=0).rate
gone = {"SPY", "QQQ", "TQQQ"}


def flags(days):
    month = days.to_series().dt.to_period("M")
    g = month.groupby(month)
    front, size = g.cumcount() + 1, g.transform("size")
    own = (front <= 3) | (size - front < 2)
    return own & ~((month == month.iloc[-1]) & (front > 3))


gaps, errors, frames = {}, [], {}
for n, x in d[~d.name.isin(gone)].groupby("name"):
    s = x[x.day <= "2026-12-18"].set_index("day").close
    r = s.pct_change()
    lg = np.log1p(r)
    for day in lg.index[lg.abs() > 0.20]:                                    # a jump beyond 20% that the next day undoes is a bad print
        k = lg.index.get_loc(day)
        if k + 1 < len(lg) and abs(lg.iloc[k] + lg.iloc[k + 1]) < 0.3 * abs(lg.iloc[k]):
            r.iloc[k + 1], r.iloc[k] = np.expm1(lg.iloc[k] + lg.iloc[k + 1]), 0.0
    hole = np.where(r.index.to_series().diff().dt.days > 30)[0]
    r = r.iloc[hole[-1]:] if len(hole) else r
    z = r.fillna(0) / r.fillna(0).rolling(60).std().shift(1)
    t = pd.DataFrame({"r": r.fillna(0), "z": z, "own": flags(r.index)}).loc["2009":]
    a, b = t[t.own].z, t[~t.own].z
    gaps[n] = a.mean() - b.mean()
    e = np.where(t.own, (t.z - a.mean()) / len(a), -(t.z - b.mean()) / len(b))
    errors.append(pd.Series(e, t.index).groupby(t.index.to_period("M")).sum())
    frames[n] = t
g = pd.Series(gaps)
print(f"abroad after 2008: {g.mean():+.4f} swings a day, t {g.mean() / np.sqrt((pd.concat(errors, axis=1).fillna(0).mean(axis=1) ** 2).sum()):+.2f}, right in {(g > 0).sum()} of {len(g)}")
days = sorted(set().union(*[f.index for f in frames.values()], q.loc["2009":"2026-12-18"].index))
rate = pd.Series([bills.get(x.strftime("%Y-%m"), np.nan) for x in q.index], q.index).ffill() / 100 / 252
rate, core = (v.reindex(days).fillna(0) for v in (rate, q))
core = core - 0.0
total = core.copy()
for n, t in frames.items():
    own = t.own.astype(float).reindex(days).ffill().fillna(0) * 0.5 / len(frames)
    total += own * (t.r.reindex(days).fillna(0) - 0.015 / 252) - 0.0005 * own.diff().abs().fillna(own)
years = (days[-1] - days[0]).days / 365.25
grow = lambda r: 100 * (np.exp(np.log1p(r).sum() / years) - 1)               # noqa: E731
print(f"QQQ {grow(core):.2f}% a year, with the extra {grow(total):.2f}%, ahead {grow(total) - grow(core):+.2f}")
if len(sys.argv) > 1:
    v = json.load(open(sys.argv[1]))
    w = v["versions"]["extra in 14 markets abroad"]["whole"]
    print(f"in results.json: {v['abroad']['gap']:+.4f}, t {v['abroad']['t']:+.2f}, right in {v['abroad']['right']}; QQQ {w['hold']:.2f}%, with the extra {w['rule']:.2f}%, ahead {w['beyond_holding']:+.2f}")
