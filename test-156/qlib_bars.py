#!/usr/bin/env python3
"""Daily bars from the public Qlib US file, in the layout gap_trades.py reads. For the early read only. Scores nothing.

  curl -LO https://github.com/SunsetWolf/qlib_dataset/releases/download/v2/qlib_data_us_1d_latest.zip
  python3 qlib_bars.py --zip qlib_data_us_1d_latest.zip --sic cik_ticker.csv --out qlib-bars.npz [--start 2017-05-01]

Funds are left out (an inverse fund gaps against the market): only tickers with a company industry code are kept.
"""
import argparse
import os
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
NOT_COMPANIES = {"6221", "6726", "6770"}                                     # commodity pools, unit trusts, blank-cheque shells


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--zip", required=True)
    a.add_argument("--sic", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--start", default="2017-05-01")
    a = a.parse_args()
    t = pd.read_csv(a.sic, sep="|", dtype=str).dropna(subset=["Ticker", "SIC"])
    companies = {x for x, s in zip(t.Ticker, t.SIC) if s.zfill(4) not in NOT_COMPANIES}
    graded = {w for line in open(f"{HERE}/../test-145/graded_names.txt") if not line.startswith("#") for w in line.split()}
    with zipfile.ZipFile(a.zip) as z:
        days = np.array(z.read("calendars/day.txt").decode().split())
        first = int(np.searchsorted(days, a.start))
        files = set(z.namelist())
        listed = [x.split("\t")[0] for x in z.read("instruments/all.txt").decode().split("\n") if x.strip()]
        keep, cols = [], {k: [] for k in "ohlcv"}
        for name in listed:
            root = f"features/{name.lower()}/"
            if name not in companies and name not in graded or root + "close.day.bin" not in files:
                continue
            got = {}
            for k, f in zip("ohlcv", ("open", "high", "low", "close", "volume")):
                raw = np.frombuffer(z.read(f"{root}{f}.day.bin"), "<f4")
                x = np.full(len(days), np.nan, "float32")
                x[int(raw[0]):int(raw[0]) + len(raw) - 1] = raw[1:]          # the first number is where the series starts
                got[k] = x[first:]
            dollars = pd.Series(got["c"].astype(float) * got["v"]).rolling(20, min_periods=15).median().max()
            if dollars >= 20e6:
                keep.append(name)
                for k in "ohlcv":
                    cols[k].append(got[k])
    A = {k: np.column_stack(v) for k, v in cols.items()}
    total = np.vstack([np.full((1, len(keep)), np.nan), A["c"][1:] / A["c"][:-1] - 1]).astype("float32")
    np.savez_compressed(a.out, days=days[first:], names=np.array(keep), lookalike=np.isin(keep, list(graded)), total=total, **A)
    print(len(days) - first, "sessions", days[first], "to", days[-1], ";", len(keep), "companies,", int(np.isin(keep, list(graded)).sum()), "of them ever graded")


if __name__ == "__main__":
    main()
