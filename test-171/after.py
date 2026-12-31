#!/usr/bin/env python3
"""Test #171, looks taken after the result was known. No bar, nothing here can pass or fail the piece.

  WORK=DIR python3 after.py --bars bars-fair.npz --rows rows-fair --archive pystock-data --sic cik_ticker.csv --out DIR

1 what a company's stock did after it had printed many or few new shares, 2 the score inside each industry, 3 single measures in money, 4 year by year,
5 the missing losers, 6 Ani's kind of company: IREN, WULF, CIFR, APLD, CORZ, 7 against the letter, and how much of it the other pieces already hold
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

import per_share as p

s, f, fg, place, zero = p.s, p.f, p.fg, p.place, p.zero
K = 100 * 252 / s.WEEK
BUCKETS = (("fewer shares", -9, 0), ("up to 3% more", 0, 0.03), ("3% to 10% more", 0.03, 0.10), ("10% to 25% more", 0.10, 0.25), ("over 25% more", 0.25, 9))
SAME_KIND = {"IREN": "2017", "WULF": "2022", "CIFR": "2017", "APLD": "2017", "CORZ": "2017"}      # WULF: before 2022 the ticker's history is that of the printer maker it merged with


def groups(E, pick, h=60):
    """Weekly growth less that of its list for several groups of companies, each bought every week and held h sessions. pick(d) gives one mask for each group and, last, the list."""
    G, _, _ = s.market(E)
    P = [[d["list"][m] for m in pick(d)] for d in E["dates"]]
    out = np.full((len(G), len(P[0]) - 1), np.nan)
    for t in range(len(G)):
        for j in range(out.shape[1]):
            b = [(x[j], x[-1]) for x in P[max(0, t - h // s.WEEK + 1):t + 1] if len(x[j]) >= 5]
            if b:
                out[t, j] = np.mean([G[t][a].mean() - G[t][n].mean() for a, n in b])
    return out, np.mean([[len(x) for x in q] for q in P], axis=0)


def new_shares(E, growth, scope):
    """growth(d): growth of the share count over the year, as a share, for each company of the list."""
    def pick(d):
        k, g = s.inside(d, scope), growth(d)
        k = k & np.isfinite(g)
        return [*[k & (g > np.log1p(a) if a > 0 else g > a) & (g <= (np.log1p(b) if b < 9 else 9)) for _, a, b in BUCKETS], k]
    D, n = groups(E, pick)
    m, t = s.t_values(K * D)
    half = len(D) // 2
    return [{"group": b[0], "companies": float(n[j]), "points a year": float(m[j]), "t": float(t[j]), "halves": [float(K * np.nanmean(D[:half, j])), float(K * np.nanmean(D[half:, j]))]} for j, b in enumerate(BUCKETS)]


def within(E, key, h):
    """The order of a score inside each industry: places among the companies of the same industry, and what followed against the industry's average."""
    out = []
    for d in E["dates"]:
        y = d[f"after {h}"]
        if y is None:
            out.append(np.nan)
            continue
        x, g = pd.Series(zero(d[key])), pd.Series(d["sector"])
        big = g.map(g.value_counts()).to_numpy() >= 10
        a, b = (x - x.groupby(g).transform("mean")).to_numpy(), (pd.Series(zero(y)) - pd.Series(zero(y)).groupby(g).transform("mean")).to_numpy()
        out.append(s.corr(zero(place(a[big])), zero(place(b[big]))))
    return np.array(out)


def single(E, title):
    print(f"\n3 single measures in money, {title}: best less worst fifth, points a year (t), worst fifth against its list (t), books of 60 sessions")
    for k in ("shares level", "revenue level", "issues seldom", "cash flow level", "runway level", "light spending", "shares trend", "revenue trend"):
        cells = []
        for g in ("all", "jumpy"):
            o, _, _, _ = p.fifths(E, k, 60, g)
            D = K * np.column_stack([o[:, 0] - o[:, 1], o[:, 1] - o[:, 2]])
            m, t = s.t_values(D[np.isfinite(D).all(1)])
            cells.append(f"{g}: {m[0]:+5.1f} (t {t[0]:+.1f}), {m[1]:+5.1f} (t {t[1]:+.1f})")
        print(f"  {k:18s} " + " | ".join(cells))


