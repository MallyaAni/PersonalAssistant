#!/usr/bin/env python3
"""Test #145, stage 1: turn the public archive into rows for score.py.

Sources, both public:
  prices and 10-K/10-Q figures  github.com/eliangcs/pystock-data        79fd5f4
  SEC industry codes            github.com/janlukasschroeder/cik-mapping e72e075

  python3 build_archive.py signals --archive DIR --sic cik_ticker.csv --out DIR
  python3 build_archive.py rows    --archive DIR --sic cik_ticker.csv --out DIR

"signals" writes signals.csv.gz and never reads a price dated after the signal.
"rows" repeats that and adds the returns. Definitions: ../test-145-registration.md
"""
import argparse
import glob
import io
import os
import tarfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
START, STEP, LONG = "2011-08-15", 20, 60
MIN_PRICE, MIN_DOLLARS = 5.0, 20e6
LAG_DAYS = {"10-Q": 50, "10-K": 105}      # after period end; covers 99% of real filings
COLS = ("symbol end_date amend period_focus fiscal_year doc_type revenues op_income net_income "
        "eps_basic eps_diluted dividend assets cur_assets cur_liab cash equity cf_op cf_inv cf_fin").split()
SPLITS = np.array([1.25, 4 / 3, 1.5, 5 / 3, 2, 2.5, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20]
                  + [2 / 3, 0.75, 0.8] + [1 / n for n in range(2, 51)])


# ---------------------------------------------------------------- reading
def _member(tar, name):
    for m in tar.getmembers():
        if m.name == name and m.size:
            return io.BytesIO(tar.extractfile(m).read())
    return None


def read_reports(archive):
    parts = []
    files = [f"{archive}/2015/0001_initial.tar.gz"] + sorted(glob.glob(f"{archive}/201[567]/2*.tar.gz"))
    for f in files:
        with tarfile.open(f) as t:
            b = _member(t, "reports.csv")
        if b is not None:
            x = pd.read_csv(b, names=COLS, header=None, dtype=str)
            stamp = os.path.basename(f)[:8]
            x["seen"] = stamp if stamp.isdigit() and stamp.startswith("201") else ""
            parts.append(x)
    r = pd.concat(parts, ignore_index=True)
    r = r[(r.symbol != "symbol") & ~r.amend.astype(str).str.lower().eq("true")].copy()
    r["end"] = pd.to_datetime(r.end_date, format="%Y-%m-%d", errors="coerce")
    r["seen"] = pd.to_datetime(r.seen, format="%Y%m%d", errors="coerce")
    for c in ("revenues", "op_income", "net_income", "eps_basic", "assets"):
        r[c] = pd.to_numeric(r[c], errors="coerce")
    r = r[r.end.notna() & r.doc_type.isin(list(LAG_DAYS))]
    r["known"] = r.end + pd.to_timedelta(r.doc_type.map(LAG_DAYS), unit="D")
    late = r.seen.notna() & (r.seen >= r.known)
    r["known"] = r.known.where(~late, r.seen + pd.Timedelta(days=1))
    r = r.sort_values(["symbol", "end", "doc_type", "known"], kind="stable")
    return r.drop_duplicates(["symbol", "end", "doc_type"], keep="first").reset_index(drop=True)


