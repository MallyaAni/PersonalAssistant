#!/usr/bin/env python3
"""Test #158: a small model that ranks stocks for the next 20 sessions. Learned on old years, retrained every January, tested on unseen years.

  python3 pick_model.py selftest
  python3 pick_model.py prepare --bars FILE.npz --vix vix.csv --start D --stop D --out rows-X.npz       training rows of one source
  python3 pick_model.py picks   --plan plan.json                                       dates and names, reads no result
  python3 pick_model.py run     --plan plan.json --out DIR                             the verdict

Six inputs, known at the close and built from daily returns alone: twelve-month strength (last month left out), the 21-day trend and the
distance to the 52-week closing high, both in units of the stock's swing, the 60-day swing itself (each ranked against the list), the market
against its 200-day average, and VIX against its ten-day average. The model is 150 small trees. Needs numpy, pandas and lightgbm.

plan.json lists the sources in time order. Each January the model is trained from scratch on every earlier row whose 20-session answer was
complete by November 25. Rules and bars: ../test-158-registration.md
"""
import argparse
import csv
import hashlib
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-155"))
import leaders as g  # noqa: E402
import worlds  # noqa: E402

warnings.filterwarnings("ignore")
INPUTS = ("strength", "trend", "high", "swing", "market", "vix")
RANKED = INPUTS[:4]
AHEAD, EVERY, FLOOR, MIN_NAMES = 20, 5, 20e6, 150
TREES = dict(n_estimators=150, learning_rate=0.05, max_depth=3, num_leaves=8, min_child_samples=2000, subsample=0.5, subsample_freq=1,
             colsample_bytree=0.6, reg_lambda=100, random_state=1, n_jobs=2, verbose=-1, deterministic=True, force_row_wise=True)
BAR, BAR_T = 0.30, 2.2                                                       # two questions are asked, so 2.2 and not 2.0
SCOPES = ("jumpy", "all")                                                    # the jumpiest third of the list, or the whole list


# ---------------------------------------------------------------- inputs
def roll(x, n, how, need):
    return getattr(pd.DataFrame(x).rolling(n, min_periods=need), how)().to_numpy()


def lag(x, k):
    out = np.full_like(x, np.nan, dtype=float)
    out[k:] = x[:-k]
    return out


def vix_series(path, days):
    v = {r["DATE"]: float(r["CLOSE"]) for r in csv.DictReader(open(path))}
    out, last = [], np.nan
    for d in days:
        last = v.get(d, last)
        out.append(last)
    return np.array(out)


def world(z, vix):
    """Everything known at each close. Marked names (the board) are kept apart: they never enter the list or its averages.

    z holds either bars (c, v, total, lookalike) or the returns of Test #153 (points, entry, listed)."""
    if "points" in z:                                                        # test-153/later-prices.npz: returns and a list redrawn every 20 sessions
        R = np.where(z["points"] == -32768, np.nan, z["points"] / 1e4)
        listed, days, marked = np.zeros(R.shape, bool), z["dates"].astype(str), np.zeros(R.shape[1], bool)
        for k, i in enumerate(z["entry"]):
            listed[i:(z["entry"][k + 1] if k + 1 < len(z["entry"]) else len(R))] = z["listed"][k]
        on = listed & np.isfinite(R)
    else:
        c, v, R = (z[k].astype(float) for k in ("c", "v", "total"))
        days, marked = z["days"].astype(str), z["lookalike"]
        with np.errstate(all="ignore"):
            on = (roll(c * v, 20, "median", 15) >= FLOOR) & (roll(np.isfinite(c).astype(float), 120, "sum", 100) >= 100) & np.isfinite(c)
    R, _ = worlds.clean(R)
    log = np.clip(np.log1p(np.clip(np.nan_to_num(R), -0.95, 20)), -3, 1.4)
    level = np.where(np.isfinite(R) | on, np.cumsum(log, axis=0), np.nan)
    with np.errstate(all="ignore"):
        swing = roll(np.where(np.isfinite(R), np.clip(log, -0.7, 0.7), np.nan), 60, "std", 45)
        average = np.log(pd.DataFrame(np.exp(level)).ewm(span=21, min_periods=21).mean().to_numpy())
        x = {"strength": lag(level, 21) - lag(level, 252), "trend": (level - average) / swing, "high": (level - roll(level, 252, "max", 200)) / swing, "swing": swing}
    main = on & ~marked[None, :]
    before = np.vstack([np.zeros((1, main.shape[1]), bool), main[:-1]]) & np.isfinite(R)
    n = before.sum(axis=1)
    day = np.where(n >= 50, np.where(before, np.clip(np.nan_to_num(R), -0.95, 5), 0).sum(axis=1) / np.maximum(n, 1), 0.0)
    market = np.cumsum(np.log1p(day))
    return {"R": R, "log": log, "on": on, "marked": marked, "x": x, "days": days, "names": z["names"].astype(str),
            "market": market - pd.Series(market).rolling(200).mean().to_numpy(), "vix": vix / pd.Series(vix).rolling(10).mean().to_numpy()}


