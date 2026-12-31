#!/usr/bin/env python3
"""Test #165, step 2: the picture of the report. python3 chart.py DIR (the folder with chance.json, chance-strong.json and old.json)"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

D = sys.argv[1]
c, strong, o = (json.load(open(f"{D}/{n}.json")) for n in ("chance", "chance-strong", "old"))
INK, SOFT, GRID, BLUE, ORANGE, AQUA = "#191919", "#666666", "#e3e3e3", "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.edgecolor": GRID, "xtick.color": SOFT, "ytick.color": SOFT})
fig, (a, b) = plt.subplots(1, 2, figsize=(12.4, 5.0), gridspec_kw={"width_ratios": [1.25, 1], "wspace": 0.10}, facecolor="white")

points = {**c["strengths"], **{k: v for k, v in strong["strengths"].items() if float(k) <= 5}}
x = sorted(points, key=float)
for key, name, color, nudge in (("money_D", "learned weights", ORANGE, 0.008), ("money_C", "sentiment proposes", AQUA, 0.004), ("money_B", "equal say", BLUE, 0)):
    y = [points[k][key] for k in x]
    a.plot([float(k) for k in x], y, color=color, lw=2, marker="o", ms=6, mec="white", mew=1.5, zorder=3)
    a.annotate(name, (5, y[-1] + nudge), xytext=(9, 0), textcoords="offset points", va="center", color=INK, fontsize=9.5)
a.plot([-0.15, 5.0], [0.30, 0.30], color=INK, lw=1.2, zorder=2)
a.text(0.02, 0.312, "the bar: +0.30", fontsize=9.5, color=INK)
a.axhline(0, color=GRID, lw=1, zorder=1)
real = o["2 stand-in"]["order"][0] / c["theirs"]
a.plot([real, real], [-0.10, 0.20], color=SOFT, lw=1.2, ls=(0, (2, 2)), zorder=1)
a.text(real + 0.07, 0.165, f"our free stand-in\nstands here: {real:.1f}", fontsize=9.5, color=INK, ha="left", va="center")
a.set(xlim=(-0.15, 6.35), ylim=(-0.10, 0.52), xticks=[0, 1, 2, 3, 4, 5], yticks=[0, 0.1, 0.2, 0.3, 0.4, 0.5])
a.set_yticklabels(["0", "+0.10", "+0.20", "+0.30", "+0.40", "+0.50"])
a.set_xlabel("strength of made-up sentiment, in multiples of our other two parts", color=SOFT, fontsize=9.5, x=0.44)
a.set_ylabel("points per 20 sessions after costs", color=SOFT, fontsize=9.5)
a.set_title("Sentiment would have to be four to five times as good\nas our other parts to reach the bar", loc="left", fontsize=12, fontweight="bold", pad=12)
a.tick_params(length=0)
for s in ("top", "right", "left"):
    a.spines[s].set_visible(False)

rows = (("every company,\nresults days found by volume", o["1 found by volume"]), ("large companies,\nresults days from the SEC", o["1 dated by the SEC"]))
shade = {"without": "#e6e6e6", "before": "#cfcfcf", "on": "#a9a9a9", "after": BLUE}
for y, (name, v) in zip((1, 0), rows):
    left = 0
    for k in ("without", "before", "on", "after"):
        s = 100 * v["winners"]["share_of_gain"][k]
        b.barh(y, s, left=left, height=0.34, color=shade[k], edgecolor="white", lw=2)
        b.text(left + s / 2, y, f"{s:.0f}%", ha="center", va="center", fontsize=10, color="white" if k == "after" else INK, fontweight="bold" if k == "after" else "normal")
        if y == 1:
            b.text(left + s / 2, y + 0.24, {"without": "months without\n(strong) results", "before": "before", "on": "the day\nitself", "after": "after it"}[k], ha="center", va="bottom", fontsize=9, color=INK if k == "after" else SOFT)
        left += s
    b.text(0, y - 0.22, name.replace("\n", " "), ha="left", va="top", fontsize=9.5, color=INK)
b.set(xlim=(0, 101), ylim=(-0.62, 1.52))
b.axis("off")
b.set_title("Little of a big winner's gain comes after its results.\nWhere the best 5% of stocks made their month's gain", loc="left", fontsize=12, fontweight="bold", pad=12)
fig.text(0.125, -0.02, "Left: April 2017 to November 2026, the two real parts of #160 plus made-up sentiment, average of 60 to 300 tries. Right: January 2010 to February 2017, jumpiest third of the list.", fontsize=8.5, color=SOFT)
fig.savefig(f"{D}/free-check.png", dpi=160, bbox_inches="tight", facecolor="white")
