#!/usr/bin/env python3
"""Test #173 again with separate code, purchase by purchase, for four of the thirteen exits on the unseen years. Nothing is taken from exits.py or space.py.
  python3 recheck.py [--results results.json]"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-169"))
import recheck as r  # noqa: E402  the second program of #169: prices, list, t


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", default=os.path.join(HERE, "results.json"))
    a = p.parse_args()
    w = r.later()
    names, days = np.asarray(w["names"]).astype(str), pd.to_datetime(w["days"])
    price = pd.DataFrame(np.exp(np.cumsum(w["log"], axis=0)))
    log = np.log(price)
    under = {"two closes below the 21-day EMA": (log < log.ewm(span=21, adjust=False).mean()).to_numpy(), "close below the 200-day average": (log < log.rolling(200).mean()).to_numpy()}
    q = under["two closes below the 21-day EMA"]
    under["two closes below the 21-day EMA"] = q & np.vstack([np.zeros((1, q.shape[1]), bool), q[:-1]])
    P = price.to_numpy()
    z = [np.load(r.at("test-160", f"rows-later-{k}.npz")) for k in (1, 2)]
    rows = pd.DataFrame({"i": z[0]["i"].astype(int), "name": z[0]["name"].astype(int), "board": z[0]["board"]})
    rows = rows[~rows.board | np.isin(names[rows.name], list(r.FAIR))]
    out = {}
    for i, d in rows.groupby("i"):
        buy, last = i + 1, i + 61
        if last >= len(P):
            continue
        n = d["name"].to_numpy()
        third = np.digitize(r.rank(pd.Series(w["x"]["swing"][i][n])).to_numpy(), [-1 / 6, 1 / 6], right=False)
        for rule in ("two closes below the 21-day EMA", "close below the 200-day average", "8% under the purchase", "25% over the purchase"):
            added, paid = np.zeros(len(n)), np.zeros(len(n))
            for c in np.unique(third):
                members = np.where(third == c)[0]
                club = P[buy:last + 1][:, n[members]]
                rest = (club[-1] / club).mean(axis=1)                        # the average stock of the third, from each session to the last
                for m in members:
                    x = P[buy:last + 1, n[m]] / P[buy, n[m]]
                    if rule in under:
                        s = under[rule][buy:last + 1, n[m]]
                        hits = [] if s[0] else np.where(s[1:59])[0] + 1
                    else:
                        hits = np.where(x[1:59] < 0.92 if rule.startswith("8") else x[1:59] > 1.25)[0] + 1
                    if len(hits):
                        k = hits[0] + 1
                        added[m], paid[m] = x[k] * rest[k] - x[60], 0.002 * x[k]
            for g, who in (("all", slice(None)), ("jumpy", third == 2)):
                out.setdefault((rule, g), []).append((added[who].mean(), (added - paid)[who].mean()))
    x = json.load(open(a.results))["unseen"]
    print("points a year the rule adds on the unseen years, before and after costs, here (t) | in results.json")
    for (rule, g), v in out.items():
        v = 420 * np.array(v)
        (m, t), (m2, t2), q = r.t13(v[:, 0]), r.t13(v[:, 1]), x[f"{rule} | {g}"]
        print(f"  {rule:34s} {g:6s} {m:+.2f} ({t:+.1f}), {m2:+.2f} ({t2:+.1f}) | {q['value']:+.2f} ({q['t']:+.1f}), {q['after costs']:+.2f} ({q['t after costs']:+.1f})")


if __name__ == "__main__":
    main()
