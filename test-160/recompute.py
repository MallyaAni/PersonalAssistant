#!/usr/bin/env python3
"""Test #160 computed again from the files in this repository, and why its order made no money.   python3 recompute.py | tee recompute.txt

Written after the run by Claude. Uses none of the code of Tests #153 to #160, only their saved data: the ranks of the figures, the frozen returns and VIX. The learned halves
are trained again here with LightGBM. Takes about seven minutes. Part 2 explains years that are already spent; it is no new evidence.
"""
import csv
import os
import warnings

import lightgbm
import numpy as np
import pandas as pd
from scipy.stats import kendalltau

warnings.filterwarnings("ignore")
os.chdir(os.path.dirname(os.path.abspath(__file__)))
FIGURES = "earn_y sales_y oper_y cash_y free_y book_y g_quarter g_last profit_jump margin on_equity cash_on_assets turn paper assets_up outside_money spending own money liquid unsteady shares_up".split()
GROUPS = (dict(earn_y=1, sales_y=1, oper_y=1, cash_y=1, book_y=1), dict(free_y=1, outside_money=-1), dict(g_quarter=1, g_last=1, profit_jump=1),
          dict(margin=1, on_equity=1, cash_on_assets=1, turn=1), dict(assets_up=-1, spending=-1, shares_up=-1), dict(paper=-1, unsteady=-1))
GRADES = ("simple", "learned", "full", "formula")
HOLD, AHEAD = 60, 20


# ---------------------------------------------------------------- returns
z = np.load("../test-153/later-prices.npz")
DAYS = z["dates"].astype(str)
RAW = np.where(z["points"] == -32768, np.nan, z["points"] / 1e4)
listed = np.zeros(RAW.shape, bool)
for k, i in enumerate(z["entry"]):
    listed[i:(z["entry"][k + 1] if k + 1 < len(z["entry"]) else len(RAW))] = z["listed"][k]
ON = listed & np.isfinite(RAW)
R = RAW.copy()                                                               # a move beyond 35% that the next day undoes is a bad print
x = np.log1p(np.clip(np.nan_to_num(RAW), -0.95, 20))
after = np.vstack([x[1:], np.zeros((1, x.shape[1]))])
for i, j in zip(*np.where((np.abs(x) > 0.35) & (np.abs(x + after) < 0.3 * np.abs(x)))):
    if i + 1 < len(R):
        R[i + 1, j], R[i, j] = np.expm1(x[i, j] + x[i + 1, j]), 0.0
STEP = np.clip(np.log1p(np.clip(np.nan_to_num(R), -0.95, 20)), -3, 1.4)
PATH = np.cumsum(STEP, axis=0)
SWING = pd.DataFrame(np.where(np.isfinite(R), np.clip(STEP, -0.7, 0.7), np.nan)).rolling(60, min_periods=45).std().to_numpy()


def rows():
    """The list of each week with its ranked figures, today's formula and what followed over 20 sessions."""
    a, b = np.load("rows-later-1.npz"), np.load("rows-later-2.npz")
    byte = lambda v: np.where(v == -128, np.nan, v / 250.0)                   # noqa: E731
    t = pd.DataFrame(byte(np.hstack([a["ranks"], b["ranks"]])), columns=FIGURES)
    t["i"], t["n"], t["size"], t["sector"] = a["i"].astype(int), a["name"].astype(int), byte(a["size"]), a["sector"]
    t["formula"] = 3.0 * a["value_vote"] + a["fund_vote"] + 0.5 * np.nan_to_num(byte(a["cheap"]))
    t = t[~a["board"]].sort_values("i", kind="stable").reset_index(drop=True)
    i, n = t.i.to_numpy(), t.n.to_numpy()
    t["swing"], t["next"] = SWING[i, n], np.expm1(PATH[i + 1 + AHEAD, n] - PATH[i + 1, n])
    listwise = pd.DataFrame(np.where(np.isfinite(R), np.clip(R, -0.5, 0.5), np.nan))
    whole = pd.Series(np.nan_to_num(listwise.where(pd.DataFrame(ON)).mean(axis=1).to_numpy()))
    t["beta"] = listwise.rolling(250, min_periods=150).cov(whole).div(whole.rolling(250, min_periods=150).var(), axis=0).to_numpy()[i, n]
    return t


