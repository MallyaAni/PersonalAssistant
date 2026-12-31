#!/usr/bin/env python3
"""Test #168: half as much again in markets abroad at the turn of the month, on top of QQQ. Chosen on days up to 2008, read once on January 2009 to December 2026.

  python3 turn_of_month.py selftest
  python3 turn_of_month.py power                                                how good is the test? Made-up futures from old years only
  python3 turn_of_month.py run --out results.json --daily daily.csv.gz          the verdict, once
  python3 turn_of_month.py funds --data funds.csv                               only after a pass: the same with one real fund (EFA or VEU) instead of 14 indexes

The rule: QQQ is held all the time and never sold. For the last two and the first three sessions of every month half as much again is owned in the 14 markets abroad, evenly, on borrowed
money: bought at the close of the third-last session, sold at the close of the third session of the new month. Every date is known beforehand. Rules and bars: ../test-168-registration.md
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("test-162", "test-163")]
import market_dial as m  # noqa: E402
from pull_world import MARKETS  # noqa: E402
from world_check import tidy  # noqa: E402

BEFORE, AFTER, EXTRA = 2, 3, 0.5                                             # the rule
COST, BORROW, YEAR, SWING = 0.05, 1.5, 252, 60                               # percent of what is traded; percent a year above bills on what is borrowed; sessions
FIRST, STOP = "2009-01-01", "2026-12-18"                                     # the window at the end of December 2026 is not complete in the files
HALVES = (("2009 to 2017", "2009-01-01", "2017-12-31"), ("2018 to 2026", "2018-01-01", "2026-12-31"))
VERSIONS = {"extra in 14 markets abroad": tuple(MARKETS)}                     # the one version that is judged
SHOWN = {"extra in QQQ": ("QQQ",)}                                           # shown beside it, cannot pass: even at full strength it would miss three times out of four
T_ABROAD, RIGHT_ABROAD, LUCK, COPIES, SEED = 2.0, 10, 0.975, 2000, 168
AHEAD, DEEPER = 1.0, 5.0                                                     # points a year; points


# ---------------------------------------------------------------- the calendar
def places(days):
    """Place of each session in its month, from the front 1, 2, ... and from the back -1, -2, ... Any exchange calendar gives both beforehand."""
    month = np.array([d[:7] for d in days])
    s = pd.Series(np.arange(len(days))).groupby(month)
    front = (s.cumcount() + 1).to_numpy()
    return front, front - s.transform("size").to_numpy() - 1, month


def window(days, before=BEFORE, after=AFTER):
    front, back, month = places(days)
    own = (back >= -before) | (front <= after)
    own[(month == month[-1]) & (front > after)] = False                      # the last month in the file is still running
    return own


def sharp(r):
    """Each return in units of the usual swing of the 60 sessions before it."""
    s = pd.Series(r).rolling(SWING).std().shift(1).to_numpy()
    return np.where(np.isfinite(s) & (s > 0), r / np.where(s > 0, s, 1), np.nan)


# ---------------------------------------------------------------- data: one table of days for all markets
def table(series, first, stop):
    """series: name -> (days, return above bills). Gives returns, returns in swings and the window of each market on one list of days. Empty where a market was closed."""
    R, Z, W = {}, {}, {}
    for n, (days, r) in series.items():
        k = (days >= first) & (days <= stop)
        for q, v in ((R, r), (Z, sharp(r)), (W, window(days).astype(float))):
            q[n] = pd.Series(v[k], days[k])
    return tuple(pd.DataFrame(q).sort_index() for q in (R, Z, W))


def load(first, stop):
    """Abroad price moves stand in for returns above bills, as in #163. QQQ: total return, and bills beside it."""
    raw, series = m.abroad(os.path.join(HERE, "..", "test-163", "world.csv.gz")), {}
    for n in MARKETS:
        days, close = raw[n]
        k = days <= stop
        series[n] = tidy(days[k], close[k])[:2]
    days, _, r, b = m.qqq()
    k = days <= stop
    series["QQQ"] = (days[k], (r - b)[k])
    return table(series, first, stop), pd.Series(b[k], days[k])


