#!/usr/bin/env python3
"""
Test #93 — build the ALIGNED open series (Option 5, amended method).

Finding (diagnosed 2026-12-10, before any simulation): Nasdaq's historical
closes do NOT match the frozen archive's raw closes for 6 names, because
Nasdaq's series is adjusted for corporate actions the archive leaves raw:

- SNDK: Nasdaq close = archive close x 0.125 exactly (constant 1/8 scale
  on all 435 overlap days). The archive's SNDK prices are the real traded
  prices ($36 on 2025-02-13); Nasdaq's series is divided by 8.
- WDC: Nasdaq close = archive close x 1.0130 (constant) Oct 2022 -> Feb 21
  2025 (the SNDK spin-off), then 1.0000.
- GE: Nasdaq close = archive close x 1.004 -> 1.035 (drifting) Oct 2022 ->
  Apr 1 2024 (the Vernova spin-off), then 1.0000.
- WULF: ratio 0.992-1.0075 on 88 scattered days.
- CLS: 3 isolated days (2024-05-17, 2024-06-28, 2025-08-01), ratio
  1.008-1.034 (single-day close-definition/correction differences).
- JNJ: 1 day (2023-08-23, Kenvue exchange offer), ratio 0.9919.
- QQQ/SCHD/XLE: the stocks endpoint returns nothing for ETFs; the etf
  endpoint works and reconciles 0 mismatches.

Method (mechanical, no per-name judgment): for every name and date, the
basis ratio b(t) = archive_Close(t) / Nasdaq_Close(t). The archive-basis
open is Nasdaq_Open(t) x b(t). This puts the vendor Open on exactly the
archive's Close basis by construction, whatever each vendor adjusts for.
b(t) is a corporate-action basis ratio (public ex-date information), not a
price signal; on constant-ratio stretches b(t) = b(t-1), so no future
price information enters the execution price. Validation: the aligned open
must lie inside the archive's [Low, High] for that date (a real open must
be inside the day's range); violations are listed and those dates fall
back to close t+1 execution.

Outputs: test-93-opens-aligned.csv (the execution series for the sim) +
test-93-opens-alignment-report.json. RESEARCH ONLY; nothing live touched.
"""
import json
import os
import time
import urllib.request

import pandas as pd
import numpy as np

FILES = os.path.dirname(os.path.abspath(__file__))
ARCH = f"{FILES}/h3-paper-trading/grade_actions_daily.json"
OUT_CSV = f"{FILES}/test-93-opens-aligned.csv"
OUT_JSON = f"{FILES}/test-93-opens-alignment-report.json"
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}
ETFS = {"QQQ", "SCHD", "XLE"}


def fetch(ticker):
    ac = "etf" if ticker in ETFS else "stocks"
    url = (f"https://api.nasdaq.com/api/quote/{ticker}/historical"
           f"?assetclass={ac}&fromdate=2022-10-03&limit=9999")
    for attempt in range(3):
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
    df = pd.concat(frames)
    return df[~df.index.duplicated(keep="last")].sort_index()


def main():
    universe = json.load(open(ARCH))["universe"]
    rows = []
    report = {}
    for t in universe:
        print(f"aligning {t} ...", flush=True)
        nd = fetch(t)
        if nd is None:
            report[t] = {"status": "FETCH_FAILED"}
            continue
        arch = load_archive(t)
        # Left join on the archive so dates Nasdaq has not published yet
        # (Dec 9) are kept; their Open comes from the fwd file.
        m = arch.join(nd, how="left", rsuffix="_ndq")
        # basis ratio: archive close / nasdaq close (NaN where Nasdaq has
        # no row yet — those dates must have a fwd Open, else no open).
        b = m["Close"] / m["Close_ndq"]
        m["basis_ratio"] = b
        m["open_arch"] = m["Open_ndq"] * b
        # Where the live fwd file already carries an Open (2026-11-06
        # onward, incl. Dec 9 which Nasdaq has not published yet), prefer
        # it: it is already on the archive's basis. The fwd Open was
        # validated against Nasdaq Opens on the Nov 6-8 overlap (19/22 to
        # the cent, remainder sub-cent rounding).
        has_fwd_open = m["Open"].notna()
        m.loc[has_fwd_open, "open_arch"] = m.loc[has_fwd_open, "Open"]
        m.loc[has_fwd_open, "basis_ratio"] = 1.0
        # Drop dates with no usable open (no Nasdaq row and no fwd Open).
        n_no_open = int(m["open_arch"].isna().sum())
        m = m[m["open_arch"].notna()]
        # validation: aligned open inside archive [Low, High] (1% tolerance)
        lo = m["Low"] * 0.99
        hi = m["High"] * 1.01
        viol = m[(m["open_arch"] < lo) | (m["open_arch"] > hi)]
        n_b_ne_1 = int((np.abs(b - 1) > 0.001).sum())
        report[t] = {
            "status": "OK",
            "days": int(len(m)),
            "dates_without_any_open": n_no_open,
            "basis_ne_1_days": n_b_ne_1,
            "basis_ratio_min": float(b.min()),
            "basis_ratio_max": float(b.max()),
            "validation_violations": int(len(viol)),
            "violation_dates": [str(d.date()) for d in viol.index[:10]],
            "fallback_dates_open_out_of_range": [str(d.date()) for d in viol.index],
        }
        print(f"  {t}: {len(m)} days, basis!=1 on {n_b_ne_1}, "
              f"violations: {len(viol)}", flush=True)
        tmp = m[["open_arch", "basis_ratio"]].copy()
        tmp["ticker"] = t
        tmp = tmp.reset_index().rename(
            columns={"date": "Date", "open_arch": "Open", "basis_ratio": "BasisRatio"})
        rows.append(tmp[["ticker", "Date", "Open", "BasisRatio"]])
        time.sleep(1.5)
    out = pd.concat(rows).sort_values(["ticker", "Date"])
    out.to_csv(OUT_CSV, index=False)
    json.dump(report, open(OUT_JSON, "w"), indent=1, default=str)
    print(f"wrote {OUT_CSV} ({len(out)} rows)", flush=True)
    fails = [t for t, r in report.items() if r.get("status") != "OK"]
    print("fetch failures:", fails, flush=True)
    print("total validation violations:",
          sum(r.get("validation_violations", 0) for r in report.values()), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
