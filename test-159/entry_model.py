#!/usr/bin/env python3
"""Test #159: once she has decided to buy a stock today, can a small model time the purchase better than buying right away?

  python3 entry_model.py selftest
  python3 entry_model.py run --data FILE.npz --out DIR [--grades GRADES.csv]      FILE comes from minute_bars.py build

Every fifteen minutes from 09:45 the model says how the stock will do until 15:55. She buys at the first check where it does not
expect a lower price at 15:55, and at 15:55 if that never comes. The old years (2016 to 2020) are scored first. The unseen
years (2021 on) are opened only if the model finds something in the old ones. Registration: ../test-159-registration.md
"""
import argparse
import hashlib
import json
import os
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import rankdata

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "test-154"))
import when_to_buy as W  # noqa: E402

CHECKS = np.arange(2, 75, 3)                 # the bar just finished: decided at 09:45, 10:00 ... 15:45, bought at the next bar's open
NOW, LAST = 3, 77                            # right away is the open of the 09:45 bar; the last chance is the open of the 15:55 bar
OLD, UNSEEN = range(2018, 2021), range(2021, 2027)      # scored years; 2016 and 2017 only teach
FORMS = ("straight lines", "small trees")
INPUTS = ("against VWAP", "9 against 21 EMA", "against the open", "last hour", "above yesterday's low", "against 21-day average",
          "own gap", "volume so far", "QQQ against its VWAP", "clock")
SIZE, NEED, LEAST, DRAWS = 0.02, 2.2, 10, 400


# ---------------------------------------------------------------- what is known at each check
def ema_gap(close):
    """9 against 21 EMA of fifteen-minute closes, carried over from day to day."""
    c = close[:, 2::3].astype(float)
    days, slots, names = c.shape
    out, e9, e21 = np.full(c.shape, np.nan), np.full(names, np.nan), np.full(names, np.nan)
    for d in range(days):
        for k in range(slots):
            x = c[d, k]
            ok = np.isfinite(x)
            e9 = np.where(ok, np.where(np.isfinite(e9), x * 0.2 + e9 * 0.8, x), e9)
            e21 = np.where(ok, np.where(np.isfinite(e21), x * 2 / 22 + e21 * 20 / 22, x), e21)
            out[d, k] = e9 / e21 - 1
    return out[:, :len(CHECKS)]


def inputs(s):
    """days x checks x names x ten inputs. Distances are in typical daily ranges."""
    c, o, atr = s["close"].astype(float), s["open"].astype(float), s["atr"].astype(float)
    now, unit = c[:, CHECKS], atr[:, None]
    with np.errstate(all="ignore"):
        vwap = W.lines(s)[0][:, CHECKS]
        hour = np.where(CHECKS[None, :, None] >= 12, c[:, np.maximum(CHECKS - 12, 0)], o[:, :1])
        gap = (o[:, 0] / s["prior_close"] - 1) / atr
        gap = gap - np.array([np.nanmedian(g) if np.isfinite(g).any() else np.nan for g in gap])[:, None]
        shares = np.cumsum(s["volume"].astype(float), axis=1)[:, CHECKS]
        usual = pd.DataFrame(shares.reshape(len(c), -1)).rolling(20, min_periods=10).mean().shift(1).to_numpy().reshape(shares.shape)
        q = list(s["names"]).index("QQQ")
        market = np.broadcast_to(((now / vwap - 1) / unit)[:, :, q:q + 1], now.shape)
        x = np.stack([(now / vwap - 1) / unit, ema_gap(c) / unit, (now / o[:, :1] - 1) / unit, (now / hour - 1) / unit,
                      (now / s["prior_low"][:, None] - 1) / unit, (now / s["ema21"][:, None] - 1) / unit,
                      np.broadcast_to(gap[:, None], now.shape), np.clip(np.log(shares / usual), -2, 2), market,
                      np.broadcast_to(CHECKS[None, :, None] / LAST, now.shape)], axis=3)
    return np.clip(x, -5, 5).astype("float32")


