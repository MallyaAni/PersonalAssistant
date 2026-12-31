#!/usr/bin/env python3
"""Test #175: the picture of the report. python3 chart.py results.json OUT.png"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, SOFT, GRID, BLUE, ORANGE, GRAY, GREEN = "#191919", "#666666", "#e3e3e3", "#257de0", "#f47230", "#b9b9b9", "#00b894"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.edgecolor": GRID, "xtick.color": SOFT, "ytick.color": INK, "axes.labelcolor": SOFT})
r = json.load(open(sys.argv[1]))
SETS = (("main list, 2017 to 2026", BLUE, "o", "main list 2017 to 2026"), ("smaller companies, 2012 to 2017", GREEN, "s", "smaller 2012 to 2017"), ("large companies, 1998 to 2010", ORANGE, "D", "large 1998 to 2010"))


def bare(a):
    for s in ("top", "right", "left", "bottom"):
        a.spines[s].set_visible(False)
    a.tick_params(length=0)


fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.4), facecolor="white", gridspec_kw={"width_ratios": (1.25, 1), "wspace": 0.1})
rows = (("21 stands under 50", "week 21 under 50"), ("21 has just crossed under 50", "week 21 under 50, new"), ("cross under announced", "week 21 under 50 announced"), ("cross over announced", "week 21 over 50 announced"), ("21 has just crossed over 50", "week 21 over 50, new"))
for y, (name, key) in enumerate(rows):
    a.text(-27.5, y, name[0].upper() + name[1:], va="center", fontsize=10.5)
    a.plot([-11.5, 7], [y, y], color=GRID, lw=1, zorder=1)
    for k, (s, c, m, _) in enumerate(SETS):
        v = r[s]["groups"][f"{key} | jumpy | 60"]["value"]
        a.plot(v, y + (k - 1) * 0.16, m, ms=9 if m != "D" else 8, color=c, mec="white", mew=1.4, zorder=3, label=SETS[k][3] if y == 0 else None)
a.axvline(0, color=INK, lw=1.2, zorder=2)
a.text(0, -0.72, "like the average stock", ha="center", fontsize=9, color=SOFT, bbox=dict(fc="white", ec="none", pad=1))
a.set(xlim=(-27.8, 7.5), ylim=(len(rows) - 0.4, -1.0), yticks=[], xticks=[-10, -5, 0, 5])
a.set_xticklabels(["-10", "-5", "0", "+5"])
a.set_xlabel("points a year against the average jumpy stock, next 60 sessions", fontsize=9.5, x=0.72)
a.set_title("The weekly cross says little, being under says a bit", loc="left", fontsize=12.5, fontweight="bold", pad=34)
a.legend(loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=3, frameon=False, fontsize=9, handletextpad=0.2, columnspacing=1.2, borderaxespad=0.2)
bare(a)
P = (("Lines on the month chart", "lines, month"), ("Lines on the week chart", "lines, week"), ("Lines on the day chart", "lines, day"), ("Early on the month chart", "early, month"), ("Early on the week chart", "early, week"), ("Early on the day chart", "early, day"), ("Learned from everything", "learned"))
main = r["main list, 2017 to 2026"]["order"]
for y, (name, key) in enumerate(P):
    v = main[f"{key}, 5"]
    m, e = 50 + 100 * v["value"] / 3, 100 * abs(v["value"] / v["t"]) / 3 * 1.96
    good = v["p"] <= 0.025 / 3
    b.plot([m - e, m + e], [y, y], color=BLUE if good else GRAY, lw=2, solid_capstyle="round", zorder=2)
    b.plot(m, y, "o", ms=9, color=BLUE if good else GRAY, mec="white", mew=1.5, zorder=3)
    b.text(47.95, y, name, va="center", fontsize=10.5, fontweight="bold" if good else "normal")
    b.text(m, y - 0.34, f"{m:.1f}", ha="center", va="center", fontsize=9, color=SOFT, bbox=dict(fc="white", ec="none", pad=0.8), zorder=2)
b.axvline(50, color=INK, lw=1.2, zorder=1)
b.text(50, -0.78, "a coin", ha="center", fontsize=9, color=SOFT, bbox=dict(fc="white", ec="none", pad=1))
b.set(xlim=(47.93, 51.4), ylim=(len(P) - 0.4, -1.05), yticks=[], xticks=[49.5, 50, 50.5, 51])
b.set_xticklabels(["49.5", "50", "50.5", "51"])
b.set_xlabel("how often the better of two stocks is named, out of 100, next 5 sessions", fontsize=9.5, x=0.66)
b.set_title("What comes late knows more than what comes early", loc="left", fontsize=12.5, fontweight="bold", pad=34)
bare(b)
fig.text(0.125, 0.0, "Left: jumpiest third of each list, bought every week, before costs. Right: main list, April 2017 to November 2026, about 700 companies a week. Lines are 95% ranges.\n"
         "Blue: luck does as well in less than 0.8% of cases. Early: slope, curve, closing gaps, speed of the price and where the 21/50 gap will stand in five bars.", fontsize=8.5, color=SOFT, va="top")
fig.savefig(sys.argv[2], dpi=150, bbox_inches="tight", facecolor="white")
