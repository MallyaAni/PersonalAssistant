#!/usr/bin/env python3
"""Test #155: when fear jumps while the market is still in an uptrend, do last year's leaders beat simply holding the list?

  python3 wobble.py selftest
  python3 wobble.py plan --world later.npz --vix vix-daily.csv [--start D --stop D]        trade dates and picks, reads no result
  python3 wobble.py run  --world later.npz --vix vix-daily.csv --out DIR [--fund QQQ.1d.json.gz]

Signal at the close: VIX at least 1.10 times its ten-day average, and the list above its 200-day average.
Buy the top fifth by twelve-month return (last month left out) at the next close, hold 20 sessions, then look for the next signal.
"""
import argparse
import csv
import hashlib
import json
import warnings

import numpy as np

warnings.filterwarnings("ignore")
YEAR, MONTH, HOLD, FEAR, TREND, TOP = 252, 21, 20, 1.10, 200, 0.20
COST, BAR, BAR_T = 0.20, 0.40, 2.0                                           # points: one purchase and one sale at 0.10 each


# ---------------------------------------------------------------- the signal and the picks: nothing after session i
def average(x, n):
    c = np.concatenate([[0.0], np.cumsum(x)])
    out = np.full(len(x), np.nan)
    out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def market(R, L):
    """Daily return of the list, equal money in every name that was on it the evening before."""
    out = np.full(len(R), np.nan)
    for t in range(1, len(R)):
        on = L[t - 1] & np.isfinite(R[t])
        if on.sum() >= 100:
            out[t] = np.clip(R[t][on], -0.95, 5).mean()
    return out


def signals(vix, base):
    level = np.cumsum(np.log1p(np.nan_to_num(base)))
    return vix >= FEAR * average(vix, 10), level > average(level, TREND)


def candidates(w, i):
    full = np.isfinite(w["R"][i - YEAR + 1:i + 1]).sum(axis=0) >= YEAR - 10
    return np.where(w["L"][i] & full)[0]


def year_return(w, i, names):
    r = np.log1p(np.clip(np.nan_to_num(w["R"][i - YEAR + 1:i + 1 - MONTH][:, names]), -0.95, 3))
    return r.sum(axis=0)


def top(score, names):
    n = max(1, int(round(TOP * len(names))))
    return names[np.argsort(-score, kind="stable")[:n]]


def starts(on, first, last):
    """First signal, then the first signal at least 20 sessions after the previous start."""
    out, free = [], first
    for i in np.where(on)[0]:
        if free <= i <= last:
            out.append(int(i))
            free = i + HOLD
    return out


def plan(w, vix, start="0", stop="9"):
    base = market(w["R"], w["L"])
    fear, up = signals(vix, base)
    first = max(YEAR, int(np.searchsorted(w["days"], start)))
    last = min(len(w["R"]) - HOLD - 3, int(np.searchsorted(w["days"], stop, side="right")) - 1)
    rows = []
    for i in starts(fear & up, first, last):
        names = candidates(w, i)
        if len(names) >= 100:
            rows.append((i, names, top(year_return(w, i, names), names)))
    return rows, up, first, last


# ---------------------------------------------------------------- results
def gain(w, i, names):
    """Points made from the close of session i+1 over the next 20 sessions, equal money, left alone."""
    x = np.clip(np.nan_to_num(w["R"][i + 2:i + 2 + HOLD][:, names]), -0.95, 5)
    return 100 * (np.prod(1 + x, axis=0) - 1)


def tstat(x):
    x = np.asarray(x, float)
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 else 0.0


