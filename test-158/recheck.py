#!/usr/bin/env python3
"""Second opinion on Test #158. Own inputs, own training loop (scikit-learn trees instead of LightGBM), plain 20-session windows.

  python3 recheck.py --plan plan.json        shares only the saved training rows and price files with pick_model.py
"""
import argparse
import json
import os

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor


def inputs(R, on, vix):
    """Six inputs as data frames of dates by names, ranked where pick_model.py ranks them."""
    r = np.log1p(R.clip(-0.95, 20)).clip(-3, 1.4)
    level = r.fillna(0).cumsum().where(R.notna() | on)
    swing = r.clip(-0.7, 0.7).rolling(60, min_periods=45).std()
    x = {"strength": level.shift(21) - level.shift(252), "trend": (level - np.log(np.exp(level).ewm(span=21, min_periods=21).mean())) / swing,
         "high": (level - level.rolling(252, min_periods=200).max()) / swing, "swing": swing}
    ok = on & np.logical_and.reduce([v.notna() for v in x.values()])
    ranks = {k: v.where(ok).rank(axis=1, pct=True) - 0.5 for k, v in x.items()}
    held = on.shift(1, fill_value=False) & R.notna()
    day = R.clip(-0.95, 5).where(held).mean(axis=1).where(held.sum(axis=1) >= 50, 0).fillna(0)
    m = np.log1p(day).cumsum()
    return ranks, ok, m - m.rolling(200).mean(), vix / vix.rolling(10).mean(), r.fillna(0).cumsum(), swing      # a missing day counts as no move


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--plan", required=True)
    a = a.parse_args()
    plan, here = json.load(open(a.plan)), os.path.dirname(os.path.abspath(a.plan))
    find = lambda p: os.path.expanduser(p) if p.startswith("~") else os.path.join(here, p)      # noqa: E731
    v = pd.read_csv(find(plan["vix"]), index_col="DATE").CLOSE
    train = []
    for p in plan["past"]:
        q = np.load(find(p))
        train.append((np.column_stack([q["ranks"] / 2e4, q["regime"][q["at"]]]), q["y"] / 2e4, q["done"][q["at"]], np.bincount(q["at"])[q["at"]]))
    out = {"jumpy": [], "all": []}
    for s in plan["sources"]:
        z = np.load(find(s["bars"]))
        if "points" in z:
            days = pd.Index(z["dates"].astype(str))
            R = pd.DataFrame(z["points"].astype(float), days, z["names"].astype(str)).replace(-32768, np.nan) / 1e4
            L = pd.DataFrame(np.nan, days, R.columns)
            L.iloc[z["entry"]] = z["listed"].astype(float)
            on = L.ffill().fillna(0).astype(bool) & R.notna()
        else:
            days, keep = pd.Index(z["days"].astype(str)), ~z["lookalike"]
            R, c, vol = (pd.DataFrame(z[k][:, keep].astype(float), days, z["names"].astype(str)[keep]) for k in ("total", "c", "v"))
            on = ((c * vol).rolling(20, min_periods=15).median() >= 20e6) & (c.notna().rolling(120, min_periods=100).sum() >= 100) & c.notna()
        ranks, ok, market, fear, level, swing = inputs(R, on, v.reindex(days, method="ffill"))
        dates = [i for i in range(260, len(days) - 23, 5) if s["start"] <= days[i] <= s["stop"]]
        own = []
        for i in dates:
            n = np.where(ok.iloc[i])[0]
            X = np.column_stack([ranks[k].iloc[i].to_numpy()[n] for k in ("strength", "trend", "high", "swing")] + [np.full(len(n), market.iloc[i]), np.full(len(n), fear.iloc[i])])
            ahead = np.expm1(level.iloc[i + 21].to_numpy()[n] - level.iloc[i + 1].to_numpy()[n])
            own.append((i, X, ahead, pd.Series(ahead / swing.iloc[i].to_numpy()[n]).rank(pct=True).to_numpy() - 0.5))
        for year in sorted({days[i][:4] for i in dates}):
            cut = f"{int(year) - 1}-11-26"
            now = [(x, y, np.full(len(y), days[i + 21]), np.full(len(y), len(y))) for i, x, _, y in own]
            X, y, done, size = (np.concatenate([t[k] for t in [*train, *now]]) for k in range(4))
            use = done.astype(str) < cut
            model = HistGradientBoostingRegressor(max_iter=150, learning_rate=0.05, max_depth=3, max_leaf_nodes=8, min_samples_leaf=2000, l2_regularization=100, random_state=0, early_stopping=False)
            model.fit(X[use], y[use], sample_weight=1 / size[use])
            for i, x, ahead, _ in own:
                if days[i][:4] != year:
                    continue
                p = model.predict(x)
                for scope, inside in (("jumpy", x[:, 3] > 1 / 6), ("all", np.ones(len(x), bool))):
                    k = max(1, round(0.2 * inside.sum()))
                    o = np.argsort(-p[inside])
                    r = 100 * ahead[inside]
                    out[scope].append((days[i], r[o[:k]].mean() - r.mean(), r[o[-k:]].mean() - r.mean()))
        train += [(x, y, np.full(len(y), days[i + 21]), np.full(len(y), len(y))) for i, x, _, y in own]
    for scope, rows in out.items():
        t = pd.DataFrame(rows, columns=["day", "best", "worst"])
        for name, part in (("whole record", t), ("to 2020", t[t.day < "2021"]), ("from 2021", t[t.day >= "2021"])):
            stat = [np.mean([g[k::4].mean() / (g[k::4].std() / np.sqrt(len(g[k::4]))) for k in range(4)]) for g in (part.best, part.worst)]
            print(f"{scope:6s} {name:13s} {len(part)} dates; before cost, against the group: best fifth {part.best.mean():+.2f} (t {stat[0]:+.1f}), worst fifth {part.worst.mean():+.2f} (t {stat[1]:+.1f})")


if __name__ == "__main__":
    main()
