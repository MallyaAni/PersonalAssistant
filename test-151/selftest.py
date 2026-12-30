#!/usr/bin/env python3
"""Checks for Test #151: the letter rules against the live source, then the scorer on made-up data."""
import itertools
import os
import re

import numpy as np
import pandas as pd

import grade_changes as g

HERE = os.path.dirname(os.path.abspath(__file__))
done = []


def check(name, ok, note=""):
    done.append(bool(ok))
    print(("ok    " if ok else "FAIL  ") + name + (f"   {note}" if note else ""))


def lift(path, *names):
    """Copy functions out of a live file as text, without importing it."""
    src = open(path).read()
    return "\n".join(re.search(rf"^def {n}\(.*?(?=^\S)", src, re.S | re.M).group(0) for n in names)


# 1. the letter, against desk/completed_grades.py
live = {"np": np, "ORD": {"C": 0, "B": 1, "A": 2, "A+": 3}}
exec(lift(f"{HERE}/../desk/completed_grades.py", "analyst_weights", "grade_stances_gen"), live)
combos = list(itertools.product((-1, 0, 1), repeat=2))
v, f = (np.array([[c[k] for c in combos]]) for k in (0, 1))
zero = np.zeros_like(v)
st = {"fundamental": f, "technical": zero, "sentiment": zero, "value": v, "rotation": zero}
w = {"fundamental": 1.0, "technical": 0.0, "sentiment": 1.0, "value": 3.0, "rotation": 0.5}
got, _, _, _ = live["grade_stances_gen"](st, {k: zero * 0.0 for k in st}, w, True, ("fundamental", "sentiment", "value"), "soft")
mine = g.letter(pd.Series(v[0]), pd.Series(f[0]))
check("letters equal the live code for all nine vote pairs", [("C", "B", "A", "A+")[k] for k in got[0]] == mine.tolist(), "".join(mine))

# 2. ranks and votes, against the grading engine's own functions
eng = {"np": np}
exec(lift(f"{HERE}/../desk/grading-system-test-2026-11-08.py", "average_rank", "percentile_rank", "stances_from_ranks"), eng)
rng = np.random.default_rng(151)
x = pd.Series(np.round(rng.normal(size=400), 1)).mask(rng.random(400) < 0.1)
r = eng["percentile_rank"](x.to_numpy()[None, :])
check("percentile ranks equal the live code, ties and gaps included", np.allclose(r[0], g.pct(x), equal_nan=True))
check("votes equal the live code", (eng["stances_from_ranks"](r)[0] == g.stance(x).to_numpy()).all())

# 3. quarters: the fourth is the year minus three
end = pd.to_datetime(["2012-03-31", "2012-06-30", "2012-09-30", "2012-12-31"])
rep = pd.DataFrame({"symbol": "X", "end": end, "doc_type": ["10-Q"] * 3 + ["10-K"], "revenues": [10.0, 11, 12, 50],
                    "known": end + pd.to_timedelta([50, 50, 50, 105], unit="D")})
q = g.quarters(rep)
check("fourth quarter revenue is backed out of the annual report", q.rev.tolist() == [10, 11, 12, 17] and q.known.iloc[3] == end[3] + pd.Timedelta(days=105))


# 4. the scorer
def history(seed, edge=0.0, dates=69, n=900):
    h = np.random.default_rng(seed)
    days = []
    for t in range(dates):
        d = pd.DataFrame({"beta": h.uniform(0.5, 1.8, n), "vol": h.uniform(0.01, 0.04, n), "size": h.normal(22, 1, n), "mom": h.normal(size=n),
                          "letter": h.choice(["A", "B", "C"], n, p=[0.2, 0.2, 0.6]), "new_report": h.integers(0, 2, n)}, [f"T{k}" for k in range(n)])
        d["change"] = h.choice(["up", "down", ""], n, p=[0.03, 0.03, 0.94])
        y = d.beta * h.normal(1, 4) + h.standard_t(4, n) * 9 * d.vol / 0.025 / 1.41 + edge / 2 * ((d.change == "up") * 1.0 - (d.change == "down"))
        d["ret20"] = y / 100
        days.append((f"{t:03d}", d))
    return days


z = np.array([[g.sc.stat(g.spread(history(s), lambda d: d.change == "up", lambda d: d.change == "down", cost=0.0).net)[k] for k in ("mean", "t")] for s in range(150)])
check("no edge: t is centred on zero with spread one", abs(z[:, 1].mean()) < 0.2 and 0.85 < z[:, 1].std() < 1.15, f"mean {z[:, 1].mean():+.2f}, spread {z[:, 1].std():.2f}, typical error {z[:, 0].std():.2f}")
p = [g.score(history(900 + s, edge=1.5))[0]["upgrades_minus_downgrades"]["mean"] for s in range(12)]
check("a planted edge of 1.5 shows as 1.3 after cost", abs(np.mean(p) - 1.3) < 0.25, f"{np.mean(p):.2f}")

print(f"\n{sum(done)} of {len(done)} checks pass")
raise SystemExit(0 if all(done) else 1)
