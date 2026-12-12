#!/usr/bin/env python3
"""Test #93 — diagnose Nasdaq vs archive close mismatches for the 6 flagged
names + fetch QQQ/SCHD/XLE with assetclass=etf. Diagnostic only; writes
test-93-nasdaq-diagnosis.json. No live files touched."""
import json
import os
import time
import urllib.request

import pandas as pd
import numpy as np

FILES = os.path.dirname(os.path.abspath(__file__))
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}


def fetch(ticker, assetclass="stocks"):
    url = (f"https://api.nasdaq.com/api/quote/{ticker}/historical"
           f"?assetclass={assetclass}&fromdate=2022-10-03&limit=9999")
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.load(r)
    rows = d["data"]["tradesTable"]["rows"]
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    for c in ["close", "open", "high", "low"]:
        df[c] = (df[c].astype(str).str.replace("$", "", regex=False)
                 .str.replace(",", "", regex=False).astype(float))
    df = df.set_index("date").sort_index()
    df.columns = [c.capitalize() for c in df.columns]
    return df


def load_archive(ticker):
    frames = []
    for p in (f"{FILES}/data/prices/{ticker}.csv",
              f"{FILES}/h3-paper-trading/data/prices_fwd/{ticker}.csv"):
        if os.path.exists(p):
            frames.append(pd.read_csv(p, index_col=0, parse_dates=True))
    df = pd.concat(frames)
    return df[~df.index.duplicated(keep="last")].sort_index()


def main():
    out = {}
    for t in ["WDC", "GE", "SNDK", "WULF", "CLS", "JNJ"]:
        nd = fetch(t)
        arch = load_archive(t)
        m = arch.join(nd[["Close"]], how="inner", rsuffix="_ndq")
        m["ratio_close"] = m["Close_ndq"] / m["Close"]
        m["ratio_adj"] = m["Close_ndq"] / m["Adj Close"]
        bad = m[np.abs(m["ratio_close"] - 1) > 0.001]
        # is nasdaq close == archive adj close on bad days?
        bad_adj_match = (np.abs(bad["ratio_adj"] - 1) < 0.001).sum() if len(bad) else 0
        out[t] = {
            "n_bad": int(len(bad)),
            "bad_first": str(bad.index.min().date()) if len(bad) else None,
            "bad_last": str(bad.index.max().date()) if len(bad) else None,
            "bad_ratio_min": float(bad["ratio_close"].min()) if len(bad) else None,
            "bad_ratio_max": float(bad["ratio_close"].max()) if len(bad) else None,
            "bad_ratio_unique_rounded": sorted(set(np.round(bad["ratio_close"], 4).tolist()))[:10] if len(bad) else [],
            "nasdaq_eq_adjclose_on_bad_days": int(bad_adj_match),
            "sample_bad": [{"date": str(d.date()), "arch_close": float(r["Close"]),
                            "arch_adj": float(r["Adj Close"]),
                            "ndq_close": float(r["Close_ndq"]),
                            "ndq_open": float(nd.loc[d, "Open"])}
                           for d, r in bad.head(3).iterrows()],
            "sample_good": [{"date": str(d.date()), "arch_close": float(r["Close"]),
                             "ndq_close": float(r["Close_ndq"])}
                            for d, r in m[np.abs(m["ratio_close"] - 1) <= 0.001].head(2).iterrows()],
        }
        print(f"{t}: bad={len(bad)} first={out[t]['bad_first']} last={out[t]['bad_last']} "
              f"ratio range=({out[t]['bad_ratio_min']}, {out[t]['bad_ratio_max']}) "
              f"ndq==adj on bad days: {bad_adj_match}/{len(bad)}", flush=True)
        time.sleep(1.5)
    # ETFs with assetclass=etf
    for t in ["QQQ", "SCHD", "XLE"]:
        nd = fetch(t, assetclass="etf")
        arch = load_archive(t)
        m = arch.join(nd[["Close"]], how="inner", rsuffix="_ndq")
        rel = (m["Close_ndq"] - m["Close"]).abs() / m["Close"]
        out[t] = {"etf_fetch": "OK", "days": int(len(nd)),
                  "close_mismatch_gt_0.1pct": int((rel > 0.001).sum()),
                  "close_max_rel_diff": float(rel.max()) if len(rel) else None}
        print(f"{t} (etf): {len(nd)} days, mismatches: {out[t]['close_mismatch_gt_0.1pct']}", flush=True)
        nd2 = nd[["Open"]].copy()
        nd2["ticker"] = t
        nd2 = nd2.reset_index().rename(columns={"date": "Date"})
        nd2[["ticker", "Date", "Open"]].to_csv(
            f"{FILES}/test-93-opens-nasdaq-{t}.csv", index=False)
        time.sleep(1.5)
    json.dump(out, open(f"{FILES}/test-93-nasdaq-diagnosis.json", "w"), indent=1, default=str)
    print("wrote test-93-nasdaq-diagnosis.json", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
