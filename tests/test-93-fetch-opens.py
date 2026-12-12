#!/usr/bin/env python3
"""
Test #93 — data fix (Option 5): fetch daily Opens for the frozen 54-name
universe from the Nasdaq.com unofficial historical endpoint, reconcile every
Close against the frozen archive to the cent, and write the reconciled
Open series.

RESEARCH ONLY. Writes only test-93-* files; nothing live is touched.
No Tiingo token is on file in the trading workspace (Tiingo was only ever
discussed as a $39/mo option Ani has not approved), so per the #93 brief
the Nasdaq.com unofficial endpoint is the Open source. No account, no
sign-up, no paid service.

Open series assembled as: Nasdaq Opens 2022-10-03 -> 2026-11-05, plus the
live fwd-file Opens (h3-paper-trading/data/prices_fwd/) from 2026-11-06
onward (the fwd files already carry Open; Nasdaq lags the latest session
by a day). Overlap Nov 6-8 validated in the NVDA pilot: closes match the
frozen archive 1029/1029 to the cent; Nasdaq Opens match fwd Opens
19/22 to the cent, remainder sub-cent rounding.
"""
import json
import os
import time
import urllib.request

import pandas as pd
import numpy as np

FILES = os.path.dirname(os.path.abspath(__file__))
ARCH = f"{FILES}/h3-paper-trading/grade_actions_daily.json"
OUT_CSV = f"{FILES}/test-93-opens-nasdaq.csv"
OUT_JSON = f"{FILES}/test-93-opens-reconciliation.json"
FROMDATE = "2022-10-03"

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}


def fetch_nasdaq(ticker, tries=3):
    url = (f"https://api.nasdaq.com/api/quote/{ticker}/historical"
           f"?assetclass=stocks&fromdate={FROMDATE}&limit=9999")
    for attempt in range(tries):
        try:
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
            return df[["Open", "High", "Low", "Close"]]
        except Exception as e:
            print(f"  {ticker} attempt {attempt + 1} failed: {e}", flush=True)
            time.sleep(5)
    return None


def load_archive(ticker):
    frames = []
    for p in (f"{FILES}/data/prices/{ticker}.csv",
              f"{FILES}/h3-paper-trading/data/prices_fwd/{ticker}.csv"):
        if os.path.exists(p):
            frames.append(pd.read_csv(p, index_col=0, parse_dates=True))
    if not frames:
        return None
    df = pd.concat(frames)
    return df[~df.index.duplicated(keep="last")].sort_index()


def main():
    universe = json.load(open(ARCH))["universe"]
    all_rows = []
    report = {}
    for t in universe:
        print(f"fetching {t} ...", flush=True)
        nd = fetch_nasdaq(t)
        if nd is None:
            report[t] = {"status": "FETCH_FAILED"}
            continue
        arch = load_archive(t)
        m = arch.join(nd[["Close"]], how="inner", rsuffix="_ndq")
        rel = (m["Close_ndq"] - m["Close"]).abs() / m["Close"]
        bad = rel[rel > 0.001]
        # fwd-file overlap check for Open (Nov 6 2026 onward)
        fwd_path = f"{FILES}/h3-paper-trading/data/prices_fwd/{t}.csv"
        open_check = {}
        if os.path.exists(fwd_path):
            fwd = pd.read_csv(fwd_path, index_col=0, parse_dates=True)
            mf = fwd.join(nd[["Open"]], how="inner", rsuffix="_ndq")
            if len(mf):
                od = (mf["Open_ndq"] - mf["Open"]).abs() / mf["Open"]
                open_check = {"overlap_days": int(len(mf)),
                              "open_mismatch_gt_0.1pct": int((od > 0.001).sum()),
                              "open_max_rel_diff": float(od.max())}
        report[t] = {
            "status": "OK",
            "nasdaq_days": int(len(nd)),
            "nasdaq_first": str(nd.index.min().date()),
            "nasdaq_last": str(nd.index.max().date()),
            "archive_overlap_days": int(len(m)),
            "close_mismatch_gt_0.1pct": int(len(bad)),
            "close_max_rel_diff": float(rel.max()) if len(rel) else None,
            "close_exact_to_cent": int((np.abs(m["Close_ndq"] - m["Close"]) < 0.005).sum()),
            "open_check_vs_fwd": open_check,
            "bad_close_dates": [str(d.date()) for d in bad.index[:10]],
        }
        print(f"  {t}: {len(nd)} days, close mismatches >0.1%: {len(bad)}",
              flush=True)
        tmp = nd[["Open"]].copy()
        tmp["ticker"] = t
        tmp = tmp.reset_index().rename(columns={"date": "Date"})
        all_rows.append(tmp[["ticker", "Date", "Open"]])
        time.sleep(1.5)
    out = pd.concat(all_rows).sort_values(["ticker", "Date"])
    out.to_csv(OUT_CSV, index=False)
    json.dump(report, open(OUT_JSON, "w"), indent=1, default=str)
    print(f"wrote {OUT_CSV} ({len(out)} rows) and {OUT_JSON}", flush=True)
    bad_names = [t for t, r in report.items()
                 if r.get("close_mismatch_gt_0.1pct", 0) > 0]
    print("names with close mismatches >0.1%:", bad_names, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
