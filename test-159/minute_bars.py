#!/usr/bin/env python3
"""Five-minute bars since 2016 for Test #159, from Alpaca's market data service.

  python3 minute_bars.py selftest
  python3 minute_bars.py pull  --out DIR                        one file per stock and year; run it again to carry on
  python3 minute_bars.py build --raw DIR --out FILE.npz         whole sessions, 09:30 to 16:00 New York time
  python3 minute_bars.py check --data FILE.npz --log LOG.csv    logged VWAPs (date,time,ticker,vwap) against the rebuilt ones

pull reads the two keys of a free account from APCA_API_KEY_ID and APCA_API_SECRET_KEY. Never write them into a file here.
DIR and FILE must be outside this repo: the repo is public and the bars are for the account holder's own use.
"""
import argparse
import concurrent.futures
import datetime
import glob
import gzip
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-154"))
from samples import context  # noqa: E402

BARS, YEARS = 78, range(2016, 2027)
LISTS = {"board": "../test-145/graded_names.txt", "look": "../test-154/lookalikes.txt"}
FIELDS = ("o", "h", "l", "c", "v")
PER_MINUTE = 180                                                             # the free plan allows 200


def names_of(kind):
    return [n for line in open(os.path.join(HERE, LISTS[kind])) if not line.startswith("#") for n in line.split()]


def private(path):
    """Refuses any place inside a git folder."""
    p = os.path.realpath(path)
    while p != os.path.dirname(p):
        if os.path.exists(os.path.join(p, ".git")):
            raise SystemExit("choose a folder outside the repo: it is public and these bars are not for sharing")
        p = os.path.dirname(p)
    return path


# ---------------------------------------------------------------- download
class Service:
    def __init__(self, url, keys, per_minute=PER_MINUTE):
        self.url, self.keys, self.gap, self.next, self.lock = url, keys, 60 / per_minute, 0.0, threading.Lock()

    def turn(self):
        with self.lock:
            now = time.monotonic()
            self.next = max(self.next + self.gap, now)
            wait = self.next - now
        time.sleep(wait)

    def page(self, query):
        """One page of bars, or None when the service does not know the name."""
        for wait in (2, 10, 30, 60, 60, None):
            self.turn()
            try:
                ask = urllib.request.Request(f"{self.url}/v2/stocks/bars?{urllib.parse.urlencode(query)}", headers={
                    "APCA-API-KEY-ID": self.keys[0], "APCA-API-SECRET-KEY": self.keys[1], "Accept-Encoding": "gzip"})
                with urllib.request.urlopen(ask, timeout=90) as r:
                    body = r.read()
                    return json.loads(gzip.decompress(body) if r.headers.get("Content-Encoding") == "gzip" else body)
            except urllib.error.HTTPError as err:
                if err.code in (400, 404, 422):
                    return None
                if err.code in (401, 403):
                    raise SystemExit(f"refused (HTTP {err.code}): check the two keys") from None
                trouble = f"HTTP {err.code}"
            except (OSError, ValueError) as err:
                trouble = type(err).__name__
            if wait is None:
                raise SystemExit(f"stopped: {trouble}. Run again to carry on.")
            time.sleep(wait * self.gap * 3)                                  # short waits in the self-test, up to a minute for real
        return None

    def year(self, name, year, end):
        query = {"symbols": name, "timeframe": "5Min", "start": f"{year}-01-01", "end": min(f"{year}-12-31", end), "limit": 10000,
                 "adjustment": "split", "feed": "sip", "sort": "asc"}
        rows = []
        while True:
            answer = self.page(query)
            if answer is None:
                return None
            for bars in (answer.get("bars") or {}).values():
                rows += [(b["t"], *(b[f] for f in FIELDS)) for b in bars]
            if not answer.get("next_page_token"):
                break
            query["page_token"] = answer["next_page_token"]
        at = pd.to_datetime([r[0] for r in rows], utc=True).as_unit("s").asi8 if rows else np.zeros(0, "int64")
        return {"t": np.asarray(at, "int64"), **{f: np.array([r[i + 1] for r in rows], "float64") for i, f in enumerate(FIELDS)}}


def pull(service, out, names, years, end):
    os.makedirs(private(out), exist_ok=True)
    unknown = set()

    def one(job):
        name, year = job
        path = f"{out}/{name}-{year}.npz"
        if os.path.exists(path):
            return 0
        bars = service.year(name, year, end)
        if bars is None:
            unknown.add(name)
            return 0
        np.savez_compressed(path + ".part.npz", **bars)
        os.replace(path + ".part.npz", path)
        return len(bars["t"])

    jobs = [(n, y) for n in names for y in years if f"{y}-01-01" <= end]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        total = 0
        try:
            for i, got in enumerate(pool.map(one, jobs), 1):
                total += got
                if i % 200 == 0 or i == len(jobs):
                    print(f"{i} of {len(jobs)} files, {total:,} new bars", flush=True)
        except BaseException:                                                # refused keys or a dead line: stop at once, keep what is saved
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    print("not known to the service:", " ".join(sorted(unknown)) or "none")


