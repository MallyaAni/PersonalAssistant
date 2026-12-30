#!/usr/bin/env python3
"""Test #145 scorer. Written and locked before any signal was joined to a return.

  python3 score.py --stage 1     rows_stage1.csv.gz                    [--out DIR]
  python3 score.py --stage final rows_stage1.csv.gz rows_stage2.csv.gz [--out DIR]

One line per stock and date: date, ticker, sic, beta, vol, size, mom, value,
share_growth, profit, growth, ret20, ret60. Signals are known one session before
the returns start. All results are percentage points per 20 sessions.
Rules and bars: ../test-145-registration.md
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

COST = 0.10          # points for each unit of weight bought or sold
BAR_T = 2.4          # three ideas share one 2.5% chance of a false pass
BAR_SIZE = 0.30      # points per 20 sessions, after cost
STOP_T = 0.5         # stage 1: below this an idea is closed
MIN_NAMES = 100
IDEAS = {"1 value as a score": "value", "2 share-count growth as a veto": "share_growth",
         "5 profitability, value held equal": "profit"}


def ranks(x):
    """Ranks spread evenly from -0.5 to +0.5."""
    return x.rank() / (len(x) + 1) - 0.5


def unit(w):
    """One unit long, one unit short."""
    w = w - w.mean()
    return w / w.abs().sum() * 2


def weights(d, signal):
    if signal == "share_growth":                       # heavy issuers against everyone else
        x = d.share_growth.dropna()
        if len(x) < MIN_NAMES:
            return None
        flag = x.rank(ascending=False) <= 0.20 * len(x)
        return pd.Series(np.where(flag, -1 / flag.sum(), 1 / (~flag).sum()), x.index)
    if signal == "profit":                             # the part of the profit rank that value does not explain
        x = d[["profit", "value"]].dropna()
        if len(x) < MIN_NAMES:
            return None
        p, v = ranks(x.profit), ranks(x.value)
        return unit(p - v * (p * v).sum() / (v * v).sum())
    x = d[signal].dropna()
    return unit(ranks(x)) if len(x) >= MIN_NAMES else None


def matched(d, ret, cap, extra=()):
    """Return left over after what names of the same beta and volatility did, in points."""
    x = d.dropna(subset=["beta", "vol", ret, *extra])
    y = 100 * x[ret].clip(-1, cap)
    X = [np.ones(len(x)), x.beta, x.vol, x.beta * x.vol, *(x[c] for c in extra)]
    X = np.column_stack([np.asarray(c, float) for c in X])
    X[:, 1:] = (X[:, 1:] - X[:, 1:].mean(0)) / X[:, 1:].std(0)
    return y - X @ np.linalg.lstsq(X, y.to_numpy(), rcond=None)[0]


def series(days, signal, ret="ret20", cap=1.0, extra=(), drop=lambda d: d):
    """One number per date: gross spread, trading cost, net."""
    out, old = [], pd.Series(dtype=float)
    for day, d in days:
        d = drop(d)
        e = matched(d, ret, cap, extra)
        w = weights(d.loc[e.index], signal)
        if w is None:
            continue
        gross = float((w * e.reindex(w.index)).sum())
        cost = COST * float(w.sub(old, fill_value=0).abs().sum())
        out.append((day, gross, cost, gross - cost, len(w)))
        old = w
    return pd.DataFrame(out, columns=["date", "gross", "cost", "net", "names"]).set_index("date")


def stat(x):
    x = np.asarray(x, float)
    if len(x) < 2:
        return {"dates": len(x), **dict.fromkeys(("mean", "se", "t", "low90", "high90"), float("nan"))}
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(len(x))
    return {"dates": len(x), "mean": m, "se": se, "t": m / se, "low90": m - 1.645 * se, "high90": m + 1.645 * se}


def sides(days, signal):
    """The best 30% and the worst 30% against all names that have the signal."""
    best, worst = [], []
    for _, d in days:
        e = matched(d, "ret20", 1.0)
        x = d.loc[e.index, signal].dropna()
        if len(x) < MIN_NAMES:
            continue
        p, e = x.rank(pct=True), e.reindex(x.index)
        best.append(e[p > 0.7].mean() - e.mean())
        worst.append(e[p <= 0.3].mean() - e.mean())
    return stat(best), stat(worst)


def weakest_without_industry(days, signal):
    codes = sorted({c for _, d in days for c in d.sic.str[:2].unique()})
    got = {c: series(days, signal, drop=lambda d, c=c: d[d.sic.str[:2] != c]).net for c in codes}
    c = min(got, key=lambda k: got[k].mean())
    return {"industry": c, **stat(got[c])}


def random_scores(days, flag, n=1000, seed=145):
    """t values of worthless scores that stay with a company and lean on its industry."""
    rng = np.random.default_rng(seed)
    names = sorted({t for _, d in days for t in d.index})
    codes = sorted({c for _, d in days for c in d.sic.str[:2].unique()})
    a, b = rng.normal(size=(len(names), n)), rng.normal(size=(len(codes), n))
    ni, ci = {t: i for i, t in enumerate(names)}, {c: i for i, c in enumerate(codes)}
    out = []
    for _, d in days:
        e = matched(d, "ret20", 1.0)
        s = a[[ni[t] for t in e.index]] + 0.7 * b[[ci[c] for c in d.loc[e.index].sic.str[:2]]]
        r = s.argsort(0).argsort(0) + 1.0
        if flag:
            top = r > 0.8 * len(e)
            w = np.where(top, -1 / top.sum(0), 1 / (~top).sum(0))
        else:
            w = r / (len(e) + 1) - 0.5
            w = w / np.abs(w).sum(0) * 2
        out.append(e.to_numpy() @ w)
    x = np.array(out)
    return x.mean(0) / (x.std(0, ddof=1) / np.sqrt(len(x)))


def read(path):
    r = pd.read_csv(path, dtype={"sic": str, "ticker": str}, keep_default_na=False, na_values=[""])
    r["sic"] = r.sic.str.zfill(4)
    if r.duplicated(["date", "ticker"]).any():
        raise SystemExit("duplicate rows")
    return [(day, d.set_index("ticker")) for day, d in r.groupby("date", sort=True)]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--stage", choices=["1", "final"], required=True)
    a.add_argument("--out", default=".")
    a.add_argument("rows", nargs="+")
    a = a.parse_args()
    parts = [read(p) for p in a.rows]
    if (a.stage == "1") != (len(parts) == 1):
        raise SystemExit("stage 1 takes one file, the final read takes two")
    days = [x for p in parts for x in p]
    if len({d for d, _ in days}) != len(days):
        raise SystemExit("the two files share a date")
    noise = {flag: random_scores(days, flag) for flag in (False, True)}
    res, dates = {"stage": a.stage, "random_scores": {}}, {}
    for flag, t in noise.items():
        res["random_scores"]["flag" if flag else "rank"] = {
            "spread_of_t": float(t.std()), "share_over_2.4": float((t >= BAR_T).mean()),
            "t_needed": float(max(BAR_T, np.quantile(t, 0.992)))}
    print(f"{len(days)} dates, {days[0][0]} to {days[-1][0]}, about {int(np.mean([len(d) for _, d in days]))} stocks a date")
    up = {day for day, d in days if d.mom.median() > 0}       # most stocks up over the past year, known at the time
    for name, sig in IDEAS.items():
        flag = sig == "share_growth"
        s = series(days, sig)
        r = stat(s.net)
        r.update(gross=float(s.gross.mean()), cost=float(s.cost.mean()), names=int(s.names.mean()),
                 t_needed=res["random_scores"]["flag" if flag else "rank"]["t_needed"])
        r["by_stage"] = [stat(s.net[s.index.isin([d for d, _ in p])]) for p in parts]
        cut = len(s) // 2
        r["halves"] = [stat(s.net.iloc[:cut]), stat(s.net.iloc[cut:])]
        r["cost_2.5_times_higher"] = stat(s.gross - 2.5 * s.cost)
        r["rising_market"], r["falling_market"] = stat(s.net[s.index.isin(up)]), stat(s.net[~s.index.isin(up)])
        r["size_and_momentum_matched"] = stat(series(days, sig, extra=("size", "mom")).net)
        r["weakest_without_one_industry"] = weakest_without_industry(days, sig)
        if flag:
            r["heavy_issuers"] = stat(list(heavy_issuers(days)))
        else:
            r["best_30"], r["worst_30"] = sides(days, sig)
        long = series([x for p in parts for x in p[::3] if x[1].ret60.notna().any()], sig, "ret60", 2.0)
        r["held_60_sessions"] = stat(long.net / 3)
        useful = r["heavy_issuers"]["mean"] < 0 if flag else r["best_30"]["mean"] > 0
        bars = {"t": r["t"] >= r["t_needed"], "size": r["mean"] >= BAR_SIZE,
                "both_stages": all(x["mean"] > 0 for x in r["by_stage"]),
                "size_and_momentum": r["size_and_momentum_matched"]["mean"] > 0,
                "any_industry_out": r["weakest_without_one_industry"]["mean"] > 0,
                "useful_side": useful}
        if a.stage == "1":
            r["outcome"] = "CLOSED" if r["t"] < STOP_T else "GOES TO STAGE 2"
        else:
            r["bars"] = {k: bool(v) for k, v in bars.items()}
            r["outcome"] = ("PASS" if all(bars.values()) else
                            "FAIL: no useful edge" if r["high90"] < BAR_SIZE else "FAIL: not proven")
        res[name], dates[name] = r, s
        print(f"\nIdea {name}: {r['outcome']}")
        print(f"  after cost {r['mean']:+.2f}  t {r['t']:+.2f}  90% range {r['low90']:+.2f} to {r['high90']:+.2f}  "
              f"({r['dates']} dates, {r['names']} stocks, cost {r['cost']:.2f}, t needed at the end {r['t_needed']:.2f})")
        print(f"  halves {r['halves'][0]['mean']:+.2f} / {r['halves'][1]['mean']:+.2f}   matched on size and momentum too "
              f"{r['size_and_momentum_matched']['mean']:+.2f}   without its best industry "
              f"({r['weakest_without_one_industry']['industry']}) {r['weakest_without_one_industry']['mean']:+.2f}")
        print(f"  rising market {r['rising_market']['mean']:+.2f} ({r['rising_market']['dates']} dates)   falling "
              f"{r['falling_market']['mean']:+.2f} ({r['falling_market']['dates']})   at 2.5 times the cost "
              f"{r['cost_2.5_times_higher']['mean']:+.2f}")
        print(("  heavy issuers against all " + f"{r['heavy_issuers']['mean']:+.2f}" if flag else
               f"  best 30% {r['best_30']['mean']:+.2f}   worst 30% {r['worst_30']['mean']:+.2f}") +
              f"   held 60 sessions {r['held_60_sessions']['mean']:+.2f} per 20 (t {r['held_60_sessions']['t']:+.2f})")
    print("\nFor comparison, no bar:")
    for lab, sig in (("12-month momentum", "mom"), ("revenue growth", "growth")):
        r = stat(series(days, sig).net)
        res["compare " + lab] = r
        print(f"  {lab:20s} {r['mean']:+.2f}  t {r['t']:+.2f}")
    print("  worthless scores: " + ", ".join(
        f"{k} t spread {v['spread_of_t']:.2f}, over 2.4 {100 * v['share_over_2.4']:.1f}%" for k, v in res["random_scores"].items()))
    os.makedirs(a.out, exist_ok=True)
    json.dump(res, open(f"{a.out}/results-stage-{a.stage}.json", "w"), indent=1)
    pd.concat(dates, names=["idea"]).to_csv(f"{a.out}/dates-stage-{a.stage}.csv", float_format="%.5f")


def heavy_issuers(days):
    """The flagged 20% against all names with a share-growth figure."""
    for _, d in days:
        e = matched(d, "ret20", 1.0)
        w = weights(d.loc[e.index], "share_growth")
        if w is not None:
            e = e.reindex(w.index)
            yield e[w < 0].mean() - e.mean()


if __name__ == "__main__":
    main()
