#!/usr/bin/env python3
"""Tests #169 and #170 again with separate code: the letter, the scales, the three timeframes and my two systems on the unseen years. Nothing is taken from space.py or fair.py.

  python3 recheck.py --bars bars.npz [--results results.json]                               the companies the system never graded (#169)
  python3 recheck.py --bars bars-fair.npz --fair --results ../test-170/results.json         the fair list (#170), with the closest candidate

Only the list, the cleaned returns and the swing come from the program of Test #158, which was checked before. Everything new here is computed a second time, company by company with pandas."""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("test-158", "test-155", "test-145")]
import pick_model as pm  # noqa: E402

at = lambda *p: os.path.join(HERE, "..", *p)                                 # noqa: E731
rank = lambda s: (s.rank() - 1) / (s.notna().sum() - 1) - 0.5                # noqa: E731


FAIR = set("AAPL AMAT AMD AMZN AVGO CAT CDNS COHR COP COST CVX EOG ETN GE GLW GOOGL HD JNJ JPM KLAC KO LIN LLY LRCX META MSFT MU NEE NFLX NVDA ORCL PG SLB SNPS STX UNH WDC WMT XOM".split())


def later():
    """The later prices, with the board's companies as further columns that are not on the list."""
    z = np.load(at("test-153", "later-prices.npz"))
    z = {k: z[k] for k in z.files}
    b = np.load(at("test-160", "board-returns.npz"))
    more = pd.DataFrame(b["board_return"], b["days"].astype(str), b["board"].astype(str)).reindex(z["dates"].astype(str))
    z["points"] = np.hstack([z["points"], (more.clip(-0.99, 3.2) * 1e4).round().fillna(-32768).to_numpy().astype("int16")])
    z["listed"] = np.hstack([z["listed"], np.zeros((len(z["listed"]), more.shape[1]), bool)])
    z["names"] = np.concatenate([z["names"].astype(str), more.columns.to_numpy(str)])
    return pm.world(z, pm.vix_series(at("test-160", "vix.csv"), z["dates"].astype(str)))


def rows(names, fair):
    a, b = np.load(at("test-160", "rows-later-1.npz")), np.load(at("test-160", "rows-later-2.npz"))
    get = lambda x: np.where(x == -128, np.nan, x / 250)                      # noqa: E731
    X = np.hstack([get(a["ranks"].astype(float)), get(b["ranks"].astype(float))])
    d = pd.DataFrame({"i": a["i"], "name": a["name"], "value_vote": a["value_vote"], "fund_vote": a["fund_vote"], "cheap": get(a["cheap"].astype(float)), "size": get(a["size"].astype(float)), "sector": a["sector"], "g1": X[:, 6], "g2": X[:, 7]})
    return d[~a["board"] | (fair & np.isin(names[a["name"]], list(FAIR)))].reset_index(drop=True)


def long_prices(w, bars):
    """Log price of every company, with the older archive in front where both sources tell the same story."""
    z = np.load(bars)
    old = pd.DataFrame(z["total"].astype(float), index=z["days"].astype(str), columns=z["names"].astype(str))
    new = pd.DataFrame(w["R"], index=w["days"], columns=w["names"])
    logs = pd.DataFrame(w["log"], index=w["days"], columns=w["names"])
    out = {}
    for n in new:
        s = logs[n].where(new[n].notna(), 0.0)
        if n in old:
            both = pd.concat([old[n], new[n]], axis=1, join="inner").dropna()
            if len(both) >= 60 and both.corr().iloc[0, 1] > 0.9:
                x = old[n][old.index < w["days"][0]]
                s = pd.concat([np.log1p(x.clip(-0.95, 20)).clip(-3, 1.4).fillna(0.0), s])
        out[n] = s.cumsum()
    return pd.DataFrame(out).sort_index()


