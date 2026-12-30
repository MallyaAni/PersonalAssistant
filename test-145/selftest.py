#!/usr/bin/env python3
"""Checks for Test #145 on made-up data only.  python3 selftest.py"""
import tempfile

import numpy as np
import pandas as pd

import build_archive as b
import score as sc

rng = np.random.default_rng(20261229)
done = []


def check(name, ok, note=""):
    done.append(bool(ok))
    print(("ok    " if ok else "FAIL  ") + name + (f"   {note}" if note else ""))


# ------------------------------------------------------------------ a small made-up market
def market(n=240, days=1000, seed=1):
    g = np.random.default_rng(seed)
    idx = pd.bdate_range("2009-01-02", periods=days)
    sym = [f"S{i:03d}" for i in range(n)]
    sic = [("3674", "7372", "2834", "1311")[i % 4] for i in range(n)]
    mk = g.normal(0.0004, 0.01, days)
    beta, vol = g.uniform(0.5, 1.8, n), g.uniform(0.01, 0.03, n)
    R = pd.DataFrame(np.outer(mk, beta) + g.normal(size=(days, n)) * vol, idx, sym)
    J = pd.DataFrame(1.0, idx, sym)
    J.iloc[700, 0] = 7.0                                    # S000 splits seven for one
    C = 200 * (1 + R).cumprod() / J.cumprod()
    V = pd.DataFrame(5e6, idx, sym) * J.cumprod()
    rows = []
    for i, s in enumerate(sym):
        shares = g.uniform(100e6, 300e6)
        margin = g.uniform(-0.05, 0.25)
        for q in range(20):
            end = pd.Timestamp("2008-03-31") + pd.offsets.QuarterEnd(q)
            kind = "10-K" if end.month == 12 else "10-Q"
            k = 4 if kind == "10-K" else 1
            split = 7 if s == "S000" and end + pd.Timedelta(days=20) >= idx[700] else 1
            count = shares * split * (1.10 ** (q / 4) if s == "S001" else 1)      # S001 issues 10% a year
            rev = 1e9 * k * (1.02 ** q)
            ni = rev * margin
            rows.append((s, end, kind, rev, ni * 1.3, ni, ni / count, 8e9))
    r = pd.DataFrame(rows, columns="symbol end doc_type revenues op_income net_income eps_basic assets".split())
    r["known"] = r.end + pd.to_timedelta(r.doc_type.map(b.LAG_DAYS), unit="D")
    return {"C": C, "V": V, "R": R, "J": J}, r, dict(zip(sym, sic))


def ready(P, r, sic):
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
        f.write("CIK|Ticker|Name|Exchange|SIC\n" + "".join(f"{i}|{s}|x|x|{c}\n" for i, (s, c) in enumerate(sic.items())))
    return b.prepare({k: v.copy() for k, v in P.items()}, r.copy(), f.name)


P, reports, sic = market()
W = ready(P, reports, sic)
i = 860
base = b.signals_at(i, *W)

# 1. nothing dated after the signal session can matter
P2, r2 = {k: v.copy() for k, v in P.items()}, reports.copy()
for k in ("C", "R", "V"):
    P2[k].iloc[i + 1:] *= rng.uniform(0.2, 5, P2[k].iloc[i + 1:].shape)
P2["R"].iloc[i] *= -3                                       # even the entry day's own return
P2["J"].iloc[i + 1:] = 3.0
late = r2.known > P["C"].index[i - 1]
r2.loc[late, ["revenues", "op_income", "net_income", "assets"]] *= 1e3
other = b.signals_at(i, *ready(P2, r2, sic))
check("signals ignore every later price, split and filing", base.equals(other), f"{int(late.sum())} later filings changed")
r3 = reports.copy()
r3.loc[r3.known <= P["C"].index[i - 1], "net_income"] *= rng.uniform(0.5, 2, int((~late).sum()))
check("and they do react to filings already public", not base.equals(b.signals_at(i, *ready(P, r3, sic))))

