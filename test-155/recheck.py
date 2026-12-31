#!/usr/bin/env python3
"""Second opinion on Test #155 with pandas, straight from test-153/later-prices.npz. Shares no code with wobble.py.

  python3 recheck.py --vix vix-daily.csv
"""
import argparse
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--vix", required=True)
    a = a.parse_args()
    z = np.load(f"{HERE}/../test-153/later-prices.npz")
    days, names = pd.Index(z["dates"].astype(str)), z["names"].astype(str)
    R = pd.DataFrame(z["points"].astype(float), days, names).replace(-32768, np.nan) / 1e4
    L = pd.DataFrame(np.nan, days, names)
    L.iloc[z["entry"]] = z["listed"].astype(float)
    L = L.ffill().fillna(0).astype(bool) & R.notna()
    vix = pd.read_csv(a.vix, index_col="DATE").CLOSE.reindex(days, method="ffill")
    level = np.log1p(R.where(L.shift(1, fill_value=False)).mean(axis=1).fillna(0)).cumsum()
    up = level > level.rolling(200).mean()
    on = (vix >= 1.1 * vix.rolling(10).mean()) & up

    def after(i, cols):
        return 100 * ((1 + R.iloc[i + 2:i + 22][cols].fillna(0)).prod() - 1)
    rows, free = [], 252
    for i in range(252, len(days) - 23):
        if on.iloc[i] and i >= free:
            free = i + 20
            year = R.iloc[i - 251:i + 1]
            cols = names[(L.iloc[i] & (year.notna().sum() >= 242)).to_numpy()]
            strength = (1 + year[cols].iloc[:-21].fillna(0)).prod()
            best = strength.sort_values(ascending=False).index[:round(0.2 * len(cols))]
            g = after(i, cols)
            rows.append((days[i], g[best].mean(), g.mean()))
    t = pd.DataFrame(rows, columns=["signal", "leaders", "list"])
    net = t.leaders - t["list"] - 0.20
    print(len(t), f"trades; leaders {t.leaders.mean():+.2f}, list {t['list'].mean():+.2f}, net {net.mean():+.3f} (t {net.mean() / (net.std() / len(t) ** 0.5):.2f})")
    print("net by year:", net.groupby(t.signal.str[:4]).mean().round(2).to_dict())
    usual = [after(i, names[L.iloc[i].to_numpy()]).mean() for i in range(252, len(days) - 23, 5) if up.iloc[i]]
    print(f"the list over 20 sessions from any uptrend day: {np.mean(usual):+.2f}")


if __name__ == "__main__":
    main()
