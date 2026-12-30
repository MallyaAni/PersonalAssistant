#!/usr/bin/env python3
"""Test #153: sizing by risk on later dates (A), and counting linked stocks as one holding (B).

  python3 shared_risk.py plan  --archive DIR --sic cik_ticker.csv --out DIR                 B, 2009 to 2017, no return read
  python3 shared_risk.py run   --archive DIR --sic cik_ticker.csv --out DIR                 B, 2009 to 2017
  python3 shared_risk.py names --archive DIR --sic cik_ticker.csv --out DIR                 tickers to pull for later dates
  python3 shared_risk.py later --archive DIR --sic cik_ticker.csv --prices DIR --out DIR    A and B, April 2017 on

Uses ../test-146/equal_risk.py and ../test-145/build_archive.py. Rules and bars: ../test-153-registration.md
"""
import argparse
import gzip
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-146"))
import equal_risk as e  # noqa: E402

SEED, LINK, BASKETS, LATER = 153, 0.30, 500, "2017-04-03"
B_RATIO, B_DRAG = 0.95, -0.10
B_SETS = {"tight group": dict(tight=(5,), rest=3), "two tight groups": dict(tight=(4, 4), rest=0),
          "uneven start": dict(tight=(5,), rest=3, uneven=True), "random": dict(tight=(), rest=8)}


# ---------------------------------------------------------------- the rule
def groups(linked):
    """Group number of each stock, for many baskets at once. Joins the closest two groups first and stops when
    the average link between the closest pair is below LINK. linked: baskets x stocks x stocks."""
    B, n = linked.shape[:2]
    total, size, label = linked.copy(), np.ones((B, n)), np.tile(np.arange(n), (B, 1))
    upper, row = np.triu(np.ones((n, n), bool), 1), np.arange(B)
    for _ in range(n - 1):
        both = size[:, :, None] * size[:, None, :]
        mean = np.where(upper & (both > 0), total / np.where(both > 0, both, 1), -np.inf)
        flat = mean.reshape(B, -1).argmax(1)
        a, c = flat // n, flat % n
        go = mean[row, a, c] >= LINK
        if not go.any():
            break
        r, x, y = row[go], a[go], c[go]
        total[r, x, :] += total[r, y, :]
        total[r, :, x] += total[r, :, y]
        size[r, x] += size[r, y]
        size[r, y] = 0
        total[r, y, :] = 0
        total[r, :, y] = 0
        label[r] = np.where(label[r] == y[:, None], x[:, None], label[r])
    return label


def one_bet_sizes(swing, linked, corr):
    """Each group gets the same risk; inside a group, sizes go by the inverse of each stock's swing."""
    label = groups(linked)
    same = label[:, :, None] == label[:, None, :]
    row = np.where(same, corr, 0.0).sum(2)                             # size x swing is equal inside a group, so
    risk = np.sqrt(np.clip(np.einsum("bij,bj->bi", same, row), 1e-9, None))      # its risk is the root of the summed links
    w = 1 / swing / risk
    return w / w.sum(1, keepdims=True)


# ---------------------------------------------------------------- what is known the evening before
def prepare(P, firms, banned, first=None):
    L = np.log1p(P["R"]).clip(-0.7, 0.7).where(P["C"].notna())
    index, total = P["C"].index, L.fillna(0.0).cumsum()
    g = e.grid(index) if first is None else list(range(index.searchsorted(pd.Timestamp(first)), len(index) - e.STEP, e.STEP))
    info = [e.known(i, P, L, firms, banned) for i in g]
    market = L.where(P["C"] >= e.b.MIN_PRICE).median(axis=1).fillna(0.0).to_numpy()
    return {"g": g, "index": index, "info": info, "cum": [total.iloc[i - 1] for i in g], "logs": L.fillna(0.0).to_numpy(),
            "market": market, "col": {t: j for j, t in enumerate(P["C"].columns)}}