def judge(w, rows, up, first, last, draws=2000, seed=155):
    rng = np.random.default_rng(seed)
    lead, held, each = [], [], []
    for i, names, best in rows:
        g = gain(w, i, names)
        at = {n: k for k, n in enumerate(names)}
        lead.append(g[[at[n] for n in best]].mean())
        held.append(g.mean())
        each.append(g)
    lead, held = np.array(lead), np.array(held)
    d = lead - held - COST
    half = len(d) // 2
    out = {"trades": len(d), "net": float(d.mean()), "t": tstat(d), "won": float(np.mean(d > 0)), "leaders": float(lead.mean()), "list": float(held.mean()),
           "first_half": float(d[:half].mean()), "second_half": float(d[half:].mean()), "without_best_three": float(np.sort(d)[:-3].mean()),
           "worst": float(d.min()), "worst_leaders": float(lead.min()), "worst_list": float(held.min())}
    # without any one industry
    worst = (9e9, "")
    for c in np.unique(w["code"]):
        x = []
        for (i, names, best), g in zip(rows, each):
            keep = w["code"][names] != c
            pick = np.isin(names, best) & keep
            x.append(g[pick].mean() - g[keep].mean() - COST if pick.any() else -COST)
        worst = min(worst, (float(np.mean(x)), int(c)))
    out["without_weakest_industry"] = worst[0]
    # worthless picks on the same dates: scores that stay with a company and lean on its industry
    luck = []
    for _ in range(draws):
        s = rng.normal(size=w["R"].shape[1]) + 0.7 * rng.normal(size=w["code"].max() + 1)[w["code"]]
        luck.append(np.mean([g[np.argsort(-s[names])[: len(best)]].mean() - g.mean() for (i, names, best), g in zip(rows, each)]))
    out["beats_worthless_picks"] = float(np.mean(out["net"] + COST > np.array(luck)))
    # the same leaders on other uptrend days: does the fear matter?
    pool = [i for i in range(first, last + 1, 5) if up[i]]
    other = []
    for i in pool:
        names = candidates(w, i)
        if len(names) >= 100:
            g = gain(w, i, names)
            other.append(g[np.isin(names, top(year_return(w, i, names), names))].mean() - g.mean() - COST)
    other = np.array(other)
    out["any_uptrend_day"] = float(other.mean())
    out["beats_random_uptrend_dates"] = float(np.mean([out["net"] > rng.choice(other, len(d)).mean() for _ in range(draws)]))
    out["bars"] = {"beats the list by 0.40 a trade after costs": out["net"] >= BAR, "t at least 2": out["t"] >= BAR_T,
                   "both halves above zero": out["first_half"] > 0 and out["second_half"] > 0, "without its best three trades": out["without_best_three"] > 0,
                   "without any one industry": out["without_weakest_industry"] > 0, "above 97.5% of worthless picks": out["beats_worthless_picks"] >= 0.975}
    out["pass"] = all(out["bars"].values())
    return out, lead, held


