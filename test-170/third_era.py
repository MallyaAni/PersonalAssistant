#!/usr/bin/env python3
"""After #170 was read, no bar: the closest candidate in a third era, 1998 to 2010. Large US companies, prices only, only companies that still existed in 2017.
  python3 third_era.py --prices google.npz          (the thirty-year file of Test #154, build_google.py)"""
import argparse

import numpy as np
import pandas as pd

import fair as f

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--prices", required=True)
s, K = f.s, 100 * 252 / f.s.WEEK
w = s.fc.old_world(p.parse_args().prices)
seen = np.isfinite(w["R"])
first, E = np.where(seen.any(0), seen.argmax(0), 10 ** 6), {"w": w, "dates": []}
for i in range(420, len(w["days"]) - 30, s.WEEK):
    if "1995-09" <= w["days"][i] <= "2010-12-31":
        n = np.where(w["on"][i] & ~w["marked"] & ~w["board"] & np.isfinite(w["x"]["swing"][i]))[0]
        if len(n) >= 150:
            d = {"i": i, "day": str(w["days"][i]), "list": n, "swing": s.place(w["x"]["swing"][i][n]), "size": s.place(w["dollars"][i][n])} | s.charts(w["path"], first, i, w["x"]["swing"][i], n)
            d |= {"charts weekly": s.zero(d["weekly"]), "charts monthly": s.zero(d["monthly"]), "charts all": s.zero(s.place(-s.zero(d["daily"]) + s.zero(d["weekly"]) + s.zero(d["monthly"])))}
            E["dates"].append(d)
gap = [k for k in range(1, len(E["dates"])) if E["dates"][k]["i"] - E["dates"][k - 1]["i"] != s.WEEK]       # early weeks with too few companies are left out
E["dates"] = E["dates"][gap[-1]:] if gap else E["dates"]
days, _, q, _ = s.md.qqq()
E["qqq"] = pd.Series(np.cumsum(np.log1p(q)), days).reindex(w["days"]).ffill().bfill().to_numpy()
G, qq, keep = s.market(E)
day, tie = np.array([d["day"] for d in E["dates"]])[keep], np.random.default_rng(169).random(len(w["names"]))
own = np.array([G[t][d["list"][s.inside(d, "jumpy")]].mean() for t, d in enumerate([d for d, k in zip(E["dates"], keep) if k])])
print(f"{len(day)} weeks, {day[0]} to {day[-1]}, about {np.median([len(d['list']) for d in E['dates']]):.0f} companies. 20 jumpy stocks, always in stocks, after costs")
for score in ("charts weekly", "charts monthly", "charts all"):
    for exit_ in ("score", "20"):
        r = s.result(s.holdings(E, score, exit_, "jumpy", "20", "equal", tie), G, qq, np.ones(len(E["dates"])))[0]
        x = K * (r - own)
        m, t = s.t_values(x[:, None])
        late = day >= "1999-04-01"
        l, u = s.t_values((K * (r - qq))[late][:, None])
        h = len(x) // 2
        print(f"  {score:15s} exit {exit_:5s}: {s.yearly(r):5.1f}% a year, average jumpy stock {s.yearly(own):5.1f}% | against it {m[0]:+5.1f} (t {t[0]:+.1f}), halves {x[:h].mean():+5.1f} {x[h:].mean():+5.1f} | since April 1999: {s.yearly(r[late]):5.1f}% against QQQ {s.yearly(qq[late]):5.1f}%, {l[0]:+.1f} (t {u[0]:+.1f}) | deepest fall {s.fall(r):.0f}%")
