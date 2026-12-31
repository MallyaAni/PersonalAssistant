#!/usr/bin/env python3
"""Writes made-up Yahoo daily files, with a missing day and an empty file, and proves later_bars.py reads them back exactly."""
import datetime
import gzip
import json
import os
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    known = np.load(f"{HERE}/../test-153/later-prices.npz")["names"].astype(str)[:30]
    r = np.random.default_rng(0)
    start, days = datetime.datetime(2016, 7, 1, 9, 30, tzinfo=ZoneInfo("America/New_York")), []
    while len(days) < 300:
        if start.weekday() < 5:
            days.append(start)
        start += datetime.timedelta(1)
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(f"{t}/raw")
        os.makedirs(f"{t}/also")
        truth = {}
        for j, n in enumerate([*known, "NOTONTHELIST", "LOOK"]):
            c = 30 * np.exp(np.cumsum(r.normal(0, 0.02, 300)))
            o = c * np.exp(r.normal(0, 0.01, 300))
            h, lo = np.maximum(o, c) * 1.01, np.minimum(o, c) * 0.99
            adj = c * np.linspace(0.9, 1, 300)
            q = {"open": o, "high": h, "low": lo, "close": c, "volume": np.full(300, 1e6)}
            q = {k: [None if j == 3 and i == 50 else float(x) for i, x in enumerate(v)] for k, v in q.items()}
            body = {"chart": {"result": [{"timestamp": [int(d.timestamp()) for d in days],
                                          "indicators": {"quote": [q], "adjclose": [{"adjclose": [None if j == 3 and i == 50 else float(x) for i, x in enumerate(adj)]}]}}]}}
            folder = "also" if n == "LOOK" else "raw"
            gzip.open(f"{t}/{folder}/{n}{'.1d' if n == 'LOOK' else ''}.json.gz", "wb").write(json.dumps(body).encode())
            truth[n] = (o, c, adj)
        gzip.open(f"{t}/raw/{np.load(f'{HERE}/../test-153/later-prices.npz')['names'].astype(str)[40]}.json.gz", "wb").write(b"{}")
        subprocess.run([sys.executable, f"{HERE}/later_bars.py", "--raw", f"{t}/raw", "--also", f"{t}/also", "--out", f"{t}/x.npz", "--small", f"{t}/s.npz"], check=True)
        z, y = np.load(f"{t}/x.npz"), np.load(f"{t}/s.npz")
        assert np.allclose(y["day"][1:, 0] / 1e4, z["c"][1:, 0] / z["o"][1:, 0] - 1, atol=6e-5) and np.allclose(y["night"][1:, 0] / 1e4, z["o"][1:, 0] / z["c"][:-1, 0] - 1, atol=6e-5)
    names = list(z["names"].astype(str))
    assert "NOTONTHELIST" not in names and "LOOK" in names and z["lookalike"].sum() == 1 and len(names) == 31
    assert list(z["days"][:2]) == ["2016-07-01", "2016-07-04"] and len(z["days"]) == 300
    for n in names:
        o, c, adj = (x.copy() for x in truth[n])
        k = names.index(n)
        if n == known[3]:
            o[50] = c[50] = np.nan
        assert np.allclose(z["o"][:, k], o, rtol=1e-6, equal_nan=True) and np.allclose(z["c"][:, k], c, rtol=1e-6, equal_nan=True)
        total = adj[1:] / adj[:-1] - 1
        good = np.isfinite(z["total"][1:, k])
        assert np.allclose(z["total"][1:, k][good], total[good], atol=1e-6) and good.sum() >= 297
    print("made-up daily files read back exactly; companies off the list left out, look-alikes marked, an empty file skipped")


if __name__ == "__main__":
    main()
