#!/usr/bin/env python3
"""Test #162: how much of the market to own. One rule, chosen on 1885 to 1998, read once on QQQ since 2000 and once on markets abroad.

  python3 market_dial.py selftest
  python3 market_dial.py old                                          the old years the rule was chosen on
  python3 market_dial.py run   --out results.json --daily daily.csv.gz        part A: QQQ, 2000 to 2026
  python3 market_dial.py world --data world.csv.gz --out world.json           part B: markets abroad (pull_world.py fetches them)
  python3 market_dial.py funds --data world.csv.gz                            do the real funds match the assumed costs?

The rule: own 1.5 of the market while it is above its 200-day average, 0.5 while it is below. A switch needs 1% beyond the average, is decided at a
close and done at the next close. The rest sits in Treasury bills, what is above 1 is borrowed. Rules and bars: ../test-162-registration.md
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DAYS, BAND, UP, DOWN = 200, 0.01, 1.5, 0.5                                   # the rule
COST, BORROW, YEAR = 0.10, 1.5, 252                                          # percent of what is traded; percent a year above bills on what is borrowed
NEAR = ((150, 0.01), (250, 0.01), (200, 0.0), (200, 0.02))                   # neighbours, so that one lucky setting cannot carry the result
COPIES, AT_LEAST, SEED = 2000, 0.975, 162
PARTS = (("2000 to 2008", "2000-01-01", "2008-12-31"), ("2009 to 2017", "2009-01-01", "2017-12-31"), ("2018 to 2026", "2018-01-01", "2026-12-31"))
BLOCKS = tuple((f"{a} to {b}", f"{a}-01-01", f"{b}-12-31") for a, b in ((1885, 1903), (1904, 1922), (1923, 1941), (1942, 1960), (1961, 1979), (1980, 1998)))


# ---------------------------------------------------------------- the rule
def above(level, days=DAYS, band=BAND):
    """1 above the average, 0 below, as before inside the band. Uses nothing after the day itself."""
    mean, out, now = pd.Series(level).rolling(days).mean().to_numpy(), np.full(len(level), np.nan), np.nan
    for i in np.where(np.isfinite(mean))[0]:
        now = 1.0 if level[i] > mean[i] * (1 + band) else 0.0 if level[i] < mean[i] * (1 - band) else float(level[i] > mean[i]) if np.isnan(now) else now
        out[i] = now
    return out


def shares(level, days=DAYS, band=BAND, up=UP, down=DOWN, wait=1):
    """What is owned while each day's return is earned: decided at a close, bought at the next one, so it earns from the day after that."""
    s = above(level, days, band)
    want = np.where(np.isnan(s), np.nan, np.where(s == 1, up, down))
    return np.concatenate([np.full(1 + wait, np.nan), want[:-(1 + wait)]])


def after_cost(own, market, bills, cost=COST, borrow=BORROW):
    """Daily return with the rest in bills, trades paid, and borrowed money at the bill rate plus a spread. Both returns are daily."""
    traded = np.abs(np.diff(np.concatenate([own[:1], own])))
    return bills + own * (market - bills) - cost / 100 * traded - np.clip(own - 1, 0, None) * borrow / 100 / YEAR


def steady(like, market, bills, borrow=BORROW):
    """The market held at one fixed share, with the same swing as `like`. Borrows when that share is above 1."""
    k = float(np.std(like - bills) / np.std(market - bills))
    return after_cost(np.full(len(market), k), market, bills, borrow=borrow), k


# ---------------------------------------------------------------- measuring
def growth(r):
    return float(100 * np.expm1(np.log1p(r).sum() * YEAR / len(r)))


def fall(r):
    g = np.cumsum(np.log1p(r))
    return float(100 * (1 - np.exp((g - np.maximum.accumulate(np.concatenate([[0.0], g]))[1:]).min())))


def sharpe(r, bills):
    return float((r - bills).mean() / np.std(r - bills) * YEAR ** 0.5)


def wrong_days(own, market, bills, copies=COPIES, seed=SEED):
    """Growth of the same shares moved to other dates: as many trades, as long in and out, no knowledge."""
    move = np.random.default_rng(seed).integers(250, len(own) - 250, copies)
    return np.array([growth(after_cost(np.roll(own, s), market, bills)) for s in move])


def look(own, market, bills):
    r = after_cost(own, market, bills)
    same, k = steady(r, market, bills)
    return {"rule": growth(r), "hold": growth(market), "beyond_holding": growth(r) - growth(market), "steady_share": k, "beyond_steady": growth(r) - growth(same),
            "fall": fall(r), "fall_holding": fall(market), "sharpe": sharpe(r, bills), "sharpe_holding": sharpe(market, bills), "owned": float(own.mean()),
            "switches": int((np.abs(np.diff(own)) > 0.01).sum()), "days": len(own)}


