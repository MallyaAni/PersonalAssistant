#!/usr/bin/env python3
"""Test #154, amendment 1: after a stock gaps up on its own, buy at the close instead of the open.

  python3 own_gap.py selftest
  python3 own_gap.py run --bars google.npz --out DIR       years 2000 to 2008 and April to December 2017

Own gap: the stock's opening gap in typical daily ranges, less the day's median gap across the list.
"""
import argparse
import json
import warnings

import numpy as np
import pandas as pd

import when_to_buy as w

warnings.filterwarnings("ignore")
UP, SAVE, BAR_T = 0.25, 0.02, 3.0
PARTS = (("2000 to 2002", "2000-01-01", "2002-12-31"), ("2003 to 2005", "2003-01-01", "2005-12-31"),
         ("2006 to 2008", "2006-01-01", "2008-12-31"), ("Apr to Dec 2017", "2017-04-03", "2017-12-08"))


def lag(x):
    out = np.full_like(x, np.nan)
    out[1:] = x[:-1]
    return out


def table(o, h, lo, c, v):
    """Everything except the open itself comes from earlier sessions."""
    prior = lag(c)
    with np.errstate(all="ignore"):
        span = (np.maximum(h, prior) - np.minimum(lo, prior)) / prior
        span = np.where(span < 1, span, np.nan)
        atr = lag(pd.DataFrame(span).rolling(14, min_periods=10).mean().to_numpy())
        dollars = lag(pd.DataFrame(c * v).rolling(20, min_periods=15).median().to_numpy())
        seen = lag(pd.DataFrame(np.isfinite(c).astype(float)).rolling(120, min_periods=120).sum().to_numpy())
        sane = (o > 0) & (lo <= o * 1.0001) & (o <= h * 1.0001) & (lo <= c * 1.0001) & (c <= h * 1.0001) & (h < 2 * lo)
        jump = o / prior - 1
        ok = sane & (prior >= 5) & (dollars >= 20e6) & (seen >= 100) & (atr > 0.002) & (np.abs(jump) < 0.4) & np.isfinite(jump)
        gap = np.where(ok, jump / atr, np.nan)
        own = gap - np.nanmedian(gap, axis=1)[:, None]
        pct = np.where(ok, 100 * (1 - c / o), np.nan)                        # saved by buying at the close; zero on average for random prices
    enough = ok.sum(axis=1) >= 100
    return own, pct / (100 * atr), pct, atr, ok & enough[:, None]


def daily(cell, pick, need=3):
    n = pick.sum(axis=1)
    return np.where(n >= need, np.where(pick, np.nan_to_num(cell), 0).sum(axis=1) / np.maximum(n, 1), np.nan)


def summary(own, units, pct, atr, ok, dates):
    up, down = ok & (own >= UP), ok & (own <= -UP)
    middle = np.nanmean(np.where(ok, units, np.nan), axis=1)
    a, b, p = daily(units, up), daily(units, down), daily(pct, up)
    wild = np.zeros(ok.shape, bool)
    for d in np.where(ok.any(axis=1))[0]:
        wild[d] = ok[d] & (atr[d] >= np.quantile(atr[d][ok[d]], 2 / 3))
    every = daily(np.where(up, units, 0.0), ok)                              # the rule applied to every purchase
    out = {"days": int(ok.any(axis=1).sum()), "stock_days": int(ok.sum()), "share_waiting": float(up.sum() / ok.sum()),
           "gap_up_saves": float(np.nanmean(a)), "t": w.tstat(a), "gap_up_saves_pct": float(np.nanmean(p)), "pct_t": w.tstat(p),
           "beyond_the_day": float(np.nanmean(a - middle)), "beyond_t": w.tstat(a - middle),
           "gap_down_saves": float(np.nanmean(b)), "gap_down_t": w.tstat(b),
           "jumpiest_third": float(np.nanmean(daily(units, up & wild))), "jumpiest_t": w.tstat(daily(units, up & wild)),
           "jumpiest_pct": float(np.nanmean(daily(pct, up & wild))),
           "every_purchase": float(np.nanmean(every)), "every_t": w.tstat(every),
           "days_it_helped": float(np.mean(a[np.isfinite(a)] > 0)), "parts": {}, "by_size": {}}
    for name, start, stop in PARTS:
        m = (dates >= start) & (dates <= stop)
        if m.any():
            out["parts"][name] = [float(np.nanmean(a[m])), w.tstat(a[m]), float(np.nanmean(p[m]))]
    for low, high in ((0.25, 0.5), (0.5, 1.0), (1.0, 99)):
        q = ok & (own >= low) & (own < high)
        out["by_size"][f"{low:g} to {high:g}"] = [float(np.nanmean(daily(units, q))), w.tstat(daily(units, q)), float(np.nanmean(daily(pct, q)))]
    out["bars"] = {"saves 0.02 of a range, t 3": bool(out["gap_up_saves"] >= SAVE and out["t"] >= BAR_T),
                   "beyond the day's average stock, t 3": bool(out["beyond_t"] >= BAR_T),
                   "above zero in every period": all(x[0] > 0 for x in out["parts"].values()),
                   "above zero in the jumpiest third": out["jumpiest_third"] > 0,
                   "waiting costs after a gap down, t 3": bool(out["gap_down_t"] <= -BAR_T)}
    out["pass"] = all(out["bars"].values())
    return out


