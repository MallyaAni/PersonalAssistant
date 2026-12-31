#!/usr/bin/env python3
"""Test #160: grades from raw company figures, with and without learning, with and without price. Built on old years, tested on years they never saw.

  python3 grade_model.py selftest
  python3 grade_model.py later --prices ../test-153/later-prices.npz --filings filings.csv.gz --closes closes.npz --returns board-returns.npz --ciks ciks-used.csv --out rows-later
  python3 grade_model.py picks --plan plan.json                      dates and names, reads no result
  python3 grade_model.py run   --plan plan.json --out DIR            the verdict

Three grades, each a place in the list of the day:
  simple   the average of six groups of raw figures: cheap, pays out, growing, profitable, careful, sound. Nothing is learned.
  learned  150 small trees on the same 22 raw figures (five seeds), trained from scratch each January on every row whose 20-session answer was complete.
  full     the average of the learned grade and the price and market half of Test #158, trained the same way on prices since 2001.
No letter, no vote, no tone. Why these inputs: analysis.md. Rules and bars: ../test-160-registration.md
"""
import argparse
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("test-158", "test-155", "test-151", "test-145"):
    sys.path.insert(0, os.path.join(HERE, "..", d))
sys.path.insert(0, HERE)
import figures as fg  # noqa: E402
import pick_model as pm  # noqa: E402

warnings.filterwarnings("ignore")
SEEDS, LEAST = (1, 2, 3, 4, 5), 11                                           # a name needs half of the 22 figures
COLUMNS = ("i", "name", "ranks", "value_vote", "fund_vote", "cheap", "board", "size", "sector")
BAR, BAR_T, COST = 0.30, {"simple": 2.5, "learned": 2.5, "full": 3.0}, pm.g.COST      # three questions; how the full grade's price half did is already known (#158)
SCOPES = ("jumpy", "all")
EVERY, AHEAD, HOLD = pm.EVERY, pm.AHEAD, 60                                  # a new book each week, held 60 sessions; results in points per 20 sessions
WAYS = (("market state added", dict(extra=True)), ("recent weeks count more", dict(half=1.0)))


# ---------------------------------------------------------------- later years: ranked inputs and the current formula, no result read
def grid(days, start, stop):
    first, last = max(61, int(np.searchsorted(days, start))), min(len(days) - AHEAD - 3, int(np.searchsorted(days, stop, side="right")) - 1)
    return range(first, last + 1, EVERY)


def share_table(d, splits):
    """Reported average share counts in today's units, and the middle one of the last three yearly changes."""
    out = []
    for sym, g in d.groupby("symbol", sort=False):
        later = [np.prod([r for day, r in splits.get(sym, []) if day > k] or [1.0]) for k in g.filed]     # counts are in the units of the filing day
        n, end = g.shares.to_numpy(float) * later, g.end.to_numpy()
        n[~(n > 0)] = np.nan
        change = np.full(len(g), np.nan)
        for i in range(len(g)):
            p = next((p for p in range(i - 1, -1, -1) if abs((end[i] - end[p]) / fg.DAY - 365) <= 20 and g.annual.iloc[p] == g.annual.iloc[i]), None)
            if p is not None and n[i] > 0 and n[p] > 0 and abs(np.log(n[i] / n[p])) <= np.log(4):
                change[i] = np.log(n[i] / n[p])
        mid = [np.median(x) if len(x := change[max(0, i - 2):i + 1][np.isfinite(change[max(0, i - 2):i + 1])]) >= 2 else np.nan for i in range(len(g))]
        out.append(pd.DataFrame({"symbol": sym, "end": end, "known": g.known.to_numpy(), "shares": pd.Series(n).ffill().to_numpy(), "shares_up": mid}))
    return pd.concat(out, ignore_index=True)


def later_world(prices, board, vix):
    """The frozen returns of Test #153, with the board's companies beside them, off the list. board: board-returns.npz from pack_closes.py."""
    z = np.load(prices)
    z = {k: z[k] for k in z.files}
    n = len(z["names"])
    if board:
        b = np.load(board)
        own = pd.DataFrame(b["board_return"], b["days"].astype(str), b["board"].astype(str)).reindex(z["dates"].astype(str)).to_numpy(float)
        z["points"] = np.hstack([z["points"], np.where(np.isfinite(own), np.round(np.clip(own, -0.99, 3.2) * 1e4), -32768).astype("int16")])
        z["listed"] = np.hstack([z["listed"], np.zeros((len(z["listed"]), own.shape[1]), bool)])
        z["names"] = np.array([*z["names"].astype(str), *b["board"].astype(str)])
    w = pm.world(z, pm.vix_series(os.path.expanduser(vix), z["dates"].astype(str)))
    return dict(w, board=np.arange(len(w["names"])) >= n)


def raw_table(d, splits):
    """Figures, share counts and industry of every filing, from the SEC table."""
    d = d.sort_values(["symbol", "end", "annual", "known"], kind="stable").reset_index(drop=True)
    F, S = fg.figures(d), share_table(d, splits)
    F[["shares", "shares_up"]] = S[["shares", "shares_up"]].to_numpy()
    return F, d.groupby("symbol").sic.last()


