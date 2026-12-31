"""Test #160: from reported figures to 22 inputs and six groups. Used for the old years and the later years alike.

One line per filing: symbol, end, known, annual, rev, oi, ni, cfo, cfi, cff, assets, equity, money, ca, cl. Revenue, operating income and net income are
for the quarter in a 10-Q and for the year in a 10-K. The three cash flows are for the year to date in both, as companies report them."""
import csv
import gzip

import numpy as np
import pandas as pd

LAG = {False: 50, True: 105}                                                 # days after the period ends; the same rule in every year, or later if filed later
STALE = 230
OVER_VALUE = {"earn_y": "earn", "sales_y": "sales", "oper_y": "oper", "cash_y": "cash", "free_y": "free", "book_y": "book"}      # over the company's market value
PLAIN = ("g_quarter", "g_last", "profit_jump", "margin", "on_equity", "cash_on_assets", "turn", "paper", "assets_up", "outside_money", "spending", "own", "money", "liquid", "unsteady")
INPUTS = (*OVER_VALUE, *PLAIN, "shares_up")
GROUPS = {"cheap": "earn_y sales_y oper_y cash_y book_y", "pays out": "free_y -outside_money", "growing": "g_quarter g_last profit_jump", "profitable": "margin on_equity cash_on_assets turn",
          "careful": "-assets_up -spending -shares_up", "sound": "-paper -unsteady"}      # the direction each should point. Debt, cash and liquidity have no agreed one
FLOWS, TO_DATE, LEVELS = ("rev", "oi", "ni"), ("cfo", "cfi", "cff"), ("assets", "equity", "money", "ca", "cl")
DAY = np.timedelta64(1, "D")
REVENUE = ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax",
           "SalesRevenueNet", "SalesRevenueGoodsNet", "SalesRevenueServicesNet", "RevenuesNetOfInterestExpense")
