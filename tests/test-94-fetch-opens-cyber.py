#!/usr/bin/env python3
"""
Test #94 — data fix: fetch daily Opens for the 5 cybersecurity names
(PANW, CRWD, FTNT, NET, ZS) from the Nasdaq.com unofficial historical
endpoint and align them to the frozen archive by #93's basis-ratio method.

RESEARCH ONLY. Writes only test-94-* files; nothing live is touched.
No Tiingo token is on file (only ever discussed as a $39/mo option Ani has
not approved), so per the #94 registration the Nasdaq.com unofficial
endpoint is the Open source. No account, no sign-up, no paid service.

Method (identical to test-93-align-opens.py): for every name and date, the
basis ratio b(t) = archive_Close(t) / Nasdaq_Close(t). The archive-basis
open is Nasdaq_Open(t) x b(t). This puts the vendor Open on exactly the
archive's Close basis by construction, whatever each vendor adjusts for
(PANW 2:1 split Dec 2024 and FTNT 5:1 split Jun 2022 are expected to show
as constant-ratio stretches in b(t)). Validation: the aligned open must
lie inside the archive's [Low, High] for that date (1% tolerance);
violations are listed and those dates fall back to close-t+1 execution in
the simulation, as in #93.

Window: the test window ends 2026-11-04; Nasdaq covers through 2026-11-05,
so no fwd-file Opens are needed for these names.

Outputs: test-94-opens-cyber-aligned.csv (ticker, Date, Open, BasisRatio)
+ test-94-opens-cyber-alignment-report.json.
"""
import json
import os
import time
import urllib.request

import pandas as pd
import numpy as np

FILES = os.path.dirname(os.path.abspath(__file__))
OUT_CSV = f"{FILES}/test-94-opens-cyber-aligned.csv"
OUT_JSON = f"{FILES}/test-94-opens-cyber-alignment-report.json"
FROMDATE = "2022-10-03"
TICKERS = ["PANW", "CRWD", "FTNT", "NET", "ZS"]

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
            # Rename explicitly: the archive has no Open column for these
            # names (no fwd files), so a plain join would not suffix Open.
            df = df[["Open", "High", "Low", "Close"]].rename(
                columns={"Open": "Open_ndq", "High": "High_ndq",
                         "Low": "Low_ndq", "Close": "Close_ndq"})
            return df
        except Exception as e:
            print(f"  {ticker} attempt {attempt + 1} failed: {e}", flush=True)
            time.sleep(5)
    return None


def load_archive(ticker):
    p = f"{FILES}/data/prices/{ticker}.csv"
    return pd.read_csv(p, index_col=0, parse_dates=True).sort_index()


def main():
    rows = []
    report = {}
    for t in TICKERS:
        print(f"fetching {t} ...", flush=True)
        nd = fetch_nasdaq(t)
        if nd is None:
            report[t] = {"status": "FETCH_FAILED"}
            print(f"  {t}: FETCH FAILED", flush=True)
            continue
        arch = load_archive(t)
        m = arch.join(nd, how="left", rsuffix="_ndq")
        b = m["Close"] / m["Close_ndq"]
        m["basis_ratio"] = b
        m["open_arch"] = m["Open_ndq"] * b
        n_no_open = int(m["open_arch"].isna().sum())
        m = m[m["open_arch"].notna()]
        lo = m["Low"] * 0.99
        hi = m["High"] * 1.01
        viol = m[(m["open_arch"] < lo) | (m["open_arch"] > hi)]
        # basis-ratio stretches: report the distinct constant values (splits)
        b_rounded = m["basis_ratio"].round(4)
        stretches = {}
        cur, start = None, None
        for d, v in b_rounded.items():
            if v != cur:
                if cur is not None:
                    stretches.setdefault(float(cur), []).append(
                        (str(start.date()), str(prev.date())))
                cur, start = v, d
            prev = d
        if cur is not None:
            stretches.setdefault(float(cur), []).append(
                (str(start.date()), str(prev.date())))
        report[t] = {
            "status": "OK",
            "days": int(len(m)),
            "dates_without_any_open": n_no_open,
            "basis_ne_1_days": int((np.abs(b - 1) > 0.001).sum()),
            "basis_ratio_min": float(b.min()),
            "basis_ratio_max": float(b.max()),
            "basis_stretches": {str(k): v for k, v in stretches.items()},
            "validation_violations": int(len(viol)),
            "violation_dates": [str(d.date()) for d in viol.index],
            "fallback_dates_open_out_of_range": [str(d.date()) for d in viol.index],
        }
        print(f"  {t}: {len(m)} days, basis!=1 on "
              f"{report[t]['basis_ne_1_days']}, violations: {len(viol)}",
              flush=True)
        tmp = m[["open_arch", "basis_ratio"]].copy()
        tmp["ticker"] = t
        tmp = tmp.reset_index().rename(
            columns={"date": "Date", "open_arch": "Open",
                     "basis_ratio": "BasisRatio"})
        rows.append(tmp[["ticker", "Date", "Open", "BasisRatio"]])
        time.sleep(1.5)
    if rows:
        out = pd.concat(rows).sort_values(["ticker", "Date"])
        out.to_csv(OUT_CSV, index=False)
        print(f"wrote {OUT_CSV} ({len(out)} rows)", flush=True)
    json.dump(report, open(OUT_JSON, "w"), indent=1, default=str)
    fails = [t for t, r in report.items() if r.get("status") != "OK"]
    print("fetch failures:", fails, flush=True)
    print("total validation violations:",
          sum(r.get("validation_violations", 0) for r in report.values()),
          flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
