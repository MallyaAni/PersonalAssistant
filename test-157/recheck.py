#!/usr/bin/env python3
"""Second opinion on Test #157: plain, non-overlapping 20-session windows with pandas. Shares no code with night_earners.py.

  python3 recheck.py --bars FILE.npz --start 2017-07-03 --stop 2020-10-31      four start offsets, averaged
"""
import argparse

import numpy as np
import pandas as pd


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--bars", required=True)
    a.add_argument("--start", required=True)
    a.add_argument("--stop", required=True)
    a = a.parse_args()
    z = np.load(a.bars)
    f = {k: pd.DataFrame(z[k].astype(float), z["days"].astype(str), z["names"].astype(str)).loc[:, ~z["lookalike"]] for k in ("o", "h", "l", "c", "v", "total")}
    r = np.log1p(f["total"].clip(-0.95, 3))
    good = (f["o"] > 0) & (f["l"] <= f["o"] * 1.0001) & (f["o"] <= f["h"] * 1.0001)
    day = np.log(f["c"] / f["o"].where(good))
    night = r - day
    fine = (day.abs() < 0.7) & (night.abs() < 0.7)
    score = (night - day).where(fine).rolling(63, min_periods=50).mean()
    swing = r.rolling(60, min_periods=50).std()
    on = ((f["c"] * f["v"]).rolling(20, min_periods=15).median() >= 20e6) & (f["total"].notna().rolling(120).sum() >= 100)
    days = f["c"].index
    first, last = days.searchsorted(a.start), min(days.searchsorted(a.stop, side="right"), len(days) - 23)
    means, ts = [], []
    for offset in (0, 5, 10, 15):
        gaps, group = [], []
        for i in range(max(first, 252) + offset, last, 20):
            s, w = score.iloc[i], swing.iloc[i]
            ok = on.iloc[i] & s.notna() & w.notna()
            if ok.sum() < 180:
                continue
            jumpy = ok & (w >= w[ok].quantile(2 / 3))
            best = s[jumpy].sort_values(ascending=False).index[: round(0.2 * jumpy.sum())]
            ahead = 100 * ((1 + f["total"].iloc[i + 2:i + 22].loc[:, jumpy].clip(-0.95, 5).fillna(0)).prod() - 1)
            gaps.append(ahead[best].mean() - ahead.mean())
            group.append(ahead.mean())
        x, m = np.array(gaps), np.array(group)
        slope = np.cov(x, m)[0, 1] / m.var(ddof=1)
        beyond = x - slope * m
        means.append((x.mean(), beyond.mean()))
        ts.append(beyond.mean() / (beyond.std(ddof=2) / np.sqrt(len(x))))
    raw, beyond = np.mean(means, axis=0)
    print(f"{a.start} to {a.stop}: {len(gaps)} windows, night earners against the group {raw:+.2f}, beyond market exposure {beyond:+.2f}; t by offset {np.round(ts, 1).tolist()}")


if __name__ == "__main__":
    main()
