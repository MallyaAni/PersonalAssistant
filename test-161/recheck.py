#!/usr/bin/env python3
"""Second opinion on Test #161: the inputs of test-158/recheck.py, its own training loop with scikit-learn trees, plain 20-session windows, before costs.

  python3 recheck.py --plan ../test-158/plan.json        shares only the saved training rows and price files with regime_model.py
"""
import argparse
import importlib.util
import json
import os

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("recheck158", os.path.join(HERE, "..", "test-158", "recheck.py"))
first = importlib.util.module_from_spec(spec)
spec.loader.exec_module(first)
WAYS = ("plain", "by_state", "last_three_years")


def learn(X, y, size, k):
    m = HistGradientBoostingRegressor(max_iter=150, learning_rate=0.05, max_depth=3, max_leaf_nodes=8, min_samples_leaf=2000, l2_regularization=100, random_state=0, early_stopping=False)
    return m.fit(X[k], y[k], sample_weight=1 / size[k])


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
    out = []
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
        ranks, ok, market, fear, level, swing = first.inputs(R, on, v.reindex(days, method="ffill"))
        own = []
        for i in [i for i in range(260, len(days) - 23, 5) if s["start"] <= days[i] <= s["stop"]]:
            n = np.where(ok.iloc[i])[0]
            X = np.column_stack([ranks[k].iloc[i].to_numpy()[n] for k in ("strength", "trend", "high", "swing")] + [np.full(len(n), market.iloc[i]), np.full(len(n), fear.iloc[i])])
            ahead = np.expm1(level.iloc[i + 21].to_numpy()[n] - level.iloc[i + 1].to_numpy()[n])
            own.append((i, X, ahead, pd.Series(ahead / swing.iloc[i].to_numpy()[n]).rank(pct=True).to_numpy() - 0.5))
        now = [(x, y, np.full(len(y), days[i + 21]), np.full(len(y), len(y))) for i, x, _, y in own]
        for year in sorted({days[i][:4] for i, *_ in own}):
            X, y, done, size = (np.concatenate([t[k] for t in [*train, *now]]) for k in range(4))
            done, above = done.astype(str), X[:, 4] > 0
            use = done < f"{int(year) - 1}-11-26"
            whole = learn(X, y, size, use)
            two = {side: learn(X, y, size, use & (above == side)) for side in (True, False)}
            recent = learn(X, y, size, use & (done >= f"{int(year) - 4}-11-26"))
            for i, x, ahead, _ in own:
                if days[i][:4] == year:
                    for scope, inside in (("jumpy", x[:, 3] > 1 / 6), ("all", np.ones(len(x), bool))):
                        r, line = 100 * ahead[inside], [scope, days[i]]
                        for m in (whole, two[bool(x[0, 4] > 0)], recent):
                            line.append(r[np.argsort(-m.predict(x[inside]))[: max(1, round(0.2 * inside.sum()))]].mean() - r.mean())
                        out.append(line)
        train += now
    t = pd.DataFrame(out, columns=["scope", "day", *WAYS])
    stat = lambda g: f"{g.mean():+.2f} (t {np.mean([g[k::4].mean() / (g[k::4].std() / np.sqrt(len(g[k::4]))) for k in range(4)]):+.1f})"      # noqa: E731
    for scope in ("jumpy", "all"):
        for name, part in (("whole record", t[t.scope == scope]), ("from 2021", t[(t.scope == scope) & (t.day >= "2021")])):
            print(f"{scope:6s} {name:13s} {len(part)} dates | " + " | ".join(f"{w} {stat(part[w])}" for w in WAYS) + f" | by_state less plain {stat(part.by_state - part.plain)}, last three less plain {stat(part.last_three_years - part.plain)}")


if __name__ == "__main__":
    main()