def ranked_rows(w, F, sic, closes, start, stop):
    """Every formation date: listed names, the ranks of their 22 figures, and the votes of the current formula. closes and shares are in the same units.
    The board's companies (w["board"]) are ranked against the list of the day. They never enter the list, its ranks or the training."""
    import grade_changes as gc
    out = {k: [] for k in COLUMNS}
    for i in grid(w["days"], start, stop):
        seen = np.isfinite(w["x"]["swing"][i]) & np.isfinite(closes[i])
        listed, guests = np.where(w["on"][i] & ~w["marked"] & ~w["board"] & seen)[0], np.where(w["board"] & seen)[0]
        names, n = np.concatenate([listed, guests]), len(listed)
        k = fg.latest(F, pd.Timestamp(str(w["days"][i])), w["names"][names])
        cap = closes[i][names] * k.shares.to_numpy(float)
        cap = np.where(cap > 0, cap, np.nan)
        x = fg.table(k, cap, k.shares_up.to_numpy(float))
        have = np.isfinite(x).sum(axis=1) >= LEAST
        size = pd.Series(np.log(cap), k.index)
        ps = size - np.log(k.sales.where(k.sales > 0))
        code = sic.reindex(k.index).fillna("9999")
        legs = pd.concat([gc.pct(k[c]) for c in ("g_quarter", "g_last", "accel")], axis=1)
        growth = legs.mean(axis=1).where(legs.notna().sum(axis=1) >= 2)
        ranked = np.vstack([fg.ranks(x[:n]), fg.against(x[:n], x[n:])])
        for key, v in (("name", names), ("ranks", ranked), ("i", np.full(len(names), i)), ("board", np.arange(len(names)) >= n), ("value_vote", gc.stance(gc.value_score(ps, size, code)).to_numpy()),
                       ("fund_vote", gc.stance(growth).to_numpy()), ("cheap", gc.pct(-ps).to_numpy()), ("size", fg.against(size.to_numpy(float)[:n, None], size.to_numpy(float)[:, None])[:, 0]),
                       ("sector", code.map(fg.sector).to_numpy())):
            out[key].append(v[have])
    return {k: np.concatenate(v) for k, v in out.items()}


def price_inputs(w, i, who):
    """The six inputs of Test #158 for any names, each ranked against the list of the day."""
    main = w["on"][i] & ~w["marked"] & ~w["board"] & np.all([np.isfinite(w["x"][k][i]) for k in pm.RANKED], axis=0)
    if main.sum() < pm.MIN_NAMES or not np.isfinite(w["market"][i] + w["vix"][i]):
        return np.full((len(who), 6), np.nan, "float32")
    cols = [fg.against(w["x"][k][i][main][:, None], w["x"][k][i][who][:, None])[:, 0] for k in pm.RANKED]
    return np.column_stack([*cols, np.full(len(who), w["market"][i]), np.full(len(who), w["vix"][i])]).astype("float32")


def pack(x):
    """Ranks in steps of 0.4%, one byte each, so the rows stay small enough for the repository."""
    byte = lambda v: np.where(np.isfinite(v), np.round(v * 250), -128).astype("int8")      # noqa: E731
    return dict(i=x["i"].astype("int32"), name=x["name"].astype("int16"), ranks=byte(x["ranks"]), value_vote=x["value_vote"].astype("int8"),
                fund_vote=x["fund_vote"].astype("int8"), cheap=byte(x["cheap"] - 0.5), board=x["board"].astype(bool), size=byte(x["size"]), sector=x["sector"].astype("int8"))


def unpack(r):
    return np.where(r == -128, np.nan, r / 250).astype("float32")


def save_rows(path, rows):
    """Two files, so that each stays small enough for the repository."""
    k = rows["ranks"].shape[1] // 2
    np.savez_compressed(f"{path}-1.npz", **dict(rows, ranks=rows["ranks"][:, :k]))
    np.savez_compressed(f"{path}-2.npz", ranks=rows["ranks"][:, k:])


def load_rows(path):
    a, b = np.load(f"{path}-1.npz"), np.load(f"{path}-2.npz")
    return dict({k: a[k] for k in a.files}, ranks=np.hstack([a["ranks"], b["ranks"]]))


# ---------------------------------------------------------------- training
def answers(w, i, name, board):
    """Next 20 sessions per unit of swing, ranked within the date's list, bought one session after the signal. The board's companies get none."""
    path = np.cumsum(w["log"], axis=0)
    y = np.full(len(i), np.nan, "float32")
    for k in np.unique(i):
        s = np.where((i == k) & ~board)[0]
        if k + 1 + AHEAD < len(path):
            ahead = np.expm1(path[k + 1 + AHEAD][name[s]] - path[k + 1][name[s]]) / w["x"]["swing"][k][name[s]]
            y[s] = ahead.argsort().argsort() / (len(ahead) - 1) - 0.5
    return y


