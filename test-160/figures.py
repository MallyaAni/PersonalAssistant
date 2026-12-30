"""Test #160: from reported figures to the twelve raw numbers. Used for the old years and the later years alike.

One line per filing: symbol, end, known, annual, rev, oi, ni, cfo, assets. Revenue, operating income and net income are for the quarter in a
10-Q and for the year in a 10-K. Operating cash flow is for the year to date in both, as companies report it."""
import csv
import gzip

import numpy as np
import pandas as pd

LAG = {False: 50, True: 105}                                                 # days after the period ends; the same rule in every year, or later if filed later
STALE = 230
FROM_CAP = ("earn_y", "sales_y", "oper_y", "cash_y")                         # past-year figures over the company's market value
PLAIN = ("g_quarter", "accel", "margin", "on_assets", "profit_jump", "paper", "assets_up", "shares_up")
INPUTS = FROM_CAP + PLAIN
DAY = np.timedelta64(1, "D")
REVENUE = ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax",
           "SalesRevenueNet", "SalesRevenueGoodsNet", "SalesRevenueServicesNet", "RevenuesNetOfInterestExpense")
FIRST_OF = {"oi": ("OperatingIncomeLoss",), "ni": ("NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"),
            "assets": ("Assets",), "cfo": ("NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"),
            "shares": ("WeightedAverageNumberOfSharesOutstandingBasic", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted")}


def from_sec(path, ciks):
    """The SEC's figures (pull_filings.py) as one line per filing. ciks: ticker and every number it filed under."""
    owner, got = {}, {}
    for r in csv.DictReader(open(ciks)):
        owner[r["cik"]] = r["ticker"]
    for r in csv.DictReader(gzip.open(path, "rt", newline="")):
        if r["cik"] in owner:
            got.setdefault((owner[r["cik"]], r["period"], r["form"], r["filed"], r["sic"]), {}).setdefault(r["tag"], {})[int(r["qtrs"])] = float(r["value"])
    out = []
    for (ticker, period, form, filed, sic), v in got.items():
        annual = form == "10-K"
        span = 4 if annual else 1
        line = dict(symbol=ticker, sic=sic.zfill(4), annual=annual, end=pd.Timestamp(period), filed=pd.Timestamp(filed),
                    rev=max((v[t][span] for t in REVENUE if span in v.get(t, {})), default=np.nan))
        for k, tags in FIRST_OF.items():
            for t in tags:
                q = v.get(t, {})
                at = {"assets": 0, "cfo": 4 if annual else max((n for n in q if 1 <= n <= 3), default=-1)}.get(k, span)      # cash flow is year to date
                if at in q:
                    line[k] = q[at]
                    break
            else:
                line[k] = np.nan
        out.append(line)
    d = pd.DataFrame(out).sort_values(["symbol", "end", "annual", "filed"], kind="stable").drop_duplicates(["symbol", "end", "annual"])
    d["known"] = np.maximum(d.end + pd.to_timedelta(d.annual.map(LAG), unit="D"), d.filed + pd.Timedelta(days=1))
    return d.reset_index(drop=True)


def log_ratio(a, b):
    with np.errstate(all="ignore"):
        return np.where((a > 0) & (b > 0), np.log(a / b), np.nan)


def figures(d):
    """For every filing the past-year sums and the numbers that do not depend on price, from that filing and earlier ones alone."""
    out = []
    for sym, g in d.groupby("symbol", sort=False):
        n, end, annual = len(g), g.end.to_numpy(), g.annual.to_numpy(bool)
        v = {c: g[c].to_numpy(float) for c in ("rev", "oi", "ni", "cfo", "assets")}
        gap = lambda i, j: (end[i] - end[j]) / DAY                           # noqa: E731
        same = [next((p for p in range(i - 1, -1, -1) if annual[p] == annual[i] and abs(gap(i, p) - 365) <= 20), -1) for i in range(n)]
        year = {c: np.full(n, np.nan) for c in ("rev", "oi", "ni", "cfo")}
        quarter, last = {c: np.full(n, np.nan) for c in ("rev", "ni")}, -1
        for i in range(n):
            if annual[i]:
                before = last
                last = i
                for c in year:
                    year[c][i] = v[c][i]
                three = [j for j in range(i) if not annual[j] and 0 < gap(i, j) < 300 and (before < 0 or end[j] > end[before])]
                if len(three) == 3:
                    for c in quarter:
                        quarter[c][i] = v[c][i] - v[c][three].sum()
                continue
            for c in quarter:
                quarter[c][i] = v[c][i]
            if last < 0:
                continue
            new = [j for j in range(last + 1, i + 1) if not annual[j]]
            old = [same[j] for j in new]
            need = round(gap(i, last) / 91.3)
            if 1 <= need <= 3 and len(new) == need and min(old) >= 0:
                for c in ("rev", "oi", "ni"):
                    year[c][i] = v[c][last] + v[c][new].sum() - v[c][old].sum()
                year["cfo"][i] = v["cfo"][last] + v["cfo"][i] - v["cfo"][same[i]]
        find = lambda i, lo, hi: next((p for p in range(i - 1, -1, -1) if lo <= gap(i, p) <= hi), -1)     # noqa: E731
        ago, prev = np.array([find(i, 345, 385) for i in range(n)]), np.array([find(i, 60, 120) for i in range(n)])
        at = lambda x, k: np.where(k >= 0, x[k], np.nan)                      # noqa: E731
        growth, assets = log_ratio(quarter["rev"], at(quarter["rev"], ago)), np.where(v["assets"] > 0, v["assets"], np.nan)
        sales = np.where(year["rev"] > 0, year["rev"], np.nan)
        out.append(pd.DataFrame(dict(
            symbol=sym, end=end, known=g.known.to_numpy(), earn=year["ni"], sales=year["rev"], oper=year["oi"], cash=year["cfo"],
            g_quarter=growth, accel=growth - at(growth, prev), margin=np.clip(year["oi"] / sales, -3, 1), on_assets=year["oi"] / assets,
            profit_jump=(quarter["ni"] - at(quarter["ni"], ago)) / assets, paper=(year["ni"] - year["cfo"]) / assets,
            assets_up=log_ratio(v["assets"], at(v["assets"], ago)), g_last=log_ratio(quarter["rev"], at(quarter["rev"], prev)))))
    return pd.concat(out, ignore_index=True)


def latest(f, day, names):
    """The newest filing of each name that was public on that day, dropped once its period is 230 days old."""
    k = f[(f.known <= day) & f.symbol.isin(names)].sort_values(["symbol", "end", "known"], kind="stable").drop_duplicates("symbol", keep="last").set_index("symbol")
    k = k.reindex(names)
    return k.mask(k.end < day - pd.Timedelta(days=STALE))


def twelve(k, cap, shares_up):
    """The twelve inputs of one date. cap: market value of each name that day."""
    x = pd.DataFrame({y: k[c] / cap for y, c in zip(FROM_CAP, ("earn", "sales", "oper", "cash"))})
    for c in PLAIN[:-1]:
        x[c] = k[c]
    x["shares_up"] = shares_up
    return x[list(INPUTS)].to_numpy(float)


def ranks(x):
    """Each column ranked from -0.5 to 0.5 among the names that have it. Missing stays missing."""
    out = np.full(x.shape, np.nan)
    for j in range(x.shape[1]):
        ok = np.isfinite(x[:, j])
        if ok.sum() > 20:
            out[ok, j] = x[ok, j].argsort(kind="stable").argsort() / (ok.sum() - 1) - 0.5
    return out


def against(ref, x):
    """Where outsiders would rank in the list, without entering it."""
    out = np.full(x.shape, np.nan)
    for j in range(x.shape[1]):
        r = np.sort(ref[np.isfinite(ref[:, j]), j])
        ok = np.isfinite(x[:, j])
        if len(r) > 20:
            out[ok, j] = (np.searchsorted(r, x[ok, j], "left") + np.searchsorted(r, x[ok, j], "right")) / (2 * len(r)) - 0.5
    return out