# ---------------------------------------------------------------- the grades
def trees(X, y, made, finished, cut):
    k = finished < cut
    weight = 1 / pd.Series(made[k]).map(pd.Series(made[k]).value_counts()).to_numpy()
    return [lightgbm.LGBMRegressor(n_estimators=150, learning_rate=0.05, num_leaves=8, max_depth=3, min_child_samples=2000, subsample=0.5, subsample_freq=1, colsample_bytree=0.6, reg_lambda=100,
                                   random_state=s, verbose=-1, n_jobs=2).fit(X[k], y[k], sample_weight=weight / weight.mean()) for s in range(1, 6)]


def place(t, v):
    return v.groupby(t.i).rank(pct=True).sub(0.5).fillna(0)


def grade(t):
    t["simple"] = sum(place(t, (t[list(g)] * pd.Series(g)).mean(axis=1)) for g in GROUPS)
    year, i = np.array([DAYS[k][:4] for k in t.i]), t.i.to_numpy()
    answer = place(t, t.next / t.swing).to_numpy()
    a, b = np.load("rows-old-1.npz"), np.load("rows-old-2.npz")
    old = np.hstack([a["ranks"], b["ranks"]])
    X = np.vstack([np.where(old == -128, np.nan, old / 250.0), t[FIGURES].to_numpy()]).astype("float32")
    y, made = np.concatenate([a["y"] / 2e4, answer]), np.concatenate([a["made"][a["at"]].astype(str), DAYS[i]])
    finished = np.concatenate([a["done"][a["at"]].astype(str), DAYS[np.minimum(i + 1 + AHEAD, len(DAYS) - 1)]])

    level = pd.DataFrame(np.where(np.isfinite(R) | ON, PATH, np.nan))         # the price half: four places in the list, the market, VIX
    mean21 = np.log(np.exp(level).ewm(span=21, min_periods=21).mean())
    inputs = [level.shift(21) - level.shift(252), (level - mean21) / SWING, (level - level.rolling(252, min_periods=200).max()) / SWING, pd.DataFrame(SWING)]
    inputs = [v.to_numpy() for v in inputs]
    was = np.vstack([np.zeros((1, ON.shape[1]), bool), ON[:-1]]) & np.isfinite(R)
    mean = np.where(was.sum(1) >= 50, np.where(was, np.clip(np.nan_to_num(R), -0.95, 5), 0).sum(1) / np.maximum(was.sum(1), 1), 0)
    market = pd.Series(np.cumsum(np.log1p(mean)))
    market = (market - market.rolling(200).mean()).to_numpy()
    fear = {r["DATE"]: float(r["CLOSE"]) for r in csv.DictReader(open("vix.csv"))}
    fear = pd.Series([fear.get(d, np.nan) for d in DAYS]).ffill()
    fear = (fear / fear.rolling(10).mean()).to_numpy()

    def table(d, who=None):
        names = np.where(ON[d] & np.all([np.isfinite(v[d]) for v in inputs], axis=0))[0]
        cols = []
        for v in inputs:
            ref, q = np.sort(v[d][names]), v[d][names if who is None else who]
            cols.append(np.where(np.isfinite(q), (np.searchsorted(ref, q, "left") + np.searchsorted(ref, q, "right")) / (2 * len(ref)) - 0.5, np.nan))
        return names, np.column_stack([*cols, np.full(len(cols[0]), market[d]), np.full(len(cols[0]), fear[d])]).astype("float32")

    P = []
    for f in ("2001-2009", "2010-2017"):
        q = np.load(f"../test-158/rows-{f}.npz")
        P.append((np.column_stack([q["ranks"] / 2e4, q["regime"][q["at"]]]).astype("float32"), q["y"] / 2e4, q["made"][q["at"]].astype(str), q["done"][q["at"]].astype(str)))
    for d in range(260, len(DAYS) - AHEAD - 2, 5):
        names, v = table(d)
        if DAYS[d] >= "2017-04-03" and len(names) >= 150:
            next_ = np.expm1(PATH[d + 1 + AHEAD][names] - PATH[d + 1][names]) / SWING[d][names]
            P.append((v, next_.argsort().argsort() / (len(names) - 1) - 0.5, np.full(len(names), DAYS[d]), np.full(len(names), DAYS[d + 1 + AHEAD])))
    P = [np.concatenate([p[k] for p in P]) for k in range(4)]

    t["learned"], t["price"] = np.nan, np.nan
    for yr in sorted(set(year)):
        cut = f"{int(yr) - 1}-11-26"
        company, prices = trees(X, y, made, finished, cut), trees(*P, cut)
        for d in np.unique(i[year == yr]):
            g = np.where(i == d)[0]
            t.loc[g, "learned"] = np.mean([b.predict(t.loc[g, FIGURES].to_numpy("float32")).argsort(kind="stable").argsort() for b in company], axis=0)
            v = table(d, t.n.to_numpy()[g])[1]
            ok = np.isfinite(v).all(axis=1)
            if ok.any():                                                      # the first weeks of 2017 have no twelve-month past yet and count as the middle
                t.loc[g[ok], "price"] = np.mean([b.predict(v[ok]).argsort(kind="stable").argsort() for b in prices], axis=0)
    t["full"] = place(t, t.learned) + place(t, t.price)
    return t