# ---------------------------------------------------------------- measuring
def alive(X, W):
    """Average of the window days less the average of the other days, for each market, their mean, and its t with each calendar month counted once."""
    x, w = X.to_numpy(float), W.to_numpy(float) == 1
    ok = np.isfinite(x)
    a, b = ok & w, ok & ~w
    ma, mb = (np.nanmean(np.where(q, x, np.nan), axis=0) for q in (a, b))
    e = np.where(a, (x - ma) / a.sum(0), np.where(b, -(x - mb) / b.sum(0), 0.0)).mean(axis=1)
    month = pd.Series(e).groupby(np.array([d[:7] for d in X.index])).sum().to_numpy()
    g = ma - mb
    return {"gap": float(g.mean()), "t": float(g.mean() / np.sqrt((month ** 2).sum())), "right": int((g > 0).sum()), "markets": dict(zip(X.columns, g.round(4).tolist()))}


def random_calendars(X, copies, seed=SEED):
    """The same measure for five sessions in a row from a random place in each month, the same place in every market."""
    x, months = X.to_numpy(float), np.array([d[:7] for d in X.index])
    code = np.unique(months, return_inverse=True)[1]
    ok = np.isfinite(x)
    front = pd.DataFrame(ok).groupby(code).cumsum().to_numpy()
    room = np.maximum(pd.DataFrame(ok).groupby(code).transform("sum").to_numpy() - (BEFORE + AFTER) + 1, 1)
    total, count, v, out, rng = np.where(ok, x, 0).sum(0), ok.sum(0), np.where(ok, x, 0), [], np.random.default_rng(seed)
    for _ in range(copies):
        start = 1 + np.floor(rng.random(code.max() + 1)[code][:, None] * room)
        own = ok & (front >= start) & (front < start + BEFORE + AFTER)
        a, n = (v * own).sum(0), own.sum(0)
        out.append((a / n - (total - a) / (count - n)).mean())
    return np.array(out)


def growth(r, years):
    return float(100 * np.expm1(np.log1p(r).sum() / years))


def account(R, W, bills, names, cost=COST, size=EXTRA):
    """Daily return of QQQ alone and of QQQ with the extra, which is split evenly over `names`. The extra pays its trades, and the bill rate plus 1.5% a year on what it borrows."""
    b = bills.reindex(R.index).fillna(0).to_numpy()
    core = R["QQQ"].fillna(0).to_numpy() + b
    own = W[list(names)].ffill().fillna(0).to_numpy() * size / len(names)    # a market that is closed keeps its position
    x = R[list(names)].fillna(0).to_numpy()
    traded = np.abs(np.diff(np.vstack([np.zeros(own.shape[1]), own]), axis=0))
    return core, core + (own * (x - BORROW / 100 / YEAR)).sum(1) - cost / 100 * traded.sum(1), b


def money(core, r, b, years):
    k = float(np.std(r - b) / np.std(core - b))
    same = b + k * (core - b) - max(k - 1, 0) * BORROW / 100 * years / len(core)
    g, h = growth(r, years), growth(core, years)
    return {"rule": g, "hold": h, "beyond_holding": g - h, "steady_share": k, "beyond_steady": g - growth(same, years), "fall": m.fall(r), "fall_holding": m.fall(core),
            "return_for_risk": float((r - b).mean() / np.std(r - b) * (len(r) / years) ** 0.5), "return_for_risk_holding": float((core - b).mean() / np.std(core - b) * (len(r) / years) ** 0.5)}


def span(days):
    return (pd.Timestamp(str(days[-1])) - pd.Timestamp(str(days[0]))).days / 365.25


