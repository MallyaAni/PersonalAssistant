#!/usr/bin/env python3
"""Tests #169 and #170: the pictures of the report. python3 chart.py results.json fair-systems.csv.gz iren-2026.csv OUTDIR"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

INK, SOFT, GRID, BLUE, ORANGE, GRAY, GREEN = "#191919", "#666666", "#e3e3e3", "#257de0", "#f47230", "#c9c9c9", "#00b894"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.edgecolor": GRID, "xtick.color": SOFT, "ytick.color": INK, "axes.labelcolor": SOFT})
res, fair, iren, out = json.load(open(sys.argv[1])), pd.read_csv(sys.argv[2]), pd.read_csv(sys.argv[3]), sys.argv[4]


def bare(a):
    for s in ("top", "right", "left", "bottom"):
        a.spines[s].set_visible(False)
    a.tick_params(length=0)


# ---------------------------------------------------------------- what each part knows, and what 1,800 systems made of it
fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.6), facecolor="white", gridspec_kw={"width_ratios": (1.12, 1), "wspace": 0.16})
P = res["every piece"]
parts = [("Value", "value", "55%"), ("Sales growth", "fundamentals", "18%"), ("Rotation", "rotation 10", "9%"), ("Month chart", "charts monthly", "0%"), ("Week chart", "charts weekly", "0%"), ("Day chart, pulled back", "charts daily", "0%"), None,
         ("Letter as it is today", "letter", ""), ("Scale, half of it charts", "scale, charts half", "")]
y = 0
for q in parts:
    if q:
        name, key, w = q
        v = P[f"{key}, 5"]
        m, e = 50 + 100 * v["value"] / 3, 100 * abs(v["value"] / v["t"]) / 3 * 1.96
        good = v["t"] > 2
        a.plot([m - e, m + e], [y, y], color=BLUE if good else GRAY, lw=2, solid_capstyle="round", zorder=2)
        a.plot(m, y, "o", ms=9, color=BLUE if good else GRAY, mec="white", mew=1.5, zorder=3)
        a.text(48.86, y, name, va="center", fontsize=10.5, fontweight="bold" if not w else "normal")
        a.text(51.02, y, w, va="center", ha="right", fontsize=10.5, color=INK)
        a.text(m, y - 0.36, f"{m:.1f}", ha="center", fontsize=9, color=SOFT, bbox=dict(fc="white", ec="none", pad=1.2), zorder=2)
    y += 1
a.axvline(50, color=INK, lw=1.2, zorder=1)
a.text(50, -0.85, "a coin", ha="center", va="bottom", fontsize=9, color=SOFT, bbox=dict(fc="white", ec="none", pad=1.5))
a.text(51.02, -0.85, "weight today", ha="right", va="bottom", fontsize=9, color=SOFT)
a.set(xlim=(48.84, 51.04), ylim=(y - 0.3, -1.1), yticks=[], xticks=[49.6, 50, 50.4, 50.8])
a.set_xticklabels(["49.6", "50", "50.4", "50.8"])
a.set_xlabel("how often the better of two stocks is named, out of 100, next 5 sessions", fontsize=9.5)
a.set_title("Most weight sits on the part that ranks like a coin", loc="left", fontsize=12.5, fontweight="bold", pad=22)
bare(a)
x = fair["against QQQ"].to_numpy()
bins = np.arange(-34, 10, 1.0)
for lo in bins:
    n = ((x >= lo) & (x < lo + 1)).sum()
    b.bar(lo + 0.5, n, width=0.86, color=BLUE if lo >= 0 else GRAY, zorder=2)
top = max(((x >= lo) & (x < lo + 1)).sum() for lo in bins)
b.axvline(0, color=INK, lw=1.2, zorder=3)
b.text(-0.5, top * 1.09, "QQQ", ha="right", fontsize=10, fontweight="bold")
b.text(1.0, top * 0.36, f"{(x > 0).sum()}\nahead", color=INK, fontsize=10.5, fontweight="bold")
b.text(-24, top * 0.62, f"{(x <= 0).sum():,} behind", color=INK, fontsize=10.5, fontweight="bold")
b.axvline(7.8, color=ORANGE, lw=1.5, ls=(0, (2, 2)), zorder=3)
b.text(8.3, top * 0.95, "needed before\ntaxes, just to\nequal QQQ: +8", ha="left", va="center", fontsize=9, color=INK)
b.set(xlim=(-26, 16.5), ylim=(0, top * 1.18), yticks=[], xticks=[-24, -16, -8, 0, 8])
b.set_xticklabels(["-24", "-16", "-8", "0", "+8"])
b.set_xlabel("points a year against QQQ after costs", fontsize=9.5)
b.set_title("1,800 systems on years they had not seen", loc="left", fontsize=12.5, fontweight="bold", pad=22)
bare(b)
fig.text(0.125, -0.045, "April 2017 to November 2026. Left: companies the system never graded, lines are 95% ranges, tone cannot be tested. Right: the fair list with the board's companies of 2017 put back.\n"
         "Needed before taxes: an account that pays 35% on short gains and 15% on long ones, QQQ held all the time.", fontsize=8.5, color=SOFT, va="top")
fig.savefig(os.path.join(out, "design-space.png"), dpi=150, bbox_inches="tight", facecolor="white")

# ---------------------------------------------------------------- IREN's year
fig, a = plt.subplots(figsize=(10, 4.4), facecolor="white")
t = pd.to_datetime(iren.day)
for k, c, dy in (("month chart", BLUE, 0), ("week chart", GREEN, 0), ("day chart", GRAY, 0)):
    a.plot(t, iren[k], color=c, lw=2.2 if k != "day chart" else 1.4, zorder=3 if k != "day chart" else 2)
end = iren.iloc[-1]
start = iren.iloc[0]
for k, c in (("month chart", BLUE), ("week chart", GREEN), ("day chart", GRAY)):
    a.plot(t.iloc[0], start[k], "o", ms=7, color=c, mec="white", mew=1.2, zorder=4)
    a.text(t.iloc[0] - pd.Timedelta(days=6), start[k], k.split()[0], ha="right", va="center", fontsize=10, color=INK)
a.fill_between([pd.Timestamp("2026-02-10"), t.iloc[-1]], 104, 111, color="#efefef", lw=0)
a.text(pd.Timestamp("2026-07-03"), 107.4, "letter: C from February 10 on, without a change", ha="center", va="center", fontsize=10)
a.set(ylim=(-3, 112), yticks=[0, 25, 50, 75, 100], xlim=(t.iloc[0] - pd.Timedelta(days=34), t.iloc[-1] + pd.Timedelta(days=4)))
a.grid(axis="y", color=GRID, lw=0.8)
a.set_axisbelow(True)
a.set_ylabel("place among about 750 stocks", fontsize=9.5)
a.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
a.xaxis.set_major_locator(matplotlib.dates.MonthLocator(bymonth=(1, 3, 5, 7, 9, 11)))
a.set_title("IREN in 2026: the letter stood still, the charts did not", loc="left", fontsize=12.5, fontweight="bold", pad=10)
bare(a)
fig.text(0.125, -0.02, "Chart strength on month, week and day bars, weekly readings to November 24, 2026. 100 = strongest. One stock shows the speed, not that it pays.", fontsize=8.5, color=SOFT)
fig.savefig(os.path.join(out, "iren-2026.png"), dpi=150, bbox_inches="tight", facecolor="white")