def rows(w, i):
    """One formation date: listed names, their six inputs, and the marked names ranked against the same list."""
    good = w["on"][i] & np.all([np.isfinite(w["x"][k][i]) for k in RANKED], axis=0)
    names = np.where(good & ~w["marked"])[0]
    if len(names) < MIN_NAMES or not np.isfinite(w["market"][i]) or not np.isfinite(w["vix"][i]):
        return None
    marked = np.where(good & w["marked"])[0]

    def table(who):
        cols = []
        for k in RANKED:
            ref = np.sort(w["x"][k][i][names])
            cols.append((np.searchsorted(ref, w["x"][k][i][who], "left") + np.searchsorted(ref, w["x"][k][i][who], "right")) / (2 * len(ref)) - 0.5)
        return np.column_stack([*cols, np.full(len(who), w["market"][i]), np.full(len(who), w["vix"][i])]).astype("float32")
    return names, table(names), marked, table(marked) if len(marked) else np.zeros((0, 6), "float32")


# ---------------------------------------------------------------- training
def sample(w, start, stop):
    """Weekly training rows with their answers: the 20-session return per unit of swing, ranked within the date."""
    X, y, made, done = [], [], [], []
    path = np.cumsum(w["log"], axis=0)
    for i in range(260, len(w["days"]) - AHEAD - 2, EVERY):
        if not start <= w["days"][i] <= stop:
            continue
        r = rows(w, i)
        if r is None:
            continue
        names, x, *_ = r
        ahead = np.expm1(path[i + 1 + AHEAD][names] - path[i + 1][names]) / w["x"]["swing"][i][names]
        X.append(x)
        y.append(ahead.argsort().argsort() / (len(ahead) - 1) - 0.5)
        made.append(np.full(len(names), w["days"][i]))
        done.append(np.full(len(names), w["days"][i + 1 + AHEAD]))
    return {"X": np.vstack(X), "y": np.concatenate(y).astype("float32"), "made": np.concatenate(made), "done": np.concatenate(done)}


def fit(parts, before, small=False):
    """Trains on every row whose answer was complete before the given date. Each date counts the same."""
    import lightgbm
    keep = [p["done"] < before for p in parts]
    X, y = np.vstack([p["X"][k] for p, k in zip(parts, keep)]), np.concatenate([p["y"][k] for p, k in zip(parts, keep)])
    weight = []
    for p, k in zip(parts, keep):
        _, at, n = np.unique(p["made"][k], return_inverse=True, return_counts=True)
        weight.append(1 / n[at])
    weight = np.concatenate(weight)
    settings = dict(TREES, min_child_samples=300) if small else TREES
    booster = lightgbm.LGBMRegressor(**settings).fit(X, y, sample_weight=weight / weight.mean()).booster_
    return {"predict": booster.predict, "rows": len(y), "dates": int(sum(len(np.unique(p["made"][k])) for p, k in zip(parts, keep)))}


# ---------------------------------------------------------------- picks and results
def fixed(x):
    """The best rule without a model, from the same parts: strong, near its high, calm."""
    return x[:, 0] + x[:, 2] - x[:, 3]


