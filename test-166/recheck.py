#!/usr/bin/env python3
"""Test #166 worked out again with separately written code, from the stored value percentiles and raw returns. Shares no function with flips.py.

  python3 recheck.py --value value-old.npz --bars bars.npz
"""
import argparse

import numpy as np
import pandas as pd

LINE = 70


def t_value(x, day, lag):
    """Average over its error: daily sums of what is left over, with windows that overlap."""
    r = pd.Series(x - x.mean()).groupby(day).sum()
    r = r.reindex(range(int(min(day)), int(max(day)) + 1), fill_value=0.0).to_numpy()
    v = r @ r
    for k in range(1, lag + 1):
        v += 2 * (1 - k / (lag + 1)) * (r[k:] @ r[:-k])
    return x.mean() / (np.sqrt(max(v, 0.25 * (r @ r))) / len(x))


def flips_daily(value):
    """Day by day through each company's own line of percentiles."""
    out = []
    for name in value.columns:
        s = value[name]
        last_cross = -99
        for t in range(1, len(s)):
            a, b = s.iat[t - 1], s.iat[t]
            if np.isnan(a) or np.isnan(b) or (a >= LINE) == (b >= LINE):
                continue
            seen = s.iloc[max(0, t - 10):t].notna().sum()
            if t >= 10 and t - last_cross > 10 and seen >= 8:
                out.append((t, name, 1 if b >= LINE else -1))
            last_cross = t
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--value", required=True)
    p.add_argument("--bars", required=True)
    x = p.parse_args()
    z, v = np.load(x.bars), np.load(x.value)
    days = z["days"].astype(str)
    R = pd.DataFrame(z["total"].astype(float), columns=z["names"].astype(str))
    lg = np.log1p(R.clip(-0.95, 20)).clip(-3, 1.4)
    fixed = lg.copy()                                                        # a jump beyond 35% that the next day takes back is a bad print
    nx = lg.shift(-1)
    bad = (lg.abs() > 0.35) & ((lg + nx).abs() < 0.3 * lg.abs())
    fixed = fixed.mask(bad, 0.0).where(~bad.shift(1, fill_value=False), lg + lg.shift(1)).fillna(0.0)
    swing = fixed.where(R.notna()).clip(-0.7, 0.7).rolling(60, min_periods=45).std()
    value = pd.DataFrame(v["value"].astype(float), columns=v["names"].astype(str)).reindex(columns=R.columns)
    value = value.where(R.notna() & swing.notna())
    full = value.notna().sum(axis=1) >= 100
    path, day1, day5, sw = fixed.cumsum().to_numpy(), fixed.to_numpy(), fixed.rolling(5).sum().to_numpy(), swing.to_numpy()
    where, V = {n: k for k, n in enumerate(R.columns)}, value.to_numpy()
    events = [(t, where[n], s) for t, n, s in flips_daily(value) if full[t]]
    crossed = {}
    above = V >= LINE
    for t in range(1, len(V)):
        both = np.isfinite(V[t]) & np.isfinite(V[t - 1])
        crossed[t] = set(np.where(both & (above[t] != above[t - 1]))[0])
    e = pd.DataFrame(events, columns=["t", "n", "side"]).sort_values(["t", "n"])
    print(f"{len(e)} flips, {(e.side > 0).sum()} up, {(e.side < 0).sum()} down, {days[e.t.min()]} to {days[e.t.max()]}")
    q = pd.read_csv("../test-162/qqq.csv.gz").set_index("day").total.reindex(days).fillna(0)
    qqq = np.log1p(q).cumsum().to_numpy()
    twins = []
    for t, g in e.groupby("t"):
        on = np.where(np.isfinite(V[t]))[0]
        rank = [pd.Series(c[t, on]).rank(method="first").to_numpy() / len(on) for c in (day1, day5, sw)]
        busy = set().union(*(crossed.get(u, set()) for u in range(max(1, t - 9), t + 1)))
        ok = np.array([k not in busy and abs(V[t, k] - LINE) > 5 for k in on])
        for n in g.n:
            j = int(np.where(on == n)[0][0])
            d = sum((r - r[j]) ** 2 for r in rank)
            d = np.where(ok & (on != n), d, np.inf)
            twins.append((on, on[np.argsort(d, kind="stable")[:10]]))
    for h in (1, 3, 5, 10, 20):
        rows = []
        for (t, n, s), (on, tw) in zip(e.itertuples(index=False), twins):
            if t + 1 + h >= len(path):
                continue
            f = lambda k: 100 * np.expm1(path[t + 1 + h, k] - path[t + 1, k])      # noqa: B023, E731
            rows.append((t, s, f(n), f(tw).mean(), f(on).mean(), 100 * np.expm1(qqq[t + 1 + h] - qqq[t + 1])))
        d = pd.DataFrame(rows, columns=["t", "s", "own", "twin", "list", "qqq"])
        up, dn = d[d.s > 0], d[d.s < 0]
        a, b = up.own - up.twin, dn.own - dn.twin
        u = pd.concat([(a - a.mean()) / len(a), -(b - b.mean()) / len(b)])
        r = u.groupby(d.t.loc[u.index]).sum().reindex(range(int(d.t.min()), int(d.t.max()) + 1), fill_value=0.0).to_numpy()
        w = r @ r + 2 * sum((1 - k / (h + 2)) * (r[k:] @ r[:-k]) for k in range(1, h + 2))
        gap, net, nq = a.mean() - b.mean(), up.own - up.list - 0.20, up.own - up.qqq - 0.20
        print(f"{h:2d} sessions: up less down {gap:+.2f} (t {gap / np.sqrt(max(w, 0.25 * (r @ r))):+.1f}); an up-flip after costs against the list {net.mean():+.2f} (t {t_value(net.to_numpy(), up.t.to_numpy(), h + 1):+.1f}), "
              f"against QQQ {nq.mean():+.2f} (t {t_value(nq.to_numpy(), up.t.to_numpy(), h + 1):+.1f})")


if __name__ == "__main__":
    main()
