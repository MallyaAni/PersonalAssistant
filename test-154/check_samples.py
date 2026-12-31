#!/usr/bin/env python3
"""Writes made-up prices the way Yahoo sends them, with gaps, a half day and today's unfinished day, and reads them back."""
import datetime
import gzip
import json
import os
import tempfile
from zoneinfo import ZoneInfo

import numpy as np

import samples
import when_to_buy as w

ET = ZoneInfo("America/New_York")


def main():
    days, names = 30, [f"N{i:02d}" for i in range(25)]
    s = w.walk(days, len(names), 3)
    dates, d = [], datetime.date(2026, 10, 1)
    while len(dates) < days:
        if d.weekday() < 5:
            dates.append(d)
        d += datetime.timedelta(1)
    stamp = lambda day, k: int(datetime.datetime(day.year, day.month, day.day, 9, 30, tzinfo=ET).timestamp()) + 300 * k     # noqa: E731
    r = np.random.default_rng(0)
    with tempfile.TemporaryDirectory() as folder:
        for j, n in enumerate(names):
            at, q = [], {k: [] for k in ("open", "high", "low", "close", "volume")}
            for i, day in enumerate(dates):
                for k in range(42 if i == 7 else w.BARS):                    # day 7 is a half day
                    at.append(stamp(day, k))
                    blank = i == 12 and 30 <= k < 33 and j < 5               # three bars without a trade
                    for f in q:
                        q[f].append(None if blank else float(s[f][i, k, j]))
            body = {"chart": {"result": [{"timestamp": at, "indicators": {"quote": [q]}}]}}
            gzip.open(f"{folder}/{n}.5m.json.gz", "wb").write(json.dumps(body).encode())
            q = {"open": s["open"][:, 0, j], "high": s["high"][:, :, j].max(axis=1), "low": s["low"][:, :, j].min(axis=1),
                 "close": s["close"][:, -1, j], "volume": np.full(days, 5e6)}
            body = {"chart": {"result": [{"timestamp": [stamp(d, 0) for d in dates],
                                          "indicators": {"quote": [{k: [float(x) for x in v] for k, v in q.items()}],
                                                         "adjclose": [{"adjclose": [float(x) for x in q["close"]]}]}}]}}
            gzip.open(f"{folder}/{n}.1d.json.gz", "wb").write(json.dumps(body).encode())
        open(f"{folder}/bad.5m.json", "w").write("{}")
        samples.yahoo(folder, folder)
        z = w.load(f"{folder}/yahoo.npz")
    keep = [i for i in range(days) if i != 7]
    assert list(z["days"]) == [str(dates[i]) for i in keep], "the half day is dropped, the rest stay"
    row = keep.index(12)
    for f in ("open", "high", "low", "close"):
        a, b = z[f].copy(), s[f][keep].astype("float32")
        a[row, 30:33, :5] = b[row, 30:33, :5] = 0
        assert np.allclose(a, b, rtol=1e-6), f
    assert np.allclose(z["close"][row, 30:33, :5], s["close"][12, 29, :5]) and (z["volume"][row, 30:33, :5] == 0).all()
    assert np.allclose(z["prior_close"][1:], np.array([s["close"][i - 1, -1] for i in keep[1:]]), rtol=1e-6)
    low = s["low"].min(axis=1)
    assert np.allclose(z["prior_low"][1:], np.array([low[i - 1] for i in keep[1:]]), rtol=1e-6)
    assert np.isnan(z["atr"][:10]).all() and np.isfinite(z["atr"][20:]).all()
    hand = [(max(s["high"][i, :, 0].max(), s["close"][i - 1, -1, 0]) - min(low[i, 0], s["close"][i - 1, -1, 0])) / s["close"][i - 1, -1, 0] for i in range(11, 25)]
    assert np.isclose(z["atr"][keep.index(25), 0], np.mean(hand), rtol=1e-5), "typical range uses the 14 sessions before the day"
    print("made-up Yahoo files read back exactly; half day dropped, empty bars held at the last price, yesterday's figures are yesterday's")


if __name__ == "__main__":
    main()
