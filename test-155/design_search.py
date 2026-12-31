#!/usr/bin/env python3
"""The search behind Test #155: 29 simple signals on design data only, over the whole list and inside its jumpiest third.

  python3 design_search.py --design design.npz --old old.npz --archive DIR --bars google.npz --out design-search.csv

design.npz and old.npz come from worlds.py, google.npz from ../test-154/thirty_years.py, DIR is the pystock archive.
Nothing after March 2017 is read. A signal's long side is the top fifth, bought a day later, held 20 sessions, after cost.
"""
import argparse
import csv
import os
import sys
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("test-145", "test-152")]
import leaders as g  # noqa: E402

warnings.filterwarnings("ignore")
ERAS = (("2010_2017", "2010-01-04", "2017-03-31"), ("1995_2007", "1995-01-03", "2007-12-31"))


def archive_bars(archive, names):
    import build_archive as b
    import entries
    P = b.read_prices(archive, set(b.read_reports(archive).symbol))
    pick = [list(P["C"].columns).index(n) for n in names]
    o, h, lo = entries.read_ohl(archive, P["C"])
    return {"o": o[:, pick], "h": h[:, pick], "l": lo[:, pick], "c": P["C"].to_numpy(float)[:, pick], "v": P["V"].to_numpy(float)[:, pick]}


def thirty_bars(path, names):
    z = np.load(path)
    pick = [list(z["names"].astype(str)).index(n) for n in names]
    return {k: z[k][:, pick].astype(float) for k in "ohlcv"}


def signals(w, B):
    """Returns a function that gives, for one session, the names and every signal. Higher means buy."""
    R = w["R"]
    log = np.log1p(np.clip(np.nan_to_num(R), -0.95, 3))
    good = (B["o"] > 0) & (B["l"] <= B["o"] * 1.0001) & (B["o"] <= B["h"] * 1.0001)
    day = np.where(good, np.log(np.where(good, B["c"], 1) / np.where(good, B["o"], 1)), np.nan)
    night = np.where(np.abs(log - day) < 0.7, log - day, np.nan)
    volume = np.where(B["v"] > 0, B["v"], np.nan)

    def at(_, i, on, code):
        cols = np.where(on & (np.isfinite(R[i - 251:i + 1]).sum(axis=0) >= 242))[0]
        r = log[i - 251:i + 1][:, cols]
        m = r.mean(axis=1, keepdims=True)
        beta = ((r - r.mean(axis=0)) * (m - m.mean())).sum(axis=0) / ((m - m.mean()) ** 2).sum()
        beyond = r - beta * m                                                # beyond the market
        ind = np.nan_to_num(g.group_mean(beyond, code[cols]))
        own = beyond - ind                                                   # beyond its industry
        sd, rank, level = own.std(axis=0), g.rank, np.cumsum(r, axis=0)
        z = (beyond - beyond.mean(axis=0)) / beyond.std(axis=0)
        link = z.T @ z / 252
        np.fill_diagonal(link, -9)
        peers = np.argpartition(-link, 10, axis=1)[:, :10]
        month, week = beyond[-21:].sum(axis=0), beyond[-5:].sum(axis=0)
        t = np.arange(126) - 62.5
        half = np.cumsum(r[-126:], axis=0)
        slope = (t[:, None] * half).sum(axis=0) / (t ** 2).sum()
        rough = (half - half.mean(axis=0) - slope * t[:, None]).std(axis=0)
        v = volume[i - 251:i + 1][:, cols]
        by_night, by_day = (np.nansum(x[i - 251:i + 1][:, cols], axis=0) for x in (night, day))
        jump, busy = own[-10:] / sd, v[-10:] / np.nanmean(v[-60:], axis=0)
        near = level[-1] - level.max(axis=0)
        s = {"12-1 return": r[:-21].sum(axis=0), "6-1 return": r[-126:-21].sum(axis=0), "3 months": r[-63:].sum(axis=0), "1 month": r[-21:].sum(axis=0),
             "1 week, fallen": -r[-5:].sum(axis=0), "own month": own[-21:].sum(axis=0), "own month, fallen": -own[-21:].sum(axis=0),
             "own week, fallen": -own[-5:].sum(axis=0), "peers' month": month[peers].mean(axis=1), "peers' week": week[peers].mean(axis=1),
             "ahead of peers, month": month - month[peers].mean(axis=1), "industry month": ind[-21:].sum(axis=0), "industry 12-1": ind[:-21].sum(axis=0),
             "calm": -r[-60:].std(axis=0), "low market share": -beta, "no lottery days": -own[-21:].max(axis=0), "steady trend": slope / rough,
             "tight base near high": rank(-r[-20:].std(axis=0) / r[-120:].std(axis=0)) + rank(near), "recent own jump": (own[-20:] / sd).max(axis=0),
             "recent own drop avoided": (own[-20:] / sd).min(axis=0), "volume surge": np.nanmean(v[-5:], axis=0) / np.nanmean(v[-60:], axis=0),
             "earns overnight": by_night, "earns by day": by_day, "day beats night": by_day - by_night,
             "news jump on volume": np.where(busy > 1.5, jump, -1).max(axis=0)}
        s["quiet volume"] = -s["volume surge"]
        s["same month, past years"] = (sum(log[max(0, i + 1 - 252 * y):i + 21 - 252 * y][:, cols].sum(axis=0) for y in range(1, 6)) if i >= 1260
                                       else np.random.default_rng(i).normal(size=len(cols)))      # no five-year history yet: no information
        s["winner, quiet week"] = rank(s["12-1 return"]) + rank(-np.abs(own[-5:]).sum(axis=0) / sd)
        s["12-1 + industry + calm"] = rank(s["12-1 return"]) + rank(ind[-126:].sum(axis=0)) + rank(s["calm"])
        return cols, s
    return at