# ---------------------------------------------------------------- measuring
def cleaned(g):
    """The return per unit of swing without sector, market exposure, size, swing and their squares."""
    y = (g.next / g.swing).to_numpy()
    y = np.clip(y, np.median(y) - 4 * y.std(), np.median(y) + 4 * y.std())
    c = [g.beta.rank(pct=True).sub(0.5).fillna(0), g["size"].fillna(0), g.swing.rank(pct=True) - 0.5]
    A = np.column_stack([pd.get_dummies(g.sector).to_numpy(float), *c, *[v ** 2 for v in c]])
    return pd.Series(y - A @ np.linalg.lstsq(A, y, rcond=None)[0], g.index)


def t4(v):
    return float(np.mean([v[k::4].mean() / (v[k::4].std(ddof=1) / len(v[k::4]) ** 0.5) for k in range(4)]))


def t60(v):
    e = v - v.mean()
    return float(v.mean() / (((e @ e + 2 * sum((1 - k / 61) * (e[k:] @ e[:-k]) for k in range(1, 61))) / len(v)) / len(v)) ** 0.5)


def books(t, grade_):
    """A new book each week, equal money, bought at the next close, left alone for 60 sessions. Cost 0.10 on what is renewed."""
    best, group, n, sets = np.zeros(len(R)), np.zeros(len(R)), np.zeros(len(R)), []
    for d, g in t.groupby("i"):
        top = g.sort_values(grade_, ascending=False, kind="stable").n.to_numpy()[: max(1, round(0.2 * len(g)))]
        for who, out in ((top, best), (g.n.to_numpy(), group)):
            v = np.concatenate([[1.0], np.cumprod(1 + np.nan_to_num(np.clip(R[d + 2:d + 2 + HOLD][:, who], -0.95, 5)), axis=0).mean(axis=1)])
            out[d + 2:d + 2 + HOLD] += v[1:] / v[:-1] - 1
        n[d + 2:d + 2 + HOLD] += 1
        sets.append(set(top))
    cost = 0.10 * np.mean([2 * (1 - len(sets[k] & sets[k - 12]) / len(sets[k])) for k in range(12, len(sets))]) * AHEAD / HOLD
    k = n > 0
    return DAYS[k], best[k] / n[k], group[k] / n[k], cost