def read_prices(archive, keep):
    """Raw close, raw volume, total daily return and split ratio, one table each."""
    names = ["symbol", "date", "open", "high", "low", "close", "volume", "adj"]
    parts = []
    for k in (1, 2, 3):
        with tarfile.open(f"{archive}/2015/000{k}_initial.tar.gz") as t:
            x = pd.read_csv(t.extractfile("prices.csv"), names=names, header=0,
                            usecols=["symbol", "date", "close", "volume", "adj"])
        parts.append(x[x.symbol.isin(keep)])
    d = pd.concat(parts, ignore_index=True)
    d = d[(d.close > 0) & (d.adj > 0)].drop_duplicates(["symbol", "date"])
    d["date"] = pd.to_datetime(d.date)
    C, A, V = (d.pivot(index="date", columns="symbol", values=c) for c in ("close", "adj", "volume"))
    ok = C.notna().sum(axis=1) >= 1000
    C, A, V = C[ok], A[ok], V[ok]
    R = A / A.ffill().shift(1) - 1
    F = A / C
    J = F / F.ffill().shift(1)
    split_later = snap(J).fillna(1.0).iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)
    V = V / split_later                       # the archive's volume is split-adjusted, its close is not
    out = {"C": [C], "V": [V], "R": [R], "J": [J]}
    last_c, last_day, factor = C.ffill().iloc[-1], C.index[-1], None
    for f in sorted(glob.glob(f"{archive}/201[567]/2*.tar.gz")):
        with tarfile.open(f) as t:
            b = _member(t, "prices.csv")
        if b is None:
            continue
        x = pd.read_csv(b, names=names, header=None, dtype=str)
        x = x[x.symbol.isin(keep)]
        for c in ("close", "volume", "adj"):
            x[c] = pd.to_numeric(x[c], errors="coerce")
        x["date"] = pd.to_datetime(x.date, format="%Y-%m-%d", errors="coerce")
        x = x[(x.close > 0) & (x.adj > 0) & x.date.notna()].drop_duplicates(["symbol", "date"])
        today = pd.to_datetime(os.path.basename(f)[:8])
        cur = x[x.date == today].set_index("symbol")
        if len(cur) < 1000:                   # a holiday, or a day the archive missed
            y = x[x.date == last_day].set_index("symbol")
            factor = (y.adj / y.close) if len(y) else None
            continue
        old = x[x.date < today].sort_values("date").drop_duplicates("symbol", keep="last").set_index("symbol")
        gap = old.date.mode().iloc[0] if len(old) >= 1000 else last_day
        if gap > last_day:                    # rebuild the session whose own file is missing or empty
            g = old[old.date == gap]
            fac = pd.Series(1.0, g.index) if factor is None else factor.reindex(g.index).fillna(1.0)
            ret = g.close / (last_c.reindex(g.index) * fac) - 1
            out["C"].append(g.close.rename(gap).to_frame().T)
            out["V"].append(g.volume.rename(gap).to_frame().T)
            ret = ret.where(ret.abs() < 0.3)  # nothing here to tell a split from a crash: leave big moves out
            out["R"].append(ret.rename(gap).to_frame().T)
            out["J"].append((1 / fac).rename(gap).to_frame().T)
            last_c = g.close.combine_first(last_c)
        both = cur.join(old[["close", "adj"]], rsuffix="_old", how="left")
        if len(old) < 1000:                   # no previous session in this file: raw closes, big moves left out
            ref = last_c.reindex(both.index)
            ref = ref.where((both.close / ref - 1).abs() < 0.3)
            both["adj_old"], both["close_old"] = ref * both.adj / both.close, ref * both.adj / both.close
        out["C"].append(cur.close.rename(today).to_frame().T)
        out["V"].append(cur.volume.rename(today).to_frame().T)
        out["R"].append((both.adj / both.adj_old - 1).rename(today).to_frame().T)
        out["J"].append(((both.adj / both.close) / (both.adj_old / both.close_old)).rename(today).to_frame().T)
        last_c, last_day, factor = cur.close.combine_first(last_c), today, None
    P = {k: pd.concat(v).sort_index().reindex(columns=C.columns).astype(float) for k, v in out.items()}
    P["J"] = snap(P["J"]).fillna(1.0)
    return correct(P, f"{HERE}/corrections.csv")


def correct(P, path):
    """Splits, spin-offs and ticker changes the archive missed. ret: 0 = leave the day out,
    close = from the closes and the split, keep = as the archive has it."""
    for x in pd.read_csv(path, parse_dates=["date"]).itertuples():
        if x.ticker not in P["C"].columns:
            continue
        c = P["C"][x.ticker]
        if x.date not in c.index or not np.isfinite(c[x.date]):
            raise SystemExit(f"correction without a price: {x.ticker} {x.date.date()}")
        P["J"].loc[x.date, x.ticker] = x.split
        if x.ret == "close":
            P["R"].loc[x.date, x.ticker] = c[x.date] * x.split / c[:x.date].dropna().iloc[-2] - 1
        elif x.ret == "0":
            P["R"].loc[x.date, x.ticker] = 0.0
    return P