FIRST_OF = {"oi": ("OperatingIncomeLoss",), "ni": ("NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"), "assets": ("Assets",),
            "equity": ("StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"), "ca": ("AssetsCurrent",), "cl": ("LiabilitiesCurrent",),
            "money": ("CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash"),
            "cfo": ("NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"),
            "cfi": ("NetCashProvidedByUsedInInvestingActivities", "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations"),
            "cff": ("NetCashProvidedByUsedInFinancingActivities", "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations"),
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
                at = 0 if k in LEVELS else (4 if annual else max((n for n in q if 1 <= n <= 3), default=-1)) if k in TO_DATE else span      # cash flows are year to date
                if at in q:
                    line[k] = q[at]
                    break
            else:
                line[k] = np.nan
        out.append(line)
    d = pd.DataFrame(out).sort_values(["symbol", "end", "annual", "filed"], kind="stable").drop_duplicates(["symbol", "end", "annual"])
    d["known"] = np.maximum(d.end + pd.to_timedelta(d.annual.map(LAG), unit="D"), d.filed + pd.Timedelta(days=1))
    return d.reset_index(drop=True)


SECTORS = {"staples": "100-999 2000-2399 2700-2749 2770-2799 3100-3199 3940-3989", "durables": "2500-2519 2590-2599 3630-3659 3710-3711 3714-3714 3716-3716 3750-3751 3792-3792 3900-3939 3990-3999",
           "industry": "2520-2589 2600-2699 2750-2769 3000-3099 3200-3569 3580-3629 3700-3709 3712-3713 3715-3715 3717-3749 3752-3791 3793-3799 3830-3839 3860-3899", "energy": "1200-1399 2900-2999",
           "chemicals": "2800-2829 2840-2899", "tech": "3570-3579 3660-3692 3694-3699 3810-3829 7370-7379", "telecom": "4800-4899", "utilities": "4900-4949", "shops": "5000-5999 7200-7299 7600-7699",
           "health": "2830-2839 3693-3693 3840-3859 8000-8099", "money": "6000-6999"}      # the twelve usual groups of SEC industry codes; the twelfth is everything else


def sector(sic):
    n = int(sic) if str(sic).isdigit() else 0
    return next((k for k, spans in enumerate(SECTORS.values()) if any(int(a) <= n <= int(b) for a, b in (x.split("-") for x in spans.split()))), len(SECTORS))


def log_ratio(a, b):
    with np.errstate(all="ignore"):
        return np.where((a > 0) & (b > 0), np.log(a / b), np.nan)


def figures(d):
    """For every filing the past-year sums and the numbers that do not depend on price, from that filing and earlier ones alone."""
    out = []
    for sym, g in d.groupby("symbol", sort=False):
        n, end, annual = len(g), g.end.to_numpy(), g.annual.to_numpy(bool)
        v = {c: g[c].to_numpy(float) for c in (*FLOWS, *TO_DATE, *LEVELS)}
        gap = lambda i, j: (end[i] - end[j]) / DAY                           # noqa: E731
        same = [next((p for p in range(i - 1, -1, -1) if annual[p] == annual[i] and abs(gap(i, p) - 365) <= 20), -1) for i in range(n)]
        year, quarter, last = {c: np.full(n, np.nan) for c in (*FLOWS, *TO_DATE)}, {c: np.full(n, np.nan) for c in FLOWS}, -1
        for i in range(n):
            if annual[i]:
                before = last
                last = i
                for c in year:
                    year[c][i] = v[c][i]
                three = [j for j in range(i) if not annual[j] and 0 < gap(i, j) < 300 and (before < 0 or end[j] > end[before])]
                if len(three) == 3:
                    for c in FLOWS:
                        quarter[c][i] = v[c][i] - v[c][three].sum()
                continue
            for c in FLOWS:
                quarter[c][i] = v[c][i]
            if last < 0:
                continue
            new = [j for j in range(last + 1, i + 1) if not annual[j]]
            old = [same[j] for j in new]
            need = round(gap(i, last) / 91.3)
            if 1 <= need <= 3 and len(new) == need and min(old) >= 0:
                for c in FLOWS:
                    year[c][i] = v[c][last] + v[c][new].sum() - v[c][old].sum()
                for c in TO_DATE:
                    year[c][i] = v[c][last] + v[c][i] - v[c][same[i]]
        find = lambda i, lo, hi: next((p for p in range(i - 1, -1, -1) if lo <= gap(i, p) <= hi), -1)     # noqa: E731
        ago, prev = np.array([find(i, 345, 385) for i in range(n)]), np.array([find(i, 60, 120) for i in range(n)])
        at = lambda x, k: np.where(k >= 0, x[k], np.nan)                      # noqa: E731
        above = lambda x: np.where(x > 0, x, np.nan)                          # noqa: E731
        growth, assets, sales = log_ratio(quarter["rev"], at(quarter["rev"], ago)), above(v["assets"]), above(year["rev"])
        per_quarter, unsteady = np.clip(quarter["oi"] / above(quarter["rev"]), -3, 1), np.full(n, np.nan)
        for i in range(n):                                                   # how much the quarterly margin swung over the eight filings before this one
            y = per_quarter[max(0, i - 8):i]
            y = y[np.isfinite(y)]
            if len(y) >= 4:
                unsteady[i] = y.std(ddof=1)
        out.append(pd.DataFrame(dict(
            symbol=sym, end=end, known=g.known.to_numpy(), earn=year["ni"], sales=year["rev"], oper=year["oi"], cash=year["cfo"], free=year["cfo"] + year["cfi"], book=v["equity"],
            g_quarter=growth, accel=growth - at(growth, prev), g_last=log_ratio(quarter["rev"], at(quarter["rev"], prev)),
            profit_jump=(quarter["ni"] - at(quarter["ni"], ago)) / assets, margin=np.clip(year["oi"] / sales, -3, 1), on_equity=np.clip(year["ni"] / above(v["equity"]), -3, 3),
            cash_on_assets=year["cfo"] / assets, turn=sales / assets, paper=(year["ni"] - year["cfo"]) / assets, assets_up=log_ratio(v["assets"], at(v["assets"], ago)),
            outside_money=year["cff"] / assets, spending=-year["cfi"] / assets, own=v["equity"] / assets, money=v["money"] / assets, liquid=log_ratio(v["ca"], v["cl"]), unsteady=unsteady)))
    return pd.concat(out, ignore_index=True)


def latest(f, day, names):
    """The newest filing of each name that was public on that day, dropped once its period is 230 days old."""
    k = f[(f.known <= day) & f.symbol.isin(names)].sort_values(["symbol", "end", "known"], kind="stable").drop_duplicates("symbol", keep="last").set_index("symbol")
    k = k.reindex(names)
    return k.mask(k.end < day - pd.Timedelta(days=STALE))


def table(k, cap, shares_up):
    """The 22 inputs of one date. cap: market value of each name that day."""
    x = pd.DataFrame({y: k[c] / cap for y, c in OVER_VALUE.items()})
    for c in PLAIN:
        x[c] = k[c]
    x["shares_up"] = shares_up
    return x[list(INPUTS)].to_numpy(float)


def groups(r):
    """The six groups from the ranks of the inputs: the average place of what is known, each pointed the way it should. A group with nothing known is missing."""
    out = []
    for members in GROUPS.values():
        m = [(-1 if t[0] == "-" else 1, INPUTS.index(t.lstrip("-"))) for t in members.split()]
        z = np.column_stack([sign * r[:, j] for sign, j in m])
        out.append(np.where(np.isfinite(z).any(axis=1), np.nansum(z, axis=1) / np.maximum(1, np.isfinite(z).sum(axis=1)), np.nan))
    return np.column_stack(out)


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
