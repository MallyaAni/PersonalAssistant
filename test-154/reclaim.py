#!/usr/bin/env python3
"""How often does price come back to VWAP the same day after a stretch in the first two hours, when prices are purely random?

  python3 reclaim.py [--sample y2016.npz]
"""
import argparse

import numpy as np

import when_to_buy as w


def rate(s, stretch):
    vwap, _ = w.lines(s)
    away = (s["close"] / vwap - 1) / s["atr"][:, None, :]
    dip = w.first(away <= -stretch, 0, w.AT_1130 - 1)
    back = w.first(s["high"] >= vwap, np.where(dip >= 0, dip + 1, w.BARS), w.BARS - 1)
    day, name = np.where((dip >= 0) & w.usable(s))
    end = s["close"][day, -1, name] / s["close"][day, dip[day, name], name] - 1
    return len(day), np.mean(back[day, name] >= 0), np.mean(end > 0), 100 * end.mean()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--sample")
    a = a.parse_args()
    made_up = [w.walk(200, 71, seed) for seed in range(4)]
    real = None if a.sample is None else {k: v for k, v in w.load(a.sample).items() if k not in ("days", "names")}
    for stretch in (0.10, 0.20, 0.30, 0.40, 0.50):
        x = np.array([rate(s, stretch) for s in made_up])
        text = f"dip of {stretch:.2f} of a daily range: random prices back at VWAP {x[:, 1].mean():.0%}, close above the dip price {x[:, 2].mean():.0%}"
        if real is not None:
            n, back, up, move = rate(real, stretch)
            text += f" | real, {n} dips: back {back:.0%}, close above {up:.0%}, average {move:+.2f}%"
        print(text)


if __name__ == "__main__":
    main()
