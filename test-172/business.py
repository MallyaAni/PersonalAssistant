#!/usr/bin/env python3
"""Test #172, piece 4: is the business getting better? Level, trend and acceleration, each alone, on the fair list of Test #170. Judged by the program of piece 1.

  python3 business.py selftest
  python3 business.py look  --bars bars-fair.npz --rows rows-fair --archive pystock-data --sic cik_ticker.csv        old years only
  python3 business.py run   --bars bars-fair.npz --rows rows-fair --out DIR                    unseen years, once, rough version from stored places
  python3 business.py exact --bars bars-fair.npz --rows rows-fair --filings filings.csv.gz --closes closes.npz --ciks ciks-used.csv --out DIR          Buddy: from the raw filings #160 left behind

Measures, signs and bars: analysis-rules.md and ../test-172-registration.md
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-171"))
import per_share as p  # noqa: E402

s, f, fg, gm, place = p.s, p.f, p.fg, p.gm, p.place
SUBJECTS = {"sales growth": "g_quarter", "margin": "margin", "cash return": "cash_on_assets", "sales on assets": "turn", "return on equity": "on_equity"}
FORMS = ("level", "trend", "acceleration")
LEVEL, TREND, SPEED = tuple(f"{k} level" for k in SUBJECTS), (*(f"{k} trend" for k in SUBJECTS), "profit jump", "streak"), tuple(f"{k} acceleration" for k in SUBJECTS)
DROPPED = ()
USED = (*SUBJECTS.values(), "profit_jump")


def use_program_of_piece_1():
    """The places, scores, tables and bars are those of per_share.py, with this piece's measures."""
    p.LEVEL, p.TREND, p.SPEED = (tuple(k for k in q if k not in DROPPED) for q in (LEVEL, TREND, SPEED))
    p.DROPPED, p.SCORES, p.PIECE = DROPPED, {"level": p.LEVEL, "trend": p.TREND, "acceleration": p.SPEED}, "PIECE 4"


def streak(step):
    """How many steps in a row, newest first, went the same way as the newest one. Up counts plus, down minus, six at most."""
    out, alive = np.zeros(len(step)), np.isfinite(step[:, 0]) & (step[:, 0] != 0)
    for m in range(min(6, step.shape[1])):
        alive = alive & (np.sign(step[:, m]) == np.sign(step[:, 0]))
        out += alive
    return np.where(np.isfinite(step[:, 0]), np.sign(step[:, 0]) * out, np.nan)


def by_filing(F):
    """F: filings with past-year sums and ratios (figures.py). Everything uses the filing itself and earlier ones only."""
    out = []
    for sym, g in F.sort_values(["symbol", "end", "known"], kind="stable").groupby("symbol", sort=False):
        end, n = g.end.to_numpy(), len(g)
        ago = lambda days, slack: np.array([next((q for q in range(i - 1, -1, -1) if abs((end[i] - end[q]) / fg.DAY - days) <= slack), -1) for i in range(n)])       # noqa: E731
        year, half, quarter = ago(365, 25), ago(182, 25), ago(91, 20)
        at = lambda x, k: np.where(k >= 0, x[k], np.nan)                      # noqa: E731
        d = {"symbol": sym, "end": end, "known": g.known.to_numpy(), "profit jump": g.profit_jump.to_numpy(float)}
        for name, c in SUBJECTS.items():
            v = g[c].to_numpy(float)
            d[f"{name} level"], d[f"{name} trend"], d[f"{name} acceleration"] = v, v - at(v, year), (v - at(v, half)) - (at(v, half) - at(v, year))
        margin = g.margin.to_numpy(float)
        change, steps, k = margin - at(margin, quarter), np.full((n, 6), np.nan), np.arange(n)
        for m in range(6):
            steps[:, m] = np.where(k >= 0, change[k], np.nan)
            k = np.where(k >= 0, quarter[k], -1)
        d["streak"] = streak(steps)
        out.append(pd.DataFrame(d))
    return pd.concat(out, ignore_index=True)


def typical(E, F, symbol):
    """What a place usually means: the old years' average value at each place."""
    grid, out = np.linspace(-0.5, 0.5, 201), {k: [] for k in USED}
    for d in E["dates"][::4]:
        k = fg.latest(F, pd.Timestamp(str(E["w"]["days"][d["i"]])), symbol[d["list"]])
        for c in USED:
            v = k[c].to_numpy(float)
            out[c].append(np.quantile(v[np.isfinite(v)], grid + 0.5))
    return {c: np.median(v, axis=0).tolist() for c, v in out.items()}


