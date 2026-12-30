#!/usr/bin/env python3
"""Second opinion on Test #160, for whoever verifies the run. Own price inputs, own training loop (scikit-learn trees instead of LightGBM), plain 20-session
windows, before costs. Shares only the saved rows and price files with grade_model.py. Expect the same picture, not the same decimals.

  python3 recheck.py --plan plan.json
"""
import argparse
import json
import os

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor


def learn(X, y, date, use):
    size = pd.Series(date[use]).map(pd.Series(date[use]).value_counts()).to_numpy()
    m = HistGradientBoostingRegressor(max_iter=150, learning_rate=0.05, max_depth=3, max_leaf_nodes=8, min_samples_leaf=2000, l2_regularization=100, random_state=0, early_stopping=False)
    return m.fit(X[use], y[use], sample_weight=1 / size)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--plan", required=True)
    a = a.parse_args()
    plan, here = json.load(open(a.plan)), os.path.dirname(os.path.abspath(a.plan))
    load = lambda p: np.load(os.path.join(here, p))                          # noqa: E731
    z, new, old = load(plan["prices"]), load(plan["rows"]), load(plan["past"][0])
    days, n = pd.Index(z["dates"].astype(str)), len(z["names"])
    R = pd.DataFrame(z["points"].astype(float), days).replace(-32768, np.nan) / 1e4
    listed = pd.DataFrame(np.nan, days, range(n))
    listed.iloc[z["entry"]] = z["listed"].astype(float)
    on = listed.ffill().fillna(0).astype(bool) & R.notna()
    r = np.log1p(R.clip(-0.95, 20)).clip(-3, 1.4)
    level = r.fillna(0).cumsum().where(R.notna() | on)
    path, swing = r.fillna(0).cumsum().to_numpy(), r.clip(-0.7, 0.7).rolling(60, min_periods=45).std()
    x = [level.shift(21) - level.shift(252), (level - np.log(np.exp(level).ewm(span=21, min_periods=21).mean())) / swing, (level - level.rolling(252, min_periods=200).max()) / swing, swing]
    ok = on & np.logical_and.reduce([v.notna() for v in x])
    place = [v.where(ok).rank(axis=1, pct=True).to_numpy() - 0.5 for v in x]
    held = on.shift(1, fill_value=False) & R.notna()
    m = np.log1p(R.clip(-0.95, 5).where(held).mean(axis=1).where(held.sum(axis=1) >= 50, 0).fillna(0)).cumsum()
    v = pd.read_csv(os.path.join(here, plan["vix"]), index_col="DATE").CLOSE.reindex(days, method="ffill")
    state = np.column_stack([m - m.rolling(200).mean(), v / v.rolling(10).mean()])
    swing = swing.to_numpy()
    after = lambda i, who: np.expm1(path[i + 21, who] - path[i + 1, who])    # noqa: E731
    rank = lambda s: pd.Series(s).rank(pct=True).to_numpy() - 0.5            # noqa: E731

    # company half: the saved ranks of twelve figures. Price half: Test #158's rows, then the later ones
    raw = lambda q: np.where(q["ranks"] == -128, np.nan, q["ranks"] / 250.0)      # noqa: E731
    keep = ~new["board"].astype(bool)
    at, who, X = new["i"][keep].astype(int), new["name"][keep].astype(int), raw(new)[keep]
    y = np.concatenate([rank(after(i, who[at == i]) / swing[i, who[at == i]]) for i in np.unique(at)])
    company = [np.vstack([raw(old), X]), np.concatenate([old["y"] / 2e4, y]), np.concatenate([old["made"][old["at"]], days.to_numpy()[at]]).astype(str), np.concatenate([old["done"][old["at"]], days.to_numpy()[at + 21]]).astype(str)]
    parts = []
    for p in plan["past_prices"]:
        q = load(p)
        parts.append((np.column_stack([q["ranks"] / 2e4, q["regime"][q["at"]]]), q["y"] / 2e4, q["made"][q["at"]], q["done"][q["at"]]))
    for i in range(260, len(days) - 22, 5):
        s = np.where(ok.iloc[i])[0]
        if len(s) >= 150:
            parts.append((np.column_stack([*[p[i, s] for p in place], np.tile(state[i], (len(s), 1))]), rank(after(i, s) / swing[i, s]), np.full(len(s), days[i]), np.full(len(s), days[i + 21])))
    price = [np.concatenate([p[k] for p in parts]) for k in range(4)]
    price[2], price[3], models, out = price[2].astype(str), price[3].astype(str), {}, []
    for i in np.unique(at):
        day, s = days[i], who[at == i]
        if not plan["start"] <= day <= plan["stop"] or i + 21 >= len(days):
            continue
        if day[:4] not in models:
            models[day[:4]] = [learn(*h[:3], h[3] < f"{int(day[:4]) - 1}-11-26") for h in (company, price)]
        Q, first = np.column_stack([*[p[i, s] for p in place], np.tile(state[i], (len(s), 1))]), rank(models[day[:4]][0].predict(X[at == i]))
        known, second = np.isfinite(Q).all(axis=1), np.zeros(len(s))
        if known.any():
            second[known] = rank(models[day[:4]][1].predict(Q[known]))
        jumpy, gain = rank(swing[i, s]) > 1 / 6, 100 * after(i, s)
        for scope, inside in (("jumpy", jumpy), ("all", np.ones(len(s), bool))):
            k, g = max(1, round(0.2 * inside.sum())), gain[inside]
            out.append([scope, day, *[g[np.argsort(-score[inside], kind="stable")[:k]].mean() - g.mean() for score in (first + second, first, second)]])
    t = pd.DataFrame(out, columns=["scope", "day", "full", "company", "price"])
    stat = lambda g: f"{g.mean():+.2f} (t {np.mean([g[k::4].mean() / (g[k::4].std() / np.sqrt(len(g[k::4]))) for k in range(4)]):+.1f})"      # noqa: E731
    for scope in ("jumpy", "all"):
        for name, part in (("whole record", t[t.scope == scope]), ("to 2020", t[(t.scope == scope) & (t.day < "2021")]), ("from 2021", t[(t.scope == scope) & (t.day >= "2021")])):
            print(f"{scope:6s} {name:13s} {len(part)} dates; before cost, best fifth against the group: " + ", ".join(f"{k} {stat(part[k])}" for k in ("full", "company", "price")))


if __name__ == "__main__":
    main()
