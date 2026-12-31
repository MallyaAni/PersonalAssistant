#!/usr/bin/env python3
"""Test #171, piece 1: per-share growth and dilution. Level, trend and acceleration, each alone, on the fair list of Test #170.

  python3 per_share.py selftest
  python3 per_share.py look  --bars bars-fair.npz --rows rows-fair --archive pystock-data --sic cik_ticker.csv        old years only
  python3 per_share.py run   --bars bars-fair.npz --rows rows-fair --archive pystock-data --sic cik_ticker.csv --out DIR            unseen years, once, rough version from stored places
  python3 per_share.py exact --bars bars-fair.npz --rows rows-fair --filings filings.csv.gz --closes closes.npz --ciks ciks-used.csv --out DIR          Buddy: the exact version from the raw filings #160 left behind

Measures, signs and bars: analysis-rules.md and ../test-171-registration.md
"""
import argparse
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-170"))
import fair as f  # noqa: E402

s, fg, gm = f.s, f.s.fg, f.s.gm
HORIZONS, YEAR, HALF, CAP = (20, 60), 50, 25, 40.0                           # sessions; weeks; weeks; quarters of cash that count as "enough"
SUBJECTS = ("revenue", "cash flow", "shares", "runway")
LEVEL = ("revenue level", "cash flow level", "shares level", "runway level", "issues seldom", "light spending")
DROPPED = ("little debt",)                                                   # pointed the wrong way on old years (t -2.9 and -3.7), so rule 2 of analysis-rules.md takes it out of the score
TREND = ("revenue trend", "cash flow trend", "shares trend", "runway trend", "streak")
SPEED = ("revenue acceleration", "cash flow acceleration", "shares acceleration", "runway acceleration")
SCORES = {"level": LEVEL, "trend": TREND, "acceleration": SPEED}             # plain averages of places. Every measure is already pointed the way that should be good
place, zero = s.place, s.zero


# ---------------------------------------------------------------- exact measures, one line for each filing
def runway(cash, flow):
    """Quarters of cash left. Enough, if the business itself brings cash in."""
    with np.errstate(all="ignore"):
        return np.where(np.isfinite(cash) & np.isfinite(flow), np.where(flow < 0, np.minimum(4 * cash / np.maximum(-flow, 1e-9), CAP), CAP), np.nan)


def by_filing(F):
    """F: filings with trailing-year sums, share counts and ratios (figures.py). Everything uses the filing itself and earlier ones only."""
    out = []
    for sym, g in F.sort_values(["symbol", "end", "known"], kind="stable").groupby("symbol", sort=False):
        end, n = g.end.to_numpy(), len(g)
        ago = lambda days, slack: np.array([next((p for p in range(i - 1, -1, -1) if abs((end[i] - end[p]) / fg.DAY - days) <= slack), -1) for i in range(n)])       # noqa: E731
        year, half, quarter = ago(365, 25), ago(182, 25), ago(91, 20)
        at = lambda x, k: np.where(k >= 0, x[k], np.nan)                      # noqa: E731
        shares = np.log(np.where(g.shares > 0, g.shares, np.nan))
        dilution = shares - at(shares, year)
        dilution = np.where(np.abs(dilution) <= np.log(4), dilution, np.nan)
        x = {"revenue": g.g_quarter.to_numpy(float) - dilution, "shares": -dilution, "runway": runway(g.money.to_numpy(float), g.cash_on_assets.to_numpy(float)),
             "free a share": g.free.to_numpy(float) / np.exp(shares)}
        d = {"symbol": sym, "end": end, "known": g.known.to_numpy(), "shares": np.exp(shares), "little debt": g.own.to_numpy(float), "light spending": -g.spending.to_numpy(float) / g.turn.to_numpy(float)}
        for k, v in x.items():
            d[f"{k} level"], d[f"{k} trend"] = v, v - at(v, year)
            d[f"{k} acceleration"] = (v - at(v, half)) - (at(v, half) - at(v, year))
        step, more, streak = shares - at(shares, quarter), np.full(n, np.nan), np.full(n, np.nan)
        change = x["revenue"] - at(x["revenue"], quarter)
        for i in range(n):
            w = step[max(0, i - 7):i + 1]
            if np.isfinite(w).sum() >= 4:
                more[i] = np.nanmean(w[np.isfinite(w)] > 0.01)
            if np.isfinite(change[i]):
                up, k = np.sign(change[i]), i
                while k >= 0 and np.isfinite(change[k]) and np.sign(change[k]) == up:
                    k -= 1
                streak[i] = up * min(i - k, 6)
        d["issues seldom"], d["streak"] = -more, streak
        out.append(pd.DataFrame(d))
    return pd.concat(out, ignore_index=True)