# 2. shares, splits, issuance
check("a seven-for-one split is not issuance", abs(base.share_growth["S000"]) < 1e-6)
check("10% yearly issuance reads as 10%", abs(np.exp(base.share_growth["S001"]) - 1.10) < 0.002)
true_cap = 200 * (1 + P["R"].iloc[:i]).prod()["S000"] * reports[(reports.symbol == "S000") & (reports.end == "2008-12-31")].pipe(
    lambda x: x.net_income / x.eps_basic).iloc[0]
check("market value is continuous across the split", abs(np.exp(base["size"]["S000"]) / true_cap - 1) < 1e-6)

# 3. trailing-year arithmetic
snap = W[3]
x = snap[(snap.symbol == "S005") & (snap.end == "2011-06-30")].iloc[0]
q = reports[(reports.symbol == "S005")].set_index("end").revenues
want = q["2010-12-31"] + q["2011-03-31"] + q["2011-06-30"] - q["2010-03-31"] - q["2010-06-30"]
check("trailing year = last annual + new quarters - old quarters", abs(x.rev / want - 1) < 1e-12)

# 4. value: cheap against its own industry, losses judged on sales
r4 = reports.copy()
r4.loc[r4.symbol.isin([s for s, c in sic.items() if c == "1311"]), ["net_income", "revenues"]] *= 3
v = b.signals_at(i, *ready(P, r4, sic)).value
mine = pd.Series(sic).reindex(v.index)
check("a whole cheap industry is not cheap against its peers", abs(v[mine == "1311"].median() - v[mine == "2834"].median()) < 0.6)
loss = reports.groupby("symbol").net_income.last() <= 0
r5 = reports.copy()
s = [t for t in base.index if loss[t]][0]
r5.loc[r5.symbol == s, "revenues"] *= 3
r5.loc[r5.symbol == s, ["net_income", "op_income"]] *= 1.0
check("a loss-maker with three times the sales looks cheaper", b.signals_at(i, *ready(P, r5, sic)).value[s] > base.value[s])

# 5. returns
rows = b.signals_at(i, *W).rename_axis("ticker").reset_index()
rows.insert(0, "date", P["C"].index[i].date().isoformat())
P3 = {k: v.copy() for k, v in P.items()}
P3["R"].loc[P["C"].index[i + 5], "S010"] = 1.2             # a bad print, undone the next day
P3["R"].loc[P["C"].index[i + 6], "S010"] = (1 + P["R"]["S010"].iloc[i + 5]) * (1 + P["R"]["S010"].iloc[i + 6]) / 2.2 - 1
for k in ("C", "R", "V"):
    P3[k].iloc[i + 8:, 12] = np.nan                          # S012 stops trading after seven sessions
out = b.add_returns(rows.copy(), P3).set_index("ticker")
direct = (1 + P["R"].iloc[i + 1:i + 21]).prod() - 1
check("returns run from the entry close to the close 20 sessions later",
      np.allclose(out.ret20.drop(["S010", "S012"]), direct.reindex(out.index).drop(["S010", "S012"]), atol=1e-9))
check("a bad print that reverses is removed", abs(out.ret20["S010"] - direct["S010"]) < 1e-9)
part = (1 + P["R"]["S012"].iloc[i + 1:i + 8]).prod() - 1
check("a stock that stops trading keeps its last price and is counted", abs(out.ret20["S012"] - part) < 1e-9 and out.vanished["S012"] == 1)

# 6. split ratios
t = b.snap(pd.DataFrame([[2.0, 7.02, 0.1, 1.01, 2.084, 1.5]])).iloc[0].tolist()
check("splits are found, dividends and spin-offs are not", t == [2.0, 7.0, 0.1, 1.0, 1.0, 1.5], str(t))

P4 = {k: v.copy() for k, v in P.items()}
day = P["C"].index
with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
    f.write(f"date,ticker,split,ret,why\n{day[500].date()},S020,2,close,x\n{day[501].date()},S021,0.5,0,x\n{day[502].date()},S022,3,keep,x\n")
b.correct(P4, f.name)
c = P["C"]["S020"]
check("hand corrections do what their column says",
      abs(P4["R"]["S020"].iloc[500] - (2 * c.iloc[500] / c.iloc[499] - 1)) < 1e-12 and P4["R"]["S021"].iloc[501] == 0
      and P4["R"]["S022"].iloc[502] == P["R"]["S022"].iloc[502] and P4["J"]["S022"].iloc[502] == 3)