def picks(w, model, start, stop, scope="jumpy"):
    out = []
    first, last = max(260, int(np.searchsorted(w["days"], start))), min(len(w["days"]) - AHEAD - 3, int(np.searchsorted(w["days"], stop, side="right")) - 1)
    for i in range(first, last + 1, EVERY):
        r = rows(w, i)
        if r is None:
            continue
        names, x, marked, xm = r
        inside = x[:, 3] > 1 / 6 if scope == "jumpy" else np.ones(len(x), bool)      # the third with the widest swing
        group, score, rule = names[inside], model["predict"](x[inside]), fixed(x[inside])
        n = max(1, int(round(0.20 * len(group))))
        by_model, by_rule = group[np.argsort(-score, kind="stable")], group[np.argsort(-rule, kind="stable")]
        out.append({"i": i, "list": group, "best": by_model[:n], "worst": by_model[-n:], "rule": by_rule[:n],
                    "marked": marked, "marked_score": model["predict"](xm) if len(marked) else np.zeros(0)})
    return out


def walk(past, sources, scope, small=False, models=None):
    """Trains anew for every calendar year and picks for it. past: rows from years before the test. sources: (world, start, stop) in time order.

    Returns the picks of each source. models caches the yearly fits, which do not depend on the scope."""
    models, learned, out = {} if models is None else models, list(past), []
    for w, start, stop in sources:
        P, own = [], sample(w, start, stop)                                  # a source teaches later years only through its scored dates
        years = sorted({d[:4] for d in w["days"] if start <= d <= stop})
        for y in years:
            if y not in models:
                models[y] = fit([*learned, own], f"{int(y) - 1}-11-26", small)
            P += picks(w, models[y], max(start, f"{y}-01-01"), min(stop, f"{y}-12-31"), scope)
        learned.append(own)
        out.append(P)
    return out


def digest(P):
    return hashlib.sha256(b"".join(np.concatenate([[r["i"]], np.sort(r["best"]), np.sort(r["worst"])]).astype("int32").tobytes() for r in P)).hexdigest()


def series(w, P):
    """Daily returns of the group and of each set bought from it, and the cost in points per 20 sessions."""
    base, _ = g.track(w["R"], P, "list")
    keep = np.isfinite(base)
    out = {"days": w["days"][keep], "group": base[keep]}
    for k in ("best", "worst", "rule"):
        r, cost = g.track(w["R"], P, k)
        out[k], out[k + "_cost"] = r[keep], np.full(keep.sum(), cost)
    return out


def join(parts):
    """One daily record. Where two sources overlap the earlier one counts."""
    out, last = {k: [] for k in parts[0]}, "0"
    for d in parts:
        k = d["days"] > last
        for name in out:
            out[name].append(d[name][k])
        last = d["days"][-1]
    return {k: np.concatenate(v) for k, v in out.items()}


def board(sources, picked):
    """On the marked names: does the model's order match what followed? Best third less worst third, before cost."""
    corr, gap, size = [], [], []
    for (w, *_), P in zip(sources, picked):
        path = np.cumsum(w["log"], axis=0)
        for r in P:
            m = r["marked"]
            if len(m) < 20:
                continue
            a = np.expm1(path[r["i"] + 1 + AHEAD][m] - path[r["i"] + 1][m])
            s, k = r["marked_score"], len(m) // 3
            corr.append(np.corrcoef(s.argsort().argsort(), a.argsort().argsort())[0, 1])
            o = np.argsort(-s, kind="stable")
            gap.append(100 * (a[o[:k]].mean() - a[o[-k:]].mean()))
            size.append(len(m))
    if len(corr) < 12:
        return None
    t = [float(np.mean([x[k::4].mean() / (x[k::4].std(ddof=1) / np.sqrt(len(x[k::4]))) for k in range(4)])) for x in (np.array(corr), np.array(gap))]
    return {"dates": len(corr), "names": int(np.median(size)), "rank_correlation": float(np.mean(corr)), "t": t[0], "best_less_worst_third": float(np.mean(gap)), "t_gap": t[1]}


