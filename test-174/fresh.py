#!/usr/bin/env python3
"""Test #174: do the pieces hold on companies nobody here has looked at? Smaller US companies, 2011 to 2017, with the ones that failed, exact figures.

  python3 fresh.py bars --archive pystock-data --out bars-fresh.npz
  python3 fresh.py rows --archive pystock-data --sic cik_ticker.csv --bars bars-fresh.npz --out rows-fresh            also prints how many companies there are and what is known of them. No return is joined
  python3 fresh.py run  --archive pystock-data --sic cik_ticker.csv --bars bars-fresh.npz --rows rows-fresh --out DIR        once

Pieces come unchanged from ../test-171 (per share) and ../test-172 (business). Rules and bars: ../test-174-registration.md. Nothing about charts is read here: these companies are kept clean for the technical piece.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-172"))
import business as b4  # noqa: E402

p, s, f, fg, gm, place, zero = b4.p, b4.s, b4.f, b4.fg, b4.gm, b4.place, b4.p.zero
pm = s.pm
LOW, HIGH, PRICE, COST = 2e6, 20e6, 5.0, 0.25                                # dollars traded a day: below the main list, above what cannot be traded. Cost in percent a side, two and a half times the main list's
PIECE_1 = {k: getattr(p, k) for k in ("LEVEL", "TREND", "SPEED", "DROPPED", "SCORES")}
SCORES = ("piece 1, per share", "piece 4, business", "pieces 1 and 4")
main_world = pm.world


def band(c, v):
    """The list of each day: traded for 2 to 20 million dollars a day, price of 5 dollars or more, half a year of history. Known at that close."""
    with np.errstate(all="ignore"):
        d = pm.roll(c * v, 20, "median", 15)
        return (d >= LOW) & (d < HIGH) & (c >= PRICE) & (pm.roll(np.isfinite(c).astype(float), 120, "sum", 100) >= 100)


def fresh_world(z, vix):
    """pick_model.world with the smaller companies as its list."""
    w = main_world(z, vix)
    on, R = band(z["c"].astype(float), z["v"].astype(float)), w["R"]
    before = np.vstack([np.zeros((1, on.shape[1]), bool), on[:-1]]) & np.isfinite(R)
    n = before.sum(axis=1)
    market = np.cumsum(np.log1p(np.where(n >= 50, np.where(before, np.clip(np.nan_to_num(R), -0.95, 5), 0).sum(axis=1) / np.maximum(n, 1), 0.0)))
    return dict(w, on=on, market=market - pd.Series(market).rolling(200).mean().to_numpy())


def make_bars(a):
    import build_archive as b
    import worlds
    P = b.read_prices(a.archive, set(b.read_reports(a.archive).symbol))
    on = band(P["C"].to_numpy(float), P["V"].to_numpy(float))
    names = list(P["C"].columns[on.any(axis=0)])
    R, _ = worlds.clean(P["R"][names].to_numpy(float))
    np.savez_compressed(a.out, days=P["C"].index.strftime("%Y-%m-%d").to_numpy().astype("<U10"), names=np.array(names), symbol=np.array(names), lookalike=np.zeros(len(names), bool), total=R.astype("float32"),
                        c=P["C"][names].to_numpy("float32"), v=P["V"][names].to_numpy("float32"))
    print(len(names), "companies")


def make_rows(a):
    pm.world = fresh_world
    f.make_rows(a.archive, a.sic, a.bars, a.out)
    q, z = gm.load_rows(a.out), np.load(a.bars)
    X, per = gm.unpack(q["ranks"]), pd.Series(q["i"]).value_counts()
    main = np.load(a.main)["names"].astype(str) if a.main else np.zeros(0, "<U8")
    print(f"{len(X)} rows, {len(per)} dates, {per.min()} to {per.max()} companies, {len(np.unique(q['name']))} different ones"
          + (f", {np.isin(z['names'].astype(str)[np.unique(q['name'].astype(int))], main).mean():.0%} of them on the main list at some other time" if a.main else ""))
    print("share of figures present:", {k: round(float(v), 2) for k, v in zip(fg.INPUTS, np.isfinite(X).mean(axis=0))})


def pieces(E, F, closes, symbol):
    """The three scores of every date, exact figures. Piece 1 and piece 4 are the levels, as they passed."""
    for k, v in PIECE_1.items():
        setattr(p, k, v)
    p.weekly(E, p.by_filing(F), closes, symbol)
    for d in E["dates"]:
        d[SCORES[0]] = d["level"].copy()
    b4.use_program_of_piece_1()
    p.weekly(E, b4.by_filing(F), closes, symbol)
    for d in E["dates"]:
        d[SCORES[1]] = d["level"].copy()
        d[SCORES[2]] = place(zero(d[SCORES[0]]) + zero(d[SCORES[1]]))


def judge(E, title, out):
    """The program and the bar of piece 1, for these three scores."""
    for k, v in PIECE_1.items():
        setattr(p, k, v)
    p.LEVEL, p.TREND, p.SPEED, p.DROPPED, p.MAIN, p.PIECE = (), (), (), (), SCORES, "FRESH COMPANIES"
    return p.verdict(E, title, out)


def run(a):
    pm.world = fresh_world
    s.result.__defaults__ = (COST,)
    E = f.era("old", a.bars, a.rows)
    thin = [k for k, d in enumerate(E["dates"]) if len(d["list"]) < 300]     # small companies report in the machine-readable form since 2011, and a year of history is needed
    E["dates"] = E["dates"][thin[-1] + 1:]
    p.answers(E)
    F, level = p.old_filings(a.archive, a.sic, os.path.join(s.fc.WORK, "filings-old.pkl"))
    symbol = np.load(a.bars)["symbol"].astype(str)
    pieces(E, F[F.symbol.isin(set(symbol))], level.reindex(index=E["w"]["days"], columns=symbol).to_numpy(float), symbol)
    v = judge(E, "smaller companies, 2011 to 2017", a.out)
    print("\norder of pieces 1 and 4 together less that of each alone, same dates")
    for h in p.HORIZONS:
        for k in SCORES[:2]:
            m, t = s.t_values((p.order(E, SCORES[2], h) - p.order(E, k, h))[:, None])
            v[f"together less {k}, {h}"] = [float(m[0]), float(t[0])]
            print(f"  {h} sessions, less {k}: {m[0]:+.4f} (t {t[0]:+.1f})")
    if a.main:                                                               # shown only: companies that were never on the main list. Hindsight, because it leaves out those that grew into it
        strange = ~np.isin(symbol, np.load(a.main)["symbol"].astype(str))
        for d in E["dates"]:
            for k in SCORES:
                d[f"{k}, never on the main list"] = np.where(strange[d["list"]], d[k], np.nan)
        print("only companies that were never on the main list (hindsight, no bar)")
        p.table(E, [f"{k}, never on the main list" for k in SCORES])
    if a.out:
        json.dump(v, open(os.path.join(a.out, "results.json"), "w"), indent=1)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=("bars", "rows", "run"))
    for k in ("--archive", "--sic", "--bars", "--rows", "--main", "--out"):
        a.add_argument(k)
    a = a.parse_args()
    {"bars": make_bars, "rows": make_rows, "run": run}[a.what](a)


if __name__ == "__main__":
    main()
