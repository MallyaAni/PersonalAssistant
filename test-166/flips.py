#!/usr/bin/env python3
"""Test #166: when a company's value score crosses the 70% line and its value vote flips, does the price follow? Rules and bars: ../test-166-registration.md

  python3 flips.py selftest
  python3 flips.py events --value value-old.npz --bars bars.npz   who flipped and when, daily 2011 to 2017 and weekly 2017 to 2026. Reads no return after a flip. Writes events-*.csv.gz here
  python3 flips.py run    --value value-old.npz --bars bars.npz --out DIR         the verdict, once. Stops if the flips are not the locked ones
  python3 flips.py after  --value value-old.npz --bars bars.npz --out DIR         looked at after the verdict, no bar: votes that held, with the control matched on the day that is known
  python3 flips.py later  --value value-later.npz --out DIR        Buddy, if his files of #160 are still there: daily flips of 2017 to 2026
  python3 flips.py board  --value board-value-daily.csv --out DIR  Buddy: the board's companies in 2026 (columns date, ticker, value_pct). Shown only, the formula was tuned on them

value-old.npz: panel.py. bars.npz: ../test-165/free_check.py bars. The weekly votes, the later returns and QQQ are in the repository.
"""
import argparse
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("test-160", "test-158", "test-155", "test-145")]
import grade_model as gm  # noqa: E402
import pick_model as pm  # noqa: E402

LINE, NEAR, QUIET, ALIKE = 70.0, 5.0, 10, 10                                 # the vote's line; "small" crossings; sessions without another flip; companies in the same-move control
HORIZONS, COST = (1, 3, 5, 10, 20), 0.20                                     # sessions; one purchase and one sale
T_LEAD, T_AGAIN, T_SPLIT, LUCK = 2.58, 2.0, 1.65, 0.975                      # 2.58: 5% shared by five horizons
KINDS = ("flip", "every crossing", "held three sessions", "small", "large", "letter", "price alone", "new figures")
at = lambda *p: os.path.join(HERE, "..", *p)                                 # noqa: E731


# ---------------------------------------------------------------- worlds
def old_world(bars):
    z = np.load(bars)
    w = gm.bare(pm.world({k: z[k] for k in z.files}, pm.vix_series(at("test-160", "vix.csv"), z["days"].astype(str))))
    return w


def later_world():
    return gm.later_world(at("test-153", "later-prices.npz"), at("test-160", "board-returns.npz"), at("test-160", "vix.csv"))


def fund(days):
    """QQQ with dividends, daily."""
    q = pd.read_csv(at("test-162", "qqq.csv.gz")).set_index("day").total
    return np.log1p(q.reindex(days).fillna(0).to_numpy(float))


# ---------------------------------------------------------------- who flips, and when
def letter_a(value, fund_vote):
    """In A by the live weights without tone and rotation (#151): 3 for value, 1 for fundamentals, scaled by 4.5 / 5.5, and 2 votes needed."""
    return (3 * value + fund_vote) * 4.5 / 5.5 >= 2


def crossings(P, F, E):
    """P: value percentile by session and company, not a number when off the list. F: fundamentals vote. E: quarter of the figures.
    Every row: session, company, side (+1 the vote turns up, -1 it turns off), and which kinds it belongs to."""
    T = len(P)
    known = np.isfinite(P)
    above = known & (P >= LINE)
    both = np.zeros_like(known)
    both[1:] = known[1:] & known[:-1]
    side = np.zeros(P.shape, "int8")
    side[1:] = np.where(both[1:], above[1:].astype("int8") - above[:-1].astype("int8"), 0)
    moved = np.vstack([np.zeros((1, P.shape[1])), np.cumsum(side != 0, axis=0)])
    seen = np.vstack([np.zeros((1, P.shape[1])), np.cumsum(known, axis=0)])
    rows = []
    for t in range(QUIET, T):
        for n in np.where(side[t] != 0)[0]:
            s = int(side[t, n])
            quiet = moved[t, n] == moved[t - QUIET, n] and seen[t, n] - seen[t - QUIET, n] >= QUIET - 2
            small = abs(P[t, n] - LINE) <= NEAR and abs(P[t - 1, n] - LINE) <= NEAR
            same = E[t, n] == E[t - 1, n]
            before, now = letter_a(int(above[t - 1, n]) if above[t - 1, n] else 0, F[t - 1, n]), letter_a(1 if above[t, n] else 0, F[t, n])
            held = quiet and t + 2 < T and known[t + 1, n] and known[t + 2, n] and above[t + 1, n] == above[t, n] == above[t + 2, n]
            rows.append((t, n, s, quiet, True, held, quiet and small, quiet and not small, quiet and before != now and F[t, n] == F[t - 1, n], quiet and same, quiet and not same))
    return pd.DataFrame(rows, columns=["t", "n", "side", *KINDS])


