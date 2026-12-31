#!/usr/bin/env python3
"""Test #170: the space of Test #169 on the fair list. Every company that met the entry rule at the time is on it, the board's companies too.

  python3 fair.py bars --archive pystock-data --out bars-fair.npz             prices 2009 to March 2017 with the board's companies left in
  python3 fair.py rows --archive pystock-data --sic cik_ticker.csv --bars bars-fair.npz --out rows-fair       the weekly company figures of the old years
  python3 fair.py old  --bars bars-fair.npz --rows rows-fair                  old years only: what the left-out winners cost and what the missing losers give
  python3 fair.py run  --bars bars-fair.npz --rows rows-fair --out DIR        the unseen years, once
  python3 fair.py selftest --bars bars-fair.npz

Scores, systems, costs and every choice come unchanged from ../test-169/space.py. Rules and bars: ../test-170-registration.md
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-169"))
import space as s  # noqa: E402

at = lambda *p: os.path.join(HERE, "..", *p)                                 # noqa: E731
# the board's companies on the archive's liquid list in its last year, under today's symbols. The board's other companies came later and stay out: nobody kept the failed ones of their class
SAME = {"FB": "META", "GOOG": "GOOGL", "PX": "LIN", "IIVI": "COHR"}
BACK = ("AAPL AMAT AMD AMZN AVGO CAT CDNS COHR COP COST CVX EOG ETN GE GLW GOOGL HD JNJ JPM KLAC KO LIN LLY LRCX META MSFT MU NEE NFLX NVDA ORCL PG SLB SNPS STX UNH WDC WMT XOM").split()
CLEAN = "2022-10-03"                                                         # from here on the board was used to choose the weight of value


def make_bars(archive, out):
    import build_archive as b
    import worlds
    reports = b.read_reports(archive)
    P = b.read_prices(archive, set(reports.symbol))
    listed = worlds.liquid(P["C"].to_numpy(float) * P["V"].to_numpy(float), np.isfinite(P["R"].to_numpy(float)), P["C"].to_numpy(float))
    names = list(P["C"].columns[listed.any(axis=0)])
    last = set(P["C"].columns[listed[-250:].any(axis=0)])
    graded = {w for line in open(at("test-145", "graded_names.txt")) if not line.startswith("#") for w in line.split()}
    found = {SAME.get(n, n) for n in last & graded if not (n == "COHR" or n == "SNDK")}
    assert found == set(BACK), (sorted(found - set(BACK)), sorted(set(BACK) - found))
    R, _ = worlds.clean(P["R"][names].to_numpy(float))
    today = ["COHR.old" if n == "COHR" else SAME.get(n, n) for n in names]   # the first Coherent was bought in 2022 by II-VI, which took its name
    np.savez_compressed(out, days=P["C"].index.strftime("%Y-%m-%d").to_numpy().astype("<U10"), names=np.array(today), symbol=np.array(names), lookalike=np.zeros(len(names), bool), total=R.astype("float32"), c=P["C"][names].to_numpy("float32"), v=P["V"][names].to_numpy("float32"))
    print(len(names), "companies,", len(found), "of them on the board")


def make_rows(archive, sic, bars, out):
    """test-160/old_rows.py on the fair list."""
    import build_archive as b
    import old_rows as o
    gm = s.gm
    reports = b.read_reports(archive)
    P, L, m, snaps, firms, banned = b.prepare(b.read_prices(archive, set(reports.symbol)), reports, sic)
    w, symbol = s.fc.old_world(bars), np.load(bars)["symbol"].astype(str)
    level = (P["C"] * P["K"]).ffill(limit=5)
    level.index = level.index.strftime("%Y-%m-%d")
    r = gm.ranked_rows(dict(w, names=symbol), o.table(reports, P["K"], snaps), firms.sic, level.reindex(index=w["days"], columns=symbol).to_numpy(float), "2011-08-15", "2017-03-01")
    gm.save_rows(out, gm.pack(r))
    print(len(r["i"]), "rows,", len(np.unique(r["i"])), "dates")


def era(which, bars, rows=None, only=None):
    """space.era on the fair list. only: keep these companies and drop all others, to see what survivors alone would show."""
    load = s.gm.load_rows

    def changed(path):
        q = load(rows if which == "old" else path)
        names = np.load(bars)["names"].astype(str) if which == "old" else later_names()
        who = names[q["name"].astype(int)]
        if which == "later":
            q["board"] = q["board"] & ~np.isin(who, BACK)
        if only is not None:
            q["board"] = q["board"] | ~np.isin(who, list(only))
        return q
    s.gm.load_rows = changed
    try:
        E = s.era(which, bars)
    finally:
        s.gm.load_rows = load
    s.answers(E)
    s.scores(E)
    return E


def later_names():
    return np.concatenate([np.load(at("test-153", "later-prices.npz"))["names"].astype(str), np.load(at("test-160", "board-returns.npz"))["board"].astype(str)])


def alive():
    """Companies of the old list whose prices still existed in December 2026."""
    return set(np.load(at("test-153", "later-prices.npz"))["names"].astype(str)) | set(BACK)


def lines(E, since="0"):
    """Growth a year of the lists and of my two systems."""
    G, q, keep = s.market(E)
    up, day = np.array([d["up"] for d in E["dates"]], float), np.array([d["day"] for d in E["dates"]])[keep]
    tie, k = np.random.default_rng(169).random(len(E["w"]["names"])), day >= since
    out = {f"list, {g}": s.yearly(np.array([G[t][d["list"][s.inside(d, g)]].mean() for t, d in enumerate([d for d, a in zip(E["dates"], keep) if a])])[k]) for g in s.SCOPES}
    for n, (score, scope, count, exit_, size, regime) in s.MINE.items():
        r = s.result(s.holdings(E, score, exit_, scope, count, size, tie), G, q, up if regime == "uptrend" else np.ones(len(up)))[0]
        out[n] = s.yearly(r[k])
    return out | {"QQQ": s.yearly(q[k])}


def old(bars, rows):
    ungraded = set(np.load(bars)["names"].astype(str)) - set(BACK) - {w for line in open(at("test-145", "graded_names.txt")) if not line.startswith("#") for w in line.split()}
    E = {"fair list": era("old", bars, rows), "without the board's companies": era("old", bars, rows, ungraded), "fair list, only companies alive in 2026": era("old", bars, rows, alive())}
    for since in ("0", "2015-03-02"):
        T = {n: lines(e, since) for n, e in E.items()}
        print("growth a year,", "August 2011 to February 2017" if since == "0" else "March 2015 to February 2017, when nobody had left the archive yet")
        for k in T["fair list"]:
            a, b, c = (T[n][k] for n in E)
            print(f"  {k:32s} fair {a:5.1f} | left-out board companies cost {b - a:+5.1f} | seeing only survivors gives {c - a:+5.1f}")
    print("companies a week:", {n: int(np.median([len(d["list"]) for d in e["dates"]])) for n, e in E.items()})


def run(bars, rows, out):
    E = s.cached("fair-later", lambda: (lambda O, L: (s.learn([O, L], "2017-01-01"), L)[1])(era("old", bars, rows), era("later", bars)))
    back = np.array([np.isin(E["w"]["names"][d["list"]], BACK).sum() for d in E["dates"]])
    print(f"{len(E['dates'])} weekly dates, {E['dates'][0]['day']} to {E['dates'][-1]['day']}, about {np.median([len(d['list']) for d in E['dates']]):.0f} companies, {int(np.median(back))} of them put back")
    v, S = s.judge(E)
    K, before = 100 * 252 / s.WEEK, S["days"] < CLEAN
    for q in ("A scale against letter", "B timeframes", "C weight of the charts"):
        print("\n" + q)
        s.say(v[q])
    Q = v["D against QQQ"]
    early = {" | ".join(k): float(K * (r - S["qqq"])[before].mean()) for k, r in S["return"].items()}
    print(f"\nD. {len(Q)} systems. Growth a year: {({k: round(x, 1) for k, x in v['growth'].items()})}")
    print(f"  ahead of QQQ after costs: {sum(x['value'] > 0 for x in Q.values())}, middle system {np.median([x['value'] for x in Q.values()]):+.1f} points a year")
    s.say(Q, sorted(Q, key=lambda k: -Q[k]["t"])[:15], 1)
    v["verdict"]["D"] = [n for n in v["verdict"]["D"] if early[n] > 0]
    print("\nE. my two systems, unchanged")
    tie, (G, q, _), up = np.random.default_rng(169).random(len(E["w"]["names"])), s.market(E), np.array([d["up"] for d in E["dates"]], float)
    for n, k in s.MINE.items():
        x, a = v["E mine"][n], v["E mine"][n]["against_qqq"]
        W = s.holdings(E, k[0], k[3], k[1], k[2], k[4], tie)
        r = S["return"][k]
        b = W[: len(G)] * up[: len(G), None] * (G - q[:, None])               # what each company added to the lead over QQQ
        names, total = E["w"]["names"], K * b.mean(0)
        x["before_october_2022"], x["from_october_2022"] = float(K * (r - S["qqq"])[before].mean()), float(K * (r - S["qqq"])[~before].mean())
        x["share_of_board_companies_held"] = float((W[:, np.isin(names, BACK)].sum(1))[W.sum(1) > 0].mean())
        x["biggest_helpers"] = {str(names[j]): round(float(total[j]), 1) for j in np.argsort(-total)[:8]}
        x["without_the_best_three"] = float(a["value"] - np.sort(total)[-3:].sum())
        x["swing"], x["swing_qqq"] = (float(100 * np.std(z) * (252 / s.WEEK) ** 0.5) for z in (r, S["qqq"]))
        x["bars"] = {"at least 4 points a year ahead of QQQ, t 2.24": a["value"] >= 4 and a["t"] >= s.T_MINE, "ahead of QQQ in both halves": min(a["halves"]) > 0, "ahead of QQQ before October 2022 alone": x["before_october_2022"] > 0,
                     "ahead of its own list in both halves": min(x["against_list"]["halves"]) > 0, "still ahead of QQQ with twice the cost": x["twice_the_cost"] > 0, "still ahead of QQQ without its three best companies": x["without_the_best_three"] > 0}
        x["pass"] = bool(all(x["bars"].values()))
        print(f"  {n}: {x['growth']:.1f}% a year, QQQ {x['qqq']:.1f}%, its list {x['own_list']:.1f}% | against QQQ {a['value']:+.1f} (t {a['t']:+.1f}), halves {a['halves'][0]:+.1f} {a['halves'][1]:+.1f}, before October 2022 {x['before_october_2022']:+.1f}, after {x['from_october_2022']:+.1f} | deepest fall "
              f"{x['fall']:.0f}%, QQQ {x['fall_qqq']:.0f}% | swing {x['swing']:.0f}%, QQQ {x['swing_qqq']:.0f}% | board companies held {100 * x['share_of_board_companies_held']:.0f}% | best helpers {x['biggest_helpers']} | without the best three {x['without_the_best_three']:+.1f}")
        for w, good in x["bars"].items():
            print("    pass" if good else "    MISS", w)
    v["verdict"]["E"] = [n for n, x in v["E mine"].items() if x["pass"]]
    print("\nTEST #170, what passed:", v["verdict"])
    if out:
        json.dump(v, open(os.path.join(out, "results.json"), "w"), indent=1)
        t = pd.DataFrame([[*k, round(Q[" | ".join(k)]["value"], 2), round(Q[" | ".join(k)]["t"], 2), round(early[" | ".join(k)], 2), round(v["D against its own list"][" | ".join(k)]["value"], 2)] for k in S["return"]], columns=["score", "group", "names", "exit", "amounts", "market", "against QQQ", "t", "before October 2022", "against its list"])
        t.to_csv(os.path.join(out, "systems.csv.gz"), index=False, compression={"method": "gzip", "mtime": 0})


def selftest(bars):
    z = np.load(bars)
    names = z["names"].astype(str)
    assert len(set(names)) == len(names) and set(BACK) <= set(names) and "COHR.old" in names, "names"
    assert set(BACK) <= set(later_names()), "a company put back has no later prices"
    f = s.gm.load_rows
    late = ("IREN", "CRWV", "PLTR", "ARM", "NBIS", "APLD", "CIFR", "CORZ", "CRDO", "WULF", "TSM", "ASML", "ANET", "CLS", "QQQ", "SNDK")
    assert not set(late) & set(BACK), "a company that was not on the list of 2017"
    old_, new = s.fc.old_world(bars), s.gm.later_world(at("test-153", "later-prices.npz"), at("test-160", "board-returns.npz"), at("test-160", "vix.csv"))
    for n in BACK:                                                           # both price sources tell the same story where they overlap, so the symbols are matched rightly
        a, b = pd.Series(old_["R"][:, list(old_["names"]).index(n)], old_["days"]), pd.Series(new["R"][:, list(new["names"]).index(n)], new["days"])
        x = pd.concat([a, b], axis=1, join="inner").dropna()
        assert len(x) > 100 and (x.corr().iloc[0, 1] > 0.9 or n == "NEE"), (n, len(x), x.corr().iloc[0, 1])        # the archive has a wrong series under NEE before February 2017. The program does not join it
    assert s.gm.load_rows is f
    print(f"self-test passed: {len(BACK)} companies put back, all matched in both price sources")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=("bars", "rows", "old", "run", "selftest"))
    for k in ("--archive", "--sic", "--bars", "--rows", "--out"):
        p.add_argument(k)
    a = p.parse_args()
    {"bars": lambda: make_bars(a.archive, a.out), "rows": lambda: make_rows(a.archive, a.sic, a.bars, a.out), "old": lambda: old(a.bars, a.rows), "run": lambda: run(a.bars, a.rows, a.out), "selftest": lambda: selftest(a.bars)}[a.what]()


if __name__ == "__main__":
    main()
