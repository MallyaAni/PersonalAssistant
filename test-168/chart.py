#!/usr/bin/env python3
"""Test #168: the picture of the report. python3 chart.py results.json gone.png"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import turn_of_month as t  # noqa: E402

INK, SOFT, GRID, BLUE, ORANGE = "#191919", "#666666", "#e3e3e3", "#257de0", "#f47230"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "xtick.color": SOFT, "ytick.color": INK})
after = json.load(open(sys.argv[1]))
(R, Z, W), _ = t.load("1965-01-01", "2008-12-31")
keep = [n for n in t.MARKETS]
old = {n: t.alive(Z[[n]].dropna(), W[[n]].reindex(Z[[n]].dropna().index))["gap"] for n in (*keep, "QQQ")}
new = {**after["abroad"]["markets"], "QQQ": after["QQQ_alone"]["gap"]}
names = sorted(keep, key=lambda n: old[n]) + ["QQQ"]
fig, a = plt.subplots(figsize=(9.4, 5.6), facecolor="white")
for y, n in enumerate(names):
    a.plot([old[n], new[n]], [y, y], color=GRID, lw=2, zorder=1)
    a.plot(old[n], y, "o", ms=9, color=BLUE, mec="white", mew=1.5, zorder=3)
    a.plot(new[n], y, "o", ms=9, color=ORANGE, mec="white", mew=1.5, zorder=3)
a.axvline(0, color=INK, lw=1.2, zorder=2)
a.set(yticks=range(len(names)), ylim=(-0.8, len(names) + 0.4), xticks=[-0.05, 0, 0.05, 0.1, 0.15, 0.2])
a.set_yticklabels(names)
a.set_xticklabels(["-0.05", "0", "+0.05", "+0.10", "+0.15", "+0.20"])
a.set_xlabel("lead of the five sessions around the turn of the month, in usual daily moves", fontsize=9.5, color=SOFT)
top = len(names) - 1.0
m1, m2 = np.mean([old[n] for n in keep]), after["abroad"]["gap"]
a.text(m1, len(names) + 0.1, f"to 2008: {m1:+.2f}", ha="center", fontsize=10, fontweight="bold", bbox=dict(fc="white", ec="none", pad=1.5), zorder=5)
a.text(m2 - 0.012, len(names) + 0.1, f"since 2009: {m2:+.2f}", ha="center", fontsize=10, fontweight="bold", bbox=dict(fc="white", ec="none", pad=1.5), zorder=5)
a.set_title("The turn of the month: right everywhere until 2008, gone since", loc="left", fontsize=12.5, fontweight="bold", pad=14, x=-0.13)
for s in ("top", "right", "left", "bottom"):
    a.spines[s].set_visible(False)
a.tick_params(length=0)
fig.text(0.02, -0.01, "Blue: up to 2008. Orange: January 2009 to December 18, 2026. Averages are for the 14 markets abroad.", fontsize=8.5, color=SOFT)
fig.savefig(sys.argv[2], dpi=150, bbox_inches="tight", facecolor="white")