def weekly(rows):
    """The same from the weekly votes of #160: a flip is a vote that differs from the one a week earlier. The percentile itself was not kept there."""
    d = pd.DataFrame({k: rows[k] for k in ("i", "name", "value_vote", "fund_vote")})[~rows["board"]]
    dates = np.unique(d.i)
    v, f = (d.pivot(index="i", columns="name", values=k).reindex(dates) for k in ("value_vote", "fund_vote"))
    p, g = v.shift(1), f.shift(1)
    out = []
    for s, m in ((1, (v == 1) & (p < 1)), (-1, (v < 1) & (p == 1))):
        m &= v.notna() & p.notna()
        for t, n in zip(*np.where(m.to_numpy())):
            a, b = letter_a(int(p.iat[t, n] == 1), g.iat[t, n]), letter_a(int(v.iat[t, n] == 1), f.iat[t, n])
            out.append((int(dates[t]), int(v.columns[n]), s, True, bool(a != b and f.iat[t, n] == g.iat[t, n])))
    listed = {int(t): v.columns[v.loc[t].notna() & p.loc[t].notna()].to_numpy() for t in dates[1:]}
    return pd.DataFrame(out, columns=["t", "n", "side", "flip", "letter"]).sort_values(["t", "n"]).reset_index(drop=True), listed


# ---------------------------------------------------------------- what followed
class Sample:
    """One stretch of days: events, the list of each day, and the controls. Everything a control uses is known at the close of the flip."""

    def __init__(self, w, events, listed, P=None, opens=None, crossed=None):
        self.w, self.e, self.listed, self.P, self.opens = w, events.reset_index(drop=True), listed, P, opens
        self.path, self.q = np.cumsum(w["log"], axis=0), np.cumsum(fund(w["days"]))
        self.T = len(self.path)
        flipped = np.zeros(self.path.shape, bool)
        crossed = events if crossed is None else crossed
        flipped[crossed.t, crossed.n] = True
        count = np.vstack([np.zeros((1, flipped.shape[1])), np.cumsum(flipped, axis=0)])
        self.recent = lambda t: count[t + 1] - count[max(0, t + 1 - QUIET)] > 0
        self.alike, self.near = [], []
        for t, g in self.e.groupby("t", sort=True):
            names = listed[t]
            x = np.column_stack([w["log"][t, names], self.path[t, names] - self.path[max(t - 5, 0), names], w["x"]["swing"][t, names]])
            r = (np.argsort(np.argsort(np.nan_to_num(x, nan=np.nanmedian(x, axis=0)), axis=0, kind="stable"), axis=0) + 0.5) / len(names)
            free = ~self.recent(t)[names]
            if P is not None:
                free &= np.abs(P[t, names] - LINE) > NEAR
            for k, n, s in zip(g.index, g.n, g.side):
                d = ((r - r[np.where(names == n)[0][0]]) ** 2).sum(axis=1)
                d[~free | (names == n)] = np.inf
                self.alike.append((k, names[np.argsort(d, kind="stable")[:ALIKE]]))
                if P is not None:                                            # close to the line on the same side, and staying there
                    lo, hi = (LINE - NEAR, LINE) if s > 0 else (LINE, LINE + NEAR)
                    a, b = P[t, names], P[t - 1, names]
                    self.near.append((k, names[(a >= lo) & (a < hi) & (b >= lo) & (b < hi) & (names != n)]))
        self.alike, self.near = dict(self.alike), dict(self.near)

    def after(self, t, names, h, entry="next close"):
        """Return in percent over h sessions. Bought one session after the flip was known, at the flip's own close (not possible, shown only), or at the next open."""
        a = t + 1 if entry == "next close" else t
        b = a + h
        if b >= self.T:
            return np.full(len(names), np.nan)
        x = self.path[b, names] - self.path[a, names]
        if entry == "next open":
            x = x - self.w["log"][t + 1, names] + np.log(self.opens[t + 1, names])        # the first session from its open on
        return 100 * np.expm1(np.clip(x, -5, 3))

    def table(self, kind, h, entry="next close", keep=None):
        """One line per event: what the company did, the list, its same-move companies, those staying close to the line, and QQQ."""
        e = self.e[self.e[kind]] if keep is None else self.e[self.e[kind] & keep(self.e)]
        out = []
        for t, g in e.groupby("t", sort=True):
            shift = 2 if kind == "held three sessions" else 0                # known two sessions later
            u = t + shift
            if u + 1 + h >= self.T:
                continue
            if entry == "next open" and not np.isfinite(self.opens[u + 1, g.n]).all():
                g = g[np.isfinite(self.opens[u + 1, g.n])]
            base = np.nanmean(self.after(u, self.listed[t], h, entry))
            a = u + 1 if entry == "next close" else u
            own = self.after(u, g.n.to_numpy(), h, entry)
            q = 100 * np.expm1(self.q[a + h] - self.q[a])
            for k, n, s, x in zip(g.index, g.n, g.side, own):
                near = self.near.get(k)
                out.append((u, n, s, x, base, np.nanmean(self.after(u, self.alike[k], h, entry)), np.nanmean(self.after(u, near, h, entry)) if near is not None and len(near) else np.nan, q))
        return pd.DataFrame(out, columns=["t", "n", "side", "own", "list", "alike", "near", "qqq"]).dropna(subset=["own"])