def measure(d, key, mask=None):
    """Points per 20 sessions against the group after cost, and beyond its market exposure."""
    ok = np.isfinite(d["group"]) & np.isfinite(d[key])
    if mask is not None:
        ok &= mask
    x, b = (100 * AHEAD * (d[key] - d["group"]) - d[key + "_cost"])[ok], d["group"][ok]
    slope = np.cov(x, b)[0, 1] / b.var(ddof=1)
    return {"net": float(x.mean()), "t": g.tstat(x)[1], "beyond_market": float((x - slope * b).mean()), "t_beyond": g.tstat(x - slope * b)[1], "sessions": int(ok.sum())}


def worthless(sources, picked, d, draws=1000, seed=158):
    """Average net result of scores with no information that stay with a company, bought and charged like the model."""
    rng, out = np.random.default_rng(seed), []
    for _ in range(draws):
        parts = []
        for (w, *_), P in zip(sources, picked):
            s = rng.normal(size=w["R"].shape[1])
            r, _ = g.track(w["R"], [{"i": p["i"], "x": p["list"][np.argsort(-s[p["list"]])[: len(p["best"])]]} for p in P], "x")
            parts.append({"days": w["days"][np.isfinite(r)], "x": r[np.isfinite(r)]})
        x = join(parts)
        out.append(float((100 * AHEAD * (x["x"] - d["group"]) - d["best_cost"]).mean()))
    return np.array(out)


def verdict(d, luck, fund=None):
    """d holds one continuous daily record. luck: average net of worthless picks, one number per draw."""
    m, year = measure(d, "best"), np.array([x[:4] for x in d["days"]])
    early = measure(d, "best", year <= "2020") if (year <= "2020").any() else None
    late = measure(d, "best", year > "2020") if (year > "2020").any() and np.isfinite(d["best"][year > "2020"]).sum() > 60 else None
    rule = measure(d, "rule")
    out = {"model": m, "to_2020": early, "from_2021": late, "worst_fifth": measure(d, "worst"), "fixed_rule": rule,
           "by_year": {y: round(measure(d, "best", year == y)["net"], 2) for y in sorted(set(year)) if np.isfinite(d["best"][year == y]).sum() > 60},
           "above_share_of_worthless": float(np.mean(m["net"] > luck)) if luck is not None else None}
    parts = [p["net"] > 0 for p in (early, late) if p]
    out["bars"] = {"beats holding the group by 0.30 after costs, t 2.2": bool(m["net"] >= BAR and m["t"] >= BAR_T),
                   "both periods above zero": bool(all(parts) and len(parts) == 2), "above zero beyond market exposure": bool(m["beyond_market"] > 0),
                   "above 97.5% of worthless picks": bool(out["above_share_of_worthless"] is not None and out["above_share_of_worthless"] >= 0.975),
                   "at least as good as the fixed rule": bool(m["net"] >= rule["net"])}
    out["pass"] = all(out["bars"].values())
    out["group_growth"], out["model_growth"] = growth(d["group"], 0.0), growth(d["best"], d["best_cost"])
    if fund is not None and np.isfinite(fund).any():
        ok = np.isfinite(fund)
        x = (100 * AHEAD * (d["best"] - fund) - d["best_cost"])[ok]
        out["against_fund"] = {"sessions": int(ok.sum()), "net": float(x.mean()), "t": g.tstat(x)[1], "growth_model": growth(d["best"][ok], d["best_cost"][ok]),
                               "growth_group": growth(d["group"][ok], 0.0), "growth_fund": growth(fund[ok], 0.0)}
    return out


def growth(r, cost):
    """Percent a year, compounded, after cost."""
    return float(100 * (np.exp(252 * np.mean(np.log1p(r) - np.asarray(cost) / 100 / AHEAD)) - 1))


