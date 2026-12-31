#!/usr/bin/env python3
"""Test #154: once she has decided to buy a stock today, when in the day should she buy?

  python3 when_to_buy.py selftest
  python3 when_to_buy.py fills  --sample SAMPLE.npz --out DIR     picks the bar each rule buys at, reads no result
  python3 when_to_buy.py run    --sample SAMPLE.npz --out DIR

Every rule buys once and always by 15:55, so the only thing scored is the price paid.
A sample holds five-minute bars (days x 78 bars x names) and what was known before the open.
Built by samples.py. Rules and bars: ../test-154-registration.md
"""
import argparse
import hashlib
import json
import os

import numpy as np

BARS, LAST = 78, 77                 # 09:30 to 16:00; the last bar starts 15:55
AT_1000, AT_1030, AT_1130 = 6, 12, 24
CUTOFF = 75                         # last deciding bar starts 15:45 and fills at 15:50
STRETCH, NEAR = 0.20, 0.50          # both in typical daily ranges (ATR14); the live alert's numbers
RULES = ("wait for VWAP", "dip", "dip+trend+level", "dip, then reclaim", "do not chase", "EMA turn",
         "level, then reclaim", "10:30", "close", "gap rule")
BAR_SIZE, BAR_T, BAR_T_OPEN = 0.02, 3.1, 2.0


