#!/usr/bin/env python3
"""Study #161: does any way of adapting to the market of the day beat learning from everything so far? Old years only, 2001 to February 2017.

  python3 regimes.py --bars bars-2001-2009.npz bars-2010-2017.npz --vix vix-daily.csv
  python3 regimes.py --stop                the proposed stop rule on Test #158's own later years, needs nothing but the repository

The bars are the two files behind Test #158 (test-155/worlds.py builds them from public archives). Same stocks, inputs, answer and trees as Test #158.
"""
import argparse
import os
import sys
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("test-158", "test-155"):
    sys.path.insert(0, os.path.join(HERE, "..", d))
import pick_model as pm  # noqa: E402

warnings.filterwarnings("ignore")
SCORED = "2006-01-01"
USED = (("2001-01-01", "2009-12-31"), ("2010-02-15", "2017-02-28"))          # the part of each file Test #158 learned from; the first file overlaps the second


def table(files, vix):
    """One row per listed stock and week: six inputs, the next 20 sessions, and who it was."""
    out = {k: [] for k in ("X", "gain", "swing", "who", "date")}
    for f, path in enumerate(files):
        w = pm.load(path, vix)
        level = np.cumsum(w["log"], axis=0)
        for i in range(260, len(w["days"]) - pm.AHEAD - 2, pm.EVERY):
            r = pm.rows(w, i) if USED[f][0] <= w["days"][i] <= USED[f][1] else None
            if r is None:
                continue
            names, x, *_ = r
            for k, v in (("X", x), ("gain", np.expm1(level[i + 1 + pm.AHEAD][names] - level[i + 1][names])), ("swing", w["x"]["swing"][i][names]), ("who", names + 100000 * f),
                         ("date", np.full(len(names), w["days"][i]))):
                out[k].append(v)
        del w, level                                                         # the two files do not fit in memory together
    return {k: np.concatenate(v) for k, v in out.items()}


