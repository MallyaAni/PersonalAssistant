#!/usr/bin/env python3
"""Test #166: the value score of every company on every day, exactly as the live formula ranks it, from what was public at that close. Reads no return after the day.

  python3 panel.py old --archive pystock-data --sic cik_ticker.csv --out value-old.npz
        never-graded companies, August 2011 to February 2017, from the public archive of #145 and #151. About 10 minutes
  python3 panel.py later --filings filings.csv.gz --closes closes.npz --ciks ciks-used.csv --out value-later.npz
        never-graded companies, April 2017 to December 2026, from the files prepare.sh of #160 left on Buddy's machine. Only needed for the daily version of the later years
  python3 panel.py opens --archive pystock-data --bars bars.npz --out opens.npz
        raw opening prices for the sessions and companies of the price file. Only for the version "bought at the next open"

Stored for each session and company: the value percentile (0 to 100, the vote turns up at 70), the fundamentals vote, and the quarter the figures come from.
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("test-151", "test-145", "test-160", "test-158", "test-155")]
import build_archive as b  # noqa: E402
import grade_changes as gc  # noqa: E402

FIRST, LAST = "2011-08-15", "2017-02-28"


def store(out, days, names, rows):
    at = {n: k for k, n in enumerate(names)}
    P, F, E = np.full((len(days), len(names)), np.nan, "float32"), np.full((len(days), len(names)), -9, "int8"), np.zeros((len(days), len(names)), "int32")
    for t, (tickers, pct, fund, end) in rows.items():
        k = np.array([at[x] for x in tickers])
        P[t, k], F[t, k], E[t, k] = pct, fund, end
    np.savez_compressed(out, days=np.array(days), names=np.array(names), value=P, fund=F, quarter=E)
    print(out, P.shape, "companies a day, middle", int(np.median([np.isfinite(P[t]).sum() for t in rows])))


def old(archive, sic_file, out):
    reports = b.read_reports(archive)
    world = b.prepare(b.read_prices(archive, set(reports.symbol)), reports, sic_file)
    P, _, _, snaps, _, _ = world
    qs, index, rows = gc.quarters(reports), P["C"].index, {}
    days = [d.strftime("%Y-%m-%d") for d in index]
    for t in range(len(days) - 1):                                           # what letters_at(t + 1) of #151 does, keeping the percentile instead of the vote alone
        if not FIRST <= days[t] <= LAST:
            continue
        d, day = b.signals_at(t + 1, *world), index[t]
        s = snaps[(snaps.known <= day) & snaps.symbol.isin(d.index)].sort_values(["symbol", "end", "known"], kind="stable")
        s = s.drop_duplicates("symbol", keep="last").set_index("symbol").reindex(d.index)
        rev = s.rev.where((s.basis >= day - pd.Timedelta(days=460)) & (s.rev > 0))
        score = gc.value_score(d["size"] - np.log(rev), d["size"], d.sic)
        fund = gc.stance(gc.fund_score(qs, day, d.index))
        end = s.end.fillna(pd.Timestamp(0)).to_numpy().astype("datetime64[D]").astype("int32")
        rows[t] = (list(d.index), 100 * gc.pct(score).to_numpy(float), fund.to_numpy(), end)
        if len(rows) % 200 == 0:
            print(len(rows), "sessions", flush=True)
    keep = sorted({x for r in rows.values() for x in r[0]})
    store(out, days, keep, rows)


def later(filings, closes, ciks, out):
    import figures as fg
    import grade_model as gm
    at = lambda *p: os.path.join(HERE, "..", *p)                             # noqa: E731
    w = gm.later_world(at("test-153", "later-prices.npz"), None, at("test-160", "vix.csv"))
    c = np.load(closes)
    table = pd.DataFrame(c["close"], c["days"].astype(str), c["names"].astype(str)).reindex(index=w["days"], columns=w["names"]).to_numpy(float)
    splits = {}
    for t, day, ratio in zip(c["split_name"].astype(str), c["split_day"].astype(str), c["split_ratio"]):
        splits.setdefault(str(t), []).append((pd.Timestamp(str(day)), float(ratio)))
    d = fg.from_sec(filings, ciks)
    F, sic = gm.raw_table(d[d.symbol.isin(w["names"])], splits)
    rows = {}
    for i in range(int(np.searchsorted(w["days"], "2017-04-03")), len(w["days"])):      # the votes of ranked_rows() in #160, every day instead of every week
        n = np.where(w["on"][i] & np.isfinite(w["x"]["swing"][i]) & np.isfinite(table[i]))[0]
        k = fg.latest(F, pd.Timestamp(str(w["days"][i])), w["names"][n])
        cap = table[i][n] * k.shares.to_numpy(float)
        size = pd.Series(np.log(np.where(cap > 0, cap, np.nan)), k.index)
        code = sic.reindex(k.index).fillna("9999")
        score = gc.value_score(size - np.log(k.sales.where(k.sales > 0)), size, code)
        grow = pd.concat([gc.pct(k[g]) for g in ("g_quarter", "g_last", "accel")], axis=1)
        fund = gc.stance(grow.mean(axis=1).where(grow.notna().sum(axis=1) >= 2))
        end = pd.to_datetime(k["end"]).fillna(pd.Timestamp(0)).to_numpy().astype("datetime64[D]").astype("int32") if "end" in k else np.zeros(len(k), "int32")
        rows[i] = (list(w["names"][n]), 100 * gc.pct(score).to_numpy(float), fund.to_numpy(), end)
        if len(rows) % 200 == 0:
            print(len(rows), "sessions", flush=True)
    store(out, list(w["days"]), list(w["names"]), rows)


def opens(archive, bars, out):
    sys.path.insert(0, os.path.join(HERE, "..", "test-152"))
    import entries
    z = np.load(bars)
    close = pd.DataFrame(z["c"], index=pd.to_datetime(z["days"].astype(str)), columns=z["names"].astype(str))
    first = entries.read_ohl(archive, close)[0].astype("float32")
    np.savez_compressed(out, o=first, c=z["c"])
    print(out, first.shape, f"an opening price for {100 * np.isfinite(first)[np.isfinite(z['c'])].mean():.1f}% of the closes")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=["old", "later", "opens"])
    for k in ("--archive", "--sic", "--filings", "--closes", "--ciks", "--bars", "--out"):
        a.add_argument(k)
    x = a.parse_args()
    {"old": lambda: old(x.archive, x.sic, x.out), "later": lambda: later(x.filings, x.closes, x.ciks, x.out), "opens": lambda: opens(x.archive, x.bars, x.out)}[x.what]()