def snap(J):
    """A split is a jump in the adjustment factor within 1.2% of a real split ratio."""
    x = J.to_numpy(float)
    logs = np.log(SPLITS)
    with np.errstate(all="ignore"):
        lx = np.log(x)
    big = np.isfinite(lx) & (np.abs(lx) > 0.18)
    y = np.where(np.isfinite(x), 1.0, np.nan)
    v = lx[big]
    near = np.abs(v[:, None] - logs[None, :])
    k = near.argmin(axis=1)
    y[big] = np.where(near.min(axis=1) <= 0.012, SPLITS[k], 1.0)
    return pd.DataFrame(y, J.index, J.columns)


# ---------------------------------------------------------------- company figures
def snapshots(reports, K, first):
    """One line per filing: trailing-year figures and share counts, using only that filing and older ones."""
    days = K.index
    rows = []
    for sym, g in reports.groupby("symbol", sort=False):
        if sym not in K.columns:
            continue
        g = g.reset_index(drop=True)
        end, known = g.end.to_numpy(), g.known.to_numpy()
        annual = g.doc_type.eq("10-K").to_numpy()
        val = {c: g[c].to_numpy(float) for c in ("revenues", "op_income", "net_income", "assets", "eps_basic")}
        gapd = lambda a, b: (a - b) / np.timedelta64(1, "D")
        k = K[sym].to_numpy(float)
        at = lambda d: k[max(np.searchsorted(days.to_numpy(), d, side="right") - 1, 0)]
        n, yoy, count, sgrow = (np.full(len(g), np.nan) for _ in range(4))
        for i in range(len(g)):               # log share count in split-free units, net income / EPS
            e, ni = val["eps_basic"][i], val["net_income"][i]
            if abs(e) >= 0.05 and ni / e > 0:
                a, b = np.log(ni / e / at(end[i])), np.log(ni / e / at(known[i]))
                seen = n[:i][np.isfinite(n[:i])][-3:]
                n[i] = a if not len(seen) or abs(a - np.median(seen)) <= abs(b - np.median(seen)) else b
            seen = n[:i + 1][np.isfinite(n[:i + 1])][-3:]
            count[i] = np.median(seen) if len(seen) else np.nan
            p = next((p for p in range(i) if annual[p] == annual[i] and abs(gapd(end[i], end[p]) - 365) <= 20), None)
            if p is not None and min(abs(e), abs(val["eps_basic"][p])) >= 0.10:
                began = end[p] - np.timedelta64(370 if annual[p] else 95, "D")
                if first[sym] <= pd.Timestamp(began) or first[sym] <= days[5]:
                    yoy[i] = n[i] - n[p]
            y = yoy[max(i - 2, 0):i + 1]
            y = y[np.isfinite(y)]             # middle one of the last three year-on-year changes
            if len(y) >= 2 and abs(np.median(y)) <= np.log(2):
                sgrow[i] = np.median(y)
        ttm = {c: np.full(len(g), np.nan) for c in ("revenues", "op_income", "net_income")}
        basis = np.full(len(g), np.datetime64("NaT", "ns"), dtype="datetime64[ns]")
        last_annual = [-1] * len(g)
        for i in range(len(g)):
            la = i if annual[i] else (last_annual[i - 1] if i else -1)
            last_annual[i] = la
            if annual[i]:
                for c in ttm:
                    ttm[c][i] = val[c][i]
                basis[i] = end[i]
                continue
            if la < 0:
                continue
            cur = [j for j in range(la + 1, i + 1) if not annual[j]]
            need = round(gapd(end[i], end[la]) / 91.3)
            old = [next((p for p in range(i) if not annual[p] and abs(gapd(end[j], end[p]) - 365) <= 20), None) for j in cur]
            if 1 <= need <= 3 and len(cur) == need and None not in old:
                for c in ttm:
                    ttm[c][i] = val[c][la] + val[c][cur].sum() - val[c][old].sum()
                basis[i] = end[i]
            else:                             # no clean trailing year: keep the last annual report
                for c in ttm:
                    ttm[c][i] = val[c][la]
                basis[i] = end[la]
        for i in range(len(g)):
            la = last_annual[i]
            grow = np.nan
            p = next((p for p in range(i) if abs(gapd(basis[i], basis[p]) - 365) <= 20), None) if not np.isnat(basis[i]) else None
            if p is not None and ttm["revenues"][i] > 0 and ttm["revenues"][p] > 0:
                grow = np.log(ttm["revenues"][i] / ttm["revenues"][p])
            rows.append((sym, end[i], known[i], basis[i], np.exp(count[i]), ttm["net_income"][i], ttm["revenues"][i],
                         ttm["op_income"][i], val["assets"][i], grow, sgrow[i]))
    return pd.DataFrame(rows, columns="symbol end known basis shares ni rev oi assets growth share_growth".split())


