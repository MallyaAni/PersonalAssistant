#!/usr/bin/env python3
"""Save Yahoo daily chart answers for the later dates, one gzipped file per ticker. Run where Yahoo is reachable.

  python3 pull_prices.py --names names.txt --out DIR
"""
import argparse
import gzip
import os
import time
import urllib.error
import urllib.parse
import urllib.request

a = argparse.ArgumentParser()
a.add_argument("--names", required=True)
a.add_argument("--out", required=True)
a = a.parse_args()
os.makedirs(a.out, exist_ok=True)
names, missing = open(a.names).read().split(), []
for t in names:
    path = f"{a.out}/{t}.json.gz"
    if os.path.exists(path):
        continue
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t.replace('.', '-'))}"
           "?interval=1d&period1=1467331200&period2=1798675200&includePrePost=false&events=div%2Csplits")      # July 2016 to end of 2026
    for wait in (2, 10, 60, None):
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
            with gzip.open(path, "wb") as f:
                f.write(body)
            break
        except urllib.error.HTTPError as err:
            if err.code in (400, 404, 422):
                missing.append(t)
                break
            if wait is None:
                raise SystemExit(f"stopped at {t}: HTTP {err.code}. Run again to carry on.")
            time.sleep(wait)
        except OSError as err:
            if wait is None:
                raise SystemExit(f"stopped at {t}: {err}. Run again to carry on.")
            time.sleep(wait)
    time.sleep(0.4)
print(f"{len(names) - len(missing)} saved, {len(missing)} not on Yahoo any more: {' '.join(missing)}")
