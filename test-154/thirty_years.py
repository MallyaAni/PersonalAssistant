#!/usr/bin/env python3
"""One table from the public 30-year price files, for the names that were ever liquid. Prints data quality only.

  git clone --depth 1 https://github.com/fulifeng/Temporal_Relational_Stock_Ranking        commit cfbb01b
  python3 thirty_years.py --csv Temporal_Relational_Stock_Ranking/data/google_finance --out google.npz

Prices are adjusted for splits up to December 2017, not for dividends. Only companies that still traded then are in it.
"""
import argparse
import glob
import os

import numpy as np
import pandas as pd

START, FLOOR = "1994-01-01", 20e6


def read(path):
    try:
        x = pd.read_csv(path, dtype={1: "float32", 2: "float32", 3: "float32", 4: "float32", 5: "float64"})
    except (ValueError, OSError):
        return None
    if len(x) < 200 or x.shape[1] != 6:
        return None
    x.columns = ["date", "o", "h", "l", "c", "v"]
    x["date"] = x.date.str[:10]
    x = x[(x.date >= START) & (x.c > 0)].drop_duplicates("date")
    if len(x) < 200 or not (x.c * x.v).rolling(20, min_periods=15).median().max() >= FLOOR:
        return None
    return x.set_index("date").astype("float32")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--csv", required=True)
    a.add_argument("--out", required=True)
    a = a.parse_args()
    keep = {}
    for path in sorted(glob.glob(f"{a.csv}/*.csv")):
        exchange, name = os.path.basename(path)[:-8].split("_", 1)           # NASDAQ_AAPL_30Y.csv
        x = read(path)
        if x is not None and (name not in keep or len(x) > len(keep[name][1])):
            keep[name] = (exchange, x)
    names = sorted(keep)
    count = pd.concat([pd.Series(1, keep[n][1].index) for n in names]).groupby(level=0).sum()
    usual = count.rolling(21, center=True, min_periods=1).median()
    days = list(count.index[count >= 0.5 * usual])                           # drops holidays that carry a few stray prices
    table = {k: np.column_stack([keep[n][1][k].reindex(days).to_numpy() for n in names]) for k in "ohlcv"}
    np.savez_compressed(a.out, days=np.array(days), names=np.array(names), ex=np.array([keep[n][0] for n in names]), **table)
    print(len(names), "names,", len(days), "sessions", days[0], "to", days[-1], ";", len(count) - len(days), "holidays dropped")


if __name__ == "__main__":
    main()