def steady(t, u, lag):
    """Standard error of a sum of daily parts u at sessions t, allowing for windows that overlap up to `lag` sessions."""
    s = pd.Series(u).groupby(np.asarray(t)).sum()
    full = np.zeros(int(s.index.max() - s.index.min()) + 1)
    full[(s.index - s.index.min()).to_numpy()] = s.to_numpy()
    v = (full ** 2).sum() + 2 * sum((1 - k / (lag + 1)) * (full[k:] * full[:-k]).sum() for k in range(1, min(lag, len(full) - 1) + 1))
    return np.sqrt(max(v, (full ** 2).sum() * 0.25))


def average(d, against, h, cost=0.0):
    x = (d.own - d[against]).to_numpy(float)
    ok = np.isfinite(x)
    x, t = x[ok], d.t.to_numpy()[ok]
    if len(x) < 10:
        return (float("nan"), float("nan"), int(len(x)))
    return (float(x.mean() - cost), float((x.mean() - cost) / steady(t, (x - x.mean()) / len(x), h + 1)), int(len(x)))


def spread(d, against, h):
    """Up-flips less down-flips, each against its own control: the plain question whether the flip points the right way."""
    x, s, t = (d.own - d[against]).to_numpy(float), d.side.to_numpy(), d.t.to_numpy()
    ok = np.isfinite(x)
    x, s, t = x[ok], s[ok], t[ok]
    a, b = x[s > 0], x[s < 0]
    if min(len(a), len(b)) < 10:
        return (float("nan"), float("nan"), int(len(a)), int(len(b)))
    m = a.mean() - b.mean()
    u = np.where(s > 0, (x - a.mean()) / len(a), -(x - b.mean()) / len(b))
    return (float(m), float(m / steady(t, u, h + 1)), int(len(a)), int(len(b)))


