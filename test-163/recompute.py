#!/usr/bin/env python3
"""Test #163 computed again from world.csv.gz, with code of its own, and two attacks on the pass.   python3 recompute.py | tee recompute.txt

1. The verdict. 2. The luck bar with a repair: the locked program moved the copies by the same SHARE of each market's length, so common crises did not stay
common, although the registration says they do. Here all copies move by the same number of days. 3. Real money-market rates and dividends instead of
"price moves stand in". Rates of Britain, Germany (euro countries from 1999), Canada, Australia and Japan from 2003: OECD 3-month rates at FRED. Hong Kong: US bills.
All other rates and all dividend yields are rough figures from memory, good to about one point.
"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
D = pd.read_csv(f"{HERE}/world.csv.gz", parse_dates=["day"])
MARKETS = [n for n in D.name.unique() if n not in ("QQQ", "SPY", "TQQQ")]
NEW = "2000-01-01"


def moves(name):
    return D[D.name == name].set_index("day").close.pct_change().fillna(0.0)


def dial(r):
    """What is owned while each day's return is earned."""
    p = (1 + r).cumprod()
    gap = p / p.rolling(200).mean() - 1
    s = pd.Series(np.where(gap > 0.01, 1.5, np.where(gap < -0.01, 0.5, np.nan)), r.index)
    first = gap.first_valid_index()
    s[first] = 1.5 if gap[first] > 0 else 0.5
    return s.ffill().where(gap.notna()).shift(2)


def net(e, r):
    return e * r - 0.001 * np.abs(np.diff(np.concatenate([[e[0]], e]))) - np.clip(e - 1, 0, None) * 0.015 / 252


def growth(x):
    return 100 * np.expm1(np.log1p(x).sum() * 252 / len(x))


def edges(e, r):
    x = net(e, r)
    k = x.std() / r.std()
    return growth(x) - growth(r), growth(x) - growth(k * r - max(k - 1, 0) * 0.015 / 252)


def years(first, text):
    return dict(zip(range(first, 2100), map(float, text.split())))


RATES = {"Britain": years(1984, "10 12.2 11 9.68 10.35 13.93 14.81 11.57 9.68 6 5.56 6.75 6.11 6.91 7.42 5.55 6.19 5.04 4.06 3.74 4.64 4.76 4.85 6 5.51 1.21 .7 .87 .83 .51 .54 .57 .5 .36 .72 .81 .3 .09 2 4.95 5 4.13 3.9"),
         "Germany": years(1985, "5.45 4.64 4.03 4.33 7.12 8.49 9.25 9.52 7.3 5.36 4.53 3.31 3.33 3.54 2.96 4.39 4.26 3.32 2.33 2.11 2.18 3.08 4.28 4.63 1.23 .81 1.39 .57 .22 .21 -.02 -.26 -.33 -.32 -.36 -.43 -.55 .34 3.43 3.57 2.18 2"),
         "Canada": years(1978, "8.71 11.96 13.13 18.38 14.38 9.47 11.22 9.6 9.19 8.41 9.61 12.18 13.02 9.11 6.68 5.1 5.49 7.13 4.45 3.56 5.07 4.92 5.44 3.86 2.51 2.86 2.22 2.7 4.01 4.14 2.34 .33 .56 .91 .94 .97 .91 .53 .49 .69 1.37 1.66 .45 .11 2.18 4.74 4.37 2.58 2.3"),
         "Australia": years(1983, "12.2 12.1 15.98 16.45 13.75 12.8 17.61 14.54 10.23 6.47 5.15 5.66 7.73 7.15 5.4 5 5.01 6.18 4.9 4.75 4.9 5.48 5.64 5.99 6.67 6.97 3.43 4.68 4.85 3.73 2.78 2.68 2.26 1.99 1.74 1.95 1.34 .26 .03 1.64 3.98 4.39 3.83 3.6"),
         "Japan": years(1965, "6 5.5 5.7 6.1 6 6.2 5.2 4.4 6.5 9 7.8 6.5 5 3.5 5 8 6 5.5 5.3 5 5 3.5 2.5 2.5 3.3 5.5 5.5 3.7 2.5 1.75 1 .5 .5 .5 .3 .3 .1 .1 .09 .09 .09 .32 .75 .85 .58 .38 .33 .33 .24 .2 .17 .07 .06 .07 .03 -.04 -.07 -.03 0 .19 .81 1.1"),
         "Hong Kong": years(1987, "5.5 6.4 8 7.5 5.4 3.5 3 3.9 5.6 5.2 5.3 4.9 4.6 5.8 3.4 1.6 1 1.4 3.2 4.7 4.4 1.4 .15 .14 .05 .09 .06 .03 .05 .3 .9 1.9 2.1 .4 .04 2 5.1 5 4.1 3.7"),
         "Switzerland": years(1991, "8.2 7.9 4.9 4.2 3.1 2 1.6 1.5 1.4 3.1 2.9 1.2 .3 .5 .8 1.5 2.6 2.5 .4 .2 .1 .1 0 0 -.8 -.8 -.7 -.7 -.7 -.7 -.8 .2 1.6 1.2 .2 0"),
         "Singapore": years(1988, "4.3 5.3 6.6 4.8 2.7 2.5 3.6 2.6 2.9 4.4 5 2 2.6 2 .9 .7 1 2.3 3.5 2.7 1.3 .7 .6 .4 .4 .4 .4 .8 1.1 1.1 1.6 1.9 .6 .4 2.4 4 3.5 2 1.8"),
         "South Korea": years(1997, "13 15 6.8 7.1 5.3 4.8 4.3 3.8 3.6 4.5 5.2 5.5 2.6 2.7 3.4 3.3 2.7 2.5 1.8 1.5 1.4 1.7 1.7 .9 .9 2.5 3.7 3.4 2.6 2.5"),
         "Taiwan": years(1998, "6.8 4.9 5.1 3.7 2 1.1 1.2 1.4 1.7 2.2 2 .3 .4 .7 .8 .8 .8 .8 .7 .7 .7 .7 .5 .5 1 1.5 1.7 1.7 1.7")}
