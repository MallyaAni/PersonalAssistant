#!/usr/bin/env python3
"""Test #162: how the three frozen data files were made. Kept as a record; nobody has to run it again.

  python3 pack_data.py --rdatasets rdatasets-0.2.10-py3-none-any.whl --arch arch-9.0.0-*.whl --archive bars-old.npz --board ../test-160/board-returns.npz

old-market.csv.gz   1885 to 1998, daily: return of the US market above Treasury bills, and the index level the average is taken of.
                    Dow Jones Industrials to 1949, S&P 500 from 1950 (both from the public package rdatasets). From July 1926 each month is stretched to the
                    total return of all US shares above bills, with dividends (Fama and French, in the public package arch). Before that prices alone.
qqq.csv.gz          March 1999 to December 2026, daily: return of QQQ. The archive of Test #155 to July 1, 2016, Yahoo with dividends after that.
                    The archive leaves dividends out. From February 12, 2010 they are put back as the same small amount each day, sized so that
                    holding QQQ to November 27, 2026 gives the +1,621.2% published for Test #83. Before 2010 they were about 0.4% a year or nothing and
                    stay out, for the rule and for holding alike. The archive has no April 1, 2010: the two-day move is booked on April 5.
                    From January 3, 2003 to May 28, 2004 the archive shows QQQ one trading day late (a repeated day in front, seen against the Nasdaq
                    index in the package arch). Those returns are moved back one day. 78 of its 1,345 other names have the same fault.
bills.csv           3-month Treasury bill rate by month, 1999 to November 2026 (Federal Reserve, series TB3MS at FRED). Typed from the public page.
"""
import argparse
import gzip
import bz2
import io
import lzma
import pickle
import zipfile
import zlib

import numpy as np
import pandas as pd

END = "1998-12-31"


class Plain(pickle.Unpickler):
    """The package stores its tables as pickles. Only plain pandas and numpy building blocks may load."""
    def find_class(self, module, name):
        if module.split(".")[0] not in ("numpy", "pandas") and (module, name) != ("builtins", "slice"):
            raise pickle.UnpicklingError(f"refused {module}.{name}")
        return super().find_class(module, name)


def table(wheel, name):
    raw = zipfile.ZipFile(wheel).read(f"rdatasets/_data/{name}.pkl.compress")
    for unpack in (zlib.decompress, gzip.decompress, bz2.decompress, lzma.decompress):
        try:
            return Plain(io.BytesIO(unpack(raw))).load()
        except (zlib.error, OSError, EOFError, lzma.LZMAError):
            continue
    raise SystemExit(f"cannot read {name}")


def main():
    a = argparse.ArgumentParser()
    for k in ("--rdatasets", "--arch", "--archive", "--board"):
        a.add_argument(k, required=True)
    x = a.parse_args()
    d = table(x.rdatasets, "stevedata/DJIA")
    dow = pd.Series(d.value.to_numpy(float), pd.to_datetime(d.date.astype(str))).sort_index()[:END].dropna()
    s = table(x.rdatasets, "openintro/sp500_1950_2018")
    sp = pd.Series(s["Close"].to_numpy(float), pd.to_datetime(s["Date"].astype(str))).sort_index()[:END]
    first = dow[:"1949-12-31"]
    level = pd.concat([first, sp * first.iloc[-1] / 16.79])                   # the S&P 500 closed 1949 at 16.79
    move = level.pct_change().dropna()
    f = pd.read_csv(io.BytesIO(gzip.decompress(zipfile.ZipFile(x.arch).read("arch/data/frenchdata/frenchdata.csv.gz"))))
    f.index = pd.PeriodIndex(f.Date.astype(str), freq="M")
    whole = f["Mkt-RF"][:END[:7]] / 100
    m = move.index.to_period("M")
    month = (1 + move).groupby(m).prod() - 1
    print("months both cover: %d, agreement %.3f" % (len(whole), np.corrcoef(month.reindex(whole.index), whole)[0, 1]))
    gap = ((whole - month.reindex(whole.index)) / move.groupby(m).size().reindex(whole.index)).reindex(m).fillna(0).to_numpy()
    old = pd.DataFrame({"above_bills": (move + gap).round(6), "level": level.reindex(move.index).round(3)})
    old.to_csv("old-market.csv.gz", index_label="day", compression={"method": "gzip", "mtime": 1})
    print("old-market.csv.gz", len(old), old.index[0].date(), old.index[-1].date())

    z, board = np.load(x.archive), np.load(x.board)
    j, days = list(z["names"].astype(str)).index("QQQ"), z["days"].astype(str)
    early, close = pd.Series(z["total"][:, j].astype(float), days), pd.Series(z["c"][:, j].astype(float), days)
    early["2010-04-05"] = close["2010-04-05"] / close["2010-03-31"] - 1
    early["2010-04-01"] = 0.0
    early = early.sort_index().dropna()
    a, b = early.index.get_loc("2003-01-03"), early.index.get_loc("2004-05-28")
    early.iloc[a:b], early.iloc[b] = early.iloc[a + 1:b + 1].to_numpy(), 0.0
    late = pd.Series(board["board_return"][:, list(board["board"].astype(str)).index("QQQ")].astype(float), board["days"].astype(str)).dropna()
    both = early.index.intersection(late.index)
    print("QQQ, days both sources cover: %d, agreement %.5f, largest gap %.5f, sum of gaps %.5f" % (len(both), np.corrcoef(early[both], late[both])[0, 1], (early[both] - late[both]).abs().max(), (early[both] - late[both]).sum()))
    q = pd.concat([early[:"2016-07-01"], late["2016-07-05":]])
    span, known = q["2010-02-12":"2026-11-27"], 17.212                        # +1,621.2%, desk/tqqq-gate-test-83-2026-11-28.md, line 42
    some = len(q["2010-02-12":"2016-07-01"])
    daily = (known / float((1 + span).prod())) ** (1 / some) - 1
    print("days in that span: %d (published: 4224). Dividends put back: %.2f%% a year" % (len(span), 100 * 252 * daily))
    q["2010-02-12":"2016-07-01"] = (1 + q["2010-02-12":"2016-07-01"]) * (1 + daily) - 1
    q = q.round(6)
    print("holding, February 12, 2010 to November 27, 2026: %+.1f%%" % (100 * ((1 + q["2010-02-12":"2026-11-27"]).prod() - 1)))
    n = pd.read_csv(io.BytesIO(gzip.decompress(zipfile.ZipFile(x.arch).read("arch/data/nasdaq/nasdaq.csv.gz"))))
    n = pd.Series(n["Close"].to_numpy(float), pd.to_datetime(n.Date).dt.strftime("%Y-%m-%d")).pct_change().dropna()
    n = n["1999-03-11":]
    print("days of the Nasdaq calendar to 2018 missing in QQQ:", [d for d in n.index if d not in q.index], "| agreement by year:", {y: round(float(q.reindex(n.index)[n.index.str[:4] == y].corr(n[n.index.str[:4] == y])), 2) for y in sorted(set(n.index.str[:4]))})
    q.to_csv("qqq.csv.gz", index_label="day", header=["total"], compression={"method": "gzip", "mtime": 1})
    print("qqq.csv.gz", len(q), q.index[0], q.index[-1], "longest gap in calendar days", int(pd.Series(pd.to_datetime(q.index)).diff().dt.days.max()))
    print("largest daily moves", q.abs().sort_values(ascending=False).head(6).to_dict())


if __name__ == "__main__":
    main()