def verdict(level, market, bills, days, parts=PARTS, copies=COPIES, since=1):
    """Part A. since: the first of the parts in which the fall is also compared on its own."""
    own = shares(level)
    keep = np.isfinite(own) & (days >= parts[0][1]) & (days <= parts[-1][2])
    whole = look(own[keep], market[keep], bills[keep])
    each = {n: look(own[m], market[m], bills[m]) for n, a, b in parts for m in [keep & (days >= a) & (days <= b)]}
    late = keep & (days >= parts[since][1])
    near = {f"{d} days, band {100 * b:.0f}%": look(s[k], market[k], bills[k])["beyond_holding"] for d, b in NEAR for s in [shares(level, d, b)] for k in [keep & np.isfinite(s)]}
    lucky = float((wrong_days(own[keep], market[keep], bills[keep], copies) < whole["rule"]).mean())
    last, recent = each[parts[-1][0]], look(own[late], market[late], bills[late])
    bars = {"money: at least 2 points a year beyond holding": whole["beyond_holding"] >= 2.0,
            "money: ahead in two of three parts, the last one among them": sum(v["beyond_holding"] > 0 for v in each.values()) >= 2 and last["beyond_holding"] > 0,
            "not just borrowing: ahead of a steady share with the same swing, whole time and two of three parts": whole["beyond_steady"] > 0 and sum(v["beyond_steady"] > 0 for v in each.values()) >= 2,
            "not luck: above 97.5% of copies on wrong days": lucky >= AT_LEAST,
            "fall: no deeper than holding, and at most 5 points deeper since the second part": whole["fall"] <= whole["fall_holding"] and recent["fall"] <= recent["fall_holding"] + 5.0,
            "neighbours: three of four ahead of holding": sum(v > 0 for v in near.values()) >= 3}
    return {"whole": whole, "parts": each, "since_second_part": recent, "neighbours": near, "place_among_wrong_days": lucky, "bars": {k: bool(v) for k, v in bars.items()}, "pass": bool(all(bars.values()))}, own, keep


# ---------------------------------------------------------------- data
def old_market():
    d = pd.read_csv(os.path.join(HERE, "old-market.csv.gz"))
    return d.day.to_numpy(str), d.level.to_numpy(float), d.above_bills.to_numpy(float), np.zeros(len(d))


def daily_bills(days):
    b = pd.read_csv(os.path.join(HERE, "bills.csv"), index_col=0).rate
    return b.reindex([d[:7] for d in days]).ffill().to_numpy(float) / 100 / YEAR      # the last month known stands for the ones after it


def qqq():
    d = pd.read_csv(os.path.join(HERE, "qqq.csv.gz"))
    days, r = d.day.to_numpy(str), d.total.to_numpy(float)
    return days, np.cumprod(1 + r), r, daily_bills(days)


def abroad(path):
    d = pd.read_csv(path)
    return {n: (g.day.to_numpy(str), g.close.to_numpy(float)) for n, g in d.groupby("name", sort=False)}


# ---------------------------------------------------------------- commands
def line(name, v):
    print(f"  {name:16s} rule {v['rule']:6.1f}% a year, holding {v['hold']:6.1f}%, beyond {v['beyond_holding']:+5.1f} | beyond a steady {v['steady_share']:.2f} {v['beyond_steady']:+5.1f} | deepest fall "
          f"{v['fall']:3.0f}% (holding {v['fall_holding']:.0f}%) | return for risk {v['sharpe']:.2f} ({v['sharpe_holding']:.2f}) | owned {v['owned']:.2f}, {v['switches']} switches")


def old():
    days, level, market, bills = old_market()
    own = shares(level)
    keep = np.isfinite(own)
    print("Returns above Treasury bills, after costs. These are the years the rule was chosen on.")
    line("1885 to 1998", look(own[keep], market[keep], bills[keep]))
    for n, a, b in BLOCKS:
        m = keep & (days >= a) & (days <= b)
        line(n, look(own[m], market[m], bills[m]))


