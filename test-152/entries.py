#!/usr/bin/env python3
"""Test #152: does an entry built from several conditions beat simply buying at the open?

  python3 entries.py trades --archive DIR --letters letters.csv.gz --out DIR    counts trades, reads no return
  python3 entries.py run    --archive DIR --letters letters.csv.gz --out DIR

Daily bars of companies the system never graded. letters.csv.gz comes from Test #151.
Uses ../test-145/build_archive.py to read prices. Rules and bars: ../test-152-registration.md
"""
import argparse
import glob
import hashlib
import json
import os
import sys
import tarfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-145"))
import build_archive as b  # noqa: E402

START, FRESH, HOLD, LONG, LAG = "2010-01-04", "2014-02-03", 5, 20, 5
BAR_T, BAR_SIZE, MIN_TRADES = 2.4, 0.20, 1000
FAMILY = ("level+trend", "level+trend+reclaim", "all")          # the arms that carry a bar


# ---------------------------------------------------------------- bars
def read_ohl(archive, like):
    """Raw open, high and low, on the same sessions and columns as the close table."""
    names = ["symbol", "date", "open", "high", "low", "close", "volume", "adj"]
    parts = []
    for k in (1, 2, 3):
        with tarfile.open(f"{archive}/2015/000{k}_initial.tar.gz") as t:
            x = pd.read_csv(t.extractfile("prices.csv"), names=names, header=0, usecols=names[:5])
        parts.append(x[x.symbol.isin(like.columns)])
    for f in sorted(glob.glob(f"{archive}/201[567]/2*.tar.gz")):
        with tarfile.open(f) as t:
            m = b._member(t, "prices.csv")
        if m is not None:
            x = pd.read_csv(m, names=names, header=None, dtype=str)[names[:5]]
            parts.append(x[x.symbol.isin(like.columns)])
    d = pd.concat(parts, ignore_index=True)
    d["date"] = pd.to_datetime(d.date, format="%Y-%m-%d", errors="coerce")
    for c in ("open", "high", "low"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna().drop_duplicates(["symbol", "date"], keep="first")
    return [d.pivot(index="date", columns="symbol", values=c).reindex(index=like.index, columns=like.columns).to_numpy(float)
            for c in ("open", "high", "low")]


def lagged(x, k=1):
    out = np.full_like(x, np.nan, dtype=float)
    out[k:] = x[:-k]
    return out


def rolling(x, n, how, need):
    return getattr(pd.DataFrame(x).rolling(n, min_periods=need), how)().to_numpy()


def table(archive, letters):
    reports = b.read_reports(archive)
    P = b.read_prices(archive, set(reports.symbol))
    x = pd.read_csv(letters, usecols=["date", "ticker", "letter"], dtype=str, keep_default_na=False)
    wide = x.pivot(index="date", columns="ticker", values="letter")
    wide.index = pd.to_datetime(wide.index)
    banned = {w for line in open(f"{HERE}/../test-145/graded_names.txt") if not line.startswith("#") for w in line.split()}
    return features(P, read_ohl(archive, P["C"]), wide, banned)


def features(P, ohl, wide, banned):
    """One cell per stock and session. List, trend, market and letter use only earlier sessions."""
    index, cols, (O, H, L) = P["C"].index, P["C"].columns, ohl
    C, V, R, J = (P[k].to_numpy(float) for k in ("C", "V", "R", "J"))
    K = np.cumprod(np.nan_to_num(J, nan=1.0), axis=0)                  # puts every price on one split basis
    ck, lk, ok_, hk = C * K, L * K, O * K, H * K
    sane = (L > 0) & (L <= O * 1.0001) & (O <= H * 1.0001) & (L <= C * 1.0001) & (C <= H * 1.0001) & (H < 2 * L)
    seen = np.isfinite(R)
    listed = (lagged(C) >= b.MIN_PRICE) & (lagged(rolling(C * V, 20, "median", 15)) >= b.MIN_DOLLARS)
    listed &= lagged(rolling(seen.astype(float), 120, "sum", 120)) >= 100
    listed &= sane & np.isfinite(ck) & ~np.isin(cols, list(banned))[None, :]
    level = lagged(lk)                                                  # yesterday's low
    avg50 = rolling(ck, 50, "mean", 45)
    listed &= np.isfinite(level) & np.isfinite(lagged(avg50, 11))
    logs = np.log1p(np.clip(np.nan_to_num(R), -0.99, None))
    mid = np.nanmedian(np.where(lagged(C) >= b.MIN_PRICE, np.where(seen, logs, np.nan), np.nan), axis=1)
    mk = np.nan_to_num(mid)
    seen_logs, m2 = np.where(seen, np.clip(logs, -0.7, 0.7), 0.0), rolling(mk[:, None], 120, "var", 120)
    cross = rolling(seen_logs * mk[:, None], 120, "mean", 120) - rolling(seen_logs, 120, "mean", 120) * rolling(mk[:, None], 120, "mean", 120)
    beta = np.clip(lagged(cross / m2), 0.0, 3.0)
    market = np.exp(np.cumsum(mk))
    up_market = lagged((market > pd.Series(market).rolling(200, min_periods=190).mean().to_numpy()).astype(float)[:, None])[:, 0] == 1
    grade = pd.DataFrame(None, index=index, columns=cols, dtype=object)
    grade.loc[wide.index, wide.columns] = wide.to_numpy()
    held = pd.Series(np.arange(len(index)), index).where(index.isin(wide.index)).ffill().to_numpy()
    fresh = np.isfinite(held) & (np.arange(len(index)) - np.nan_to_num(held, nan=-99) < 20)
    letter = np.where(fresh[:, None], grade.to_numpy()[np.nan_to_num(held).astype(int)], None)
    return {"index": index, "cols": cols, "K": K, "listed": listed, "open": ok_, "level": level, "low": lk, "close": ck,
            "typical": (hk + lk + ck) / 3, "volume": V / K * K[-1], "logs": logs, "beta": np.nan_to_num(beta, nan=1.0),
            "trend": (lagged(ck) > lagged(avg50)) & (lagged(avg50) > lagged(avg50, 11)),
            "up_market": np.repeat(up_market[:, None], len(cols), 1), "grade_A": letter == "A", "has_letter": fresh}


def arms(t):
    """For each arm: which stock-days are bought, and whether at the level that day or at the next open."""
    touch = t["listed"] & (t["low"] <= t["level"])
    reclaim = touch & (t["close"] > t["level"]) & (t["close"] > t["typical"])
    usual = lagged(rolling(t["volume"], 20, "median", 15))
    busy = t["volume"] >= 1.2 * usual
    T, M, G = t["trend"], t["up_market"], t["grade_A"]
    return {"level": (touch, "level"), "level+trend": (touch & T, "level"), "level+trend+market": (touch & T & M, "level"),
            "level+trend+grade": (touch & T & G, "level"), "level+reclaim": (reclaim, "next"),
            "level+trend+reclaim": (reclaim & T, "next"), "level+trend+reclaim+volume": (reclaim & T & busy, "next"),
            "all": (reclaim & T & M & G & busy, "next"), "trend at the open": (t["listed"] & T, "open")}


def window(t, name):
    """Sessions an arm is judged on: letters start in August 2011."""
    d = np.arange(len(t["index"]))
    ok = (t["index"] >= START) & (d < len(d) - LONG - 1)
    return ok & t["has_letter"] if name in ("level+trend+grade", "all") else ok


# ---------------------------------------------------------------- returns
def outcomes(t, hold):
    """Points from the open, from the level and from the next open to the close `hold` sessions after the day.

    What the list did after the day's close, times the stock's beta, is taken out. The day itself is left as it
    was: a level is touched because the market fell first, so adjusting that part would flatter the level."""
    logs, close = t["logs"], t["close"]
    nxt = np.vstack([logs[1:], np.zeros((1, logs.shape[1]))])
    bad = (np.abs(logs) > 0.35) & (np.abs(logs + nxt) < 0.3 * np.abs(logs))       # a print the next day undoes
    fixed = np.where(bad, 0.0, logs)
    after = np.vstack([np.zeros((1, logs.shape[1]), bool), bad[:-1]])
    fixed = np.where(after, logs + np.vstack([np.zeros((1, logs.shape[1])), logs[:-1]]), fixed)
    total = np.cumsum(fixed, axis=0)
    ahead = np.full_like(total, np.nan)
    ahead[:-hold] = total[hold:] - total[:-hold]                                  # close of the day to close + hold
    fill = np.minimum(t["open"], t["level"])
    next_open = np.vstack([t["open"][1:], np.full((1, logs.shape[1]), np.nan)])
    with np.errstate(all="ignore"):
        gap = np.log(next_open / close)
        gap = np.where(np.isfinite(gap) & (np.abs(gap) < 0.5), gap, 0.0)
        parts = {"open": (np.log(close / t["open"]), ahead), "level": (np.log(close / fill), ahead), "next": (0.0, ahead - gap)}
        out = {}
        for k, (day, later) in parts.items():
            pts = 100 * (np.exp(later) - 1)
            listed = np.where(t["listed"], pts, np.nan)
            out[k] = 100 * (np.exp(day + later) - 1) - t["beta"] * np.nanmean(listed, axis=1, keepdims=True)
    return out


def corrected(x, lag=LAG):
    """Mean and t with overlapping holding periods allowed for (Newey-West)."""
    x = np.asarray(x, float)
    n, e = len(x), x - x.mean()
    s = e @ e / n + sum(2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, lag + 1))
    return float(x.mean()), float(x.mean() / np.sqrt(s / n))