# ---------------------------------------------------------------- signals
def division(sic):
    n = int(sic[:2])
    for top, name in ((9, "A"), (14, "B"), (17, "C"), (39, "D"), (49, "E"), (51, "F"), (59, "G"), (67, "H"), (89, "I")):
        if n <= top:
            return name
    return "J"


def versus_peers(x, sic):
    """Distance from the peer median: 3-digit SIC, else 2-digit, else division, else all; ten names needed."""
    x = x.dropna()
    if len(x) < 30:
        return pd.Series(dtype=float)
    s = sic.reindex(x.index)
    mid = pd.Series(np.nan, x.index)
    for key in (s.str[:3], s.str[:2], s.map(division), pd.Series("all", x.index)):
        g = x.groupby(key)
        mid = mid.where(mid.notna(), g.transform("median").where(g.transform("size") >= 10))
    z = x - mid
    return (z / (1.4826 * z.abs().median())).clip(-5, 5)


def company_table(sic_file, symbols):
    s = pd.read_csv(sic_file, sep="|", dtype=str).drop_duplicates("Ticker").set_index("Ticker").reindex(symbols)
    code = s.SIC.where(s.SIC.astype(str).str.fullmatch(r"\d{3,4}"), "9999").fillna("9999").str.zfill(4)
    return pd.DataFrame({"sic": code, "firm": s.CIK.fillna(pd.Series(symbols, symbols))})


def signals_at(i, P, L, m, snaps, firms, banned):
    """Everything known at the close of session i-1, for names that trade at session i."""
    day, C = P["C"].index[i - 1], P["C"]
    price = C.iloc[i - 1]
    dollars = (C.iloc[i - 20:i] * P["V"].iloc[i - 20:i]).median()
    lr, mk = L.iloc[i - 120:i], m.iloc[i - 120:i]
    enough = (lr.notna().sum() >= 100) & (lr.iloc[-60:].notna().sum() >= 50)
    u = price.index[(price >= MIN_PRICE) & (dollars >= MIN_DOLLARS) & enough & C.iloc[i].notna()]
    s = snaps[(snaps.known <= day) & snaps.symbol.isin(u)].sort_values(["symbol", "end", "known"], kind="stable")
    s = s.drop_duplicates("symbol", keep="last").set_index("symbol")
    s = s[(s.end >= day - pd.Timedelta(days=230)) & ~s.index.isin(banned)]
    d = pd.DataFrame({"price": price, "dollars": dollars}).reindex(s.index).join(firms)
    d = d.sort_values("dollars", ascending=False).drop_duplicates("firm").sort_index()
    s = s.reindex(d.index)
    lr = lr[d.index]
    d["beta"] = lr.sub(lr.mean()).mul(mk - mk.mean(), axis=0).mean() / ((mk - mk.mean()) ** 2).mean()
    d["vol"] = lr.iloc[-60:].std()
    past = L.iloc[max(i - 252, 0):i - 21][d.index]
    d["mom"] = past.sum().where(past.notna().sum() >= 200)
    cap = s.shares * P["K"].iloc[i - 1].reindex(d.index) * d.price
    cap = cap.where((cap / d.dollars).between(5, 20000))
    d["size"] = np.log(cap)
    fresh = s.basis >= day - pd.Timedelta(days=460)
    ni, rev = s.ni.where(fresh), s.rev.where(fresh)
    ep = (ni / cap).where(lambda x: x.abs() <= 1)
    sp = (rev / cap).where(rev > 0)
    v_profit = versus_peers(np.log(ep.where(ep > 0)), d.sic)
    v_sales = versus_peers(np.log(sp), d.sic)
    d["value"] = v_profit.reindex(d.index).where(ep > 0, v_sales.reindex(d.index).where(ep <= 0))
    d["share_growth"] = s.share_growth
    real = ~d.sic.str[:1].eq("6")
    d["profit"] = versus_peers((s.oi / s.assets).where(fresh & real & (s.assets > 0)), d.sic).reindex(d.index)
    d["growth"] = versus_peers(s.growth.where(fresh & real), d.sic).reindex(d.index)
    return d


