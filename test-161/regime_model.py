#!/usr/bin/env python3
"""Test #161: one look at the later years for a model that adapts to the market. Same stocks, inputs, trees and later years as Test #158.

  python3 regime_model.py selftest
  python3 regime_model.py picks --plan ../test-158/plan.json              dates and names, reads no result
  python3 regime_model.py run   --plan ../test-158/plan.json --out .      the verdict

The tested way: two models, one learned from days when the list stood above its 200-day average, one from days below it. The state of a day is
read at that day's close, so nothing is labelled afterwards. Two more ways are shown without a bar: learning from the last three years only, and
recent weeks counting more. All of them, and the plain way, are the average of five runs with different seeds. Rules and bars: ../test-161-registration.md
"""
import argparse
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("test-158", "test-155"):
    sys.path.insert(0, os.path.join(HERE, "..", d))
import pick_model as pm  # noqa: E402

warnings.filterwarnings("ignore")
SEEDS, BAR, BAR_T, BETTER_T, STATE = (1, 2, 3, 4, 5), 0.30, 3.0, 2.0, 4       # column 4 of the inputs: the list against its 200-day average
WAYS = {"plain": {}, "by_state": dict(split=True), "last_three_years": dict(years=3), "half_after_one_year": dict(half=1.0)}


def fit(parts, before, split=False, years=None, half=None, small=False):
    """Learns from every row whose answer was complete before the given date. Each date counts the same, times what its age allows."""
    import lightgbm
    X, y, made = (np.concatenate([p[k][p["done"] < before] for p in parts]) for k in ("X", "y", "made"))
    _, at, n = np.unique(made, return_inverse=True, return_counts=True)
    age = (pd.Timestamp(before) - pd.to_datetime(np.unique(made))).days.to_numpy() / 365.25
    w = (0.5 ** (age / half) if half else np.where(age <= (years or 999), 1.0, 0.0))[at] / n[at]

    def train(k):
        settings = dict(pm.TREES, min_child_samples=300 if small else min(2000, max(300, int(k.sum() / 100))))
        return [lightgbm.LGBMRegressor(**dict(settings, random_state=s)).fit(X[k], y[k], sample_weight=w[k] / w[k].mean()).booster_ for s in SEEDS]
    runs = {}
    for side in (True, False) if split else (None,):
        k = (w > 0) & ((X[:, STATE] > 0) == side if split else True)
        runs[side] = train(k if len(np.unique(at[k])) >= 40 else w > 0)       # too few such days so far: learn from all of them

    def predict(x):                                                           # one date at a time, so one state
        return np.mean([(q := b.predict(x)).argsort(kind="stable").argsort() for b in runs[bool(x[0, STATE] > 0) if split else None]], axis=0)
    return {"predict": predict, "rows": len(y)}


def walk(past, sources, scope, models, small=False, **how):
    """As in Test #158: trained anew for every calendar year on everything finished by November 25, then its picks for that year."""
    learned, out = list(past), []
    for w, start, stop in sources:
        P, own = [], pm.sample(w, start, stop)
        for y in sorted({d[:4] for d in w["days"] if start <= d <= stop}):
            if y not in models:
                models[y] = fit([*learned, own], f"{int(y) - 1}-11-26", small=small, **how)
            P += pm.picks(w, models[y], max(start, f"{y}-01-01"), min(stop, f"{y}-12-31"), scope)
        learned.append(own)
        out.append(P)
    return out


def verdict(sources, P, base, draws=1000):
    """P, base: the picks of the tested and of the plain way on the same days."""
    d, b = (pm.join([pm.series(w, p) for (w, *_), p in zip(sources, k)]) for k in (P, base))
    v = pm.verdict(d, pm.worthless(sources, P, d, draws))
    gap, year = 100 * pm.AHEAD * (d["best"] - b["best"]) - d["best_cost"] + b["best_cost"], np.array([x[:4] for x in d["days"]])
    v["less_plain"] = {k: dict(zip(("net", "t"), map(float, pm.g.tstat(gap[s])))) for k, s in (("all", year > "0"), ("to_2020", year <= "2020"), ("from_2021", year > "2020")) if s.sum() > 60}
    old = v.pop("bars")
    v["bars"] = {"beats holding the group by 0.30 after costs, t 3.0": bool(v["model"]["net"] >= BAR and v["model"]["t"] >= BAR_T),
                 **{k: old[k] for k in ("both periods above zero", "above zero beyond market exposure", "above 97.5% of worthless picks")},
                 "better than the plain way on the same days, t 2.0": bool(v["less_plain"]["all"]["net"] > 0 and v["less_plain"]["all"]["t"] >= BETTER_T)}
    v["pass"] = all(v["bars"].values())
    return v


