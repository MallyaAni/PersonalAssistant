#!/usr/bin/env python3
"""Checks for Test #146 on made-up data.  python3 selftest.py"""
import numpy as np
import pandas as pd

import equal_risk as e

done = []


def check(name, ok, note=""):
    done.append(bool(ok))
    print(("ok    " if ok else "FAIL  ") + name + (f"   {note}" if note else ""))


def world(seed, spread, reward, dates=97, n=500, baskets=250, size=8, premium=1.0, real=True):
    """Stocks whose true swings differ by `spread`; mean return = premium * beta + reward * excess variance."""
    g = np.random.default_rng(seed)
    swing = 0.02 * np.exp(spread * g.normal(size=n) - spread ** 2 / 2)
    beta = 0.5 + 0.5 * swing / 0.02 if real else np.ones(n)
    names = np.array([f"T{k}" for k in range(n)])
    rows, ret = [], {}
    for t in range(dates):
        seen = swing * np.exp(0.09 * g.normal(size=n))                  # what 60 days of data would show
        pick = g.random((baskets, n)).argsort(1)[:, :size]
        held = np.exp(0.25 * g.normal(size=pick.shape))
        inv = 1 / seen[pick]
        day = f"{t:04d}"
        rows.append((day, names[pick], held / held.sum(1, keepdims=True), inv / inv.sum(1, keepdims=True)))
        own = np.sqrt(np.maximum(swing ** 2 - (beta * 0.009) ** 2, 1e-5))
        m = premium + 100 * 0.009 * np.sqrt(20) * g.normal()
        r = beta * m + reward * (swing ** 2 / 0.02 ** 2 - 1) + 100 * own * np.sqrt(20) * g.standard_t(5, n) / np.sqrt(5 / 3)
        ret[day] = pd.Series(r / 100, names)
    return rows, ret


# 1. arithmetic against a slow, plain version
rows, ret = world(1, 0.5, 0.0, dates=12, baskets=40)
hold, risk = e.outcomes(rows, ret)
day, names, held, sized = rows[5]
slow = sum(sized[7][k] * 100 * ret[day][names[7][k]] for k in range(8)) - 0.10 * sum(abs(sized[7][k] - held[7][k]) for k in range(8))
check("a resized basket earns what a plain loop says", abs(risk[5][7] - slow) < 1e-9)
c = e.compare(hold, risk, draws=300)
worst = np.sort(hold.ravel())[:24].mean()
check("bad windows are the average of the worst 5%", abs(c["bad_hold"] - worst) < 1e-9, f"{worst:.2f}")
check("the slice arm: extra = resized - hold * matched share", abs(c["extra"] - (risk.mean() - hold.mean() * c["bad_resized"] / c["bad_hold"])) < 1e-9)
same = e.compare(hold, hold, draws=300)
check("holding compared with itself shows nothing", same["extra"] == 0 and same["bad_ratio"] == 1)
half = e.compare(hold, 0.8 * hold, draws=300)
check("selling a fifth of everything cuts bad windows by a fifth and earns no credit", abs(half["bad_ratio"] - 0.8) < 1e-9 and abs(half["extra"]) < 1e-9)


# 2. verdicts over many made-up histories
def rate(k, **how):
    got = [e.compare(*e.outcomes(*world(s, **how)), draws=300) for s in range(100, 100 + k)]
    beats = np.mean([g["extra_95"][0] > 0 for g in got])
    risk_ok = np.mean([g["bad_ratio"] <= e.RISK_BAR and g["bad_ratio_95"][1] < 1 for g in got])
    return beats, risk_ok, np.mean([g["extra"] for g in got]), np.mean([g["bad_ratio"] for g in got]), np.std([g["extra"] for g in got])


b, r, x, q, sd = rate(60, spread=0.0, reward=0.0, real=False)
check("all stocks equally risky: no risk credit, almost never beats the slice", b <= 0.08 and r <= 0.02, f"beats {100 * b:.0f}%, ratio {q:.3f}, extra {x:+.3f}")
b, r, x, q, sd = rate(60, spread=0.5, reward=0.0)
check("swings differ and are not rewarded: smaller bad windows and a real extra", r >= 0.9 and x > 0.03, f"beats {100 * b:.0f}%, risk leg {100 * r:.0f}%, ratio {q:.3f}, extra {x:+.3f} (spread {sd:.3f})")
b, r, x, q, sd = rate(60, spread=0.5, reward=0.6)
check("wild stocks richly rewarded: resizing does not pass", b <= 0.05, f"beats {100 * b:.0f}%, ratio {q:.3f}, extra {x:+.3f}")

print(f"\n{sum(done)} of {len(done)} checks pass")
raise SystemExit(0 if all(done) else 1)