def edge(t, bought, r_arm, r_base, base, days):
    """Per date: money put to work by the arm, minus the same average share of money spread over the base group."""
    share = bought[days].sum() / base[days].sum()
    n = base.sum(1)
    with np.errstate(all="ignore"):
        arm = np.where(bought, np.nan_to_num(r_arm), 0).sum(1) / n
        ref = np.where(base, np.nan_to_num(r_base), 0).sum(1) / n
    keep = days & (n >= 50)
    return pd.Series((arm - share * ref)[keep] / share, t["index"][keep]), share


def report(t, name, bought, how, res, hold=HOLD, group=None):
    days = window(t, name)
    base = t["listed"] if group is None else group
    s, share = edge(t, bought, res[how], res["next" if how == "next" else "open"], base, days)
    m, tv = corrected(s, max(LAG, hold))
    return s, {"edge": m, "t": tv, "trades": int(bought[days].sum()), "dates": int(len(s)), "share_of_list": float(share)}


def run(t):
    res5, res20, out, daily = outcomes(t, HOLD), outcomes(t, LONG), {}, {}
    A = arms(t)
    up = pd.Series(t["up_market"][:, 0], t["index"])
    groups = {"level": t["listed"], "level+reclaim": t["listed"]}
    for name, (bought, how) in A.items():
        s, r = report(t, name, bought, how, res5)
        r["seen_dates"], r["fresh_dates"] = (dict(zip(("edge", "t"), corrected(s[q]))) for q in (s.index < FRESH, s.index >= FRESH))
        r["market_up"], r["market_down"] = (float(s[up.reindex(s.index).to_numpy() == v].mean()) for v in (True, False))
        r["hold_20"] = report(t, name, bought, how, res20, LONG)[1]["edge"]
        if name != "trend at the open":
            cond = groups.get(name, t["listed"] & t["trend"] & (t["up_market"] | ("market" not in name and name != "all"))
                              & (t["grade_A"] | ("grade" not in name and name != "all")))
            r["timing_only"] = dict(zip(("edge", "t"), [report(t, name, bought, how, res5, group=cond)[1][k] for k in ("edge", "t")]))
        if name in FAMILY:
            bars = {"size": r["edge"] >= BAR_SIZE, "t": r["t"] >= BAR_T, "both_periods": min(r["seen_dates"]["edge"], r["fresh_dates"]["edge"]) > 0,
                    "both_markets": name == "all" or min(r["market_up"], r["market_down"]) > 0, "trades": r["trades"] >= MIN_TRADES}
            r["bars"], r["verdict"] = {k: bool(v) for k, v in bars.items()}, "PASS" if all(bars.values()) else "FAIL"
        out[name], daily[name] = r, s
    return out, pd.DataFrame(daily)


