#!/usr/bin/env python3
"""Test #169: the whole design space of the grade at once, on companies the system never graded.

  python3 space.py selftest
  python3 space.py look  --bars bars.npz                              old years only: which way each piece points, and which system is best there
  python3 space.py run   --bars bars.npz --out DIR                    the unseen years, once, every system
  python3 space.py board --bars bars.npz --out DIR                    how slow the letter is, and the board on the new scale. Reads no return

bars.npz comes from test-165/free_check.py bars. What is judged and how: ../test-169-registration.md. Why these pieces: audit.md
"""
import argparse
import json
import os
import pickle
import sys
import warnings

import numpy as np
import pandas as pd
from scipy.stats import rankdata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("test-165", "test-162", "test-160", "test-158", "test-155", "test-151", "test-145")]
import figures as fg  # noqa: E402
import free_check as fc  # noqa: E402
import grade_changes as gc  # noqa: E402
import grade_model as gm  # noqa: E402
import market_dial as md  # noqa: E402
import pick_model as pm  # noqa: E402

warnings.filterwarnings("ignore")
at = lambda *p: os.path.join(HERE, "..", *p)                                 # noqa: E731
WEEK, HORIZONS, COST = 5, (5, 10, 20), 0.10                                  # percent of what is traded, each side
FRAMES = {"daily": (1, 50, 21, 14, 20, 60, 50), "weekly": (5, 40, 21, 14, 20, 60, 40), "monthly": (21, 12, 10, 14, 12, 30, 15)}      # step, average, EMA, RSI, low, bars used, bars needed
READINGS = ("trend", "ema", "rsi", "support")
SPEEDS = (5, 10, 20, 60)
HALF_LIFE = 30                                                               # sessions
BLOCK = 13                                                                   # weeks that stay together when t is measured


# ---------------------------------------------------------------- helpers
def place(v):
    """Place in the list of the day from -0.5 to 0.5, ties share. What is missing stays missing."""
    v = np.asarray(v, float)
    out, ok = np.full(len(v), np.nan), np.isfinite(v)
    if ok.sum() > 1:
        out[ok] = (rankdata(v[ok]) - 1) / (ok.sum() - 1) - 0.5
    return out


def zero(v):
    return np.nan_to_num(v, nan=0.0)


def corr(a, b):
    a, b = a - a.mean(), b - b.mean()
    s = np.sqrt((a @ a) * (b @ b))
    return float(a @ b / s) if s > 0 else 0.0


def blocks(D):
    """Sums of each column, less its average, over 13 weeks in a row."""
    D = np.asarray(D, float)
    ok = np.isfinite(D)
    d = np.where(ok, D - np.nanmean(np.where(ok, D, np.nan), axis=0), 0.0)
    return np.add.reduceat(d, np.arange(0, len(d), BLOCK), axis=0), ok.sum(0)


def t_values(D):
    """Average of each column and its t, with 13 weeks counted as one reading."""
    S, n = blocks(D)
    m = np.nanmean(np.where(np.isfinite(D), D, np.nan), axis=0)
    return m, m * n / np.sqrt((S ** 2).sum(0))


def best_by_luck(D, draws=4000, seed=169):
    """The largest t that as many worthless columns with the same ups and downs would reach, draw by draw."""
    S, _ = blocks(D)
    A = np.random.default_rng(seed).choice([-1.0, 1.0], (draws, len(S))) @ S
    t = A / np.sqrt(np.maximum((S ** 2).sum(0) - A ** 2 / len(S), 1e-12))    # each draw with its own error, as for the real columns. Without that noise passes twice as often as it should
    return t.max(1), np.abs(t).max(1)


# ---------------------------------------------------------------- chart strength
def readings(bars, swing, average, ema, rsi, low):
    """bars: log prices, oldest first, one column for each company. Four readings of strength, distances in units of the usual swing of one bar."""
    n, last = len(bars), bars[-1]
    a = 2 / (ema + 1)
    w = (1 - a) ** np.arange(n - 1, -1, -1)
    d = np.diff(bars, axis=0)
    g = (1 - 1 / rsi) ** np.arange(len(d) - 1, -1, -1)
    up, down = g @ np.where(d > 0, d, 0), g @ np.where(d < 0, -d, 0)
    with np.errstate(all="ignore"):
        return {"trend": (last - bars[-average:].mean(0)) / swing, "ema": (last - w @ bars / w.sum()) / swing, "rsi": 100 * up / (up + down), "support": (last - bars[-low:].min(0)) / swing}


