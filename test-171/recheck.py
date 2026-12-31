#!/usr/bin/env python3
"""Test #171 again with separate code: the level score and its measures on the unseen years. Nothing is taken from per_share.py, fair.py or space.py.
  python3 recheck.py --rows rows-fair [--results results.json]"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-169"))
import recheck as r  # noqa: E402  the second program of #169: prices, list, cleaning, t

NAMES = "earn_y sales_y oper_y cash_y free_y book_y g_quarter g_last profit_jump margin on_equity cash_on_assets turn paper assets_up outside_money spending own money liquid unsteady shares_up".split()


def places(prefix):
    a, b = np.load(prefix + "-1.npz"), np.load(prefix + "-2.npz")
    x = np.hstack([a["ranks"], b["ranks"]]).astype(float)
    d = pd.DataFrame(np.where(x == -128, np.nan, x / 250), columns=NAMES)
    return d.assign(i=a["i"].astype(int), name=a["name"].astype(int), size=np.where(a["size"] == -128, np.nan, a["size"] / 250.0), board=a["board"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rows", required=True)
    p.add_argument("--bars", required=True)
    p.add_argument("--results", default=os.path.join(HERE, "results.json"))
    a = p.parse_args()
    w = r.later()
    names, days = np.asarray(w["names"]).astype(str), pd.to_datetime(w["days"])
    z = np.load(a.bars)
    new, old = places(r.at("test-160", "rows-later")), places(a.rows)
    new = new[~new.board | np.isin(names[new.name], list(r.FAIR))].assign(ticker=lambda x: names[x.name], day=lambda x: days[x.i])
    old = old.assign(ticker=lambda x: z["names"].astype(str)[x.name], day=lambda x: pd.to_datetime(z["days"].astype(str))[x.i])
    both = pd.concat([old, new], ignore_index=True)
    T = json.load(open(os.path.join(HERE, "typical.json")))
    value = lambda c: np.interp(both[c].to_numpy(), np.linspace(-0.5, 0.5, 201), T[c], left=np.nan, right=np.nan)                 # noqa: E731
    both["dilution"], cash, flow = value("shares_up"), value("money"), value("cash_on_assets")
    both["per_share_growth"] = value("g_quarter") - both.dilution
    both["free"] = value("free_y")
    both["quarters_of_cash"] = np.where(np.isnan(cash) | np.isnan(flow), np.nan, np.where(flow < 0, np.minimum(-4 * cash / np.where(flow < 0, flow, -1), 40), 40))
    both["light"] = -value("spending") / value("turn")
    both["issued"] = np.where(both.dilution.isna(), np.nan, both.dilution > 0.02)
    wide = both.pivot_table(index="day", columns="ticker", values="issued", aggfunc="first", dropna=False)
    stamps = wide.index
    seldom = {}
    for day in stamps[stamps >= new.day.min()]:                              # today and seven looks back, a quarter apart, each at most a month off
        look = [wide.loc[day]]
        for q in range(1, 8):
            want = day - pd.Timedelta(days=q * 12.6 * 7.25)
            earlier = stamps[stamps < day]
            near = earlier[np.abs((earlier - want).days + ((earlier - want).seconds / 86400)).argmin()]
            look.append(wide.loc[near] if abs((near - want).total_seconds()) <= 30.6 * 86400 else pd.Series(np.nan, wide.columns))
        look = pd.concat(look, axis=1).astype(float)
        seldom[day] = -look.mean(axis=1).where(look.notna().sum(axis=1) >= 4)
    path = np.cumsum(w["log"], axis=0)
    R = pd.DataFrame(np.where(np.isfinite(w["R"]), np.clip(w["R"], -0.5, 0.5), np.nan))
    everyone = R.where(pd.DataFrame(w["on"])).mean(axis=1).fillna(0)
    beta = R.rolling(250, min_periods=150).cov(everyone).div(everyone.rolling(250, min_periods=150).var(), axis=0).to_numpy()
    known, books, first = {}, {"best": [], "worst": [], "all": []}, []
    both_new = both[both.day >= new.day.min()]
    for day, d in both_new.groupby("day"):
        i = int(np.searchsorted(days, day))
        d = d.set_index("ticker")
        d["seldom"] = seldom[day].reindex(d.index)
        d["few new shares"] = -d.dilution
        parts = d[["per_share_growth", "free", "few new shares", "quarters_of_cash", "seldom", "light"]].apply(r.rank)
        level = r.rank(parts.mean(axis=1).where(parts.notna().sum(axis=1) >= 3))
        S = {"level": level, "shares level": parts["few new shares"], "revenue level": parts["per_share_growth"], "issues seldom": parts["seldom"], "cash flow level": parts["free"]}
        swing = pd.Series(w["x"]["swing"][i][d["name"]], d.index)
        for h in (20, 60):
            if i + 1 + h < len(path):
                y = pd.Series(np.expm1(path[i + 1 + h][d["name"]] - path[i + 1][d["name"]]), d.index) / swing
                y = r.rank(r.cleaned(y, r.rank(pd.Series(beta[i][d["name"]], d.index)), r.rank(d["size"]), r.rank(swing)))
                for k, v in S.items():
                    known.setdefault((k, h), []).append(np.corrcoef(r.rank(v).fillna(0), y)[0, 1])
        o = level.dropna().sort_values(ascending=False)
        m = int(round(0.2 * len(o)))
        books["best"].append(d["name"][o.index[:m]].to_numpy())
        books["worst"].append(d["name"][o.index[-m:]].to_numpy())
        books["all"].append(d["name"][o.index].to_numpy())
        first.append(i)
    stored = json.load(open(a.results)) if os.path.exists(a.results) else None
    print("order on the unseen years, here (t)" + (" | in results.json" if stored else ""))
    for (k, h), v in known.items():
        m, t = r.t13(v)
        half = len(v) // 2
        x = stored["order"].get(f"{k}, {h}") if stored else None
        print(f"  {k:16s} {h}: {m:+.4f} ({t:+.2f}), halves {np.nanmean(v[:half]):+.3f} {np.nanmean(v[half:]):+.3f}" + (f" | {x['value']:+.4f} ({x['t']:+.2f})" if x else ""))
    grown = {}
    for side, B in books.items():
        out = []
        for t, i in enumerate(first):
            if i + 6 < len(path):
                out.append(np.mean([np.expm1(path[i + 6][b] - path[i + 1][b]).mean() for b in B[max(0, t - 11):t + 1]]))
        grown[side] = np.array(out)
    for label, x in (("best less worst fifth", grown["best"] - grown["worst"]), ("best fifth less list", grown["best"] - grown["all"])):
        m, t = r.t13(x)
        print(f"  level, books of 60 sessions, before costs: {label} {5040 * m:+.1f} points a year (t {t:+.1f})")
    if stored:
        print(f"  in results.json: best less worst {stored['money']['level, 60, all']['best less worst']:+.1f} (t {stored['money']['level, 60, all']['t']:+.1f})")


if __name__ == "__main__":
    main()
