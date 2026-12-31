#!/usr/bin/env python3
"""Test #165, step 2: FINRA's free daily short-sale volume files, November 2009 to February 2017, cut down to the companies of the old list. Run where cdn.finra.org is reachable.

  python3 pull_shorts.py selftest
  python3 pull_shorts.py --bars bars.npz --cache DIR --out shorts.npz

They hold trades away from the exchanges only, reported to one of FINRA's facilities and posted by 6 pm the same day. Whether the files before August 2018 are still offered is not certain: the first
request settles it, and the program says so. About 1,830 sessions with two files each, 600 MB to read, a few MB to keep. A stopped run carries on.
FINRA offers the data for non-commercial use: keep the files and shorts.npz out of the public repository. Results may go in.
"""
import argparse
import os
import sys
import time
import urllib.error
import urllib.request

import numpy as np

BASE = "https://cdn.finra.org/equity/regsho/daily/"
PLACES = ("FNSQ", "FNYX", "FNRA")                                            # Nasdaq's facility, the NYSE's, and FINRA's own display facility, which is often empty
SINCE, UNTIL = "2009-11-02", "2017-02-28"


def fetch(name):
    for wait in (5, 30, 120, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + name, headers={"User-Agent": "Mozilla/5.0 (personal research)"}), timeout=120) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as err:
            if err.code in (403, 404):                                       # what this address answers when a file does not exist
                return None
            if wait is None:
                raise SystemExit(f"stopped at {name}: HTTP {err.code}. Run again to carry on.")
        except OSError as err:
            if wait is None:
                raise SystemExit(f"stopped at {name}: {err}. Run again to carry on.")
        time.sleep(wait)


def read(text, at, day):
    """Short and total volume of our companies in one file. Columns by their names, because the early files had fewer."""
    lines = text.split("\n")
    head = [h.strip().lower() for h in lines[0].split("|")]
    if not {"date", "symbol", "shortvolume", "totalvolume"} <= set(head):
        raise SystemExit(f"STOP: a file of {day} starts with {lines[0][:80]!r}. The layout is not the known one. Write to Claude.")
    d, s, a, b = (head.index(k) for k in ("date", "symbol", "shortvolume", "totalvolume"))
    short, total = np.zeros(len(at)), np.zeros(len(at))
    for line in lines[1:]:
        c = line.strip().split("|")
        if len(c) == len(head) and c[s] in at:
            if c[d].replace("-", "") != day.replace("-", ""):
                raise SystemExit(f"STOP: a file of {day} holds the date {c[d]}. Write to Claude.")
            short[at[c[s]]] += float(c[a])
            total[at[c[s]]] += float(c[b])
    if (short > total * 1.0001).any():
        raise SystemExit(f"STOP: a file of {day} has more short than total volume. Write to Claude.")
    return short, total


def collect(days, names, get, cache=None, pause=0.0, say=print):
    at, out, files, none = {str(n): k for k, n in enumerate(names)}, [], np.zeros(len(days), int), 0
    for k, day in enumerate(days):
        path = cache and os.path.join(cache, f"{day}.npz")
        if path and os.path.exists(path):
            z = np.load(path)
            short, total, files[k] = z["short"].astype(float), z["total"].astype(float), int(z["files"])
        else:
            short, total = np.zeros(len(names)), np.zeros(len(names))
            for p in PLACES:
                text = get(f"{p}shvol{day.replace('-', '')}.txt")
                time.sleep(pause)
                if text and "|" in text[:200]:
                    a, b = read(text, at, day)
                    short, total, files[k] = short + a, total + b, files[k] + 1
            if path:
                np.savez_compressed(path + ".part.npz", short=short.astype("float32"), total=total.astype("float32"), files=files[k])
                os.replace(path + ".part.npz", path)
        out.append((short, total))
        none += files[k] == 0
        if k == 9 and none == 10:
            raise SystemExit("STOP: none of the first ten sessions has a file. FINRA no longer offers the old ones here, so this source starts in August 2018 and cannot be learned from. That is an answer: write it down.")
        if (k + 1) % 200 == 0:
            say(f"{k + 1} of {len(days)} sessions, {none} without a file", flush=True)
    return np.array([o[0] for o in out]), np.array([o[1] for o in out]), files


def selftest():
    days, names = ["2012-01-03", "2012-01-04", "2012-01-05"], np.array(["AAA", "BBB", "CCC"])
    files = {"FNSQshvol20120103.txt": "Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market\r\n20120103|AAA|100|0|300|Q\r\n20120103|ZZZ|5|0|9|Q\r\n2\r\n",
             "FNYXshvol20120103.txt": "Date|Symbol|ShortVolume|TotalVolume|Market\n20120103|AAA|50|100|N\n20120103|BBB|0|10|N\n", "FNSQshvol20120105.txt": "Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market\n20120105|CCC|7|1|7|Q\n1\n"}
    short, total, there = collect(days, names, files.get)
    assert short.tolist() == [[150, 0, 0], [0, 0, 0], [0, 0, 7]] and total.tolist() == [[400, 10, 0], [0, 0, 0], [0, 0, 7]] and there.tolist() == [2, 0, 1]
    for bad in ("Date|Ticker|Short\n1|2|3\n", "Date|Symbol|ShortVolume|TotalVolume|Market\n20120104|AAA|1|2|N\n", "Date|Symbol|ShortVolume|TotalVolume|Market\n20120103|AAA|3|2|N\n"):
        try:
            collect(days[:1], names, {"FNSQshvol20120103.txt": bad}.get)
        except SystemExit as err:
            assert "STOP" in str(err)
        else:
            raise AssertionError("a wrong file went through")
    try:
        collect([f"2012-02-{d:02d}" for d in range(1, 15)], names, {}.get)
    except SystemExit as err:
        assert "none of the first ten" in str(err)
    else:
        raise AssertionError("missing files went unnoticed")
    print("self-test passed")


def main():
    if sys.argv[1:] == ["selftest"]:
        return selftest()
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--bars", "--cache", "--out"):
        a.add_argument(k, required=True)
    x = a.parse_args()
    os.makedirs(x.cache, exist_ok=True)
    z = np.load(x.bars)
    names, days = z["names"].astype(str), [d for d in z["days"].astype(str) if SINCE <= d <= UNTIL]
    short, total, files = collect(days, names, fetch, x.cache, pause=0.1)
    np.savez_compressed(x.out, days=np.array(days), names=names, short=short.astype("float32"), total=total.astype("float32"), files=files)
    have = total.sum(axis=1) > 0
    print(f"{have.sum()} of {len(days)} sessions have data, first {days[int(np.argmax(have))] if have.any() else 'none'}; short share of all volume {short.sum() / max(1, total.sum()):.0%}")


if __name__ == "__main__":
    main()
