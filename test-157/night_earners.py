#!/usr/bin/env python3
"""Test #157: do jumpy stocks that make their gains overnight and give them back by day lag other jumpy stocks?

  python3 night_earners.py selftest
  python3 night_earners.py picks --bars later-bars.npz --sic cik_ticker.csv                    dates and names, reads no result
  python3 night_earners.py run   --bars later-bars.npz --sic cik_ticker.csv --out DIR [--start D --stop D]

Night minus day: a stock's overnight gains (close to open) less its daytime gains (open to close) over the last 63 sessions.
Group: the jumpiest third of the list. Night earners: the fifth of that group with the highest night minus day.
Portfolios and t values come from test-155/leaders.py: a new fifth every week, bought a day later, held 20 sessions.
"""
import argparse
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
BACK, VOL, MIN_GROUP = 63, 60, 60
BAR, BAR_T, RAW = 0.25, 2.4, 0.15


def world(z, code):
    """Returns split into night and day, the list, and its jumpiest third. All known at that session's close."""
    o, h, lo, c, v, total = (z[k].astype(float) for k in ("o", "h", "l", "c", "v", "total"))
    R, _ = worlds.clean(total)
    whole = np.log1p(np.clip(R, -0.95, 3))
    with np.errstate(all="ignore"):
        good = (o > 0) & (lo <= o * 1.0001) & (o <= h * 1.0001)
        day = np.where(good, np.log(c / o), np.nan)
        night = whole - day
    odd = ~(np.abs(night) < 0.7) | ~(np.abs(day) < 0.7)
    day[odd], night[odd] = np.nan, np.nan
    on = worlds.liquid(c * v, np.isfinite(R)) & ~z["lookalike"][None, :]
    gap = pd.DataFrame(night - day)
    score = gap.rolling(BACK, min_periods=int(0.8 * BACK)).mean().to_numpy()
    swing = pd.DataFrame(whole).rolling(VOL, min_periods=50).std().to_numpy()
    group = np.zeros(on.shape, bool)
    for t in range(len(on)):
        ok = on[t] & np.isfinite(swing[t]) & np.isfinite(score[t])
        if ok.sum() >= 3 * MIN_GROUP:
            group[t] = ok & (swing[t] >= np.quantile(swing[t][ok], 2 / 3))
    return {"R": R, "score": score, "group": group, "code": code, "days": z["days"].astype(str), "names": z["names"].astype(str)}


def picks(w, start="0", stop="9"):
    first = max(252, int(np.searchsorted(w["days"], start)))
    last = min(len(w["R"]) - g.HOLD - 3, int(np.searchsorted(w["days"], stop, side="right")) - 1)
    out = []
    for i in range(first, last + 1, g.EVERY):
        names = np.where(w["group"][i])[0]
        if len(names) >= MIN_GROUP:
            order = names[np.argsort(-w["score"][i][names], kind="stable")]
            n = max(1, int(round(0.20 * len(names))))
            out.append({"i": i, "list": names, "night": order[:n], "rest": order[n:], "day": order[-n:]})
    return out