# ---------------------------------------------------------------- whole sessions
def regular(raw, name):
    """That stock's bars between 09:30 and 16:00 New York time, or None."""
    parts = [np.load(f) for f in sorted(glob.glob(f"{raw}/{glob.escape(name)}-20[0-9][0-9].npz"))]
    if not parts or not sum(len(p["t"]) for p in parts):
        return None
    at = pd.DatetimeIndex(pd.to_datetime(np.concatenate([p["t"] for p in parts]), unit="s", utc=True)).tz_convert("America/New_York")
    f = pd.DataFrame({k: np.concatenate([p[k] for p in parts]) for k in FIELDS})
    f["day"] = at.tz_localize(None).normalize().to_numpy()
    f["bar"] = (at.hour * 60 + at.minute - 570).to_numpy() // 5
    f = f[(f.bar >= 0) & (f.bar < BARS)]
    return f.drop_duplicates(["day", "bar"]).sort_values(["day", "bar"], ignore_index=True)


def grid(f, days):
    """days x bars for one stock. A bar with no trade stays at the last price. A day without a 09:30 bar, or with fewer
    than 70 bars, is left out."""
    at = pd.Index(days).get_indexer(f["day"])
    keep = at >= 0
    i, k = at[keep], f["bar"].to_numpy()[keep]
    a = {c: np.full((len(days), BARS), np.nan) for c in FIELDS}
    for c in FIELDS:
        a[c][i, k] = f[c].to_numpy()[keep]
    seen = np.isfinite(a["c"])
    bad = ~seen[:, 0] | (seen.sum(axis=1) < 70)
    last = np.maximum.accumulate(np.where(seen, np.arange(BARS), 0), axis=1)
    held = np.take_along_axis(a["c"], last, axis=1)
    for c in ("o", "h", "l", "c"):
        a[c] = np.where(seen, a[c], held)
    a["v"] = np.where(seen, a["v"], 0.0)
    for c in FIELDS:
        a[c][bad] = np.nan
    return a


def build(raw, out, names, board):
    private(out)
    market = regular(raw, "QQQ")
    size = market.groupby("day").size()
    days = size.index[size == BARS].to_numpy()                               # half days and outages are left out
    frames, daily, have = {}, {}, []
    for n in names:
        f = market if n == "QQQ" else regular(raw, n)
        if f is None:
            continue
        have.append(n)
        frames[n] = grid(f, days)
        g = f.groupby("day")
        daily[n] = pd.DataFrame({"h": g["h"].max(), "l": g["l"].min(), "c": g["c"].last(), "v": g["v"].sum()})
    table = lambda c: pd.DataFrame({n: daily[n][c] for n in have}).sort_index()                       # noqa: E731
    high, low, close, volume = (table(c) for c in ("h", "l", "c", "v"))
    s = {long: np.stack([frames[n][c] for n in have], axis=2) for long, c in
         (("open", "o"), ("high", "h"), ("low", "l"), ("close", "c"), ("volume", "v"))}
    s.update(context(high, low, close, close.pct_change(fill_method=None), pd.DatetimeIndex(days)))
    dollars = (close * volume).rolling(20, min_periods=15).median().shift(1).reindex(days).to_numpy(float)
    s["atr"] = np.where(dollars >= 20e6, s["atr"], np.nan)                   # at least 20 million dollars a day
    np.savez_compressed(out, days=np.array([str(d)[:10] for d in days]), names=np.array(have), board=np.isin(have, board),
                        **{k: (v if v.dtype == bool else v.astype("float32")) for k, v in s.items()})
    print(f"{len(days)} whole sessions, {str(days[0])[:10]} to {str(days[-1])[:10]}, {len(have)} names, "
          f"{int(np.isfinite(s['atr']).sum()):,} stock-days with a typical range")


def check(data, log):
    """How far logged VWAPs are from the VWAP rebuilt at the last finished five-minute bar."""
    from when_to_buy import lines
    z = np.load(data)
    row, col = {d: i for i, d in enumerate(z["days"])}, {n: i for i, n in enumerate(z["names"])}
    x = pd.read_csv(log, dtype={"date": str, "time": str})
    x = x[x.date.isin(row) & x.ticker.isin(col)]
    used = sorted({row[d] for d in x.date})
    s = {k: z[k][used] for k in ("open", "high", "low", "close", "volume")}
    vwap, _ = lines(s)
    off = []
    for r in x.itertuples():
        hour, minute = (int(v) for v in r.time.split(":")[:2])
        k = (hour * 60 + minute - 570) // 5 - 1
        if 0 <= k < BARS:
            off.append(abs(r.vwap / vwap[used.index(row[r.date]), k, col[r.ticker]] - 1))
    off = 100 * np.array(off)
    off = off[np.isfinite(off)]
    print(f"{len(off)} logged VWAPs compared; median difference {np.median(off):.3f}%, within 0.10%: {np.mean(off <= 0.10):.0%}")