def strength(P, day, names, swing, step, average, ema, rsi, low, use):
    """Four readings on bars of `step` sessions that end on `day`, ranked and averaged."""
    p = P.loc[:day, names].iloc[::-step].iloc[:use].iloc[::-1]
    s = swing * step ** 0.5
    move = p.diff().iloc[1:]
    up, down = (q.ewm(alpha=1 / rsi, adjust=True).mean().iloc[-1] for q in (move.clip(lower=0), (-move).clip(lower=0)))
    last = p.iloc[-1]
    four = pd.DataFrame({"trend": (last - p.iloc[-average:].mean()) / s, "ema": (last - p.ewm(span=ema, adjust=True).mean().iloc[-1]) / s, "rsi": 100 * up / (up + down), "support": (last - p.iloc[-low:].min()) / s})
    return rank(four.apply(rank).mean(axis=1))


def cleaned(r, beta, size, swing):
    y = r.clip(r.median() - 4 * r.std(ddof=0), r.median() + 4 * r.std(ddof=0)).to_numpy()
    x = [v.fillna(0).to_numpy() for v in (beta, size, swing)]
    A = np.column_stack([np.ones(len(y)), *x, *[v * v for v in x]])
    return pd.Series(y - A @ np.linalg.lstsq(A, y, rcond=None)[0], r.index)