class Study:
    def __init__(self, t):
        self.t = t
        self.when, self.at, n = np.unique(t["date"], return_inverse=True, return_counts=True)
        self.edge, self.N = np.concatenate([[0], np.cumsum(n)]), len(n)
        self.rows = [slice(self.edge[i], self.edge[i + 1]) for i in range(self.N)]
        self.y, self.wild, self.even = self.rank(t["gain"] / t["swing"]), self.rank(t["swing"]) > 1 / 6, (1 / n)[self.at]
        self.first = int(np.searchsorted(self.when, SCORED))

    def rank(self, v):
        return np.concatenate([(x := v[s]).argsort(kind="stable").argsort() / (len(x) - 1) - 0.5 for s in self.rows])

    def walk(self, how="year", weigh=None, X=None, state=None):
        """A new model for each year or quarter. weigh(training weeks, first week to predict) sets what counts; state gives each state its own model."""
        import lightgbm
        X, out = self.t["X"] if X is None else X, np.full(len(self.y), np.nan)
        key = [d[:4] if how == "year" else d[:4] + str((int(d[5:7]) - 1) // 3) for d in self.when]
        i = self.first
        while i < self.N:
            j = i
            while j < self.N and key[j] == key[i]:
                j += 1
            past = np.arange(0, i - 5)                                       # five weeks of gap: every answer was complete
            w = np.ones(len(past)) if weigh is None else weigh(past, i)
            for g in [None] if state is None else np.unique(state[i:j]):
                d, wd, ahead = (past, w, np.arange(i, j)) if g is None else (past[state[past] == g], w[state[past] == g], np.arange(i, j)[state[i:j] == g])
                if (wd > 1e-4).sum() < 40:
                    d, wd = past, np.ones(len(past))
                m = np.zeros(self.N)
                m[d] = np.where(wd > 1e-4, wd, 0)
                use, new = m[self.at] > 0, np.isin(self.at, ahead)
                sw = (m[self.at] * self.even)[use]
                settings = dict(pm.TREES, min_child_samples=min(2000, max(300, int(use.sum() / 100))))
                out[new] = lightgbm.LGBMRegressor(**settings).fit(X[use], self.y[use], sample_weight=sw / sw.mean()).predict(X[new])
            i = j
        return out

    def best_fifth(self, p, group):
        """Week by week: the best fifth less its group, and the cost of its turnover."""
        top, moved, before = np.full(self.N, np.nan), [], {}
        for i in range(self.first, self.N):
            s, k = self.rows[i], group[self.rows[i]]
            r = p[s][k].argsort(kind="stable").argsort() / k.sum()
            g, now = 100 * self.t["gain"][s][k], set(self.t["who"][s][k][r >= 0.8])
            top[i] = g[r >= 0.8].mean() - g.mean()
            if i - 4 in before:
                moved.append(1 - len(now & before[i - 4]) / len(now))
            before[i] = now
        return top, 0.2 * float(np.mean(moved))

    def show(self, name, p):
        out, kept = [], self.__dict__.setdefault("plain", {})
        for label, group in (("jumpy", self.wild), ("all", np.ones(len(self.y), bool))):
            top, cost = self.best_fifth(p, group)
            v = (top - cost)[self.first:]
            less = v - kept.setdefault(label, v)                             # against the first way shown, learning from everything so far
            out.append(f"{label} {v.mean():+.2f} (t {t_value(v):+.1f})" + (f", less plain {less.mean():+.2f} (t {t_value(less):+.1f})" if less.any() else ""))
        print(f"{name:62s} " + " | ".join(out), flush=True)


def t_value(v):
    """Average t of the four series of windows that do not overlap."""
    return float(np.mean([x.mean() / (x.std(ddof=1) / len(x) ** 0.5) for x in (v[k::4] for k in range(4))]))


def stop_rule(promise=0.30, swing=1.64, windows=6):
    """Stop when the average so far is two standard errors below the promise, looked at after every 20 sessions from the sixth on."""
    import pandas as pd
    d = pd.read_csv(os.path.join(HERE, "..", "test-158", "daily-jumpy.csv.gz")).dropna()
    x, day = (2000 * (d.best - d.group) - d.best_cost).to_numpy(), d.days.to_numpy()
    print("swing of one 20-session window in the later years:", round(float(np.std([x[k:k + 20].mean() for k in range(0, len(x) - 19, 20)], ddof=1)), 2), "points")
    for year in range(2017, 2026):
        y = x[np.searchsorted(day, f"{year}-01-01"):]
        so_far = [y[:20 * n].mean() for n in range(1, len(y) // 20 + 1)]
        n = next((n for n in range(windows, len(so_far) + 1) if so_far[n - 1] < promise - 2 * swing / n ** 0.5), None)
        end = n or len(so_far)
        print(f"started {year}:", f"stopped {day[len(x) - len(y) + 20 * n - 1]}" if n else "never stopped", f"after {end} windows, {so_far[end - 1] * end:+.1f} points against its group")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--bars", nargs=2)
    a.add_argument("--vix")
    a.add_argument("--stop", action="store_true")
    x = a.parse_args()
    if x.stop:
        return stop_rule()
    S = Study(table(x.bars, x.vix))
    print(S.N, "weekly dates", S.when[0], "to", S.when[-1] + ",", len(S.y), "rows")
    X, start = S.t["X"], S.edge[:-1]
    market, vix = X[start, 4], X[start, 5]
    years = lambda past, i: (i - past) / 52.0                                # noqa: E731
    plain = S.walk()
    S.show("everything so far, each January (#158)", plain)
    S.show("everything so far, each quarter", S.walk("quarter"))
    for n in (5, 3, 2):
        S.show(f"last {n} years only", S.walk(weigh=lambda p, i, n=n: (years(p, i) <= n).astype(float)))
    S.show("last 3 years only, each quarter", three := S.walk("quarter", lambda p, i: (years(p, i) <= 3).astype(float)))
    for n in (4, 2, 1):
        S.show(f"recent weeks count more, half after {n} years", S.walk(weigh=lambda p, i, n=n: 0.5 ** (years(p, i) / n)))
    S.show("own model above and below the 200-day average", S.walk(state=(market > 0).astype(int)))
    S.show("own model for high and low VIX", S.walk(state=(vix > 1).astype(int)))
    swing = np.array([np.median(S.t["swing"][s]) for s in S.rows])
    here = np.column_stack([np.clip(market / 0.1, -3, 3), np.log(swing / np.median(swing[:S.first])) / 0.3, (vix - 1) / 0.1])
    S.show("learn mostly from days like today, each quarter", S.walk("quarter", lambda p, i: np.exp(-((here[p] - here[i]) ** 2).sum(axis=1) / 2)))
    paid = []
    for col, sign in ((0, 1), (2, 1), (3, -1)):                              # what strength, nearness to the high, and calm paid, from finished windows only
        r = S.rank(sign * X[:, col])
        paid.append(100 * np.array([S.t["gain"][s][r[s] > 0.3].mean() - S.t["gain"][s][r[s] <= -0.3].mean() for s in S.rows]))
    for n, label in ((26, "half year"), (52, "year")):
        seen = np.column_stack([[v[max(0, i - 5 - n + 1):i - 4].mean() if i - 5 >= n // 2 else 0.0 for i in range(S.N)] for v in paid]).astype("float32")
        S.show(f"also shown what each style paid in the last {label}", S.walk(X=np.hstack([X, seen[S.at]])))
    whole = lambda p: S.rank(np.where(np.isfinite(p), p, 0))                 # noqa: E731
    S.show("average of a long and a short memory", whole(plain) + whole(three))
    for label, group in (("jumpy", S.wild), ("all", np.ones(len(S.y), bool))):
        top, cost = S.best_fifth(plain, group)
        v = top - cost
        for weeks in (13, 26, 52, 104) if label == "jumpy" else ():
            before = np.array([np.nanmean(v[i - 5 - weeks + 1:i - 4]) if i - 5 - weeks + 1 >= S.first else np.nan for i in range(S.N)])
            ok = np.isfinite(before) & np.isfinite(top)
            print(f"   result of the last {weeks} finished weeks against the next: correlation {np.corrcoef(before[ok], top[ok])[0, 1]:+.2f}; "
                  f"after a good stretch {top[ok & (before > 0)].mean():+.2f}, after a bad one {top[ok & (before <= 0)].mean():+.2f}, before costs")
        before = np.array([np.nanmean(v[i - 56:i - 4]) if i - 30 >= S.first else np.nan for i in range(S.N)])
        ok = np.isfinite(before)
        print(f"switched off after a losing year, {label}: {np.where(before > 0, v, 0)[ok].mean():+.2f} against {v[ok].mean():+.2f} always on, off {np.mean(before[ok] <= 0):.0%} of the time")
    below, spells, run = market <= 0, [], 0
    for b in [*below[S.first:], False]:
        spells, run = (spells, run + 1) if b else (spells + [run], 0)
    print("weeks below the 200-day average:", f"{below[S.first:].mean():.0%};", "spells of eight weeks or more:", [n for n in spells if n >= 8])
    return None


if __name__ == "__main__":
    main()
