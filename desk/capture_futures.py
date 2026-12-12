#!/usr/bin/env python3
"""Capture near-real-time S&P / Nasdaq futures (ES=F / NQ=F) from the Yahoo
chart API and append a snapshot row for the day.

Restored 2026-11-13: the script was missing from files/ and the 08:00
pre-market run failed on 2026-11-12 and 2026-11-13 because of it (see
hidden_files/2026-11-12-08h-run-log.md and 2026-11-13-08h-run-log.md).
No original copy existed anywhere on disk, so this is a reconstruction
against the two consumers' contracts:

- Pre-market note (08:00 cron, Step 0a) runs this script and reads exactly
  three printed lines: `ES_F:`, `NQ_F:` and `SNAPSHOT_ROW:`.
- EOD note (20:00 cron, section 5d) scores the day from the most recent
  snapshot row with columns:
  captured_date, captured_at_et, es_pct, nq_pct, source.

The pct for each future is computed against THAT FEED's own prior close
(the chart API's chartPreviousClose), per the pre-market note's arithmetic
rule. The row is appended to both locations the two notes reference:
files/qqq_futures_snapshot.csv and files/data/qqq_futures_snapshot.csv.
Stdlib only, so the capture cannot die on a missing dependency.
"""
import csv
import json
import os
import sys
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

BASE = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
SNAPSHOTS = [f"{BASE}/qqq_futures_snapshot.csv", f"{BASE}/data/qqq_futures_snapshot.csv"]
ET = ZoneInfo("America/New_York")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
      "Accept": "application/json"}


def fetch_future(symbol):
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/"
           f"{urllib.parse.quote(symbol)}?interval=1m&range=1d")
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    result = payload["chart"]["result"][0]
    meta = result["meta"]
    prev_close = meta.get("chartPreviousClose") or meta.get("previousClose")
    closes = result["indicators"]["quote"][0]["close"]
    stamps = result["timestamp"]
    last_price = last_ts = None
    for ts, c in zip(stamps, closes):
        if c is not None:
            last_price, last_ts = c, ts
    if last_price is None or not prev_close:
        raise RuntimeError(f"{symbol}: no usable bars / prior close in chart payload")
    pct = (last_price / prev_close - 1.0) * 100.0
    asof = datetime.fromtimestamp(last_ts, ET).strftime("%H:%M:%S")
    return last_price, prev_close, pct, asof


def main():
    now = datetime.now(ET)
    captured_date = now.strftime("%Y-%m-%d")
    captured_at = now.strftime("%H:%M:%S")
    out = {}
    for label, symbol in (("ES_F", "ES=F"), ("NQ_F", "NQ=F")):
        price, prev_close, pct, asof = fetch_future(symbol)
        out[label] = pct
        print(f"{label}: {price:.2f} ({pct:+.2f}% vs prior close {prev_close:.2f}) "
              f"as of {asof} ET", flush=True)
    row = [captured_date, captured_at, f"{out['ES_F']:.2f}", f"{out['NQ_F']:.2f}",
           "capture_futures.py (Yahoo chart API 1m)"]
    header = ["captured_date", "captured_at_et", "es_pct", "nq_pct", "source"]
    for path in SNAPSHOTS:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        new_file = not os.path.exists(path)
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if new_file:
                w.writerow(header)
            w.writerow(row)
    print("SNAPSHOT_ROW: " + ",".join(row), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