# ---------------------------------------------------------------- self-test on made-up markets
def fake(seed, edge=0.0, names=450, T=2600):
    """Random stocks; with `edge`, calm strong names lead while the market is above its 200-day average and lag below it."""
    r = np.random.default_rng(seed)
    vol, beta = r.uniform(0.010, 0.035, names), r.uniform(0.7, 1.4, names)
    turn = np.where((np.arange(T) // 330) % 2 == 0, 0.0012, -0.0008)          # long rises and long falls
    m = r.standard_t(5, T) * 0.008 + (turn if edge else 0.0004)
    R = beta * m[:, None] + r.standard_t(5, (T, names)) * vol * 0.75
    if edge:
        level = np.cumsum(m)
        up, past = level > pd.Series(level).rolling(200).mean().to_numpy(), np.cumsum(R, axis=0)
        for t in range(260, T):
            s = past[t - 22] - past[t - 252]
            z = (s - s.mean()) / s.std() - (vol - vol.mean()) / vol.std()
            R[t] += edge / 100 / AHEAD * np.clip(z, -2, 2) * (1 if up[t - 1] else -1)
    c = 40 * np.exp(np.cumsum(np.log1p(np.clip(R, -0.9, None)), axis=0))
    z = dict(c=c, v=5e7 / c, total=np.vstack([np.full((1, names), np.nan), R[1:]]), lookalike=np.arange(names) < 40,
             days=pd.bdate_range("2013-01-02", periods=T).strftime("%Y-%m-%d").to_numpy(), names=np.array([f"N{i}" for i in range(names)]))
    return z, 18 * np.exp(-6 * m + r.normal(0, 0.04, T))


def selftest():
    cut, start = "2018-06-29", "2018-08-01"

    def trial(w, past, draws=100):
        src = [(w, start, "2020-06-30"), (w, "2020-07-01", "9")]             # the same made-up market as two sources, to test the seam
        P = walk(past, src, "jumpy", small=True)
        d = join([series(w, p) for p in P])
        return P, d, verdict(d, worthless(src, P, d, draws)), board(src, P)
    passed = 0
    for seed in range(4):
        w = world(*fake(seed))
        v = trial(w, [sample(w, "0", cut)])[2]
        passed += v["pass"]
        print(f"no pattern, seed {seed}: {v['model']['net']:+.2f} (t {v['model']['t']:+.1f}), pass {v['pass']}")
    assert passed == 0
    w = world(*fake(9, edge=2.0))
    past = sample(w, "0", cut)
    P, d, v, b = trial(w, [past])
    print(f"planted pattern that flips with the market: {v['model']['net']:+.2f} (t {v['model']['t']:+.1f}), fixed rule {v['fixed_rule']['net']:+.2f}, marked names {b['rank_correlation']:+.2f}, pass {v['pass']}")
    assert v["pass"] and v["model"]["net"] > v["fixed_rule"]["net"] and b["rank_correlation"] > 0.05
    assert (np.diff(pd.to_datetime(d["days"]).to_numpy()) > np.timedelta64(0)).all()
    r = np.random.default_rng(0)
    mixed = dict(past, y=np.concatenate([r.permutation(past["y"][past["made"] == k]) for k in np.unique(past["made"])]))
    model = fit([mixed], "9", small=True)
    s = measure(series(w, picks(w, model, start, "9")), "best")
    print(f"the same market learned from shuffled answers: {s['net']:+.2f} (t {s['t']:+.1f})")
    assert s["t"] < 2
    at = P[0][60]["i"]                                                       # change everything after one date: nothing before it may move
    z, vix = fake(9, edge=2.0)
    z["c"][at + 1:] *= 1.7
    z["total"][at + 1:], vix[at + 1:] = r.normal(0, 0.03, z["total"][at + 1:].shape), 60.0
    Q = trial(world(z, vix), [past], 1)[0]
    assert all((q["best"] == p["best"]).all() and (q["marked_score"] == p["marked_score"]).all() for q, p in zip(Q[0][:61], P[0][:61]))
    print("no pick changes when every later price is changed, yearly retraining included")


# ---------------------------------------------------------------- commands
def load(path, vix_file):
    z = np.load(path)
    z = {k: z[k] for k in z.files}
    return world(z, vix_series(vix_file, z["dates" if "points" in z else "days"].astype(str)))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["selftest", "prepare", "picks", "run"])
    for k in ("--bars", "--vix", "--out", "--plan"):
        a.add_argument(k)
    a.add_argument("--start", default="0")
    a.add_argument("--stop", default="9")
    x = a.parse_args()
    if x.mode == "selftest":
        return selftest()
    if x.mode == "prepare":
        s = sample(load(x.bars, x.vix), x.start, x.stop)
        date, at = np.unique(s["made"], return_inverse=True)
        np.savez_compressed(x.out, ranks=np.round(s["X"][:, :4] * 2e4).astype("int16"), regime=np.array([s["X"][at == k][0, 4:] for k in range(len(date))]),
                            y=np.round(s["y"] * 2e4).astype("int16"), at=at.astype("int16"), made=date, done=np.array([s["done"][at == k][0] for k in range(len(date))]))
        return print(os.path.basename(x.out), len(at), "rows,", len(date), "dates", date[0], "to", date[-1])
    plan = json.load(open(x.plan))
    here = os.path.dirname(os.path.abspath(x.plan))
    find = lambda p: os.path.expanduser(p) if os.path.isabs(os.path.expanduser(p)) else os.path.join(here, p)      # noqa: E731
    past = []
    for p in plan["past"]:
        q = np.load(find(p))
        past.append({"X": np.column_stack([q["ranks"] / 2e4, q["regime"][q["at"]]]).astype("float32"), "y": (q["y"] / 2e4).astype("float32"), "made": q["made"][q["at"]], "done": q["done"][q["at"]]})
    sources = [(load(find(s["bars"]), find(plan["vix"])), s["start"], s["stop"]) for s in plan["sources"]]
    models = {}
    for scope in SCOPES:
        P = walk(past, sources, scope, models=models)
        print(f"== {scope}: " + "; ".join(f"{len(p)} dates {w['days'][p[0]['i']]} to {w['days'][p[-1]['i']]}, group {int(np.median([len(r['list']) for r in p]))}, marked {int(np.median([len(r['marked']) for r in p]))}"
                                          for (w, *_), p in zip(sources, P)))
        print("   picks", digest([r for p in P for r in p]))
        if x.mode == "picks":
            continue
        d = join([series(w, p) for (w, *_), p in zip(sources, P)])
        fund = None
        if plan.get("fund"):
            f = np.load(find(plan["fund"]))
            fund = pd.Series(f["total"].astype(float), f["days"].astype(str)).reindex(d["days"]).to_numpy()
        v = verdict(d, worthless(sources, P, d), fund)
        v.update(board=board(sources, P) if scope == "jumpy" else None, picks=digest([r for p in P for r in p]), trained_on={y: m["rows"] for y, m in models.items()})
        json.dump(v, open(f"{x.out}/results-{scope}.json", "w"), indent=1)
        pd.DataFrame({k: (s if k == "days" else np.round(s.astype(float), 6)) for k, s in d.items()}).to_csv(f"{x.out}/daily-{scope}.csv.gz", index=False)
        show(v)
    return None


def show(v):
    for k in ("model", "to_2020", "from_2021", "worst_fifth", "fixed_rule"):
        if v[k]:
            print(f"{k:14s} {v[k]['net']:+.2f} points per 20 sessions after cost (t {v[k]['t']:+.1f}); beyond market exposure {v[k]['beyond_market']:+.2f} (t {v[k]['t_beyond']:+.1f}); {v[k]['sessions']} sessions")
    print("by year", {str(k): x for k, x in v["by_year"].items()})
    print(f"growth a year after cost: model {v['model_growth']:.1f}%, group {v['group_growth']:.1f}%; above {v['above_share_of_worthless']:.1%} of worthless picks")
    for k in ("against_fund", "board"):
        if v.get(k) is not None:
            print(k, json.dumps(v[k]))
    print("bars", json.dumps(v["bars"]), "PASS" if v["pass"] else "not a pass")


if __name__ == "__main__":
    main()
