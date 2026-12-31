#!/usr/bin/env python3
"""Test #162: the tables behind analysis.md. Old years only (1885 to 1998), nothing about QQQ.   python3 explore.py"""
import numpy as np
import pandas as pd

import market_dial as m

days, level, x, bills = m.old_market()
L, X = pd.Series(level), pd.Series(x)
swing = {n: X.rolling(n).std() for n in (20, 60, 120)}
usual = X.expanding(1000).std()
stamp = pd.to_datetime(days)
LOOKS = {"daily": np.ones(len(x), bool), "weekly": np.append(np.diff(stamp.isocalendar().week.to_numpy()) != 0, False), "monthly": np.append(np.diff(stamp.month) != 0, False)}


def owned(want, look="daily"):
    w = pd.Series(np.where(LOOKS[look], want, np.nan)).ffill().to_numpy()
    return np.concatenate([[np.nan] * 2, w[:-2]])


def row(name, own):
    k = np.isfinite(own)
    v = m.look(own[k], x[k], bills[k])
    each = [m.look(own[q], x[q], bills[q]) for _, a, b in m.BLOCKS for q in [k & (days >= a) & (days <= b)]]
    print(f"  {name:36s} {v['rule']:5.1f}% a year, fall {v['fall']:3.0f} | beyond holding {v['beyond_holding']:+5.1f}, blocks won {sum(e['beyond_holding'] > 0 for e in each)} | beyond a steady share "
          f"{v['beyond_steady']:+5.1f}, blocks won {sum(e['beyond_steady'] > 0 for e in each)} | fall no deeper in {sum(e['fall'] <= e['fall_holding'] + 0.5 for e in each)} | switches a year {v['switches'] * 252 / v['days']:.1f}")


def states():
    ahead, up = X.shift(-2), pd.Series(m.above(level, band=0.0))
    place = swing[60].expanding(1000).rank(pct=True)
    known = place.notna() & up.notna()
    month = pd.DataFrame({"swing": swing[60], "trend": L / L.rolling(200).mean() - 1, "next_swing": X[::-1].rolling(21).std()[::-1].shift(-1), "next": X[::-1].rolling(21).sum()[::-1].shift(-1)}).dropna().iloc[::21].rank()
    print("Rank agreement with the next 21 days: swing with swing %.2f, swing with return %.2f, trend with return %.2f" % tuple(month[a].corr(month[b]) for a, b in (("swing", "next_swing"), ("swing", "next"), ("trend", "next"))))
    for name, q in (("above the 200-day average", up == 1), ("below it", up == 0), ("calm third", place <= 1 / 3), ("middle third", (place > 1 / 3) & (place <= 2 / 3)), ("wild third", place > 2 / 3)):
        r = ahead[known & q].dropna()
        blocks = [25200 * ahead[known & q & (days >= a) & (days <= b)].mean() for _, a, b in m.BLOCKS]
        print(f"  {name:28s} {25200 * r.mean():+5.1f}% a year above bills, swing {100 * r.std() * 252 ** 0.5:.1f}%, t {r.mean() / r.std() * len(r) ** 0.5:+.1f}, {100 * len(r) / known.sum():.0f}% of days | by block {[f'{b:+.0f}' for b in blocks]}")


def main():
    print("1. What followed, by state")
    states()
    print("2. Four families, own the market or nothing")
    for look in LOOKS:
        for n in (100, 150, 200, 250):
            s = m.above(level, n, 0.0)
            row(f"trend, {n} days, {look}", owned(s, look))
    s = m.above(level, 200, 0.0)
    for look in ("weekly", "monthly"):
        for n in (20, 60, 120):
            calm = np.clip((usual / swing[n]).to_numpy(), 0, 1)
            row(f"swing, {n} days, {look}", owned(calm, look))
            row(f"trend and swing, {n} days, {look}", owned(np.where(np.isfinite(s), calm * s, np.nan), look))
    row("twelve months up, monthly", owned(np.where(L.shift(250).notna(), (L > L.shift(250)).astype(float), np.nan), "monthly"))
    print("3. Band around the average, daily")
    for n in (150, 200, 250):
        for b in (0.0, 0.01, 0.02, 0.03, 0.05):
            row(f"{n} days, band {100 * b:.0f}%", m.shares(level, n, b, 1.0, 0.0))
    print("4. How much above, how much below (200 days, band 1%)")
    for up in (1.0, 1.25, 1.5, 1.75, 2.0):
        for down in (0.0, 0.5, 1.0):
            if (up, down) != (1.0, 1.0):
                row(f"{up} above, {down} below", m.shares(level, up=up, down=down))
    print("5. A slower hand: days between the deciding close and the trade")
    for wait in (0, 1, 2, 3, 5, 10):
        row(f"{wait} days later", m.shares(level, wait=wait))


if __name__ == "__main__":
    main()