def verdict(data, bills, versions=VERSIONS, halves=HALVES, copies=COPIES):
    R, Z, W = data
    abroad = alive(Z[list(MARKETS)], W[list(MARKETS)])
    proof = {f"alive abroad: t at least {T_ABROAD}": abroad["t"] >= T_ABROAD, f"alive abroad: right in at least {RIGHT_ABROAD} of {len(MARKETS)}": abroad["right"] >= RIGHT_ABROAD}
    out = {"abroad": abroad, "QQQ_alone": alive(Z[["QQQ"]], W[["QQQ"]]), "versions": {}}
    if copies:
        out["place_among_random_calendars"] = float((random_calendars(Z[list(MARKETS)], copies) < abroad["gap"]).mean())
        proof["not luck: abroad above 97.5% of random calendars"] = out["place_among_random_calendars"] >= LUCK
    days = R.index.to_numpy(str)
    for name, names in versions.items():
        core, r, b = account(R, W, bills, names)
        twice = account(R, W, bills, names, 2 * COST)[1]
        whole = money(core, r, b, span(days))
        parts = {n: money(core[k], r[k], b[k], span(days[k])) for n, x, y in halves for k in [(days >= x) & (days <= y)]}
        bars = {**proof, f"money: at least {AHEAD:.0f} point a year ahead of QQQ after costs": whole["beyond_holding"] >= AHEAD,
                "money: ahead of QQQ in both halves": all(v["beyond_holding"] > 0 for v in parts.values()),
                "not just borrowing: ahead of a steady share of QQQ with the same swing": whole["beyond_steady"] > 0,
                f"deepest fall at most {DEEPER:.0f} points deeper than QQQ": whole["fall"] <= whole["fall_holding"] + DEEPER,
                "still ahead of QQQ with twice the trading cost": growth(twice, span(days)) > whole["hold"]}
        out["versions"][name] = {"whole": whole, "halves": parts, "twice_the_cost": growth(twice, span(days)) - whole["hold"], "bars": {k: bool(v) for k, v in bars.items()}, "pass": bool(all(bars.values()))}
    out["pass"] = any(v["pass"] for v in out["versions"].values())
    return out


# ---------------------------------------------------------------- how good is the test? old years only
KNOWN = {"QQQ": (0.16, 0.21), "abroad": (0.05, 0.17)}                        # return above bills and swing a year since 2009, roughly, as already read in #162 to #164


def old_worlds():
    """January 1991 to December 2008. Before April 1999 the US market stands in for QQQ."""
    (R, _, W), _ = load("1991-01-01", "2008-12-31")
    d, _, r, _ = m.old_market()
    k = (d >= "1991-01-01")
    us, w = pd.Series(r[k], d[k]), pd.Series(window(d)[k].astype(float), d[k])
    late = R["QQQ"].index >= "1999-04-01"
    q, wq = (pd.concat([a, b[late].dropna()]) for a, b in ((us, R["QQQ"]), (w, W["QQQ"])))
    R, W = R.drop(columns="QQQ"), W.drop(columns="QQQ")
    days = R.index.union(q.index)
    return R.reindex(days).assign(QQQ=q.reindex(days)), W.reindex(days).assign(QQQ=wq.reindex(days))


def made_up(rng, R, W, strength):
    """216 months drawn in random order, all markets of a month together. The lead of the window is `strength` times the old one. Growth and swing are set to what is known since 2009."""
    month = np.array([d[:7] for d in R.index])
    x, w = R.to_numpy(float), W.to_numpy(float) == 1
    lead = np.nanmean(np.where(w, x, np.nan), 0) - np.nanmean(np.where(w, np.nan, x), 0)
    x = x - np.where(w, lead * (1 - strength), 0)
    drift, swing = (np.array([KNOWN["QQQ" if c == "QQQ" else "abroad"][k] for c in R.columns]) for k in (0, 1))
    k = swing / YEAR ** 0.5 / np.nanstd(x, 0)
    x = (x - np.nanmean(x, 0)) * k + drift / YEAR
    rows = {q: np.where(month == q)[0] for q in np.unique(month)}
    names, at, label = list(rows), [], []
    for t, p in enumerate(rng.integers(0, len(names), 216)):
        i = rows[names[p]]
        at.append(i)
        label += [f"{2009 + t // 12}-{t % 12 + 1:02d}-{j + 1:02d}" for j in range(len(i))]
    at = np.concatenate(at)
    r = pd.DataFrame(x[at], label, R.columns)
    z = r.apply(lambda c: pd.Series(sharp(c.dropna().to_numpy()), c.dropna().index)).reindex(label)
    return r, z, pd.DataFrame(np.where(np.isfinite(x[at]), w[at], np.nan), label, R.columns)