def against(R, P, key, base):
    """Points per 20 sessions before cost: against the group, and beyond the group after market exposure is taken out."""
    mine, cost = g.track(R, P, key)
    d = mine - base
    ok = np.isfinite(d)
    slope = np.cov(d[ok], base[ok])[0, 1] / np.var(base[ok], ddof=1)
    extra = d - slope * base
    raw, extra20 = g.tstat(100 * g.HOLD * d), g.tstat(100 * g.HOLD * extra)
    where = np.where(ok)[0]
    a, b = where[: len(where) // 2], where[len(where) // 2:]
    return {"vs_group": raw[0], "vs_group_t": raw[1], "beyond_market": extra20[0], "t": extra20[1], "cost": cost, "exposure": 1 + float(slope),
            "first_half": float(100 * g.HOLD * extra[a].mean()), "second_half": float(100 * g.HOLD * extra[b].mean())}


def judge(w, P, draws=1000, seed=157):
    base, _ = g.track(w["R"], P, "list")
    out = {"dates": len(P), "group_size": int(np.median([len(r["list"]) for r in P])), "group_per_20": float(100 * g.HOLD * np.nanmean(base))}
    for key in ("night", "rest", "day"):
        out[key] = against(w["R"], P, key, base)
    n = out["night"]
    without = []
    for c in np.unique(w["code"][np.unique(np.concatenate([r["list"] for r in P]))]):
        keep = [{"i": r["i"], "list": r["list"][w["code"][r["list"]] != c], "night": r["night"][w["code"][r["night"]] != c]} for r in P]
        if all(len(r["night"]) and len(r["list"]) for r in keep) and any(len(a["list"]) < len(b["list"]) for a, b in zip(keep, P)):
            b2, _ = g.track(w["R"], keep, "list")
            without.append(against(w["R"], keep, "night", b2)["beyond_market"])
    out["without_strongest_industry"] = float(max(without)) if without else n["beyond_market"]
    rng, luck = np.random.default_rng(seed), []
    for _ in range(draws):
        s = rng.normal(size=w["R"].shape[1]) + 0.7 * rng.normal(size=w["code"].max() + 1)[w["code"]]
        Q = [{"i": r["i"], "x": r["list"][np.argsort(-s[r["list"]])[: len(r["night"])]]} for r in P]
        luck.append(against(w["R"], Q, "x", base)["t"])
    out["worse_than_worthless"] = float(np.mean(n["t"] < np.array(luck)))
    out["dropping_them_adds"] = out["rest"]["vs_group"] - out["rest"]["cost"]
    out["bars"] = {"lag by 0.25 beyond market exposure, t 2.4": bool(n["beyond_market"] <= -BAR and n["t"] <= -BAR_T),
                   "lag the group outright by 0.15": bool(n["vs_group"] <= -RAW), "both halves": bool(n["first_half"] < 0 and n["second_half"] < 0),
                   "without any one industry": bool(out["without_strongest_industry"] < 0), "worse than 99% of worthless picks": bool(out["worse_than_worthless"] >= 0.99)}
    out["pass"] = all(out["bars"].values())
    return out


def fake(seed, drag=0.0, names=300, T=1500):
    """Random stocks whose night and day halves are independent. With `drag`, high night-minus-day stocks fall behind afterwards."""
    r = np.random.default_rng(seed)
    vol, code = r.uniform(0.012, 0.04, names), r.integers(0, 10, names)
    m, ind = r.normal(0, 0.007, T), r.normal(0, 0.004, (T, 10))
    night, day = r.normal(0, 0.5, (T, names)) * vol, r.normal(0, 0.8, (T, names)) * vol + m[:, None] + ind[:, code]
    if drag:
        gap = pd.DataFrame(night - day).rolling(BACK, min_periods=50).mean().shift(1).to_numpy()
        z = np.nan_to_num((gap - np.nanmean(gap, axis=1, keepdims=True)) / np.nanstd(gap, axis=1, keepdims=True))
        day -= drag / 100 / g.HOLD * z
    p = 50 * np.exp(np.cumsum(night + day, axis=0))
    c, o = p, p * np.exp(-day)
    total = np.vstack([np.full((1, names), np.nan), c[1:] / c[:-1] - 1])
    z = dict(o=o, h=np.maximum(o, c) * 1.001, l=np.minimum(o, c) * 0.999, c=c, v=np.full(c.shape, 5e6), total=total, lookalike=np.zeros(names, bool),
             days=np.array([f"{2000 + t // 252}-{t % 252:03d}" for t in range(T)]), names=np.array([f"N{i}" for i in range(names)]))
    return z, code


def selftest():
    for seed in range(4):
        z, code = fake(seed)
        w = world(z, code)
        o = judge(w, picks(w), 100)
        print(f"no pattern, seed {seed}: night earners {o['night']['beyond_market']:+.2f} (t {o['night']['t']:+.1f}), pass {o['pass']}")
        assert not o["pass"]
    z, code = fake(9, drag=0.5)
    w = world(z, code)
    P = picks(w)
    o = judge(w, P, 100)
    print(f"planted drag: night earners {o['night']['beyond_market']:+.2f} (t {o['night']['t']:+.1f}), pass {o['pass']}")
    assert o["pass"]
    cut = P[30]["i"]
    y = {k: v.copy() for k, v in z.items()}
    for k in ("o", "h", "l", "c"):
        y[k][cut + 1:] *= 1.5
    y["total"][cut + 1:] = 0.01
    Q = picks(world(y, code))
    assert all((Q[k]["night"] == P[k]["night"]).all() for k in range(31))
    print("no pick changes when every later price is changed")


def digest(P):
    return hashlib.sha256(b"".join(np.concatenate([[r["i"]], np.sort(r["night"])]).astype("int32").tobytes() for r in P)).hexdigest()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["selftest", "picks", "run"])
    for k in ("--bars", "--sic", "--out"):
        a.add_argument(k)
    a.add_argument("--start", default="0")
    a.add_argument("--stop", default="9")
    x = a.parse_args()
    if x.mode == "selftest":
        return selftest()
    z = np.load(x.bars)
    z = {k: z[k] for k in z.files}
    w = world(z, worlds.codes(z["names"].astype(str), x.sic))
    P = picks(w, x.start, x.stop)
    print(len(P), "dates", w["days"][P[0]["i"]], "to", w["days"][P[-1]["i"]], "; group", int(np.median([len(r["list"]) for r in P])), "; picks", digest(P))
    if x.mode == "picks":
        return None
    out = judge(w, P)
    out["picks"] = digest(P)
    out["latest_night_earners"] = sorted(w["names"][P[-1]["night"]].tolist())
    json.dump(out, open(f"{x.out}/results.json", "w"), indent=1)
    print(json.dumps(out, indent=1))
    return None


if __name__ == "__main__":
    main()