# ------------------------------------------------------------------ the scorer
def history(seed, dates=70, n=500, edge=None, sd=9.0):
    """Persistent signals, market and industry shocks, fat tails. edge(d) adds return in points."""
    g = np.random.default_rng(seed)
    code = np.array(["36", "73", "28", "13", "60", "49", "35", "38"])[g.integers(0, 8, n)]
    f = pd.DataFrame({"sic": np.char.add(code, "11"), "beta": g.uniform(0.5, 1.8, n), "vol": g.uniform(0.01, 0.04, n),
                      "size": g.normal(22, 1, n)}, [f"T{k:04d}" for k in range(n)])
    lean = pd.Series(g.normal(size=8), ["36", "73", "28", "13", "60", "49", "35", "38"])
    slow = {c: g.normal(size=n) + 0.5 * lean.reindex(code).to_numpy() * (c != "value") for c in ("value", "share_growth", "profit", "growth", "mom")}
    days = []
    for t in range(dates):
        d = f.copy()
        for c in slow:
            slow[c] = 0.97 * slow[c] + 0.24 * g.normal(size=n)
            d[c] = slow[c]
        ind = pd.Series(g.normal(0, 2.0, 8), lean.index).reindex(code).to_numpy()
        r = d.beta * g.normal(1, 4) + ind + g.standard_t(4, n) * sd * d.vol / 0.025 / 1.41 + (0 if edge is None else edge(d))
        d["ret20"] = r / 100
        d["ret60"] = np.nan
        days.append((f"{2011 + t // 12}-{t % 12 + 1:02d}-01", d))
    return days


def tval(days, sig):
    return sc.stat(sc.series(days, sig).net)


z = np.array([[tval(history(k), s)["t"] for s in ("value", "share_growth", "profit")] for k in range(300)])
check("no edge: final bar is cleared by luck about 1% of the time or less", (z >= sc.BAR_T).mean() < 0.02,
      f"{100 * (z >= sc.BAR_T).mean():.1f}% of 900; t spread {z.std():.2f}")
check("no edge: stage 1 closes about two in three", 0.6 < (z < sc.STOP_T).mean() < 0.85, f"{100 * (z < sc.STOP_T).mean():.0f}%")

half = lambda x: sc.ranks(x) * 2.0                          # 2 points from lowest to highest rank = 1.33 long-short
got = [tval(history(1000 + k, edge=lambda d: half(d.value)), "value")["mean"] for k in range(20)]
check("a planted value edge is measured right", abs(np.mean(got) + 0.05 - 4 / 3) < 0.12, f"planted 1.33 before cost, found {np.mean(got):.2f} after")
got = [tval(history(2000 + k, edge=lambda d: -1.0 * (d.share_growth.rank(pct=True) > 0.8)), "share_growth")["mean"] for k in range(20)]
check("heavy issuers that lag by 1 point show up as +1", abs(np.mean(got) + 0.06 - 1.0) < 0.12, f"{np.mean(got):.2f} after cost")


def twin(d):                                                # profit looks good only because it copies value
    d["profit"] = d.value + 0.5 * d.profit
    return half(d.value)


got = [tval(history(3000 + k, edge=twin), "profit")["mean"] for k in range(20)]
check("profitability gets no credit for value's edge", abs(np.mean(got)) < 0.25, f"{np.mean(got):+.2f}")


def risky(d):                                               # the signal is only a stand-in for volatility
    d["value"] = d.vol + 0.002 * d.value
    return (d.vol - 0.025) * 200


got = [tval(history(4000 + k, edge=risky), "value")["mean"] for k in range(20)]
check("a stand-in for volatility earns nothing", abs(np.mean(got)) < 0.25, f"{np.mean(got):+.2f}")
one = history(5000, edge=lambda d: half(d.value) * 8 * (d.sic.str[:2] == "28"))
w = sc.weakest_without_industry(one, "value")
check("an edge from one industry is traced to it", w["industry"] == "28", f"{tval(one, 'value')['mean']:+.2f} with it, {w['mean']:+.2f} without")

print(f"\n{sum(done)} of {len(done)} checks pass")
raise SystemExit(0 if all(done) else 1)
