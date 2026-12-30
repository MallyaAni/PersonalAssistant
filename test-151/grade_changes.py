#!/usr/bin/env python3
"""Test #151: what happened after a grade change, on companies the system never graded.

  python3 grade_changes.py letters --archive DIR --sic cik_ticker.csv --out DIR    no return is read
  python3 grade_changes.py score   --rows rows.csv.gz --out DIR                    joins letters to returns

The letter is the live C5-V3 formula without tone and rotation, which do not exist for these companies.
rows.csv.gz is stage 1 of Test #145. Rules and bars: ../test-151-registration.md
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-145"))
import build_archive as b  # noqa: E402
import score as sc  # noqa: E402

SCALE = 4.5 / 5.5                       # the live weights: value 3, fundamentals 1, tone 1, rotation 0.5
W_VALUE, W_FUND = 3 * SCALE, 1 * SCALE
COST, STOP_T, BAR_T, BAR_SIZE = 0.20, 0.5, 2.4, 0.30     # cost: one purchase and one sale


# ---------------------------------------------------------------- the live rules
def pct(x):
    """Percentile rank from 0 to 1 among the names that have a value (desk percentile_rank)."""
    n = x.notna().sum()
    return (x.rank() - 1) / (n - 1) if n >= 2 else x * np.nan


def stance(score):
    """+1 for the top 30%, -1 for the bottom 30%, else 0; 0 where there is no data."""
    r = pct(score)
    return (r >= 0.7).astype(int) - (r <= 0.3).astype(int)


def letter(value, fund):
    votes = W_VALUE * value + W_FUND * fund
    g = np.where(votes >= 2, "A", np.where(votes >= 0.5, "B", "C"))
    both_bearish = (value == -1) & (fund == -1)
    return pd.Series(np.where(both_bearish & (g == "A"), "B", g), value.index)


def peer_median(x, sic):
    """Median of the same 3-digit SIC, else 2-digit, else division, else all; ten names needed."""
    x = x.dropna()
    s, mid = sic.reindex(x.index), pd.Series(np.nan, x.index)
    for key in (s.str[:3], s.str[:2], s.map(b.division), pd.Series("all", x.index)):
        g = x.groupby(key)
        mid = mid.where(mid.notna(), g.transform("median").where(g.transform("size") >= 10))
    return mid


def value_score(ps, size, sic):
    """Cheap on price to sales against peers and against companies of the same size, ranks averaged."""
    peers = -(ps - peer_median(ps, sic)).reindex(ps.index)
    known = size[ps.notna() & size.notna()].sort_values(kind="stable")
    bucket = pd.Series(np.minimum(2, np.arange(len(known)) * 3 // max(len(known), 1)), known.index)
    like = ps.reindex(known.index)
    sized = -(like - like.groupby(bucket).transform("median")).reindex(ps.index)
    both = (pct(peers) + pct(sized)) / 2
    return both.where(both.notna(), peers)


# ---------------------------------------------------------------- quarterly revenue
def quarters(reports):
    """Revenue of each single quarter; the fourth is the year minus the other three."""
    out = []
    for sym, g in reports.groupby("symbol", sort=False):
        q = g[g.doc_type == "10-Q"]
        k = g[g.doc_type == "10-K"]
        rows = [(sym, e, n, r) for e, n, r in zip(q.end, q.known, q.revenues)]
        for e, n, r in zip(k.end, k.known, k.revenues):
            gap = (e - q.end).dt.days
            three = q[(gap > 45) & (gap < 330)]
            if len(three) == 3 and np.isfinite(r) and three.revenues.notna().all():
                rows.append((sym, e, max(n, three.known.max()), r - three.revenues.sum()))
        out += rows
    d = pd.DataFrame(out, columns=["symbol", "end", "known", "rev"]).sort_values(["symbol", "end", "known"], kind="stable")
    return d.drop_duplicates(["symbol", "end"], keep="first").reset_index(drop=True)


def fund_score(qs, day, names):
    """Mean rank of revenue growth on the year, on the quarter, and its acceleration; two of three needed."""
    x = qs[(qs.known <= day) & qs.symbol.isin(names) & (qs.end >= day - pd.Timedelta(days=760))]
    legs = {}
    for sym, g in x.groupby("symbol", sort=False):
        end, rev = g.end.to_numpy(), g.rev.to_numpy(float)
        k = len(g) - 1
        if (day - g.end.iloc[-1]).days > 230:
            continue
        at = lambda days: next((rev[j] for j in range(k, -1, -1) if abs((end[k] - end[j]) / np.timedelta64(1, "D") - days) <= 25), np.nan)
        r0, r1, r4, r5 = rev[k], at(91), at(365), at(456)
        lg = lambda a, c: np.log(a / c) if a > 0 and c > 0 else np.nan
        yoy = lg(r0, r4)
        legs[sym] = (yoy, lg(r0, r1), yoy - lg(r1, r5))
    d = pd.DataFrame.from_dict(legs, orient="index", columns=["yoy", "qoq", "accel"]).reindex(names)
    ranks = pd.concat([pct(d[c]) for c in d], axis=1)
    return ranks.mean(axis=1).where(ranks.notna().sum(axis=1) >= 2)


def letters_at(i, world, qs):
    """Votes and letters from what was public at the close of session i-1."""
    P, L, m, snaps, firms, banned = world
    d = b.signals_at(i, *world)
    day = P["C"].index[i - 1]
    s = snaps[(snaps.known <= day) & snaps.symbol.isin(d.index)].sort_values(["symbol", "end", "known"], kind="stable")
    s = s.drop_duplicates("symbol", keep="last").set_index("symbol").reindex(d.index)
    rev = s.rev.where((s.basis >= day - pd.Timedelta(days=460)) & (s.rev > 0))
    ps = d["size"] - np.log(rev)
    v, f = stance(value_score(ps, d["size"], d.sic)), stance(fund_score(qs, day, d.index))
    return pd.DataFrame({"date": P["C"].index[i].date().isoformat(), "ticker": d.index, "value_vote": v.to_numpy(),
                         "fund_vote": f.to_numpy(), "letter": letter(v, f).where(ps.notna(), "").to_numpy(),
                         "report": s.end.dt.date.astype(str).to_numpy()})


def letters(archive, sic_file):
    reports = b.read_reports(archive)
    world = b.prepare(b.read_prices(archive, set(reports.symbol)), reports, sic_file)
    qs = quarters(reports)
    out = [letters_at(i, world, qs) for i in b.grid(world[0]["C"].index)]
    x = pd.concat(out, ignore_index=True)
    dates = sorted(x.date.unique())
    prev = x.assign(date=x.date.map(dict(zip(dates[:-1], dates[1:])))).dropna(subset=["date"])
    x = x.merge(prev[["date", "ticker", "letter", "report"]], on=["date", "ticker"], how="left", suffixes=("", "_before"))
    both = x.letter.isin(["A", "B", "C"]) & x.letter_before.isin(["A", "B", "C"])
    x["change"] = np.where(both & (x.letter == "A") & (x.letter_before != "A"), "up",
                           np.where(both & (x.letter != "A") & (x.letter_before == "A"), "down", ""))
    x["new_report"] = (both & (x.report != x.report_before)).astype(int)
    return x


# ---------------------------------------------------------------- scoring
def spread(days, pick_long, pick_short, extra=(), cost=COST, need=5):
    out = []
    for day, d in days:
        e = sc.matched(d, "ret20", 1.0, extra)
        lo, sh = e[pick_long(d.loc[e.index])], e[pick_short(d.loc[e.index])]
        if len(lo) >= need and len(sh) >= need:
            out.append((day, lo.mean() - sh.mean() - cost, len(lo), len(sh)))
    return pd.DataFrame(out, columns=["date", "net", "long", "short"]).set_index("date")


def score(days):
    up, down = lambda d: d.change == "up", lambda d: d.change == "down"
    everyone = lambda d: d.letter != ""
    s = spread(days, up, down)
    r = {"upgrades_minus_downgrades": sc.stat(s.net), "events": {"up": int(s.long.sum()), "down": int(s.short.sum())}}
    cut = len(s) // 2
    r["halves"] = [sc.stat(s.net.iloc[:cut]), sc.stat(s.net.iloc[cut:])]
    r["size_and_momentum_matched"] = sc.stat(spread(days, up, down, ("size", "mom")).net)
    r["upgrades_vs_list"] = sc.stat(spread(days, up, everyone, cost=0.10).net)
    r["downgrades_vs_list"] = sc.stat(spread(days, down, everyone, cost=0.0).net)
    r["change_from_a_new_report"] = sc.stat(spread(days, lambda d: up(d) & (d.new_report == 1), lambda d: down(d) & (d.new_report == 1)).net)
    r["change_from_price_alone"] = sc.stat(spread(days, lambda d: up(d) & (d.new_report == 0), lambda d: down(d) & (d.new_report == 0)).net)
    r["letter_A_minus_C"] = sc.stat(spread(days, lambda d: d.letter == "A", lambda d: d.letter == "C", cost=0.0).net)
    t = r["upgrades_minus_downgrades"]["t"]
    r["outcome"] = "CLOSED" if t < STOP_T else "OPEN, needs fresh dates"
    return r, s


def main():
    a = argparse.ArgumentParser()
    a.add_argument("step", choices=["letters", "score"])
    for k in ("--archive", "--sic", "--rows", "--out"):
        a.add_argument(k)
    a = a.parse_args()
    path = f"{a.out}/letters.csv.gz"
    if a.step == "letters":
        x = letters(a.archive, a.sic)
        os.makedirs(a.out, exist_ok=True)
        x.to_csv(path, index=False, compression={"method": "gzip", "mtime": 0})
        by = x[x.change != ""].groupby(["date", "change"]).size().unstack(fill_value=0)
        print(f"{path}: {len(x)} rows, letters {x.letter[x.letter != ''].value_counts(normalize=True).round(3).to_dict()}")
        print(f"changes {x.change[x.change != ''].value_counts().to_dict()} on {len(by)} dates, a date: {by.mean().round(1).to_dict()}, "
              f"with a new report {x[x.change != ''].new_report.mean():.0%}")
        return
    x = pd.read_csv(path, dtype={"ticker": str}, keep_default_na=False)
    x = x.set_index(["date", "ticker"])[["letter", "change", "new_report"]]
    days = [(day, d.join(x.loc[day])) for day, d in sc.read(a.rows)]
    r, s = score(days)
    f = lambda q: f"{q['mean']:+.2f}  t {q['t']:+.2f}  90% {q['low90']:+.2f} to {q['high90']:+.2f}  ({q['dates']} dates)"
    print(f"{r['outcome']}   events {r['events']}")
    for k, v in r.items():
        if isinstance(v, dict) and "mean" in v:
            print(f"  {k:28s}{f(v)}")
    print("  halves " + " / ".join(f"{h['mean']:+.2f}" for h in r["halves"]))
    json.dump(r, open(f"{a.out}/results.json", "w"), indent=1)
    s.to_csv(f"{a.out}/dates.csv", float_format="%.5f")


if __name__ == "__main__":
    main()