def weekly(E, M, closes, symbol):
    """The newest public filing of every company on every date, and what depends on the price of the day."""
    days = E["w"]["days"]
    for d in E["dates"]:
        n = d["list"]
        k = fg.latest(M, pd.Timestamp(str(days[d["i"]])), symbol[n])
        price = closes[d["i"]][n]
        for name in (*LEVEL, *DROPPED, *TREND, *SPEED):
            d[name] = (k["free a share" + name[9:]] / price if name.startswith("cash flow") else k[name]).to_numpy(float)
        judge_places(d)


def judge_places(d):
    for name in (*LEVEL, *DROPPED, *TREND, *SPEED):
        d[name] = place(np.where(np.isfinite(d[name]), d[name], np.nan))
    for score, parts in SCORES.items():
        z = np.column_stack([d[k] for k in parts])
        d[score] = place(np.where(np.isfinite(z).sum(1) >= (len(parts) + 1) // 2, np.nanmean(np.where(np.isfinite(z), z, np.nan), 1), np.nan))
    d["all three"] = place(sum(zero(d[k]) for k in SCORES))


def old_filings(archive, sic, cache):
    """The archive's filings with trailing sums and share counts, as Test #160 built them, and split-free closes."""
    if not os.path.exists(cache):
        import build_archive as b
        import old_rows as o
        reports = b.read_reports(archive)
        P, L, m, snaps, firms, banned = b.prepare(b.read_prices(archive, set(reports.symbol)), reports, sic)
        level = (P["C"] * P["K"]).ffill(limit=5)
        level.index = level.index.strftime("%Y-%m-%d")
        pickle.dump((o.table(reports, P["K"], snaps), level), open(cache, "wb"), protocol=5)
    return pickle.load(open(cache, "rb"))


# ---------------------------------------------------------------- the rough version, from the stored places of 22 figures
USED = ("g_quarter", "shares_up", "free_y", "money", "cash_on_assets", "spending", "turn", "own")


def typical(E, F, closes, symbol):
    """What a place usually means: the old years' average value at each place, for the eight figures the rough version needs."""
    grid, out = np.linspace(-0.5, 0.5, 201), {k: [] for k in USED}
    for d in E["dates"][::4]:
        k = fg.latest(F, pd.Timestamp(str(E["w"]["days"][d["i"]])), symbol[d["list"]])
        cap = closes[d["i"]][d["list"]] * k.shares.to_numpy(float)
        for c in USED:
            v = (k.free / cap if c == "free_y" else k[c]).to_numpy(float)
            v = v[np.isfinite(v)]
            out[c].append(np.quantile(v, grid + 0.5))
    return {c: np.median(v, axis=0).tolist() for c, v in out.items()}


def rough(E, T, before=None):
    """The same measures from places alone. T: typical values. before: the old era, so that trends exist from the first later week on."""
    grid, names = np.linspace(-0.5, 0.5, 201), E["w"]["names"].astype(str)
    all_days = np.concatenate([before["w"]["days"][:E["shift"]], E["w"]["days"]]).astype(str) if before is not None else E["w"]["days"].astype(str)
    rows = [(d["day"], before["w"]["names"].astype(str)[d["list"]], d, False) for d in (before["dates"] if before is not None else [])] + [(d["day"], names[d["list"]], d, True) for d in E["dates"]]
    stamp, frame, price = np.array([r[0] for r in rows], "datetime64[D]").astype(int), [], []
    for day, n, d, _ in rows:
        x = pd.DataFrame({c: np.interp(d["X"][:, fg.INPUTS.index(c)], grid, T[c], left=np.nan, right=np.nan) for c in USED}, index=n)
        x["revenue"], x["shares"], x["runway"] = x.g_quarter - x.shares_up, -x.shares_up, runway(x.money.to_numpy(), x.cash_on_assets.to_numpy())
        frame.append(x[~x.index.duplicated()])
        k = int(np.searchsorted(all_days, day))
        price.append(pd.Series(np.where(E["first"] <= k, E["path"][k], np.nan), names)[lambda q: ~q.index.duplicated()])      # one price path for both eras; empty before a company's first price

    def back(j, weeks):
        """The date closest to so many weeks ago, if there is one within a month of it."""
        if not j:
            return None
        want = stamp[j] - 7.25 * weeks
        k = int(np.argmin(np.abs(stamp[:j] - want)))
        return k if abs(stamp[k] - want) <= 30 else None
    for j, (day, n, d, wanted) in enumerate(rows):
        if not wanted:
            continue
        nothing, now = np.full(len(n), np.nan), frame[j].reindex(n)
        k1, k2 = back(j, YEAR), back(j, HALF)
        old = lambda k, c: nothing if k is None else frame[k][c].reindex(n).to_numpy(float)                      # noqa: E731
        for c in ("revenue", "shares", "runway"):
            a, y, h = now[c].to_numpy(float), old(k1, c), old(k2, c)
            d[f"{c} level"], d[f"{c} trend"], d[f"{c} acceleration"] = a, a - y, (a - h) - (h - y)
        free = now.free_y.to_numpy(float)                                    # free cash flow of that time against the price of today
        y, h = (nothing if k is None else old(k, "free_y") * np.exp((price[k] - price[j]).reindex(n).to_numpy(float)) for k in (k1, k2))
        d["cash flow level"], d["cash flow trend"], d["cash flow acceleration"] = free, free - y, (free - h) - (h - y)
        d["little debt"], d["light spending"] = now.own.to_numpy(float), -now.spending.to_numpy(float) / now.turn.to_numpy(float)
        q = [back(j, 12.6 * m) for m in range(1, 9)]
        more = np.column_stack([now.shares_up.to_numpy(float), *[old(k, "shares_up") for k in q[:7]]])
        d["issues seldom"] = -np.where(np.isfinite(more).sum(1) >= 4, np.nanmean(np.where(np.isfinite(more), more > 0.02, np.nan), 1), np.nan)
        g = np.column_stack([now.revenue.to_numpy(float), *[old(k, "revenue") for k in q]])
        step = np.sign(g[:, :-1] - g[:, 1:])
        length, alive = np.zeros(len(n)), np.isfinite(step[:, 0])
        for m in range(6):
            alive = alive & (step[:, m] == step[:, 0])
            length += alive
        d["streak"] = np.where(np.isfinite(step[:, 0]), step[:, 0] * length, np.nan)
        judge_places(d)


# ---------------------------------------------------------------- judging
def answers(E):
    path = E["w"]["path"]
    for d in E["dates"]:
        i, n = d["i"], d["list"]
        for h in HORIZONS:
            d[f"after {h}"] = place(s.clean(d, np.expm1(path[i + 1 + h][n] - path[i + 1][n]) / d["raw_swing"])) if i + 1 + h < len(path) else None


def order(E, key, h, scope="all"):
    out = []
    for d in E["dates"]:
        k = s.inside(d, scope)
        x, y = d[key][k], d[f"after {h}"]
        out.append(s.corr(zero(place(x)), zero(place(y[k]))) if y is not None and np.isfinite(x).sum() > 60 else np.nan)
    return np.array(out)


def table(E, keys, scope="all"):
    half = len(E["dates"]) // 2
    for k in keys:
        cells = []
        for h in HORIZONS:
            v = order(E, k, h, scope)
            m, t = s.t_values(v[:, None])
            cells.append(f"{h} sessions {m[0]:+.4f} (t {t[0]:+.1f}) {np.nanmean(v[:half]):+.3f} {np.nanmean(v[half:]):+.3f}")
        print(f"  {k:24s} " + " | ".join(cells) + f" | known for {100 * np.mean([np.isfinite(d[k]).mean() for d in E['dates']]):.0f}%")


def fifths(E, key, h, scope="all"):
    """Best fifth, worst fifth and all: weekly growth before costs of books held h sessions, and what trading the best fifth costs."""
    G, q, _ = s.market(E)
    tie, P, W = np.random.default_rng(1).random(len(E["w"]["names"])), [], np.zeros((len(G), len(E["w"]["names"])), "float32")
    for d in E["dates"]:
        k = s.inside(d, scope) & np.isfinite(d[key])
        n = d["list"][k]
        o, m = n[np.lexsort((tie[n], -d[key][k]))], int(round(0.2 * len(n)))
        P.append((o[:m], o[-m:], n) if len(n) >= 40 else None)
    out, books = np.full((len(G), 3), np.nan), h // s.WEEK
    for t in range(len(G)):
        b = [x for x in P[max(0, t - books + 1):t + 1] if x]
        if b:
            out[t] = [np.mean([G[t][x[j]].mean() for x in b]) for j in range(3)]
            for x in b:
                W[t][x[0]] += 1 / len(b) / len(x[0])
    r, traded = s.result(W, G, q, np.ones(len(W)))
    return out, r, q, traded


def look(a):
    E = f.era("old", a.bars, a.rows)
    answers(E)
    F, level = old_filings(a.archive, a.sic, os.path.join(s.fc.WORK, "filings-old.pkl"))
    symbol = np.load(a.bars)["symbol"].astype(str)
    closes = level.reindex(index=E["w"]["days"], columns=symbol).to_numpy(float)
    M = by_filing(F[F.symbol.isin(set(symbol))])
    T = typical(E, F, closes, symbol)
    json.dump({k: [float(f"{x:.6g}") for x in v] for k, v in T.items()}, open(os.path.join(HERE, "typical.json"), "w"))
    weekly(E, M, closes, symbol)
    pickle.dump([{k: d[k] for k in (*LEVEL, *DROPPED, *TREND, *SPEED, *SCORES, "all three")} for d in E["dates"]], open(os.path.join(s.fc.WORK, "per-share-exact.pkl"), "wb"), protocol=5)
    keys = ["letter", *LEVEL, *DROPPED, *TREND, *SPEED, *SCORES, "all three"]
    verdict(E, "old years, exact version", None)
    exact = [{k: d[k].copy() for k in (*LEVEL, *DROPPED, *TREND, *SPEED, *SCORES, "all three")} for d in E["dates"]]
    rough(E, T)
    late = [j for j, d in enumerate(E["dates"]) if d["day"] >= "2013-09-01"]
    print("\nhow close is the rough version? agreement of the places, dates from September 2013 on, when two years of history exist")
    for k in (*LEVEL, *DROPPED, *TREND, *SPEED, *SCORES, "all three"):
        c = []
        for j in late:
            x, y = exact[j][k], E["dates"][j][k]
            ok = np.isfinite(x) & np.isfinite(y)
            if ok.sum() > 100:
                c.append(np.corrcoef(x[ok], y[ok])[0, 1])
        print(f"  {k:24s} {np.mean(c):.2f}")
    print()
    verdict(E, "old years, rough version", None)


# ---------------------------------------------------------------- the unseen years
LEVEL_OF_LUCK, MAIN, PIECE = 0.025, ("level", "trend", "acceleration", "all three"), "PIECE 1"


def verdict(E, title, out):
    """The bar every piece has to pass alone (analysis-rules.md), and what is shown beside it."""
    half, K = len(E["dates"]) // 2, 100 * 252 / s.WEEK
    print(f"{title}. {len(E['dates'])} weekly dates, {E['dates'][0]['day']} to {E['dates'][-1]['day']}, about {np.median([len(d['list']) for d in E['dates']]):.0f} companies\nOrder: average, t, halves")
    table(E, ["letter", *LEVEL, *DROPPED, *TREND, *SPEED, *MAIN])
    tries = {f"{k}, {h}": order(E, k, h) for k in MAIN for h in HORIZONS}
    v = {"order": s.family(tries, np.column_stack(list(tries.values()))), "money": {}, "bars": {}, "groups": {}}
    print("\nthe eight tries: order (t), halves, luck does as well | best fifth less worst fifth before costs, points a year (t), halves | best fifth after costs against the list (t), against QQQ (t)")
    for k in MAIN:
        for h in HORIZONS:
            n, x = f"{k}, {h}", v["order"][f"{k}, {h}"]
            for g in s.SCOPES:
                o, r, q, traded = fifths(E, k, h, g)
                D = K * np.column_stack([o[:, 0] - o[:, 1], r - o[:, 2], r - q, o[:, 1] - o[:, 2]])
                ok = np.isfinite(D).all(1)
                m, t = s.t_values(D[ok])
                cut = ok.nonzero()[0] < len(D) // 2
                w = {"best less worst": float(m[0]), "t": float(t[0]), "halves": [float(D[ok][cut, 0].mean()) if cut.any() else float("nan"), float(D[ok][~cut, 0].mean())], "best after costs against list": float(m[1]), "t list": float(t[1]),
                     "best after costs against QQQ": float(m[2]), "t QQQ": float(t[2]), "worst against list": float(m[3]), "t worst": float(t[3]), "growth of the best": s.yearly(r[ok]), "growth of the list": s.yearly(o[ok, 2]), "qqq": s.yearly(q[ok]), "traded a week": float(traded.mean())}
                v["money"][f"{n}, {g}"] = w
            w = v["money"][f"{n}, all"]
            b = {"knows: luck does as well in at most 2.5%": x["p"] <= LEVEL_OF_LUCK and x["value"] > 0, "knows in both halves": min(x["halves"]) > 0, "pays: best fifth beats the worst in both halves": min(w["halves"]) > 0,
                 "pays: best fifth beats the list after costs": w["best after costs against list"] > 0}
            v["bars"][n] = {a: bool(c) for a, c in b.items()}
            print(f"  {n:18s} {x['value']:+.4f} (t {x['t']:+.1f}) {x['halves'][0]:+.3f} {x['halves'][1]:+.3f}, {100 * x['p']:.1f}% | " + f"{w['best less worst']:+.1f} (t {w['t']:+.1f}) {w['halves'][0]:+.1f} {w['halves'][1]:+.1f} | {w['best after costs against list']:+.1f} (t {w['t list']:+.1f}), "
                  f"{w['best after costs against QQQ']:+.1f} (t {w['t QQQ']:+.1f}) | " + ("PASS" if all(b.values()) else "missed: " + ", ".join(a for a, c in b.items() if not c)))
    print("\nby group, points a year: best less worst (t), worst against its list (t), best after costs against its list (t), against QQQ (t), growth of the best")
    for n, w in v["money"].items():
        print(f"  {n:26s} {w['best less worst']:+5.1f} (t {w['t']:+.1f}) | {w['worst against list']:+5.1f} (t {w['t worst']:+.1f}) | {w['best after costs against list']:+5.1f} (t {w['t list']:+.1f}) | {w['best after costs against QQQ']:+5.1f} (t {w['t QQQ']:+.1f}) | {w['growth of the best']:.1f}%")
    v["passed"] = [n for n, b in v["bars"].items() if all(b.values())]
    print("\n" + PIECE, title + ":", "PASSES ALONE with " + ", ".join(v["passed"]) if v["passed"] else "DOES NOT PASS")
    if out:
        os.makedirs(out, exist_ok=True)
        json.dump(v, open(os.path.join(out, "results.json"), "w"), indent=1)
    return v


def later(a):
    E, O = f.era("later", a.bars), f.era("old", a.bars, a.rows)
    answers(E)
    return E, O


def run(a):
    E, O = later(a)
    rough(E, json.load(open(os.path.join(HERE, "typical.json"))), O)
    verdict(E, "rough version, unseen years", a.out)


def raw_later(a, E):
    """The filings of April 2017 on with past-year sums and split-free share counts, and the closes, as Test #160 read them."""
    c = np.load(a.closes)
    w, splits = E["w"], {}
    for t, day, ratio in zip(c["split_name"].astype(str), c["split_day"].astype(str), c["split_ratio"]):
        splits.setdefault(str(t), []).append((pd.Timestamp(str(day)), float(ratio)))
    closes = pd.DataFrame(c["close"], c["days"].astype(str), c["names"].astype(str)).reindex(index=w["days"], columns=w["names"]).to_numpy(float)
    d = fg.from_sec(a.filings, a.ciks)
    return gm.raw_table(d[d.symbol.isin(set(w["names"]))], splits)[0], closes


def exact(a):
    """Buddy: the same measures from the raw filings of April 2017 on. Every file is the one prepare.sh of Test #160 made."""
    E, _ = later(a)
    F, closes = raw_later(a, E)
    weekly(E, by_filing(F), closes, E["w"]["names"].astype(str))
    verdict(E, "exact version, unseen years", a.out)


def selftest():
    q = pd.date_range("2010-03-31", periods=16, freq="QE")
    n = 100 * 1.05 ** np.arange(16)                                          # 5% more shares every quarter
    F = pd.DataFrame({"symbol": "X", "end": q, "known": q + pd.Timedelta(days=50), "shares": n, "g_quarter": 0.30, "free": 10.0, "money": 0.2, "cash_on_assets": -0.1, "own": 0.5, "spending": 0.3, "turn": 0.6})
    m = by_filing(F)
    last, up = m.iloc[-1], 4 * np.log(1.05)
    assert abs(last["shares level"] + up) < 1e-9 and abs(last["revenue level"] - (0.30 - up)) < 1e-9, "sales grow 30%, shares 21.5%, so 8.5% is left for each share"
    assert last["runway level"] == 8 and last["issues seldom"] == -1 and abs(last["shares trend"]) < 1e-9 and abs(last["light spending"] + 0.5) < 1e-9, "runway, issues, spending"
    F2 = F.copy()
    F2.loc[12:, ["shares", "g_quarter"]] = [1e4, 5.0]
    a, b = by_filing(F).iloc[:12], by_filing(F2).iloc[:12]
    assert a.drop(columns=["symbol"]).equals(b.drop(columns=["symbol"])), "a later filing changed an earlier measure"
    F["g_quarter"] = 0.02 * np.arange(16)
    assert by_filing(F).iloc[-1]["streak"] == 6 and by_filing(F.assign(g_quarter=F.g_quarter[::-1].to_numpy())).iloc[-1]["streak"] == -6, "streak"
    assert runway(np.array([1.0, 1.0, np.nan]), np.array([-0.5, 0.1, 0.1]))[:2].tolist() == [8.0, 40.0], "runway"
    print("self-test passed")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=("selftest", "look", "run", "exact"))
    for k in ("--bars", "--rows", "--archive", "--sic", "--filings", "--closes", "--ciks", "--out"):
        p.add_argument(k)
    a = p.parse_args()
    {"selftest": lambda: selftest(), "look": lambda: look(a), "run": lambda: run(a), "exact": lambda: exact(a)}[a.what]()


if __name__ == "__main__":
    main()