def yearly(r):
    return 100 * (np.prod(1 + r) ** (252 / len(r)) - 1)


def main():
    t = grade(rows())
    t["clean"] = t.groupby("i", group_keys=False)[["next", "swing", "beta", "size", "sector"]].apply(cleaned)
    weeks = t.groupby("i")
    late = DAYS[np.array(sorted(t.i.unique()))] >= "2021"
    print(f"{len(t)} rows, {t.i.nunique()} weekly dates, {DAYS[t.i.min()]} to {DAYS[t.i.max()]}")
    print("1. THE VERDICT AGAIN")
    for g in GRADES:
        o = weeks.apply(lambda h, g=g: np.corrcoef(h[g].rank(), h.clean.rank())[0, 1]).to_numpy()
        print(f"  order, whole list, {g:8s} {o.mean():+.4f} (t {t4(o):.1f}) | to 2020 {o[~late].mean():+.4f} | from 2021 {o[late].mean():+.4f}")
    jumpy = t[weeks.swing.rank(method="first") - 1 > (weeks.swing.transform("size") - 1) * 2 / 3]
    for name, part in (("jumpiest third", jumpy), ("whole list", t)):
        for g in GRADES:
            d, best, group, cost = books(part, g)
            v = 2000 * (best - group) - cost
            print(f"  money, {name}, {g:8s} {v.mean():+.2f} points per 20 sessions after costs (t {t60(v):.1f}) | to 2020 {v[d < '2021'].mean():+.2f} | from 2021 {v[d >= '2021'].mean():+.2f} | {yearly(best - cost / 2000):.1f}% a year, group {yearly(group):.1f}%")
    q = np.load("board-returns.npz")
    q = pd.Series(q["board_return"][:, list(q["board"].astype(str)).index("QQQ")], q["days"].astype(str)).reindex(d).fillna(0).to_numpy()
    print(f"  QQQ with dividends over the same days: {yearly(q):.1f}% a year")

    print("2. WHY THE ORDER MADE NO MONEY")
    t["points"], t["third"] = 100 * t.next, "middle"
    for g in GRADES:
        print(f"  {g:8s} names the better of two stocks {50 + 50 * weeks.apply(lambda h, g=g: kendalltau(h[g], h.clean)[0]).mean():.1f} times out of 100")
    j = t.loc[jumpy.index].copy()
    r = j.groupby("i").points.rank(pct=True)
    print(f"  jumpiest third: {j.groupby('i').points.mean().mean():.2f} points per 20 sessions; without the best 5% of names each week {j.points[r <= 0.95].groupby(j.i).mean().mean():.2f}; those names made {j.points[r > 0.95].mean():.0f}")
    for g in GRADES:
        k = j.groupby("i")[g].rank(pct=True, method="first") > 0.8
        print(f"  best fifth by {g:8s} holds {100 * (r[k] > 0.95).mean():.1f}% best names (chance {100 * (r > 0.95).mean():.1f}%) and {100 * (r[k] <= 0.05).mean():.1f}% worst names (chance {100 * (r <= 0.05).mean():.1f}%)")
    for name, k in (("largest third", t["size"].fillna(0) > 1 / 6), ("middle third", t["size"].fillna(0).abs() <= 1 / 6), ("smallest third", t["size"].fillna(0) < -1 / 6)):
        o = t[k].groupby("i").apply(lambda h: np.corrcoef(h.full.rank(), h.clean.rank())[0, 1]).to_numpy()
        d, best, group, cost = books(t[k], "full")
        v = 2000 * (best - group) - cost
        print(f"  {name} by size, full grade: order {o.mean():+.4f} (t {t4(o):.1f}), money {v.mean():+.2f} (t {t60(v):.1f})")


if __name__ == "__main__":
    main()
