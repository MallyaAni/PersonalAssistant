#!/usr/bin/env python3
"""Sample E for the own-gap rule: the board's names, October to December 2026, from test-147/rows.csv alone.

Opens are in the file. A day's close is the five-session close of the row five sessions earlier. Highs are not in it, so 1.5 times
the average close-to-close move of the last 14 sessions stands in for the daily range. Can close the rule, never pass it.
"""
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    r = pd.read_csv(f"{HERE}/../test-147/rows.csv")
    days = sorted(set(r.date) | {"2026-11-27"})                              # the half day has no row but is a session
    o, later, prior_low = (r.pivot(index="date", columns="ticker", values=k).reindex(days) for k in ("open_px", "horizon_close", "pdl"))
    c = later.shift(5)
    low = prior_low.shift(-1)
    both = c.notna() & low.notna()
    print(len(days), "sessions,", o.shape[1], "names; rebuilt closes below that day's low:", int(((c < low * 0.9999) & both).sum().sum()), "of", int(both.sum().sum()))
    prior = c.shift(1)
    size = 1.5 * (c / prior - 1).abs().rolling(14, min_periods=8).mean().shift(1)
    gap = (o / prior - 1) / size
    own = gap.sub(gap.median(axis=1), axis=0)
    saved = 100 * (1 - c / o)
    ok = own.notna() & saved.notna()
    beyond = saved.sub(saved.where(ok).mean(axis=1), axis=0)
    for name, pick in (("own gap +0.25 or more", own >= 0.25), ("own gap +0.50 or more", own >= 0.5), ("own gap -0.25 or less", own <= -0.25),
                       ("in line", own.abs() < 0.25)):
        a, b = (x.where(pick & ok).mean(axis=1).dropna() for x in (saved, beyond))
        t = [x.mean() / (x.std() / len(x) ** 0.5) for x in (a, b)]
        print(f"{name:22s} {int((pick & ok).sum().sum()):5d} stock-days, {len(a)} days: the close is cheaper than the open by {a.mean():+.2f}% (t {t[0]:+.1f}); beyond the board's day {b.mean():+.2f} (t {t[1]:+.1f})")


if __name__ == "__main__":
    main()
