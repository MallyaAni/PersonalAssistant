#!/usr/bin/env python3
"""Test #165, step 2: the main numbers worked out again with separately written code. Shares nothing with free_check.py except the two real legs of #160, which that test published.

  python3 recompute.py stand-in --bars bars.npz          strong results days from raw volume, then the exam of question 2
  python3 recompute.py chance                            made-up sentiment beside the two real legs, 2017 to 2026
"""
import sys

import numpy as np
import pandas as pd
from scipy.special import ndtri

import free_check as f

H = 60


def spot(v):
    return (pd.Series(v).rank() - 0.5).to_numpy() / len(v)


def linked(a, b):
    return np.corrcoef(a, b)[0, 1] if np.std(a) > 0 else 0.0               # the price half has no score in the first weeks of 2017


def offsets(x):
    x = pd.Series(x)
    return np.mean([(g.mean() / g.sem()) for _, g in x.groupby(np.arange(len(x)) % 4)])


def leftovers(y, sector, *held):
    """What is left of y after the sector's level and the straight and squared effect of size, swing and beta."""
    y = pd.Series(y)
    y = y.clip(y.median() - 4 * y.std(ddof=0), y.median() + 4 * y.std(ddof=0)).to_numpy()
    X = pd.get_dummies(pd.Series(sector)).to_numpy(float)
    for h in held:
        X = np.column_stack([X, h, h ** 2])
    return y - X @ np.linalg.pinv(X) @ y


