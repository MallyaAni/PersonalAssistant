#!/usr/bin/env python3
"""Second opinion on Test #160, for whoever verifies the run. Own price inputs, own groups, own training loop (scikit-learn trees instead of LightGBM), plain
60-session windows, before costs. Shares only the saved rows and price files with grade_model.py. Expect the same picture, not the same decimals.

  python3 recheck.py --plan plan.json
"""
import argparse
import json
import os

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

NAMES = "earn_y sales_y oper_y cash_y free_y book_y g_quarter g_last profit_jump margin on_equity cash_on_assets turn paper assets_up outside_money spending own money liquid unsteady shares_up".split()
CHEAP, PAYS, GROWS, EARNS, CAREFUL, SOUND = ({"earn_y": 1, "sales_y": 1, "oper_y": 1, "cash_y": 1, "book_y": 1}, {"free_y": 1, "outside_money": -1}, {"g_quarter": 1, "g_last": 1, "profit_jump": 1},
                                             {"margin": 1, "on_equity": 1, "cash_on_assets": 1, "turn": 1}, {"assets_up": -1, "spending": -1, "shares_up": -1}, {"paper": -1, "unsteady": -1})
WINDOW = 60


def leftover(y, sector, *held):
    """Returns after sector, size, swing and market exposure, by plain least squares."""
    X = pd.concat([pd.get_dummies(pd.Series(sector)).astype(float), *[pd.Series(h).rank(pct=True).fillna(0.5) - 0.5 for h in held], *[(pd.Series(h).rank(pct=True).fillna(0.5) - 0.5) ** 2 for h in held]], axis=1).to_numpy()
    y = np.clip(y, *np.percentile(y, [0.5, 99.5]))
    return y - X @ np.linalg.pinv(X) @ y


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
    z, (new, new2), (old, old2) = load(plan["prices"]), [load(f"{plan['rows']}-{k}.npz") for k in (1, 2)], [load(f"{plan['past'][0]}-{k}.npz") for k in (1, 2)]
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
    market = R.clip(-0.5, 0.5).where(on).mean(axis=1).fillna(0)
    beta = R.clip(-0.5, 0.5).rolling(250, min_periods=150).cov(market).div(market.rolling(250, min_periods=150).var(), axis=0).to_numpy()
    swing = swing.to_numpy()
    after = lambda i, who, h=20: np.expm1(path[i + 1 + h, who] - path[i + 1, who])      # noqa: E731
    rank = lambda s: pd.Series(s).rank(pct=True).to_numpy() - 0.5            # noqa: E731

    # the learned grade: the saved ranks of 22 figures. The price half: Test #158's rows, then the later ones
    def raw(q, q2):
        k = np.hstack([q["ranks"], q2["ranks"]])
        return np.where(k == -128, np.nan, k / 250.0)
    keep = ~new["board"].astype(bool)
    at, who, X = new["i"][keep].astype(int), new["name"][keep].astype(int), raw(new, new2)[keep]
    y = np.concatenate([rank(after(i, who[at == i]) / swing[i, who[at == i]]) for i in np.unique(at)])
    company = [np.vstack([raw(old, old2), X]), np.concatenate([old["y"] / 2e4, y]), np.concatenate([old["made"][old["at"]], days.to_numpy()[at]]).astype(str), np.concatenate([old["done"][old["at"]], days.to_numpy()[at + 21]]).astype(str)]
    parts = []
    for p in plan["past_prices"]:
        q = load(p)
        parts.append((np.column_stack([q["ranks"] / 2e4, q["regime"][q["at"]]]), q["y"] / 2e4, q["made"][q["at"]], q["done"][q["at"]]))
    for i in range(260, len(days) - 22, 5):
        s = np.where(ok.iloc[i])[0]
        if len(s) >= 150:
            parts.append((np.column_stack([*[p[i, s] for p in place], np.tile(state[i], (len(s), 1))]), rank(after(i, s) / swing[i, s]), np.full(len(s), days[i]), np.full(len(s), days[i + 21])))
    price = [np.concatenate([p[k] for p in parts]) for k in range(4)]
    price[2], price[3], models, out, orders = price[2].astype(str), price[3].astype(str), {}, [], []
    for i in np.unique(at):
        day, s = days[i], who[at == i]
        if not plan["start"] <= day <= plan["stop"]:
            continue
        if day[:4] not in models:
            models[day[:4]] = [learn(*h[:3], h[3] < f"{int(day[:4]) - 1}-11-26") for h in (company, price)]
        F = pd.DataFrame(X[at == i], columns=NAMES)
        simple = np.nansum(np.column_stack([rank((F[list(g)] * pd.Series(g)).mean(axis=1)) for g in (CHEAP, PAYS, GROWS, EARNS, CAREFUL, SOUND)]), axis=1)
        Q, learned = np.column_stack([*[p[i, s] for p in place], np.tile(state[i], (len(s), 1))]), rank(models[day[:4]][0].predict(X[at == i]))
        known, second = np.isfinite(Q).all(axis=1), np.zeros(len(s))
        if known.any():
            second[known] = rank(models[day[:4]][1].predict(Q[known]))
        m = keep & (new["i"] == i)
        rest = leftover(after(i, s) / swing[i, s], new["sector"][m], new["size"][m], swing[i, s], beta[i, s])
        orders.append([day, *[np.corrcoef(rank(g), rank(rest))[0, 1] for g in (simple, learned, learned + second)]])
        if i + 1 + WINDOW >= len(days):
            continue
        jumpy, gain = rank(swing[i, s]) > 1 / 6, 100 * after(i, s, WINDOW) * 20 / WINDOW
        for scope, inside in (("jumpy", jumpy), ("all", np.ones(len(s), bool))):
            k, g = max(1, round(0.2 * inside.sum())), gain[inside]
            out.append([scope, day, *[g[np.argsort(-score[inside], kind="stable")[:k]].mean() - g.mean() for score in (simple, learned, learned + second)]])
    t = pd.DataFrame(out, columns=["scope", "day", "simple", "learned", "full"])
    o = pd.DataFrame(orders, columns=["day", "simple", "learned", "full"])
    for name, part in (("whole record", o), ("to 2020", o[o.day < "2021"]), ("from 2021", o[o.day >= "2021"])):
        print(f"order in the whole list, clean returns, {name:13s} " + ", ".join(f"{k} {part[k].mean():+.4f} (t {np.mean([g.mean() / (g.std() / np.sqrt(len(g))) for g in (part[k][q::4] for q in range(4))]):+.1f})" for k in ("simple", "learned", "full")))
    step = WINDOW // 5
    stat = lambda g: f"{g.mean():+.2f} (t {np.mean([g[k::step].mean() / (g[k::step].std() / np.sqrt(len(g[k::step]))) for k in range(step)]):+.1f})"      # noqa: E731
    for scope in ("jumpy", "all"):
        for name, part in (("whole record", t[t.scope == scope]), ("to 2020", t[(t.scope == scope) & (t.day < "2021")]), ("from 2021", t[(t.scope == scope) & (t.day >= "2021")])):
            print(f"{scope:6s} {name:13s} {len(part)} dates; points per 20 sessions before cost, best fifth against the group: " + ", ".join(f"{k} {stat(part[k])}" for k in ("simple", "learned", "full")))


if __name__ == "__main__":
    main()