def prepare(s):
    """Inputs, answers (the move from the purchase to 15:55, in typical daily ranges) and which stock-days count."""
    x = inputs(s)
    o = s["open"].astype(float)
    with np.errstate(all="ignore"):
        rest = np.clip((o[:, LAST][:, None] / o[:, CHECKS + 1] - 1) / s["atr"][:, None], -3, 3)
    ok = W.usable(s) & np.isfinite(x).all(axis=(1, 3))
    ok[:, list(s["names"]).index("QQQ")] = False
    return x, rest.astype("float32"), ok & (ok.sum(axis=1) >= LEAST)[:, None]


# ---------------------------------------------------------------- the model
def learn(x, rest, ok, form):
    """Learns the stock's own part: the rest of its day less the average stock's from the same check. Every day weighs the same.

    Returns the model and what the average stock did from each check to 15:55."""
    use = ok.any(axis=1)
    x, rest, ok = x[use], rest[use], ok[use]
    n = ok.sum(axis=1)
    mean = np.where(ok[:, None], rest, 0).sum(axis=2) / n[:, None]
    m = np.broadcast_to(ok[:, None], rest.shape)
    X, y = x[m], (rest - mean[:, :, None])[m]
    w = np.broadcast_to((1 / n)[:, None, None], rest.shape)[m]
    w = w / w.mean()
    if form == "straight lines":
        mu = np.average(X, axis=0, weights=w)
        sd = np.sqrt(np.average((X - mu) ** 2, axis=0, weights=w)) + 1e-9
        Z = (X - mu) / sd
        beta = np.linalg.solve(Z.T @ (Z * w[:, None]) + 0.01 * len(y) * np.eye(X.shape[1]), Z.T @ (w * y))
        return (lambda v: ((v - mu) / sd) @ beta), mean.mean(axis=0)
    trees = lgb.LGBMRegressor(n_estimators=150, learning_rate=0.05, max_depth=3, num_leaves=8, min_child_samples=max(2000, len(y) // 200),
                              subsample=0.5, subsample_freq=1, colsample_bytree=0.6, reg_lambda=100, random_state=1, n_jobs=4,
                              deterministic=True, force_row_wise=True, verbose=-1).fit(X, y, sample_weight=w)
    return (lambda v: trees.booster_.predict(v.reshape(-1, v.shape[-1])).reshape(v.shape[:-1])), mean.mean(axis=0)


def walk(s, x, rest, ok, years, form):
    """Learns afresh for every year from all earlier years. Returns the forecasts and the bar each stock is bought at."""
    year = np.array([int(d[:4]) for d in s["days"]])
    guess, at = np.full(rest.shape, np.nan), np.full(ok.shape, LAST)
    for y in years:
        past, new = year < y, year == y
        if new.any():
            model, drift = learn(x[past], rest[past], ok[past], form)
            guess[new] = model(x[new])
            go = guess[new] + drift[None, :, None] >= 0                      # not expected to be cheaper at 15:55
            at[new] = np.where(go.any(axis=1), CHECKS[go.argmax(axis=1)] + 1, LAST)
    return guess, at


def ways(s):
    """The ten fixed rules of Test #154 and buying at each quarter of an hour."""
    out = W.fills(s)
    out.update({W.clock(k): np.full(s["atr"].shape, k) for k in (*(CHECKS[1:] + 1), LAST)})
    return out


# ---------------------------------------------------------------- scoring
def saving(s, at):
    """Saved against buying right away, in typical daily ranges. One less the price paid over the price right away, so that waiting
    on random prices saves nothing on average."""
    d, k = np.arange(len(at))[:, None], np.arange(at.shape[1])[None]
    with np.errstate(all="ignore"):
        return (1 - s["open"].astype(float)[d, at, k] / s["open"][:, NOW]) / s["atr"]


def by_day(cell, ok):
    n = ok.sum(axis=1)
    return np.where(n >= LEAST, np.where(ok, cell, 0).sum(axis=1) / np.maximum(n, 1), np.nan)


def mean_t(v):
    v = v[np.isfinite(v)]
    return (float(v.mean()), W.tstat(v), len(v)) if len(v) else (0.0, 0.0, 0)


def order(guess, rest, ok):
    """Each day's rank correlation between forecast and outcome, averaged over the checks."""
    out = np.full(len(ok), np.nan)
    for d in np.where(ok.sum(axis=1) >= LEAST)[0]:
        a, b = (rankdata(v[d][:, ok[d]], axis=1) for v in (guess, rest))
        a, b = a - a.mean(axis=1, keepdims=True), b - b.mean(axis=1, keepdims=True)
        size = np.sqrt((a * a).sum(axis=1) * (b * b).sum(axis=1))
        out[d] = np.where(size > 0, (a * b).sum(axis=1) / np.where(size > 0, size, 1), 0).mean()
    return out


def shuffled(s, at, ok, seed=11):
    """Average saving when each day's purchase times are dealt out to the wrong stocks."""
    r, total, days = np.random.default_rng(seed), np.zeros(DRAWS), 0
    for d in np.where(ok.sum(axis=1) >= LEAST)[0]:
        i = np.where(ok[d])[0]
        cell = (1 - s["open"][d][:, i].astype(float) / s["open"][d, NOW, i]) / s["atr"][d, i]
        deal = r.permuted(np.tile(at[d, i], (DRAWS, 1)), axis=1)
        total += cell[deal, np.arange(len(i))[None]].mean(axis=1)
        days += 1
    return total / max(days, 1)


def describe(s, at, ok):
    cell = saving(s, at)
    v = by_day(cell, ok)
    m, t, n = mean_t(v)
    pct = mean_t(by_day(100 * cell * s["atr"], ok))[0]
    return {"saves": m, "t": t, "days": n, "saves_pct": pct, "without_five_best_days": float(np.sort(v[np.isfinite(v)])[:-5].mean()) if n > 5 else 0.0,
            "right_away": float(np.mean(at[ok] == NOW)) if ok.any() else 0.0, "at_1555": float(np.mean(at[ok] == LAST)) if ok.any() else 0.0}


def scored(s, years):
    return np.isin([int(d[:4]) for d in s["days"]], list(years))[:, None]


def old_years(s):
    """Chooses between the two forms and finds the best fixed way. Decides whether the unseen years may be opened."""
    x, rest, ok = prepare(s)
    use = ok & scored(s, OLD)
    out, at = {}, {}
    for form in FORMS:
        guess, at[form] = walk(s, x, rest, ok, OLD, form)
        m, t, _ = mean_t(order(guess, rest, use))
        out[form] = {"order": m, "order_t": t, **describe(s, at[form], use)}
    fixed = {k: describe(s, v, use) for k, v in ways(s).items()}
    out["fixed"] = {k: [round(v["saves"], 4), round(v["t"], 1)] for k, v in fixed.items()}
    out["alone"] = {k: [round(v, 4) for v in mean_t(order(x[..., i], rest, use))[:2]] for i, k in enumerate(INPUTS[:-1]) if k != "QQQ against its VWAP"}
    out["form"] = max(FORMS, key=lambda f: out[f]["order_t"])
    out["best_fixed_way"] = max(fixed, key=lambda k: fixed[k]["saves"])
    out["perfect_hindsight"] = float(np.nanmean(by_day(saving(s, np.where(use, np.nanargmin(np.where(np.isfinite(s["open"][:, NOW:]), s["open"][:, NOW:], np.inf),
                                                                                         axis=1), 0) + NOW), use)))
    best = out[out["form"]]
    out["open_the_unseen_years"] = bool(best["order_t"] >= 1.0 and best["saves"] > 0)
    return out, at[out["form"]], use


def unseen_years(s, form, fixed_way, top=None):
    x, rest, ok = prepare(s)
    use = ok & scored(s, UNSEEN)
    guess, at = walk(s, x, rest, ok, UNSEEN, form)
    board = use & s["board"][None]
    m, t, _ = mean_t(order(guess, rest, use))
    all_, mine = describe(s, at, use), describe(s, at, board)
    half = [describe(s, at, board & scored(s, y))["saves"] for y in (range(2021, 2024), range(2024, 2027))]
    fixed = ways(s)
    rival = describe(s, fixed[fixed_way], board)["saves"]
    above = float(np.mean(shuffled(s, at, use) < all_["saves"]))
    bars = {f"board names: saves {SIZE} of a daily range, t {NEED}": mine["saves"] >= SIZE and mine["t"] >= NEED,
            f"all names: saves something, t {NEED}": all_["saves"] > 0 and all_["t"] >= NEED,
            "board names, 2021 to 2023 and 2024 to 2026: both above zero": min(half) > 0,
            "board names: at least as good as the best fixed way of the old years": mine["saves"] >= rival,
            "above 97.5% of the same times dealt to the wrong stocks": above >= 0.975,
            "board names: above zero without the five best days": mine["without_five_best_days"] > 0}
    out = {"form": form, "order": m, "order_t": t, "all": all_, "board": mine, "halves": half, "fixed_way": fixed_way, "fixed_way_saves": rival,
           "above_share_of_shuffled": above, "by_year": {y: round(describe(s, at, board & scored(s, [y]))["saves"], 4) for y in UNSEEN},
           "fixed": {k: [round(v[c], 4) for c in ("saves", "t")] for k, v in ((k, describe(s, a, board)) for k, a in fixed.items())},
           "bars": {k: bool(v) for k, v in bars.items()}, "pass": bool(all(bars.values()))}
    if top is not None:
        out["board_names_graded_A"] = describe(s, at, board & top)           # reported, not a bar
    return out, at, use


def top_grades(path, s):
    """Where the last grade given before that day was A or A+. The file has the columns date, ticker, letter."""
    g = pd.read_csv(path, usecols=["date", "ticker", "letter"], dtype=str).pivot_table(index="date", columns="ticker", values="letter", aggfunc="last")
    g = g.ffill().reindex(columns=s["names"])
    row = np.searchsorted(g.index.to_numpy(str), s["days"]) - 1
    return np.isin(g.to_numpy(object)[np.maximum(row, 0)], ["A", "A+"]) & (row >= 0)[:, None]


# ---------------------------------------------------------------- made-up data
def made_up(seed, pull=0.0):
    days, names, r = 440, 41, np.random.default_rng(seed + 500)
    s = W.walk(days, names, seed, pull)
    s["volume"] = s["volume"] * r.lognormal(0, 0.4, (days, 1, names))
    s["days"] = np.array([f"{2016 + i // 40}-{1 + i % 40 // 4:02d}-{1 + i % 4:02d}" for i in range(days)])
    s["names"] = np.array(["QQQ", *(f"N{i:02d}" for i in range(1, names))])
    s["board"] = np.arange(names) % 2 == 1
    return s


def selftest():
    passed = opened = 0
    for seed in range(5):
        s = made_up(seed)
        first, _, _ = old_years({k: (v if k in ("names", "board") else v[:200]) for k, v in s.items()})
        second, _, _ = unseen_years(s, first["form"], first["best_fixed_way"])
        passed, opened = passed + second["pass"], opened + first["open_the_unseen_years"]
        print(f"random prices {seed}: order t {second['order_t']:+.1f}, saves {second['all']['saves']:+.4f} (t {second['all']['t']:+.1f}), pass {second['pass']}")
        assert abs(second["all"]["t"]) < 3.5
    print(f"random prices: {opened} of 5 would open the unseen years, {passed} pass")
    assert passed == 0
    s = made_up(77, pull=0.10)
    first, _, _ = old_years({k: (v if k in ("names", "board") else v[:200]) for k, v in s.items()})
    second, at, use = unseen_years(s, first["form"], first["best_fixed_way"])
    print(f"planted pull to VWAP: {first['form']}, order t {second['order_t']:+.1f}, board saves {second['board']['saves']:+.4f} (t {second['board']['t']:+.1f}); "
          f"best fixed way {first['best_fixed_way']} {second['fixed_way_saves']:+.4f}; above {second['above_share_of_shuffled']:.0%} of shuffled")
    assert first["open_the_unseen_years"] and second["board"]["t"] > 3 and second["above_share_of_shuffled"] > 0.99
    # nothing after a check may change what is known at it
    r, x = np.random.default_rng(9), inputs(s)
    for day, j in ((60, 0), (150, 7), (400, 24)):
        z = {k: (v.copy() if v.ndim > 1 else v) for k, v in s.items()}
        for f in ("open", "high", "low", "close", "volume"):
            z[f][day, CHECKS[j] + 1:] *= r.uniform(0.5, 2, z[f][day, CHECKS[j] + 1:].shape)
            z[f][day + 1:] *= r.uniform(0.5, 2, z[f][day + 1:].shape)
        y = inputs(z)
        assert np.array_equal(y[:day], x[:day], equal_nan=True) and np.array_equal(y[day, :j + 1], x[day, :j + 1], equal_nan=True)
    # nothing from a later year may change an earlier year's purchases
    z = {k: (v.copy() if v.ndim > 1 else v) for k, v in s.items()}
    for f in ("open", "high", "low", "close"):
        z[f][400:] *= r.uniform(0.9, 1.1, z[f][400:].shape)
    x, rest, ok = prepare(z)
    assert np.array_equal(walk(z, x, rest, ok, UNSEEN, first["form"])[1][:400], at[:400])
    print("no input and no purchase changes when everything later is changed")


# ---------------------------------------------------------------- run
def rows(path, s, at, use):
    d, k = np.where(use)
    cell = saving(s, at)[d, k]
    pd.DataFrame({"date": s["days"][d], "ticker": s["names"][k], "board": s["board"][k].astype(int), "bought": [W.clock(v) for v in at[d, k]],
                  "saved_range": cell.round(4), "saved_pct": (100 * cell * s["atr"][d, k]).round(4)}).to_csv(path, index=False, compression={"method": "gzip", "mtime": 0})


def run(data, out, grades=None):
    os.makedirs(out, exist_ok=True)
    s = W.load(data)
    stamp = hashlib.sha256(open(data, "rb").read()).hexdigest()
    cut = int(np.searchsorted(s["days"], f"{UNSEEN[0]}-01-01"))
    old = {k: (v if k in ("names", "board") else v[:cut]) for k, v in s.items()}
    first, at, use = old_years(old)
    rows(f"{out}/choices-old.csv.gz", old, at, use)
    json.dump({"data": stamp, **first}, open(f"{out}/results-old.json", "w"), indent=1)
    for f in FORMS:
        v = first[f]
        print(f"old years, {f}: order {v['order']:+.4f} (t {v['order_t']:+.1f}), saves {v['saves']:+.4f} of a range (t {v['t']:+.1f}), {v['saves_pct']:+.3f}%")
    print(f"best fixed way on the old years: {first['best_fixed_way']} {first['fixed'][first['best_fixed_way']]}")
    if not first["open_the_unseen_years"]:
        print("CLOSED on the old years. The unseen years were not scored.")
        return
    second, at, use = unseen_years(s, first["form"], first["best_fixed_way"], None if grades is None else top_grades(grades, s))
    rows(f"{out}/choices-unseen.csv.gz", s, at, use)
    json.dump({"data": stamp, **second}, open(f"{out}/results-unseen.json", "w"), indent=1)
    for k in ("board", "all"):
        v = second[k]
        print(f"unseen years, {k}: saves {v['saves']:+.4f} of a range (t {v['t']:+.1f}, {v['days']} days), {v['saves_pct']:+.3f}% a purchase")
    for k, v in second["bars"].items():
        print("  yes " if v else "  NO  ", k)
    print("PASS" if second["pass"] else "NOT A PASS")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("what", choices=["selftest", "run"])
    for k in ("--data", "--out", "--grades"):
        a.add_argument(k)
    x = a.parse_args()
    if x.what == "selftest":
        selftest()
    else:
        run(x.data, x.out, x.grades)


if __name__ == "__main__":
    main()
