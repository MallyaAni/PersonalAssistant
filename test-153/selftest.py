#!/usr/bin/env python3
"""Checks for Test #153 on made-up data.  python3 selftest.py"""
import gzip
import json
import os
import tempfile
import warnings

import numpy as np
import pandas as pd

import shared_risk as s

warnings.filterwarnings("ignore")
done = []


def check(name, ok, note=""):
    done.append(bool(ok))
    print(("ok    " if ok else "FAIL  ") + name + (f"   {note}" if note else ""))


def plain(c):
    """The grouping rule written the slow, obvious way."""
    g = [[k] for k in range(len(c))]
    while len(g) > 1:
        v, a, b = max(((c[np.ix_(g[a], g[b])].mean(), -a, -b) for a in range(len(g)) for b in range(a + 1, len(g))))
        if v < s.LINK:
            break
        g[-a] += g.pop(-b)
    return sorted(sorted(x) for x in g)


r = np.random.default_rng(153)
x = r.normal(size=(500, 120, 8)) + np.einsum("btk,bkn->btn", r.normal(size=(500, 120, 3)), r.normal(size=(500, 3, 8)) * 0.8)
x -= x.mean(1, keepdims=True)
x /= np.sqrt((x ** 2).sum(1, keepdims=True))
c, v = np.einsum("bti,btj->bij", x, x), r.uniform(0.01, 0.05, (500, 8))
label, w = s.groups(c), s.one_bet_sizes(v, c, c)
split = [[np.where(q == k)[0].tolist() for k in np.unique(q)] for q in label]
check("groups equal the plain version", all(sorted(split[k]) == plain(c[k]) for k in range(500)), f"{np.mean([len(q) for q in split]):.1f} groups on average")
risk = [[np.sqrt((w[k][g] * v[k][g]) @ c[k][np.ix_(g, g)] @ (w[k][g] * v[k][g])) for g in split[k]] for k in range(500)]
check("every group carries the same risk", max(max(q) / min(q) for q in risk) - 1 < 1e-9)
alone = np.tile(np.eye(8), (500, 1, 1))
inv = 1 / v
check("stocks with no links get the sizes of Test #146", np.allclose(s.one_bet_sizes(v, alone, alone), inv / inv.sum(1, keepdims=True)))
same = np.ones((1, 8, 8))
check("a basket that is one group does too", np.allclose(s.one_bet_sizes(v[:1], same, same), inv[:1] / inv[:1].sum()))
six = np.eye(8)
six[:6, :6] = 0.6 + 0.4 * np.eye(6)
z = s.one_bet_sizes(np.full((1, 8), 0.03), six[None], six[None])[0]
check("six linked stocks count as one holding of three", abs(z[:6].sum() / z.sum() - 0.38) < 0.04, f"{100 * z[:6].sum():.0f}% of the money instead of 75%")

# the loader: a split, a dividend, and a wrong company
day = pd.bdate_range("2016-09-01", "2018-06-29")
true = r.normal(0.0004, 0.015, (len(day), 3))
raw = 50 * np.exp(np.cumsum(true, 0))
raw[300:, 0] /= 2                                             # a two-for-one split on session 300
P = {"R": pd.DataFrame(np.exp(true) - 1, day, ["GOOD", "PAYS", "WRONG"])}
stamp = [int(d.timestamp()) + 14 * 3600 + 1800 for d in day.tz_localize("America/New_York").tz_convert("UTC").normalize()]
with tempfile.TemporaryDirectory() as d:
    for j, t in enumerate(("GOOD", "PAYS", "WRONG")):
        close = raw[:, j].copy()
        ev = {}
        if t == "GOOD":
            close[:300] /= 2
            ev = {"splits": {"1": {"date": stamp[300], "numerator": 2, "denominator": 1}}}
        adj = close.copy()
        if t == "PAYS":
            adj[:200] *= 0.99
        if t == "WRONG":
            close = adj = 30 * np.exp(np.cumsum(r.normal(0, 0.02, len(day))))
        body = {"chart": {"result": [{"timestamp": stamp, "events": ev, "indicators": {"quote": [{"close": close.tolist(), "volume": [1e6] * len(day)}], "adjclose": [{"adjclose": adj.tolist()}]}}]}}
        json.dump(body, gzip.open(f"{d}/{t}.json.gz", "wt"))
    gzip.open(f"{d}/BROKEN.json.gz", "wt").write('{"chart": {"result": null}}')
    P["R"]["BROKEN"] = 0.0
    Q, dropped = s.read_later(d, P)
check("a wrong company and a broken file are dropped", set(dropped) == {"WRONG", "BROKEN"} and list(Q["C"].columns) == ["GOOD", "PAYS"], str(list(dropped)))
check("raw closes come back across a split", np.allclose(Q["C"].GOOD.to_numpy(), raw[:, 0]) and Q["J"].GOOD.iloc[300] == 2 and Q["J"].GOOD.sum() == len(day) + 1)
check("volume is put back on the day's own basis", Q["V"].GOOD.iloc[299] == 5e5 and Q["V"].GOOD.iloc[300] == 1e6)
check("returns ignore the split and include the dividend", abs(Q["R"].GOOD.iloc[300] - (np.exp(true[300, 0]) - 1)) < 1e-9 and Q["R"].PAYS.iloc[200] > np.exp(true[200, 1]) - 1 + 0.009)

print(f"\n{sum(done)} of {len(done)} checks pass")
os._exit(0 if all(done) else 1)
