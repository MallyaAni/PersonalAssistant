#!/usr/bin/env python3
"""Last look behind Test #168, only days up to 2008: the two questions of the addendum in analysis-rules.md.

  python3 explore_last.py > explored-last.txt
"""
import numpy as np
import pandas as pd

import explore as e

BEFORE, AFTER, LOOK = 2, 3, 15


def turns(d, r):
    """One line for each window: the return of the 15 sessions before it and of its own five sessions."""
    front, back = e.month_places(d)
    start = np.where(back == -BEFORE)[0]
    start = start[(start >= LOOK) & (start + BEFORE + AFTER <= len(r))]
    c = np.concatenate([[0.0], np.cumsum(np.log1p(r))])
    return pd.DataFrame({"month": [d[i][:7] for i in start], "before": 100 * (c[start] - c[start - LOOK]), "own": 100 * (c[start + BEFORE + AFTER] - c[start])})


def split(frames):
    """Window after a fall less window after a rise, points for the five sessions, t with each month counted once."""
    gaps, parts = [], []
    for q in frames:
        a, b = q[q.before < 0], q[q.before >= 0]
        gaps.append(a.own.mean() - b.own.mean())
        x = np.where(q.before < 0, (q.own - a.own.mean()) / len(a), -(q.own - b.own.mean()) / len(b))
        parts.append(pd.Series(x, q.month.to_numpy()))
    err = pd.concat(parts, axis=1).fillna(0).sum(axis=1) / len(frames)
    g = float(np.mean(gaps))
    return g, g / float(np.sqrt((err ** 2).sum())), sum(x > 0 for x in gaps)


def swing(r):
    s = pd.Series(r).rolling(60).std().shift(1).to_numpy()
    return np.where(np.isfinite(s) & (s > 0), r / s, np.nan)


def main():
    data = e.markets()
    T = {n: turns(d, r) for n, (d, r) in data.items()}
    print("1. window after a fall of the 15 sessions before it, less window after a rise, points for five sessions")
    q = T["US"]
    year = q.month.str[:4].astype(int)
    print(f"  US: after a fall {q[q.before < 0].own.mean():+.2f} ({(q.before < 0).sum()}), after a rise {q[q.before >= 0].own.mean():+.2f} ({(q.before >= 0).sum()}) | difference %+.2f (t %+.1f)" % split([q])[:2]
          + " | blocks " + " ".join(f"{split([q[(year >= a) & (year <= b)]])[0]:+.2f}" for a, b in e.BLOCKS))
    A = [T[n] for n in e.MARKETS]
    print(f"  abroad: after a fall {np.mean([q[q.before < 0].own.mean() for q in A]):+.2f}, after a rise {np.mean([q[q.before >= 0].own.mean() for q in A]):+.2f} | difference %+.2f (t %+.1f, %d of 14)" % split(A))
    for n in ("SPY", "QQQ"):
        q = T[n]
        print(f"  {n}: after a fall {q[q.before < 0].own.mean():+.2f} ({(q.before < 0).sum()}), after a rise {q[q.before >= 0].own.mean():+.2f} ({(q.before >= 0).sum()}) | difference %+.2f (t %+.1f)" % split([q])[:2])
    print("2. t of window days less other days: as it is, and with each return divided by the swing of the 60 sessions before")
    for who, names in (("US 1885 to 1998", ["US"]), ("abroad to 2008", e.MARKETS), ("SPY", ["SPY"]), ("QQQ", ["QQQ"])):
        plain, sharp = [], []
        for n in names:
            d, r = data[n]
            o, z = e.turn(d, BEFORE, AFTER), swing(r)
            k = np.isfinite(z)
            plain.append((d[k], r[k], o[k], np.ones(k.sum(), bool)))
            sharp.append((d[k], z[k] / 100, o[k], np.ones(k.sum(), bool)))
        print(f"  {who:16s} plain %+.3f points (t %+.2f, %d right) | " % e.gap_t(plain) + "in swings %+.3f (t %+.2f, %d right)" % e.gap_t(sharp))


if __name__ == "__main__":
    main()
