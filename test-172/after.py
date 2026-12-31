#!/usr/bin/env python3
"""Test #172, looks taken after the result was known. No bar, nothing here can pass or fail the piece.

  WORK=DIR python3 after.py --bars bars-fair.npz --rows rows-fair --archive pystock-data --sic cik_ticker.csv --out DIR

1 inside industries, 2 year by year, 3 the missing losers, 4 how much of it piece 1 already holds, 5 against the letter and the live growth part
"""
import argparse
import importlib.util
import json
import os

import numpy as np

import business as b

p, s, f, fg, place, zero = b.p, b.s, b.f, b.fg, b.place, b.p.zero
spec = importlib.util.spec_from_file_location("after_1", os.path.join(b.HERE, "..", "test-171", "after.py"))
one = importlib.util.module_from_spec(spec)
spec.loader.exec_module(one)
K = one.K


def beside(E, a, b_, h):
    """What is left of the order of score a once score b is taken out of it on every date."""
    out = []
    for d in E["dates"]:
        y = d[f"after {h}"]
        x, z = zero(place(d[a])), zero(place(d[b_]))
        out.append(np.nan if y is None else s.corr(x - z * (x @ z) / (z @ z), zero(y)))
    return np.array(out)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--bars", "--rows", "--archive", "--sic", "--out"):
        a.add_argument(k, required=True)
    a = a.parse_args()
    piece1 = {k: getattr(p, k) for k in ("LEVEL", "TREND", "SPEED", "DROPPED", "SCORES")}
    symbol = np.load(a.bars)["symbol"].astype(str)
    F, level = p.old_filings(a.archive, a.sic, os.path.join(s.fc.WORK, "filings-old.pkl"))
    F = F[F.symbol.isin(set(symbol))]
    M1, M4 = p.by_filing(F), b.by_filing(F)
    T1, T4 = (json.load(open(os.path.join(b.HERE, "..", x, "typical.json"))) for x in ("test-171", "test-172"))

    def both(E, fill1, fill4):
        """Scores of piece 1 under their own names, then those of piece 4."""
        for k, v in piece1.items():
            setattr(p, k, v)
        fill1(E)
        for d in E["dates"]:
            d["piece 1"] = d["level"].copy()
        b.use_program_of_piece_1()
        fill4(E)
        return E

    def old_years(only=None):
        E = f.era("old", a.bars, a.rows, only)
        p.answers(E)
        c = level.reindex(index=E["w"]["days"], columns=symbol).to_numpy(float)
        return both(E, lambda e: p.weekly(e, M1, c, symbol), lambda e: p.weekly(e, M4, c, symbol))
    O = old_years()
    L, before = p.later(a)
    both(L, lambda e: p.rough(e, T1, before), lambda e: b.rough(e, T4, before))
    keep, eras = {}, (("old years", O), ("unseen years", L))
    line = lambda v: "{:+.4f} (t {:+.1f})".format(*(float(x[0]) for x in s.t_values(np.asarray(v)[:, None])))                      # noqa: E731
    print("1 order inside industries with ten companies or more")
    for title, E in eras:
        print(f"  {title}: " + " | ".join(f"{k} {h}: {line(one.within(E, k, h))}" for k in ("level", "trend", "acceleration", "all three") for h in p.HORIZONS))
    print("\n2 level, best less worst fifth year by year, percent before costs, books of 60 sessions")
    for title, E in eras:
        y = keep[f"years, {title}"] = one.yearwise(E)
        print(f"  {title}: " + ", ".join(f"{k} {v[0]:+.0f}" + ("" if v[1] > 45 else f" ({v[1]} weeks)") for k, v in y.items()))
    print("\n3 the missing losers: old years with every company and with those alone whose prices still existed in December 2026")
    S = old_years(f.alive())
    for title, E in (("every company", O), ("only those still there", S)):
        for k in ("level", "all three"):
            o, r, q, _ = p.fifths(E, k, 60)
            D = K * np.column_stack([o[:, 0] - o[:, 1], r - o[:, 2]])
            m, t = s.t_values(D[np.isfinite(D).all(1)])
            print(f"  {title:24s} {k:10s} order at 20 {line(p.order(E, k, 20))}, at 60 {line(p.order(E, k, 60))} | best less worst {m[0]:+.1f} (t {t[0]:+.1f}) | best after costs against the list {m[1]:+.1f} (t {t[1]:+.1f})")
    print("\n4 the level of this piece and the level of piece 1: agreement of the places, and what each still knows once the other is taken out")
    for title, E in eras:
        same = np.mean([s.corr(zero(place(d["level"])), zero(place(d["piece 1"]))) for d in E["dates"]])
        keep[f"agreement, {title}"] = float(same)
        print(f"  {title}: agreement {same:+.2f} | " + " | ".join(f"{h} sessions: piece 4 {line(beside(E, 'level', 'piece 1', h))}, piece 1 {line(beside(E, 'piece 1', 'level', h))}" for h in p.HORIZONS))
    print("\n5 order of the level less that of the letter and of the live growth part, same dates")
    for title, E in eras:
        print(f"  {title}: " + " | ".join(f"{h} sessions: less letter {line(p.order(E, 'level', h) - p.order(E, 'letter', h))}, less live growth {line(p.order(E, 'level', h) - p.order(E, 'fundamentals', h))}" for h in p.HORIZONS))
    os.makedirs(a.out, exist_ok=True)
    json.dump(keep, open(os.path.join(a.out, "after.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
