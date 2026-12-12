#!/usr/bin/env python3
"""TEST #97 — feasibility check (run before any simulation).

Reproduce #95's stress-day count with the exact regime-gate timing:
stress(d) = VIX close as of the PRIOR session >= 30, using
Chassis33.vix_full (data/vix_close.csv), the same series and timing
build_signal uses for its VIX leg (v1 = vix_full.loc[:d1].iloc[-1],
d1 = prior session).
"""
import importlib.util
import json
import os

import pandas as pd

FILES = os.path.dirname(os.path.abspath(__file__))
WIN_START, WIN_END = "2022-10-03", "2026-11-04"

spec = importlib.util.spec_from_file_location(
    "fe", os.path.join(FILES, "final-engine-backtest-2026-11-12.py"))
fe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fe)

chassis = fe.Chassis33()
cal = chassis.make_cal(WIN_END)
sig = chassis.build_signal(cal)
vix = chassis.vix_full

# stress at position p = VIX value as of the prior session (QCAL[p-1]).
QCAL = chassis.qqq.index
stress = {}
for p, d in enumerate(cal):
    if p == 0:
        stress[d] = False
        continue
    # vix as of prior session, same as build_signal's v1
    v1 = vix.loc[:QCAL[QCAL.get_loc(d) - 1]].iloc[-1]
    stress[d] = bool(v1 >= 30.0)
stress = pd.Series(stress)

days = cal[1:]
s = stress.loc[days]
riskon = sig.loc[days].astype(bool)
print(f"window days: {len(days)}")
print(f"risk-on days: {int(riskon.sum())}")
print(f"stress days (VIX prior close >= 30): {int(s.sum())}")
print(f"stress AND risk-on: {int((s & riskon).sum())}")
print(f"stress AND risk-off: {int((s & ~riskon).sum())}")
for g, (a, b) in fe.GATE_PERIODS.items():
    sub = s.loc[a:b]
    sub_r = riskon.loc[a:b]
    print(f"{g}: stress {int(sub.sum())} / risk-on overlap {int((sub & sub_r).sum())}")

# episodes: maximal runs of consecutive stress days
eps = []
cur = []
prev_idx = None
for d in days[s]:
    i = list(days).index(d)
    if prev_idx is not None and i == prev_idx + 1:
        cur.append(d)
    else:
        if cur:
            eps.append(cur)
        cur = [d]
    prev_idx = i
if cur:
    eps.append(cur)
print(f"episodes: {len(eps)}")
for e in eps:
    print(f"  {e[0].date()} -> {e[-1].date()} ({len(e)} days)")

out = {
    "window_days": int(len(days)),
    "riskon_days": int(riskon.sum()),
    "stress_days": int(s.sum()),
    "stress_and_riskon": int((s & riskon).sum()),
    "stress_and_riskoff": int((s & ~riskon).sum()),
    "by_period": {g: {"stress": int(s.loc[a:b].sum()),
                      "stress_and_riskon": int((s.loc[a:b] & riskon.loc[a:b]).sum())}
                  for g, (a, b) in fe.GATE_PERIODS.items()},
    "episodes": [[str(x.date()) for x in e] for e in eps],
    "stress_dates": [str(d.date()) for d in days[s]],
}
with open(os.path.join(FILES, "test-97-feasibility.json"), "w") as f:
    json.dump(out, f, indent=1)
print("WROTE test-97-feasibility.json")
