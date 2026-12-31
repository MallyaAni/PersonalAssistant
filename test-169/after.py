#!/usr/bin/env python3
"""After #169 was read, no bar: what is the ranking worth in money, how fragile is a system, which settings held in both eras.  python3 after.py --bars bars.npz --systems systems.csv.gz"""
import argparse

import numpy as np
import pandas as pd

import space as s

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--bars", required=True)
p.add_argument("--systems", required=True)
a = p.parse_args()
K, O, L = 100 * 252 / s.WEEK, s.old_era(a.bars), s.later_era(a.bars)


def fifths(E, key, scope, books=4):
    """Best fifth, worst fifth and the group: weekly growth before costs, each book held 20 sessions."""
    G, q, _ = s.market(E)
    tie, P, out = np.random.default_rng(1).random(len(E["w"]["names"])), [], np.full((len(G), 3), np.nan)
    for d in E["dates"]:
        k = s.inside(d, scope) & np.isfinite(d[key])
        n = d["list"][k]
        o, m = n[np.lexsort((tie[n], -d[key][k]))], int(round(0.2 * len(n)))
        P.append((o[:m], o[-m:], n) if len(n) >= 40 else None)
    for t in range(len(G)):
        b = [x for x in P[max(0, t - books + 1):t + 1] if x]
        if b:
            out[t] = [np.mean([G[t][x[j]].mean() for x in b]) for j in range(3)]
    return out[np.isfinite(out).all(1)]


print("points a year before costs, books of 20 sessions: best fifth less group (t), worst fifth less group (t), best less worst (t). Old years || unseen years")
for score in ("letter", "scale, no charts", "scale, charts equal", "scale, charts half", "charts monthly", "fundamentals", "value", "learned"):
    for scope in s.SCOPES:
        x = []
        for E in (O, L):
            r = fifths(E, score, scope)
            m, t = s.t_values(K * np.column_stack([r[:, 0] - r[:, 2], r[:, 1] - r[:, 2], r[:, 0] - r[:, 1]]))
            x.append("  ".join(f"{u:+5.1f} ({v:+.1f})" for u, v in zip(m, t)))
        print(f"  {score:20s} {scope:6s} " + " || ".join(x))
t = pd.read_csv(a.systems)
print("\naverage lead over the own list by setting, old years and unseen years; lead over QQQ on unseen years")
for c in ("group", "names", "exit", "amounts", "market"):
    print(t.groupby(c)[["old years, against its list", "unseen, against its list", "unseen, against QQQ"]].mean().round(1).to_string())
c = []
for d in L["dates"][::5]:
    x = s.place(L["w"]["x"]["strength"][d["i"]][d["list"]])
    k = np.isfinite(x) & np.isfinite(d["monthly"])
    c += [np.corrcoef(x[k], d["monthly"][k])[0, 1]] if k.sum() > 100 else []
print(f"\nthe month chart and the twelve-month strength of #158 agree to {np.mean(c):.2f}")
G, q, _ = s.market(L)
up, tie, r, g = np.array([d["up"] for d in L["dates"]], float), np.random.default_rng(169).random(len(L["w"]["names"])), np.random.default_rng(5), []
for _ in range(60):
    for d in L["dates"]:
        d["shaken"] = d["scale, charts half"] + r.normal(0, 0.004, len(d["list"]))
    g.append(s.yearly(s.result(s.holdings(L, "shaken", "score", "jumpy", "20", "equal", tie), G, q, up)[0]))
print(f"my jumpy system with scores shaken by less than one place in a hundred, 60 times: {min(g):.1f}% to {max(g):.1f}% a year, middle {np.median(g):.1f}%")
