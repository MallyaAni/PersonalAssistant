#!/usr/bin/env python3
"""Save Yahoo five-minute bars (last 60 days) and daily bars (last year), one gzipped file each. Run where Yahoo is reachable.

  python3 pull_bars.py --names names.txt --out DIR

Run it now: five-minute bars drop off Yahoo after 60 days and cannot be fetched again. Keep the raw files.
"""
import argparse
import gzip
import os
import time
import urllib.error
import urllib.parse
import urllib.request

KINDS = {"5m": "interval=5m&range=60d", "1d": "interval=1d&range=1y&events=div%2Csplits"}


def fetch(url):
    """The answer, or None when Yahoo no longer knows the name. Waits and tries again when Yahoo is busy."""
    for wait in (2, 10, 60, None):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
        except urllib.error.HTTPError as err:
            if err.code in (400, 404, 422):
                return None
            if wait is None:
                raise SystemExit(f"stopped: HTTP {err.code}. Run again to carry on.") from err
        except OSError as err:
            if wait is None:
                raise SystemExit(f"stopped: {err}. Run again to carry on.") from err
        time.sleep(wait)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--names", required=True)
    a.add_argument("--out", required=True)
    x = a.parse_args()
    os.makedirs(x.out, exist_ok=True)
    names, missing = [n for line in open(x.names) if not line.startswith("#") for n in line.split()], []
    for n in names:
        for kind, query in KINDS.items():
            path = f"{x.out}/{n}.{kind}.json.gz"
            if os.path.exists(path):
                continue
            body = fetch(f"https://query2.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(n.replace('.', '-'))}?{query}&includePrePost=false")
            if body is None:
                missing.append(n)
                break
            with gzip.open(path, "wb") as f:
                f.write(body)
            time.sleep(0.4)
    print(f"{len(names) - len(missing)} saved, {len(missing)} not on Yahoo: {' '.join(missing)}")


if __name__ == "__main__":
    main()