def charts(path, first, i, swing, names):
    """Places of the four readings on daily, weekly and monthly bars that all end at session i. first: first session with a price."""
    out = {}
    for frame, (step, average, ema, rsi, low, use, need) in FRAMES.items():
        age = (i - first[names]) // step + 1                                 # complete bars a company has
        n = min(use, i // step + 1)
        r = {k: np.full(len(names), np.nan) for k in READINGS}
        for m in ({n, need} if frame != "monthly" else set(range(need, n + 1, 5)) | {n}):       # companies with a shorter history use fewer bars
            who = np.where((age >= m) & (age < (m + 5 if frame == "monthly" and m < n else 10 ** 9 if m == n else n)))[0]
            if len(who) and m >= need:
                x = readings(path[i - step * np.arange(m - 1, -1, -1)][:, names[who]], swing[names[who]] * step ** 0.5, average, ema, rsi, low)
                for k in READINGS:
                    r[k][who] = x[k]
        p = {f"{frame} {k}": place(v) for k, v in r.items()}
        z = np.column_stack(list(p.values()))
        out |= p | {frame: place(np.where(np.isfinite(z).sum(1) >= 3, np.nanmean(z, 1), np.nan)), f"{frame} ema raw": r["ema"]}
    return out


# ---------------------------------------------------------------- the two eras
def lengthen(w, old):
    """Older prices of the same companies in front of the later ones, so that monthly charts start on time. Same company: daily returns agree to 0.9 or better where both sources have it."""
    start = int(np.searchsorted(old["days"], w["days"][0]))
    col = {n: k for k, n in enumerate(old["names"])}
    both = [d for d in old["days"][start:] if d in set(w["days"])]
    a, b = np.searchsorted(old["days"], both), np.searchsorted(w["days"], both)
    log, seen, joined = np.zeros((start, len(w["names"]))), np.zeros((start, len(w["names"])), bool), 0
    for k, n in enumerate(w["names"]):
        j = col.get(n)
        if j is None:
            continue
        x, y = old["R"][a, j], w["R"][b, k]
        ok = np.isfinite(x) & np.isfinite(y)
        if ok.sum() >= 60 and np.corrcoef(x[ok], y[ok])[0, 1] > 0.9:
            log[:, k], seen[:, k], joined = old["log"][:start, j], np.isfinite(old["R"][:start, j]), joined + 1
    path = np.cumsum(np.vstack([log, w["log"]]), axis=0)
    have = np.vstack([seen, np.isfinite(w["R"])])
    return path, np.where(have.any(0), have.argmax(0), 10 ** 6), start, joined


def filing_age(q):
    """Sessions since a company's figures last changed, seen from the figures that do not depend on its price: a new filing moves many of them at once."""
    free = [fg.INPUTS.index(k) for k in ("g_quarter", "g_last", "profit_jump", "margin", "on_equity", "cash_on_assets", "turn", "assets_up", "own", "money", "liquid", "paper")]
    d = pd.DataFrame({"i": q["i"], "name": q["name"]}).reset_index()
    X, out = q["X"][:, free], np.full(len(d), np.nan)
    d = d.sort_values(["name", "i"], kind="stable")
    idx, name, day = d["index"].to_numpy(), d.name.to_numpy(), d.i.to_numpy()
    last, since = -1, 0
    for a, b in zip(range(-1, len(idx) - 1), range(len(idx))):
        if name[b] != last:
            last, since = name[b], day[b] - 32                               # first seen: taken as half a quarter old
        else:
            move = np.abs(X[idx[b]] - X[idx[a]])
            if day[b] - day[a] > 40 or np.nanmedian(move) > 0.012:
                since = day[b]
        out[idx[b]] = day[b] - since
    return out


def era(which, bars):
    """Every weekly date of one era: the list, the places of every piece, and what is needed to judge them."""
    old = fc.old_world(bars)
    if which == "old":
        w, q = old, gm.load_rows(at("test-160", "rows-old"))
        path, shift, joined = w["path"], 0, len(w["names"])
        first = np.where(np.isfinite(w["R"]).any(0), np.isfinite(w["R"]).argmax(0), 10 ** 6)
    else:
        w, q = fc.enrich(gm.later_world(at("test-153", "later-prices.npz"), at("test-160", "board-returns.npz"), at("test-160", "vix.csv"))), gm.load_rows(at("test-160", "rows-later"))
        path, first, shift, joined = lengthen(w, old)
    q = {k: q[k] for k in ("i", "name", "ranks", "value_vote", "fund_vote", "cheap", "size", "sector", "board")}
    q["i"], q["name"], q["X"], q["cheap"], q["size"] = q["i"].astype(int), q["name"].astype(int), gm.unpack(q["ranks"]), gm.unpack(q["cheap"]), gm.unpack(q["size"])
    age = filing_age(q)
    days, _, qqq, _ = md.qqq()
    level = pd.Series(np.cumsum(np.log1p(qqq)), days).reindex(w["days"]).ffill().bfill().to_numpy()
    out = []
    for i in np.unique(q["i"]):
        rows = np.where((q["i"] == i) & ~q["board"])[0]
        guests = np.where((q["i"] == i) & q["board"])[0]
        n = q["name"][rows]
        d = {"i": int(i), "day": str(w["days"][i]), "list": n, "swing": place(w["x"]["swing"][i][n]), "size": place(q["size"][rows]), "beta": place(w["beta"][i][n]), "sector": q["sector"][rows], "X": q["X"][rows],
             "value_vote": q["value_vote"][rows], "fund_vote": q["fund_vote"][rows], "up": bool(w["market"][i] > 0), "state": (float(w["market"][i]), float(w["vix"][i])), "raw_swing": w["x"]["swing"][i][n]}
        # value: cheap on price to sales against the industry and against companies of the same size, as in the live formula
        cheap, size, own = q["cheap"][rows], q["size"][rows], pd.Series(q["cheap"][rows])
        third = np.clip(np.floor((zero(size) + 0.5) * 3), 0, 2)
        against = [cheap - own.groupby(g).transform("median").to_numpy() for g in (d["sector"], third)]
        d["value"] = place(place(against[0]) + place(against[1]))
        growth = np.nanmean(np.column_stack([d["X"][:, fg.INPUTS.index(k)] for k in ("g_quarter", "g_last")]), axis=1)
        d["fundamentals"] = place(growth)
        d["fading"] = d["fundamentals"] * 0.5 ** (zero(age[rows]) / HALF_LIFE)
        d["age"] = age[rows]
        for k in SPEEDS:                                                     # the industry's lead over the list, the company itself left out
            r = pd.Series(w["path"][i][n] - w["path"][i - k][n])
            g = r.groupby(d["sector"])
            d[f"rotation {k}"] = place(((g.transform("sum") - r) / np.maximum(g.transform("size") - 1, 1) - r.mean()).to_numpy())
        d |= charts(path, first, i + shift, w["x"]["swing"][i], n)
        d["letter"] = pd.Series(gc.letter(pd.Series(d["value_vote"]), pd.Series(d["fund_vote"]))).map({"A": 2, "B": 1, "C": 0}).to_numpy(float)
        d["guests"] = {"name": q["name"][guests], "value_vote": q["value_vote"][guests], "fund_vote": q["fund_vote"][guests], "cheap": q["cheap"][guests], "size": q["size"][guests], "sector": q["sector"][guests], "X": q["X"][guests]}
        out.append(d)
    return {"w": w, "dates": out, "qqq": level, "joined": joined, "path": path, "first": first, "shift": shift}


def clean(d, r):
    """What is left of the returns of one date after market exposure, size and swing. Industry stays in, or rotation could never count."""
    mid, wide = np.median(r), r.std()
    x = [zero(d[k]) for k in ("beta", "size", "swing")]
    A = np.column_stack([np.ones(len(r)), *x, *[v ** 2 for v in x]])
    y = np.clip(r, mid - 4 * wide, mid + 4 * wide)
    return y - A @ np.linalg.lstsq(A, y, rcond=None)[0]


def answers(E):
    """What followed, bought at the next close: 5, 10 and 20 sessions, cleaned, as places."""
    path = E["w"]["path"]
    for d in E["dates"]:
        i, n = d["i"], d["list"]
        for h in HORIZONS:
            d[f"after {h}"] = place(clean(d, np.expm1(path[i + 1 + h][n] - path[i + 1][n]) / d["raw_swing"])) if i + 1 + h < len(path) else None


def order(E, key, h):
    """Rank correlation of a piece with what followed, date by date."""
    return np.array([corr(zero(place(d[key])), zero(d[f"after {h}"])) if d[f"after {h}"] is not None and np.isfinite(d[key]).sum() > 100 else np.nan for d in E["dates"]])


def table(E, keys, halves=None):
    """Order and t of every piece at every horizon, with the t of each half."""
    rows = {}
    half = len(E["dates"]) // 2
    for k in keys:
        for h in HORIZONS:
            v = order(E, k, h)[:, None]
            m, t = t_values(v)
            rows[k, h] = (float(m[0]), float(t[0]), float(np.nanmean(v[:half])), float(np.nanmean(v[half:])), v[:, 0])
    return rows


def show(rows, keys):
    for k in keys:
        print(f"  {k:18s} " + " | ".join(f"{h:2d}: {rows[k, h][0]:+.4f} (t {rows[k, h][1]:+.1f}) {rows[k, h][2]:+.3f} {rows[k, h][3]:+.3f}" for h in HORIZONS))


# ---------------------------------------------------------------- scores
LIVE = {"value": 3.0, "fundamentals": 1.0, "rotation": 0.5}
CHOICE = {"rotation": 10, "fading": False, "daily": -1, "weekly": 1, "monthly": 1}          # from the old years, by the rules in audit.md
WEIGHTS = {"no charts": 0.0, "charts equal": None, "charts half": 0.5}
SCORES = ("letter", "scale, no charts", "scale, charts equal", "scale, charts half", "scale, daily only", "scale, weekly only", "scale, monthly only", "charts all", "charts daily", "charts weekly", "charts monthly",
          "change, no charts", "change, charts equal", "change, charts half", "learned")
EXITS, SCOPES, COUNTS, SIZES, REGIMES = ("5", "10", "20", "score", "ema"), ("all", "jumpy", "large"), ("fifth", "20"), ("equal", "calm"), ("always", "uptrend")


def total(d, weight, frames, choice=CHOICE):
    """The continuous grade: every part a place from worst to best, weighted. weight: share of the charts, or None for the same share as each other part. Missing parts count as the middle."""
    part = {"value": zero(d["value"]), "fundamentals": zero(d["fading" if choice["fading"] else "fundamentals"]), "rotation": zero(d[f"rotation {choice['rotation']}"])}
    chart = zero(place(sum(choice[f] * zero(d[f]) for f in frames)))
    if weight is None:
        return (sum(part.values()) + chart) / 4
    return (1 - weight) * sum(LIVE[k] * v for k, v in part.items()) / sum(LIVE.values()) + weight * chart


def scores(E, choice=CHOICE):
    before, frames = {}, tuple(FRAMES)
    for d in E["dates"]:
        for name, w in WEIGHTS.items():
            d[f"scale, {name}"] = x = total(d, w, frames, choice)
            last = before.get(name)
            d[f"change, {name}"] = np.full(len(x), np.nan) if last is None else x - pd.Series(last[1], last[0]).reindex(d["list"]).to_numpy()
            before[name] = (d["list"], x)
        for f in FRAMES:
            d[f"scale, {f} only"] = total(d, None, (f,), choice)
            d[f"charts {f}"] = choice[f] * zero(d[f])
        d["charts all"] = zero(place(sum(choice[f] * zero(d[f]) for f in FRAMES)))


def inputs(d):
    """Everything the learned score sees: 22 company figures, 12 chart readings, 4 rotations, the state of the market."""
    x = [d["X"], *[d[f"{f} {r}"][:, None] for f in FRAMES for r in READINGS], *[d[f"rotation {k}"][:, None] for k in SPEEDS], np.tile(d["state"], (len(d["list"]), 1))]
    return np.hstack(x).astype("float32")


def learn(eras, first, small=False):
    """The learned score: 150 small trees, five seeds, trained anew each January on every row whose 20-session answer was complete by November 25. eras in time order; scores the last one."""
    import lightgbm
    rows = []
    for E in eras:
        path, days = E["w"]["path"], E["w"]["days"]
        for d in E["dates"]:
            i, n = d["i"], d["list"]
            y = place(np.expm1(path[i + 21][n] - path[i + 1][n]) / d["raw_swing"]) if i + 21 < len(path) else np.full(len(n), np.nan)
            rows.append((str(days[i + 21]) if i + 21 < len(path) else "9999", inputs(d), y))
    done, models = np.array([r[0] for r in rows]), {}
    settings = dict(pm.TREES, min_child_samples=300) if small else pm.TREES
    for d in eras[-1]["dates"]:
        year = d["day"][:4]
        if d["day"] < first:
            d["learned"] = np.full(len(d["list"]), np.nan)
            continue
        if year not in models:
            use = [r for r, k in zip(rows, done < f"{int(year) - 1}-11-26") if k and np.isfinite(r[2]).all()]
            X, y, w = np.vstack([r[1] for r in use]), np.concatenate([r[2] for r in use]), np.concatenate([np.full(len(r[2]), 1 / len(r[2])) for r in use])
            models[year] = [lightgbm.LGBMRegressor(**dict(settings, random_state=k)).fit(X, y, sample_weight=w / w.mean()).booster_ for k in ((1,) if small else gm.SEEDS)]
        d["learned"] = place(np.mean([rankdata(b.predict(inputs(d))) for b in models[year]], axis=0))


# ---------------------------------------------------------------- whole systems
def market(E):
    """Growth of every company and of QQQ from one weekly purchase to the next, always from the close after the decision."""
    path, q = E["w"]["path"], E["qqq"]
    i = np.array([d["i"] for d in E["dates"]])
    keep = i + 1 + WEEK < len(path)
    assert (np.diff(i) == WEEK).all(), "a week is missing"
    return np.expm1(path[i[keep] + 1 + WEEK] - path[i[keep] + 1]), np.expm1(q[i[keep] + 1 + WEEK] - q[i[keep] + 1]), keep


def inside(d, scope):
    """The whole list, the third with the widest swing, or the third with the largest companies."""
    return d["swing"] > 1 / 6 if scope == "jumpy" else zero(d["size"]) > 1 / 6 if scope == "large" else np.ones(len(d["list"]), bool)


def holdings(E, key, exit_, scope, count, size, tie):
    """What is owned in each week, as shares of the money in stocks. One row a week, one column a company."""
    T, N = len(E["dates"]), len(E["w"]["names"])
    W, held, books = np.zeros((T, N), "float32"), np.zeros(0, int), []
    for t, d in enumerate(E["dates"]):
        s, n, own = d[key], d["list"], inside(d, scope)
        can = np.isfinite(s) & own
        if can.sum() < 40:
            books.append(None)
            held = np.zeros(0, int)
            continue
        want = 20 if count == "20" else max(1, int(round(0.20 * can.sum())))
        rank = np.lexsort((tie[n], -np.where(can, s, -9e9)))
        if exit_ in ("5", "10", "20"):
            pick = n[rank[:want]]
        else:
            where = {c: k for k, c in enumerate(n)}
            good = zero(place(np.where(own, s, np.nan))) >= 0 if exit_ == "score" else np.nan_to_num(d["daily ema raw"], nan=-1) >= 0
            stay = [c for c in held if c in where and good[where[c]]][:want]
            new = [c for c in n[rank[:can.sum()]] if c not in set(stay) and good[where[c]]][: want - len(stay)]
            pick = held = np.array([*stay, *new], int)
        if not len(pick):
            books.append(None)
            continue
        weight = np.ones(len(pick)) if size == "equal" else 1 / E["w"]["x"]["swing"][d["i"]][pick]
        books.append((pick, weight / weight.sum()))
        m = int(exit_) // WEEK if exit_ in ("5", "10", "20") else 1
        last = [b for b in books[-m:] if b is not None]
        for b in last:
            np.add.at(W[t], b[0], b[1] / len(last))
    return W


def result(W, G, q, on, cost=COST):
    """Weekly return after costs. Money that is not in stocks is in QQQ. Holdings are brought back to plan every week and every trade is paid."""
    W = W[: len(G)] * on[: len(G), None]
    grown = W * (1 + G)
    drift = np.vstack([np.zeros((1, W.shape[1])), (grown / np.maximum(1 + (W * G).sum(1) + (1 - W.sum(1)) * q, 0.05)[:, None])[:-1]])
    traded = np.abs(W - drift).sum(1)
    return (W * G).sum(1) + (1 - W.sum(1)) * q - cost / 100 * traded, traded


def space(E, scores=SCORES, seed=169):
    """Every system of the space: weekly return after costs, and trades."""
    G, q, keep = market(E)
    up = np.array([d["up"] for d in E["dates"]], float)
    tie, out, trades = np.random.default_rng(seed).random(len(E["w"]["names"])), {}, {}
    for key in scores:
        for scope in SCOPES:
            for count in COUNTS:
                for exit_ in EXITS:
                    for size in SIZES:
                        W = holdings(E, key, exit_, scope, count, size, tie)
                        for regime in REGIMES:
                            k = (key, scope, count, exit_, size, regime)
                            out[k], trades[k] = result(W, G, q, np.ones(len(W)) if regime == "always" else up)
    days = np.array([d["day"] for d in E["dates"]])[keep]
    base = {scope: np.array([G[t][d["list"][inside(d, scope)]].mean() for t, d in enumerate([d for d, k in zip(E["dates"], keep) if k])]) for scope in SCOPES}
    return {"days": days, "qqq": q, "list": base, "return": out, "traded": {k: float(np.mean(v)) for k, v in trades.items()}, "up": up[keep]}


def yearly(r):
    return float(100 * np.expm1(np.log1p(r).mean() * 252 / WEEK))


def fall(r):
    g = np.cumsum(np.log1p(r))
    return float(100 * (1 - np.exp((g - np.maximum.accumulate(np.concatenate([[0.0], g]))[1:]).min())))


def cached(name, make):
    work = fc.WORK
    os.makedirs(work, exist_ok=True)
    f = os.path.join(work, f"space-{name}.pkl")
    if not os.path.exists(f):
        pickle.dump(make(), open(f, "wb"), protocol=5)
    return pickle.load(open(f, "rb"))


def old_era(bars):
    def make():
        E = era("old", bars)
        answers(E)
        scores(E)
        learn([E], "2013-01-02")
        return E
    return cached("old", make)


def look(bars):
    E = old_era(bars)
    keys = [*SCORES, "value", "fundamentals", "fading", *[f"rotation {k}" for k in SPEEDS], *FRAMES]
    print(f"{len(E['dates'])} weekly dates, {E['dates'][0]['day']} to {E['dates'][-1]['day']}, about {np.median([len(d['list']) for d in E['dates']]):.0f} companies")
    print("order after 5, 10 and 20 sessions: average, t, first and second half")
    show(table(E, keys), keys)
    S = space(E)
    names = list(S["return"])
    R = np.column_stack([S["return"][k] for k in names])
    lead, over = 100 * 252 / WEEK * (R - S["qqq"][:, None]), 100 * 252 / WEEK * (R - np.column_stack([S["list"][k[1]] for k in names]))
    ok = np.isfinite(R)
    for k, name in enumerate(names):
        if name[0] == "learned":                                             # no learned score before 2013
            early = S["days"] < "2013-01-02"
            lead[early, k], over[early, k] = np.nan, np.nan
    (mq, tq), (ml, tl) = t_values(lead), t_values(over)
    print(f"\n{len(names)} systems. QQQ {yearly(S['qqq']):.1f}% a year, the list {yearly(S['list']['all']):.1f}%, its jumpiest third {yearly(S['list']['jumpy']):.1f}%, its largest third {yearly(S['list']['large']):.1f}%")
    print(f"ahead of QQQ after costs: {(mq > 0).sum()}, of the list: {(ml > 0).sum()}. Best t against QQQ {tq.max():+.1f}, against the list {tl.max():+.1f}. Luck alone: best of as many reaches {np.quantile(best_by_luck(lead)[0], 0.975):.1f} and {np.quantile(best_by_luck(over)[0], 0.975):.1f} one time in forty")
    half = len(R) // 2
    h1, h2 = np.nanmean(over[:half], 0), np.nanmean(over[half:], 0)
    order_ = np.argsort(-tl)
    print("best 15 against the list: points a year against the list (t), halves, against QQQ (t), trades a week")
    for k in order_[:15]:
        print(f"  {' | '.join(names[k]):60s} {ml[k]:+5.1f} (t {tl[k]:+.1f}) {h1[k]:+5.1f} {h2[k]:+5.1f} | QQQ {mq[k]:+5.1f} (t {tq[k]:+.1f}) | {S['traded'][names[k]]:.2f}")
    good = [k for k in order_ if h1[k] > 0 and h2[k] > 0 and mq[k] > 0]
    mine = good[0] if good else order_[0]
    print("my system by rule 3:", names[mine], "" if good else "(none is ahead of QQQ)")
    for name, group in (("score", 0), ("list", 1), ("names", 2), ("exit", 3), ("size", 4), ("regime", 5)):
        print(f"  average against the list by {name}:", {v: round(float(ml[[k for k, n in enumerate(names) if n[group] == v]].mean()), 1) for v in dict.fromkeys(n[group] for n in names)})
    return S


# ---------------------------------------------------------------- the unseen years
MINE = {"large companies, no charts": ("scale, no charts", "large", "20", "score", "equal", "uptrend"), "jumpy companies, half charts": ("scale, charts half", "jumpy", "20", "score", "equal", "uptrend")}
LEVEL, AHEAD, T_MINE = 0.025, 2.0, 2.24                                      # after correcting for every try; points a year; two systems of my own


def later_era(bars):
    def make():
        E = era("later", bars)
        answers(E)
        scores(E)
        learn([old_era(bars), E], "2017-01-01")
        return E
    return cached("later", make)


def family(names, D, both=False):
    """Every column with its average, t, halves, and the chance that the best of as many worthless ones does as well (corrected p). both: a strong minus counts too."""
    D = np.asarray(D, float)
    m, t = t_values(D)
    one, two = best_by_luck(D)
    luck, seen, h = (two, np.abs(t), len(D) // 2) if both else (one, t, len(D) // 2)
    return {n: {"value": float(m[k]), "t": float(t[k]), "halves": [float(np.nanmean(D[:h, k])), float(np.nanmean(D[h:, k]))], "p": float((luck >= seen[k]).mean())} for k, n in enumerate(names)}


def judge(E, S=None):
    """All questions of the registration. E carries the answers and the scores."""
    o = {(k, h): order(E, k, h) for k in dict.fromkeys((*SCORES, "value", "fundamentals", "fading", *[f"rotation {k}" for k in SPEEDS], *[f"{f} {r}" for f in FRAMES for r in READINGS])) for h in HORIZONS}
    out, pairs = {}, lambda a, b: {f"{x} against {y}, {h}": o[x, h] - o[y, h] for x in a for y in b for h in HORIZONS}      # noqa: E731
    scale = [f"scale, {w}" for w in WEIGHTS]
    a = pairs(scale, ["letter"])
    out["A scale against letter"] = family(a, np.column_stack(list(a.values())))
    b = {f"{k}, {h}": o[k, h] for k in ("charts daily", "charts weekly", "charts monthly", "charts all") for h in HORIZONS}
    out["B timeframes"] = family(b, np.column_stack(list(b.values())), both=True)
    c = pairs(scale[1:], scale[:1])
    out["C weight of the charts"] = family(c, np.column_stack(list(c.values())))
    f = {f"{k}, {h}": v for (k, h), v in o.items()}
    out["every piece"] = family(f, np.column_stack(list(f.values())), both=True)
    S = space(E) if S is None else S
    names, K = list(S["return"]), 100 * 252 / WEEK
    R = np.column_stack([S["return"][k] for k in names])
    lead, over = K * (R - S["qqq"][:, None]), K * (R - np.column_stack([S["list"][k[1]] for k in names]))
    title = [" | ".join(k) for k in names]
    out["D against QQQ"], out["D against its own list"] = family(title, lead), family(title, over)
    twice = {k: K * (S["return"][k] - COST / 100 * S["traded"][k] - S["qqq"]) for k in names}
    passed = [n for n, k in zip(title, names) if (v := out["D against QQQ"][n])["p"] <= LEVEL and min(v["halves"]) > 0 and twice[k].mean() > 0]
    out["E mine"] = {}
    for n, k in MINE.items():
        r, v, w = S["return"][k], out["D against QQQ"][" | ".join(k)], out["D against its own list"][" | ".join(k)]
        x = {"growth": yearly(r), "qqq": yearly(S["qqq"]), "own_list": yearly(S["list"][k[1]]), "fall": fall(r), "fall_qqq": fall(S["qqq"]), "against_qqq": v, "against_list": w, "twice_the_cost": float(twice[k].mean()), "traded_a_week": S["traded"][k]}
        x["bars"] = {f"at least {AHEAD:.0f} points a year ahead of QQQ, t {T_MINE}": v["value"] >= AHEAD and v["t"] >= T_MINE, "ahead of QQQ in both halves": min(v["halves"]) > 0, "ahead of its own list in both halves": min(w["halves"]) > 0,
                     "still ahead of QQQ with twice the cost": x["twice_the_cost"] > 0}
        x["pass"] = bool(all(x["bars"].values()))
        out["E mine"][n] = x
    ok = lambda q, good=1: [n for n, v in q.items() if v["p"] <= LEVEL and min(np.sign(v["halves"][0]) * np.sign(v["value"]), np.sign(v["halves"][1]) * np.sign(v["value"])) > 0 and (good == 0 or v["value"] > 0)]      # noqa: E731
    out["verdict"] = {"A": ok(out["A scale against letter"]), "B": ok(out["B timeframes"], 0), "C": ok(out["C weight of the charts"]), "D": passed, "E": [n for n, v in out["E mine"].items() if v["pass"]]}
    out["growth"] = {"qqq": yearly(S["qqq"]), **{f"list, {k}": yearly(v) for k, v in S["list"].items()}}
    return out, S


def say(v, keys=None, digits=4):
    for k in keys or v:
        x = v[k]
        print(f"  {k:52s} {x['value']:+.{digits}f} (t {x['t']:+.1f}) halves {x['halves'][0]:+.{digits}f} {x['halves'][1]:+.{digits}f} | as good by luck, best of all tries: {100 * x['p']:.1f}%")


def run(bars, out):
    E = later_era(bars)
    print(f"{len(E['dates'])} weekly dates, {E['dates'][0]['day']} to {E['dates'][-1]['day']}, about {np.median([len(d['list']) for d in E['dates']]):.0f} companies, {E['joined']} with prices before 2016")
    v, S = judge(E)
    for q in ("A scale against letter", "B timeframes", "C weight of the charts"):
        print("\n" + q + ": order (rank correlation with what followed)")
        say(v[q])
    print("\nevery piece, order after 5, 10 and 20 sessions")
    show(table(E, [k for k in dict.fromkeys(n.rsplit(", ", 1)[0] for n in v["every piece"])]), [k for k in dict.fromkeys(n.rsplit(", ", 1)[0] for n in v["every piece"])])
    print("pieces that pass on their own, corrected for all:", [n for n, x in v["every piece"].items() if x["p"] <= LEVEL] or "none")
    Q, L = v["D against QQQ"], v["D against its own list"]
    print(f"\nD. {len(Q)} systems. Growth a year: {({k: round(x, 1) for k, x in v['growth'].items()})}")
    print(f"  ahead of QQQ after costs: {sum(x['value'] > 0 for x in Q.values())}; middle system {np.median([x['value'] for x in Q.values()]):+.1f} points a year. Ahead of its own list: {sum(x['value'] > 0 for x in L.values())}, middle {np.median([x['value'] for x in L.values()]):+.1f}")
    for name, q in (("against QQQ", Q), ("against its own list", L)):
        print(f"  best ten {name}, points a year")
        say(q, sorted(q, key=lambda k: -q[k]["t"])[:10], 1)
    print("\nE. my two systems")
    for n, x in v["E mine"].items():
        print(f"  {n}: {x['growth']:.1f}% a year, QQQ {x['qqq']:.1f}%, its list {x['own_list']:.1f}% | against QQQ {x['against_qqq']['value']:+.1f} (t {x['against_qqq']['t']:+.1f}), halves {x['against_qqq']['halves'][0]:+.1f} {x['against_qqq']['halves'][1]:+.1f} | against its list "
              f"{x['against_list']['value']:+.1f} (t {x['against_list']['t']:+.1f}), halves {x['against_list']['halves'][0]:+.1f} {x['against_list']['halves'][1]:+.1f} | deepest fall {x['fall']:.0f}%, QQQ {x['fall_qqq']:.0f}%")
        for k, good in x["bars"].items():
            print("    pass" if good else "    MISS", k)
    old = old_era(bars)
    P = space(old)
    a = np.array([100 * 252 / WEEK * np.nanmean((P["return"][k] - P["list"][k[1]])[P["days"] >= "2013-01-02"] if k[0] == "learned" else P["return"][k] - P["list"][k[1]]) for k in S["return"]])
    b = np.array([L[" | ".join(k)]["value"] for k in S["return"]])
    top = np.argsort(-a)[: len(a) // 10]
    v["old_against_unseen"] = {"agreement of the places": corr(rankdata(a), rankdata(b)), "best tenth on old years, lead over its list there": float(a[top].mean()), "the same systems on the unseen years": float(b[top].mean())}
    print("\ndoes a good past help a system?", {k: round(x, 2) for k, x in v["old_against_unseen"].items()})
    print("\nTEST #169, what passed:", v["verdict"])
    if out:
        json.dump(v, open(os.path.join(out, "results.json"), "w"), indent=1)
        t = pd.DataFrame([[*k, round(a[i], 2), round(b[i], 2), round(L[" | ".join(k)]["t"], 2), round(Q[" | ".join(k)]["value"], 2), round(Q[" | ".join(k)]["t"], 2), round(S["traded"][k], 3)] for i, k in enumerate(S["return"])],
                         columns=["score", "group", "names", "exit", "amounts", "market", "old years, against its list", "unseen, against its list", "t", "unseen, against QQQ", "t QQQ", "traded a week"])
        t.to_csv(os.path.join(out, "systems.csv.gz"), index=False, compression={"method": "gzip", "mtime": 0})


# ---------------------------------------------------------------- the board on the new scale, no return is read
def board(bars, out, show_name="IREN"):
    """How often letters and scale move, and every board company on both, each placed among all companies of the week. Tone and the board's own rotation are not in the data, so they are not in the letter here."""
    load = gm.load_rows
    gm.load_rows = lambda path: dict(load(path), board=np.zeros(len(load(path)["i"]), bool))
    try:
        E = era("later", bars)
    finally:
        gm.load_rows = load
    scores(E)
    names, D = E["w"]["names"].astype(str), E["dates"]
    table_ = lambda f: pd.DataFrame({d["day"]: pd.Series(f(d), names[d["list"]]) for d in D}).T      # noqa: E731
    L, V, X = table_(lambda d: d["letter"]), table_(lambda d: d["value_vote"]), table_(lambda d: 100 * (place(d["scale, charts half"]) + 0.5))
    both = L.notna() & L.shift(1).notna()
    changed = int(((L != L.shift(1)) & both).to_numpy().sum())
    year = L[L.index >= "2026"].dropna(axis=1)
    c = (L == 0).to_numpy()
    print(f"a letter changes once in {both.to_numpy().sum() / changed:.0f} weeks; the scale moves {np.nanmedian((X - X.shift(1)).abs().to_numpy()):.0f} places out of 100 in a middle week")
    print(f"2026: {100 * (year.nunique() == 1).mean():.0f}% of {year.shape[1]} companies kept one letter all year, {100 * (year == 0).all().mean():.0f}% were C all year. {100 * ((V == -1).to_numpy() & c).sum() / c.sum():.0f}% of all C come from the value vote alone")
    who = [str(n) for n in np.load(at("test-160", "board-returns.npz"))["board"].astype(str) if n != "QQQ"]
    d, rows = D[-1], []
    where = {n: k for k, n in enumerate(names[d["list"]])}
    hundred = lambda v: int(round(100 * (v + 0.5))) if np.isfinite(v) else None                       # noqa: E731
    for n in who:
        if n in where:
            k = where[n]
            rows.append((n, "CBA"[int(d["letter"][k])], hundred(place(d["scale, charts half"])[k]), hundred(d["monthly"][k]), hundred(d["weekly"][k]), hundred(d["daily"][k]), hundred(d["value"][k]), hundred(d["fundamentals"][k])))
    B = pd.DataFrame(rows, columns=["company", "letter", "scale", "month chart", "week chart", "day chart", "cheap", "sales growth"]).sort_values("scale", ascending=False)
    print(f"\nthe board on {d['day']}, places out of 100 among {len(d['list'])} companies. Information, not advice: the order carries very little")
    print(B.to_string(index=False))
    one, j = [], list(names).index(show_name)
    for d in D:
        if d["day"] >= "2026":
            n = d["list"] if j in d["list"] else np.append(d["list"], j)
            x, k = charts(E["path"], E["first"], d["i"] + E["shift"], E["w"]["x"]["swing"][d["i"]], n), list(n).index(j)
            one.append((d["day"], *(hundred(x[f][k]) for f in ("monthly", "weekly", "daily"))))
    P = pd.DataFrame(one, columns=["day", "month chart", "week chart", "day chart"])
    if out:
        B.to_csv(os.path.join(out, "board.csv"), index=False)
        P.to_csv(os.path.join(out, "iren-2026.csv"), index=False)
    print(f"\n{show_name} in 2026:", P.iloc[::6].to_string(index=False), sep="\n")


# ---------------------------------------------------------------- the self-test
def made_up(seed, T=700, N=260, lead=0.0):
    """A world without any pattern, or with a planted one: what the daily chart says is followed by `lead` swings in five sessions."""
    rng = np.random.default_rng(seed)
    swing = rng.uniform(0.01, 0.04, N)
    R = swing * rng.standard_normal((T, N)) + 0.008 * rng.standard_normal((T, 1))
    log, path = np.log1p(np.clip(R, -0.9, 3)), None
    E = {"dates": [], "joined": 0, "shift": 0, "first": np.zeros(N, int)}
    sector, size = rng.integers(0, 8, N), rng.standard_normal(N)
    path = np.cumsum(log, axis=0)
    for i in range(330, T - 25, WEEK):
        n = np.arange(N)
        d = {"i": i, "day": f"{2000 + i // 250}-{(i % 250) // 21 + 1:02d}-{(i % 250) % 21 + 1:02d}", "list": n, "swing": place(swing), "size": place(size), "beta": place(rng.standard_normal(N)), "sector": sector, "raw_swing": swing, "up": bool(rng.random() > 0.3), "state": (0.0, 1.0),
             "X": rng.uniform(-0.5, 0.5, (N, 22)), "value": place(rng.standard_normal(N)), "fundamentals": place(rng.standard_normal(N)), "letter": rng.integers(0, 3, N).astype(float)}
        d["fading"], d["learned"] = d["fundamentals"], place(rng.standard_normal(N))
        d |= {f"rotation {k}": place(rng.standard_normal(N)) for k in SPEEDS} | charts(path, E["first"], i, swing, n)
        if lead:
            push = lead * zero(d["daily"]) * swing / WEEK * CHOICE["daily"]
            log[i + 2:i + 2 + WEEK] += push
            path = np.cumsum(log, axis=0)
        E["dates"].append(d)
    E["w"], E["qqq"] = {"path": path, "names": np.arange(N).astype(str), "days": np.arange(T).astype(str), "x": {"swing": np.tile(swing, (T, 1))}}, np.cumsum(np.full(T, 0.0004))
    answers(E)
    scores(E)
    return E


def selftest():
    rng = np.random.default_rng(3)
    x = np.cumsum(0.01 * rng.standard_normal((400, 1)), axis=0)
    s = pd.Series(x[:, 0])
    got = readings(x[-60:], np.array([0.01]), 50, 21, 14, 20)
    up, down = s.diff()[-59:].clip(lower=0), -s.diff()[-59:].clip(upper=0)
    ew = lambda v, a: v.ewm(alpha=a).mean().iloc[-1]                          # noqa: E731
    assert abs(got["trend"][0] - (s.iloc[-1] - s[-50:].mean()) / 0.01) < 1e-9 and abs(got["ema"][0] - (s.iloc[-1] - ew(s[-60:], 2 / 22)) / 0.01) < 1e-9, "average or EMA"
    assert abs(got["rsi"][0] - (100 - 100 / (1 + ew(up, 1 / 14) / ew(down, 1 / 14)))) < 1e-9 and abs(got["support"][0] - (s.iloc[-1] - s[-20:].min()) / 0.01) < 1e-9, "RSI or support"
    path, swing, first = np.cumsum(0.02 * rng.standard_normal((900, 80)), axis=0), np.full(80, 0.02), np.zeros(80, int)
    first[:10] = 700                                                         # ten companies are too young for monthly charts
    later = path.copy()
    later[601:] += 5 * rng.standard_normal((299, 80))
    a, b = (charts(p, first * 0, 600, swing, np.arange(80)) for p in (path, later))
    assert all(np.array_equal(a[k], b[k], equal_nan=True) for k in a), "a later price changed a chart"
    c = charts(path, first, 899, swing, np.arange(80))
    assert np.isnan(c["monthly"][:10]).all() and np.isfinite(c["monthly"][10:]).all() and np.isfinite(c["daily"]).all(), "history"
    by_hand = [(path[899, 40] - path[899 - 21 * np.arange(12), 40].mean()) / (0.02 * 21 ** 0.5), (path[899, 41] - path[899 - 5 * np.arange(20), 41].min()) / (0.02 * 5 ** 0.5)]
    m = readings(path[899 - 21 * np.arange(29, -1, -1)], swing * 21 ** 0.5, 12, 10, 14, 12)["trend"][40], readings(path[899 - 5 * np.arange(59, -1, -1)], swing * 5 ** 0.5, 40, 21, 14, 20)["support"][41]
    assert np.allclose(by_hand, m), "monthly and weekly bars"
    W, G, q = np.array([[0.5, 0.5], [1.0, 0.0]]), np.array([[0.10, -0.10], [0.05, 0.0]]), np.array([0.01, 0.02])
    r, t = result(W, G, q, np.array([1.0, 1.0]))
    assert np.allclose(t, [1.0, 0.45 + 0.45]) and np.allclose(r, [0.0 - 0.001, 0.05 - 0.0009]), "costs"
    r, t = result(W, G, q, np.array([1.0, 0.0]))
    assert np.allclose(r[1], 0.02 - 0.001) and np.allclose(t[1], 1.0), "back to QQQ"
    quiet = [min(x["p"] for x in family([str(k) for k in range(60)], rng.standard_normal((480, 60))).values()) for _ in range(200)]
    assert np.mean(np.array(quiet) <= 0.05) < 0.08, f"finds something in noise: {np.mean(np.array(quiet) <= 0.05)}"
    v = judge(made_up(1))[0]["verdict"]
    assert not any(v.values()), v
    v = judge(made_up(2, lead=1.2))[0]
    paid = v["D against its own list"]["charts daily | all | fifth | 5 | equal | always"]
    assert "charts daily, 5" in v["verdict"]["B"] and v["B timeframes"]["charts daily, 5"]["value"] > 0 and paid["t"] > 3 and paid["p"] < 0.05, (v["verdict"], paid)
    print(f"self-test passed. Noise passes {100 * np.mean(np.array(quiet) <= 0.05):.0f}% of the time at 5%. A planted pattern on the daily chart is found: order {v['B timeframes']['charts daily, 5']['value']:+.3f}, and in money: {paid['value']:+.0f} points a year (t {paid['t']:+.1f})")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=("selftest", "look", "run", "board"))
    for k in ("--bars", "--out"):
        p.add_argument(k)
    a = p.parse_args()
    {"selftest": selftest, "look": lambda: look(a.bars), "run": lambda: run(a.bars, a.out), "board": lambda: board(a.bars, a.out)}[a.what]()


if __name__ == "__main__":
    main()
