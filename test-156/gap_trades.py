#!/usr/bin/env python3
"""Test #156: does a stock's own opening gap still fade by the close, 2017 to 2026, and is it worth trading?

  python3 gap_trades.py selftest
  python3 gap_trades.py run --bars later-bars.npz --out DIR

A. The side of the day, for trades she makes anyway: after an own gap up buy at the close and sell at the open; after an own gap
   down the reverse. No extra trades, no extra cost.
B. The swap, extra trades: a jumpy stock already held is sold at the open after a large own gap up and bought back at the close.
Own gap: opening gap in typical daily ranges (ATR14), less the day's median gap across the list. Same formula as test-154/own_gap.py.
"""
import argparse
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-154"))
import own_gap as og  # noqa: E402
from when_to_buy import tstat  # noqa: E402

warnings.filterwarnings("ignore")
GAP, BIG, COST = 0.25, 0.50, 0.10                                            # cost of one sale and one purchase, in %
BAR_RANGE, BAR_T, BAR_SWAP = 0.02, 3.0, 0.10
PARTS = (("2018 to 2020", "2017-12-11", "2020-12-31"), ("2021 to 2023", "2021-01-01", "2023-12-31"), ("2024 to 2026", "2024-01-01", "2026-12-31"))
UNSEEN = "2017-12-11"                                                        # amendment 1 already used April to December 8, 2017


def table(o, h, lo, c, v, group):
    """own_gap.table without its $5 floor, which on split-adjusted prices would quietly use later splits. The day's median gap
    comes from the main list only."""
    prior = og.lag(c)
    with np.errstate(all="ignore"):
        span = (np.maximum(h, prior) - np.minimum(lo, prior)) / prior
        atr = og.lag(pd.DataFrame(np.where(span < 1, span, np.nan)).rolling(14, min_periods=10).mean().to_numpy())
        dollars = og.lag(pd.DataFrame(c * v).rolling(20, min_periods=15).median().to_numpy())
        seen = og.lag(pd.DataFrame(np.isfinite(c).astype(float)).rolling(120, min_periods=100).sum().to_numpy())
        sane = (o > 0) & (lo <= o * 1.0001) & (o <= h * 1.0001) & (lo <= c * 1.0001) & (c <= h * 1.0001) & (h < 2 * lo)
        jump = o / prior - 1
        ok = sane & (dollars >= 20e6) & (seen >= 100) & (atr > 0.002) & (np.abs(jump) < 0.4)
        gap = np.where(ok, jump / atr, np.nan)
        own = gap - np.nanmedian(np.where(group, gap, np.nan), axis=1)[:, None]
        pct = np.where(ok, 100 * (1 - c / o), np.nan)                        # what a seller at the open keeps by the close
    ok &= (ok & group).sum(axis=1)[:, None] >= 100
    return own, pct, atr, ok


def jumpy(atr, ok, group):
    """The third of the main list with the widest typical range; a look-alike counts when it is at least that wide."""
    out, main_list = np.zeros(ok.shape, bool), ok & group
    for d in np.where(main_list.any(axis=1))[0]:
        out[d] = ok[d] & (atr[d] >= np.quantile(atr[d][main_list[d]], 2 / 3))
    return out


def line(cell, pick, dates, cost=0.0, need=3):
    a = og.daily(cell, pick, need) - cost
    f = a[np.isfinite(a)]
    out = {"events": int(pick.sum()), "days": len(f), "mean": float(f.mean()) if len(f) else float("nan"), "t": tstat(f),
           "without_best_five": float(np.sort(f)[:-5].mean()) if len(f) > 10 else float("nan"), "parts": {}}
    for name, start, stop in PARTS:
        m = a[(dates >= start) & (dates <= stop)]
        m = m[np.isfinite(m)]
        if len(m):
            out["parts"][name] = [float(m.mean()), tstat(m)]
    return out