def ladder(R, dates, members, chosen, hold=H):
    """Average daily return of overlapping books, bought at the close after the signal in equal amounts and left alone. And what renewing them costs in points per 20 sessions."""
    day, books, turned = [[] for _ in range(len(R) + hold + 5)], [], []
    for k, (i, m, c) in enumerate(zip(dates, members, chosen)):
        names = m[c]
        worth = np.ones(len(names))
        for t in range(i + 2, min(i + 2 + hold, len(R))):
            new = worth * (1 + np.nan_to_num(np.clip(R[t, names], -0.95, 5)))
            day[t].append(new.sum() / worth.sum() - 1)
            worth = new
        books.append(set(names))
        if k >= hold // 5:
            turned.append(len(books[k] - books[k - hold // 5]) / len(names))
    return np.array([np.mean(d) if d else np.nan for d in day[: len(R)]]), 2 * np.mean(turned) * 0.10 * 20 / hold


def lead(R, dates, members, chosen, hold=H):
    a, cost = ladder(R, dates, members, chosen, hold)
    b, _ = ladder(R, dates, members, [np.arange(len(m)) for m in members], hold)
    return 2000 * (a - b) - cost


def fifth(score, tie):
    n = max(1, round(0.2 * len(score)))
    return np.array(sorted(range(len(score)), key=lambda k: (-score[k], tie[k]))[:n])


# ---------------------------------------------------------------- strong results days, and the exam
def stand_in(bars):
    z = np.load(bars)
    days, names = pd.DatetimeIndex(z["days"].astype(str)), z["names"].astype(str)
    R, V, C = (pd.DataFrame(z[k].astype(float), days, names) for k in ("total", "v", "c"))
    V = V.where(V > 0)
    lr = np.log1p(R.clip(-0.95, 20)).clip(-3, 1.4)
    swing = lr.clip(-0.7, 0.7).rolling(60, min_periods=45).std()
    money = (C * V.fillna(0).where(C.notna())).rolling(20, min_periods=15).median()
    on = (money >= 20e6) & (C.notna().astype(float).rolling(120, min_periods=100).sum() >= 100) & C.notna()
    was = on.shift(1, fill_value=False) & R.notna()
    average = R.clip(-0.95, 5).where(was).mean(axis=1).where(was.sum(axis=1) >= 50, 0.0)
    move = R.sub(average, axis=0).div(swing.shift(1)).clip(-15, 15)
    heavy = (V / V.rolling(60, min_periods=40).median().shift(1)).fillna(0)
    usual = heavy.where(on).median(axis=1).where(on.sum(axis=1) > 100, 1.0).clip(lower=0.3)
    heavy = heavy.div(usual, axis=0)
    score = np.log(heavy.clip(lower=0.2)) + 0.3 * move.abs().fillna(0).clip(upper=6)
    ends = pd.read_csv("quarter-ends.csv.gz", parse_dates=["end"])
    last = pd.DataFrame(-1, days, names)
    for name, g in ends.groupby("symbol"):
        kept = []
        for e in g.end:                                                      # one quarter end per 45 days, then a step of 91 days wherever one is missing
            if not kept or (e - kept[-1]).days > 45:
                kept.append(e)
        while kept[0] > pd.Timestamp("2008-12-31"):
            kept.insert(0, kept[0] - pd.Timedelta(days=91))
        full = []
        for a, b in zip(kept, [*kept[1:], pd.Timestamp("2017-05-01")]):
            full.append(a)
            while (b - full[-1]).days > 136:
                full.append(full[-1] + pd.Timedelta(days=91))
        yearly = g.end[g.annual]
        s, mv, hv = score[name], move[name].abs(), heavy[name]
        column, now, earlier = pd.Series(-1, days), -1, {True: [], False: []}
        for e in full:
            year_end = bool(len(yearly) and min(abs((abs((e - y).days) + 182.6) % 365.25 - 182.6) for y in yearly) <= 25)
            inside = days[(days >= e + pd.Timedelta(days=10)) & (days <= e + pd.Timedelta(days=75 if year_end else 50))]
            if len(inside) < 5:
                continue
            away = (inside - e).days
            habit = pd.Series(0.0, range(-5, 100))
            if len(earlier[year_end]) >= 2:
                habit = pd.concat(earlier[year_end][-8:], axis=1).mean(axis=1)
            by_distance = pd.Series(np.maximum(s[inside].to_numpy(), -1.5), away).reindex(range(0, 90)).fillna(-1.5)
            total, best, at = s[inside].to_numpy() + habit.reindex(away).to_numpy(), -np.inf, None
            earlier[year_end].append(by_distance.rolling(5, center=True, min_periods=1).max())
            old = now
            column[inside[0]:] = old
            for d, v in zip(inside, total):
                if v >= best:
                    best, at = v, d
                strong = hv[at] >= 2.5 and mv[at] >= 2.0
                now = days.get_loc(at) if strong else old
                column[d] = now
            column[inside[-1]:] = now
        last[name] = column
    recent = (last.to_numpy() >= 0) & (np.arange(len(days))[:, None] - last.to_numpy() <= 90)
    print("share of the list with strong news in the last 90 sessions:", round(float((recent & on.to_numpy())[260:].sum() / on.to_numpy()[260:].sum()), 2))
    w = f.old_world(bars)
    other = f.found_by_volume(w, f.calendar("quarter-ends.csv.gz"))[0]
    use = on.to_numpy()[260:]
    print("same day as in free_check.py for", f"{np.mean(last.to_numpy()[260:][use] == other[260:][use]):.2%}", "of company-days on the list")
    level, x = np.cumsum(lr.fillna(0), axis=0).where(R.notna() | on), {}
    x["strength"], x["high"] = level.shift(21) - level.shift(252), level - level.rolling(252, min_periods=200).max()
    x["trend"] = level - np.log(np.exp(level).ewm(span=21, min_periods=21).mean())
    ok = on & swing.notna() & x["strength"].notna() & x["high"].notna() & x["trend"].notna()
    clipped = R.clip(-0.5, 0.5)
    market = clipped.where(on).mean(axis=1).fillna(0)
    beta = clipped.rolling(250, min_periods=150).cov(market).div(market.rolling(250, min_periods=150).var(), axis=0)
    q = np.load("../test-160/rows-old-1.npz")
    sector = np.full(len(names), 99)
    sector[q["name"].astype(int)] = q["sector"]
    path, mv, L, sw, B, M, OK = lr.fillna(0).cumsum().to_numpy(), move.to_numpy(), last.to_numpy(), swing.to_numpy(), beta.to_numpy(), money.to_numpy(), ok.to_numpy()
    tie = np.random.default_rng(165).random(len(names))
    order, held, book, pair = [], [], [], []

    def news(i, n):
        """The last strong results day as known at the close of i, faded, as a place in the list. None: the middle."""
        v = np.where((L[i, n] >= 0) & (i - L[i, n] <= 90), mv[np.maximum(L[i, n], 0), n] * 0.5 ** ((i - L[i, n]) / 20), np.nan)
        r = pd.Series(v).rank()
        return ((r - 1) / (r.count() - 1) - 0.5).fillna(0).to_numpy()
    for i in range(260, len(days) - 22, 5):
        if not "2010-01-04" <= str(days[i])[:10] <= "2017-02-28":
            continue
        n = np.where(OK[i])[0]
        ahead = np.expm1(path[i + 21, n] - path[i + 1, n])
        s = news(i, n)
        centred = lambda v: pd.Series(v).rank(pct=True).fillna(0.5).to_numpy() - 0.5      # noqa: E731
        order.append(linked(s, spot(leftovers(ahead / sw[i, n], sector[n], centred(M[i, n]), centred(sw[i, n]), centred(B[i, n])))))
        r = pd.Series(sw[i, n]).rank().to_numpy()
        j = (r - 1) / (len(n) - 1) - 0.5 > 1 / 6
        c, g = fifth(s[j], tie[n[j]]), spot(ahead[j])
        held.append(((g[c] > 0.95).mean(), (g[c] <= 0.05).mean()))
        book.append((i, n[j], c))
    for d in f.legs("old", w):                                               # the two real legs have weekly dates of their own
        m, two = d["swing"] > 1 / 6, d["learned"] + d["price"]
        g = d["list"][m]
        pair.append((d["i"], g, fifth(two[m], tie[g]), fifth((two + news(d["i"], d["list"]))[m], tie[g])))
    order, held, ret = np.array(order), 100 * np.array(held), R.to_numpy()
    h = len(order) // 2
    print(f"{len(order)} dates. Order {order.mean():+.4f} (t {offsets(order):+.1f}), first half {order[:h].mean():+.4f}, second half {order[h:].mean():+.4f}")
    print(f"best fifth of the jumpiest third: {held[:, 0].mean():.1f}% big winners, {held[:, 1].mean():.1f}% big losers; money {np.nanmean(lead(ret, *zip(*book))):+.2f}")
    i, m, a, b = zip(*pair)
    x, y = lead(ret, i, m, a), lead(ret, i, m, b)
    print(f"two legs {np.nanmean(x):+.2f}, with it {np.nanmean(y):+.2f}, adds {np.nanmean(y - x):+.2f}")


# ---------------------------------------------------------------- made-up sentiment
def chance(draws=40):
    w = f.gm.later_world("../test-153/later-prices.npz", "../test-160/board-returns.npz", "../test-160/vix.csv")
    S, R, lr = f.legs("later"), w["R"], w["log"]
    T, N = R.shape
    on = w["on"] & ~w["board"]
    sector = np.full(N, 99)
    for d in S:
        sector[d["list"]] = d["sector"]
    mean = np.where(on, np.nan_to_num(np.clip(R, -0.95, 5)), 0).sum(1) / np.maximum(on.sum(1), 1)
    own = lr - np.log1p(mean)[:, None]                                       # simpler than in free_check.py: the list's average off, no beta
    for s in np.unique(sector):
        c = np.where(sector == s)[0]
        k = on[:, c].sum(1)
        own[:, c] -= np.where(k >= 5, np.where(on[:, c], own[:, c], 0).sum(1) / np.maximum(k, 1), 0)[:, None]
    path = np.cumsum(own, 0)
    dates, wanted = [d["i"] for d in S], {d["i"] for d in S}
    level = np.cumsum(lr, 0)
    after = [spot(leftovers(np.expm1(level[d["i"] + 21, d["list"]] - level[d["i"] + 1, d["list"]]) / w["x"]["swing"][d["i"], d["list"]], d["sector"], d["size"], d["swing"], d["beta"])) for d in S]

    def news(share, rng):
        """Every company: an item at its own time every 63 sessions. Its worth: what the stock did afterwards, by weeks, later weeks counting less, plus noise."""
        first, value, born, out = rng.integers(0, 63, N), np.full(N, np.nan), np.zeros(N), {}
        for t in range(T):
            hit = np.where((t - first) % 63 == 0)[0]
            hit = hit[t >= first[hit]]
            if len(hit):
                later = sum(0.5 ** ((a + 2.5) / 20) * (path[min(t + a + 5, T - 1)] - path[min(t + a, T - 1)]) for a in range(0, 60, 5)) / w["x"]["swing"][t]
                crowd = np.sort(later[on[t] & np.isfinite(later)])
                known = np.isfinite(later[hit]) & on[t][hit] & (len(crowd) > 50)
                q = np.zeros(len(hit))
                if known.any():
                    q[known] = ndtri((np.searchsorted(crowd, later[hit][known]) + 0.5) / (len(crowd) + 1))
                value[hit], born[hit] = share * q + np.sqrt(1 - share ** 2) * rng.normal(size=len(hit)), t
            if t in wanted:
                out[t] = value * 0.5 ** ((t - born) / 20)
        return [np.nan_to_num(spot(out[d["i"]][d["list"]]) - 0.5) for d in S]
    inside = [d["swing"] > 1 / 6 for d in S]
    members = [d["list"][m] for d, m in zip(S, inside)]
    # every member's own path, so that a book is an average of columns
    grown = [np.vstack([np.ones(len(g)), np.cumprod(1 + np.nan_to_num(np.clip(R[i + 2:i + 2 + H][:, g], -0.95, 5)), 0)]) for i, g in zip(dates, members)]

    def money(scores):
        total, n, kept, turned = np.zeros(T), np.zeros(T), [], []
        for k, (i, g, x, m, s) in enumerate(zip(dates, members, grown, inside, scores)):
            c = np.argsort(-s[m], kind="stable")[: max(1, round(0.2 * len(g)))]
            a, b = x[:, c].mean(1), x.mean(1)
            r = a[1:] / a[:-1] - b[1:] / b[:-1]
            total[i + 2:i + 2 + len(r)] += r
            n[i + 2:i + 2 + len(r)] += 1
            kept.append(set(g[c]))
            if k >= 12:
                turned.append(len(kept[k] - kept[k - 12]) / len(c))
        return 2000 * (total[n > 0] / n[n > 0]).mean() - 2 * np.mean(turned) * 0.10 / 3
    look = lambda s: np.mean([linked(a, b) for a, b in zip(s, after)])       # noqa: E731
    two, place = [d["learned"] + d["price"] for d in S], lambda v: spot(v) - 0.5
    theirs = (look([d["learned"] for d in S]) + look([d["price"] for d in S])) / 2
    print(f"the two legs: order {theirs:.4f} on average, money together {money(two):+.2f}")
    slope = np.mean([look(news(0.15, np.random.default_rng([1, k]))) for k in range(10)]) / 0.15
    for times in (1.0, 2.0, 3.0):
        got = []
        for k in range(draws):
            s = news(times * theirs / slope, np.random.default_rng([2, int(times), k]))
            c = [x - 9 * (place(np.where(m, d["learned"], np.nan)[m]) <= -0.3) - 9 * (place(d["price"][m]) <= -0.3) for x, d, m in ((x[m], d, m) for x, d, m in zip(s, S, inside))]
            wide = [np.where(m, 0.0, 0.0) for m in inside]
            for v, m, x in zip(wide, inside, c):
                v[m] = x
            got.append((look(s), money([a + b for a, b in zip(two, s)]), money(wide), money([0.6 * a + 1.8 * b for a, b in zip(two, s)])))
        q = np.array(got)
        print(f"{times:.0f} times theirs: order {q[:, 0].mean():+.4f}; money, equal say {q[:, 1].mean():+.2f} (highest of {draws}: {q[:, 1].max():+.2f}), sentiment proposes {q[:, 2].mean():+.2f} "
              f"(highest {q[:, 2].max():+.2f}), sentiment at 60% {q[:, 3].mean():+.2f} (highest {q[:, 3].max():+.2f}); at or above +0.30: {np.mean(q[:, 1:].max(1) >= 0.30):.0%}", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["stand-in"]:
        stand_in(sys.argv[sys.argv.index("--bars") + 1])
    elif sys.argv[1:2] == ["chance"]:
        chance()
    else:
        raise SystemExit(__doc__)
