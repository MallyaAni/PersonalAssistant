#!/usr/bin/env python3
"""Behind the dial proposal: how the rule of Tests #162 and #163 did lately, and how it could be held. An analysis, no verdict.

  python3 practice.py | tee practice.txt          about four minutes, only files of this repository

The rule comes unchanged from test-162/market_dial.py. Prices: test-163/world.csv.gz (Yahoo, 14 markets abroad, QQQ, TQQQ) and test-162/old-market.csv.gz.
Rules written before these tables: analysis-rules.md. All figures are after the costs of #162: 0.10% of what is traded, bills plus 1.5% a year on what is borrowed.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-162"))
import market_dial as m  # noqa: E402
from pull_world import MARKETS  # noqa: E402

ERAS = (("before 2000", "1800", "1999-12-31"), ("2000 to 2008", "2000", "2008-12-31"), ("2009 to 2017", "2009", "2017-12-31"), ("2018 to 2026", "2018", "2026-12-31"), ("2009 to 2026", "2009", "2026-12-31"))
FORMS = (("1.5 above, 0.5 below (tested)", 1.5, 0.5), ("1 above, 0.5 below (no borrowing)", 1.0, 0.5), ("1.5 above, 1 below", 1.5, 1.0))


def markets():
    raw, out = m.abroad(os.path.join(HERE, "..", "test-163", "world.csv.gz")), {}
    for n in (*MARKETS, "QQQ"):
        days, close = raw[n]
        r = np.concatenate([[0.0], close[1:] / close[:-1] - 1])
        out[n] = (days, r, m.daily_bills(days) if n == "QQQ" else np.zeros(len(r)))
    days, level, r, zero = m.old_market()
    out["old US"] = (days, r, zero)
    return out, level, dict(zip(*raw["TQQQ"]))


def owned(r, up=1.5, down=0.5, level=None, **kw):
    return m.shares(np.cumprod(1 + r) if level is None else level, up=up, down=down, **kw)


def by_period(D):
    print("1. HOW EACH FORM DID, BY PERIOD. Points a year beyond holding | beyond a steady share with the same swing | deepest fall, points deeper than holding's | markets ahead of holding")
    for name, up, down in FORMS:
        print(" ", name)
        for era, a, b in ERAS:
            row = {}
            for who in ("abroad", "QQQ"):
                v = []
                for n in (MARKETS if who == "abroad" else ("QQQ",)):
                    days, r, bills = D[n]
                    own = owned(r, up, down)
                    k = np.isfinite(own) & (days >= a) & (days <= b)
                    if k.sum() >= 5 * m.YEAR:
                        x = m.look(own[k], r[k], bills[k])
                        v.append((x["beyond_holding"], x["beyond_steady"], x["fall"] - x["fall_holding"]))
                if v:
                    v = np.array(v)
                    row[who] = f"{v[:, 0].mean():+5.1f} | {v[:, 1].mean():+5.1f} | {v[:, 2].mean():+4.0f}" + (f" | {int((v[:, 0] > 0).sum())} of {len(v)}" if who == "abroad" else "")
            print(f"    {era:13s} abroad {row.get('abroad', '-'):36s}   QQQ {row.get('QQQ', '-')}")


def by_state(D):
    print("2. WHAT FOLLOWED ABOVE AND BELOW THE AVERAGE, points a year and swing")
    for era, a, b in (ERAS[0], ERAS[1], ERAS[4]):
        for who in ("abroad", "QQQ"):
            v = []
            for n in (MARKETS if who == "abroad" else ("QQQ",)):
                days, r, _ = D[n]
                own = owned(r)
                k = np.isfinite(own) & (days >= a) & (days <= b)
                if k.sum() >= 5 * m.YEAR:
                    hi, lo = r[k & (own > 1)], r[k & (own < 1)]
                    v.append((25200 * hi.mean(), 1587 * hi.std(), 25200 * lo.mean(), 1587 * lo.std()))
            if v:
                x = np.array(v).mean(axis=0)
                print(f"    {era:13s} {who:7s} above {x[0]:+5.1f} (swing {x[1]:.0f}) | below {x[2]:+5.1f} (swing {x[3]:.0f}) | above beat below in {sum(q[0] > q[2] for q in v)} of {len(v)}")


def long_falls(r, deep=0.30, sessions=126):
    """Days between a high and the low that follows, where the market lost at least 30% and took over half a year. The next high counts after a rise of 30%."""
    a, out, falling, high, low = np.cumsum(np.log1p(r)), np.zeros(len(r), bool), False, 0, 0
    for i in range(len(a)):
        if not falling:
            high = i if a[i] > a[high] else high
            if 1 - np.exp(a[i] - a[high]) >= deep:
                falling, low = True, i
        else:
            low = i if a[i] < a[low] else low
            if np.exp(a[i] - a[low]) - 1 >= deep:
                out[high + 1:low + 1] |= low - high >= sessions
                falling, high = False, i
    if falling:
        out[high + 1:low + 1] |= low - high >= sessions
    return out


def where_it_earns(D, level):
    print("3. WHERE IT EARNS: long falls (30% and more, over half a year) and all other days, points a year beyond holding")
    rows = {}
    for n, (days, r, bills) in D.items():
        own = owned(r, level=level if n == "old US" else None)
        k = np.isfinite(own)
        edge, bad = np.log1p(m.after_cost(own[k], r[k], bills[k])) - np.log1p(r[k]), long_falls(r[k])
        rows[n] = (days[k], edge, bad)
    for title, names, a in (("all 16 markets, all years", list(D), "1800"), ("14 abroad, from 2009", list(MARKETS), "2009"), ("QQQ, from 2009", ["QQQ"], "2009")):
        v = [(bad[s].mean(), 25200 * edge[s & bad].mean() if (s & bad).any() else np.nan, 25200 * edge[s & ~bad].mean()) for n in names for days, edge, bad in [rows[n]] for s in [days >= a]]
        v = np.array(v)
        print(f"    {title:28s} in long falls {100 * v[:, 0].mean():3.0f}% of days: {np.nanmean(v[:, 1]):+5.1f} | the other days: {v[:, 2].mean():+4.1f}")
    days, r, bills = D["QQQ"]
    own = owned(r)
    k = np.isfinite(own) & (days >= "2000")
    d = m.after_cost(own[k], r[k], bills[k]) - r[k]
    stray = 1587 * d.std()
    print(f"    QQQ: the dial strays {stray:.0f}% a year from holding. A true edge of 2.4 points a year would show at t 2 after {(2 * stray / 2.4) ** 2:.0f} years")


def real_funds(D, triple):
    print("4. HOLDING IT WITH REAL FUNDS, from February 12, 2010: 75% QQQ and 25% TQQQ above, half QQQ and half bills below")
    days, r, bills = D["QQQ"]
    t = pd.Series(triple).sort_index().pct_change()
    k = days >= "2010-02-12"
    own, days, r, bills = owned(r)[k], days[k], r[k], bills[k]
    t = t.reindex(days).to_numpy()
    want = np.append(own[1:], own[-1])
    model = m.after_cost(own, r, bills)
    print(f"    QQQ alone {m.growth(r):.1f}% a year | as tested {m.growth(model):.1f}%, fall {m.fall(model):.0f}")
    for name, off in (("put right each day", 0.0), ("put right when 5 points off", 0.05), ("put right when 8 points off", 0.08), ("only at switches", 9.0)):
        Q = T = 0.0
        C, value, share, trades, before = 1.0, [], [], 0, None
        for i in range(len(days)):
            if i:
                Q, T, C = Q * (1 + r[i]), T * (1 + t[i]), C * (1 + bills[i])
            v, up = Q + T + C, want[i] > 1
            goal = (0.75, 0.25) if up else (0.5, 0.0)
            if before is None or want[i] != before or abs((T if up else Q) / v - (goal[1] if up else goal[0])) > off:
                v -= m.COST / 100 * (abs(goal[0] * v - Q) + abs(goal[1] * v - T))
                Q, T, C, trades = goal[0] * v, goal[1] * v, (1 - sum(goal)) * v, trades + 1
            before = want[i]
            value.append(v)
            share.append((Q + 3 * T) / v if up else np.nan)
        g, s = np.array(value), np.array(share)
        s = s[np.isfinite(s)]
        g = np.concatenate([[0.0], g[1:] / g[:-1] - 1])
        print(f"    {name:28s} {m.growth(g):.1f}% a year, fall {m.fall(g):.0f} | trades a year {trades / (len(days) / m.YEAR):5.1f} | owned above the average {np.quantile(s, 0.025):.2f} to {np.quantile(s, 0.975):.2f} on 95% of days, highest {s.max():.2f}")


def delayed(level, buy=1, sell=1):
    """Shares when a rise is done `buy` closes after the deciding one and a cut `sell` closes after."""
    s, out, now, due = m.above(level), np.full(len(level), np.nan), np.nan, None
    for i in range(len(level)):
        out[i] = now
        if np.isfinite(s[i]):
            want = m.UP if s[i] == 1 else m.DOWN
            if want == now:
                due = None
            elif due is None or due[1] != want:
                due = (i + (1 if np.isnan(now) else buy if want > now else sell), want)
        if due and i >= due[0]:
            now, due = due[1], None
    return out


def waiting(D, level):
    print("5. WAITING: points a year beyond holding | old US, 1885 to 1998 | 14 abroad | QQQ")
    for name, kw in (("next close, as tested", {}), ("all a day later", dict(buy=2, sell=2)), ("all five days later", dict(buy=6, sell=6)), ("every buy waits 7 sessions (guard)", dict(buy=8)), ("every sale waits 7 sessions", dict(sell=8))):
        v = {}
        for n, (days, r, bills) in D.items():
            own = delayed(level if n == "old US" else np.cumprod(1 + r), **kw)
            k = np.isfinite(own)
            v[n] = m.look(own[k], r[k], bills[k])["beyond_holding"]
        print(f"    {name:36s} {v['old US']:+.1f} | {np.mean([v[n] for n in MARKETS]):+.1f} | {v['QQQ']:+.1f}")


def after_tax(days, r, t, bills, own, short, long_, up, down):
    """Lots, oldest sold first. Up to a year: `short`. Longer: `long_`. Losses carry over, tax is paid each December, everything is sold at the end."""
    stamp = pd.to_datetime(days)
    px, lots, cash = {"Q": 1.0, "T": 1.0}, {"Q": [], "T": []}, 1.0
    gain, carry, before, value = [0.0, 0.0], [0.0, 0.0], None, 1.0

    def worth(a):
        return sum(x[0] for x in lots[a]) * px[a]

    def sell(a, money, i):
        n = money / px[a]
        while n > 1e-12 and lots[a]:
            lot = lots[a][0]
            k = min(n, lot[0])
            gain[int((stamp[i] - stamp[lot[2]]).days > 365)] += k * (px[a] * 0.999 - lot[1])
            lot[0], n = lot[0] - k, n - k
            if lot[0] < 1e-12:
                lots[a].pop(0)
        return money * 0.999

    def tax():
        s, g = gain[0] + carry[0], gain[1] + carry[1]
        if s < 0 < g:
            s, g = min(s + g, 0), max(s + g, 0)
        elif g < 0 < s:
            s, g = max(s + g, 0), min(s + g, 0)
        carry[:], gain[:] = [min(s, 0), min(g, 0)], [0.0, 0.0]
        return max(s, 0) * short + max(g, 0) * long_

    for i in range(len(days)):
        if i:
            px["Q"], px["T"], cash = px["Q"] * (1 + r[i]), px["T"] * (1 + t[i]), cash * (1 + bills[i] * (1 - short))
        want = own[min(i + 1, len(own) - 1)] > 1 if up > 1 else own[min(i + 1, len(own) - 1)] >= 1
        goal = {"Q": 1 - (up - 1) / 2 if up > 1 else up, "T": (up - 1) / 2 if up > 1 else 0.0} if want else {"Q": down, "T": 0.0}
        if i + 1 < len(days) and days[i + 1][:4] != days[i][:4]:
            cash -= tax()
        value = worth("Q") + worth("T") + cash
        off = max(abs(worth(a) / value - goal[a]) for a in "QT")
        if before is None or want != before or off > 0.08 or cash < -0.02 * value:
            for a in "QT":
                if worth(a) > goal[a] * value + 1e-9:
                    cash += sell(a, worth(a) - goal[a] * value, i)
            value = worth("Q") + worth("T") + cash
            for a in "QT":
                need = goal[a] * value - worth(a)
                if need > 1e-9:
                    lots[a].append([need * 0.999 / px[a], px[a], i])
                    cash -= need
        before = want
    for a in "QT":
        cash += sell(a, worth(a), len(days) - 1)
    return 100 * ((cash - tax()) ** (m.YEAR / len(days)) - 1)


def taxes(D, triple):
    print("6. TAXES on QQQ, % a year: tested form | no borrowing | holding, sold at the end | holding, never sold. TQQQ before 2010 is made up from QQQ and the assumed costs")
    days, r, bills = D["QQQ"]
    t = pd.Series(triple).sort_index().pct_change().reindex(days).to_numpy()
    t = np.where(np.isfinite(t), t, 3 * r - 2 * bills - 2 * m.BORROW / 100 / m.YEAR)
    for start in ("2000-01-01", "2010-02-12"):
        k = days >= start
        for name, s, g in (("none (retirement account)", 0, 0), ("24% short, 15% long", 0.24, 0.15), ("35% short, 15% long", 0.35, 0.15), ("40.8% short, 23.8% long", 0.408, 0.238)):
            full, plain = (after_tax(days[k], r[k], t[k], bills[k], owned(r, u, d)[k], s, g, u, d) for u, d in ((1.5, 0.5), (1.0, 0.5)))
            grown = np.prod(1 + r[k][1:])
            print(f"    since {start[:4]}, {name:26s} {full:5.1f} | {plain:5.1f} | {100 * ((grown - (grown - 1) * g) ** (m.YEAR / k.sum()) - 1):5.1f} | {100 * (grown ** (m.YEAR / k.sum()) - 1):5.1f}")


def behind(D, level, years=5):
    print(f"7. HOW FAR BEHIND HOLDING within {years} years of a start, share of starts (one a quarter)")
    old, sets = D["old US"], []
    sets.append(("old US, swing like QQQ's", [(old[0], 1.5 * old[1], old[2], level)], "1800", "1999"))
    sets.append(("abroad, to 2008", [(*D[n], None) for n in MARKETS], "1800", "2008-12-31"))
    sets.append(("abroad, from 2009", [(*D[n], None) for n in MARKETS], "2009", "2027"))
    sets.append(("QQQ, from 2000", [(*D["QQQ"], None)], "2000", "2027"))
    for name, group, a, b in sets:
        low, end = [], []
        for days, r, bills, lv in group:
            own = owned(r, level=lv)
            k = np.isfinite(own) & (days >= a) & (days <= b)
            rel = np.cumsum(np.log1p(m.after_cost(own[k], r[k], bills[k])) - np.log1p(r[k]))
            for i in range(0, len(rel) - years * m.YEAR, 63):
                w = rel[i:i + years * m.YEAR + 1] - rel[i]
                low.append(1 - np.exp(w.min()))
                end.append(w[-1] > 0)
        low = np.array(low)
        print(f"    {name:26s} " + ", ".join(f"{int(100 * x)}% behind: {100 * (low >= x).mean():.0f}%" for x in (0.10, 0.15, 0.20, 0.25)) + f" | ahead at the end {100 * np.mean(end):.0f}% | {len(low)} starts")


def main():
    D, level, triple = markets()
    by_period(D)
    by_state(D)
    where_it_earns(D, level)
    real_funds(D, triple)
    waiting(D, level)
    taxes(D, triple)
    behind(D, level)


if __name__ == "__main__":
    main()