def line(name, v):
    part = lambda m: f"{m['net']:+.2f} (t {m['t']:+.1f})"                     # noqa: E731
    against = "" if name == "plain" else f" | less plain {part(v['less_plain']['all'])}, from 2021 {part(v['less_plain']['from_2021'])}"
    return f"{name:20s} {part(v['model'])} | to 2020 {part(v['to_2020'])} | from 2021 {part(v['from_2021'])}{against}"


def selftest():
    cut, start = "2018-06-29", "2018-08-01"

    def trial(w, past, how):
        src = [(w, start, "2020-06-30"), (w, "2020-07-01", "9")]
        base, P = walk(past, src, "jumpy", {}, small=True), walk(past, src, "jumpy", {}, small=True, **how)
        return P, verdict(src, P, base, 100)
    for seed in range(4):
        w = pm.world(*pm.fake(seed))
        v = trial(w, [pm.sample(w, "0", cut)], WAYS["by_state"])[1]
        print(f"no pattern, seed {seed}: {v['model']['net']:+.2f} (t {v['model']['t']:+.1f}), pass {v['pass']}")
        assert not v["pass"]
    w = pm.world(*pm.fake(9, edge=2.0))                                       # calm strong names lead above the 200-day average and lag below it
    past = [pm.sample(w, "0", cut)]
    for name in WAYS:
        P, v = trial(w, past, WAYS[name])
        print("a pattern that flips with the market,", line(name, v))
        if name == "by_state":
            assert v["model"]["t"] > 3 and v["less_plain"]["all"]["net"] > -0.1
            kept = P
    at = kept[0][60]["i"]                                                    # change everything after one date: nothing before it may move
    z, vix = pm.fake(9, edge=2.0)
    r = np.random.default_rng(0)
    z["c"][at + 1:] *= 1.7
    z["total"][at + 1:], vix[at + 1:] = r.normal(0, 0.03, z["total"][at + 1:].shape), 60.0
    Q = walk(past, [(pm.world(z, vix), start, "2020-06-30")], "jumpy", {}, small=True, split=True)
    assert all((q["best"] == p["best"]).all() for q, p in zip(Q[0][:61], kept[0][:61]))
    print("no pick changes when every later price is changed, yearly retraining included")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["selftest", "picks", "run"])
    a.add_argument("--plan")
    a.add_argument("--out")
    x = a.parse_args()
    if x.mode == "selftest":
        return selftest()
    plan, here = json.load(open(x.plan)), os.path.dirname(os.path.abspath(x.plan))
    find = lambda p: os.path.expanduser(p) if os.path.isabs(os.path.expanduser(p)) else os.path.join(here, p)      # noqa: E731
    past = []
    for p in plan["past"]:
        q = np.load(find(p))
        past.append({"X": np.column_stack([q["ranks"] / 2e4, q["regime"][q["at"]]]).astype("float32"), "y": (q["y"] / 2e4).astype("float32"), "made": q["made"][q["at"]], "done": q["done"][q["at"]]})
    sources = [(pm.load(find(s["bars"]), find(plan["vix"])), s["start"], s["stop"]) for s in plan["sources"]]
    models, results = {k: {} for k in WAYS}, {}
    for scope in pm.SCOPES:
        P = {k: walk(past, sources, scope, models[k], **how) for k, how in WAYS.items()}
        rows = [(w["days"][r["i"]], w["market"][r["i"]]) for (w, *_), p in zip(sources, P["plain"]) for r in p]
        print(f"== {scope}: {len(rows)} dates {rows[0][0]} to {rows[-1][0]}, below the 200-day average {np.mean([m <= 0 for _, m in rows]):.0%}")
        print("   picks", {k: pm.digest([r for p in v for r in p])[:16] for k, v in P.items()}, flush=True)
        if x.mode == "picks":
            continue
        results[scope] = {k: verdict(sources, P[k], P["plain"], 1000 if k == "by_state" else 200) for k in WAYS}
        for k, v in results[scope].items():
            if k != "by_state":                                              # only the tested way has bars
                v.pop("bars"), v.pop("pass"), k == "plain" and v.pop("less_plain")
            print(line(k, v), "\n      by year", {str(y): n for y, n in v["by_year"].items()})
        v = results[scope]["by_state"]
        print("bars", json.dumps(v["bars"]), "PASS" if v["pass"] else "not a pass", flush=True)
    if results:
        json.dump(results, open(f"{x.out}/results.json", "w"), indent=1)
    return None


if __name__ == "__main__":
    main()
