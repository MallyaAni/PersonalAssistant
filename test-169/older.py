#!/usr/bin/env python3
"""Behind Test #169: which way did the charts point in 1998 to 2010? Large US companies, prices only, from the thirty-year file of Test #154 (build_google.py).  python3 older.py --prices google.npz"""
import argparse

import numpy as np

import space as s

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--prices", required=True)
w = s.fc.old_world(p.parse_args().prices)
seen = np.isfinite(w["R"])
first, E = np.where(seen.any(0), seen.argmax(0), 10 ** 6), {"w": w, "dates": []}
for i in range(420, len(w["days"]) - 30, s.WEEK):
    if "1995-09" <= w["days"][i] <= "2010-12-31":
        n = np.where(w["on"][i] & ~w["marked"] & ~w["board"] & np.isfinite(w["x"]["swing"][i]))[0]
        if len(n) >= 150:
            swing = w["x"]["swing"][i]
            E["dates"].append({"i": i, "day": str(w["days"][i]), "list": n, "swing": s.place(swing[n]), "size": s.place(w["dollars"][i][n]), "beta": s.place(w["beta"][i][n]), "raw_swing": swing[n]} | s.charts(w["path"], first, i, swing, n))
s.answers(E)
print(f"{len(E['dates'])} weekly dates, {E['dates'][0]['day']} to {E['dates'][-1]['day']}, about {np.median([len(d['list']) for d in E['dates']]):.0f} companies. Strength on each chart, order after 5, 10, 20 sessions: average, t, halves")
s.show(s.table(E, [*s.FRAMES]), [*s.FRAMES])