def links(w, k):
    """Correlation of the list's stocks over 120 sessions, plain and after the market's part is taken out."""
    i, names = w["g"][k], w["info"][k][1]
    x = w["logs"][i - 120:i][:, [w["col"][t] for t in names]]
    m = w["market"][i - 120:i]
    x, m = x - x.mean(0), m - m.mean()
    rest = x - np.outer(m, x.T @ m / (m @ m))
    unit = lambda z: z / np.sqrt((z ** 2).sum(0))
    return [pd.DataFrame(unit(z).T @ unit(z), names, names) for z in (x, rest)]


def draw(k, w, rng, tight, rest, uneven=False, cache={}):
    """Baskets with groups of stocks that were linked when bought, plus others; bought up to a year ago, left alone."""
    now, names, held = w["info"][k][0].index, [], []
    for a, count in zip(*np.unique(rng.integers(0, min(e.MAX_AGE, k) + 1, BASKETS), return_counts=True)):
        s = k - a
        if (id(w), s) not in cache:
            cache[(id(w), s)] = links(w, s)[1]
        table = cache[(id(w), s)]
        ok = table.index.isin(now)
        t, c = table.index.to_numpy()[ok], table.to_numpy()[np.ix_(ok, ok)]
        grew = np.exp(w["cum"][k].reindex(t).to_numpy() - w["cum"][s].reindex(t).to_numpy())
        for _ in range(count):
            pick = []
            for n in tight:
                seed = int(rng.integers(len(t)))
                while seed in pick:
                    seed = int(rng.integers(len(t)))
                near = np.argpartition(-c[seed], n + len(pick))[:n + len(pick) + 1]
                near = [j for j in near[np.argsort(-c[seed][near])] if j != seed and j not in pick][:n - 1]
                pick += [seed, *near]
            while len(pick) < sum(tight) + rest:
                j = int(rng.integers(len(t)))
                if j not in pick:
                    pick.append(j)
            names.append(t[pick])
            held.append(grew[pick] * (rng.exponential(size=len(pick)) if uneven else 1.0))
    held = np.array(held)
    return np.array(names), held / held.sum(1, keepdims=True)


def basket_links(w, k, names):
    i = w["g"][k]
    x = w["logs"][i - 120:i][:, np.vectorize(w["col"].get)(names)]
    m = w["market"][i - 120:i]
    x, m = x - x.mean(0), m - m.mean()
    rest = x - m[:, None, None] * np.einsum("tbi,t->bi", x, m) / (m @ m)
    out = []
    for z in (x, rest):
        z = z / np.sqrt((z ** 2).sum(0))
        out.append(np.einsum("tbi,tbj->bij", z, z, optimize=True))
    return out


def plans_b(w):
    out = {}
    for s, (label, how) in enumerate(B_SETS.items()):
        rng, rows = np.random.default_rng([SEED, s]), []
        for k, i in enumerate(w["g"]):
            names, held = draw(k, w, rng, **how)
            swing = w["info"][k][0].reindex(names.ravel()).to_numpy().reshape(names.shape)
            corr, linked = basket_links(w, k, names)
            inv = 1 / swing
            one = one_bet_sizes(swing, linked, corr)
            rows.append((w["index"][i].date().isoformat(), names, held, inv / inv.sum(1, keepdims=True), one))
        out[label] = rows
    return out


def plans_a(w):
    """The rule and the sets of Test #146, unchanged."""
    out = {}
    for s, (label, how) in enumerate(e.SETS.items()):
        rng, rows = np.random.default_rng([SEED, 100 + s]), []
        for k, i in enumerate(w["g"]):
            names, held = e.draw(k, w["info"], w["cum"], rng, **how)
            inv = 1 / w["info"][k][0].reindex(names.ravel()).to_numpy().reshape(names.shape)
            rows.append((w["index"][i].date().isoformat(), names, held, inv / inv.sum(1, keepdims=True)))
        out[label] = rows
    return out


def fingerprint(plan):
    h = hashlib.sha256()
    for label, rows in plan.items():
        for day, names, *w in rows:
            h.update(f"{label}{day}{','.join(names.ravel())}".encode() + np.round(np.concatenate([x.ravel() for x in w]), 6).tobytes())
    return h.hexdigest()


