#!/usr/bin/env python3
"""Test #162, part B: daily closes of markets abroad and of the funds, from Yahoo. Prints dates and counts, no result.

  python3 pull_world.py --out world.csv.gz
"""
import argparse
import csv
import datetime
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request

MARKETS = {"Japan": "^N225", "Britain": "^FTSE", "Germany": "^GDAXI", "France": "^FCHI", "Canada": "^GSPTSE", "Hong Kong": "^HSI", "South Korea": "^KS11",
           "Taiwan": "^TWII", "Australia": "^AORD", "Switzerland": "^SSMI", "Netherlands": "^AEX", "Singapore": "^STI", "Spain": "^IBEX", "Italy": "FTSEMIB.MI"}
FUNDS = {"QQQ": "QQQ", "SPY": "SPY", "TQQQ": "TQQQ"}
LAST = "2026-12-31"


def closes(answer, dividends):
    """Day and close. Funds take the close with dividends and splits put back, indexes the plain close."""
    r = answer["chart"]["result"][0]
    shift, box = r["meta"].get("gmtoffset", 0), r["indicators"]
    c = box["adjclose"][0]["adjclose"] if dividends else box["quote"][0]["close"]
    out = {}
    for s, v in zip(r["timestamp"], c):
        day = datetime.datetime.fromtimestamp(s + shift, datetime.timezone.utc).date().isoformat()
        if v and v > 0 and day <= LAST:
            out[day] = float(v)
    return sorted(out.items())


def ask(symbol):
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?interval=1d&period1=-157766400&period2=1798761600&includePrePost=false&events=div%2Csplits"
    for wait in (2, 10, 60, None):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
        except (urllib.error.URLError, OSError) as err:
            if wait is None or getattr(err, "code", 0) in (400, 404, 422):
                raise SystemExit(f"stopped at {symbol}: {err}")
            time.sleep(wait)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", required=True)
    path = a.parse_args().out
    with gzip.open(path, "wt", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("name", "day", "close"))
        for name, symbol in {**MARKETS, **FUNDS}.items():
            rows = closes(ask(symbol), name in FUNDS)
            jumps = sum(abs(b[1] / x[1] - 1) > 0.25 for x, b in zip(rows, rows[1:]))
            print(f"{name:12s} {symbol:10s} {len(rows)} days, {rows[0][0]} to {rows[-1][0]}, moves above 25% in a day: {jumps}")
            w.writerows((name, d, round(v, 6)) for d, v in rows)
            time.sleep(1)


if __name__ == "__main__":
    main()