def judge(own, pct, atr, ok, group, dates):
    units = pct / (100 * atr)
    base, wild = ok & group, jumpy(atr, ok, group)
    up, down = own >= GAP, own <= -GAP
    out = {"stock_days": int(base.sum()), "sessions": int(base.any(axis=1).sum()), "names": int(base.any(axis=0).sum())}
    a = {"gap up, in daily ranges": line(units, base & up, dates), "gap up, in %": line(pct, base & up, dates),
         "gap down, in daily ranges": line(units, base & down, dates), "gap down, in %": line(pct, base & down, dates),
         "gap up, jumpiest third, in %": line(pct, base & wild & up, dates), "gap down, jumpiest third, in %": line(pct, base & wild & down, dates),
         "in line, in %": line(pct, base & (np.abs(own) < GAP), dates),
         "look-alikes, gap up, in %": line(pct, ok & ~group & up, dates), "look-alikes, gap down, in %": line(pct, ok & ~group & down, dates)}
    u, d = a["gap up, in daily ranges"], a["gap down, in daily ranges"]
    a["bars"] = {"open beats close by 0.02 of a range after a gap up, t 3": bool(u["mean"] >= BAR_RANGE and u["t"] >= BAR_T),
                 "close beats open by 0.02 after a gap down, t 3": bool(d["mean"] <= -BAR_RANGE and d["t"] <= -BAR_T),
                 "both hold in every period": bool(all(x[0] > 0 for x in u["parts"].values()) and all(x[0] < 0 for x in d["parts"].values())),
                 "gap up holds in the jumpiest third": bool(a["gap up, jumpiest third, in %"]["mean"] > 0)}
    a["pass"] = all(a["bars"].values())
    big = own >= BIG
    s = line(pct, base & wild & big, dates, COST)
    years = (base & wild).sum() / 252
    b = {"after cost, jumpiest third, in %": s, "after cost, whole list, in %": line(pct, base & big, dates, COST),
         "after cost, look-alikes, in %": line(pct, ok & ~group & big, dates, COST),
         "events a year on one stock": float((base & wild & big).sum() / years),
         "added a year on one stock, in %": float(np.nansum(np.where(base & wild & big, pct - COST, 0)) / years),
         "worst day for one swap, in %": float(np.nanmin(np.where(base & wild & big, pct - COST, np.nan)))}
    b["bars"] = {"makes 0.10% a swap after costs, t 3": bool(s["mean"] >= BAR_SWAP and s["t"] >= BAR_T),
                 "above zero in every period": bool(all(x[0] > 0 for x in s["parts"].values())),
                 "above zero without its five best days": bool(s["without_best_five"] > 0),
                 "above zero counting every swap once": bool(b["added a year on one stock, in %"] > 0)}
    b["pass"] = all(b["bars"].values())
    out["A side of the day"], out["B swap"] = a, b
    return out


def selftest():
    dates = pd.bdate_range("2016-07-01", "2026-12-24").strftime("%Y-%m-%d").to_numpy()[::2][:1200]      # spans all three periods
    group = np.ones(300, bool)[None, :]
    passed = []
    for seed in range(4):
        o = judge(*table(*og.made_up(seed, 0.0), group), group, dates)
        a, b = o["A side of the day"], o["B swap"]
        passed += [a["pass"], b["pass"]]
        print(f"no fade, seed {seed}: gap up {a['gap up, in %']['mean']:+.3f}% (t {a['gap up, in %']['t']:+.1f}), swap {b['after cost, jumpiest third, in %']['mean']:+.3f}% (t {b['after cost, jumpiest third, in %']['t']:+.1f})")
    assert not any(passed)
    o = judge(*table(*og.made_up(9, 0.3), group), group, dates)
    print(f"planted fade: A {o['A side of the day']['pass']}, B {o['B swap']['pass']}, swap {o['B swap']['after cost, jumpiest third, in %']['mean']:+.3f}%")
    assert o["A side of the day"]["pass"] and o["B swap"]["pass"]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["selftest", "run"])
    a.add_argument("--bars")
    a.add_argument("--out")
    x = a.parse_args()
    if x.mode == "selftest":
        return selftest()
    z = np.load(x.bars)
    dates, group = z["days"].astype(str), ~z["lookalike"][None, :]
    own, pct, atr, ok = table(*(z[k].astype(float) for k in "ohlcv"), group)
    ok &= (dates >= UNSEEN)[:, None]
    out = judge(own, pct, atr, ok, group, dates)
    json.dump(out, open(f"{x.out}/results.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if not isinstance(v, dict)}))
    for part in ("A side of the day", "B swap"):
        print(part, "PASS" if out[part]["pass"] else "FAIL", json.dumps(out[part]["bars"]))
        for k, v in out[part].items():
            if isinstance(v, dict) and "mean" in v:
                print(f"  {k:36s} {v['mean']:+.4f} (t {v['t']:+.1f}), {v['events']} events, " + ", ".join(f"{n} {p[0]:+.3f}" for n, p in v["parts"].items()))
            elif isinstance(v, float):
                print(f"  {k:36s} {v:+.3f}")
    return None


if __name__ == "__main__":
    main()
