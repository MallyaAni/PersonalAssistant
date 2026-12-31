#!/usr/bin/env python3
"""Builds the samples for when_to_buy.py. Reads prices only, scores nothing.

  python3 samples.py y2016 --minutes nasdaq100_padding.csv --archive DIR --out DIR     minute prices, 26 Jul to 21 Dec 2016
  python3 samples.py yahoo --raw DIR --out DIR [--only names.txt]                      five-minute bars from pull_bars.py

The 2016 file has prices but no volume, so its VWAP weights each five minutes by CURVE, the usual share of a day's
volume traded then (30 stock-days of real one-minute volume,
QuantConnect sample files; price is on the same side of either line in 97% of bars). Yahoo bars carry real volume.
"""
import argparse
import datetime
import glob
import gzip
import json
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BARS = 78
CURVE = (3.66, 2.17, 2.32, 1.91, 1.82, 1.78, 1.69, 1.62, 1.56, 1.48, 1.38, 1.27, 1.23, 1.23, 1.21, 1.20, 1.21, 1.20, 1.13, 1.08,
         1.02, 0.97, 0.95, 0.98, 0.96, 0.99, 1.01, 0.97, 0.91, 0.92, 0.91, 0.88, 0.90, 0.89, 0.86, 0.82, 0.81, 0.76, 0.77, 0.78,
         0.80, 0.82, 0.86, 0.85, 0.84, 0.82, 0.82, 0.81, 0.79, 0.77, 0.77, 0.76, 0.78, 0.79, 0.84, 0.84, 0.90, 0.91, 0.93, 0.90,
         0.88, 0.84, 0.89, 0.90, 0.96, 1.04, 1.09, 1.05, 1.10, 1.13, 1.17, 1.26, 1.43, 1.67, 1.85, 2.42, 2.75, 10.74)
SHORT = {"2016-11-25", "2016-12-22"}                                         # the file stops early on these


def context(high, low, close, change, days):
    """Known before each day's open: typical range, prior close and low, 21-day average, trend. Frames by date and name.
    change is the day's total return, so splits and dividends do not look like moves."""
    prior = close.shift(1)
    split = ((close / prior) / (1 + change) - 1).abs() > 0.2                  # price moved, the holder's wealth did not
    top, bottom = np.maximum(high, prior), np.minimum(low, prior)
    span = ((top - bottom) / prior).where(~split)
    atr = span.rolling(14, min_periods=10).mean().shift(1)
    wealth = (1 + change.fillna(0)).cumprod()
    line = wealth.ewm(span=21, adjust=False, min_periods=21).mean()
    here = prior / wealth.shift(1)                                           # puts the average on yesterday's price scale
    ema = line.shift(1) * here
    up = (wealth.shift(1) > line.shift(1)) & (line.shift(1) > line.shift(2))
    pick = lambda f: f.reindex(days).to_numpy(float)                          # noqa: E731
    return dict(atr=pick(atr), prior_close=pick(prior), prior_low=pick(low.shift(1)), ema21=pick(ema),
                trend_up=up.reindex(days).fillna(False).to_numpy(bool))


def y2016(minutes, archive, out):
    sys.path.insert(0, os.path.join(HERE, "..", "test-145"))
    sys.path.insert(0, os.path.join(HERE, "..", "test-152"))
    import build_archive as b
    import entries
    x = pd.read_csv(minutes)
    reports = b.read_reports(archive)
    P = b.read_prices(archive, set(reports.symbol))
    names = [n for n in x.columns if n in P["C"].columns]
    x = x[names].to_numpy(float)
    o, h, lo = (pd.DataFrame(f, index=P["C"].index, columns=P["C"].columns)[names] for f in entries.read_ohl(archive, P["C"]))
    c, change = P["C"][names], P["R"][names]
    span = [d for d in c.index if "2016-07-20" <= str(d)[:10] <= "2016-12-31"]
    last = c.loc[span].to_numpy(float)
    days, blocks, pos = [], [], 0
    while pos < len(x):                                                      # which calendar day each block is, by its last prices
        best = None
        for n in (390, 210, 180):
            if pos + n <= len(x):
                e = np.nanmedian(np.abs(x[pos + n - 1] / last - 1), axis=1)
                k = int(np.nanargmin(e))
                if best is None or e[k] < best[0]:
                    best = (e[k], n, k)
        _, n, k = best
        if n == 390 and str(span[k])[:10] not in SHORT:
            days.append(span[k])
            blocks.append(x[pos:pos + 390].reshape(BARS, 5, len(names)))
        pos += n
    assert days == sorted(set(days))
    a = np.stack(blocks)                                                     # days x bars x minutes x names
    s = dict(open=a[:, :, 0].copy(), high=a.max(axis=2), low=a.min(axis=2), close=a[:, :, -1],
             volume=np.broadcast_to(np.array(CURVE)[None, :, None], (len(days), BARS, len(names))).copy())
    official = o.reindex(days).to_numpy(float)                               # the opening auction, where the archive has it
    near = np.isfinite(official) & (np.abs(official / s["open"][:, 0] - 1) < 0.03)
    s["open"][:, 0] = np.where(near, official, s["open"][:, 0])
    s["high"][:, 0], s["low"][:, 0] = np.maximum(s["high"][:, 0], s["open"][:, 0]), np.minimum(s["low"][:, 0], s["open"][:, 0])
    s.update(context(h, lo, c, change, pd.DatetimeIndex(days)))
    save(out, "y2016", s, [str(d)[:10] for d in days], names)
    print("official open used on", f"{near.mean():.1%}", "of stock-days")