def yearwise(E):
    o, r, q, _ = p.fifths(E, "level", 60)
    year = np.array([d["day"][:4] for d in E["dates"][:len(o)]])
    return {y: [float(100 * np.nansum(np.log1p(o[year == y, 0]) - np.log1p(o[year == y, 1]))), int((year == y).sum())] for y in np.unique(year)}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--bars", "--rows", "--archive", "--sic", "--out"):
        a.add_argument(k, required=True)
    a = a.parse_args()
    T, grid = json.load(open(os.path.join(p.HERE, "typical.json"))), np.linspace(-0.5, 0.5, 201)
    keep = {}
    symbol = np.load(a.bars)["symbol"].astype(str)
    F, level = p.old_filings(a.archive, a.sic, os.path.join(s.fc.WORK, "filings-old.pkl"))
    closes, M = level.reindex(index=np.load(a.bars)["days"].astype(str), columns=symbol).to_numpy(float), p.by_filing(F[F.symbol.isin(set(symbol))])

    def old_years(only=None):
        E = f.era("old", a.bars, a.rows, only)
        p.answers(E)
        days = E["w"]["days"]
        c = level.reindex(index=days, columns=symbol).to_numpy(float)
        p.weekly(E, M, c, symbol)
        for d in E["dates"]:
            d["growth of shares"] = -fg.latest(M, pd.Timestamp(str(days[d["i"]])), symbol[d["list"]])["shares level"].to_numpy(float)
        return E

    O = old_years()
    L, before = p.later(a)
    p.rough(L, T, before)
    rough_growth = lambda d: np.interp(d["X"][:, fg.INPUTS.index("shares_up")], grid, T["shares_up"], left=np.nan, right=np.nan)                  # noqa: E731
    print("1 what a stock did after its company had changed its share count over the last year. Points a year against the average stock of the same list, bought weekly, held 60 sessions, before costs")
    for title, E, g in (("old years, exact", O, lambda d: d["growth of shares"]), ("unseen years, rough", L, rough_growth)):
        for scope in ("all", "jumpy"):
            x = keep[f"{title}, {scope}"] = new_shares(E, g, scope)
            print(f"  {title}, {scope}: " + " | ".join(f"{b['group']} ({b['companies']:.0f}): {b['points a year']:+.1f} (t {b['t']:+.1f}), halves {b['halves'][0]:+.1f} {b['halves'][1]:+.1f}" for b in x))
    print("\n2 order inside industries with ten companies or more (t)")
    for title, E in (("old years", O), ("unseen years", L)):
        cells = []
        for k in ("level", "shares level", "revenue level", "all three"):
            for h in p.HORIZONS:
                v = within(E, k, h)
                m, t = s.t_values(v[:, None])
                keep[f"inside industries, {title}, {k}, {h}"] = [float(m[0]), float(t[0])]
                cells.append(f"{k} {h}: {m[0]:+.4f} (t {t[0]:+.1f})")
        print(f"  {title}: " + " | ".join(cells))
    single(O, "old years")
    single(L, "unseen years")
    print("\n4 level score, best less worst fifth year by year, percent before costs")
    for title, E in (("old years", O), ("unseen years", L)):
        y = keep[f"years, {title}"] = yearwise(E)
        print(f"  {title}: " + ", ".join(f"{k} {v[0]:+.0f}" + ("" if v[1] > 45 else f" ({v[1]} weeks)") for k, v in y.items()))
    print("\n5 the missing losers: old years again, but only with companies whose prices still existed in December 2026, as on the unseen years")
    S = old_years(f.alive())
    for title, E in (("every company", O), ("only those still there", S)):
        for k in ("level", "all three"):
            o, r, q, _ = p.fifths(E, k, 60)
            D = K * np.column_stack([o[:, 0] - o[:, 1], r - o[:, 2], o[:, 1] - o[:, 2]])
            m, t = s.t_values(D[np.isfinite(D).all(1)])
            mo, to = s.t_values(p.order(E, k, 60)[:, None])
            keep[f"{title}, {k}"] = [float(mo[0]), float(to[0]), *map(float, m), *map(float, t)]
            print(f"  {title:24s} {k:10s} order {mo[0]:+.4f} (t {to[0]:+.1f}) | best less worst {m[0]:+.1f} (t {t[0]:+.1f}) | best after costs against the list {m[1]:+.1f} (t {t[1]:+.1f}) | worst against the list {m[2]:+.1f} (t {t[2]:+.1f})")
    print("\n6 companies of IREN's kind, all on the live board and therefore not in the test: their place among the list, 0 worst, 100 best, and what the stock did in the next 60 sessions")
    w, names = L["w"], L["w"]["names"].astype(str)
    q = f.s.gm.load_rows(s.at("test-160", "rows-later"))
    X, day_of = s.gm.unpack(q["ranks"]), {d["i"]: d for d in L["dates"]}
    for t in SAME_KIND:
        j = np.where(names == t)[0]
        rows = np.where(np.isin(q["name"].astype(int), j))[0]
        got = []
        for r in rows[np.argsort(q["i"][rows])]:
            i = int(q["i"][r])
            d = day_of.get(i)
            if d is None or d["day"] < SAME_KIND[t]:
                continue
            up, rev = X[r, fg.INPUTS.index("shares_up")], X[r, fg.INPUTS.index("g_quarter")]
            mine = np.interp(rev, grid, T["g_quarter"]) - np.interp(up, grid, T["shares_up"]) if np.isfinite(up) and np.isfinite(rev) else np.nan
            theirs = np.interp(d["X"][:, fg.INPUTS.index("g_quarter")], grid, T["g_quarter"], left=np.nan, right=np.nan) - rough_growth(d)
            after = 100 * np.expm1(w["path"][i + 61][j[0]] - w["path"][i + 1][j[0]]) if i + 61 < len(w["path"]) else np.nan
            got.append((d["day"], 100 * (0.5 - up) if np.isfinite(up) else np.nan, 100 * np.nanmean(theirs < mine) if np.isfinite(mine) else np.nan, after))
        g = pd.DataFrame(got, columns=["day", "few new shares", "growth per share", "next 60"])
        k = g.dropna(subset=["few new shares"])
        print(f"  {t}: {len(g)} weeks, " + (f"with a share count {len(k)}, from {k.day.min()} on. Few new shares: place {k['few new shares'].median():.0f}. Revenue per share: place {k['growth per share'].median():.0f}. Next 60 sessions on average {k['next 60'].mean():+.0f}%, up in {100 * (k['next 60'].dropna() > 0).mean():.0f}% of {k['next 60'].notna().sum()}" if len(k) else "no share count of a year earlier in the free figures"))
        keep[t] = k.round(1).values.tolist()
    print("\n7 order of the level score less order of the letter, same dates (t), and how far its places agree with those of other pieces")
    for title, E in (("old years", O), ("unseen years", L)):
        cells = []
        for h in p.HORIZONS:
            m, t = s.t_values((p.order(E, "level", h) - p.order(E, "letter", h))[:, None])
            keep[f"{title}, level less letter, {h}"] = [float(m[0]), float(t[0])]
            cells.append(f"{h} sessions {m[0]:+.4f} (t {t[0]:+.1f})")
        agree = {k: float(np.mean([s.corr(zero(place(d["level"])), zero(place(d[k]))) for d in E["dates"]])) for k in ("letter", "value", "fundamentals", "charts all", "size", "swing", "beta")}
        keep[f"{title}, agreement of the level score"] = agree
        print(f"  {title}: " + " | ".join(cells) + " | agreement: " + ", ".join(f"{k} {v:+.2f}" for k, v in agree.items()))
    os.makedirs(a.out, exist_ok=True)
    json.dump(keep, open(os.path.join(a.out, "after.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