def made_up(seed, fade):
    """Random prices with market and own gaps; a share `fade` of each stock's own gap is given back by the close."""
    r = np.random.default_rng(seed)
    days, names = 1200, 300
    size = r.uniform(0.01, 0.05, names)
    o, h, lo, c = (np.zeros((days, names)) for _ in range(4))
    p = np.full(names, 40.0)
    for d in range(days):
        own = r.normal(0, 0.35, names) * size
        gap = r.normal(0, 0.3) * size + own
        o[d] = p * np.exp(gap)
        step = 0.25 * 0.8 * size
        path = np.cumsum((r.normal(0, 1, (12, 1)) + r.normal(0, 1, (12, names))) * step - step ** 2, axis=0)      # a fair game: no drift in price
        path -= fade * own * np.linspace(1 / 12, 1, 12)[:, None]
        full = o[d] * np.exp(np.vstack([np.zeros(names), path]))
        h[d], lo[d], c[d] = full.max(axis=0), full.min(axis=0), full[-1]
        p = c[d]
        if d % 250 == 0:
            p = np.clip(p, 20, 80)
    return o, h, lo, c, np.full(o.shape, 5e6)


def selftest():
    dates = pd.bdate_range("2000-01-03", periods=1200).strftime("%Y-%m-%d").to_numpy()
    for seed in range(8):
        s = summary(*table(*made_up(seed, 0.0)), dates)
        print(f"no fade, seed {seed}: saves {s['gap_up_saves']:+.3f} (t {s['t']:+.1f}), beyond the day {s['beyond_the_day']:+.3f} (t {s['beyond_t']:+.1f})")
        assert not s["pass"] and abs(s["beyond_t"]) < 3
    s = summary(*table(*made_up(9, 0.25)), dates)
    print(f"planted fade: saves {s['gap_up_saves']:+.3f} (t {s['t']:+.1f}), after a gap down {s['gap_down_saves']:+.3f}")
    assert s["pass"]
    o, h, lo, c, v = made_up(3, 0.0)
    x = table(o, h, lo, c, v)[0][700]
    h[700:] *= 1.2                                                           # a different rest of the day, still a possible one
    lo[700:] *= 0.8
    c[700:] = lo[700:] + 0.3 * (h[700:] - lo[700:])
    v[700:] *= 3
    f = table(o, h, lo, c, v)[0][700]
    assert np.allclose(x, f, equal_nan=True) and np.isfinite(x).sum() > 100
    print("own gap is unchanged when everything after that day's open is changed")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["selftest", "run"])
    a.add_argument("--bars")
    a.add_argument("--out")
    x = a.parse_args()
    if x.mode == "selftest":
        return selftest()
    z = np.load(x.bars)
    dates = z["days"].astype(str)
    unseen = np.zeros(len(dates), bool)
    for _, start, stop in PARTS:
        unseen |= (dates >= start) & (dates <= stop)
    own, units, pct, atr, ok = table(*(z[k].astype(float) for k in "ohlcv"))
    ok &= unseen[:, None]                                                    # nothing outside the unseen years is scored
    out = summary(own, units, pct, atr, ok, dates)
    json.dump(out, open(f"{x.out}/results-own-gap.json", "w"), indent=1)
    print(json.dumps(out, indent=1))
    return None


if __name__ == "__main__":
    main()