for country, before in (("France", years(1990, "10.3 9.6 10.3 8.6 5.8 6.6 3.9 3.5 3.6")), ("Netherlands", years(1993, "6.9 5.2 4.4 3 3.3 3.5")), ("Spain", years(1994, "8 9.4 7.5 5.4 4.3")), ("Italy", {1998: 5.0})):
    RATES[country] = {**{y: v for y, v in RATES["Germany"].items() if y >= 1999}, **before}
YIELDS = {"Japan": ((1971, 4.5), (1976, 2.8), (1981, 1.8), (1986, 1.3), (1991, 0.6), (2001, 0.8), (2006, 1.0), (2011, 1.7), (9999, 2.0)), "Britain": ((1993, 4.3), (1998, 3.6), (2001, 2.6), (9999, 3.5)), "Germany": ((9999, 0.0),),
          "France": ((9999, 3.1),), "Canada": ((1990, 3.2), (2000, 2.2), (9999, 2.7)), "Hong Kong": ((1995, 3.9), (9999, 3.2)), "South Korea": ((9999, 1.8),), "Taiwan": ((2003, 1.5), (9999, 3.4)), "Australia": ((9999, 4.1),),
          "Switzerland": ((2000, 1.7), (9999, 2.9)), "Netherlands": ((9999, 3.2),), "Singapore": ((2000, 1.8), (9999, 3.2)), "Spain": ((9999, 3.8),), "Italy": ((9999, 3.6),)}      # the German index already holds its dividends


def verdict(title, real=False):
    rows, early, kept = [], [], {}
    for n in MARKETS:
        r = moves(n)
        e = dial(r)
        k = e.notna()
        e, r = e[k], r[k]
        if real:
            r = r + np.array([next(v for y, v in YIELDS[n] if a < y) - RATES[n].get(a, 2.0) for a in r.index.year]) / 25200
        kept[n] = (e.to_numpy(), r.to_numpy())
        rows.append((*edges(*kept[n]),))
        old = e.index < NEW
        if old.sum() >= 8 * 252:
            early.append(edges(e[old].to_numpy(), r[old].to_numpy()))
    a, b = np.array(rows), np.array(early)
    print(f"{title}: ahead of holding in {(a[:, 0] > 0).sum()} of {len(a)}, average {a[:, 0].mean():+.2f} a year; of a steady share in {(a[:, 1] > 0).sum()}, average {a[:, 1].mean():+.2f}; before 2000 ({len(b)} markets) {b[:, 0].mean():+.2f} and {b[:, 1].mean():+.2f}")
    return kept, a[:, 0].mean()


def luck(kept, gain):
    base = {n: growth(r) for n, (_, r) in kept.items()}
    def copies(shift):
        return np.mean([growth(net(np.roll(e, shift(len(e))), r)) - base[n] for n, (e, r) in kept.items()])      # noqa: E306
    draw = np.random.default_rng(1).random(1000)
    share = np.array([copies(lambda n, u=u: 250 + int(u * (n - 500))) for u in draw])
    short = min(len(e) for e, _ in kept.values())
    same = np.array([copies(lambda n, s=s: s) for s in range(250, short - 250, 7)])
    print(f"luck, copies moved by the same share of the length (locked program): above {100 * (share < gain).mean():.1f}% of {len(share)}")
    print(f"luck, copies moved by the same number of days (as registered):       above {100 * (same < gain).mean():.1f}% of {len(same)}. Bar: 99%")


if __name__ == "__main__":
    kept, gain = verdict("as registered")
    luck(kept, gain)
    verdict("with real rates and dividends", real=True)
