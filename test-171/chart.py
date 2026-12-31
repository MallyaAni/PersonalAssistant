#!/usr/bin/env python3
"""Test #171: the picture of the report. python3 chart.py after.json OUT.png"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, SOFT, GRID, BLUE, ORANGE, GRAY = "#191919", "#666666", "#e3e3e3", "#257de0", "#f47230", "#c9c9c9"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.edgecolor": GRID, "xtick.color": SOFT, "ytick.color": INK, "axes.labelcolor": SOFT})
r = json.load(open(sys.argv[1]))


def bare(a):
    for s in ("top", "right", "left", "bottom"):
        a.spines[s].set_visible(False)
    a.tick_params(length=0)


fig, (a, b) = plt.subplots(1, 2, figsize=(13, 4.9), facecolor="white", gridspec_kw={"width_ratios": (1, 1.05), "wspace": 0.14})
new, old = r["unseen years, rough, all"], r["old years, exact, all"]
names = {"fewer shares": "Fewer shares than a year ago", "up to 3% more": "Up to 3% more", "3% to 10% more": "3% to 10% more", "10% to 25% more": "10% to 25% more", "over 25% more": "Over 25% more"}
for y, (n, o) in enumerate(zip(new, old)):
    v, w = n["points a year"], o["points a year"]
    a.barh(y - 0.17, v, height=0.3, color=BLUE if v > 0 else ORANGE, zorder=3)
    a.barh(y + 0.17, w, height=0.3, color=GRAY, zorder=2)
    for val, yy, bold in ((v, y - 0.17, "bold"), (w, y + 0.17, "normal")):
        a.text(val + (0.18 if val > 0 else -0.18), yy, f"{val:+.1f}".replace("-0.0", "0.0"), va="center", ha="left" if val > 0 else "right", fontsize=9.5, fontweight=bold, color=INK if bold == "bold" else SOFT)
    a.text(-18.6, y, names[n["group"]], va="center", fontsize=10.5)
    a.text(-18.6, y + 0.31, f"{n['companies']:.0f} companies a week", va="center", fontsize=8.5, color=SOFT)
a.axvline(0, color=INK, lw=1.2, zorder=4)
a.set(xlim=(-18.8, 4.2), ylim=(4.62, -0.62), yticks=[], xticks=[])
a.set_title("Who prints many new shares falls behind", loc="left", fontsize=12.5, fontweight="bold", pad=40, x=0.0)
a.text(0.0, 1.035, "points a year against the average stock, held 60 sessions, before costs\ncolor: 2017 to 2026, not seen before. gray: 2011 to 2017, studied", fontsize=8.8, color=SOFT, transform=a.transAxes, va="bottom", linespacing=1.4)
bare(a)
Y = [(k, v[0], v[1], True) for k, v in r["years, old years"].items()] + [(k, v[0], v[1], False) for k, v in r["years, unseen years"].items()]
Y = [q for q in Y if q[2] > 10]                                              # the first 8 weeks of 2017 belong to the old years and are left out of the picture
for x, (k, v, weeks, seen) in enumerate(Y):
    b.bar(x, v, width=0.66, color=GRAY if seen else (BLUE if v > 0 else ORANGE), zorder=3)
    b.text(x, v + (0.45 if v > 0 else -0.45), f"{v:+.0f}", ha="center", zorder=5, va="bottom" if v > 0 else "top", fontsize=9.5, fontweight="normal" if seen else "bold", color=SOFT if seen else INK)
    b.text(x, -11.4, k[2:], ha="center", fontsize=9.5, color=SOFT)
b.axhline(0, color=INK, lw=1.2, zorder=4)
cut = sum(q[3] for q in Y) - 0.5
b.axvline(cut, color=INK, lw=1, ls=(0, (2, 2)), ymin=0.1, ymax=0.97)
b.text(cut + 0.15, 17.2, "not seen before", fontsize=9.5, color=INK, va="top")
b.text(cut - 0.15, 17.2, "studied", fontsize=9.5, color=SOFT, ha="right", va="top")
b.set(xlim=(-0.6, len(Y) - 0.4), ylim=(-12, 18), xticks=[], yticks=[])
b.set_title("Best fifth less worst fifth of the per-share score, year by year", loc="left", fontsize=12.5, fontweight="bold", pad=40)
b.text(0.0, 1.035, "percent, before costs, all ten unseen years above zero\nthe score: growth per share, few new shares, free cash flow, cash left, light spending", fontsize=8.8, color=SOFT, transform=b.transAxes, va="bottom", linespacing=1.4)
bare(b)
fig.text(0.125, 0.045, "About 700 companies a week that were on the list in March 2017, by rule. The program had fixed the score before the years on the right were read. The share counts of 2017 to 2026 are read from stored\n"
         "ranks, so they are rough. Companies that have disappeared since are missing there. On the old years that made the gap look smaller, not larger.", fontsize=8.5, color=SOFT, va="top")
fig.savefig(sys.argv[2], dpi=150, bbox_inches="tight", facecolor="white")