def power(worlds=400, versions={**VERSIONS, **SHOWN}):
    R, W = old_worlds()
    for s in (0.0, 0.25, 0.5, 0.75, 1.0):
        rng, v = np.random.default_rng(SEED), []
        for _ in range(worlds):
            q = made_up(rng, R, W, s)
            v.append(verdict(q, pd.Series(0.013 / YEAR, q[0].index), versions, copies=0))
        print(f"strength {s:.2f} | abroad {np.mean([x['abroad']['gap'] for x in v]):+.3f} swings a day (t {np.mean([x['abroad']['t'] for x in v]):+.1f}), QQQ {np.mean([x['QQQ_alone']['gap'] for x in v]):+.3f} (t {np.mean([x['QQQ_alone']['t'] for x in v]):+.1f}) ", flush=True)
        for n in versions:
            q = [x["versions"][n] for x in v]
            print(f"    {n:28s} passes {100 * np.mean([x['pass'] for x in q]):3.0f}% | beyond QQQ {np.mean([x['whole']['beyond_holding'] for x in q]):+.1f}, beyond a steady share {np.mean([x['whole']['beyond_steady'] for x in q]):+.1f}, fall deeper by {np.mean([x['whole']['fall'] - x['whole']['fall_holding'] for x in q]):+.1f} | each bar "
                  + ", ".join(f"{100 * np.mean([x['bars'][k] for x in q]):.0f}%" for k in q[0]["bars"]), flush=True)
    print("bars in this order:", "; ".join(q[0]["bars"]))


# ---------------------------------------------------------------- commands
def show(name, v):
    w = v["whole"]
    print(f"\n{name}: {w['rule']:.1f}% a year, QQQ {w['hold']:.1f}%, ahead {w['beyond_holding']:+.2f} | ahead of a steady {w['steady_share']:.2f} QQQ {w['beyond_steady']:+.2f} | deepest fall {w['fall']:.0f}%, QQQ {w['fall_holding']:.0f}% | "
          f"return for risk {w['return_for_risk']:.2f}, QQQ {w['return_for_risk_holding']:.2f} | twice the cost {v['twice_the_cost']:+.2f}")
    for n, q in v["halves"].items():
        print(f"  {n}: ahead {q['beyond_holding']:+.2f}, of a steady share {q['beyond_steady']:+.2f}")
    for k, ok in v["bars"].items():
        print("  pass" if ok else "  MISS", k)


def run(out, daily):
    data, bills = load(FIRST, STOP)
    v = verdict(data, bills)
    a, q = v["abroad"], v["QQQ_alone"]
    print(f"{data[0].index[0]} to {data[0].index[-1]}. Window days less other days, in units of each market's own swing")
    print(f"  abroad {a['gap']:+.3f} (t {a['t']:+.2f}), right in {a['right']} of {len(MARKETS)}, above {100 * v['place_among_random_calendars']:.1f}% of {COPIES} random calendars | {a['markets']}")
    print(f"  QQQ {q['gap']:+.3f} (t {q['t']:+.2f})")
    for n, x in v["versions"].items():
        show(n, x)
    shown = verdict(data, bills, SHOWN, copies=0)["versions"]
    for n, x in shown.items():
        show(n + ", shown only", x)
    v["shown_only"] = shown
    for n, x, y in HALVES:
        k = (data[1].index >= x) & (data[1].index <= y)
        v[f"abroad {n}"] = z = alive(data[1][k][list(MARKETS)], data[2][k][list(MARKETS)])
        print(f"abroad {n}: {z['gap']:+.3f} (t {z['t']:+.2f}), right in {z['right']}")
    front = {k: [places(d.index[np.isfinite(d.to_numpy(float))].to_numpy(str)) for d in (data[1][n] for n in MARKETS)] for k in ("x",)}["x"]
    X = [data[1][n].dropna().to_numpy(float) for n in MARKETS]
    v["by_place"] = {**{f"-{k}": round(float(np.mean([x[f[1] == -k].mean() for f, x in zip(front, X)])), 3) for k in range(8, 0, -1)}, **{f"+{k}": round(float(np.mean([x[f[0] == k].mean() for f, x in zip(front, X)])), 3) for k in range(1, 9)}}
    print("abroad, average return in swings by place in the month:", v["by_place"])
    print("\nTEST #168:", "PASS. Next: the same with a real fund (funds), then Ani's yes or no." if v["pass"] else "NOT A PASS. Closed.")
    if out:
        json.dump(v, open(out, "w"), indent=1)
    if daily:
        core, r, b = account(*(data[k] for k in (0, 2)), bills, MARKETS)
        pd.DataFrame({"qqq": core.round(7), "rule": r.round(7), "bills": b.round(8)}, index=pd.Index(data[0].index, name="day")).to_csv(daily, compression={"method": "gzip", "mtime": 1})