def rough(E, T, before=None):
    """The same measures from places alone. T: typical values. before: the old era, so that trends exist from the first later week on."""
    grid = np.linspace(-0.5, 0.5, 201)
    rows = [(d["day"], e["w"]["names"].astype(str)[d["list"]], d, e is E) for e in ((before, E) if before is not None else (E,)) for d in e["dates"]]
    stamp, frame = np.array([r[0] for r in rows], "datetime64[D]").astype(int), []
    for _, n, d, _ in rows:
        x = pd.DataFrame({c: np.interp(d["X"][:, fg.INPUTS.index(c)], grid, T[c], left=np.nan, right=np.nan) for c in USED}, index=n)
        frame.append(x[~x.index.duplicated()])

    def back(j, weeks):
        if not j:
            return None
        want = stamp[j] - 7.25 * weeks
        k = int(np.argmin(np.abs(stamp[:j] - want)))
        return k if abs(stamp[k] - want) <= 30 else None
    for j, (_, n, d, wanted) in enumerate(rows):
        if not wanted:
            continue
        old = lambda k, c: np.full(len(n), np.nan) if k is None else frame[k][c].reindex(n).to_numpy(float)                      # noqa: E731
        k1, k2 = back(j, p.YEAR), back(j, p.HALF)
        for name, c in SUBJECTS.items():
            a, y, h = frame[j][c].reindex(n).to_numpy(float), old(k1, c), old(k2, c)
            d[f"{name} level"], d[f"{name} trend"], d[f"{name} acceleration"] = a, a - y, (a - h) - (h - y)
        d["profit jump"] = frame[j].profit_jump.reindex(n).to_numpy(float)
        g = np.column_stack([frame[j].margin.reindex(n).to_numpy(float), *[old(back(j, 12.6 * m), "margin") for m in range(1, 7)]])
        d["streak"] = streak(g[:, :-1] - g[:, 1:])
        p.judge_places(d)


def look(a):
    E = f.era("old", a.bars, a.rows)
    p.answers(E)
    F, level = p.old_filings(a.archive, a.sic, os.path.join(s.fc.WORK, "filings-old.pkl"))
    symbol = np.load(a.bars)["symbol"].astype(str)
    closes = level.reindex(index=E["w"]["days"], columns=symbol).to_numpy(float)
    F = F[F.symbol.isin(set(symbol))]
    T = typical(E, F, symbol)
    json.dump({k: [float(f"{x:.6g}") for x in v] for k, v in T.items()}, open(os.path.join(HERE, "typical.json"), "w"))
    p.weekly(E, by_filing(F), closes, symbol)
    keys = (*p.LEVEL, *p.DROPPED, *p.TREND, *p.SPEED, *p.SCORES, "all three")
    p.verdict(E, "old years, exact version", None)
    print("beside them: the live growth part")
    p.table(E, ["fundamentals"])
    exact = [{k: d[k].copy() for k in keys} for d in E["dates"]]
    rough(E, T)
    late = [j for j, d in enumerate(E["dates"]) if d["day"] >= "2013-09-01"]
    print("\nhow close is the rough version? agreement of the places, dates from September 2013 on")
    for k in keys:
        c = []
        for j in late:
            x, y = exact[j][k], E["dates"][j][k]
            ok = np.isfinite(x) & np.isfinite(y)
            if ok.sum() > 100:
                c.append(np.corrcoef(x[ok], y[ok])[0, 1])
        print(f"  {k:32s} {np.mean(c):.2f}")
    print()
    p.verdict(E, "old years, rough version", None)


def run(a):
    E, O = p.later(a)
    rough(E, json.load(open(os.path.join(HERE, "typical.json"))), O)
    p.verdict(E, "rough version, unseen years", a.out)
    print("beside them: the live growth part")
    p.table(E, ["fundamentals"])


def exact(a):
    """Buddy: the same measures from the raw filings of April 2017 on. Every file is the one prepare.sh of Test #160 made."""
    E, _ = p.later(a)
    F, closes = p.raw_later(a, E)
    p.weekly(E, by_filing(F), closes, E["w"]["names"].astype(str))
    p.verdict(E, "exact version, unseen years", a.out)


def selftest():
    q = pd.date_range("2010-03-31", periods=12, freq="QE")
    F = pd.DataFrame({"symbol": "X", "end": q, "known": q + pd.Timedelta(days=50), "g_quarter": 0.1, "margin": 0.01 * np.arange(12) ** 1.0, "cash_on_assets": 0.05, "turn": 0.6, "on_equity": 0.1, "profit_jump": 0.0})
    m = by_filing(F).iloc[-1]
    assert abs(m["margin trend"] - 0.04) < 1e-9 and abs(m["margin acceleration"]) < 1e-9 and m["streak"] == 6 and m["sales growth trend"] == 0, "a margin that rises a point a quarter"
    F2 = F.copy()
    F2.loc[8:, "margin"] = -5.0
    assert by_filing(F).iloc[:8].drop(columns="symbol").equals(by_filing(F2).iloc[:8].drop(columns="symbol")), "a later filing changed an earlier measure"
    assert streak(np.array([[1, 1, -1, 1], [-1, -1, -1, 1], [0, 1, 1, 1], [np.nan, 1, 1, 1]], float))[:3].tolist() == [2.0, -3.0, 0.0], "streak"
    print("self-test passed")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=("selftest", "look", "run", "exact"))
    for k in ("--bars", "--rows", "--archive", "--sic", "--filings", "--closes", "--ciks", "--out"):
        a.add_argument(k)
    a = a.parse_args()
    use_program_of_piece_1()
    {"selftest": lambda: selftest(), "look": lambda: look(a), "run": lambda: run(a), "exact": lambda: exact(a)}[a.what]()


if __name__ == "__main__":
    main()
