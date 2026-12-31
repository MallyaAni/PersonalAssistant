#!/usr/bin/env python3
"""Daily open, high, low, close and volume, July 2016 to December 2026, from the raw Yahoo files Test #153 pulled. Scores nothing.

  python3 later_bars.py --raw DIR --out later-bars.npz [--also DIR] [--small later-bars-small.npz]

--raw is the folder test-153/pull_prices.py filled. If it is gone, run that script again (test-153/names.txt).
--also adds the look-alikes (test-154/lookalikes.txt), pulled the same way. They are marked and scored apart.
--small also writes a file light enough for the repo (moves in steps of 0.01%), so the results can be recomputed from it.
"""
import argparse
import glob
import gzip
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = ("o", "h", "l", "c", "v", "total")


def read(path):
    """One company: prices on Yahoo's split-adjusted scale, and the total daily return. None when the file has no prices."""
    try:
        raw = gzip.open(path).read() if path.endswith(".gz") else open(path, "rb").read()
        r = json.loads(raw)["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        f = pd.DataFrame({k: q[n] for k, n in zip("ohlcv", ("open", "high", "low", "close", "volume"))}, dtype=float)
        adj = pd.Series(r["indicators"]["adjclose"][0]["adjclose"], dtype=float)
        f.index = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d")
    except (KeyError, IndexError, TypeError, ValueError, OSError):
        return None
    f["total"] = adj.pct_change(fill_method=None).to_numpy()
    f = f[~f.index.duplicated(keep="last") & (f.c > 0).to_numpy()]
    return f if len(f) >= 260 else None


def table(folder, keep=None):
    out, bad = {}, []
    for path in sorted(glob.glob(f"{folder}/*.json*")):
        name = os.path.basename(path).split(".json")[0].removesuffix(".1d")
        if keep is not None and name not in keep:
            continue
        f = read(path)
        if f is None:
            bad.append(name)
        else:
            out[name] = f
    return out, bad


def small(path, days, names, lookalike, a):
    """Night move, day move, daily span and total return as whole hundredths of a percent, and which sessions met the $20 million rule."""
    prior = np.vstack([np.full((1, len(names)), np.nan), a["c"][:-1]])
    with np.errstate(all="ignore"):
        x = {"night": a["o"] / prior - 1, "day": a["c"] / a["o"] - 1, "span": (np.maximum(a["h"], prior) - np.minimum(a["l"], prior)) / prior, "total": a["total"]}
        dollars = pd.DataFrame(a["c"] * a["v"]).rolling(20, min_periods=15).median().shift(1).to_numpy()
    x = {k: np.where(np.isfinite(v) & (np.abs(v) < 3), np.round(np.nan_to_num(v) * 1e4), -32768).astype("int16") for k, v in x.items()}
    np.savez_compressed(path, days=np.array(days), names=np.array(names), lookalike=lookalike, liquid=dollars >= 20e6, **x)
    print("light copy:", round(os.path.getsize(path) / 1e6, 1), "MB")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--raw", required=True)
    a.add_argument("--also")
    a.add_argument("--out", required=True)
    a.add_argument("--small")
    x = a.parse_args()
    known = set(np.load(f"{HERE}/../test-153/later-prices.npz")["names"].astype(str))      # the companies #153 matched to the archive
    main_set, bad = table(x.raw, known)
    extra, bad2 = table(x.also) if x.also else ({}, [])
    extra = {n: f for n, f in extra.items() if n not in main_set}
    both = {**main_set, **extra}
    names = sorted(both)
    count = pd.concat([pd.Series(1, f.index) for f in main_set.values()]).groupby(level=0).sum()
    days = sorted(count.index[count >= 0.5 * len(main_set)])
    arrays = {k: np.column_stack([both[n][k].reindex(days).to_numpy(float) for n in names]).astype("float32") for k in FIELDS}
    marked = np.array([n in extra for n in names])
    np.savez_compressed(x.out, days=np.array(days), names=np.array(names), lookalike=marked, **arrays)
    if x.small:
        small(x.small, days, names, marked, {k: v.astype(float) for k, v in arrays.items()})
    print(len(days), "sessions", days[0], "to", days[-1], ";", len(main_set), "ungraded companies,", len(extra), "look-alikes; unreadable:", len(bad) + len(bad2))


if __name__ == "__main__":
    main()