def run(out, daily):
    days, level, market, bills = qqq()
    v, own, keep = verdict(level, market, bills, days)
    print(f"QQQ, {days[keep][0]} to {days[keep][-1]}, after costs")
    line("whole time", v["whole"])
    for n, x in v["parts"].items():
        line(n, x)
    line("since 2009", v["since_second_part"])
    print("  neighbours beyond holding:", {k: round(x, 1) for k, x in v["neighbours"].items()})
    print(f"  above {100 * v['place_among_wrong_days']:.1f}% of {COPIES} copies on wrong days")
    for k, ok in v["bars"].items():
        print("  pass" if ok else "  MISS", k)
    print("PART A:", "PASS. Now part B." if v["pass"] else "NOT A PASS. Closed.")
    m, r, b, o = market[keep], after_cost(own[keep], market[keep], bills[keep]), bills[keep], own[keep]
    years = np.array([d[:4] for d in days[keep]])
    v["by_year"] = {y: [round(float(100 * (np.prod(1 + q[years == y]) - 1)), 1) for q in (r, m)] for y in np.unique(years)}
    v["information"] = {"costs doubled": growth(after_cost(o, m, b, cost=2 * COST)) - v["whole"]["hold"], "borrowing at bills plus 3%": growth(after_cost(o, m, b, borrow=3.0)) - v["whole"]["hold"]}
    for name, u, d in (("never borrow: 1 above, 0.5 below", 1.0, 0.5), ("never sell: 1.5 above, 1 below", 1.5, 1.0), ("1 above, nothing below", 1.0, 0.0)):
        s = shares(level, up=u, down=d)[keep]
        v["information"][name] = {k: round(x, 2) for k, x in look(s, m, b).items()}
    print("  for information:", json.dumps(v["information"], indent=1))
    print("  by year, rule and holding:", v["by_year"])
    if out:
        json.dump(v, open(out, "w"), indent=1)
    if daily:
        pd.DataFrame({"owned": o, "rule": r.round(7), "qqq": m, "bills": b.round(8)}, index=pd.Index(days[keep], name="day")).to_csv(daily, compression={"method": "gzip", "mtime": 1})


def world(path, out, copies=COPIES):
    """Part B. Price moves stand in for returns above bills: dividends and bill rates were about the same size."""
    from pull_world import MARKETS
    data, rows, moved = abroad(path), {}, []
    draw = np.random.default_rng(SEED).random(copies)
    for n in MARKETS:
        if n not in data or len(data[n][0]) < 15 * YEAR:
            print(f"  {n}: fewer than 15 years, left out")
            continue
        days, close = data[n]
        r = np.concatenate([[0.0], close[1:] / close[:-1] - 1])
        own = shares(close)
        k = np.isfinite(own)
        rows[n] = look(own[k], r[k], np.zeros(k.sum()))
        moved.append([growth(after_cost(np.roll(own[k], 250 + int(u * (k.sum() - 500))), r[k], np.zeros(k.sum()))) - rows[n]["hold"] for u in draw])
        line(f"{n} {days[0][:4]}", rows[n])
    if len(rows) < 12:
        raise SystemExit("STOP: fewer than 12 markets. No verdict. Write to Claude before going on.")
    gain, need = np.mean([v["beyond_holding"] for v in rows.values()]), int(np.ceil(0.7 * len(rows)))
    lucky = float((np.mean(moved, axis=0) < gain).mean())
    hold, same = sum(v["beyond_holding"] > 0 for v in rows.values()), sum(v["beyond_steady"] > 0 for v in rows.values())
    bars = {f"ahead of holding in {need} of {len(rows)}": hold >= need, f"ahead of a steady share with the same swing in {need} of {len(rows)}": same >= need,
            "average gain above 97.5% of copies on wrong days": lucky >= AT_LEAST}
    print(f"  ahead of holding in {hold}, of a steady share in {same}, average {gain:+.1f} points a year, above {100 * lucky:.1f}% of copies on wrong days")
    for k, ok in bars.items():
        print("  pass" if ok else "  MISS", k)
    print("PART B:", "PASS" if all(bars.values()) else "NOT A PASS. Closed.")
    if out:
        json.dump({"markets": rows, "average_gain": float(gain), "place_among_wrong_days": lucky, "bars": {k: bool(v) for k, v in bars.items()}, "pass": bool(all(bars.values()))}, open(out, "w"), indent=1)