def t13(v):
    """Average and t, 13 weeks in a row as one reading."""
    v = pd.Series(np.asarray(v, float))
    d = (v - v.mean()).fillna(0)
    return v.mean(), v.mean() * v.notna().sum() / np.sqrt((d.groupby(np.arange(len(d)) // 13).sum() ** 2).sum())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bars", required=True)
    p.add_argument("--results", default=os.path.join(HERE, "results.json"))
    p.add_argument("--fair", action="store_true")
    a = p.parse_args()
    w = later()
    D = rows(w["names"], a.fair)
    P, names = long_prices(w, a.bars), pd.Index(w["names"])
    R = pd.DataFrame(np.where(np.isfinite(w["R"]), np.clip(w["R"], -0.5, 0.5), np.nan))
    everyone = R.where(pd.DataFrame(w["on"])).mean(axis=1).fillna(0)
    beta = R.rolling(250, min_periods=150).cov(everyone).div(everyone.rolling(250, min_periods=150).var(), axis=0).to_numpy()
    path = np.cumsum(w["log"], axis=0)
    q = pd.read_csv(at("test-162", "qqq.csv.gz"), index_col=0).total
    q = np.log1p(q).cumsum().reindex(w["days"]).ffill().bfill().to_numpy()
    known, plans, weekly = {}, {}, []
    for i, d in D.groupby("i"):
        n, day = names[d.name], w["days"][i]
        d = d.assign(name_=n).set_index("name_")
        swing = pd.Series(w["x"]["swing"][i][d["name"]], d.index)
        third = np.floor((d["size"].fillna(0) + 0.5) * 3).clip(0, 2)
        value = rank(rank(d.cheap - d.cheap.groupby(d.sector).transform("median")) + rank(d.cheap - d.cheap.groupby(third).transform("median")))
        growth = rank(d[["g1", "g2"]].mean(axis=1))
        r10 = pd.Series(path[i][d["name"]] - path[i - 10][d["name"]], d.index)
        g = r10.groupby(d.sector)
        rotation = rank((g.transform("sum") - r10) / (g.transform("size") - 1).clip(lower=1) - r10.mean())
        day_, week, month = (strength(P, day, n, swing, *k) for k in ((1, 50, 21, 14, 20, 60), (5, 40, 21, 14, 20, 60), (21, 12, 10, 14, 12, 30)))
        chart = rank(-day_.fillna(0) + week.fillna(0) + month.fillna(0))
        rest = (3 * value.fillna(0) + growth.fillna(0) + 0.5 * rotation.fillna(0)) / 4.5
        votes = (3 * d.value_vote + d.fund_vote) * 4.5 / 5.5
        letter = pd.Series(np.select([votes >= 2, votes >= 0.5], [2.0, 1.0], 0.0), d.index)
        S = {"letter": letter, "scale, no charts": rest, "scale, charts equal": (value.fillna(0) + growth.fillna(0) + rotation.fillna(0) + chart) / 4, "scale, charts half": 0.5 * rest + 0.5 * chart,
             "charts daily": -day_, "charts weekly": week, "charts monthly": month, "charts all": chart, "value": value, "fundamentals": growth}
        for h in (5, 10, 20):
            if i + 1 + h >= len(path):
                continue
            y = pd.Series(np.expm1(path[i + 1 + h][d["name"]] - path[i + 1][d["name"]]), d.index) / swing
            y = rank(cleaned(y, rank(pd.Series(beta[i][d["name"]], d.index)), rank(d["size"]), rank(swing)))
            for k, s in S.items():
                known.setdefault((k, h), []).append(np.corrcoef(rank(s).fillna(0), y)[0, 1])
        weekly.append(i)
        plans[i] = {"up": w["market"][i] > 0, "large companies, no charts": rest[(rank(d["size"]).fillna(0) > 1 / 6)], "jumpy companies, half charts": S["scale, charts half"][rank(swing) > 1 / 6],
                    "closest: strong week charts, jumpy, always in stocks": week[rank(swing) > 1 / 6]}
    stored = json.load(open(a.results)) if os.path.exists(a.results) else None
    print("order, here (t) | in results.json")
    off = []
    for (k, h), v in known.items():
        m, t = t13(v)
        s = stored["every piece"][f"{k}, {h}"] if stored else None
        off += [abs(m - s["value"])] if s else []
        print(f"  {k:20s} {h:2d}: {m:+.4f} ({t:+.2f})" + (f" | {s['value']:+.4f} ({s['t']:+.2f})" if s else ""))
    for x in ("no charts", "charts equal", "charts half"):
        m, t = t13(np.array(known[f"scale, {x}", 5]) - np.array(known["letter", 5]))
        print(f"  scale with {x} less letter, 5 sessions: {m:+.4f} (t {t:+.2f})")
    where, lists = pd.Series(np.arange(len(names)), names), {i: set(names[d.name]) for i, d in D.groupby("i")}
    print("my two systems, growth a year. A company that leaves its group (is no longer among the jumpiest or largest third) but not the list is kept by the program; the registration did not say")
    for system in ("large companies, no charts", "jumpy companies, half charts", *(["closest: strong week charts, jumpy, always in stocks"] if a.fair else [])):
        for leave in ("kept", "sold"):
            cash, own, held, wealth, index = 1.0, pd.Series(dtype=float), [], [1.0], [1.0]                   # own: money in each stock; cash: money in QQQ
            for i in weekly:
                if i + 6 >= len(path):
                    break
                place = rank(plans[i][system])
                fine = lambda n: (n in place.index and place[n] >= 0) or (leave == "kept" and n in lists[i] and n not in place.index)      # noqa: E731
                keep = [n for n in held if fine(n)][:20]
                order = place.sort_values(ascending=False, kind="stable").index
                held = keep + [n for n in order if n not in keep and place[n] >= 0][: 20 - len(keep)]        # the picks go on while the money waits in QQQ
                total = cash + own.sum()
                plan = pd.Series(total / len(held), held) if plans[i]["up"] or system.startswith("closest") else pd.Series(dtype=float)
                traded = plan.sub(own, fill_value=0).abs().sum()
                own, cash = plan * np.exp(path[i + 6][where[plan.index]] - path[i + 1][where[plan.index]]) if len(plan) else plan, (total - plan.sum()) * np.exp(q[i + 6] - q[i + 1]) - 0.001 * traded
                wealth.append(cash + own.sum())
                index.append(index[-1] * np.exp(q[i + 6] - q[i + 1]))
            years, lead = (len(wealth) - 1) * 5 / 252, pd.Series(wealth).pct_change().iloc[1:] - pd.Series(index).pct_change().iloc[1:]
            m, t = t13(100 * 252 / 5 * lead)
            s = f" | {stored['E mine'][system]['growth']:.1f}% in results.json" if stored and leave == "kept" and system in stored["E mine"] else ""
            print(f"  {system}, {leave}: {100 * (wealth[-1] ** (1 / years) - 1):.1f}%, QQQ {100 * (index[-1] ** (1 / years) - 1):.1f}%, against QQQ {m:+.1f} (t {t:+.1f}){s}")
    if off:
        print(f"largest difference in order: {max(off):.4f}")


if __name__ == "__main__":
    main()