def fingerprint(t):
    h = hashlib.sha256()
    for name, (bought, how) in arms(t).items():
        i, j = np.nonzero(bought & window(t, name)[:, None])
        h.update(f"{name}{how}".encode() + np.c_[i, j].astype(np.int32).tobytes())
    return h.hexdigest()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("step", choices=["trades", "run"])
    for k in ("--archive", "--letters", "--out"):
        a.add_argument(k, required=True)
    a = a.parse_args()
    t = table(a.archive, a.letters)
    d = window(t, "level")
    print(f"{d.sum()} sessions {t['index'][d][0].date()} to {t['index'][d][-1].date()}, about {int(t['listed'][d].sum(1).mean())} stocks a day, "
          f"trades sha256 {fingerprint(t)}")
    for name, (bought, how) in arms(t).items():
        w = window(t, name)
        print(f"  {name:28s}{int(bought[w].sum()):9d} trades, {100 * bought[w].sum() / t['listed'][w].sum():5.1f}% of the list, bought at the {how}")
    if a.step == "run":
        out, daily = run(t)
        for k, r in out.items():
            print(f"{k:28s} edge {r['edge']:+.3f}  t {r['t']:+.2f}  seen {r['seen_dates']['edge']:+.2f} fresh {r['fresh_dates']['edge']:+.2f}  market up "
                  f"{r['market_up']:+.2f} down {r['market_down']:+.2f}  timing only {r.get('timing_only', {}).get('edge', float('nan')):+.2f} (t {r.get('timing_only', {}).get('t', float('nan')):+.2f})  "
                  f"20 sessions {r['hold_20']:+.2f}  {r.get('verdict', '')}")
        os.makedirs(a.out, exist_ok=True)
        json.dump(out, open(f"{a.out}/results.json", "w"), indent=1)
        daily.to_csv(f"{a.out}/dates.csv", float_format="%.5f")


if __name__ == "__main__":
    main()