def funds(path):
    """Checks, no verdict: Yahoo's QQQ against the frozen file, part A on Yahoo's QQQ, SPY, and 1.5 of QQQ bought as 75% QQQ and 25% TQQQ."""
    data = {n: pd.Series(c, d).pct_change().dropna() for n, (d, c) in abroad(path).items()}
    days, _, r, _ = qqq()
    mine, theirs = pd.Series(r, days), data["QQQ"]
    k = mine.index.intersection(theirs.index)
    print(f"QQQ, {len(k)} days in both: agreement {mine[k].corr(theirs[k]):.4f}, growth a year {growth(mine[k].to_numpy()):.2f}% here, {growth(theirs[k].to_numpy()):.2f}% at Yahoo")
    d = theirs.index.to_numpy(str)
    v, own, keep = verdict(np.cumprod(1 + theirs.to_numpy()), theirs.to_numpy(), daily_bills(d), d)
    print("part A on Yahoo's QQQ:", "PASS" if v["pass"] else "NOT A PASS", {n: round(x["beyond_holding"], 1) for n, x in [("whole", v["whole"]), *v["parts"].items()]})
    rule = pd.Series(after_cost(own[keep], theirs.to_numpy()[keep], daily_bills(d)[keep]), d[keep])
    s = data["SPY"].reindex(rule.index).dropna()
    print("SPY and the rule, growth a year:", {n: (round(growth(s[a:b].to_numpy()), 1), round(growth(rule[a:b].to_numpy()), 1)) for n, a, b in (("whole", "2000", "2027"), *PARTS)})
    k = theirs.index.intersection(data["TQQQ"].index)
    q, t = theirs[k].to_numpy(), data["TQQQ"][k].to_numpy()
    real, model = growth(0.75 * q + 0.25 * t), growth(after_cost(np.full(len(k), 1.5), q, daily_bills(k.to_numpy(str))))
    print(f"1.5 of QQQ since {k[0]}: real funds {real:.2f}% a year, as assumed here {model:.2f}%.", "The assumed cost is too low, tell Claude." if model > real + 0.5 else "The assumed cost is not too low.")


def selftest():
    rng = np.random.default_rng(1)
    n = 252 * 27 + 200
    days = pd.bdate_range("1999-03-15", periods=n).strftime("%Y-%m-%d").to_numpy(str)
    parts = tuple((f"part {k + 1}", f"{a}-01-01", f"{b}-12-31") for k, (a, b) in enumerate(((2000, 2008), (2009, 2017), (2018, 2026))))
    r = 0.0004 + 0.016 * rng.standard_t(5, n) / 1.29
    level = np.cumprod(1 + r)
    a = shares(level)
    other = level.copy()
    other[4000:] *= np.linspace(1, 3, n - 4000)
    assert np.array_equal(a[:4002], shares(other)[:4002], equal_nan=True), "a later price changed an earlier share"
    own, m, b = np.array([1.5, 1.5, 0.5]), np.array([0.01, -0.02, 0.03]), np.full(3, 0.0001)
    by_hand = [0.0001 + 1.5 * 0.0099 - 0.5 * 0.015 / 252, 0.0001 - 1.5 * 0.0201 - 0.5 * 0.015 / 252, 0.0001 + 0.5 * 0.0299 - 0.001]
    assert np.allclose(after_cost(own, m, b), by_hand), "costs"
    assert abs(fall(np.array([0.1, -0.5, 0.2])) - 50) < 1e-9 and abs(growth(np.full(252, 0.001)) - 100 * (1.001 ** 252 - 1)) < 1e-9
    s = above(np.concatenate([np.full(200, 100.0), [100.5, 102, 100.5, 99.5, 98, 99.5]]))
    assert s[-6:].tolist() == [0, 1, 1, 1, 0, 0], "band"
    flat = np.full(n, 0.0001)
    nothing = [verdict(np.cumprod(1 + x), x, flat, days, parts, 200)[0]["pass"] for x in (0.0005 + 0.016 * rng.standard_t(5, (60, n)) / 1.29)]
    assert sum(nothing) <= 3, f"finds something in random markets: {sum(nothing)} of 60"
    planted = []
    for _ in range(20):
        good, x = True, np.zeros(n)
        for i in range(n):
            good = good if rng.random() > 1 / 400 else not good                # good and bad times of about 400 days
            x[i] = (0.0012 if good else -0.0012) + (0.010 if good else 0.018) * rng.standard_normal()
        planted.append(verdict(np.cumprod(1 + x), x, flat, days, parts, 200)[0]["pass"])
    assert sum(planted) >= 14, f"misses a planted trend: {sum(planted)} of 20"
    print(f"self-test passed: random markets {sum(nothing)} of 60, planted trends {sum(planted)} of 20")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=("selftest", "old", "run", "world", "funds"))
    for k in ("--out", "--daily", "--data"):
        p.add_argument(k)
    a = p.parse_args()
    {"selftest": selftest, "old": old, "run": lambda: run(a.out, a.daily), "world": lambda: world(a.data, a.out), "funds": lambda: funds(a.data)}[a.what]()


if __name__ == "__main__":
    main()
