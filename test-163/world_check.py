#!/usr/bin/env python3
"""Test #163: the dial of Test #162, unchanged, on 14 markets abroad that nobody here has looked at.

  python3 world_check.py selftest
  python3 ../test-162/pull_world.py --out world.csv.gz                    closes from Yahoo; prints dates and counts, no result
  python3 world_check.py run --data world.csv.gz --out results.json       the verdict, once

Own 1.5 of the market more than 1% above its 200-day average, 0.5 more than 1% below, decided at a close and done at the next one. The rule and its costs
are imported from test-162/market_dial.py and cannot be set here. Price moves stand in for returns above bills. Rules and bars: ../test-163-registration.md
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-162"))
import market_dial as m  # noqa: E402
from pull_world import MARKETS  # noqa: E402

LEAST_YEARS, LEAST_EARLY, LEAST_MARKETS, SHARE, LUCK, COPIES, SEED = 15, 8, 12, 0.70, 0.99, 2000, 163
NEW = "2000-01-01"                                                           # QQQ was read from here on, so the years before are looked at on their own


def tidy(days, close):
    """Keeps what follows the last hole of more than 30 days. A move beyond 20% that the next day undoes is a bad print and is taken out."""
    hole = np.where(np.diff(pd.to_datetime(days).to_numpy()).astype("timedelta64[D]").astype(int) > 30)[0]
    if len(hole):
        days, close = days[hole[-1] + 1:], close[hole[-1] + 1:]
    x = np.log(close[1:] / close[:-1])
    y = np.append(x[1:], 0.0)
    bad = np.where((np.abs(x) > 0.20) & (np.abs(x + y) < 0.3 * np.abs(x)))[0]
    r = np.concatenate([[0.0], np.expm1(x)])
    for i in bad:
        r[i + 2 if i + 2 < len(r) else i + 1], r[i + 1] = np.expm1(x[i] + y[i]), 0.0
    return days, r, len(bad), len(hole)


def judge(data, copies=COPIES, show=print):
    """data: name -> (days, daily price moves). All markets are moved by the same share of their length, so that common crises stay common."""
    draw, whole, early, moved = np.random.default_rng(SEED).random(copies), {}, {}, []
    for name, (days, r) in data.items():
        own, zero = m.shares(np.cumprod(1 + r)), np.zeros(len(r))
        k = np.isfinite(own)
        if k.sum() < LEAST_YEARS * m.YEAR:
            show(f"  {name}: fewer than {LEAST_YEARS} years, left out")
            continue
        whole[name] = v = m.look(own[k], r[k], zero[k])
        moved.append([m.growth(m.after_cost(np.roll(own[k], 250 + int(u * (k.sum() - 500))), r[k], zero[k])) - v["hold"] for u in draw])
        e = k & (days < NEW)
        if e.sum() >= LEAST_EARLY * m.YEAR:
            early[name] = m.look(own[e], r[e], zero[e])
        show(f"  {name:12s} from {days[k][0]}: rule {v['rule']:5.1f}% a year, holding {v['hold']:5.1f}%, beyond {v['beyond_holding']:+5.1f} | beyond a steady share {v['beyond_steady']:+5.1f} | deepest fall {v['fall']:.0f}% "
             f"(holding {v['fall_holding']:.0f}%)" + (f" | before 2000: {early[name]['beyond_holding']:+.1f}, {early[name]['beyond_steady']:+.1f}" if name in early else ""))
    if len(whole) < LEAST_MARKETS or len(early) < 6:
        return {"markets": whole, "before_2000": early, "pass": None}
    need = int(np.ceil(SHARE * len(whole)))
    count = {k: sum(v[k] > 0 for v in whole.values()) for k in ("beyond_holding", "beyond_steady")}
    gain = {n: {k: float(np.mean([v[k] for v in q.values()])) for k in ("beyond_holding", "beyond_steady")} for n, q in (("whole", whole), ("before_2000", early))}
    luck = float((np.mean(moved, axis=0) < gain["whole"]["beyond_holding"]).mean())
    bars = {f"ahead of holding in at least {need} of {len(whole)}": count["beyond_holding"] >= need, f"ahead of a steady share with the same swing in at least {need} of {len(whole)}": count["beyond_steady"] >= need,
            "average gain above 99% of copies on wrong days": luck >= LUCK, "before 2000 alone: average ahead of holding and of a steady share": min(gain["before_2000"].values()) > 0}
    return {"markets": whole, "before_2000": early, "counts": count, "average": gain, "place_among_wrong_days": luck, "bars": {k: bool(v) for k, v in bars.items()}, "pass": bool(all(bars.values()))}


def run(path, out):
    data = {}
    raw = m.abroad(path)
    for name in MARKETS:
        if name in raw:
            days, r, bad, holes = tidy(*raw[name])
            data[name] = (days, r)
            if bad or holes:
                print(f"  {name}: {bad} bad prints taken out, {holes} holes above 30 days, used from {days[0]}")
    v = judge(data)
    if v["pass"] is None:
        raise SystemExit("STOP: too few markets for a verdict. Nothing is decided. Write to Claude before going on.")
    print(f"  ahead of holding in {v['counts']['beyond_holding']} of {len(v['markets'])}, of a steady share in {v['counts']['beyond_steady']}; averages {v['average']}; above {100 * v['place_among_wrong_days']:.1f}% of copies on wrong days")
    for k, ok in v["bars"].items():
        print("  pass" if ok else "  MISS", k)
    print("TEST #163:", "PASS. Goes to Ani with the results of #162." if v["pass"] else "NOT A PASS. The dial is closed for good.")
    if out:
        json.dump(v, open(out, "w"), indent=1)


START = dict(zip(MARKETS, (1965, 1984, 1988, 1990, 1980, 1987, 1997, 1998, 1984, 1991, 1993, 1988, 1994, 1998)))


def made_up(rng, common=0.6, trend=None):
    """14 markets that share part of their moves. trend: daily returns to cut six-year pieces from, or None for no pattern at all."""
    days = pd.bdate_range("1965-01-04", "2026-12-29")
    d, n, piece = days.strftime("%Y-%m-%d").to_numpy(str), len(days), 1500

    def path():
        if trend is None:
            return 0.0002 + 0.011 * rng.standard_t(5, n) / 1.29
        return np.concatenate([trend[s:s + piece] for s in rng.integers(0, len(trend) - piece, n // piece + 1)])[:n]
    both, out = path(), {}
    for name, first in START.items():
        r = common * both + (1 - common ** 2) ** 0.5 * path()
        k = d >= f"{first}-01-01"
        out[name] = (d[k], r[k])
    return out


def selftest():
    days = pd.bdate_range("2000-01-03", periods=700).strftime("%Y-%m-%d").to_numpy(str)
    close = 100 * np.cumprod(1 + 0.01 * np.random.default_rng(2).standard_normal(700))
    bent = close.copy()
    bent[400] *= 1.4
    assert tidy(days, bent)[2] == 1 and abs(np.prod(1 + tidy(days, bent)[1]) - close[-1] / close[0]) < 1e-6, "bad print"
    cut = np.r_[0:300, 340:700]
    assert tidy(days[cut], close[cut])[3] == 1 and len(tidy(days[cut], close[cut])[0]) == 360, "hole"
    rng = np.random.default_rng(4)
    found = sum(judge(made_up(rng), 200, lambda *_: None)["pass"] for _ in range(25))
    assert found <= 1, f"finds something in random markets: {found} of 25"
    print(f"self-test passed: random worlds {found} of 25")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=("selftest", "run"))
    p.add_argument("--data")
    p.add_argument("--out")
    a = p.parse_args()
    selftest() if a.what == "selftest" else run(a.data, a.out)


if __name__ == "__main__":
    main()