def prepare(P, reports, sic_file):
    P["K"] = P["J"].cumprod()
    L = np.log1p(P["R"]).clip(-0.7, 0.7).where(P["C"].notna())
    m = L.where(P["C"] >= MIN_PRICE).median(axis=1)
    words = [w for line in open(f"{HERE}/graded_names.txt") if not line.startswith("#") for w in line.split()]
    first = P["C"].apply(lambda c: c.first_valid_index())
    return P, L, m, snapshots(reports, P["K"], first), company_table(sic_file, list(P["C"].columns)), set(words)


def grid(index):
    first = index.searchsorted(pd.Timestamp(START))
    return list(range(first, len(index) - STEP, STEP))


def all_signals(P, L, m, snaps, firms, banned):
    out = []
    for i in grid(P["C"].index):
        d = signals_at(i, P, L, m, snaps, firms, banned)
        d.insert(0, "date", P["C"].index[i].date().isoformat())
        out.append(d.rename_axis("ticker").reset_index())
    return pd.concat(out, ignore_index=True)


# ---------------------------------------------------------------- returns
def add_returns(rows, P):
    """Close of the signal session to the close 20 and 60 sessions later, dividends included."""
    lr = np.log1p(P["R"].clip(lower=-0.99))
    nxt = lr.shift(-1)
    bad = (lr.abs() > 0.35) & ((lr + nxt).abs() < 0.3 * lr.abs())     # a bad print that the next day undoes
    fixed = lr.mask(bad, 0.0)
    fixed = fixed.where(~bad.shift(1, fill_value=False), lr + lr.shift(1)).fillna(0.0)
    total, index = fixed.cumsum(), P["C"].index
    last = P["C"].apply(lambda c: c.last_valid_index())
    at = {d.date().isoformat(): k for k, d in enumerate(index)}
    for h, name in ((STEP, "ret20"), (LONG, "ret60")):
        got = {}
        for day, g in rows.groupby("date"):
            i = at[day]
            if i + h < len(index):
                got[day] = np.exp(total.iloc[i + h] - total.iloc[i]) - 1
        rows[name] = [got[d][t] if d in got else np.nan for d, t in zip(rows.date, rows.ticker)]
    ends = {d: index[min(i + STEP, len(index) - 1)] for d, i in at.items()}
    rows["vanished"] = [int(last[t] < ends[d]) for d, t in zip(rows.date, rows.ticker)]
    return rows


def main():
    a = argparse.ArgumentParser()
    a.add_argument("step", choices=["signals", "rows"])
    for k in ("--archive", "--sic", "--out"):
        a.add_argument(k, required=True)
    a = a.parse_args()
    reports = read_reports(a.archive)
    P = read_prices(a.archive, set(reports.symbol))
    world = prepare(P, reports, a.sic)
    rows = all_signals(*world)
    os.makedirs(a.out, exist_ok=True)
    if a.step == "rows":
        rows = add_returns(rows, P)
    path = f"{a.out}/{a.step}.csv.gz"
    rows.to_csv(path, index=False, float_format="%.6g", compression={"method": "gzip", "mtime": 0})
    count = rows.groupby("date")[["value", "share_growth", "profit", "growth"]].count()
    print(f"{path}: {len(rows)} rows, {rows.date.nunique()} dates {rows.date.min()} to {rows.date.max()}, "
          f"{rows.ticker.nunique()} companies")
    print("names a date, lowest and average:", {c: (int(count[c].min()), int(count[c].mean())) for c in count})


if __name__ == "__main__":
    main()
