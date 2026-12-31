#!/usr/bin/env python3
"""Test #173: the picture of the report. python3 chart.py results.json OUT.png"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, SOFT, GRID, BLUE, ORANGE, GRAY = "#191919", "#666666", "#e3e3e3", "#257de0", "#f47230", "#c9c9c9"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.edgecolor": GRID, "xtick.color": SOFT, "ytick.color": INK, "axes.labelcolor": SOFT})
r = json.load(open(sys.argv[1]))["unseen"]
rules = [k[:-8] for k in r if k.endswith("| jumpy")]
rules.sort(key=lambda k: r[f"{k} | jumpy"]["worst twentieth"][1] - r[f"{k} | jumpy"]["worst twentieth"][2], reverse=True)


def bare(a):
    for s in ("top", "right", "left", "bottom"):
        a.spines[s].set_visible(False)
    a.tick_params(length=0)


fig, (a, b) = plt.subplots(1, 2, figsize=(13, 6.2), facecolor="white", gridspec_kw={"width_ratios": (1.25, 1), "wspace": 0.06})
for y, k in enumerate(rules):
    v = r[f"{k} | jumpy"]
    m, e = v["after costs"], 1.96 * abs(v["after costs"] / v["t after costs"])
    a.plot([m - e, m + e], [y, y], color=GRAY if m + e > 0 else ORANGE, lw=2, solid_capstyle="round", zorder=2)
    a.plot(m, y, "o", ms=9, color=GRAY if m + e > 0 else ORANGE, mec="white", mew=1.5, zorder=3)
    a.text(-5.7, y, k[0].upper() + k[1:], va="center", fontsize=10.5)
    a.text(m, y - 0.38, f"{m:+.1f}".replace("-0.0", "0.0"), ha="center", va="center", fontsize=9, color=SOFT, bbox=dict(fc="white", ec="none", pad=0.8), zorder=2)
    held, rule, chance = v["worst twentieth"]
    own = chance - rule < -1.5
    b.plot([chance, rule], [y, y], color=BLUE if own else GRAY, lw=2.5, zorder=2)
    b.plot(chance, y, "o", ms=8, color="white", mec=SOFT, mew=1.5, zorder=3)
    b.plot(rule, y, "o", ms=9, color=BLUE if own else GRAY, mec="white", mew=1.5, zorder=4)
    b.text(max(rule, chance) + 0.7, y, f"{rule:.0f}%", va="center", fontsize=9.5, fontweight="bold" if own else "normal", color=INK if own else SOFT)
a.axvline(0, color=INK, lw=1.2, zorder=1)
a.text(0, -0.95, "adds nothing", ha="center", fontsize=9, color=SOFT, bbox=dict(fc="white", ec="none", pad=1.2))
a.set(xlim=(-5.75, 1.6), ylim=(len(rules) - 0.4, -1.3), yticks=[], xticks=[-2, -1, 0, 1])
a.set_xticklabels(["-2", "-1", "0", "+1"])
a.set_xlabel("points a year the rule adds, after costs", fontsize=9.5, x=0.78)
a.set_title("No exit earns anything", loc="left", fontsize=12.5, fontweight="bold", pad=14)
held = r[f"{rules[0]} | jumpy"]["worst twentieth"][0]
b.axvline(held, color=INK, lw=1.2, zorder=1)
b.text(held + 0.3, -0.95, f"held to the end: {held:.0f}%", ha="left", fontsize=9, color=SOFT)
b.set(xlim=(held - 0.5, -21), ylim=(len(rules) - 0.4, -1.3), yticks=[], xticks=[-40, -35, -30, -25])
b.set_xticklabels(["-40%", "-35%", "-30%", "-25%"])
b.set_xlabel("average result of the worst twentieth of all purchases", fontsize=9.5)
b.set_title("A fixed loss limit cuts the worst losses, a broken line does not", loc="left", fontsize=12.5, fontweight="bold", pad=14)
bare(a), bare(b)
fig.text(0.125, 0.015, "Jumpiest third of about 700 companies, bought every week from April 2017 to September 2026 and held 60 sessions. Left: dots are averages, lines 95% ranges.\n"
         "Right: filled dot is the rule, open circle is selling at random equally often. The part between them is the rule's own work, the rest could be had by owning less.", fontsize=8.5, color=SOFT, va="top")
fig.savefig(sys.argv[2], dpi=150, bbox_inches="tight", facecolor="white")
