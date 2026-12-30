#!/usr/bin/env python3
"""Test #160: split-adjusted closes and splits from the Yahoo answers that test-153/pull_prices.py saved (same command, once more with
--names board.txt for the board's companies). For the list they give market values only: its returns come from the frozen
test-153/later-prices.npz. For the board's companies they also give daily returns with dividends.

  python3 pack_closes.py --answers DIR --prices ../test-153/later-prices.npz --board board.txt --out closes.npz --returns board-returns.npz
"""
import argparse
import datetime
import gzip
import json
import os

import numpy as np


def main():
    a = argparse.ArgumentParser()
    for k in ("--answers", "--prices", "--board", "--out", "--returns"):
        a.add_argument(k, required=True)
    x = a.parse_args()
    z = np.load(x.prices)
    days, board = z["dates"].astype(str), open(x.board).read().split()
    names = np.array([*z["names"].astype(str), *board])
    at, splits, missing = {d: k for k, d in enumerate(days)}, [], []
    close, whole = np.full((len(days), len(names)), np.nan, "float32"), np.full((len(days), len(names)), np.nan)
    for j, t in enumerate(names):
        path = f"{x.answers}/{t}.json.gz"
        r = (json.load(gzip.open(path)).get("chart", {}).get("result") or [None])[0] if os.path.exists(path) else None
        if not r or not r.get("timestamp"):
            missing.append(t)
            continue
        shift = r["meta"].get("gmtoffset", -18000)
        day = lambda s: datetime.datetime.fromtimestamp(s + shift, datetime.timezone.utc).date().isoformat()      # noqa: E731
        ind = r["indicators"]
        for s, c, t_ in zip(r["timestamp"], ind["quote"][0]["close"], (ind.get("adjclose") or [{}])[0].get("adjclose") or ind["quote"][0]["close"]):
            if c and day(s) in at:
                close[at[day(s)], j], whole[at[day(s)], j] = c, t_ or np.nan
        for e in (r.get("events", {}).get("splits") or {}).values():
            if e.get("numerator") and e.get("denominator"):
                splits.append((t, day(e["date"]), e["numerator"] / e["denominator"]))
    own = whole[:, -len(board):]
    own = np.vstack([np.full((1, len(board)), np.nan), own[1:] / own[:-1] - 1])
    np.savez_compressed(x.out, days=days.astype("U10"), names=names, close=close, split_name=np.array([s[0] for s in splits], "U8"),
                        split_day=np.array([s[1] for s in splits], "U10"), split_ratio=np.array([s[2] for s in splits], float))
    np.savez_compressed(x.returns, days=days.astype("U10"), board=np.array(board), board_return=own.astype("float32"))
    print(f"{len(names) - len(missing)} names, {len(splits)} splits, missing: {' '.join(missing) or 'none'}")


if __name__ == "__main__":
    main()
