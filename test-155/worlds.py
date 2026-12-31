#!/usr/bin/env python3
"""Turns price files into the worlds leaders.py reads. Scores nothing.

  python3 worlds.py design --archive DIR --sic cik_ticker.csv --out design.npz        2009 to March 2017, failed companies included
  python3 worlds.py old    --bars google.npz --sic cik_ticker.csv --out old.npz       1994 to 2017, companies that lived to 2017
  python3 worlds.py later  --points later-prices.npz --sic cik_ticker.csv --out later.npz [--more DIR]    July 2016 to December 2026

--more adds Yahoo daily files for companies on the March 2017 list that the ungraded set left out (pull_more.py).
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-145"))


def codes(names, sic_file):
    """Two-digit industry as a number. A company without one gets a number of its own, so it has no industry average."""
    t = pd.read_csv(sic_file, sep="|", dtype=str).dropna(subset=["Ticker", "SIC"]).drop_duplicates("Ticker").set_index("Ticker").SIC
    two = [str(t.get(n, "")).zfill(4)[:2] if n in t.index else f"?{n}" for n in names]
    seen = {c: i for i, c in enumerate(dict.fromkeys(two))}
    return np.array([seen[c] for c in two])


def save(out, R, L, names, days, sic_file):
    keep = L.any(axis=0)
    names = np.array(names)[keep]
    code = codes(names, sic_file)
    np.savez_compressed(out, R=R[:, keep].astype("float32"), L=L[:, keep], names=names, days=np.array([str(d)[:10] for d in days]), code=code)
    print(os.path.basename(out), len(days), "sessions", str(days[0])[:10], "to", str(days[-1])[:10], len(names), "names; on the list each session, median", int(np.median(L.sum(axis=1)[252:])))


def clean(R):
    """A move beyond 35% that the next session undoes is a bad print. Both moves become the net of the two."""
    R = R.copy()
    x = np.log1p(np.clip(np.nan_to_num(R), -0.95, 20))
    y = np.vstack([x[1:], np.zeros((1, x.shape[1]))])
    bad = (np.abs(x) > 0.35) & (np.abs(x + y) < 0.3 * np.abs(x))
    i, j = np.where(bad[:-1])
    R[i + 1, j] = np.expm1(x[i, j] + x[i + 1, j])
    R[i, j] = 0.0
    return R, int(len(i))


def liquid(dollars, history, price=None, floor=20e6, most=None):
    d = pd.DataFrame(dollars).rolling(20, min_periods=15).median().to_numpy()
    seen = pd.DataFrame(history.astype(float)).rolling(120, min_periods=120).sum().to_numpy()
    on = (d >= floor) & (seen >= 100) & history
    if price is not None:
        on &= price >= 5
    if most:
        order = np.argsort(np.argsort(-np.where(on, d, -1), axis=1), axis=1)
        on &= order < most
    return on


def design(archive, sic_file, out, graded_too=False):
    import build_archive as b
    reports = b.read_reports(archive)
    P = b.read_prices(archive, set(reports.symbol))
    C, V, R = (P[k].to_numpy(float) for k in ("C", "V", "R"))
    names = list(P["C"].columns)
    banned = {w for line in open(f"{HERE}/../test-145/graded_names.txt") if not line.startswith("#") for w in line.split()}
    L = liquid(C * V, np.isfinite(R), C)
    if not graded_too:
        L &= ~np.isin(names, list(banned))[None, :]
    R, bad = clean(R)
    print(bad, "bad prints repaired")
    save(out, R, L, names, P["C"].index, sic_file)


def old(bars, sic_file, out):
    z = np.load(bars)
    c, v, days = z["c"].astype(float), z["v"].astype(float), z["days"].astype(str)
    R = np.full_like(c, np.nan)
    R[1:] = c[1:] / c[:-1] - 1
    L = liquid(c * v, np.isfinite(R), None, floor=5e6, most=900)             # no price floor: old prices are adjusted for later splits
    R, bad = clean(R)
    print(bad, "bad prints repaired")
    save(out, R, L, list(z["names"].astype(str)), days, sic_file)


def later(points, sic_file, out, more=None):
    z = np.load(points)
    R = z["points"].astype(float)
    R = np.where(R == -32768, np.nan, R / 1e4)
    days, names = z["dates"].astype(str), list(z["names"].astype(str))
    L = np.zeros(R.shape, bool)
    for k, i in enumerate(z["entry"]):                                       # the list as Test #153 rebuilt it every 20 sessions
        L[i:(z["entry"][k + 1] if k + 1 < len(z["entry"]) else len(L))] = z["listed"][k]
    if more:
        extra = {}
        for f in sorted(os.listdir(more)):
            x = _yahoo(os.path.join(more, f), days)
            if x is not None:
                extra[f.split(".")[0]] = x
        add = [n for n in extra if n not in names]
        R = np.hstack([R, np.column_stack([extra[n][0] for n in add])])
        L = np.hstack([L, np.column_stack([extra[n][1] for n in add])])
        names += add
        print(len(add), "companies added")
    R, bad = clean(R)
    print(bad, "bad prints repaired")
    save(out, R, L & np.isfinite(R), names, days, sic_file)


def _yahoo(path, days):
    import gzip
    import json
    try:
        r = json.loads(gzip.open(path).read())["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        f = pd.DataFrame({"close": q["close"], "volume": q["volume"], "adj": r["indicators"]["adjclose"][0]["adjclose"]}, dtype=float)
    except (KeyError, IndexError, TypeError, ValueError, OSError):
        return None
    f.index = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d")
    f = f[~f.index.duplicated()].reindex(days)
    R = f.adj.pct_change(fill_method=None).to_numpy()
    return R, liquid((f.close * f.volume).to_numpy()[:, None], np.isfinite(R)[:, None])[:, 0]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("what", choices=["design", "old", "later"])
    for k in ("--archive", "--bars", "--points", "--more"):
        a.add_argument(k)
    a.add_argument("--sic", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--graded-too", action="store_true")
    x = a.parse_args()
    if x.what == "design":
        design(x.archive, x.sic, x.out, x.graded_too)
    elif x.what == "old":
        old(x.bars, x.sic, x.out)
    else:
        later(x.points, x.sic, x.out, x.more)


if __name__ == "__main__":
    main()
