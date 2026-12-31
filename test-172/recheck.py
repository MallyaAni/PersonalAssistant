#!/usr/bin/env python3
"""Test #172 again with separate code: the level score and the change of the return on equity on the unseen years. Nothing is taken from business.py, per_share.py or space.py.
  python3 recheck.py --rows rows-fair --bars bars-fair.npz [--results results.json]"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-169"))
import recheck as r  # noqa: E402  the second program of #169: prices, list, cleaning, t

COLUMN = {"g_quarter": 6, "margin": 9, "on_equity": 10, "cash_on_assets": 11, "turn": 12}


def places(prefix):
    a, b = np.load(prefix + "-1.npz"), np.load(prefix + "-2.npz")
    x = np.hstack([a["ranks"], b["ranks"]]).astype(float)
    x[x == -128] = np.nan
    return pd.DataFrame({k: x[:, j] / 250 for k, j in COLUMN.items()}).assign(i=a["i"].astype(int), name=a["name"].astype(int), size=np.where(a["size"] == -128, np.nan, a["size"] / 250.0), board=a["board"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rows", required=True)
    p.add_argument("--bars", required=True)
    p.add_argument("--results", default=os.path.join(HERE, "results.json"))
    a = p.parse_args()
    w, z = r.later(), np.load(a.bars)
    names, days = np.asarray(w["names"]).astype(str), pd.to_datetime(w["days"])
    new, old = places(r.at("test-160", "rows-later")), places(a.rows)
    new = new[~new.board | np.isin(names[new.name], list(r.FAIR))].assign(ticker=lambda x: names[x.name], day=lambda x: days[x.i])
    old = old.assign(ticker=lambda x: z["names"].astype(str)[x.name], day=lambda x: pd.to_datetime(z["days"].astype(str))[x.i])
    typical = json.load(open(os.path.join(HERE, "typical.json")))["on_equity"]
    both = pd.concat([old, new], ignore_index=True)
    both["roe"] = np.interp(both.on_equity.to_numpy(), np.linspace(-0.5, 0.5, 201), typical, left=np.nan, right=np.nan)
    wide = both.pivot_table(index="day", columns="ticker", values="roe", aggfunc="first", dropna=False)
    R = pd.DataFrame(np.where(np.isfinite(w["R"]), np.clip(w["R"], -0.5, 0.5), np.nan))
    everyone, path = R.where(pd.DataFrame(w["on"])).mean(axis=1).fillna(0), np.cumsum(w["log"], axis=0)
    beta = R.rolling(250, min_periods=150).cov(everyone).div(everyone.rolling(250, min_periods=150).var(), axis=0).to_numpy()
    known, best, worst, at = {}, [], [], []
    for day, d in new.groupby("day"):
        i, d = int(np.searchsorted(days, day)), d.set_index("ticker")
        parts = d[list(COLUMN)].apply(r.rank)
        level = r.rank(parts.mean(axis=1).where(parts.notna().sum(axis=1) >= 3))
        earlier = wide.index[wide.index < day]
        want = day - pd.Timedelta(days=50 * 7.25)
        year = earlier[np.abs((earlier - want).total_seconds()).argmin()]
        S = {"level": level, "return on equity trend": r.rank(d.on_equity.pipe(lambda v: pd.Series(np.interp(v.to_numpy(), np.linspace(-0.5, 0.5, 201), typical, left=np.nan, right=np.nan), d.index)) - wide.loc[year].reindex(d.index))}
        swing = pd.Series(w["x"]["swing"][i][d["name"]], d.index)
        for h in (20, 60):
            if i + 1 + h < len(path):
                y = pd.Series(np.expm1(path[i + 1 + h][d["name"]] - path[i + 1][d["name"]]), d.index) / swing
                y = r.rank(r.cleaned(y, r.rank(pd.Series(beta[i][d["name"]], d.index)), r.rank(d["size"]), r.rank(swing)))
                for k, v in S.items():
                    known.setdefault((k, h), []).append(np.corrcoef(r.rank(v).fillna(0), y)[0, 1])
        o = level.dropna().sort_values(ascending=False)
        m = int(round(0.2 * len(o)))
        best.append(d["name"][o.index[:m]].to_numpy()), worst.append(d["name"][o.index[-m:]].to_numpy()), at.append(i)
    x = json.load(open(a.results))
    print("order on the unseen years, here (t) | in results.json")
    for (k, h), v in known.items():
        m, t = r.t13(v)
        q = x["order"].get(f"{k}, {h}")
        print(f"  {k:24s} {h}: {m:+.4f} ({t:+.2f})" + (f" | {q['value']:+.4f} ({q['t']:+.2f})" if q else ""))
    gap = [np.mean([np.expm1(path[i + 6][b] - path[i + 1][b]).mean() - np.expm1(path[i + 6][c] - path[i + 1][c]).mean() for b, c in zip(best[max(0, t - 3):t + 1], worst[max(0, t - 3):t + 1])]) for t, i in enumerate(at) if i + 6 < len(path)]
    m, t = r.t13(np.array(gap))
    print(f"  level, books of 20 sessions, best less worst fifth: {5040 * m:+.1f} points a year (t {t:+.1f}) | {x['money']['level, 20, all']['best less worst']:+.1f} (t {x['money']['level, 20, all']['t']:+.1f})")


if __name__ == "__main__":
    main()
