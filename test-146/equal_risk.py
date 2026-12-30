#!/usr/bin/env python3
"""Test #146: size holdings by risk instead of by dollars.

  python3 equal_risk.py plan --archive DIR --sic cik_ticker.csv --out DIR    decisions only, no return is read
  python3 equal_risk.py run  --archive DIR --sic cik_ticker.csv --out DIR

Uses ../test-145/build_archive.py to read prices. Rules and bars: ../test-146-registration.md
"""
import argparse
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-145"))
import build_archive as b  # noqa: E402

START, STEP, MAX_AGE, BASKETS, SEED = "2009-07-15", 20, 12, 1000, 146
COST = 0.10               # points for each 100% of the portfolio bought or sold
TAIL = 0.05               # bad windows: the worst 5%
RISK_BAR, DRAG_BAR, DRAWS = 0.92, -0.10, 4000
SETS = {"main": dict(size=8), "5 names": dict(size=5), "12 names": dict(size=12), "uneven start": dict(size=8, uneven=True),
        "companies A": dict(size=8, half=0), "companies B": dict(size=8, half=1), "volatile half": dict(size=8, wild=True)}
MUST_HOLD = ("5 names", "12 names", "uneven start", "companies A", "companies B")


# ---------------------------------------------------------------- what is known the evening before
def tables(archive, sic):
    reports = b.read_reports(archive)
    P = b.correct(b.read_prices(archive, set(reports.symbol)), f"{HERE}/corrections.csv")
    banned = {w for line in open(f"{HERE}/../test-145/graded_names.txt") if not line.startswith("#") for w in line.split()}
    return P, b.company_table(sic, list(P["C"].columns)), banned


def grid(index):
    return list(range(index.searchsorted(pd.Timestamp(START)), len(index) - STEP, STEP))


def known(i, P, L, firms, banned):
    """Swing (60-session daily volatility) and the liquid list at the close of session i-1."""
    C = P["C"]
    price, dollars = C.iloc[i - 1], (C.iloc[i - 20:i] * P["V"].iloc[i - 20:i]).median()
    lr = L.iloc[i - 120:i]
    enough = (lr.notna().sum() >= 100) & (lr.iloc[-60:].notna().sum() >= 50) & C.iloc[i].notna()
    d = pd.DataFrame({"swing": lr.iloc[-60:].std(), "dollars": dollars}).join(firms)[enough]
    d = d[d.swing > 0]
    ok = d[(price[d.index] >= b.MIN_PRICE) & (d.dollars >= b.MIN_DOLLARS) & ~d.index.isin(banned)]
    return d.swing, ok.sort_values("dollars", ascending=False).drop_duplicates("firm").index.sort_values()


def side(ticker):
    return hashlib.md5(ticker.encode()).digest()[0] % 2


def draw(k, info, cum, rng, size, uneven=False, half=None, wild=False):
    """Baskets bought up to a year ago and left alone since: names and today's weights."""
    now = info[k][0].index
    names, weights = [], []
    ages = rng.integers(0, min(MAX_AGE, k) + 1, BASKETS)
    for a in np.unique(ages):
        n, pool = int((ages == a).sum()), info[k - a][1].intersection(now)
        if half is not None:
            pool = pool[[side(t) == half for t in pool]]
        if wild:
            s = info[k - a][0].reindex(pool)
            pool = pool[s > s.median()]
        pick = rng.random((n, len(pool))).argsort(1)[:, :size]
        grew = np.exp(cum[k].reindex(pool).to_numpy() - cum[k - a].reindex(pool).to_numpy())
        names.append(pool.to_numpy()[pick])
        weights.append(grew[pick] * (rng.exponential(size=pick.shape) if uneven else 1.0))
    w = np.concatenate(weights)
    return np.concatenate(names), w / w.sum(1, keepdims=True)


def plans(P, firms, banned):
    L = np.log1p(P["R"]).clip(-0.7, 0.7).where(P["C"].notna())
    index, total = P["C"].index, L.fillna(0.0).cumsum()
    g = grid(index)
    info = [known(i, P, L, firms, banned) for i in g]
    cum = [total.iloc[i - 1] for i in g]
    out = {}
    for j, (label, how) in enumerate(SETS.items()):
        rng = np.random.default_rng([SEED, j])
        rows = []
        for k, i in enumerate(g):
            names, held = draw(k, info, cum, rng, **how)
            sized = 1 / info[k][0].reindex(names.ravel()).to_numpy().reshape(names.shape)
            rows.append((index[i].date().isoformat(), names, held, sized / sized.sum(1, keepdims=True)))
        out[label] = rows
    return out


def fingerprint(plan):
    h = hashlib.sha256()
    for label, rows in plan.items():
        for day, names, held, sized in rows:
            h.update(f"{label}{day}{','.join(names.ravel())}".encode())
            h.update(np.round(np.r_[held.ravel(), sized.ravel()], 9).tobytes())
    return h.hexdigest()


# ---------------------------------------------------------------- scoring
def outcomes(rows, ret):
    """Points per basket: held as it is, and resized with its trading cost taken off."""
    hold, risk = [], []
    for day, names, held, sized in rows:
        r = 100 * ret[day].reindex(names.ravel()).to_numpy().reshape(names.shape)
        hold.append((held * r).sum(1))
        risk.append((sized * r).sum(1) - COST * np.abs(sized - held).sum(1))
    return np.array(hold), np.array(risk)