def jumpiest(w):
    """The third of the list with the widest 60-session swing, session by session."""
    log = np.log1p(np.clip(np.nan_to_num(w["R"]), -0.95, 3))
    a, b = (np.cumsum(np.vstack([np.zeros((1, log.shape[1])), x]), axis=0) for x in (log, log ** 2))
    out = np.zeros_like(w["L"])
    for i in range(60, len(log)):
        on = w["L"][i]
        if on.sum() >= 150:
            swing = (b[i + 1] - b[i - 59]) / 60 - ((a[i + 1] - a[i - 59]) / 60) ** 2
            out[i] = on & (swing >= np.quantile(swing[on], 2 / 3))
    return out


def main():
    a = argparse.ArgumentParser()
    for k in ("--design", "--old", "--archive", "--bars", "--out"):
        a.add_argument(k, required=True)
    a = a.parse_args()
    found = {}
    for (era, start, stop), path in zip(ERAS, (a.design, a.old)):
        w = g.load(path)
        at = signals(w, archive_bars(a.archive, w["names"]) if era == "2010_2017" else thirty_bars(a.bars, w["names"]))
        arms = tuple(at(None, 1300, w["L"][1300], w["code"])[1])
        for scope, on, few in (("whole list", w["L"], 150), ("jumpiest third", jumpiest(w), 60)):
            g.MIN_NAMES = few
            x = dict(w, L=on)
            P = g.picks(x, start, stop, arms, at)
            base, _ = g.track(x["R"], P, "list")
            for arm in arms:
                found[scope, arm, era] = g.judge(x["R"], P, arm, base, x["days"])
    with open(a.out, "w", newline="") as f:
        t = csv.writer(f)
        t.writerow(["signal", "scope", *(f"{what}_{era}{x}" for what in ("vs_group", "beyond_market") for era, *_ in ERAS for x in ("", "_t"))])
        for scope in ("whole list", "jumpiest third"):
            for arm in arms:
                r = [found[scope, arm, era] for era, *_ in ERAS]
                t.writerow([arm, scope, *(round(x[k], 2) for keys in (("vs_list", "vs_list_t"), ("extra", "t")) for x in r for k in keys)])
    print(len(arms), "signals written to", a.out)


if __name__ == "__main__":
    main()
