#!/usr/bin/env python3
"""Test #166: the picture of the report. python3 chart.py results.json flips.png"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

r = json.load(open(sys.argv[1]))
INK, SOFT, GRID, BLUE, ORANGE = "#191919", "#666666", "#e3e3e3", "#257de0", "#f47230"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.edgecolor": GRID, "xtick.color": SOFT, "ytick.color": SOFT})
fig, a = plt.subplots(figsize=(9.6, 4.9), facecolor="white")
H = (1, 3, 5, 10, 20)
for key, name, color, off in (("daily", "2011 to 2017: 1,452 up, 1,278 down", BLUE, -0.09), ("weeks", "2017 to 2025: 1,976 up, 1,925 down", ORANGE, 0.09)):
    v = [r[key][f"flip|{h}"]["up_less_down"] for h in H]
    x = [k + off for k in range(len(H))]
    a.errorbar(x, [q[0] for q in v], yerr=[1.96 * abs(q[0] / q[1]) for q in v], fmt="o", ms=8, lw=2, color=color, mec="white", mew=1.5, label=name, zorder=3)
a.axhline(0, color=INK, lw=1.2, zorder=2)
a.set(xticks=range(len(H)), xlim=(-0.5, 4.5), ylim=(-0.95, 1.05), yticks=[-0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75, 1.0])
a.set_xticklabels([f"{h} session{'s' if h > 1 else ''}" for h in H])
a.set_yticklabels(["-0.75", "-0.50", "-0.25", "0", "+0.25", "+0.50", "+0.75", "+1.00"])
a.set_ylabel("up-flips less down-flips, points", color=SOFT, fontsize=9.5)
a.set_title("After the value vote flips, nothing follows. Zero is inside every range", loc="left", fontsize=12, fontweight="bold", pad=34)
a.legend(loc="lower left", bbox_to_anchor=(-0.01, 1.0), ncol=2, frameon=False, fontsize=9.5, handletextpad=0.3, columnspacing=1.6)
a.tick_params(length=0)
for s in ("top", "right", "left", "bottom"):
    a.spines[s].set_visible(False)
fig.text(0.125, 0.0, "Never-graded companies, each flip against ten companies that had moved the same way. Lines: 95% range. Bought one session after the flip.", fontsize=8.5, color=SOFT)
fig.savefig(sys.argv[2], dpi=160, bbox_inches="tight", facecolor="white")