# ---------------------------------------------------------------- what the chart shows at the end of each bar
def lines(s):
    """Session VWAP through each finished bar, and 9/21 EMAs of 15-minute closes that carry over from earlier days."""
    typical = (s["high"] + s["low"] + s["close"]) / 3
    vol = np.where(np.isfinite(s["volume"]), s["volume"], 0.0)
    money, shares = np.cumsum(typical * vol, axis=1), np.cumsum(vol, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        vwap = np.where(shares > 0, money / shares, s["close"])
    days, _, names = s["close"].shape
    c15 = s["close"][:, 2::3]                                               # 26 fifteen-minute closes a day
    flat = c15.reshape(days * 26, names)
    turn = np.zeros((days * 26, names), bool)
    e9 = e21 = None
    for i in range(len(flat)):
        x = flat[i]
        if e9 is None:
            e9, e21 = x.copy(), x.copy()
            continue
        ok = np.isfinite(x)
        n9 = np.where(ok, np.where(np.isfinite(e9), x * 0.2 + e9 * 0.8, x), e9)
        n21 = np.where(ok, np.where(np.isfinite(e21), x * 2 / 22 + e21 * 20 / 22, x), e21)
        turn[i] = ok & (n9 > n21) & (n9 > e9) & (n21 > e21)
        e9, e21 = n9, n21
    up = np.zeros(s["close"].shape, bool)
    up[:, 2::3] = turn.reshape(days, 26, names)
    return vwap, up


def first(mask, start, stop):
    """First bar in [start, stop] where mask holds, else -1. start may differ by stock and day."""
    k = np.arange(BARS)[None, :, None]
    begin = np.asarray(start)[:, None, :] if np.ndim(start) else start
    m = mask & (k >= begin) & (k <= stop)
    return np.where(m.any(axis=1), m.argmax(axis=1), -1)


def fills(s):
    """The bar whose open each rule buys at. Decisions use finished bars only and fill at the next bar's open."""
    c, low = s["close"], s["low"]
    vwap, up = lines(s)
    atr = s["atr"][:, None, :]                                              # share of price, known before the open
    away = (c / vwap - 1) / atr
    days, _, names = c.shape
    shape = (days, names)
    nxt = lambda k, fallback: np.where(k >= 0, np.minimum(k + 1, LAST), fallback).astype(int)     # noqa: E731
    out = {}
    out["wait for VWAP"] = nxt(first(c <= vwap, 0, CUTOFF), LAST)
    d = first(away <= -STRETCH, 0, AT_1130 - 1)
    out["dip"] = nxt(d, AT_1130)
    near = np.minimum(np.abs(c / s["prior_low"][:, None, :] - 1), np.abs(c / s["ema21"][:, None, :] - 1)) / atr <= NEAR
    gate = first((away <= -STRETCH) & near & s["trend_up"][:, None, :], 0, AT_1130 - 1)
    out["dip+trend+level"] = nxt(gate, AT_1130)
    back = first(c > vwap, np.where(d >= 0, d + 1, BARS), CUTOFF)
    out["dip, then reclaim"] = np.where(d >= 0, nxt(back, LAST), AT_1130)
    at10 = AT_1000 - 1
    chase = away[:, at10] >= STRETCH
    calm = first(c <= vwap, np.full(shape, AT_1000), CUTOFF)
    out["do not chase"] = np.where(chase, nxt(calm, LAST), AT_1000)
    out["EMA turn"] = nxt(first(up, 0, CUTOFF), LAST)
    touch = first(low <= s["prior_low"][:, None, :], 0, CUTOFF)
    regain = first((c > vwap) & (c > s["prior_low"][:, None, :]), np.where(touch >= 0, touch + 1, BARS), CUTOFF)
    out["level, then reclaim"] = np.where(touch >= 0, nxt(regain, LAST), LAST)
    out["10:30"] = np.full(shape, AT_1030)
    out["close"] = np.full(shape, LAST)
    gap = (s["open"][:, 0] / s["prior_close"] - 1) / s["atr"]
    out["gap rule"] = np.where(gap >= STRETCH, LAST, 0)
    return out


# ---------------------------------------------------------------- score
def usable(s):
    ok = np.isfinite(s["atr"]) & (s["atr"] > 0) & np.isfinite(s["prior_low"]) & np.isfinite(s["ema21"])
    return ok & np.isfinite(s["prior_close"]) & np.isfinite(s["open"]).all(axis=1) & np.isfinite(s["close"]).all(axis=1)


def saved(s):
    """What buying at the open of each bar saves against buying at the day's open, in typical daily ranges and in %."""
    pct = 100 * (s["open"][:, :1] / s["open"] - 1)
    return pct / (100 * s["atr"][:, None, :]), pct


def by_day(cell, ok):
    n = ok.sum(axis=1)
    return np.where(n >= 20, np.where(ok, cell, 0).sum(axis=1) / np.maximum(n, 1), np.nan)


def tstat(x):
    x = x[np.isfinite(x)]
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 and x.std() > 0 else 0.0


def score(s, buy, groups=None):
    ok = usable(s)
    units, pct = saved(s)
    path = np.stack([by_day(units[:, k], ok) for k in range(BARS)], axis=1)             # the day's average stock
    wild = np.zeros(ok.shape, bool)
    for d in range(ok.shape[0]):
        if ok[d].sum() >= 20:
            wild[d] = ok[d] & (s["atr"][d] >= np.nanquantile(s["atr"][d][ok[d]], 2 / 3))
    out = {"stock_days": int(ok.sum()), "days": int(np.isfinite(path[:, 0]).sum()), "names": int(ok.any(axis=0).sum()),
           "typical_range_pct": float(100 * np.nanmedian(s["atr"][ok]))}
    best = units.max(axis=1)
    out["perfect_hindsight"] = float(np.nanmean(by_day(best, ok)))
    out["perfect_hindsight_pct"] = float(np.nanmean(by_day(pct.max(axis=1), ok)))
    k = np.arange(ok.shape[1])[None, :]
    di = np.arange(ok.shape[0])[:, None]
    half = np.arange(ok.shape[0]) < ok.shape[0] / 2
    for rule in RULES:
        at = buy[rule]
        mine = by_day(units[di, at, k], ok)
        same = np.array([np.nan if not np.isfinite(path[d, 0]) else path[d, at[d][ok[d]]].mean() for d in range(len(at))])
        skill = mine - same
        row = {"vs_open": float(np.nanmean(mine)), "vs_open_t": tstat(mine), "vs_open_pct": float(np.nanmean(by_day(pct[di, at, k], ok))),
               "vs_same_times": float(np.nanmean(skill)), "vs_same_times_t": tstat(skill),
               "first_half": float(np.nanmean(mine[half])), "second_half": float(np.nanmean(mine[~half])),
               "wild_third": float(np.nanmean(by_day(units[di, at, k], wild))),
               "without_five_best_days": float(np.sort(mine[np.isfinite(mine)])[:-5].mean()),
               "median_time": clock(np.median(at[ok])), "better_days": float(np.mean(mine[np.isfinite(mine)] > 0))}
        row["pass"] = bool(row["vs_open"] >= BAR_SIZE and row["vs_open_t"] >= BAR_T_OPEN and row["vs_same_times_t"] >= BAR_T
                           and row["first_half"] > 0 and row["second_half"] > 0 and row["wild_third"] > 0
                           and row["without_five_best_days"] > 0)
        if rule in ("10:30", "close"):                                      # a clock rule has no "same times": the open is its only rival
            row["pass"] = bool(row["vs_open"] >= BAR_SIZE and row["vs_open_t"] >= BAR_T and row["first_half"] > 0
                               and row["second_half"] > 0 and row["wild_third"] > 0 and row["without_five_best_days"] > 0)
        out[rule] = row
    return out


def clock(k):
    m = 570 + 5 * int(k)
    return f"{m // 60:02d}:{m % 60:02d}"


# ---------------------------------------------------------------- self-test: no edge must score zero, a planted one must show
def walk(days, names, seed, pull=0.0):
    r = np.random.default_rng(seed)
    curve = 1 + 1.6 * np.abs(np.linspace(-1, 1, BARS)) ** 3                 # busier at both ends
    atr = r.uniform(0.015, 0.06, names)
    open_, high, low, close = (np.zeros((days, BARS, names)) for _ in range(4))
    prior_close, prior_low = np.zeros((days, names)), np.zeros((days, names))
    p, last_low = np.full(names, 50.0), np.full(names, 49.0)
    for d in range(days):
        prior_close[d], prior_low[d] = p, last_low
        p = p * np.exp(r.normal(0, 0.4 * atr))
        day_mkt = r.normal(0, 1, (BARS, 5)) * 0.35
        money = shares = 0.0
        for k in range(BARS):
            open_[d, k] = p
            steps = (r.normal(0, 1, (5, names)) + day_mkt[k][:, None]) * atr * 0.55 * np.sqrt(curve[k] / curve.sum() / 5)
            line = money / shares if k else p
            path = [p]
            for j in range(5):
                path.append(path[-1] * np.exp(steps[j] - pull * np.log(path[-1] / line) / 5))
            path = np.array(path)
            high[d, k], low[d, k], p = path.max(axis=0), path.min(axis=0), path[-1]
            close[d, k] = p
            typical = (high[d, k] + low[d, k] + close[d, k]) / 3
            money, shares = money + typical * curve[k], shares + curve[k]
        last_low = low[d].min(axis=0)
    c = close[:, -1]
    ema = np.vstack([c[:1], c[:-1]])
    return dict(open=open_, high=high, low=low, close=close, volume=np.broadcast_to(curve[None, :, None], close.shape).copy(),
                atr=np.broadcast_to(atr, (days, names)).copy(), prior_close=prior_close, prior_low=prior_low,
                ema21=ema, trend_up=r.random((days, names)) < 0.5)


def selftest():
    big = 0
    for seed in range(6):
        s = walk(105, 71, seed)
        o = score(s, fills(s))
        worst = max(abs(o[r]["vs_same_times_t"]) for r in RULES)
        worst_open = max(abs(o[r]["vs_open_t"]) for r in RULES)
        big += sum(o[r]["pass"] for r in RULES)
        print(f"no edge, seed {seed}: largest |t| {worst:.1f} against the same times, {worst_open:.1f} against the open")
    s = walk(105, 71, 99, pull=0.04)
    o = score(s, fills(s))
    print("planted pull to VWAP: " + ", ".join(f"{r} {o[r]['vs_same_times']:+.3f} (t {o[r]['vs_same_times_t']:.0f})" for r in RULES[:4]))
    assert big == 0 and o["dip"]["vs_same_times_t"] > 5
    # nothing after the deciding bar may change a decision
    r = np.random.default_rng(5)
    for day in (0, 40, 104):
        upto = {k: v[:day + 1] for k, v in s.items()}
        before = fills(upto)
        for rule in RULES:
            z = {k: v.copy() for k, v in upto.items()}
            for n in range(71):
                at = before[rule][day, n]
                for f in ("high", "low", "close", "volume"):
                    z[f][day, at:, n] *= r.uniform(0.5, 2)
                z["open"][day, at + 1:, n] *= 1.7
            assert (fills(z)[rule][day] == before[rule][day]).all(), rule
    print("no rule changes when everything after its deciding bar is changed")


# ---------------------------------------------------------------- run
def load(path):
    z = np.load(path, allow_pickle=False)
    return {k: z[k] for k in z.files}


def digest(buy):
    return hashlib.sha256(b"".join(buy[r].astype("int16").tobytes() for r in RULES)).hexdigest()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["selftest", "fills", "run"])
    a.add_argument("--sample")
    a.add_argument("--out")
    x = a.parse_args()
    if x.mode == "selftest":
        return selftest()
    s = load(x.sample)
    keep = {k: v for k, v in s.items() if k not in ("days", "names")}
    buy = fills(keep)
    tag = os.path.splitext(os.path.basename(x.sample))[0]
    ok = usable(keep)
    if x.mode == "fills":
        print(tag, "stock-days", int(ok.sum()), "days", len(s["days"]), "decisions", digest(buy))
        for r in RULES:
            at = buy[r][ok]
            print(f"  {r:20s} median {clock(np.median(at))}, at the last bar {np.mean(at == LAST):.0%}")
        return None
    out = score(keep, buy)
    out["decisions"] = digest(buy)
    json.dump(out, open(os.path.join(x.out, f"results-{tag}.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if not isinstance(v, dict)}))
    for r in RULES:
        o = out[r]
        print(f"{r:20s} vs open {o['vs_open']:+.3f} (t {o['vs_open_t']:+.1f}, {o['vs_open_pct']:+.3f}%)  vs same times {o['vs_same_times']:+.3f}"
              f" (t {o['vs_same_times_t']:+.1f})  halves {o['first_half']:+.3f} {o['second_half']:+.3f}  wild {o['wild_third']:+.3f}  {'PASS' if o['pass'] else 'fail'}")
    return None


if __name__ == "__main__":
    main()
