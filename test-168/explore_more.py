#!/usr/bin/env python3
"""Second look behind Test #168, only days up to 2008: the size of the extra, where the gain comes from, how much slips if a day is missed. Window: last 2 and first 3 sessions of a month.

  python3 explore_more.py > explored-more.txt
"""
import numpy as np
import pandas as pd

import explore as e

BEFORE, AFTER = 2, 3


def cut(q, a, b):
    k = (q[0] >= a) & (q[0] < b)
    return tuple(x[k] for x in q)


def main():
    data = e.markets()
    f = {n: (d, r, e.turn(d, BEFORE, AFTER)) for n, (d, r) in data.items()}
    print("size of the extra: growth a year above bills, deepest fall. Core alone | core + 0.5 | core + 1.0 | a steady share with the same swing as core + 1.0")
    deeper = {0.5: [], 1.0: []}
    for n, (d, r, o) in f.items():
        spans = [(f"{a}", f"{b + 1}") for a, b in e.BLOCKS] if n == "US" else [("0", "9")]
        for a, b in spans:
            x, y, z = cut((d, r, o), a, b)
            row = [(e.m.growth(y), e.m.fall(y))]
            for s in (0.5, 1.0):
                w = e.extra(y, z, s)[1]
                row.append((e.m.growth(w), e.m.fall(w)))
                deeper[s].append((n, row[-1][1] - row[0][1]))
            k = np.std(w) / np.std(y)
            same = y * k - max(k - 1, 0) * e.BORROW / 100 / e.YEAR
            print(f"  {n:12s} {x[0][:4]}-{x[-1][:4]}  " + " | ".join(f"{g:+5.1f} fall {h:2.0f}" for g, h in row) + f" | {e.m.growth(same):+5.1f} fall {e.m.fall(same):2.0f} (share {k:.2f})")
    for s, v in deeper.items():
        us, ab = [x for n, x in v if n == "US"], [x for n, x in v if n in e.MARKETS]
        print(f"  extra {s}: fall at most 5 points deeper in {sum(x <= 5 for x in us)} of 6 US blocks and {sum(x <= 5 for x in ab)} of 14 markets; middle {np.median(ab):+.1f}")
    print("\nreturn above bills a year earned in the window and outside it, points")
    for n, (d, r, o) in f.items():
        print(f"  {n:12s} window {100 * e.YEAR * (r * o).mean():+5.1f} ({100 * o.mean():.0f}% of days), other days {100 * e.YEAR * (r * ~o).mean():+5.1f}")
    ones = lambda x: np.ones(len(x), bool)                                    # noqa: E731
    say = lambda label, sets: print(f"  {label:44s} {'%+.3f (t %+.1f, %d of %d)' % (*e.gap_t(sets), len(sets))}")       # noqa: E731
    print("\nwindow days less other days, points a day")
    for who, names in (("US 1885 to 1998", ["US"]), ("abroad to 2008", e.MARKETS)):
        S = [f[n] for n in names]
        say(who, [(d, r, o, ones(r)) for d, r, o in S])
        say(who + ", each market in units of its own swing", [(d, r / r.std() * 0.01, o, ones(r)) for d, r, o in S])
        jan = lambda d: np.array([x[5:7] == "01" and int(x[8:]) <= 8 or x[5:7] == "12" and int(x[8:]) >= 26 for x in d])           # noqa: E731
        say(who + ", without the turn of the year", [(d, r, o, ~jan(d)) for d, r, o in S])
        up = lambda r: (lambda s: np.concatenate([[False], (s > s.rolling(200).mean()).to_numpy()[:-1]]))(pd.Series(np.cumprod(1 + r)))      # noqa: E731
        say(who + ", above the 200-day average", [(d, r, o, up(r)) for d, r, o in S])
        say(who + ", below it", [(d, r, o, ~up(r) & (np.arange(len(r)) > 200)) for d, r, o in S])
        for k in (-1, 1, 2):
            say(who + f", everything {abs(k)} session{'s' * (abs(k) > 1)} {'early' if k < 0 else 'late'}", [(d, r, np.roll(o, k), ones(r)) for d, r, o in S])
        for lo, hi in ((0, 5), (5, 10), (10, 15)):
            def other(d, lo=lo, hi=hi):
                front, _ = e.month_places(d)
                return (front > AFTER + lo) & (front <= AFTER + hi)
            say(who + f", five sessions after that, block {lo // 5 + 1}", [(d, r, other(d), ones(r)) for d, r, o in S])
    print("\nby ten years, abroad")
    for a in range(1965, 2005, 10):
        S = [cut((d, r, o, ones(r)), str(a), str(a + 10)) for d, r, o in (f[n] for n in e.MARKETS)]
        S = [s for s in S if len(s[0]) > 500]
        say(f"{a} to {min(a + 9, 2008)}, {len(S)} markets", S)
    print("\nafter costs, extra of 1.0, points a year, trading cost 0.05 / 0.10 / 0.20")
    for n in ("US", "SPY", "QQQ"):
        print(f"  {n:12s} " + " / ".join(f"{e.extra(f[n][1], f[n][2], 1.0, c)[0]:+.1f}" for c in (0.05, 0.10, 0.20)))
    print(f"  {'abroad':12s} " + " / ".join(f"{np.mean([e.extra(f[n][1], f[n][2], 1.0, c)[0] for n in e.MARKETS]):+.1f}" for c in (0.05, 0.10, 0.20)))


if __name__ == "__main__":
    main()