# ---------------------------------------------------------------- self-test against a pretend service that stumbles
def selftest():
    import http.server
    import tempfile
    r = np.random.default_rng(3)
    names, days = ["QQQ", "AAA", "BBB"], [d for d in pd.bdate_range("2016-02-22", "2016-04-15")]
    truth, wire = {}, {n: [] for n in names}
    for n in names:
        p = 100.0
        for i, d in enumerate(days):
            total = 42 if i == 30 else BARS                                  # one half day
            open_ = pd.Timestamp(d.date()).tz_localize("America/New_York") + pd.Timedelta(minutes=570)
            for k in range(-3, total + 2):                                   # with some trades before the open and after the close
                bar = [p, p * 1.01, p * 0.99, p * (1 + r.normal(0, 0.002)), float(r.integers(200_000, 400_000))]
                p = bar[3]
                skip = n == "BBB" and i == 25 and k == 10 or n == "AAA" and i == 28 and k == 0
                if not skip:
                    at = (open_ + pd.Timedelta(minutes=5 * k)).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
                    wire[n].append(dict(zip(("t", *FIELDS), (at, *bar), strict=True)))
                if 0 <= k < total:
                    truth[n, i, k] = bar
    calls = []

    class Pretend(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            calls.append(q["symbols"])
            if len(calls) in (2, 5):
                self.send_error(429 if len(calls) == 2 else 500)
                return
            if q["symbols"] == "GONE":
                self.send_error(400)
                return
            assert self.headers["APCA-API-KEY-ID"] == "a" and q["adjustment"] == "split" and q["feed"] == "sip" and q["timeframe"] == "5Min"
            have = [b for b in wire[q["symbols"]] if q["start"] <= b["t"][:10] <= q["end"]]
            begin = int(q.get("page_token", 0))
            more = begin + 1000 < len(have)
            body = gzip.compress(json.dumps({"bars": {q["symbols"]: have[begin:begin + 1000]} if have else {},
                                             "next_page_token": str(begin + 1000) if more else None}).encode())
            self.send_response(200)
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pretend)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory() as tmp:
        service = Service(f"http://127.0.0.1:{server.server_port}", ("a", "b"), per_minute=6000)
        pull(service, f"{tmp}/raw", [*names, "GONE"], (2016, 2017), "2016-12-31")
        before = len(calls)
        pull(service, f"{tmp}/raw", names, (2016,), "2016-12-31")
        assert len(calls) == before, "a finished file was fetched again"
        build(f"{tmp}/raw", f"{tmp}/all.npz", names, ["AAA"])
        z = np.load(f"{tmp}/all.npz")
        whole = [i for i in range(len(days)) if i != 30]
        assert list(z["days"]) == [str(days[i].date()) for i in whole]
        for j, n in enumerate(z["names"]):
            for row, i in enumerate(whole):
                got = np.stack([z[c][row, :, j] for c in ("open", "high", "low", "close", "volume")], axis=1)
                want = np.array([truth[n, i, k] for k in range(BARS)])
                if n == "AAA" and i == 28:
                    assert np.isnan(got).all()                               # no 09:30 bar: the day is not used
                    continue
                if n == "BBB" and i == 25:
                    want[10] = [want[9][3]] * 4 + [0]                        # no trade: price stays, no volume
                assert np.allclose(got, want, rtol=1e-6), (n, i)
        assert np.isfinite(z["atr"][-1]).all() and list(z["board"]) == [False, True, False]
        log = f"{tmp}/log.csv"
        v = np.cumsum((z["high"] + z["low"] + z["close"])[-1, :, 1] / 3 * z["volume"][-1, :, 1]) / np.cumsum(z["volume"][-1, :, 1])
        pd.DataFrame({"date": [z["days"][-1]] * 2, "time": ["10:02", "13:31"], "ticker": "AAA", "vwap": [v[5], v[47]]}).to_csv(log, index=False)
        check(f"{tmp}/all.npz", log)
    server.shutdown()
    try:
        private(HERE)
        raise AssertionError("a folder inside the repo was accepted")
    except SystemExit:
        pass
    print("downloader and builder: pages, stumbles, half day, silent bars and the New York clock (summer time included) all right")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("what", choices=["selftest", "pull", "build", "check"])
    for k in ("--out", "--raw", "--data", "--log"):
        a.add_argument(k)
    a.add_argument("--url", default="https://data.alpaca.markets")
    x = a.parse_args()
    names = ["QQQ", *dict.fromkeys([*names_of("board"), *names_of("look")])]
    if x.what == "selftest":
        selftest()
    elif x.what == "pull":
        keys = [os.environ.get(k) for k in ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY")]
        if not all(keys):
            raise SystemExit("set APCA_API_KEY_ID and APCA_API_SECRET_KEY first")
        yesterday = (datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        pull(Service(x.url, keys), x.out, names, YEARS, yesterday)
    elif x.what == "build":
        build(x.raw, x.out, names, names_of("board"))
    else:
        check(x.data, x.log)


if __name__ == "__main__":
    main()
