#!/usr/bin/env python3
"""Test #155: can price alone pick stocks that beat simply holding the list, after costs?

  python3 leaders.py selftest
  python3 leaders.py picks --world W.npz                         hashes every pick, reads no result
  python3 leaders.py run   --world W.npz --out DIR [--start D --stop D]

A world holds daily returns (sessions x names), which names were on the list each session, and industry codes.
Built by worlds.py. Rules and bars: ../test-155-registration.md
"""
import argparse
import hashlib
import json
import warnings

import numpy as np

warnings.filterwarnings("ignore")
YEAR, MONTH, WEEK, EVERY, HOLD = 252, 21, 5, 5, 20
TOP, FEW, COST, PEERS, MIN_NAMES = 0.20, 20, 0.10, 10, 150
ARMS = ("smooth leaders", "own strength", "linked stocks moved first", "near its high", "leaders on a dip", "all together")


# ---------------------------------------------------------------- scores, from returns up to and including session i
def rank(x):
    out = np.full(len(x), np.nan)
    ok = np.isfinite(x)
    if ok.sum() > 1:
        out[ok] = x[ok].argsort().argsort() / (ok.sum() - 1) - 0.5
    return out


def group_mean(x, code):
    """Average of each name's industry, itself left out. NaN when fewer than five others."""
    n = np.bincount(code)
    total = np.stack([np.bincount(code, weights=row) for row in np.nan_to_num(x)])
    others = n[code] - 1
    return np.where(others >= 5, (total[:, code] - np.nan_to_num(x)) / np.maximum(others, 1), np.nan)


def scores(R, i, on, code):
    """One value per listed name; higher means buy. Names need a full year of returns."""
    past = R[i - YEAR + 1:i + 1][:, on]
    full = np.isfinite(past).sum(axis=0) >= YEAR - 10
    cols = np.where(on)[0][full]
    r = np.log1p(np.clip(np.nan_to_num(past[:, full]), -0.95, 3))
    m = r.mean(axis=1, keepdims=True)
    beta = ((r - r.mean(axis=0)) * (m - m.mean())).sum(axis=0) / ((m - m.mean()) ** 2).sum()
    own = r - beta * m                                                       # beyond the market
    ind = group_mean(own, code[cols])
    own = own - np.where(np.isfinite(ind), ind, 0)                           # beyond its industry
    window = slice(0, YEAR - MONTH)                                          # twelve months, leaving out the last one
    strength = r[window].sum(axis=0)
    smooth = np.sign(strength) * ((r[window] > 0).mean(axis=0) - (r[window] < 0).mean(axis=0))
    s = {"smooth leaders": rank(strength) + rank(smooth)}
    s["own strength"] = own[window].sum(axis=0) / own[window].std(axis=0)
    z = r - beta * m
    z = (z - z.mean(axis=0)) / z.std(axis=0)
    link = z.T @ z / YEAR
    np.fill_diagonal(link, -9)
    peers = np.argpartition(-link, PEERS, axis=1)[:, :PEERS]
    month = (r - beta * m)[-MONTH:].sum(axis=0)
    s["linked stocks moved first"] = month[peers].mean(axis=1) - month
    level = np.cumsum(r, axis=0)
    s["near its high"] = level[-1] - level.max(axis=0)
    s["leaders on a dip"] = rank(s["own strength"]) - rank(own[-WEEK:].sum(axis=0) / own.std(axis=0))
    s["all together"] = np.mean([rank(s[a]) for a in ARMS[:5]], axis=0)
    return cols, s


# ---------------------------------------------------------------- portfolios: a new fifth is bought every week and held 20 sessions
def picks(w, start, stop, arms=ARMS, score=scores):
    """For each formation session: the names on the list and, per arm, the top fifth and the top 20. Bought one session later."""
    R, L, code = w["R"], w["L"], w["code"]
    first = max(YEAR, int(np.searchsorted(w["days"], start)))
    last = min(len(R) - HOLD - 3, int(np.searchsorted(w["days"], stop, side="right")) - 1)
    out = []
    for i in range(first, last + 1, EVERY):
        if L[i].sum() < MIN_NAMES:
            continue
        cols, s = score(R, i, L[i], code)
        if len(cols) < MIN_NAMES:
            continue
        n = max(1, int(round(TOP * len(cols))))
        row = {"i": i, "list": cols}
        for a in arms:
            order = np.argsort(-np.where(np.isfinite(s[a]), s[a], -np.inf), kind="stable")
            row[a] = cols[order[:n]]
            row[a + " 20"] = cols[order[:FEW]]
        out.append(row)
    return out


