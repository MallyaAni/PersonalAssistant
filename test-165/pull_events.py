#!/usr/bin/env python3
"""Test #165, step 2: when the companies of the old list filed news with the SEC (form 8-K), to the second, with its item numbers. Free, public domain. Run where sec.gov is reachable.

  python3 pull_events.py selftest
  SEC_CONTACT="name and address the SEC asks for" python3 pull_events.py --ciks cik_ticker.csv --cache DIR --out events.csv.gz

--ciks   cik_ticker.csv of github.com/janlukasschroeder/cik-mapping (e72e075), as in #145
--cache  one small file per company, so a stopped run carries on. About 1,850 companies, 4,000 requests, half an hour at most.

Only filings accepted from January 1, 2009 to February 28, 2017 are kept, so nothing from the unseen years can come in. The contact goes into the request header only and is never written.
A ticker can have changed hands. So a company counts only if the periods of its quarterly reports at the SEC match the quarter ends in quarter-ends.csv.gz.
"""
import argparse
import csv
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "https://data.sec.gov/submissions/"
SINCE, UNTIL = "2009-01-01", "2017-02-28"
DAY = np.timedelta64(1, "D")
WANT = ("form", "acceptanceDateTime", "filingDate", "reportDate", "items")


def fetch(url, agent):
    for wait in (5, 30, 120, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent, "Accept-Encoding": "gzip"}), timeout=120) as r:
                blob = r.read()
                return json.loads(gzip.decompress(blob) if blob[:2] == b"\x1f\x8b" else blob)
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return None
            if wait is None:
                raise SystemExit(f"stopped at {url}: HTTP {err.code}. Run again to carry on.")
        except OSError as err:
            if wait is None:
                raise SystemExit(f"stopped at {url}: {err}. Run again to carry on.")
        time.sleep(wait)


def filings(cik, get):
    """All filings of one company in our years, from the newest page and the older ones it points to."""
    top = get(f"CIK{int(cik):010d}.json")
    if top is None:
        return []
    pages = [top["filings"]["recent"]]
    for f in top["filings"].get("files", []):
        if f["filingTo"] >= SINCE and f["filingFrom"] <= UNTIL:
            pages.append(get(f["name"]))
    rows = [r for p in pages if p for r in zip(*(p[k] for k in WANT))]
    return [r for r in rows if r[0] in ("8-K", "10-Q", "10-K") and SINCE <= r[2] <= "2017-03-05"]


def same_company(rows, ends):
    """Share of the quarter ends we know, 2010 to 2016, that this company reported on."""
    ends = ends[(ends >= np.datetime64("2010-01-01")) & (ends <= np.datetime64("2016-09-30"))]
    said = np.array(sorted({r[3] for r in rows if r[0] in ("10-Q", "10-K") and r[3]}), "datetime64[D]")
    if not len(ends) or not len(said):
        return 0.0
    return float(np.mean([np.min(np.abs((said - e) / DAY)) <= 5 for e in ends]))


def new_york(table):
    """The files say when, but not in which zone. What is accepted after 17:30 New York time gets the next working day's date, so the reading that fits this rule is the right one."""
    raw = pd.to_datetime(table.accepted.str.slice(0, 19))
    ways = {"New York": raw, "UTC": raw.dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)}
    fits = {k: float(np.mean((t.dt.strftime("%Y-%m-%d") == table.filed) == (t.dt.hour * 60 + t.dt.minute <= 17 * 60 + 30))) for k, t in ways.items()}
    best = max(fits, key=fits.get)
    print("which clock do the files use?", {k: f"{v:.1%} of filings fit" for k, v in fits.items()}, "->", best)
    if fits[best] < 0.95:
        raise SystemExit("STOP: neither reading fits. Do not use the times. Write to Claude.")
    return ways[best]


def collect(names, numbers, ends, get, say=print):
    out, lost, wrong = [], [], []
    for k, name in enumerate(names):
        best = ([], 0.0)
        for cik in numbers.get(name, []):
            rows = filings(cik, get)
            best = max((rows, same_company(rows, ends.get(name, np.array([], "datetime64[D]")))), best, key=lambda x: x[1])
        if best[1] >= 0.6:
            out += [(name, *r) for r in best[0]]
        else:
            (wrong if best[0] else lost).append(name)
        if (k + 1) % 100 == 0:
            say(f"{k + 1} of {len(names)} companies", flush=True)
    t = pd.DataFrame(out, columns=["ticker", "form", "accepted", "filed", "report", "items"])
    say(f"{t.ticker.nunique()} companies found, {len(lost)} without filings at the SEC, {len(wrong)} left out because the periods do not match")
    t["accepted"] = new_york(t)
    t = t[(t.form == "8-K") & (t.accepted >= SINCE) & (t.accepted < pd.Timestamp(UNTIL) + pd.Timedelta(days=1))].sort_values(["ticker", "accepted"])
    return t[["ticker", "accepted", "items"]]