def fund(path, days, rows):
    """What a fund such as QQQ did over the same 20 sessions, dividends included."""
    import gzip

    import pandas as pd
    r = json.loads(gzip.open(path).read())["chart"]["result"][0]
    s = pd.Series(r["indicators"]["adjclose"][0]["adjclose"], pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d"), dtype=float)
    s = s[~s.index.duplicated()].reindex(days).ffill().to_numpy()
    return np.array([100 * (s[i + 1 + HOLD] / s[i + 1] - 1) for i, _, _ in rows])


# ---------------------------------------------------------------- self-test
def fake(seed, edge=0.0, names=300, T=2600):
    r = np.random.default_rng(seed)
    code, beta, vol = r.integers(0, 12, names), r.uniform(0.6, 1.6, names), r.uniform(0.012, 0.035, names)
    m = r.standard_t(5, T) * 0.008 + 0.0006
    vix = np.exp(3 + np.cumsum(np.concatenate([[0], -9 * m[1:] * 0.5 + r.normal(0, 0.03, T - 1)]) * 0.5))
    for t in range(1, T):                                                    # keeps the made-up VIX near 18
        vix[t:] *= np.exp(-0.05 * (np.log(vix[t]) - 2.9)) if t % 5 == 0 else 1
    e = r.standard_t(5, (T, names)) * vol * 0.75
    R = beta * m[:, None] + r.normal(0, 0.005, (T, 12))[:, code] + e
    w = {"R": R, "L": np.ones(R.shape, bool), "code": code, "days": np.array([f"{t:05d}" for t in range(T)])}
    if edge:
        rows, *_ = plan(w, vix)
        for i, _, best in rows:
            R[i + 2:i + 2 + HOLD, best] += edge / 100 / HOLD
    return w, vix


def selftest():
    wins = 0
    for seed in range(12):
        w, vix = fake(seed)
        rows, up, first, last = plan(w, vix)
        o, *_ = judge(w, rows, up, first, last, 200)
        wins += o["pass"]
        if seed < 4:
            print(f"no edge, seed {seed}: {o['trades']} trades, {o['net']:+.2f} (t {o['t']:+.1f}), pass {o['pass']}")
    print(f"no-edge markets that passed: {wins} of 12")
    assert wins <= 1
    w, vix = fake(20, edge=2.0)
    rows, up, first, last = plan(w, vix)
    o, *_ = judge(w, rows, up, first, last, 200)
    print(f"planted 2 points: {o['net']:+.2f} (t {o['t']:+.1f}), pass {o['pass']}")
    assert o["pass"]
    cut = rows[5][0]
    z, v = dict(w, R=w["R"].copy()), vix.copy()
    z["R"][cut + 1:], v[cut + 1:] = 0.03, 80.0
    other = plan(z, v)[0]
    assert [r[0] for r in other[:6]] == [r[0] for r in rows[:6]] and all((a[2] == b[2]).all() for a, b in zip(other[:6], rows[:6]))
    print("no date or pick changes when everything after the signal is changed")


# ---------------------------------------------------------------- run
def load(path, vix_file):
    z = np.load(path, allow_pickle=False)
    w = {"R": z["R"].astype(float), "L": z["L"], "code": z["code"].astype(int), "days": z["days"].astype(str), "names": z["names"].astype(str)}
    v = {row["DATE"]: float(row["CLOSE"]) for row in csv.DictReader(open(vix_file))}
    out, last = [], np.nan
    for d in w["days"]:
        last = v.get(d, last)
        out.append(last)
    return w, np.array(out)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["selftest", "plan", "run"])
    for k in ("--world", "--vix", "--out", "--fund"):
        a.add_argument(k)
    a.add_argument("--start", default="0")
    a.add_argument("--stop", default="9")
    x = a.parse_args()
    if x.mode == "selftest":
        return selftest()
    w, vix = load(x.world, x.vix)
    rows, up, first, last = plan(w, vix, x.start, x.stop)
    mark = hashlib.sha256(b"".join(np.concatenate([[i], np.sort(b)]).astype("int32").tobytes() for i, _, b in rows)).hexdigest()
    print(len(rows), "trades", w["days"][rows[0][0]], "to", w["days"][rows[-1][0]], "; names to pick from", int(np.median([len(n) for _, n, _ in rows])), "; picks", mark)
    if x.mode == "plan":
        return None
    out, lead, held = judge(w, rows, up, first, last)
    out["picks"] = mark
    if x.fund:
        f = fund(x.fund, w["days"], rows)
        out["fund"], out["net_vs_fund"], out["net_vs_fund_t"] = float(f.mean()), float((lead - f - COST).mean()), tstat(lead - f - COST)
    json.dump(out, open(f"{x.out}/results.json", "w"), indent=1)
    with open(f"{x.out}/trades.csv", "w", newline="") as f:
        t = csv.writer(f)
        t.writerow(["signal", "bought", "leaders_pct", "list_pct", "leaders_bought"])
        for (i, _, best), p, q in zip(rows, lead, held):
            t.writerow([w["days"][i], w["days"][i + 1], round(p, 3), round(q, 3), " ".join(sorted(w["names"][best]))])
    print(json.dumps(out, indent=1))
    return None


if __name__ == "__main__":
    main()