def fit(parts, before, extra=None, half=None, split=False, small=False):
    """Five runs of the same trees on every row whose answer was complete before the given date. Each date counts the same.
    extra: the market's state as two more inputs. half: years after which a week counts half. split (with extra): one model above and one below the 200-day average."""
    import lightgbm
    X, y, w = [], [], []
    for p in parts:
        k = (p["done"] < before) & np.isfinite(p["y"])
        X.append(np.hstack([p["X"][k], p["state"][k]]) if extra else p["X"][k])
        y.append(p["y"][k])
        _, at, n = np.unique(p["made"][k], return_inverse=True, return_counts=True)
        age = (pd.Timestamp(before) - pd.to_datetime(p["made"][k])).days.to_numpy() / 365.25 if len(at) else np.zeros(0)
        w.append((0.5 ** (age / half) if half else 1.0) / n[at] if len(at) else np.zeros(0))
    X, y, w = np.vstack(X), np.concatenate(y), np.concatenate(w)
    settings = dict(pm.TREES, min_child_samples=300) if small else pm.TREES
    above = X[:, -2] > 0 if split else np.ones(len(y), bool)                  # known on the day the row was made
    runs = {side: [lightgbm.LGBMRegressor(**dict(settings, random_state=s)).fit(X[k], y[k], sample_weight=w[k] / w[k].mean()).booster_ for s in SEEDS]
            for side in ((True, False) if split else (True,)) for k in (above == side,)}
    pick = lambda x: runs[bool(x[0, -2] > 0) if split else True]              # noqa: E731  one date at a time, so one state
    return {"rows": len(y), "dates": int(sum(len(np.unique(p["made"][p["done"] < before])) for p in parts)),
            "predict": lambda x: np.mean([b.predict(x).argsort(kind="stable").argsort() for b in pick(x)], axis=0)}


def betas(w):
    """How much each name moves with the list, over the past year."""
    R = pd.DataFrame(np.where(np.isfinite(w["R"]), np.clip(w["R"], -0.5, 0.5), np.nan))
    m = pd.Series(np.nan_to_num(R.where(pd.DataFrame(w["on"])).mean(axis=1).to_numpy()))
    return R.rolling(250, min_periods=150).cov(m).div(m.rolling(250, min_periods=150).var(), axis=0).to_numpy()


def place(v):
    """Place in the list of the day, from -0.5 to 0.5. A missing score counts as the middle."""
    out, ok = np.zeros(len(v)), np.isfinite(v)
    out[ok] = v[ok].argsort(kind="stable").argsort() / max(1, ok.sum() - 1) - 0.5
    return out


def scores(past, past_prices, w, L, start, stop, small=False, kept=None, **how):
    """For every date the grades of each name and what they are compared with. What learns is trained anew for each calendar year.
    how: see fit, company figures only. kept: holds the price half's yearly models, so that they are trained once."""
    models, out, later_prices, beta = {}, [], pm.sample(w, start, stop), betas(w)
    kept = {} if kept is None else kept
    for i in np.unique(L["i"]):
        day = w["days"][i]
        if not start <= day <= stop:
            continue
        if day[:4] not in models:
            cut = f"{int(day[:4]) - 1}-11-26"
            models[day[:4]] = fit([*past, L], cut, small=small, **how)["predict"]
            kept[day[:4]] = kept.get(day[:4]) or fit([*past_prices, later_prices], cut, small=small)["predict"]
        company, price = models[day[:4]], kept[day[:4]]
        rows = np.where(L["i"] == i)[0]
        lists, boards = rows[~L["board"][rows]], rows[L["board"][rows]]
        d, ref = {"i": int(i), "swing": place(w["x"]["swing"][i][L["name"][lists]]), "size": np.nan_to_num(L["size"][lists]), "beta": place(beta[i][L["name"][lists]]), "sector": L["sector"][lists]}, fg.groups(L["X"][lists])
        for side, s in (("list", lists), ("board", boards)):
            d[side] = L["name"][s]
            if not len(s):
                continue
            X, Q = L["X"][s], price_inputs(w, i, L["name"][s])
            known, second = np.isfinite(Q).all(axis=1), np.full(len(s), np.nan)
            if known.any():
                second[known] = price(Q[known])
            g = {"simple": place(np.nansum(fg.against(ref, fg.groups(X)), axis=1)), "learned": place(company(np.hstack([X, L["state"][s]]) if how.get("extra") else X)), "price": place(second),
                 "formula": 3 * L["value_vote"][s] + L["fund_vote"][s] + 0.5 * np.nan_to_num(L["cheap"][s]), "plain_price": place(Q[:, 0] + Q[:, 2] - Q[:, 3])}
            d[side + "_scores"] = dict(g, full=g["learned"] + g["price"], plain_full=g["simple"] + g["plain_price"])
        out.append(d)
    return out


def picks(S, key, scope="jumpy"):
    """The best and the worst fifth by one score, in the third of the list with the widest swing or in the whole list."""
    out = []
    for d in S:
        inside = d["swing"] > 1 / 6 if scope == "jumpy" else np.ones(len(d["list"]), bool)
        names = d["list"][inside]
        order = names[np.argsort(-d["list_scores"][key][inside], kind="stable")]
        n = max(1, int(round(0.20 * len(names))))
        out.append({"i": d["i"], "list": names, "best": order[:n], "worst": order[-n:], "rule": order[:n],
                    "marked": d["board"], "marked_score": d["board_scores"][key] if len(d["board"]) else np.zeros(0)})
    return out


def prepare(w, packed):
    L = {k: packed[k] for k in packed}
    L["i"], L["name"] = L["i"].astype(int), L["name"].astype(int)
    L["X"], L["cheap"], L["size"] = unpack(L["ranks"]), unpack(L["cheap"]), unpack(L["size"])
    L["y"] = answers(w, L["i"], L["name"], L["board"])
    L["made"], L["done"] = w["days"][L["i"]], w["days"][np.minimum(L["i"] + 1 + AHEAD, len(w["days"]) - 1)]
    L["state"] = np.column_stack([w["market"][L["i"]], w["vix"][L["i"]]]).astype("float32")
    return L