# ---------------------------------------------------------------- scoring
def score_b(plan, ret):
    """One-bet sizes against equal-risk sizes of Test #146, both traded from the same held basket."""
    res = {}
    for j, (label, rows) in enumerate(plan.items()):
        hold, risk = e.outcomes([r[:4] for r in rows], ret)
        one = e.outcomes([(*r[:3], r[4]) for r in rows], ret)[1]
        res[label] = e.compare(risk, one, 200 + j)
        res[label + " | against holding"] = e.compare(hold, one, 220 + j)
        if label == "tight group":
            c = len(risk) // 2
            res["first half"], res["second half"] = e.compare(risk[:c], one[:c], 240), e.compare(risk[c:], one[c:], 241)
            res["share of money in linked stocks"] = {k: float(np.mean([r[n][:, :5].sum(1).mean() for r in rows]))
                                                      for k, n in (("held", 2), ("equal risk", 3), ("one bet", 4))}
    m = res["tight group"]
    legs = {"bad_windows_5pct_smaller": m["bad_ratio"] <= B_RATIO and m["bad_ratio_95"][1] < 1, "costs_at_most_0.10": m["drag"] >= B_DRAG,
            "beats_selling_a_slice": m["extra_95"][0] > 0, "both_halves": min(res["first half"]["extra"], res["second half"]["extra"]) > 0,
            "holds_elsewhere": all(res[k]["extra"] > 0 for k in ("two tight groups", "uneven start")) and res["random"]["bad_ratio"] < 1.02}
    res["legs"] = {k: bool(v) for k, v in legs.items()}
    dead = m["bad_ratio"] >= 1 or m["extra"] <= 0
    res["verdict"] = "PASS" if all(legs.values()) else "CLOSED" if dead else "FAIL"
    return res


def score_a(plan, ret):
    res, _ = e.score(plan, ret)
    return res


def show(res):
    print(f"verdict: {res['verdict']}   {res['legs']}")
    print(f"{'':36s}{'before':>8s}{'after':>8s}{'bad before':>12s}{'bad after':>11s}{'ratio (95%)':>21s}{'extra (95%)':>25s}")
    for k, r in res.items():
        if isinstance(r, dict) and "extra" in r:
            print(f"{k:36s}{r['hold']:+8.2f}{r['resized']:+8.2f}{r['bad_hold']:+12.2f}{r['bad_resized']:+11.2f}   {r['bad_ratio']:.3f} "
                  f"({r['bad_ratio_95'][0]:.2f} to {r['bad_ratio_95'][1]:.2f})   {r['extra']:+.3f} ({r['extra_95'][0]:+.2f} to {r['extra_95'][1]:+.2f})")


def returns(plan, P):
    days = [r[0] for r in next(iter(plan.values()))]
    rows = pd.concat([pd.DataFrame({"date": d, "ticker": np.unique(np.concatenate([v[k][1].ravel() for v in plan.values()]))})
                      for k, d in enumerate(days)], ignore_index=True)
    return {d: g.set_index("ticker").ret20 for d, g in e.b.add_returns(rows, P).groupby("date")}


# ---------------------------------------------------------------- later prices
def pull_list(P, firms, banned):
    """Every ungraded company on the liquid list in the archive's last year."""
    w = prepare(P, firms, banned)
    return sorted(set().union(*[set(x[1]) for x in w["info"][-13:]]))


def read_one(path):
    """One saved Yahoo chart answer: raw close, raw volume, total return and split ratio by session."""
    r = json.load(gzip.open(path, "rt"))["chart"]["result"][0]
    day = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").normalize().tz_localize(None)
    q = r["indicators"]["quote"][0]
    d = pd.DataFrame({"close": q["close"], "volume": q["volume"], "adj": r["indicators"]["adjclose"][0]["adjclose"]}, day, dtype=float)
    d = d[~d.index.duplicated(keep="last") & (d.close > 0) & (d.adj > 0)]
    split = pd.Series(1.0, d.index)
    for s in (r.get("events", {}).get("splits") or {}).values():
        at = pd.to_datetime(s["date"], unit="s", utc=True).tz_convert("America/New_York").normalize().tz_localize(None)
        k = d.index.searchsorted(at)
        if k < len(d) and s["denominator"]:
            split.iloc[k] *= s["numerator"] / s["denominator"]
    later = split[::-1].cumprod()[::-1].shift(-1).fillna(1.0)          # Yahoo's close and volume are adjusted for later splits
    return pd.DataFrame({"C": d.close * later, "V": d.volume / later, "R": d.adj.pct_change(), "J": split})