def shifted(S, kind, h, draws=500, seed=166):
    """The same companies and the same number of flips on other days: every company's flips are moved together by 21 to 250 sessions."""
    e = S.e[S.e[kind]]
    on = np.zeros(S.path.shape, bool)
    for t, n in S.listed.items():
        on[t, n] = True
    days = np.array(sorted(S.listed))
    days = days[days + 1 + h < S.T]
    ex = np.full(S.path.shape, np.nan)
    for t in days:
        x = S.after(t, S.listed[t], h)
        ex[t, S.listed[t]] = x - np.nanmean(x)
    step = int(np.median(np.diff(days)))
    t, n, s = e.t.to_numpy(), e.n.to_numpy(), e.side.to_numpy()
    ok = t + 1 + h < S.T
    t, n, s = t[ok], n[ok], s[ok]
    real = np.nanmean(ex[t, n][s > 0]) - np.nanmean(ex[t, n][s < 0])
    r, out = np.random.default_rng([seed, h]), []
    for _ in range(draws):
        move = r.integers(max(1, 21 // step), 250 // step, S.path.shape[1]) * step * r.choice([-1, 1], S.path.shape[1])
        u = t + move[n]
        good = (u >= days[0]) & (u <= days[-1])
        x = np.where(good, ex[np.clip(u, 0, S.T - 1), n], np.nan)
        out.append(np.nanmean(x[s > 0]) - np.nanmean(x[s < 0]))
    return float(np.mean(real > np.array(out))), float(np.std(out))


# ---------------------------------------------------------------- the judgement
def judge(S, name, kinds=("flip",), keep=None, luck=0, market=True):
    """All horizons for one stretch of days."""
    out = {}
    for kind in kinds:
        for h in HORIZONS:
            d = S.table(kind, h, keep=keep)
            up = d[d.side > 0]
            v = {"up_less_down": spread(d, "alike", h), "up_less_down_vs_list": spread(d, "list", h), "up_vs_same_move": average(up, "alike", h), "down_vs_same_move": average(d[d.side < 0], "alike", h),
                 "up_after_cost_vs_list": average(up, "list", h, COST), "up_after_cost_vs_qqq": average(up, "qqq", h, COST), "up_vs_near_line": average(up, "near", h), "dates": int(d.t.nunique())}
            if kind == "flip" and len(d) > 60:
                mid = np.median(d.t.unique())
                v["halves"] = [spread(d[d.t <= mid], "alike", h)[:2], spread(d[d.t > mid], "alike", h)[:2]]
                if market:
                    m = S.w["market"][d.t.to_numpy()]                        # not known in the first weeks of 2017: those flips are in neither part
                    v["market_above_and_below_its_200_days"] = [spread(d[m > 0], "alike", h)[:2], spread(d[m <= 0], "alike", h)[:2]]
                if luck:
                    v["above_share_of_shifted_dates"], v["shifted_spread"] = shifted(S, kind, h, luck)
            out[f"{kind}|{h}"] = v
    return {"name": name, **out}


def clean_bars(v):
    """The first four bars of one horizon on the daily years."""
    a = v["up_less_down"]
    return {"leads: up less down against same-move companies, t 2.58": a[1] >= T_LEAD, "same direction in both halves": min(x[0] for x in v["halves"]) > 0,
            "same direction above and below the 200-day average": min(x[0] for x in v["market_above_and_below_its_200_days"]) > 0, "above 97.5% of shifted dates": v["above_share_of_shifted_dates"] >= LUCK,
            "beats companies that stayed close to the line": v["up_vs_near_line"][0] > 0}


def verdict(daily, weeks, tune, last):
    out = {}
    for h in HORIZONS:
        a, b, c, d = (x[f"flip|{h}"] for x in (daily, weeks, tune, last))
        lead = clean_bars(a) | {"again on 2017 to 2025, t 2.0": b["up_less_down"][1] >= T_AGAIN, "right direction in January to September 2026": c["up_less_down"][0] > 0, "right direction from October 2026": d["up_less_down"][0] > 0}
        money = {"pays after costs against the list, daily years": a["up_after_cost_vs_list"][0] > 0, "pays after costs against the list, 2017 to 2025": b["up_after_cost_vs_list"][0] > 0,
                 "pays after costs against the list, from October 2026": d["up_after_cost_vs_list"][0] > 0, "pays after costs against QQQ, 2017 to 2025": b["up_after_cost_vs_qqq"][0] > 0}
        out[h] = {"lead": {k: bool(x) for k, x in lead.items()}, "money": {k: bool(x) for k, x in money.items()}, "leads": all(lead.values()), "pass": all(lead.values()) and all(money.values())}
    ts = {h: tune[f"flip|{h}"]["up_less_down"][1] for h in HORIZONS}
    pick = max(ts, key=ts.get)
    chosen = pick if tune[f"flip|{pick}"]["up_less_down"][0] > 0 else None
    x = last[f"flip|{chosen}"] if chosen else None
    split = {"chosen_on_january_to_september": chosen, "passes_from_october": bool(x and x["up_less_down"][1] >= T_SPLIT and x["up_after_cost_vs_list"][0] > 0)}
    return {"by_horizon": out, "2026_split": split, "PASS": any(v["pass"] for v in out.values()), "LEADS_BUT_DOES_NOT_PAY": any(v["leads"] and not v["pass"] for v in out.values())}


def show(j, kinds=("flip",)):
    print(f"== {j['name']}")
    for kind in kinds:
        for h in HORIZONS:
            v = j.get(f"{kind}|{h}")
            if v is None:
                continue
            a = v["up_less_down"]
            f = lambda x: f"{x[0]:+.2f} (t {x[1]:+.1f})"                     # noqa: E731
            print(f"  {kind:20s} {h:2d} sessions | n {a[2]} up, {a[3]} down | up less down {f(a)} | up {f(v['up_vs_same_move'])}, down {f(v['down_vs_same_move'])} | bought on an up-flip, after costs: against the list "
                  f"{f(v['up_after_cost_vs_list'])}, against QQQ {f(v['up_after_cost_vs_qqq'])}" + (f" | against near-line {f(v['up_vs_near_line'])}" if np.isfinite(v["up_vs_near_line"][0]) else "") +
                  (f" | halves {v['halves'][0][0]:+.2f} / {v['halves'][1][0]:+.2f}" if "halves" in v else "") + (f" | market above {v['market_above_and_below_its_200_days'][0][0]:+.2f}, below {v['market_above_and_below_its_200_days'][1][0]:+.2f}" if "market_above_and_below_its_200_days" in v else "") +
                  (f" | above {v['above_share_of_shifted_dates']:.1%} of shifted dates" if "above_share_of_shifted_dates" in v else ""), flush=True)


# ---------------------------------------------------------------- commands
def load_old(value, bars):
    """Daily percentiles, moved onto the price file's companies. The price file only says whether there was a price that day and how much the stock usually swings."""
    z = np.load(value)
    P, F, E, names, days = z["value"].astype(float), z["fund"], z["quarter"], z["names"].astype(str), z["days"].astype(str)
    w = old_world(bars)
    assert (w["days"] == days).all()
    at_name = {n: k for k, n in enumerate(w["names"])}
    k = np.array([at_name.get(n, -1) for n in names])
    out = []
    for x, fill in ((P, np.nan), (F, -9), (E, 0)):
        y = np.full(w["log"].shape, fill, x.dtype)
        y[:, k[k >= 0]] = x[:, k >= 0]
        out.append(y)
    P, F, E = out
    P[~(np.isfinite(w["x"]["swing"]) & np.isfinite(w["R"]))] = np.nan       # needs a price that day and a swing for the control
    return P, F, E, w["names"], days, w


def on_list(P):
    return {t: np.where(np.isfinite(P[t]))[0] for t in np.where(np.isfinite(P).sum(axis=1) >= 100)[0]}


def digest(e):
    return hashlib.sha256(e.to_csv(index=False).encode()).hexdigest()[:16]


def daily_events(P, F, E):
    listed = on_list(P)
    e = crossings(P, F, E)
    return e[[t in listed for t in e.t]].reset_index(drop=True), listed


def cmd_events(x):
    P, F, E, names, days, _ = load_old(x.value, x.bars)
    e, listed = daily_events(P, F, E)
    w, _ = weekly(gm.load_rows(at("test-160", "rows-later")))
    z = np.load(at("test-153", "later-prices.npz"))
    locked = {"events-daily": digest(e), "events-weekly": digest(w)}
    json.dump(locked, open(os.path.join(HERE, "locked.json"), "w"), indent=1)
    for name, d, day, who in (("daily", e, days, names), ("weekly", w, z["dates"].astype(str), z["names"].astype(str))):
        d.assign(day=day[d.t], ticker=who[d.n]).to_csv(os.path.join(HERE, f"events-{name}.csv.gz"), index=False, compression={"method": "gzip", "mtime": 0})
    f = e[e.flip]
    nxt = e.sort_values(["n", "t"]).groupby("n").t.diff(-1).abs()
    print(f"daily, {days[e.t.min()]} to {days[e.t.max()]}, {len(listed)} sessions, {int(np.median([len(v) for v in listed.values()]))} companies a day: {len(e)} crossings, "
          f"{(nxt <= 5).mean():.0%} of them undone within five sessions; {len(f)} flips after ten quiet sessions, {int((f.side > 0).sum())} up and {int((f.side < 0).sum())} down")
    print("of the flips:", {k: int(f[k].sum()) for k in KINDS[2:]})
    day = z["dates"].astype(str)[w.t]
    part = np.where(day < "2026-01-01", "2017 to 2025", np.where(day < "2026-10-01", "January to September 2026", "from October 2026"))
    print("weekly:", w.groupby([part, "side"]).size().unstack().rename(columns={1: "up", -1: "down"}).to_dict("index"))
    print("digests", locked)


def cmd_run(x):
    P, F, E, _, days, w = load_old(x.value, x.bars)
    e, listed = daily_events(P, F, E)
    ew, lw = weekly(gm.load_rows(at("test-160", "rows-later")))
    if {"events-daily": digest(e), "events-weekly": digest(ew)} != json.load(open(os.path.join(HERE, "locked.json"))):
        raise SystemExit("STOP: these are not the locked flips. No return was read.")
    opens = None
    if x.opens:                                                              # raw open and close of the same session
        o = np.load(x.opens)
        opens = o["c"].astype(float) / o["o"].astype(float)
        opens = np.where((opens > 0.4) & (opens < 2.5), opens, np.nan)
    S = Sample(w, e, listed, P, opens)
    out = {"daily": judge(S, "daily flips of never-graded companies, August 2011 to February 2017", KINDS, luck=500)}
    show(out["daily"], KINDS)
    out["entry"] = {}
    for entry in ("own close", *(("next open",) if opens is not None else ())):
        for h in HORIZONS:
            d = S.table("flip", h, entry)
            out["entry"][f"{entry}|{h}"] = {"up_less_down": spread(d, "alike", h), "up_after_cost_vs_list": average(d[d.side > 0], "list", h, COST)}
        print(f"  bought at the {entry}" + (" (not possible, shown only)" if entry == "own close" else "") + ":", {h: f"{v[0]:+.2f} (t {v[1]:+.1f})" for h in HORIZONS for v in [out["entry"][f"{entry}|{h}"]["up_less_down"]]})
    v = later_world()
    L, day = Sample(v, ew, lw), v["days"]
    ew = L.e
    for key, name, a, b in (("weeks", "weekly flips of never-graded companies, April 2017 to December 2025", "2017-01-01", "2025-12-31"), ("tune", "the same, January to September 2026", "2026-01-01", "2026-09-30"),
                            ("last", "the same, October 1 to November 24, 2026", "2026-10-01", "2026-12-31")):
        out[key] = judge(L, name, ("flip", "letter"), keep=lambda e, a=a, b=b: (day[e.t] >= a) & (day[e.t] <= b), market=key == "weeks")
        show(out[key], ("flip", "letter"))
    out["verdict"] = verdict(out["daily"], out["weeks"], out["tune"], out["last"])
    print("==", json.dumps(out["verdict"], indent=1))
    json.dump(out, open(f"{x.out}/results.json", "w"), indent=1)


def cmd_after(x):
    """The version that holds three sessions had the best figures of the forty shown without a bar. In the main run its control was matched on the day of the flip, two sessions too early.
    Here it is matched on the day the held flip is known. And the same idea on the later years: a vote that is still there a week after it flipped."""
    P, F, E, _, _, w = load_old(x.value, x.bars)
    e, listed = daily_events(P, F, E)
    h = e[e["held three sessions"]].assign(t=lambda d: d.t + 2, flip=True)
    h = h[[t in listed and n in listed[t] for t, n in zip(h.t, h.n)]].reset_index(drop=True)
    out = {"daily": judge(Sample(w, h, listed, P, crossed=e), "daily years: the vote flipped and held three sessions, control matched on the third", luck=500)}
    v = later_world()
    rows = gm.load_rows(at("test-160", "rows-later"))
    ew, lw = weekly(rows)
    dates = np.array(sorted(lw))
    nxt = dict(zip(dates[:-1], dates[1:]))
    turned = {(t, n) for t, n in zip(ew.t, ew.n)}
    k = ew.assign(t0=ew.t, t=ew.t.map(nxt)).dropna(subset=["t"]).astype({"t": int})
    k = k[[n in lw[t] and (t, n) not in turned for t, n in zip(k.t, k.n)]].reset_index(drop=True)
    L, day = Sample(v, k, lw, crossed=ew), v["days"]
    for key, name, a, b in (("weeks", "2017 to 2025: the vote flipped and was still there a week later", "2017-01-01", "2025-12-31"), ("tune", "the same, January to September 2026", "2026-01-01", "2026-09-30"),
                            ("last", "the same, from October 2026", "2026-10-01", "2026-12-31")):
        out[key] = judge(L, name, keep=lambda e, a=a, b=b: (day[e.t] >= a) & (day[e.t] <= b), market=key == "weeks")
    for j in out.values():
        show(j)
    json.dump(out, open(f"{x.out}/after-flips.json", "w"), indent=1)


def cmd_later(x):
    """Daily flips on 2017 to 2026, for Buddy. The same rules, three stretches."""
    v = later_world()
    z = np.load(x.value)
    names = {str(n): k for k, n in enumerate(v["names"])}
    k = np.array([names[str(n)] for n in z["names"]])
    P, F, E = (np.full(v["log"].shape, fill, z[key].dtype) for key, fill in (("value", np.nan), ("fund", -9), ("quarter", 0)))
    P[:, k], F[:, k], E[:, k] = z["value"], z["fund"], z["quarter"]
    P = P.astype(float)
    P[~(np.isfinite(v["x"]["swing"]) & np.isfinite(v["R"]))] = np.nan
    listed, day = on_list(P), v["days"]
    e = crossings(P, F, E)
    e = e[e.t.isin(list(listed))]
    S, out = Sample(v, e, listed, P), {}
    for name, a, b in (("April 2017 to December 2025", "2017-01-01", "2025-12-31"), ("January to September 2026", "2026-01-01", "2026-09-30"), ("October to December 2026", "2026-10-01", "2026-12-31")):
        out[name] = judge(S, "daily flips of never-graded companies, " + name, ("flip", "small", "letter"), keep=lambda e, a=a, b=b: (day[e.t] >= a) & (day[e.t] <= b), market="2025" in name)
        show(out[name], ("flip", "small", "letter"))
    h = e[e["held three sessions"]].assign(t=lambda d: d.t + 2, flip=True)      # the one follow-up question, fixed in the registration's addendum
    h = h[[t in listed and n in listed[t] for t, n in zip(h.t, h.n)]].reset_index(drop=True)
    out["held"] = judge(Sample(v, h, listed, P, crossed=e), "follow-up: votes that held three sessions, April 2017 to December 2026", market=True)
    show(out["held"])
    x5 = out["held"]["flip|5"]
    bars = {"t 2.0 over five sessions": x5["up_less_down"][1] >= T_AGAIN, "both halves": min(q[0] for q in x5["halves"]) > 0, "pays after costs against the list": x5["up_after_cost_vs_list"][0] > 0,
            "pays after costs against QQQ": x5["up_after_cost_vs_qqq"][0] > 0}
    out["held_bars"] = {k: bool(b) for k, b in bars.items()}
    print("follow-up:", out["held_bars"], "PASS" if all(bars.values()) else "not passed, closed")
    json.dump(out, open(f"{x.out}/later.json", "w"), indent=1)


def cmd_board(x):
    """The board's companies in 2026, from Buddy's daily percentiles. The formula was chosen on them, so this proves nothing. It is shown because it is what Ani sees."""
    v, d = later_world(), pd.read_csv(x.value)
    day, names = {str(a): k for k, a in enumerate(v["days"])}, {str(n): k for k, n in enumerate(v["names"])}
    d = d[d.date.isin(day) & d.ticker.isin(names)]
    P = np.full(v["log"].shape, np.nan)
    P[d.date.map(day), d.ticker.map(names)] = d.value_pct
    P[~(np.isfinite(v["x"]["swing"]) & np.isfinite(v["R"]))] = np.nan
    F, E = np.zeros(P.shape, "int8"), np.zeros(P.shape, "int32")
    listed = {t: n for t in np.where(np.isfinite(P).sum(axis=1) >= 15)[0] for n in [np.where(np.isfinite(P[t]))[0]]}
    e = crossings(P, F, E)
    e = e[e.t.isin(list(listed))]
    S, out = Sample(v, e, listed, P), {}
    for name, a, b in (("January to September 2026", "2026-01-01", "2026-09-30"), ("October 1 to December 9, 2026, still used for choosing the formula", "2026-10-01", "2026-12-09"), ("from December 10, 2026", "2026-12-10", "2026-12-31")):
        out[name] = judge(S, "the board's companies, " + name, ("flip", "every crossing", "small"), keep=lambda e, a=a, b=b: (v["days"][e.t] >= a) & (v["days"][e.t] <= b), market=False)
        show(out[name], ("flip", "every crossing", "small"))
    json.dump(out, open(f"{x.out}/board.json", "w"), indent=1)


# ---------------------------------------------------------------- self-test on a made-up market
def fake(seed, lead=0.0, T=900, N=400):
    """Random stocks whose cheapness is the inverse of their price. With `lead`, a flip is followed by that many percent over five sessions, up after an up-flip and down after a down-flip."""
    r = np.random.default_rng(seed)
    log = r.normal(0, 0.018, (T, N)) + r.normal(0, 0.008, (T, 1))
    level = r.normal(0, 1.0, N)
    P, side = np.full((T, N), np.nan), None
    for t in range(1, T):
        cheap = level - 1.0 * log[:t].sum(axis=0) if t < 3 else level - path                      # noqa: F821
        path = log[: t + 1].sum(axis=0)
        P[t] = 100 * np.argsort(np.argsort(level - path)) / (N - 1)
        if lead and t > 12 and t + 7 < T:
            side = (P[t] >= LINE).astype(int) - (P[t - 1] >= LINE).astype(int)
            log[t + 2:t + 7] += side * lead / 500
    days = pd.bdate_range("2012-01-02", periods=T).strftime("%Y-%m-%d").to_numpy()
    swing = np.vstack([np.full((1, N), np.nan), pd.DataFrame(log).rolling(60, min_periods=20).std().to_numpy()[1:]])
    w = {"log": log, "R": np.expm1(log), "days": days, "names": np.array([f"N{k}" for k in range(N)]), "x": {"swing": swing}, "market": np.where(np.arange(T) % 300 < 150, 1.0, -1.0)}
    P[~np.isfinite(swing)] = np.nan
    return w, P, np.zeros((T, N), "int8"), np.zeros((T, N), "int32")


def selftest():
    global fund
    real_fund, fund = fund, lambda days: np.zeros(len(days))                 # noqa: F841
    try:
        w, P, F, E = fake(1)
        e = crossings(P, F, E)
        f = e[e.flip]
        assert ((P[f.t, f.n] >= LINE) == (f.side > 0)).all() and ((P[f.t - 1, f.n] >= LINE) == (f.side < 0)).all()
        for t, n in zip(f.t[:300], f.n[:300]):
            assert not ((e.n == n) & (e.t < t) & (e.t >= t - QUIET)).any()
        cut = 500
        Q = P.copy()
        Q[cut:] = np.random.default_rng(5).uniform(0, 100, Q[cut:].shape)
        a, b = e[e.t < cut - 3], crossings(Q, F, E)
        assert a.equals(b[b.t < cut - 3])
        print(f"{len(e)} crossings, {len(f)} flips; none depends on later days")
        S = Sample(w, e, on_list(P), P)
        late = dict(w, log=np.vstack([w["log"][:cut], w["log"][cut:] * 3]))
        S2 = Sample(late, e, on_list(P), P)
        assert all((S.alike[k] == S2.alike[k]).all() for k in e.index[e.t < cut - 1][:500])
        print("no control depends on later prices")
        i, h = f.index[50], 5
        t, n = e.t[i], e.n[i]
        assert np.isclose(S.after(t, np.array([n]), h)[0], 100 * (np.prod(1 + w["R"][t + 2:t + 2 + h, n]) - 1))
        passed = []
        for seed in range(6):
            w, P, F, E = fake(20 + seed)
            S = Sample(w, crossings(P, F, E), on_list(P), P)
            j = judge(S, "random", luck=100)
            passed += [all(clean_bars(j[f"flip|{h}"]).values()) for h in HORIZONS]
        print(f"random markets: {sum(passed)} of {len(passed)} horizons pass")
        assert sum(passed) <= 1
        w, P, F, E = fake(40, lead=1.0)
        S = Sample(w, crossings(P, F, E), on_list(P), P)
        j = judge(S, "planted", luck=100)
        a = j["flip|5"]["up_less_down"]
        print(f"planted lead of 1.0 either way over five sessions: up less down {a[0]:+.2f} (t {a[1]:+.1f}), bars {list(clean_bars(j['flip|5']).values())}")
        assert all(clean_bars(j["flip|5"]).values()) and 1.0 < a[0] < 3.0
        v = np.array([1.0, -1.0, 1.0, -1.0])
        assert np.isclose(steady(np.array([0, 1, 2, 3]), v, 1), np.sqrt(max(4 - 3, 1)))
        assert letter_a(1, 0) and letter_a(1, 1) and not letter_a(1, -1) and not letter_a(0, 1)
    finally:
        fund = real_fund
    print("self-test passed")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=["selftest", "events", "run", "after", "later", "board"])
    for k in ("--value", "--bars", "--opens"):
        a.add_argument(k)
    a.add_argument("--out", default=".")
    x = a.parse_args()
    return {"selftest": lambda _: selftest(), "events": cmd_events, "run": cmd_run, "after": cmd_after, "later": cmd_later, "board": cmd_board}[x.what](x)


if __name__ == "__main__":
    main()