def funds(path):
    """After a pass only. QQQ and one fund on markets abroad, both at their adjusted closes on the New York calendar. Needs name,day,close as pull_world.py writes it."""
    raw = m.abroad(path)
    for name in ("EFA", "VEU"):
        if name not in raw:
            continue
        series = {}
        for n in (name, "QQQ"):
            days, close = raw[n]
            r = np.concatenate([[0.0], close[1:] / close[:-1] - 1])
            k = days <= STOP
            series[n] = (days[k], r[k] - pd.Series(m.daily_bills(days[k])).bfill().to_numpy())
        R, Z, W = table(series, FIRST, STOP)
        core, r, b = account(R, W, pd.Series(m.daily_bills(R.index.to_numpy(str)), R.index), (name,))
        a = alive(Z[[name]], W[[name]])
        w = money(core, r, b, span(R.index.to_numpy(str)))
        print(f"{name}: window days less other days {a['gap']:+.3f} swings (t {a['t']:+.2f}) | ahead of QQQ {w['beyond_holding']:+.2f} a year, of a steady share {w['beyond_steady']:+.2f}, deepest fall {w['fall']:.0f}% against {w['fall_holding']:.0f}%",
              "| ahead on both" if min(w["beyond_holding"], w["beyond_steady"]) > 0 else "| NOT ahead on both")


def selftest():
    d = np.array(["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07", "2020-01-08", "2020-01-30", "2020-01-31", "2020-02-03", "2020-02-04", "2020-02-05", "2020-02-06", "2020-02-07"])
    assert window(d).tolist() == [True, True, True, False, False, True, True, True, True, True, False, False], "window"
    rng = np.random.default_rng(1)
    r = 0.01 * rng.standard_normal(400)
    late = r.copy()
    late[300:] *= 5
    assert np.array_equal(sharp(r)[:300], sharp(late)[:300], equal_nan=True) and abs(sharp(r)[100] - r[100] / r[40:100].std(ddof=1)) < 1e-12, "swing uses later days"
    R = pd.DataFrame({"X": [0.02, np.nan, -0.01], "Y": [0.01, 0.03, 0.0], "QQQ": [0.01, -0.02, 0.005]}, list("abc"))
    W = pd.DataFrame({"X": [1.0, np.nan, 0.0], "Y": [0.0, 1.0, 1.0]}, list("abc"))
    core, got, _ = account(R, W, pd.Series(0.0, R.index), ("X", "Y"))
    fee, loan = 0.25 * COST / 100, 0.25 * BORROW / 100 / YEAR
    by_hand = [0.01 + 0.25 * 0.02 - loan - fee, -0.02 + 0.25 * 0.03 - 2 * loan - fee, 0.005 + 0.0 - loan - fee]                 # X is closed on day b: kept, no return, borrowed money still costs
    assert np.allclose(got, by_hand) and np.allclose(core, R["QQQ"]), "account"
    R, W = old_worlds()
    rng = np.random.default_rng(5)
    count = lambda s, n: sum(verdict(made_up(rng, R, W, s), pd.Series(0.0, R.index[:1]), copies=0)["pass"] for _ in range(n))       # noqa: E731
    none, strong = count(0.0, 60), count(1.5, 30)
    assert none <= 3 and strong >= 25, (none, strong)
    print(f"self-test passed: no effect {none} of 60 pass, one and a half times the old effect {strong} of 30")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=("selftest", "power", "run", "funds"))
    for k in ("--out", "--daily", "--data"):
        p.add_argument(k)
    a = p.parse_args()
    {"selftest": selftest, "power": power, "run": lambda: run(a.out, a.daily), "funds": lambda: funds(a.data)}[a.what]()


if __name__ == "__main__":
    main()