def read_later(folder, archive):
    """Price tables from the saved files. A name stays only if its early 2017 returns match the archive."""
    keep, dropped = {}, {}
    for f in sorted(os.listdir(folder)):
        t = f.replace(".json.gz", "")
        try:
            x = read_one(f"{folder}/{f}")
        except (KeyError, TypeError, IndexError, ValueError, OSError) as err:
            dropped[t] = f"unreadable: {type(err).__name__}"
            continue
        both = pd.concat([x.R, archive["R"][t]], axis=1).loc["2017-01-04":"2017-03-31"].dropna()
        if len(both) < 40 or (both.iloc[:, 0] - both.iloc[:, 1]).abs().median() > 0.001 or both.corr().iloc[0, 1] < 0.95:
            dropped[t] = "does not match the archive in early 2017"
            continue
        keep[t] = x
    P = {k: pd.DataFrame({t: x[k] for t, x in keep.items()}) for k in ("C", "V", "R", "J")}
    full = P["C"].notna().sum(axis=1) >= 0.5 * P["C"].notna().sum(axis=1).median()
    P = {k: v[full] for k, v in P.items()}
    P["J"] = P["J"].fillna(1.0)
    return P, dropped


def main():
    a = argparse.ArgumentParser()
    a.add_argument("step", choices=["plan", "run", "names", "later"])
    for k in ("--archive", "--sic", "--out", "--prices"):
        a.add_argument(k, required=k != "--prices")
    a = a.parse_args()
    P, firms, banned = e.tables(a.archive, a.sic)
    os.makedirs(a.out, exist_ok=True)
    if a.step == "names":
        names = pull_list(P, firms, banned)
        open(f"{a.out}/names.txt", "w").write("\n".join(names) + "\n")
        print(len(names), "names")
        return
    if a.step == "later":
        Q, dropped = read_later(a.prices, P)
        w = prepare(Q, firms.reindex(Q["C"].columns), banned, LATER)
        big = Q["R"].stack()
        big = big[(big.abs() > 0.4)].sort_values()
        print(f"{Q['C'].shape[1]} names kept, {len(dropped)} dropped, {len(w['g'])} dates to {w['index'][w['g'][-1]].date()}, "
              f"stocks a date {len(w['info'][0][1])} to {len(w['info'][-1][1])}; one-day moves beyond 40%: {len(big)}")
        pa, pb = plans_a(w), plans_b(w)
        print("decisions sha256", fingerprint(pa), fingerprint(pb))
        res = {"A": score_a(pa, returns(pa, Q)), "B": score_b(pb, returns(pb, Q)), "names": Q["C"].shape[1], "dropped": dropped}
        for k in ("A", "B"):
            print(f"\nIdea {k}")
            show(res[k])
        json.dump(res, open(f"{a.out}/results-later.json", "w"), indent=1)
        big.rename("move").rename_axis(["date", "ticker"]).to_csv(f"{a.out}/big-moves.csv")
        on = np.array([Q["C"].columns.isin(x[1]) for x in w["info"]])
        np.savez_compressed(f"{a.out}/later-prices.npz", names=Q["C"].columns.to_numpy(str), dates=Q["C"].index.strftime("%Y-%m-%d").to_numpy(str),
                            points=np.clip(np.round(1e4 * Q["R"].fillna(-9).to_numpy()), -32768, 32767).astype(np.int16), entry=np.array(w["g"]), listed=on)
        return
    w = prepare(P, firms, banned)
    plan = plans_b(w)
    print(f"{len(w['g'])} dates, decisions sha256 {fingerprint(plan)}")
    if a.step == "run":
        res = score_b(plan, returns(plan, P))
        show(res)
        print(res["share of money in linked stocks"])
        json.dump(res, open(f"{a.out}/results-stage-1.json", "w"), indent=1)


if __name__ == "__main__":
    main()
