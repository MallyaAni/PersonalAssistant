#!/usr/bin/env python3
"""Test #175 again with separate code, main list, 2017 to 2026: the lines on the month chart, the early readings on the day chart, and what stocks did with the 21-week average under the 50-week one. Nothing is taken from analyst.py or space.py.
  python3 recheck.py --bars bars-fair.npz [--results results.json]"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-169"))
import recheck as r  # noqa: E402  the second program of #169: prices, list, cleaning, t


def ema(bars, n):
    """bars: one line a bar, oldest first, empty before the first price."""
    return bars.ewm(span=n, adjust=True, min_periods=1).mean()


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--bars", required=True)
    a.add_argument("--results", default=os.path.join(HERE, "results.json"))
    a = a.parse_args()
    w = r.later()
    names, days = np.asarray(w["names"]).astype(str), pd.to_datetime(w["days"])
    P = r.long_prices(w, a.bars)                                             # log prices, empty before the first one
    start, all_days = list(P.index).index(str(w["days"][0])), pd.to_datetime(P.index)
    P = pd.DataFrame(P.to_numpy(float))
    rows = r.rows(names, True)
    path = np.cumsum(w["log"], axis=0)
    R = pd.DataFrame(np.where(np.isfinite(w["R"]), np.clip(w["R"], -0.5, 0.5), np.nan))
    everyone = R.where(pd.DataFrame(w["on"])).mean(axis=1).fillna(0)
    beta = R.rolling(250, min_periods=150).cov(everyone).div(everyone.rolling(250, min_periods=150).var(), axis=0).to_numpy()
    week_end = np.append(np.diff(all_days.to_period("W-SUN").astype("int64")) != 0, False)
    W = P[week_end]
    under = (ema(W, 21) < ema(W, 50)).where(W.notna().cumsum() >= 51)
    under = under.astype("float").reindex(P.index).ffill().to_numpy()[start:]
    known, held = {}, []
    for i, d in rows.groupby("i"):
        d = d.set_index("name")
        n, swing = d.index.to_numpy(), w["x"]["swing"][i][d.index.to_numpy()]
        S = {}
        for frame, step, use in (("month", 21, 66), ("day", 1, 136)):
            B = P.iloc[np.arange((i + start) % step if (i + start) // step < use else i + start - step * (use - 1), i + start + 1, step)][n]
            e = {k: ema(B, k) for k in (9, 21, 50)}
            unit, age = swing * step ** 0.5, B.notna().sum().to_numpy()
            at = lambda x, back: x.iloc[-1 - back].to_numpy()                 # noqa: E731
            lines = [(at(B, 0) - at(e[9], 0)) / unit, (at(e[9], 0) - at(e[21], 0)) / unit, np.where(age >= (42 if frame == "month" else 56), (at(e[21], 0) - at(e[50], 0)) / unit, np.nan)]
            if frame == "month":
                S["lines, month"] = lines
            else:
                g9, g50, far = e[9] - e[21], e[21] - e[50], B - e[21]
                S["early, day"] = [x / unit for x in (at(e[21], 0) - at(e[21], 3), at(e[21], 0) - 2 * at(e[21], 3) + at(e[21], 6), at(g9, 0) - at(g9, 3), at(g50, 0) - at(g50, 3), at(far, 0) - at(far, 3), at(g50, 0) + 5 / 3 * (at(g50, 0) - at(g50, 3)))]
        size, sw = r.rank(pd.Series(d["size"].to_numpy())), r.rank(pd.Series(swing))
        for key, parts in S.items():
            z = pd.concat([r.rank(pd.Series(np.where(age >= 27, v, np.nan))) for v in parts], axis=1)
            score = r.rank(z.mean(axis=1).where(z.notna().sum(axis=1) >= (len(parts) + 1) // 2))
            for h in (5, 20, 60):
                if i + 1 + h < len(path):
                    y = pd.Series(np.expm1(path[i + 1 + h][n] - path[i + 1][n])) / swing
                    y = r.rank(r.cleaned(y, r.rank(pd.Series(beta[i][n])), size, sw))
                    known.setdefault((key, h), []).append(np.corrcoef(score.fillna(0), y)[0, 1])
        jumpy = sw.to_numpy() > 1 / 6
        held.append((i, n[(under[i][n] == 1) & jumpy], n[jumpy]))
    x = json.load(open(a.results))["main list, 2017 to 2026"]
    print("order on the main list since 2017, here (t) | in results.json")
    for (k, h), v in known.items():
        m, t = r.t13(v)
        q = x["order"][f"{k}, {h}"]
        print(f"  {k:14s} {h:2d}: {m:+.4f} ({t:+.2f}) | {q['value']:+.4f} ({q['t']:+.2f})")
    for h in (20, 60):
        lead = [np.mean([np.expm1(path[i + 6][b] - path[i + 1][b]).mean() - np.expm1(path[i + 6][c] - path[i + 1][c]).mean() for _, b, c in held[max(0, k - h // 5 + 1):k + 1] if len(b) >= 5]) for k, (i, _, _) in enumerate(held) if i + 6 < len(path)]
        m, t = r.t13(lead)
        q = x["groups"][f"week 21 under 50 | jumpy | {h}"]
        print(f"  jumpy stocks with the 21 under the 50 on the week chart, held {h} sessions: {5040 * m:+.1f} points a year ({t:+.1f}) | {q['value']:+.1f} ({q['t']:+.1f})")


if __name__ == "__main__":
    main()
