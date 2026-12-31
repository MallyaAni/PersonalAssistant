#!/usr/bin/env python3
"""Test #176, piece 3: value as a scale, tested alone. Judged by the program of piece 1.

  python3 value.py run --bars bars-fair.npz --rows rows-fair --fresh-bars bars-fresh.npz --fresh-rows rows-fresh --out DIR          three sets, once

Scores and bars: ../test-176-registration.md
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-174"))
import fresh as fr  # noqa: E402

p, s, f, fg, place = fr.p, fr.s, fr.f, fr.fg, fr.place
SCORES, YIELDS = ("live value", "broad value"), ("earn_y", "sales_y", "oper_y", "cash_y", "book_y")


def scored(E):
    p.answers(E)
    for d in E["dates"]:
        z = np.column_stack([d["X"][:, fg.INPUTS.index(k)] for k in YIELDS])
        d[SCORES[0]] = d["value"]
        d[SCORES[1]] = place(np.where(np.isfinite(z).sum(1) >= 3, np.nanmean(np.where(np.isfinite(z), z, np.nan), 1), np.nan))
    return E


def judged(E, title, cost):
    p.LEVEL, p.TREND, p.SPEED, p.DROPPED, p.MAIN, p.PIECE = (), (), (), (), SCORES, "PIECE 3"
    s.result.__defaults__ = (cost,)
    v = p.verdict(E, title, None)
    print()
    return v


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=("run",))
    for k in ("--bars", "--rows", "--fresh-bars", "--fresh-rows", "--out"):
        a.add_argument(k, required=True)
    a = a.parse_args()
    old = judged(scored(f.era("old", a.bars, a.rows)), "main list, old years", 0.10)
    keep, fr.pm.world = fr.pm.world, fr.fresh_world
    E = f.era("old", a.fresh_bars, a.fresh_rows)
    fr.pm.world = keep
    thin = [k for k, d in enumerate(E["dates"]) if len(d["list"]) < 300]
    E["dates"] = E["dates"][thin[-1] + 1:]
    small = judged(scored(E), "smaller companies, 2012 to 2017", fr.COST)
    new = judged(scored(f.era("later", a.bars)), "main list, 2017 to 2026", 0.10)
    passed = []
    for n, b in new["bars"].items():
        b["same sign on old years and smaller companies"] = old["order"][n]["value"] > 0 and small["order"][n]["value"] > 0
        passed += [n] if all(b.values()) else []
        print(f"{n}: " + ("all bars met" if all(b.values()) else "missed " + "; ".join(k for k, v in b.items() if not v)))
    print("\nPIECE 3:", "PASSES ALONE with " + ", ".join(passed) if passed else "DOES NOT PASS")
    os.makedirs(a.out, exist_ok=True)
    json.dump({"main": new, "old": old, "smaller": small, "passed": passed}, open(os.path.join(a.out, "results.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