def selftest():
    r = np.random.default_rng(1)
    ends = np.array([np.datetime64("2009-12-31") + int(91.3 * k) * DAY for k in range(28)], "datetime64[D]")

    def company(utc, own):
        rows = []
        for e in own:
            t = pd.Timestamp(e + 27 * DAY) + pd.Timedelta(hours=int(r.choice([7, 16, 18])), minutes=5)
            while t.dayofweek > 4:
                t += pd.Timedelta(days=1)
            filed = t.normalize() if t.hour * 60 + t.minute <= 1050 else t.normalize() + pd.tseries.offsets.BDay(1)
            at = t.tz_localize("America/New_York").tz_convert("UTC").tz_localize(None) if utc else t
            for form, items in (("8-K", "2.02,9.01"), ("10-Q", ""), ("8-K", "5.02")):
                rows.append((form, at.strftime("%Y-%m-%dT%H:%M:%S.000Z"), filed.strftime("%Y-%m-%d"), str(e) if form == "10-Q" else "", items))
        page = lambda q: {k: [x[i] for x in q] for i, k in enumerate(WANT)}  # noqa: E731
        return page(rows[60:]), page(rows[:60])
    for utc in (True, False):
        files = {}
        for cik, own in ((1, ends), (2, ends + 40 * DAY), (3, ends)):              # 2 is another company with our ticker
            new, old = company(utc, own)
            files[f"CIK{cik:010d}.json"] = {"filings": {"recent": new, "files": [{"name": f"CIK{cik:010d}-submissions-001.json", "filingFrom": "2009-01-01", "filingTo": "2014-12-31"}]}}
            files[f"CIK{cik:010d}-submissions-001.json"] = old
        t = collect(["AAA", "BBB", "CCC", "DDD"], {"AAA": [2, 1], "BBB": [2], "CCC": [3]}, {k: ends for k in ("AAA", "BBB", "CCC", "DDD")}, files.get)
        assert set(t.ticker) == {"AAA", "CCC"} and len(t) == 2 * 2 * len(ends) and set(t.accepted.dt.hour) <= {7, 16, 18} and t.accepted.max() < pd.Timestamp("2017-03-01")
    print("self-test passed")


def main():
    if sys.argv[1:] == ["selftest"]:
        return selftest()
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--ciks", "--cache", "--out"):
        a.add_argument(k, required=True)
    x = a.parse_args()
    agent = os.environ.get("SEC_CONTACT")
    if not agent:
        raise SystemExit("set SEC_CONTACT: the SEC refuses requests without a contact")
    os.makedirs(x.cache, exist_ok=True)

    def get(name):
        path = os.path.join(x.cache, name + ".gz")
        if not os.path.exists(path):
            page = fetch(BASE + name, agent)
            time.sleep(0.13)                                                 # the SEC allows ten requests a second
            if page is not None:                                             # keep only what is needed
                small = lambda p: {k: p[k] for k in WANT}                    # noqa: E731
                page = {"filings": {"recent": small(page["filings"]["recent"]), "files": page["filings"].get("files", [])}} if "filings" in page else small(page)
            with gzip.open(path + ".part", "wt") as f:
                json.dump(page, f)
            os.replace(path + ".part", path)
        return json.load(gzip.open(path, "rt"))
    q = pd.read_csv(os.path.join(HERE, "quarter-ends.csv.gz"), parse_dates=["end"])
    ends = {str(n): g.end.to_numpy().astype("datetime64[D]") for n, g in q.groupby("symbol")}
    numbers = {}
    for r in csv.DictReader(open(x.ciks, encoding="utf-8", errors="replace"), delimiter="|"):
        numbers.setdefault(r["Ticker"], []).append(r["CIK"])
    t = collect(sorted(ends), numbers, ends, get)
    t.to_csv(x.out, index=False)
    y = t.accepted.dt.year
    print(f"{len(t)} filings in {x.out}. Results filings (item 2.02) by year:", t[t["items"].fillna("").str.contains("2.02", regex=False)].groupby(y).size().to_dict())


if __name__ == "__main__":
    main()
