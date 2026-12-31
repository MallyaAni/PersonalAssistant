#!/usr/bin/env python3
"""Second opinion on amendment 1, stock by stock from the csv files. Shares no code with own_gap.py.

  python3 recheck.py --csv Temporal_Relational_Stock_Ranking/data/google_finance --bars google.npz
"""
import argparse
import glob
import os

import numpy as np
import pandas as pd


def one(path, sessions):
    x = pd.read_csv(path)
    x.columns = ["d", "o", "h", "l", "c", "v"]
    x["d"] = x.d.str[:10]
    x = x[(x.d >= "1999-06-01") & (x.c > 0) & x.d.isin(sessions)].drop_duplicates("d").sort_values("d").reset_index(drop=True)
    if len(x) < 130:
        return None
    prior = x.c.shift()
    span = (pd.concat([x.h, prior], axis=1).max(axis=1) - pd.concat([x.l, prior], axis=1).min(axis=1)) / prior
    atr = span.where(span < 1).rolling(14, min_periods=10).mean().shift()
    dollars = (x.c * x.v).rolling(20, min_periods=15).median().shift()
    jump = x.o / prior - 1
    good = (x.o > 0) & (x.l <= x.o * 1.0001) & (x.o <= x.h * 1.0001) & (x.l <= x.c * 1.0001) & (x.c <= x.h * 1.0001) & (x.h < 2 * x.l)
    good &= (prior >= 5) & (dollars >= 20e6) & (x.index >= 120) & (atr > 0.002) & (jump.abs() < 0.4)
    good &= ((x.d >= "2000-01-01") & (x.d <= "2008-12-31")) | ((x.d >= "2017-04-03") & (x.d <= "2017-12-08"))
    return pd.DataFrame({"d": x.d, "gap": jump / atr, "saved": 1 - x.c / x.o, "atr": atr})[good]


def show(name, a):
    print(f"{name:46s} {a.mean():+.4f}  t {a.mean() / (a.std() / np.sqrt(len(a))):+.1f}")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--csv", required=True)
    a.add_argument("--bars", required=True)
    a = a.parse_args()
    z = np.load(a.bars)
    keep, sessions = set(z["names"].astype(str)), set(z["days"].astype(str))
    parts = [one(p, sessions) for p in sorted(glob.glob(f"{a.csv}/*.csv")) if os.path.basename(p)[:-8].split("_", 1)[1] in keep]
    x = pd.concat([p for p in parts if p is not None], ignore_index=True)
    x = x[x.groupby("d").gap.transform("size") >= 100]
    x["own"] = x.gap - x.groupby("d").gap.transform("median")
    x["units"] = x.saved / x.atr
    print(len(x), "stock-days,", x.d.nunique(), "sessions, waiting on", f"{(x.own >= 0.25).mean():.1%}")

    def daily(pick, col):
        g = x[pick].groupby("d")[col]
        return g.mean()[g.size() >= 3]
    up, down = x.own >= 0.25, x.own <= -0.25
    show("after a gap up, saved, daily ranges", daily(up, "units"))
    show("after a gap up, saved, %", 100 * daily(up, "saved"))
    show("beyond the day's average stock", (daily(up, "units") - x.groupby("d").units.mean()).dropna())
    show("after a gap down, saved, daily ranges", daily(down, "units"))
    show("after a gap down, saved, %", 100 * daily(down, "saved"))
    wild = x.atr >= x.groupby("d").atr.transform(lambda s: s.quantile(2 / 3))
    show("gap up, jumpiest third, %", 100 * daily(up & wild, "saved"))
    year = 100 * daily(up, "saved")
    print("gap up by year, %:", year.groupby(year.index.str[:4]).mean().round(2).to_dict())


if __name__ == "__main__":
    main()