def on_board(w, S):
    """Does the order match what followed among the board's own companies?"""
    return {k: pm.board([(w,)], [picks(S, k)]) for k in ("simple", "learned", "full", "formula")}


def same_source(r, w, need=0.80, average=0.90):
    """Winter 2016/17 is covered by the old archive and by the SEC files. The same company must get the same place from both. No return is read."""
    q = np.load(os.path.join(HERE, "winter.npz"))
    old = {(d, t): row for d, t, row in zip(q["day"], q["ticker"], unpack(q["ranks"]))}
    days = np.unique(q["day"])
    pairs = [(old[key], row) for i, n, row in zip(r["i"], r["name"], r["ranks"]) if (key := (days[max(0, np.searchsorted(days, w["days"][i], side="right") - 1)], w["names"][n])) in old]
    a, b = (np.array([p[k] for p in pairs]).reshape(len(pairs), len(fg.INPUTS)) for k in (0, 1))
    agree = {}
    for j, k in enumerate(fg.INPUTS):
        ok = np.isfinite(a[:, j]) & np.isfinite(b[:, j])
        agree[k] = round(float(np.corrcoef(a[ok, j], b[ok, j])[0, 1]), 2) if ok.sum() > 200 else 0.0
    print(f"old and new source on {len(pairs)} company-weeks both cover, agreement of the places:", agree)
    poor = [k for k, v in agree.items() if v < need]
    if poor or np.mean(list(agree.values())) < average:
        raise SystemExit(f"STOP: the two sources disagree on {', '.join(poor) or 'too much on average'}. No result was read. Write to Claude before going on.")


def past_rows(path):
    q = load_rows(path)
    at = q["at"].astype(int)
    return {"X": unpack(q["ranks"]), "y": (q["y"] / 2e4).astype("float32"), "made": q["made"][at], "done": q["done"][at], "state": q["state"][at].astype("float32")}


def past_price_rows(path):
    q = np.load(path)                                                        # training rows of Test #158
    at = q["at"]
    return {"X": np.column_stack([q["ranks"] / 2e4, q["regime"][at]]).astype("float32"), "y": (q["y"] / 2e4).astype("float32"), "made": q["made"][at], "done": q["done"][at]}


