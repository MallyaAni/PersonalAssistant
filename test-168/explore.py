#!/usr/bin/env python3
"""Data analysis behind Test #168, only on days up to the end of 2008. Prints every setting tried. Rules: analysis-rules.md

  python3 explore.py > explored.txt
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("test-162", "test-163")]
import market_dial as m  # noqa: E402
from pull_world import MARKETS  # noqa: E402
from world_check import tidy  # noqa: E402

LAST = "2008-12-31"
COST, BORROW, YEAR = 0.05, 1.5, 252
BLOCKS = [(a, a + 18) for a in range(1885, 1998, 19)]


# ---------------------------------------------------------------- data, cut before anything is computed
def markets(last=LAST):
    """name -> (days, daily return above bills). Abroad price moves stand in for it, as in #163."""
    d, _, r, _ = m.old_market()
    out = {"US": (d, r)}
    raw = m.abroad(os.path.join(HERE, "..", "test-163", "world.csv.gz"))
    for n in (*MARKETS, "SPY"):
        days, close = raw[n]
        k = days <= last
        days, r = tidy(days[k], close[k])[:2]
        out[n] = (days, r - pd.Series(m.daily_bills(days)).bfill().to_numpy() if n == "SPY" else r)          # before 1999 the first known bill rate stands in
    d, _, r, b = m.qqq()
    k = d <= last
    out["QQQ"] = (d[k], (r - b)[k])
    assert all(v[0][-1] <= last and np.isfinite(v[1]).all() for v in out.values())
    return out


# ---------------------------------------------------------------- the days
def month_places(days):
    """Place of each session in its month: from the front 1, 2, ... and from the back -1, -2, ... An exchange calendar tells both beforehand."""
    month = np.array([d[:7] for d in days])
    s = pd.Series(np.arange(len(days))).groupby(month)
    front = (s.cumcount() + 1).to_numpy()
    back = front - s.transform("size").to_numpy() - 1
    return front, back


def turn(days, before, after):
    front, back = month_places(days)
    out = (back >= -before) | (front <= after)
    out[pd.Series([d[:7] for d in days]).eq(days[-1][:7]).to_numpy() & (front > after)] = False        # the month still running
    return out


def before_holiday(days):
    """The session before a closed weekday. Closures of more than a week are no holidays."""
    d = pd.to_datetime(days)
    out = np.zeros(len(d), bool)
    gap = (d[1:] - d[:-1]).days
    for i in np.where((gap > 1) & (gap <= 7))[0]:
        between = pd.date_range(d[i], d[i + 1])[1:-1]
        out[i] = any(x.weekday() < 5 for x in between)
    return out


def pullback(r, low, hold, wait=0):
    """Days owned after a close that is the lowest of `low` closes and above the 200-day average, and the days to compare with (yesterday's close above the average)."""
    level = pd.Series(np.cumprod(1 + r))
    up = (level > level.rolling(200).mean()).to_numpy()
    hit = (level <= level.rolling(low).min()).to_numpy() & up
    own = np.zeros(len(r), bool)
    for k in range(1 + wait, 1 + wait + hold):
        own[k:] |= hit[:-k]
    return own, np.concatenate([[False], up[:-1]])


# ---------------------------------------------------------------- measuring
def gap_t(sets):
    """sets: list of (days, r, own, among). Average return of the owned days less the other days of the same market, in points, with one observation for each calendar month."""
    rows = []
    for days, r, own, among in sets:
        a, b = own & among, ~own & among
        if a.sum() < 20 or b.sum() < 20:
            continue
        x = np.where(a, (r - r[a].mean()) / a.sum(), np.where(b, -(r - r[b].mean()) / b.sum(), 0.0))           # what each day adds to the error of the difference
        rows.append((100 * (r[a].mean() - r[b].mean()), pd.Series(x).groupby(np.array([d[:7] for d in days])).sum() * 100))
    if not rows:
        return np.nan, np.nan, 0
    e = pd.concat([q for _, q in rows], axis=1).fillna(0).sum(axis=1) / len(rows)
    g = float(np.mean([q for q, _ in rows]))
    return g, g / float(np.sqrt((e ** 2).sum())), sum(q > 0 for q, _ in rows)


def extra(r, own, size=1.0, cost=COST):
    """What the extra position adds a year, in points, after trading and borrowing, and what the core plus extra does. Returns are above bills."""
    w = size * own.astype(float)
    x = w * r - cost / 100 * np.abs(np.diff(np.concatenate([[0.0], w]))) - w * BORROW / 100 / YEAR
    return 100 * YEAR * x.mean(), r + x