def track(R, P, key):
    """Average daily return of the holdings bought under `key`, over all purchases still held, and the cost in points per 20 sessions."""
    T = len(R)
    total, count = np.zeros(T), np.zeros(T)
    before, traded = {}, []
    for k, row in enumerate(P):
        a = row["i"] + 2                                                     # decided at close i, bought at close i+1
        seg = np.nan_to_num(np.clip(R[a:a + HOLD][:, row[key]], -0.95, 5))
        grown = np.cumprod(1 + seg, axis=0).mean(axis=1)                     # bought in equal amounts, then left alone
        total[a:a + HOLD] += np.diff(np.concatenate([[1.0], grown])) / np.concatenate([[1.0], grown[:-1]])
        count[a:a + HOLD] += 1
        now, old = set(row[key].tolist()), before.get(k - HOLD // EVERY)
        if old is not None:
            traded.append(2 * (1 - len(now & old) / len(now)))
        before[k] = now
    return np.where(count > 0, total / np.maximum(count, 1), np.nan), COST * float(np.mean(traded)) if traded else 0.0


def tstat(x, lags=HOLD):
    """Mean and t with overlapping holdings allowed for (Newey-West)."""
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 60:
        return float("nan"), float("nan")
    e = x - x.mean()
    v = e @ e / n + 2 * sum((1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, lags + 1))
    return float(x.mean()), float(x.mean() / np.sqrt(v / n))


def judge(R, P, key, base, days, listkey="list"):
    """Points per 20 sessions: beyond the list, and beyond the list after its own market exposure is taken out."""
    mine, cost = track(R, P, key)
    d = mine - base
    ok = np.isfinite(d)
    slope = np.cov(d[ok], base[ok])[0, 1] / np.var(base[ok], ddof=1)
    extra = d - slope * base
    raw, raw_t = tstat(100 * HOLD * d)
    net, _ = tstat(100 * HOLD * extra - cost)
    _, t = tstat(100 * HOLD * extra - cost)
    where = np.where(ok)[0]
    half = where[: len(where) // 2], where[len(where) // 2:]
    year = np.array([x[:4] for x in days])
    return {"vs_list": raw - cost, "vs_list_t": tstat(100 * HOLD * d - cost)[1], "extra": net, "t": t, "cost": cost, "gross_vs_list": raw,
            "exposure": 1 + float(slope), "first_half": float(100 * HOLD * extra[half[0]].mean() - cost), "second_half": float(100 * HOLD * extra[half[1]].mean() - cost),
            "by_year": {y: round(float(100 * HOLD * np.nanmean(extra[(year == y) & ok]) - cost), 2) for y in sorted(set(year[ok]))},
            "worst_20": float(100 * np.nanmin(np.convolve(np.nan_to_num(np.log1p(mine)), np.ones(HOLD), "valid"))),
            "growth_per_year": float(100 * (np.exp(252 * np.nanmean(np.log1p(mine)) - cost / 100 * 252 / HOLD) - 1))}


def worthless(w, P, draws, seed=155):
    """Scores with no information that stay with a company and lean on its industry, run through the same machine."""
    rng = np.random.default_rng(seed)
    base, _ = track(w["R"], P, "list")
    out = []
    for _ in range(draws):
        tilt = rng.normal(size=w["R"].shape[1]) + 0.7 * rng.normal(size=w["code"].max() + 1)[w["code"]]
        drift = rng.normal(size=w["R"].shape[1])
        Q = []
        for k, row in enumerate(P):
            a = 2 * np.pi * k / rng.uniform(40, 120) if k == 0 else a + 0.08     # the score wanders over the months
            s = np.cos(a) * tilt[row["list"]] + np.sin(a) * drift[row["list"]]
            Q.append({"i": row["i"], "x": row["list"][np.argsort(-s)[: max(1, int(round(TOP * len(row["list"]))))]]})
        out.append(judge(w["R"], Q, "x", base, w["days"])["t"])
    return np.array(out)


# ---------------------------------------------------------------- self-test
def fake(seed, edge=0.0, names=400, T=1500):
    """Market, industries and own moves with fat tails. With `edge`, a stock drifts a little after its own strong year."""
    r = np.random.default_rng(seed)
    code, beta = r.integers(0, 12, names), r.uniform(0.6, 1.6, names)
    vol = r.uniform(0.012, 0.035, names)
    m, g = r.standard_t(5, T) * 0.008, r.normal(0, 0.006, (T, 12))
    e = r.standard_t(5, (T, names)) * vol * 0.75
    if edge:
        sums = np.cumsum(e, axis=0)
        for t in range(YEAR, T):
            z = (sums[t - MONTH] - sums[t - YEAR]) / (vol * np.sqrt(YEAR - MONTH))
            e[t] += edge / HOLD * np.clip(z, -2, 2)
    R = 0.0003 + beta * m[:, None] + g[:, code] + e
    return {"R": R, "L": np.ones(R.shape, bool), "code": code, "days": np.array([f"{2000 + t // 252}-{1 + (t % 252) // 21:02d}-{1 + t % 21:02d}" for t in range(T)])}


def selftest():
    hits = 0
    for seed in range(5):
        w = fake(seed)
        P = picks(w, "0", "9")
        base, _ = track(w["R"], P, "list")
        t = {a: judge(w["R"], P, a, base, w["days"])["t"] for a in ARMS}
        hits += sum(v > 2.7 for v in t.values())
        print(f"no edge, seed {seed}: t from {min(t.values()):+.1f} to {max(t.values()):+.1f}")
    assert hits == 0
    w = fake(11, edge=0.006)
    P = picks(w, "0", "9")
    base, _ = track(w["R"], P, "list")
    got = judge(w["R"], P, "own strength", base, w["days"])
    print(f"planted drift after a strong year: own strength {got['extra']:+.2f} points per 20 sessions (t {got['t']:+.1f})")
    assert got["t"] > 3
    # no look-ahead: change everything after the deciding session, every pick made by then stays
    cut = P[40]["i"]
    z = dict(w, R=w["R"].copy())
    z["R"][cut + 1:] = np.random.default_rng(1).normal(0, 0.05, z["R"][cut + 1:].shape)
    Q = picks(z, "0", "9")
    assert all((Q[k][a] == P[k][a]).all() for k in range(41) for a in ARMS)
    print("no pick changes when every later return is changed; purchases start two sessions after the last return used:", P[0]["i"] + 2)


def digest(P):
    h = hashlib.sha256()
    for row in P:
        for a in ARMS:
            h.update(np.sort(row[a]).astype("int32").tobytes())
            h.update(np.sort(row[a + " 20"]).astype("int32").tobytes())
    return h.hexdigest()


def load(path):
    z = np.load(path, allow_pickle=False)
    R = z["R"].astype(float)
    return {"R": R, "L": z["L"], "code": z["code"].astype(int), "days": z["days"].astype(str), "names": z["names"].astype(str)}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=["selftest", "picks", "run"])
    a.add_argument("--world")
    a.add_argument("--out")
    a.add_argument("--start", default="0")
    a.add_argument("--stop", default="9")
    a.add_argument("--draws", type=int, default=300)
    x = a.parse_args()
    if x.mode == "selftest":
        return selftest()
    w = load(x.world)
    P = picks(w, x.start, x.stop)
    print(len(P), "purchase dates", w["days"][P[0]["i"]], "to", w["days"][P[-1]["i"]], "; list", int(np.median([len(r["list"]) for r in P])), "names; picks", digest(P))
    if x.mode == "picks":
        return None
    base, _ = track(w["R"], P, "list")
    out = {"picks": digest(P), "dates": len(P), "list_per_20": float(100 * HOLD * np.nanmean(base)),
           "list_growth_per_year": float(100 * (np.exp(252 * np.nanmean(np.log1p(base))) - 1))}
    luck = worthless(w, P, x.draws)
    out["worthless_t"] = {q: float(np.quantile(luck, float(q))) for q in ("0.5", "0.95", "0.99")}
    print("list", round(out["list_per_20"], 2), "per 20 sessions;", round(out["list_growth_per_year"], 1), "% a year; worthless scores: t", {k: round(v, 2) for k, v in out["worthless_t"].items()})
    for arm in ARMS:
        out[arm] = judge(w["R"], P, arm, base, w["days"])
        out[arm + " 20"] = judge(w["R"], P, arm + " 20", base, w["days"])
        g, f = out[arm], out[arm + " 20"]
        print(f"{arm:26s} extra {g['extra']:+.2f} (t {g['t']:+.1f}) vs list {g['vs_list']:+.2f} (t {g['vs_list_t']:+.1f}) cost {g['cost']:.2f} exposure {g['exposure']:.2f} halves {g['first_half']:+.2f} {g['second_half']:+.2f}"
              f" | top 20: extra {f['extra']:+.2f} (t {f['t']:+.1f}), {f['growth_per_year']:+.0f}% a year")
    if x.out:
        json.dump(out, open(x.out, "w"), indent=1)
    return None


if __name__ == "__main__":
    main()