# ---------------------------------------------------------------- books and the verdict
def track(R, P, key, cost=True):
    """Average daily return of the books bought under `key`, each held 60 sessions, and the cost of renewing them in points per 20 sessions."""
    total, count, traded = np.zeros(len(R)), np.zeros(len(R)), []
    for k, row in enumerate(P):
        a = row["i"] + 2                                                     # decided at close i, bought at close i+1
        grown = np.cumprod(1 + np.nan_to_num(np.clip(R[a:a + HOLD][:, row[key]], -0.95, 5)), axis=0).mean(axis=1)      # equal amounts, then left alone
        if not len(grown):
            continue
        total[a:a + HOLD] += np.diff(np.concatenate([[1.0], grown])) / np.concatenate([[1.0], grown[:-1]])
        count[a:a + HOLD] += 1
        if cost and k >= HOLD // EVERY:
            now, old = set(row[key].tolist()), set(P[k - HOLD // EVERY][key].tolist())
            traded.append(2 * (1 - len(now & old) / len(now)))
    return np.where(count > 0, total / np.maximum(count, 1), np.nan), COST * float(np.mean(traded)) * AHEAD / HOLD if traded else 0.0


def series(w, P):
    """Daily returns of the group and of the sets bought from it, and the cost in points per 20 sessions."""
    base = track(w["R"], P, "list", cost=False)[0]
    keep = np.isfinite(base)
    out = {"days": w["days"][keep], "group": base[keep]}
    for k in ("best", "worst"):
        r, c = track(w["R"], P, k)
        out[k], out[k + "_cost"] = r[keep], c
    return out


def measure(d, key="best", mask=None):
    """Points per 20 sessions against the group after cost, and beyond its market exposure. t allows for 60 sessions of overlap."""
    ok = np.isfinite(d["group"]) & np.isfinite(d[key])
    ok = ok if mask is None else ok & mask
    x, b = (100 * AHEAD * (d[key] - d["group"]) - d[key + "_cost"])[ok], d["group"][ok]
    slope = np.cov(x, b)[0, 1] / b.var(ddof=1)
    return {"net": float(x.mean()), "t": pm.g.tstat(x, HOLD)[1], "beyond_market": float((x - slope * b).mean()), "t_beyond": pm.g.tstat(x - slope * b, HOLD)[1], "sessions": int(ok.sum())}


def worthless(w, P, base, draws=1000, seed=160):
    """Average result before cost of scores with no information that stay with a company, bought the same way."""
    r, out = np.random.default_rng(seed), []
    for _ in range(draws):
        s = r.normal(size=w["R"].shape[1])
        x = track(w["R"], [{"i": p["i"], "x": p["list"][np.argsort(-s[p["list"]])[: len(p["best"])]]} for p in P], "x", cost=False)[0]
        out.append(np.nanmean(100 * AHEAD * (x[np.isfinite(base)] - base[np.isfinite(base)])))
    return np.array(out)


def clean(d, y):
    """What is left of the returns of one date after sector, market exposure, size and swing."""
    mid, wide = np.median(y), y.std()
    x = [d[k] for k in ("beta", "size", "swing")]
    A = np.column_stack([d["sector"][:, None] == np.unique(d["sector"])[None], *x, *[v ** 2 for v in x]]).astype(float)
    y = np.clip(y, mid - 4 * wide, mid + 4 * wide)
    return y - A @ np.linalg.lstsq(A, y, rcond=None)[0]


def order(w, S, key):
    """Rank correlation in the whole list between a grade and the clean next 20 sessions per unit of swing, date by date. Much sharper than a book of the best fifth."""
    path, out, day = np.cumsum(w["log"], axis=0), [], np.array([w["days"][d["i"]] for d in S])
    for d in S:
        n = d["list"]
        r = clean(d, np.expm1(path[d["i"] + 1 + AHEAD][n] - path[d["i"] + 1][n]) / w["x"]["swing"][d["i"]][n])
        out.append(np.corrcoef(place(d["list_scores"][key]), place(r))[0, 1])
    out = np.array(out)
    t = lambda v: float(np.mean([v[k::4].mean() / (v[k::4].std(ddof=1) / len(v[k::4]) ** 0.5) for k in range(4)]))      # noqa: E731  windows that do not overlap
    return {n: {"order": float(out[m].mean()), "t": t(out[m])} for n, m in (("all", day > "0"), ("to_2020", day < "2021"), ("from_2021", day >= "2021")) if m.sum() > 40}


GRADES = ("simple", "learned", "full")
RIVALS = {"simple": ("formula",), "learned": ("formula", "simple"), "full": ("formula", "simple", "plain_full")}
SAY = {"formula": "today's formula", "simple": "the simple grade", "plain_full": "the simple grade with a plain price rule"}


def verdict(w, S, scope, draws=1000, fund=None):
    """Every score's result, and the bars of the three grades."""
    P = {k: picks(S, k, scope) for k in (*GRADES, "price", "formula", "plain_full", "plain_price")}
    D = {k: series(w, p) for k, p in P.items()}
    first = D["simple"]
    year, net = np.array([x[:4] for x in first["days"]]), {k: 100 * AHEAD * d["best"] - d["best_cost"] for k, d in D.items()}
    luck, out = worthless(w, P["simple"], track(w["R"], P["simple"], "list", cost=False)[0], draws), {"dates": len(S), "group": int(np.median([len(p["list"]) for p in P["simple"]]))}
    for k, d in D.items():
        v = {"all": measure(d), **{n: measure(d, mask=s) for n, s in (("to_2020", year <= "2020"), ("from_2021", year > "2020")) if (s & np.isfinite(d["best"])).sum() > 120},
             "worst_fifth": measure(d, "worst"), "growth": pm.growth(d["best"], d["best_cost"]), "cost": d["best_cost"],
             "by_year": {str(y): round(measure(d, mask=year == y)["net"], 2) for y in sorted(set(year)) if (np.isfinite(d["best"]) & (year == y)).sum() > 120}}
        if k in (*GRADES, "formula"):
            v["order"] = order(w, S, k)
        if k in GRADES:
            v["above_share_of_worthless"] = float(np.mean(v["all"]["net"] > luck - d["best_cost"]))
            v["less"] = {r: dict(zip(("net", "t"), map(float, pm.g.tstat(net[k] - net[r], HOLD)))) for r in RIVALS[k]}
            v["bars"] = {f"evidence: right order in the whole list on clean returns, t {BAR_T[k]}": bool(v["order"]["all"]["t"] >= BAR_T[k]), "beats holding the group by 0.30 after costs": bool(v["all"]["net"] >= BAR),
                         "both periods above zero": bool("to_2020" in v and "from_2021" in v and v["to_2020"]["net"] > 0 and v["from_2021"]["net"] > 0),
                         "above zero beyond market exposure": bool(v["all"]["beyond_market"] > 0), "above 97.5% of worthless picks": bool(v["above_share_of_worthless"] >= 0.975),
                         **{f"better than {SAY[r]}": bool(v["less"][r]["net"] > 0) for r in RIVALS[k]}}
            v["pass"] = all(v["bars"].values())
            if fund is not None and np.isfinite(fund).sum() > 120:
                f = pd.Series(fund, w["days"]).reindex(d["days"]).to_numpy()
                ok = np.isfinite(f) & np.isfinite(d["best"])
                x = (net[k] - 100 * AHEAD * f)[ok]
                v["against_QQQ"] = {"sessions": int(ok.sum()), "net": float(x.mean()), "t": float(pm.g.tstat(x, HOLD)[1]), "growth_QQQ": pm.growth(f[ok], 0.0), "growth": pm.growth(d["best"][ok], d["best_cost"])}
        out[k] = v
    out["group_growth"] = pm.growth(first["group"], 0.0)
    return out, D


def show(v):
    part = lambda m: f"{m['net']:+.2f} (t {m['t']:+.1f})"                     # noqa: E731
    print(f"{v['dates']} dates, group {v['group']}, which grew {v['group_growth']:.1f}% a year. Points per 20 sessions after costs, best fifth against its group, books of 60 sessions:")
    for k in (*GRADES, "price", "formula", "plain_full", "plain_price"):
        print(f"  {k:12s} {part(v[k]['all'])}" + "".join(f" | {n} {part(v[k][n])}" for n in ("to_2020", "from_2021") if n in v[k]) +
              f" | beyond market {v[k]['all']['beyond_market']:+.2f} | cost {v[k]['cost']:.3f} | worst fifth {v[k]['worst_fifth']['net']:+.2f} | {v[k]['growth']:.1f}% a year | {v[k]['by_year']}")
    for k in ("formula", *GRADES):
        print(f"  {k}: order in the whole list, clean returns: " + ", ".join(f"{n} {m['order']:+.4f} (t {m['t']:+.1f})" for n, m in v[k]["order"].items()))
        if k == "formula":
            continue
        print("     " + ", ".join(f"less {r} {part(m)}" for r, m in v[k]["less"].items()) + f"; above {v[k]['above_share_of_worthless']:.1%} of worthless picks;", v[k].get("against_QQQ", ""))
        if "bars" in v[k]:
            print("     bars", json.dumps(v[k]["bars"]), "PASS" if v[k]["pass"] else "not a pass", flush=True)


# ---------------------------------------------------------------- self-test on made-up companies
def bare(w):
    return dict(w, board=np.zeros(len(w["names"]), bool))


def fake(seed, edge=0.0, names=450, T=2600):
    """Random stocks with slow company numbers. With `edge`, one figure leads (free_y): strong companies gain `edge` points per 20 sessions."""
    r = np.random.default_rng(seed)
    z, vix = pm.fake(seed)
    slow = r.normal(size=(T // 63 + 1, names, len(fg.INPUTS)))                # new figures every quarter
    lead = np.clip(slow[:, :, fg.INPUTS.index("free_y")], -2, 2)[np.arange(T) // 63]
    z["total"][1:] = z["total"][1:] + edge / 100 / AHEAD * lead[1:]
    z["c"] = 40 * np.exp(np.cumsum(np.log1p(np.nan_to_num(np.clip(z["total"], -0.9, None))), axis=0))
    z["v"], z["lookalike"] = 5e7 / z["c"], np.zeros(names, bool)
    w, own = pm.world(z, vix), np.arange(names) < 40                          # the first forty stand for the board
    out = {k: [] for k in COLUMNS}
    for i in grid(w["days"], "0", "9"):
        n = np.where(w["on"][i] & np.isfinite(w["x"]["swing"][i]))[0]
        x = slow[i // 63][n].copy()
        x[r.random(x.shape) < 0.2] = np.nan
        for k, v in (("i", np.full(len(n), i)), ("name", n), ("ranks", fg.ranks(x)), ("value_vote", r.integers(-1, 2, len(n))), ("fund_vote", r.integers(-1, 2, len(n))), ("cheap", r.random(len(n))), ("board", own[n]), ("size", r.random(len(n)) - 0.5), ("sector", n % 12)):
            out[k].append(v)
    return dict(w, board=own, on=w["on"] & ~own), pack({k: np.concatenate(v) for k, v in out.items()})


def companies(seed, names=60):
    """Made-up filings, prices and splits."""
    r, days, d = np.random.default_rng(seed), pd.bdate_range("2014-01-02", "2018-12-31"), []
    for j in range(names):
        size, sales = np.exp(r.normal(20, 1)), 1.0
        ytd = 0.0
        for q, end in enumerate(pd.date_range("2014-03-31", "2018-09-30", freq="QE")):
            sales *= np.exp(r.normal(0.03, 0.08))
            rev, annual = size * sales, end.month == 12
            ytd = (0 if end.month == 3 else ytd) + rev * r.normal(0.12, 0.05)
            year = [x["_q"] for x in d if x["symbol"] == f"C{j}"][-3:]
            d.append(dict(symbol=f"C{j}", sic=["3571", "2834", "7372"][j % 3], annual=annual, end=end, filed=end + pd.Timedelta(days=int(r.integers(25, 60))), _q=rev,
                          rev=sum(year) + rev if annual else rev, oi=rev * r.normal(0.1, 0.05) * (4 if annual else 1), ni=rev * r.normal(0.08, 0.05) * (4 if annual else 1),
                          cfo=ytd, cfi=-0.6 * ytd * r.uniform(0.5, 1.5), cff=-0.2 * ytd * r.uniform(-1, 3), assets=size * 3 * sales * r.uniform(0.9, 1.1), equity=size * sales * r.uniform(1, 2),
                          money=size * sales * r.uniform(0.1, 0.5), ca=size * sales * r.uniform(0.8, 1.5), cl=size * sales * r.uniform(0.5, 1.2), shares=1e8 * (1 + 0.01 * q)))
    d = pd.DataFrame(d).drop(columns="_q")
    d.loc[(d.symbol == "C1") & (d.filed > "2017-06-01"), "shares"] *= 4       # a 4-for-1 split, reported in new units from then on
    d["known"] = np.maximum(d.end + pd.to_timedelta(d.annual.map(fg.LAG), unit="D"), d.filed + pd.Timedelta(days=1))
    R = r.normal(0.0004, 0.02, (len(days), names))
    closes = 40 * np.exp(np.cumsum(R, axis=0))
    w = {"days": days.strftime("%Y-%m-%d").to_numpy(), "names": np.array([f"C{j}" for j in range(names)]), "on": np.ones_like(R, bool), "marked": np.zeros(names, bool), "board": np.arange(names) < 5, "x": {"swing": np.full(R.shape, 0.02)}}
    return w, d, closes, {"C1": [(pd.Timestamp("2017-06-01"), 4.0)]}


def selftest():
    cut, start = "2018-06-29", "2018-08-01"

    def trial(w, packed, draws=100):
        L = prepare(w, packed)
        old, new = {k: L[k][L["made"] <= cut] for k in ("X", "y", "made", "done", "state")}, {k: v[L["i"] >= np.searchsorted(w["days"], start)] for k, v in L.items()}
        S = scores([old], [pm.sample(w, "0", cut)], w, new, start, "9", small=True)
        return S, verdict(w, S, "jumpy", draws)[0]
    part = lambda v, k: f"{k} {v[k]['all']['net']:+.2f} (t {v[k]['all']['t']:+.1f})"      # noqa: E731
    for seed in range(4):
        v = trial(*fake(seed))[1]
        print(f"no pattern, seed {seed}: " + ", ".join(part(v, k) for k in GRADES), "; passes:", [k for k in GRADES if v[k]["pass"]] or "none")
        assert not any(v[k]["pass"] for k in GRADES)
        print("   order:", ", ".join(f"{k} t {v[k]['order']['all']['t']:+.1f}" for k in GRADES))
    w, packed = fake(9, edge=2.5)
    S, v = trial(w, packed)
    own = on_board(w, S)
    print("planted company strength: " + ", ".join(part(v, k) for k in (*GRADES, "price", "formula")) +
          f"; order of the board's companies, learned {own['learned']['rank_correlation']:+.2f} (t {own['learned']['t']:+.1f}), formula {own['formula']['rank_correlation']:+.2f}")
    assert v["learned"]["all"]["t"] > 3 and v["full"]["all"]["t"] > 3 and v["simple"]["all"]["t"] > 1.5 and own["learned"]["t"] > 3 > abs(own["formula"]["t"])
    assert all(v[k]["bars"][b] for k in ("learned", "full") for b in v[k]["bars"] if b.startswith(("evidence", "beats")) or "today" in b) and v["learned"]["bars"]["better than the simple grade"]
    assert not set(np.concatenate([d["list"] for d in S])) & set(range(40)) and set(np.concatenate([d["board"] for d in S])) <= set(range(40))      # the board is never on the list
    L = prepare(w, packed)
    i = int(L["i"][-1])
    names, x = pm.rows(w, i)[:2]
    assert np.allclose(price_inputs(w, i, names), x)                         # the price half sees what Test #158 saw
    at = S[30]["i"]                                                          # change every later return: no earlier grade may move
    r = np.random.default_rng(1)
    lead = {k: w[k].copy() for k in ("R", "log")}
    lead["R"][at + 1:] = r.normal(0, 0.03, lead["R"][at + 1:].shape)
    lead["log"][at + 1:] = np.log1p(np.clip(lead["R"][at + 1:], -0.9, None))
    Q = trial(dict(w, **lead), packed, 1)[0]
    assert all(np.array_equal(p["list_scores"][k], q["list_scores"][k]) for p, q in zip(S[:31], Q[:31]) for k in (*GRADES, "price"))
    R = np.full((90, 3), 0.01)                                               # a book by hand: 1% a day for sixty days, then nothing is held
    P = [{"i": 3, "x": np.array([0, 1])}]
    assert np.allclose(track(R, P, "x")[0][5:65], 0.01) and np.isnan(track(R, P, "x")[0][[4, 65]]).all()
    P = [{"i": 5 * k, "x": np.array([0, 1] if k < 12 else [0, 2])} for k in range(13)]
    assert np.isclose(track(R, P, "x")[1], COST * 1.0 / 3)                   # one of two names replaced after sixty sessions: half sold, half bought
    w, d, closes, splits = companies(3)
    a = ranked_rows(w, *raw_table(d, splits), closes, "2016-06-01", "2018-10-31")
    assert np.isfinite(a["ranks"]).mean() > 0.9 and set(np.unique(a["value_vote"])) == {-1, 0, 1}
    day = "2017-09-29"
    r, d2, c2 = np.random.default_rng(5), d.copy(), closes.copy()
    late = d2.known > pd.Timestamp(day)
    for c in (*fg.FLOWS, *fg.TO_DATE, *fg.LEVELS, "shares"):
        d2.loc[late, c] = d2.loc[late, c] * r.uniform(0.2, 5, late.sum())
    c2[w["days"] > day] *= 3
    b = ranked_rows(w, *raw_table(d2, splits), c2, "2016-06-01", "2018-10-31")
    s = w["days"][a["i"]] <= day
    assert s.sum() > 1000 and np.array_equal(a["ranks"][s], b["ranks"][s], equal_nan=True) and not np.array_equal(a["ranks"][~s], b["ranks"][~s], equal_nan=True)
    assert np.array_equal(a["value_vote"][s], b["value_vote"][s])
    print("changing every later filing, price and return changes no earlier input and no earlier pick")
    f = fg.figures(d[d.symbol == "C0"].reset_index(drop=True))               # past-year sales by hand
    q = d[(d.symbol == "C0")].reset_index(drop=True)
    k = q.index[q.end == "2016-06-30"][0]
    of = lambda *ends: sum(q.rev[q.end == e].iloc[0] for e in ends)          # noqa: E731
    whole, plus, less = of("2015-12-31"), of("2016-03-31", "2016-06-30"), of("2015-03-31", "2015-06-30")
    assert np.isclose(f.sales[k], whole + plus - less)
    print("past-year sales match a sum by hand; a split leaves market value unchanged:", end=" ")
    S = share_table(d, splits)
    one, before, after = S[S.symbol == "C1"], pd.Timestamp("2017-05-01"), pd.Timestamp("2018-06-01")
    x, y = one[one.known < before].shares.iloc[-1], one[one.known < after].shares.iloc[-1]
    assert 0.9 < x / y < 1.0                                                 # old counts are brought to today's units, which the closes are in
    print("yes")


# ---------------------------------------------------------------- commands
def main():
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["selftest", "later", "picks", "run"])
    for k in ("--prices", "--filings", "--closes", "--returns", "--ciks", "--vix", "--out", "--plan"):
        a.add_argument(k)
    x = a.parse_args()
    if x.mode == "selftest":
        return selftest()
    if x.mode == "later":
        c = np.load(x.closes)
        w = later_world(x.prices, x.returns, x.vix or os.path.join(HERE, "vix.csv"))
        table = pd.DataFrame(c["close"], c["days"].astype(str), c["names"].astype(str)).reindex(index=w["days"], columns=w["names"]).to_numpy(float)
        splits = {}
        for t, day, ratio in zip(c["split_name"].astype(str), c["split_day"].astype(str), c["split_ratio"]):
            splits.setdefault(str(t), []).append((pd.Timestamp(str(day)), float(ratio)))
        d = fg.from_sec(x.filings, x.ciks)
        F, sic = raw_table(d[d.symbol.isin(w["names"])], splits)
        first = int(np.argmax(w["on"].any(axis=1)))                          # the list starts in April 2017; for the winter before, the same companies
        winter = dict(w, on=np.where(np.arange(len(w["days"]))[:, None] < first, w["on"][first] & np.isfinite(w["R"]), w["on"]))
        same_source(ranked_rows(winter, F, sic, table, "2016-12-01", "2017-02-28"), w)
        r = ranked_rows(w, F, sic, table, "2017-04-03", "9")
        save_rows(x.out, pack(r))
        n, there = pd.Series(r["i"]).value_counts(), {k: round(float(v), 2) for k, v in zip(fg.INPUTS, np.isfinite(r["ranks"]).mean(axis=0))}
        print(f"{len(r['i'])} rows, {len(n)} dates, {int(n.min())} to {int(n.max())} names; share of figures present", there)
        thin = [k for k, v in there.items() if v < (0.4 if k in ("oper_y", "margin", "unsteady") else 0.5)] + (["companies"] if n.min() < 400 else [])
        if thin:                                                             # a fault in the data, seen before any result
            raise SystemExit(f"STOP: too few {', '.join(thin)}. No result was read. Write to Claude before going on.")
        return None
    plan = json.load(open(x.plan))
    here = os.path.dirname(os.path.abspath(x.plan))
    find = lambda p: os.path.expanduser(p) if os.path.isabs(os.path.expanduser(p)) else os.path.join(here, p)      # noqa: E731
    z = load_rows(find(plan["rows"]))
    w = later_world(find(plan["prices"]), find(plan["returns"]), find(plan["vix"]))
    L, past = prepare(w, z), [past_rows(find(p)) for p in plan["past"]]
    prices, kept, span = [past_price_rows(find(p)) for p in plan["past_prices"]], {}, (plan["start"], plan["stop"])
    S = scores(past, prices, w, L, *span, kept=kept)
    for scope in SCOPES:
        P = picks(S, "simple", scope)
        print(f"{scope}: {len(P)} dates {w['days'][P[0]['i']]} to {w['days'][P[-1]['i']]}, group {int(np.median([len(p['list']) for p in P]))}; picks",
              {k: pm.digest(picks(S, k, scope))[:16] for k in (*GRADES, "price", "formula")}, flush=True)
    if x.mode == "picks":
        return None
    fund = w["R"][:, list(w["names"]).index("QQQ")] if "QQQ" in w["names"] else None      # rides along with the board's companies, dividends included
    results = {}
    for scope in SCOPES:
        v, D = verdict(w, S, scope, fund=fund)
        if scope == "all":                                                   # the whole list is shown, it has no bar
            for k in GRADES:
                v[k].pop("bars"), v[k].pop("pass")
        results[scope] = v
        print("==", scope)
        show(v)
        days = {"days": next(iter(D.values()))["days"], "group": D["simple"]["group"], **{f"{k}_{c}": d[c] for k, d in D.items() for c in ("best", "best_cost", "worst")}}
        pd.DataFrame({k: (c if k == "days" else np.round(np.asarray(c, float), 6)) for k, c in days.items()}).to_csv(f"{x.out}/daily-{scope}.csv.gz", index=False)
    results["board"] = on_board(w, S)
    print("== order among the board's own companies")
    for k, m in results["board"].items():
        print(f"  {k}:", json.dumps(m and {a: round(b, 3) for a, b in m.items()}))
    results["shown_without_a_bar"] = {}
    for name, how in WAYS:                                                   # Ani's regime question, for the learned grade
        T = scores(past, prices, w, L, *span, kept=kept, **how)
        results["shown_without_a_bar"][name] = {scope: measure(series(w, picks(T, "learned", scope))) for scope in SCOPES}
        print(f"  learned grade, {name}: " + ", ".join(f"{scope} {m['net']:+.2f} (t {m['t']:+.1f})" for scope, m in results["shown_without_a_bar"][name].items()), flush=True)
    return json.dump(results, open(f"{x.out}/results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