def read(path):
    raw = json.loads(gzip.open(path).read() if path.endswith(".gz") else open(path, "rb").read())
    r = raw["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    f = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close", "volume")}, dtype=float)
    f["at"] = r["timestamp"]
    adj = r["indicators"].get("adjclose")
    f["adj"] = adj[0]["adjclose"] if adj else np.nan
    return f


def yahoo(raw, out, only=None):
    et = ZoneInfo("America/New_York")
    keep = None if only is None else {w for line in open(only) if not line.startswith("#") for w in line.split()}
    bars, daily, dropped = {}, {}, []
    for path in sorted(glob.glob(f"{raw}/*.5m.json*")):
        name = os.path.basename(path).split(".5m.json")[0]
        if keep is not None and name not in keep:
            continue
        try:
            f, d = read(path), read(glob.glob(f"{raw}/{glob.escape(name)}.1d.json*")[0])
        except (KeyError, IndexError, TypeError, ValueError, OSError):
            dropped.append(name)
            continue
        t = pd.to_datetime(f["at"], unit="s", utc=True).dt.tz_convert(et)
        f["day"], f["bar"] = t.dt.strftime("%Y-%m-%d"), ((t.dt.hour * 60 + t.dt.minute - 570) // 5)
        f = f[(f.bar >= 0) & (f.bar < BARS)].dropna(subset=["open", "high", "low", "close"]).drop_duplicates(["day", "bar"])
        t = pd.to_datetime(d["at"], unit="s", utc=True).dt.tz_convert(et)
        d.index = t.dt.strftime("%Y-%m-%d")
        d = d[~d.index.duplicated()].dropna(subset=["close"])
        bars[name], daily[name] = f, d
    names = sorted(bars)
    count = pd.Series(np.concatenate([bars[n].groupby("day").size().index for n in names])).value_counts()
    full = {n: bars[n].groupby("day").size() for n in names}
    today = datetime.datetime.now(et)
    days = sorted(d for d in count.index if count[d] >= len(names) / 2
                  and np.median([full[n].get(d, 0) for n in names]) >= 76
                  and (d < today.strftime("%Y-%m-%d") or today.hour >= 17))   # whole sessions only
    s = {k: np.full((len(days), BARS, len(names)), np.nan) for k in ("open", "high", "low", "close", "volume")}
    at = {d: i for i, d in enumerate(days)}
    for j, n in enumerate(names):
        f = bars[n][bars[n].day.isin(at)]
        i, k = f.day.map(at).to_numpy(), f.bar.to_numpy()
        for c in s:
            s[c][i, k, j] = f[c].to_numpy(float)
        for i in range(len(days)):                                           # a bar with no trade stays at the last price
            c = s["close"][i, :, j]
            if np.isfinite(c).sum() < 70:
                for key in s:
                    s[key][i, :, j] = np.nan
                continue
            gaps = ~np.isfinite(c)
            if gaps.any():
                fill = pd.Series(c).ffill().bfill().to_numpy()
                for key in ("open", "high", "low", "close"):
                    s[key][i, gaps, j] = fill[gaps]
                s["volume"][i, gaps, j] = 0
    index = sorted(set().union(*(daily[n].index for n in names)))
    frame = lambda col: pd.DataFrame({n: daily[n][col] for n in names}).reindex(index)     # noqa: E731
    high, low, close, adj, volume = (frame(c) for c in ("high", "low", "close", "adj", "volume"))
    s.update(context(high, low, close, adj.pct_change(fill_method=None), days))
    dollars = (close * volume).rolling(20, min_periods=15).median().shift(1).reindex(days).to_numpy(float)
    s["atr"] = np.where((s["prior_close"] >= 5) & (dollars >= 20e6), s["atr"], np.nan)      # same list rule as Test #145
    save(out, "yahoo" if only is None else "yahoo-" + os.path.splitext(os.path.basename(only))[0], s, days, names)
    print("unreadable:", len(dropped), dropped[:10])


def save(out, tag, s, days, names):
    np.savez_compressed(f"{out}/{tag}.npz", days=np.array(days), names=np.array(names),
                        **{k: (v if v.dtype == bool else v.astype("float32")) for k, v in s.items()})
    print(tag, len(days), "days", days[0], "to", days[-1], len(names), "names")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("what", choices=["y2016", "yahoo"])
    a.add_argument("--minutes")
    a.add_argument("--archive")
    a.add_argument("--raw")
    a.add_argument("--only")
    a.add_argument("--out", required=True)
    x = a.parse_args()
    if x.what == "y2016":
        y2016(x.minutes, x.archive, x.out)
    else:
        yahoo(x.raw, x.out, x.only)


if __name__ == "__main__":
    main()
