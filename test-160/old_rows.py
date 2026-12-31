#!/usr/bin/env python3
"""Test #160: the old years, 2011 to February 2017, in the same form as the later ones. Companies the system never graded. Those that
disappeared from March 2015 on are included, earlier ones are missing.

  python3 old_rows.py --archive DIR --sic cik_ticker.csv --bars bars-2010-2017.npz --vix vix-daily.csv --out rows-old

Figures and prices: the public archive of Test #145 (build_archive.py says where). Bars: the same archive as saved for Test #155."""
import argparse
import os
import pickle

import grade_model as gm
import numpy as np
import pandas as pd

import build_archive as b
import figures as fg


def table(reports, K, snaps):
    """The archive's filings. Its share counts come from net income over earnings per share, split-free (Test #145)."""
    r = reports[reports.symbol.isin(K.columns)]
    n = lambda c: pd.to_numeric(r[c], errors="coerce")                       # noqa: E731
    d = pd.DataFrame(dict(symbol=r.symbol, end=r.end, known=r.known, annual=r.doc_type.eq("10-K"), rev=r.revenues, oi=r.op_income, ni=r.net_income, assets=r.assets, cfo=n("cf_op"), cfi=n("cf_inv"),
                          cff=n("cf_fin"), equity=n("equity"), money=n("cash"), ca=n("cur_assets"), cl=n("cur_liab")))
    s = snaps.drop_duplicates(["symbol", "end", "known"])[["symbol", "end", "known", "shares", "share_growth"]]
    return fg.figures(d).merge(s, on=["symbol", "end", "known"], how="left").rename(columns={"share_growth": "shares_up"})


def main():
    a = argparse.ArgumentParser()
    for k in ("--archive", "--sic", "--bars", "--vix", "--out"):
        a.add_argument(k, required=True)
    a.add_argument("--cache")
    x = a.parse_args()
    if x.cache and os.path.exists(x.cache):
        reports, P, L, m, snaps, firms, banned = pickle.load(open(x.cache, "rb"))
        reports = b.read_reports(x.archive)
    else:
        reports = b.read_reports(x.archive)
        P, L, m, snaps, firms, banned = b.prepare(b.read_prices(x.archive, set(reports.symbol)), reports, x.sic)
    w = gm.bare(gm.pm.load(x.bars, x.vix))
    level = (P["C"] * P["K"]).ffill(limit=5)                                 # split-free price, the units of the share counts
    level.index = level.index.strftime("%Y-%m-%d")
    closes = level.reindex(index=w["days"], columns=w["names"]).to_numpy(float)
    r = gm.ranked_rows(w, table(reports, P["K"], snaps), firms.sic, closes, "2011-08-15", "2017-03-01")
    n = pd.Series(r["i"]).value_counts()
    print(f"{len(r['i'])} rows, {len(n)} dates, {int(n.min())} to {int(n.max())} names; share of figures present", {k: round(float(v), 2) for k, v in zip(fg.INPUTS, np.isfinite(r["ranks"]).mean(axis=0))})
    packed = gm.pack(r)
    q = gm.prepare(w, dict(packed))
    dates, at = np.unique(q["made"], return_inverse=True)
    first = np.array([np.argmax(at == k) for k in range(len(dates))])
    gm.save_rows(x.out, dict(ranks=packed["ranks"], y=np.round(np.nan_to_num(q["y"]) * 2e4).astype("int16"), at=at.astype("int16"), made=dates, done=q["done"][first], state=q["state"][first],
                             value_vote=packed["value_vote"], fund_vote=packed["fund_vote"], cheap=packed["cheap"], board=packed["board"], i=packed["i"], name=packed["name"], size=packed["size"], sector=packed["sector"]))
    late = q["made"] >= "2016-12-01"                                         # for the check of the new source against this one: places only, no return
    np.savez_compressed(os.path.join(os.path.dirname(os.path.abspath(x.out)), "winter.npz"), day=q["made"][late], ticker=w["names"][packed["name"][late]], ranks=packed["ranks"][late])


if __name__ == "__main__":
    main()