def line(label, data, flag, among=None):
    """One setting: US by block, abroad, SPY, QQQ, and what the extra earns after costs."""
    among = among or (lambda days, r: np.ones(len(r), bool))
    f = {n: (d, r, flag(d, r), among(d, r)) for n, (d, r) in data.items()}
    us = gap_t([f["US"]])
    year = np.array([int(d[:4]) for d in f["US"][0]])
    blocks = [gap_t([tuple(q[(year >= a) & (year <= b)] for q in f["US"])])[0] for a, b in BLOCKS]
    out = [f[n] for n in MARKETS]
    ab = gap_t(out)
    dec = [gap_t([tuple(q[(d >= a) & (d < b)] for q in (d, r, o, g)) for d, r, o, g in out]) for a, b in (("1990", "2000"), ("2000", "2009"))]
    spy = [gap_t([tuple(q[(f["SPY"][0] >= a) & (f["SPY"][0] < b)] for q in f["SPY"])]) for a, b in (("1993", "2000"), ("2000", "2009"))]
    s, q = gap_t([f["SPY"]]), gap_t([f["QQQ"]])
    gain = {n: extra(r, o)[0] for n, (d, r, o, g) in f.items()}
    print(f"{label:30s} days {100 * f['US'][2].mean():3.0f}% | US {us[0]:+.3f} (t {us[1]:+.1f}) blocks {' '.join(f'{x:+.2f}' for x in blocks)} | abroad {ab[0]:+.3f} (t {ab[1]:+.1f}, {ab[2]} of 14) "
          f"1990s {dec[0][0]:+.2f} (t {dec[0][1]:+.1f}), 2000-08 {dec[1][0]:+.2f} (t {dec[1][1]:+.1f}) | SPY {s[0]:+.3f} (t {s[1]:+.1f}) {spy[0][0]:+.2f} {spy[1][0]:+.2f} | QQQ {q[0]:+.3f} (t {q[1]:+.1f}) | "
          f"extra of 1.0 after costs, points a year: US {gain['US']:+.1f}, abroad {np.mean([gain[n] for n in MARKETS]):+.1f} ({sum(gain[n] > 0 for n in MARKETS)} of 14), SPY {gain['SPY']:+.1f}, QQQ {gain['QQQ']:+.1f}")


def main():
    data = markets()
    for n, (d, r) in data.items():
        print(f"{n:12s} {d[0]} to {d[-1]}, {len(d)} sessions")
    print("\nAverage return above bills by place in the month, points a day. Front 1 = first session, back -1 = last")
    for who, names in (("US 1885 to 1998", ["US"]), ("14 abroad to 2008", MARKETS), ("SPY and QQQ to 2008", ["SPY", "QQQ"])):
        P = [(month_places(data[n][0]), data[n][1]) for n in names]
        f = [100 * np.mean([r[p[0] == k].mean() for p, r in P]) for k in range(1, 11)]
        b = [100 * np.mean([r[p[1] == -k].mean() for p, r in P]) for k in range(10, 0, -1)]
        print(f"  {who:20s} back -10 to -1: {' '.join(f'{x:+.2f}' for x in b)} | front 1 to 10: {' '.join(f'{x:+.2f}' for x in f)} | all days {100 * np.mean([r.mean() for _, r in P]):+.3f}")
    print("\n1. turn of the month: last a, first b sessions")
    for a in (1, 2, 3, 4):
        for b in (1, 2, 3, 4, 5):
            line(f"last {a}, first {b}", data, lambda d, r: turn(d, a, b))
    print("\n2. the session before a holiday")
    line("before a holiday", data, lambda d, r: before_holiday(d))
    print("\n3. winter half")
    line("November to April", data, lambda d, r: np.isin([x[5:7] for x in d], ("11", "12", "01", "02", "03", "04")))
    print("\n4. pullback in an uptrend, against other days above the average")
    for wait in (0, 1):
        for low in (3, 5, 10, 20):
            for hold in (1, 3, 5):
                line(f"low of {low}, {hold} days" + (", a day late" if wait else ""), data, lambda d, r: pullback(r, low, hold, wait)[0], lambda d, r: pullback(r, low, hold, wait)[1])


if __name__ == "__main__":
    main()