def compare(hold, risk, seed=0, draws=DRAWS):
    """Return, bad windows, and the return left after matching the bad windows by selling a slice of everything."""
    T, n = hold.shape
    rng = np.random.default_rng([SEED, 99, seed])
    times = np.vstack([np.ones(T), rng.multinomial(T, np.full(T, 1 / T), size=draws)])        # row 0 is the sample itself
    means = [times @ x.mean(1) / T for x in (hold, risk)]
    bad = []
    for x in (hold, risk):
        flat, day = x.ravel(), np.repeat(np.arange(T), n)
        o = np.argsort(flat, kind="stable")[:min(T * n, int(np.ceil(4 * TAIL * T * n)))]
        got = []
        for part in np.array_split(times, max(1, len(times) // 100)):
            c = part[:, day[o]].cumsum(1)
            want = TAIL * T * n
            use = np.clip(want - (c - part[:, day[o]]), 0, part[:, day[o]])
            got.append((use * flat[o]).sum(1) / use.sum(1))
        bad.append(np.concatenate(got))
    ratio = bad[1] / bad[0]
    extra = means[1] - means[0] * ratio
    drag = means[1] - means[0]
    ci = lambda v: [float(np.quantile(v[1:], q)) for q in (0.025, 0.975)]
    return {"dates": T, "hold": float(means[0][0]), "resized": float(means[1][0]), "drag": float(drag[0]), "drag_95": ci(drag),
            "bad_hold": float(bad[0][0]), "bad_resized": float(bad[1][0]), "bad_ratio": float(ratio[0]), "bad_ratio_95": ci(ratio),
            "extra": float(extra[0]), "extra_95": ci(extra), "extra_t": float(extra[0] / max(extra[1:].std(ddof=1), 1e-12)),
            "best_hold": float(np.sort(hold.ravel())[-int(TAIL * T * n):].mean()),
            "best_resized": float(np.sort(risk.ravel())[-int(TAIL * T * n):].mean())}


def verdict(res):
    m = res["main"]
    legs = {"bad_windows_8pct_smaller": m["bad_ratio"] <= RISK_BAR and m["bad_ratio_95"][1] < 1,
            "costs_at_most_0.10": m["drag"] >= DRAG_BAR,
            "beats_selling_a_slice": m["extra_95"][0] > 0,
            "both_halves_of_dates": res["first half"]["extra"] > 0 and res["second half"]["extra"] > 0,
            "holds_elsewhere": all(res[k]["extra"] > 0 and res[k]["bad_ratio"] < 1 for k in MUST_HOLD)}
    first = legs["bad_windows_8pct_smaller"] and legs["costs_at_most_0.10"]
    return ("PASS" if all(legs.values()) else "RISK ONLY" if first else "FAIL"), {k: bool(v) for k, v in legs.items()}


def score(plan, ret):
    res, per_date = {}, {}
    for j, (label, rows) in enumerate(plan.items()):
        hold, risk = outcomes(rows, ret)
        res[label] = compare(hold, risk, j)
        per_date[label] = pd.DataFrame({"hold": hold.mean(1), "resized": risk.mean(1)}, [r[0] for r in rows])
        if label == "main":
            cut = len(hold) // 2
            res["first half"], res["second half"] = compare(hold[:cut], risk[:cut], 50), compare(hold[cut:], risk[cut:], 51)
            up = hold.mean(1) > 0
            res["list_up_drag"], res["list_down_drag"] = (float((risk - hold).mean(1)[s].mean()) for s in (up, ~up))
    res["verdict"], res["legs"] = verdict(res)
    return res, pd.concat(per_date, names=["set", "date"])


def returns(plan, P):
    days = [r[0] for r in plan["main"]]
    rows = pd.concat([pd.DataFrame({"date": day, "ticker": np.unique(np.concatenate([v[k][1].ravel() for v in plan.values()]))})
                      for k, day in enumerate(days)], ignore_index=True)
    rows = b.add_returns(rows, P)
    return {d: g.set_index("ticker").ret20 for d, g in rows.groupby("date")}


def show(res):
    print(f"verdict: {res['verdict']}   {res['legs']}")
    print(f"{'':15s}{'hold':>7s}{'resized':>9s}{'bad hold':>10s}{'bad resized':>13s}{'ratio (95%)':>21s}{'extra (95%)':>25s}")
    for k, r in res.items():
        if isinstance(r, dict) and "extra" in r:
            print(f"{k:15s}{r['hold']:+7.2f}{r['resized']:+9.2f}{r['bad_hold']:+10.2f}{r['bad_resized']:+13.2f}"
                  f"   {r['bad_ratio']:.3f} ({r['bad_ratio_95'][0]:.2f} to {r['bad_ratio_95'][1]:.2f})"
                  f"   {r['extra']:+.3f} ({r['extra_95'][0]:+.2f} to {r['extra_95'][1]:+.2f})  t {r['extra_t']:+.2f}")
    m = res["main"]
    print(f"best 5% of windows: hold {m['best_hold']:+.2f}, resized {m['best_resized']:+.2f}   "
          f"difference when the list rose {res['list_up_drag']:+.2f}, when it fell {res['list_down_drag']:+.2f}")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("step", choices=["plan", "run"])
    for k in ("--archive", "--sic", "--out"):
        a.add_argument(k, required=True)
    a = a.parse_args()
    P, firms, banned = tables(a.archive, a.sic)
    plan = plans(P, firms, banned)
    print(f"{len(plan['main'])} dates, {plan['main'][0][0]} to {plan['main'][-1][0]}, decisions sha256 {fingerprint(plan)}")
    if a.step == "run":
        res, per_date = score(plan, returns(plan, P))
        show(res)
        os.makedirs(a.out, exist_ok=True)
        json.dump(res, open(f"{a.out}/results.json", "w"), indent=1)
        per_date.to_csv(f"{a.out}/dates.csv", float_format="%.5f")


if __name__ == "__main__":
    main()
