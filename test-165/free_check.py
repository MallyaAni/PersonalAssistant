#!/usr/bin/env python3
"""Test #165, step 2: the free check, before any money is spent on sentiment data. The rules were written first: analysis-rules.md

  python3 free_check.py selftest
  python3 free_check.py bars    --archive pystock-data --out bars.npz              prices, volume and quarter ends, 2009 to March 2017, from the public archive of #145
  python3 free_check.py days    --bars bars.npz --sec sed.whl --out DIR            audit of the results days. Reads no return
  python3 free_check.py old     --bars bars.npz --sec sed.whl --out DIR            questions 1 and 2, old years only. With --older google.npz (from test-154/thirty_years.py)
                                                                                   also the large companies from 2004 on
  python3 free_check.py after   --bars bars.npz --out DIR                          looked at after the exam, no bar: a deliberate leak, monthly books, fresh news only, year by year
  python3 free_check.py chance  --bars bars.npz --out DIR                          question 3: made-up sentiment beside the two real legs of #160
  python3 free_check.py chance  ... --hold 20    or    --news slow | plain         the same with monthly books, or with friendlier made-up sentiment. Shown only
  python3 free_check.py chance  ... --times 5,10 --label strong                    can the check say yes at all? Shown only
  python3 free_check.py sources --bars bars.npz --events events.csv.gz --shorts shorts.npz --out DIR      question 4, when pull_events.py and pull_shorts.py have run

sed.whl is the file of the public package stocks-earnings-dates 0.1.9 (pip download --no-deps stocks-earnings-dates==0.1.9). Only its table of dates is read, its code is not run.
"""
import argparse
import hashlib
import io
import json
import os
import pickle
import sqlite3
import sys
import tempfile
import warnings
import zipfile

import numpy as np
import pandas as pd
from scipy.ndimage import maximum_filter1d
from scipy.optimize import nnls
from scipy.special import ndtri
from scipy.stats import rankdata

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("WORK") or os.path.expanduser("~/test-165-work")       # big files stay outside the repository
sys.path[:0] = [os.path.join(HERE, "..", d) for d in ("test-160", "test-158", "test-155", "test-145")]
import grade_model as gm  # noqa: E402
import pick_model as pm  # noqa: E402

warnings.filterwarnings("ignore")
FIRST, LAST = "2010-01-04", "2017-02-28"                                     # real sentiment data: nothing after this meets a return
OPEN, SHUT, SHUT_YEAR = 10, 50, 75                                           # days after the quarter end between which results are looked for
HEAVY, MOVE = 2.5, 2.0                                                       # a strong results session: volume against the usual and the list's, and the move in swings
FADE, FORGET = 20, 90                                                        # sessions until half the weight is gone; after FORGET it counts as no news
AHEAD, EVERY, HOLD = gm.AHEAD, gm.EVERY, gm.HOLD
EXAM_T, ADDS, BAR = 1.5, 0.10, 0.30
WHEEL = "76cc419145d12773"                                                   # first 16 digits of its sha256
DAY = np.timedelta64(1, "D")


# ---------------------------------------------------------------- small tools
def place(v):
    """Place in the list from -0.5 to 0.5. Equal scores share a place, a missing one is the middle."""
    out, ok = np.zeros(len(v)), np.isfinite(v)
    if ok.sum() > 1:
        out[ok] = (rankdata(v[ok]) - 1) / (ok.sum() - 1) - 0.5
    return out


def corr(a, b):
    a, b = a - a.mean(), b - b.mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / d) if d > 0 else 0.0


def offset_t(v):
    """t of the average of weekly readings that look 20 sessions ahead: four sets of windows that do not overlap."""
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    return float(np.mean([v[k::4].mean() / (v[k::4].std(ddof=1) / len(v[k::4]) ** 0.5) for k in range(4)])) if len(v) >= 40 else float("nan")


def say(m):
    return f"{m[0]:+.4f} (t {m[1]:+.1f})"


# ---------------------------------------------------------------- the old world: prices, volume, quarter ends
def make_bars(archive, out):
    """The price file of #155 and #158, with volume, and every company's quarter ends."""
    import build_archive as b
    import worlds
    reports = b.read_reports(archive)
    P = b.read_prices(archive, set(reports.symbol))
    graded = {w for line in open(os.path.join(HERE, "..", "test-145", "graded_names.txt")) if not line.startswith("#") for w in line.split()}
    P = {k: P[k][[n for n in P[k].columns if n not in graded]] for k in ("C", "V", "R")}
    listed = worlds.liquid(P["C"].to_numpy(float) * P["V"].to_numpy(float), np.isfinite(P["R"].to_numpy(float)), P["C"].to_numpy(float)).any(axis=0)
    names = list(P["C"].columns[listed])                                     # ever on the list: the same 1,853 companies in the same order as in #158 and #160
    R, _ = worlds.clean(P["R"][names].to_numpy(float))
    np.savez_compressed(out, days=P["C"].index.strftime("%Y-%m-%d").to_numpy().astype("<U10"), names=np.array(names), lookalike=np.zeros(len(names), bool),
                        total=R.astype("float32"), c=P["C"][names].to_numpy("float32"), v=P["V"][names].to_numpy("float32"))
    q = reports.assign(end=pd.to_datetime(reports.end_date, errors="coerce"), annual=reports.doc_type.eq("10-K")).dropna(subset=["end"])
    q = q[q.symbol.isin(names)].groupby(["symbol", "end"], as_index=False).annual.max().sort_values(["symbol", "end"])
    q.to_csv(os.path.join(HERE, "quarter-ends.csv.gz"), index=False, date_format="%Y-%m-%d")
    print(len(names), "companies,", len(q), "quarter ends")


def calendar(path):
    """Every quarter end of each company from late 2008 to early 2017: the reported ones, with gaps and both ends filled in steps of 91 days. A company's own calendar is known in advance."""
    out = {}
    for name, g in pd.read_csv(path, parse_dates=["end"]).groupby("symbol"):
        ends, annual = g.end.to_numpy().astype("datetime64[D]"), g.end[g.annual].to_numpy().astype("datetime64[D]")
        keep = [ends[0]]
        for e in ends[1:]:
            if (e - keep[-1]) / DAY > 45:
                keep.append(e)
        full = []
        for a, b in zip(keep, [*keep[1:], np.datetime64("2017-05-01")]):
            full.append(a)
            while (b - full[-1]) / DAY > 91 + 45:
                full.append(full[-1] + 91 * DAY)
        while full[0] > np.datetime64("2008-12-31"):
            full.insert(0, full[0] - 91 * DAY)
        year_end = [len(annual) > 0 and np.min(np.abs((np.abs((e - annual) / DAY) + 182.6) % 365.25 - 182.6)) <= 25 for e in full]
        out[str(name)] = list(zip(full, year_end))
    return out


def old_world(bars):
    z = np.load(bars)
    z = {k: z[k] for k in ("days", "names", "c", "v", "total", "lookalike") if k in z.files}
    if "total" not in z:                                                     # the thirty-year file: adjusted closes, and the board's companies are still in it
        graded = {n for line in open(os.path.join(HERE, "..", "test-145", "graded_names.txt")) if not line.startswith("#") for n in line.split()}
        c = z["c"].astype(float)
        z |= {"total": np.vstack([np.full((1, c.shape[1]), np.nan), c[1:] / c[:-1] - 1]), "lookalike": np.isin(z["names"].astype(str), list(graded))}
    w = gm.bare(pm.world(z, pm.vix_series(os.path.join(HERE, "..", "test-160", "vix.csv"), z["days"].astype(str))))
    v = np.where(np.isfinite(z["v"]), z["v"], 0).astype(float)
    usual = np.vstack([np.full((1, v.shape[1]), np.nan), pd.DataFrame(np.where(v > 0, v, np.nan)).rolling(60, min_periods=40).median().to_numpy()[:-1]])
    with np.errstate(all="ignore"):
        w["heavy"] = np.nan_to_num(v / usual, nan=0.0, posinf=0.0)
        w["dollars"] = pm.roll(z["c"].astype(float) * v, 20, "median", 15)
    return enrich(w)


def enrich(w):
    """What every question needs: the list's average, the news strength of each session, beta."""
    main = w["on"] & ~w["marked"] & ~w["board"]
    before = np.vstack([np.zeros((1, main.shape[1]), bool), main[:-1]]) & np.isfinite(w["R"])
    n = before.sum(axis=1)
    w["average"] = np.where(n >= 50, np.where(before, np.clip(np.nan_to_num(w["R"]), -0.95, 5), 0).sum(axis=1) / np.maximum(n, 1), 0.0)
    swing = np.vstack([np.full((1, main.shape[1]), np.nan), w["x"]["swing"][:-1]])
    with np.errstate(all="ignore"):
        w["news"] = np.clip((w["R"] - w["average"][:, None]) / swing, -15, 15)
    w["beta"], w["path"] = gm.betas(w), np.cumsum(w["log"], axis=0)
    return w


# ---------------------------------------------------------------- results days
def found_by_volume(w, cal):
    """known[t, n]: the last strong results session of company n as it looked at the close of t, or -1. windows: (company, first, after last, session at the end or -1, year end).

    A company reports at about the same distance from its quarter end every time. So a session scores by its volume (against the list's that day), by the size of its move, and by how the company's
    earlier quarters looked at the same distance. The best session so far counts, if it was heavy and the stock moved at least two swings. Otherwise the earlier quarter's session stays."""
    T, N = w["heavy"].shape
    day, known, windows = w["days"].astype("datetime64[D]"), np.full((T, N), -1, "int32"), []
    usual = np.array([np.median(w["heavy"][t][w["on"][t]]) if w["on"][t].sum() > 100 else 1.0 for t in range(T)])
    heavy, move = w["heavy"] / np.maximum(usual, 0.3)[:, None], np.abs(np.nan_to_num(w["news"]))
    score, strong = np.log(np.maximum(heavy, 0.2)) + 0.3 * np.minimum(move, 6), (heavy >= HEAVY) & (move >= MOVE)
    for n, name in enumerate(w["names"]):
        last, upto, past = -1, 0, {True: [], False: []}
        for end, annual in cal.get(str(name), []):
            a, b = np.searchsorted(day, end + OPEN * DAY), np.searchsorted(day, end + (SHUT_YEAR if annual else SHUT) * DAY, side="right")
            if b - a < 5:
                continue
            known[upto:a, n] = last
            away, x = ((day[a:b] - end) / DAY).astype(int), score[a:b, n]
            grid = np.full(SHUT_YEAR + 15, -1.5)
            grid[away] = np.maximum(x, -1.5)
            if len(past[annual]) >= 2:
                x = x + np.mean(past[annual][-8:], axis=0)[away]             # quarters that were over before this one began
            past[annual].append(maximum_filter1d(grid, 5))
            at = np.maximum.accumulate(np.where(x == np.maximum.accumulate(x), np.arange(b - a), 0)) + a
            good = strong[at, n]
            known[a:b, n] = np.where(good, at, last)
            windows.append((n, a, b, int(at[-1]) if good[-1] else -1, bool(annual)))
            last, upto = (int(at[-1]) if good[-1] else last), b
        known[upto:, n] = last
    return known, windows


def sec_dates(wheel, stop=LAST):
    """Results dates from the public package: {company: dates}, nothing after `stop`."""
    blob = open(wheel, "rb").read()
    if hashlib.sha256(blob).hexdigest()[:16] != WHEEL:
        raise SystemExit("This is not the file the check was made with (stocks-earnings-dates 0.1.9).")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "e.db")
        open(p, "wb").write(zipfile.ZipFile(io.BytesIO(blob)).read("stocks_earnings_dates/data/earnings.db"))
        c = sqlite3.connect(p)
        x = pd.read_sql("select Ticker, Earnings_Date from earnings", c)
        c.close()
    x = x[x.Earnings_Date <= stop]
    return {t: np.sort(g.Earnings_Date.to_numpy().astype("datetime64[D]")) for t, g in x.groupby("Ticker")}


def dated(w, dates):
    """The same as known[t, n], from dates without a time of day: the heavier of the filing day and the next session, known at the close of the second."""
    T, N = w["heavy"].shape
    day, known, events = w["days"].astype("datetime64[D]"), np.full((T, N), -1, "int32"), []
    at = {str(n): k for k, n in enumerate(w["names"])}
    for t, ds in dates.items():
        if t not in at:
            continue
        n = at[t]
        for s in np.unique(np.searchsorted(day, ds[(ds >= day[0]) & (ds <= day[-1])])):
            if 1 <= s < T - 1 and np.isfinite(w["news"][s, n]) and np.isfinite(w["news"][s + 1, n]):
                r = s if w["heavy"][s, n] >= w["heavy"][s + 1, n] else s + 1
                known[s + 1, n] = r
                events.append((n, s, r))
    return np.maximum.accumulate(known, axis=0), events


def strength(w, known, i, names):
    """The news of the last results session, half its weight gone every 20 sessions. None known: not a number."""
    s = known[i][names]
    age = i - s
    out = w["news"][np.maximum(s, 0), names] * 0.5 ** (age / FADE)
    return np.where((s >= 0) & (age <= FORGET), out, np.nan)


def audit_days(w, known, windows, events, start=FIRST, stop=LAST):
    """How often a session found by volume is the SEC's day or the one after, for companies in both. Reads volume and the move of the day itself, nothing later."""
    day, by_name, right = w["days"], {}, {}
    for n, s, _ in events:
        by_name.setdefault(n, []).append(s)
    rows = []
    for n, a, b, r, annual in windows:
        if n in by_name and start <= day[a] <= stop and w["on"][a:b, n].any():
            inside = [s for s in by_name[n] if a <= s < b]
            if len(inside) == 1:
                rows.append((day[a][:4], r >= 0, r in (inside[0], inside[0] + 1), w["x"]["swing"][a, n], annual))
    d = pd.DataFrame(rows, columns=["year", "found", "right", "swing", "annual"])
    g = d[d.found]
    for n, ss in by_name.items():
        right[n] = {s + k for s in ss for k in (0, 1)}
    weekly = [(int(known[i, n]) in right[n], day[i][:4]) for i in range(260, len(day), EVERY) if start <= day[i] <= stop for n in by_name if w["on"][i, n] and known[i, n] >= 0 and i - known[i, n] <= FORGET]
    q = pd.DataFrame(weekly, columns=["right", "year"])
    return {"companies": len(by_name), "quarters": len(d), "quarters_with_a_strong_day": float(d.found.mean()), "right": float(g.right.mean()), "right_jumpiest_third": float(g[g.swing >= d.swing.quantile(2 / 3)].right.mean()),
            "right_year_ends": float(g[g.annual].right.mean()), "right_by_year": g.groupby("year").right.mean().round(2).to_dict(), "right_on_the_weekly_dates": float(q.right.mean()), "company_weeks": len(q)}


# ---------------------------------------------------------------- weekly dates with what followed
def weeks(w, sector, start=FIRST, stop=LAST):
    """Every weekly date: the list, its jumpiest third, the next 20 sessions plain and clean. Buying is one session after the signal."""
    out, path = [], w["path"]
    for i in range(260, len(w["days"]) - AHEAD - 2, EVERY):
        if not start <= w["days"][i] <= stop:
            continue
        r = pm.rows(w, i)
        if r is None:
            continue
        n, swing = r[0], w["x"]["swing"][i][r[0]]
        plain = np.expm1(path[i + 1 + AHEAD][n] - path[i + 1][n])
        d = {"i": i, "list": n, "swing": place(swing), "size": place(w["dollars"][i][n]), "beta": place(w["beta"][i][n]), "sector": sector[n]}
        d["after"] = place(gm.clean(d, plain / swing))
        d["plain"], d["jumpy"] = 100 * plain, d["swing"] > 1 / 6
        out.append(d)
    return out


def ends_of(d):
    """Big winners and big losers of the jumpiest third on one date, best and worst 5% by plain return."""
    g = d["plain"][d["jumpy"]]
    p = (rankdata(g) - 0.5) / len(g)
    return p > 0.95, p <= 0.05


def top(names, score, tie):
    """Positions of the best fifth. Equal scores: a fixed random order of the companies."""
    return np.lexsort((tie[names], -score))[: max(1, int(round(0.20 * len(names))))]


class Books:
    """Weekly books of one row of groups. Gives what #160's track() gives, faster, because every member's path is kept. The self-test compares the two."""

    def __init__(self, w, at, groups, hold=HOLD):
        self.T, self.at, self.groups, self.hold, self.grown = len(w["R"]), at, groups, hold, []
        for i, g in zip(at, groups):
            self.grown.append(np.cumprod(1 + np.nan_to_num(np.clip(w["R"][i + 2:i + 2 + hold][:, g], -0.95, 5)), axis=0))       # decided at close i, bought at close i+1
        self.base = self.run([np.arange(len(g)) for g in groups])[0]

    def run(self, picked):
        """Average daily return of the books of the picked positions, and the cost in points per 20 sessions."""
        total, count, traded, sets, back = np.zeros(self.T), np.zeros(self.T), [], [], self.hold // EVERY
        for k, (i, g, x, p) in enumerate(zip(self.at, self.groups, self.grown, picked)):
            sets.append(set(g[p].tolist()))
            if not len(x):
                continue
            path = np.concatenate([[1.0], x[:, p].mean(axis=1)])
            total[i + 2:i + 1 + len(path)] += np.diff(path) / path[:-1]
            count[i + 2:i + 1 + len(path)] += 1
            if k >= back:
                traded.append(2 * (1 - len(sets[k] & sets[k - back]) / len(sets[k])))
        return np.where(count > 0, total / np.maximum(count, 1), np.nan), gm.COST * float(np.mean(traded)) * AHEAD / self.hold if traded else 0.0

    def lead(self, picked):
        """Daily lead over the group after cost, in points per 20 sessions, the daily return before cost, and the cost."""
        r, cost = self.run(picked)
        return 100 * AHEAD * (r - self.base) - cost, r, cost


def sectors(names):
    """Industry group of each company as #160 had it. Unknown companies form a group of their own."""
    q = gm.load_rows(os.path.join(HERE, "..", "test-160", "rows-old"))
    out = np.full(names, 99)
    out[q["name"].astype(int)] = q["sector"]
    return out


def legs(which, w=None):
    """The two real legs of #160, rebuilt with its own code and kept in the work folder. which: old (January 2013 to February 2017) or later (April 2017 to November 2026)."""
    os.makedirs(WORK, exist_ok=True)
    kept = os.path.join(WORK, f"legs-{which}.pkl")
    if os.path.exists(kept):
        return pickle.load(open(kept, "rb"))
    at = lambda *p: os.path.join(HERE, "..", *p)                             # noqa: E731
    prices = [gm.past_price_rows(at("test-158", f"rows-{y}.npz")) for y in ("2001-2009", "2010-2017")]
    if which == "old":
        q = gm.load_rows(at("test-160", "rows-old"))
        prices[1] = {k: v[prices[1]["made"] < "2013-01-02"] for k, v in prices[1].items()}
        S = gm.scores([], prices, w, gm.prepare(w, {k: q[k] for k in gm.COLUMNS}), "2013-01-02", "2017-03-01")
    else:
        plan, w = json.load(open(at("test-160", "plan.json"))), gm.later_world(at("test-153", "later-prices.npz"), at("test-160", "board-returns.npz"), at("test-160", "vix.csv"))
        S = gm.scores([gm.past_rows(at("test-160", "rows-old"))], prices, w, gm.prepare(w, gm.load_rows(at("test-160", "rows-later"))), plan["start"], plan["stop"])
    S = [{k: d[k] for k in ("i", "list", "swing", "size", "beta", "sector")} | {k: d["list_scores"][k] for k in ("learned", "price", "simple", "plain_price", "formula")} for d in S]
    pickle.dump(S, open(kept, "wb"), protocol=5)
    return S


def followed(w, S):
    """Adds what followed to the dates of #160, exactly as its own order() does."""
    path = w["path"] if "path" in w else np.cumsum(w["log"], axis=0)
    for d in S:
        n, i = d["list"], d["i"]
        d["after"] = place(gm.clean(d, np.expm1(path[i + 1 + AHEAD][n] - path[i + 1][n]) / w["x"]["swing"][i][n]))
        d["plain"], d["jumpy"] = 100 * np.expm1(path[i + 1 + AHEAD][n] - path[i + 1][n]), d["swing"] > 1 / 6
    return S


# ---------------------------------------------------------------- the exam of the plan
def exam(w, W, score, S=None, after=None, tie=None, kept=None, hold=HOLD):
    """score(i, names) gives the news. W: weekly dates. S: the two real legs on old years. after: only dates from there on count (for an input whose direction came from the first half).
    kept: a dictionary that keeps the books of W and S between calls."""
    tie = np.random.default_rng(165).random(w["R"].shape[1]) if tie is None else tie
    kept = {} if kept is None else kept
    late = lambda D: [d for d in D if after is None or w["days"][d["i"]] >= after]      # noqa: E731
    if "W" not in kept:
        kept["W"] = late(W)
        kept["books"] = Books(w, [d["i"] for d in kept["W"]], [d["list"][d["jumpy"]] for d in kept["W"]], hold)
        kept["ends"] = [ends_of(d) for d in kept["W"]]
        if S is not None:
            kept["S"] = late(S)
            kept["pair"] = Books(w, [d["i"] for d in kept["S"]], [d["list"][d["jumpy"]] for d in kept["S"]], hold)
            kept["two"] = kept["pair"].lead([top(d["list"][d["jumpy"]], (d["learned"] + d["price"])[d["jumpy"]], tie) for d in kept["S"]])[0]
    order, held, picked = [], [], []
    for d, (up, down) in zip(kept["W"], kept["ends"]):
        s = place(score(d["i"], d["list"]))
        order.append(corr(s, d["after"]))
        p = top(d["list"][d["jumpy"]], s[d["jumpy"]], tie)
        held.append((up[p].mean(), down[p].mean()))
        picked.append(p)
    order, held, h = np.array(order), 100 * np.array(held), len(kept["W"]) // 2
    lead, _, cost = kept["books"].lead(picked)
    out = {"dates": len(order), "names": int(np.median([len(d["list"]) for d in kept["W"]])), "order": (float(order.mean()), offset_t(order)), "first_half": (float(order[:h].mean()), offset_t(order[:h])),
           "second_half": (float(order[h:].mean()), offset_t(order[h:])), "winners": float(held[:, 0].mean()), "losers": float(held[:, 1].mean()),
           "winners_less_losers": (float((held[:, 0] - held[:, 1]).mean()), offset_t(held[:, 0] - held[:, 1])), "money": tuple(map(float, gm.pm.g.tstat(lead[np.isfinite(lead)], hold))), "cost": cost}
    if S is not None:
        with_it = kept["pair"].lead([top(d["list"][d["jumpy"]], (d["learned"] + d["price"] + place(score(d["i"], d["list"])))[d["jumpy"]], tie) for d in kept["S"]])[0]
        ok = np.isfinite(with_it) & np.isfinite(kept["two"])
        out |= {"two_legs": float(kept["two"][ok].mean()), "with_it": float(with_it[ok].mean()), "adds": tuple(map(float, gm.pm.g.tstat((with_it - kept["two"])[ok], hold)))}
    halves = out["order"][0] > 0 if after else out["first_half"][0] > 0 and out["second_half"][0] > 0
    out["exam"] = {"order above zero in both halves, t 1.5": bool(halves and out["order"][1] >= EXAM_T), "more big winners than big losers": bool(out["winners"] > out["losers"]),
                   "adds 0.10 to the two legs": bool("adds" in out and out["adds"][0] >= ADDS)}
    out["pass"] = all(out["exam"].values())
    return out


def show_exam(name, v):
    print(f"{name}: {v['dates']} dates, {v['names']} companies\n  order {say(v['order'])}, first half {say(v['first_half'])}, second half {say(v['second_half'])}\n"
          f"  best fifth of the jumpiest third: {v['winners']:.1f}% big winners, {v['losers']:.1f}% big losers, difference {v['winners_less_losers'][0]:+.2f} (t {v['winners_less_losers'][1]:+.1f}), "
          f"money {v['money'][0]:+.2f} (t {v['money'][1]:+.1f})" + (f"\n  two legs {v['two_legs']:+.2f}, with it {v['with_it']:+.2f}, adds {v['adds'][0]:+.2f} (t {v['adds'][1]:+.1f})" if "adds" in v else "") +
          f"\n  {json.dumps(v['exam'])} {'PASS' if v['pass'] else 'not passed'}", flush=True)


# ---------------------------------------------------------------- question 1
def where_gains_sit(w, W, sessions, other):
    """Splits the next 20 sessions of big winners and losers at the results session. sessions, other: {company: sorted sessions}, results days and the heaviest days of weeks without results."""
    log, path = w["log"], w["path"]
    kinds = {k: {"months": 0, "gain": 0.0, "with_day": 0, "before": 0.0, "on": 0.0, "after": 0.0, "without": 0.0, "heavy_day": 0, "heavy_on": 0.0, "heavy_gain": 0.0} for k in ("winners", "losers", "all")}
    for d in W:
        g, i = d["list"][d["jumpy"]], d["i"]
        up, down = ends_of(d)
        for kind, who in (("winners", g[up]), ("losers", g[down]), ("all", g)):
            t = kinds[kind]
            for n in who:
                a, b = i + 1, i + 1 + AHEAD
                gain = 100 * (path[b, n] - path[a, n])
                t["months"], t["gain"] = t["months"] + 1, t["gain"] + gain
                s = [r for r in sessions.get(n, ()) if a < r <= b]
                if s:
                    r = s[0]
                    t["with_day"] += 1
                    t["before"], t["on"], t["after"] = t["before"] + 100 * (path[r - 1, n] - path[a, n]), t["on"] + 100 * log[r, n], t["after"] + 100 * (path[b, n] - path[r, n])
                else:
                    t["without"] += gain
                    s = [r for r in other.get(n, ()) if a < r <= b]
                    if s:
                        t["heavy_day"], t["heavy_on"], t["heavy_gain"] = t["heavy_day"] + 1, t["heavy_on"] + 100 * log[s[0], n], t["heavy_gain"] + gain
    out = {}
    for k, t in kinds.items():
        m, c = t["months"], max(1, t["with_day"])
        out[k] = {"months": m, "average_gain": t["gain"] / m, "share_of_months_with_results": t["with_day"] / m, "share_of_gain": {p: t[p] / t["gain"] for p in ("without", "before", "on", "after")},
                  "in_a_month_with_results": {p: t[p] / c for p in ("before", "on", "after")}, "heaviest_day_of_quiet_weeks": {"months": t["heavy_day"], "share_on_it": t["heavy_on"] / t["heavy_gain"] if t["heavy_gain"] else float("nan")}}
    return out


def quiet_days(w, cal, windows):
    """The heaviest session between 55 and 95 days after an ordinary quarter end: no results are due there."""
    day, out = w["days"].astype("datetime64[D]"), {}
    for n, name in enumerate(w["names"]):
        for end, annual in cal.get(str(name), []):
            a, b = np.searchsorted(day, end + 55 * DAY), np.searchsorted(day, end + 95 * DAY)
            if not annual and b - a >= 5 and w["heavy"][a:b, n].max() >= HEAVY:
                out.setdefault(n, []).append(int(a + w["heavy"][a:b, n].argmax()))
    return out


# ---------------------------------------------------------------- question 3: made-up sentiment
def truth(w, sector, news="fading"):
    """For every session and company: what the stock did over the next 60 sessions without the market and its sector, early sessions counting more, as a normal score in the list of the day.
    Friendlier kinds, shown only. slow: all 60 sessions count the same, which suits books held that long. plain: the plain return, market, sector and swing left in, so it knows the big winners."""
    with np.errstate(all="ignore"):
        e = np.where(np.isfinite(w["R"]), w["log"] - np.nan_to_num(w["beta"], nan=1.0) * np.log1p(w["average"])[:, None], 0.0)
    e = np.clip(e, -0.7, 0.7)
    on = w["on"] & ~w["marked"] & ~w["board"]
    for s in np.unique(sector):
        c = sector == s
        k = on[:, c].sum(axis=1)
        e[:, c] -= np.where(k >= 5, np.where(on[:, c], e[:, c], 0).sum(axis=1) / np.maximum(k, 1), 0.0)[:, None]
    if news == "plain":
        e = np.where(np.isfinite(w["R"]), w["log"], 0.0)
    F = np.zeros_like(e)
    for h in range(1, HOLD + 1):
        F[:-h] += (1.0 if news == "slow" else 0.5 ** (h / FADE)) * e[h:]
    with np.errstate(all="ignore"):
        F = np.where(on & np.isfinite(w["x"]["swing"]), F / (1.0 if news == "plain" else w["x"]["swing"]), np.nan)
    out = np.zeros_like(F)
    for t in range(len(F)):
        ok = np.isfinite(F[t])
        if ok.sum() > 50:
            out[t, ok] = ndtri((rankdata(F[t, ok]) - 0.5) / ok.sum())
    return out


def made_up(Z, share, rng, gap=63):
    """score(i, names): one news item a company about every 63 sessions, each company at its own time. Value: `share` of the truth, the rest noise. Half the weight is gone every 20 sessions."""
    T, N = Z.shape
    start, noise = rng.integers(0, gap, N), rng.normal(size=(T // gap + 2, N))

    def score(i, names):
        k = (i - start[names]) // gap
        r = start[names] + gap * k
        v = share * Z[np.maximum(r, 0), names] + np.sqrt(1 - share ** 2) * noise[np.maximum(k, 0), names]
        return np.where(k >= 0, v * 0.5 ** ((i - r) / FADE), np.nan)
    return score


def share_for(Z, S, target, draws=8, probe=0.15):
    """The share of truth that gives the wanted order, on average."""
    got = np.mean([np.mean([corr(place(f(d["i"], d["list"])), d["after"]) for d in S]) for k in range(draws) for f in [made_up(Z, probe, np.random.default_rng(1000 + k))]])
    return float(probe * target / got), float(got)


def bounded(v, low, high):
    """Non-negative weights that add up to one, each between its limits."""
    v = np.asarray(v, float) / np.sum(v)
    for _ in range(50):
        v = np.clip(v, low, high)
        free = (v > low + 1e-12) & (v < high - 1e-12)
        miss = 1 - v.sum()
        if abs(miss) < 1e-12:
            break
        free = free if free.any() else (v < high - 1e-12 if miss > 0 else v > low + 1e-12)
        v[free] += miss / free.sum()
    return v


def learn_weights(X, Y):
    """D of the plan. X: per date the places of figures, prices, sentiment. Fitted without negative weights, moved halfway to equal, 20% to 50% each. 60% only for a leg that beats both others by t 2.5 and in both halves."""
    G, b = np.mean([x.T @ x / len(x) for x in X], axis=0), np.mean([x.T @ y / len(x) for x, y in zip(X, Y)], axis=0)
    c = np.linalg.cholesky(G + 1e-9 * np.eye(3))
    v = nnls(c.T, np.linalg.solve(c, b))[0]
    v = v / v.sum() if v.sum() > 0 else np.full(3, 1 / 3)
    each, high = np.array([[corr(x[:, k], y) for k in range(3)] for x, y in zip(X, Y)]), np.full(3, 0.5)
    k, h = int(each.mean(axis=0).argmax()), len(each) // 2
    if all(offset_t(d := each[:, k] - each[:, o]) >= 2.5 and d[:h].mean() > 0 and d[h:].mean() > 0 for o in range(3) if o != k):
        high[k] = 0.6
    return bounded((v + 1 / 3) / 2, np.full(3, 0.2), high)


def roles(d, s, use=("learned", "price")):
    """C of the plan: sentiment proposes, each of the other two strikes out its worst fifth. Works on any set of names."""
    out = s.copy()
    for k in use:
        out = out - 10.0 * (place(d[k]) <= -0.3)
    return out


class Meeting:
    """The two real legs on one stretch of years, and everything that stays the same from draw to draw."""

    def __init__(self, w, S, start="0", hold=HOLD):
        self.w, self.S = w, [d for d in followed(w, S) if w["days"][d["i"]] >= start]
        self.tie = np.random.default_rng(165).random(w["R"].shape[1])
        self.books = Books(w, [d["i"] for d in self.S], [d["list"][d["jumpy"]] for d in self.S], hold)
        self.inside = [{k: d[k][d["jumpy"]] for k in ("learned", "price", "simple", "plain_price", "formula")} for d in self.S]
        self.year = np.array([x[:4] for x in w["days"]])

    def money(self, scores, full=False):
        """Best fifth of the jumpiest third by the given scores, one array per date. Points per 20 sessions after cost."""
        lead, r, cost = self.books.lead([top(g, s, self.tie) for g, s in zip(self.books.groups, scores)])
        ok = np.isfinite(lead)
        if not full:
            return float(lead[ok].mean())
        x, b = lead[ok], self.books.base[ok]
        slope = np.cov(x, b)[0, 1] / b.var(ddof=1)
        return {"net": float(x.mean()), "to_2020": float(lead[ok & (self.year <= "2020")].mean()) if (ok & (self.year <= "2020")).any() else float("nan"),
                "from_2021": float(lead[ok & (self.year > "2020")].mean()) if (ok & (self.year > "2020")).any() else float("nan"), "beyond": float((x - slope * b).mean()), "growth": pm.growth(r[ok], cost), "cost": cost, "days": ok}

    def order(self, scores):
        v = np.array([corr(place(s), d["after"]) for s, d in zip(scores, self.S)])
        return float(v.mean()), offset_t(v)


def worthless(m, draws, seed=165):
    """Money before cost of scores that know nothing and stay with a company."""
    r = np.random.default_rng(seed)
    out = []
    for _ in range(draws):
        s = r.normal(size=m.w["R"].shape[1])
        x = m.books.run([top(g, s[g], m.tie) for g in m.books.groups])[0]
        out.append(np.nanmean(100 * AHEAD * (x - m.books.base)))
    return np.array(out)


def chance(old, new, Z_old, Z_new, share, draws, luck, fund, fixed, seed=0):
    """How often a sentiment leg with this share of truth would pass bars 1 to 6 and 8."""
    out = []
    for k in range(draws):
        rng = np.random.default_rng([165, seed, k])
        so, sn = made_up(Z_old, share, rng), made_up(Z_new, share, rng)
        part = lambda m, f: [place(f(d["i"], d["list"])) for d in m.S]      # noqa: E731
        so, sn = part(old, so), part(new, sn)
        io, inn = [s[d["jumpy"]] for s, d in zip(so, old.S)], [s[d["jumpy"]] for s, d in zip(sn, new.S)]
        v = learn_weights([np.column_stack([d["learned"], d["price"], s]) for s, d in zip(so, old.S)], [d["after"] for d in old.S])
        three = {"B": lambda d, s, use=(1, 1, 1): use[0] * d["learned"] + use[1] * d["price"] + use[2] * s,
                 "D": lambda d, s, use=(1, 1, 1): v[0] * use[0] * d["learned"] + v[1] * use[1] * d["price"] + v[2] * use[2] * s,
                 "C": lambda d, s, use=(1, 1, 1): roles(d, place(s), [n for n, u in zip(("learned", "price"), use) if u]) if use[2] else d["learned"] + d["price"]}
        on_old = {n: old.money([f(d, s) for d, s in zip(old.inside, io)]) for n, f in three.items()}
        rival = max(("C", "D"), key=on_old.get)
        run = {n: new.money([f(d, s) for d, s in zip(new.inside, inn)], full=True) for n, f in three.items()}
        may = ["B"] + ([rival] if on_old[rival] > on_old["B"] else [])
        best = rival if len(may) == 2 and run[rival]["net"] >= run["B"]["net"] + 0.10 else "B"
        m, f = run[best], three[best]
        order, alone = new.order([f(d, s) for d, s in zip(new.S, sn)]), new.order(sn)
        less = {}
        for n, use in (("figures", (0, 1, 1)), ("prices", (1, 0, 1)), ("sentiment", (1, 1, 0))):
            q = new.money([f(d, s, use) for d, s in zip(new.inside, inn)], full=True)
            less[n] = {p: m[p] - q[p] for p in ("net", "to_2020", "from_2021")}
        plain = new.money([d["simple"] + d["plain_price"] + s for d, s in zip(new.inside, inn)])
        bars = {"1 evidence": order[1] >= 3.0 and alone[1] >= 2.0, "2 money": m["net"] >= BAR, "3 both periods": m["to_2020"] > 0 and m["from_2021"] > 0 and m["beyond"] > 0,
                "4 luck": float(np.mean(m["net"] > luck - m["cost"])) >= 0.975, "5 rivals": m["net"] > max(fixed["formula"], plain),
                "6 every leg pays": all(less[n]["net"] > 0 for n in less) and less["sentiment"]["net"] >= ADDS and less["sentiment"]["to_2020"] > 0 and less["sentiment"]["from_2021"] > 0, "8 QQQ": m["growth"] >= fund}
        out.append({"winner": best, "may": rival if len(may) == 2 else "only B", "weights": [round(float(x), 2) for x in v], "alone": alone, "order": order, **{f"money_{n}": r["net"] for n, r in run.items()}, "net": m["net"],
                    "sentiment_adds": less["sentiment"]["net"], "money_plain": plain, "bars": {a: bool(b) for a, b in bars.items()}, "pass": all(bars.values()), "but_6": all(b for a, b in bars.items() if a[0] != "6")})
    return out


def sharpness(w, W, S, Z, share, draws, seed=0, hold=HOLD):
    """How often made-up sentiment of this strength passes the exam on old years."""
    tie = np.random.default_rng(165).random(w["R"].shape[1])
    kept = {}
    v = [exam(w, W, made_up(Z, share, np.random.default_rng([166, seed, k])), S, tie=tie, kept=kept, hold=hold) for k in range(draws)]
    return {"pass": float(np.mean([x["pass"] for x in v])), "order": float(np.mean([x["order"][0] for x in v])), "adds": float(np.mean([x["adds"][0] for x in v])),
            "adds_spread": float(np.std([x["adds"][0] for x in v])), "winners_less_losers": float(np.mean([x["winners_less_losers"][0] for x in v])),
            "each": {k: float(np.mean([x["exam"][k] for x in v])) for k in v[0]["exam"]}}


# ---------------------------------------------------------------- commands
def by_company(pairs):
    out = {}
    for n, r in pairs:
        out.setdefault(n, []).append(r)
    return {n: sorted(set(v)) for n, v in out.items()}


def cmd_days(x):
    w, cal = old_world(x.bars), calendar(os.path.join(HERE, "quarter-ends.csv.gz"))
    known, windows = found_by_volume(w, cal)
    v = audit_days(w, known, windows, dated(w, sec_dates(x.sec))[1])
    day = w["days"]
    use = [i for i in range(260, len(day), EVERY) if FIRST <= day[i] <= LAST]
    v["share_of_the_list_with_strong_news"] = {str(y): round(float(np.mean([(known[i][w["on"][i]] >= max(0, i - FORGET)).mean() for i in use if day[i][:4] == y])), 3) for y in sorted({day[i][:4] for i in use})}
    v["line"] = bool(min(v["right"], v["right_on_the_weekly_dates"]) >= 0.75)
    print(json.dumps(v, indent=1))
    json.dump(v, open(f"{x.out}/audit-days.json", "w"), indent=1)


def cmd_old(x):
    w, cal = old_world(x.bars), calendar(os.path.join(HERE, "quarter-ends.csv.gz"))
    sector = sectors(len(w["names"]))
    W, S = weeks(w, sector), followed(w, legs("old", w))
    known, windows = found_by_volume(w, cal)
    by_sec, events = dated(w, sec_dates(x.sec))
    quiet, out = quiet_days(w, cal, windows), {}
    large = np.zeros(len(w["names"]), bool)
    large[[n for n, *_ in events]] = True
    out["1 found by volume"] = where_gains_sit(w, W, by_company((n, r) for n, _, _, r, _ in windows if r >= 0), quiet)
    L = [dict(d, jumpy=d["jumpy"] & large[d["list"]]) for d in W]
    out["1 dated by the SEC"] = where_gains_sit(w, [d for d in L if d["jumpy"].sum() >= 20], by_company((n, r) for n, _, r in events), quiet)
    for k in ("1 found by volume", "1 dated by the SEC"):
        print("==", k)
        for kind, v in out[k].items():
            print(f"  {kind}: {v['months']} company-months, {v['average_gain']:+.1f} points each, results in {v['share_of_months_with_results']:.0%} of them; share of the gain:",
                  ", ".join(f"{a} {b:.0%}" for a, b in v["share_of_gain"].items()), "| in a month with results:", ", ".join(f"{a} {b:+.1f}" for a, b in v["in_a_month_with_results"].items()),
                  f"| heaviest day of quiet weeks holds {v['heaviest_day_of_quiet_weeks']['share_on_it']:.0%}")
    out["2 stand-in"] = exam(w, W, lambda i, n: strength(w, known, i, n), S)
    show_exam("== 2 the stand-in, results days found by volume, every company", out["2 stand-in"])
    keep = lambda D: [{k: (v[large[d["list"]]] if isinstance(v, np.ndarray) else v) for k, v in d.items()} for d in D]      # noqa: E731
    for name, k in (("SEC", by_sec), ("volume", known)):
        out[f"2 large companies, {name}"] = exam(w, keep(W), lambda i, n: strength(w, k, i, n), keep(S))
        show_exam(f"== shown only: large companies picked with hindsight, results days by {name}", out[f"2 large companies, {name}"])
    if x.older:
        q = old_world(x.older)
        q["vix"] = np.nan_to_num(q["vix"], nan=1.0)                          # its file starts in 2010, and nothing here uses it
        by_name = dict(zip(w["names"], sector))
        k, events = dated(q, sec_dates(x.sec))
        large = np.zeros(len(q["names"]), bool)
        large[[n for n, *_ in events]] = True
        E = [d for d in keep(weeks(q, np.array([by_name.get(n, 99) for n in q["names"]]), start="2004-10-01", stop="2009-12-31")) if d["jumpy"].sum() >= 20]
        out["2 large companies 2004 to 2009, SEC"] = exam(q, E, lambda i, n: strength(q, k, i, n))
        show_exam("== shown only: large companies picked with hindsight, October 2004 to 2009, results days by SEC", out["2 large companies 2004 to 2009, SEC"])
        large = np.isin(w["names"], [n for n, *_ in dated(w, sec_dates(x.sec))[1]])
    out["2 by age"] = {}
    for a, b in ((0, 5), (6, 20), (21, 60)):                                 # how fast the news wears off
        def fresh(i, n):
            s = known[i][n]
            return np.where((s >= 0) & (i - s >= a) & (i - s <= b), w["news"][np.maximum(s, 0), n], np.nan)
        v = [corr(place(f[ok]), place(d["after"][ok])) for d in W for f in [fresh(d["i"], d["list"])] for ok in [np.isfinite(f)] if ok.sum() >= 40]
        out["2 by age"][f"{a} to {b} sessions old"] = (float(np.mean(v)), offset_t(v), len(v))
    print("== order among companies whose results are that old:", {k: f"{v[0]:+.4f} (t {v[1]:+.1f}, {v[2]} dates)" for k, v in out["2 by age"].items()})
    json.dump(out, open(f"{x.out}/old.json", "w"), indent=1)
    keep_rows(w, W, known, x.out)


def cmd_after(x):
    """Nothing here has a bar or changes the exam. It was looked at after the exam's result was known."""
    w, cal = old_world(x.bars), calendar(os.path.join(HERE, "quarter-ends.csv.gz"))
    W, S, out = weeks(w, sectors(len(w["names"]))), followed(w, legs("old", w)), {}
    known = found_by_volume(w, cal)[0]
    news = lambda i, n: strength(w, known, i, n)                             # noqa: E731
    fresh = lambda i, n: np.where(i - known[i][n] <= AHEAD, news(i, n), np.nan)      # noqa: E731
    out["leak: read five sessions early"] = exam(w, W, lambda i, n: strength(w, known, i, n) if i + 5 >= len(known) else np.where(known[i + 5][n] > i, w["news"][np.maximum(known[i + 5][n], 0), n], news(i, n)), S)
    out["as in the exam, 60-session books"] = exam(w, W, news, S)
    out["books held 20 sessions"] = exam(w, W, news, S, hold=20)
    out["only news up to 20 sessions old, books held 20 sessions"] = exam(w, W, fresh, S, hold=20)
    for k, v in out.items():
        show_exam(f"== {k} (cost {v['cost']:.2f})", v)
    year = {}
    for d in W:
        year.setdefault(w["days"][d["i"]][:4], []).append(corr(place(news(d["i"], d["list"])), d["after"]))
    out["order by year"] = {y: round(float(np.mean(v)), 4) for y, v in year.items()}
    print("order by year", out["order by year"])
    json.dump(out, open(f"{x.out}/after.json", "w"), indent=1)


def keep_rows(w, W, known, out):
    """One row per company and week, so that anyone can work the exam out again: the news, its age, and what followed."""
    small = lambda v, k: np.where(np.isfinite(v), np.round(np.clip(v * k, -32000, 32000)), -32768).astype("int16")      # noqa: E731
    age = lambda K: np.concatenate([np.where(K[d["i"]][d["list"]] >= 0, np.minimum(d["i"] - K[d["i"]][d["list"]], 250), -1) for d in W]).astype("int16")      # noqa: E731
    news = lambda K: small(np.concatenate([np.where(K[d["i"]][d["list"]] >= 0, w["news"][np.maximum(K[d["i"]][d["list"]], 0), d["list"]], np.nan) for d in W]), 1000)      # noqa: E731
    np.savez_compressed(f"{out}/rows-stand-in.npz", day=np.array([w["days"][d["i"]] for d in W]), at=np.repeat(np.arange(len(W)), [len(d["list"]) for d in W]).astype("int16"), names=w["names"],
                        name=np.concatenate([d["list"] for d in W]).astype("int16"), news=news(known), age=age(known), swing=small(np.concatenate([d["swing"] for d in W]), 20000),
                        size=small(np.concatenate([d["size"] for d in W]), 20000), beta=small(np.concatenate([d["beta"] for d in W]), 20000), sector=np.concatenate([d["sector"] for d in W]).astype("int8"),
                        plain=small(np.concatenate([d["plain"] for d in W]), 100), after=small(np.concatenate([d["after"] for d in W]), 20000))


def cmd_chance(x):
    w, draws, hold, news = old_world(x.bars), int(x.draws or 300), int(x.hold or HOLD), x.news or "fading"
    name = "chance" + (f"-hold-{hold}" if hold != HOLD else "") + (f"-{news}" if news != "fading" else "") + (f"-{x.label}" if x.label else "")
    v = enrich(gm.later_world(os.path.join(HERE, "..", "test-153", "later-prices.npz"), os.path.join(HERE, "..", "test-160", "board-returns.npz"), os.path.join(HERE, "..", "test-160", "vix.csv")))
    old, new = Meeting(w, legs("old", w), "2014-01-01", hold), Meeting(v, legs("later"), hold=hold)
    side = lambda m: np.array([dict((int(n), s) for d in m.S for n, s in zip(d["list"], d["sector"])).get(k, 99) for k in range(m.w["R"].shape[1])])      # noqa: E731
    Z_old, Z_new = truth(w, side(old), news), truth(v, side(new), news)
    each = {k: new.order([d[k] for d in new.S]) for k in ("learned", "price")}
    theirs = (each["learned"][0] + each["price"][0]) / 2
    out = {"hold": hold, "news": news, "order_of_the_two_legs": each, "theirs": theirs}
    fund = v["R"][:, list(v["names"]).index("QQQ")]
    fixed = {"formula": new.money([d["formula"] for d in new.inside]), "two legs": new.money([d["learned"] + d["price"] for d in new.inside], full=True)}
    fund = pm.growth(fund[fixed["two legs"].pop("days") & np.isfinite(fund)], 0.0)
    one = worthless(new, 2000)
    luck = np.maximum(one[:1000], one[1000:])
    out |= {"fixed": fixed, "QQQ_growth": fund, "luck_97.5": float(np.quantile(luck, 0.975))}
    print(f"order of the two legs on 2017 to 2026: company figures {say(each['learned'])}, prices {say(each['price'])}, average {theirs:.4f}")
    print(f"two legs together {fixed['two legs']['net']:+.2f}, today's formula {fixed['formula']:+.2f}, QQQ {fund:.1f}% a year, 97.5% of the better of two worthless grades stay below {out['luck_97.5']:+.2f} before cost", flush=True)
    W = weeks(w, sectors(len(w["names"])))
    Sold = followed(w, legs("old", w))
    out["strengths"] = {}
    for times in map(float, (x.times or "0,1,1.5,2,3").split(",")):
        share, _ = share_for(Z_new, new.S, times * theirs) if times else (0.0, 0)
        r = chance(old, new, Z_old, Z_new, share, draws, luck, fund, fixed, seed=int(10 * times))
        m = lambda k: float(np.mean([a[k] for a in r]))                      # noqa: E731
        s = {"share_of_truth": share, "order": float(np.mean([a["alone"][0] for a in r])), "pass": m("pass"), "draws": draws, "pass_without_bar_6": m("but_6"), **{k: m(k) for k in ("money_B", "money_C", "money_D", "money_plain", "net", "sentiment_adds")},
             "spread_of_net": float(np.std([a["net"] for a in r])), "bars": {b: float(np.mean([a["bars"][b] for a in r])) for b in r[0]["bars"]}, "winner": pd.Series([a["winner"] for a in r]).value_counts(normalize=True).to_dict(),
             "weights": np.mean([a["weights"] for a in r], axis=0).round(2).tolist(), "exam_on_old_years": sharpness(w, W, Sold, Z_old, share, max(30, draws // 3), seed=int(10 * times), hold=hold)}
        out["strengths"][str(times)] = s
        print(f"{times:.1f} times theirs (order {s['order']:+.4f}): passes {s['pass']:.1%} of {draws}, without bar 6 {s['pass_without_bar_6']:.1%}; money B {s['money_B']:+.2f}, C {s['money_C']:+.2f}, D {s['money_D']:+.2f}, winner {s['net']:+.2f} (spread {s['spread_of_net']:.2f}), "
              f"sentiment adds {s['sentiment_adds']:+.2f}; bars", {k: f"{b:.0%}" for k, b in s["bars"].items()}, "winner", {k: f"{b:.0%}" for k, b in s["winner"].items()}, "weights", s["weights"],
              f"| exam on old years passed {s['exam_on_old_years']['pass']:.0%}, order there {s['exam_on_old_years']['order']:+.4f}, adds {s['exam_on_old_years']['adds']:+.2f} (spread {s['exam_on_old_years']['adds_spread']:.2f})", flush=True)
    if "2.0" in out["strengths"]:
        out["line"] = bool(out["strengths"]["2.0"]["pass"] >= 0.05)
        print("a leg twice as good as theirs passes at least one time in twenty:", out["line"], "" if name == "chance" else "(shown only, the approved check is the one with 60-session books and fading news)")
    json.dump(out, open(f"{x.out}/{name}.json", "w"), indent=1)


# ---------------------------------------------------------------- question 4: the two free sources
def session_of(w, when):
    """The session in which news accepted at this New York time meets the market: the same day before 16:00, else the next."""
    day = w["days"].astype("datetime64[D]")
    t = pd.DatetimeIndex(when)
    s = np.searchsorted(day, t.normalize().to_numpy().astype("datetime64[D]"))
    same = (s < len(day)) & (day[np.minimum(s, len(day) - 1)] == t.normalize().to_numpy().astype("datetime64[D]"))
    return np.where(same & (t.hour >= 16), s + 1, s)


def cmd_sources(x):
    w, sector = old_world(x.bars), None
    sector = sectors(len(w["names"]))
    W, S, at, out = weeks(w, sector), followed(w, legs("old", w)), {str(n): k for k, n in enumerate(w["names"])}, {}
    T, N = w["R"].shape
    year = np.array([d[:4] for d in w["days"]])
    covered = lambda has: {str(y): round(float(np.mean([has[d["i"]][d["list"]].mean() for d in W if year[d["i"]] == y])), 3) for y in sorted({year[d["i"]] for d in W})}      # noqa: E731
    if x.events:
        e = pd.read_csv(x.events, dtype={"items": str}, parse_dates=["accepted"])
        e = e[e.ticker.isin(at) & (e.accepted < pd.Timestamp(LAST) + pd.Timedelta(days=1))]
        e["n"], e["s"] = e.ticker.map(at), session_of(w, e.accepted)
        e = e[(e.s >= 1) & (e.s < T)]
        results = e["items"].fillna("").str.contains(r"(?:^|,)\s*2\.02", regex=True)
        known = np.full((T, N), -1, "int32")
        known[e.s[results], e.n[results]] = e.s[results]
        known = np.maximum.accumulate(known, axis=0)
        has = (known >= 0) & (np.arange(T)[:, None] - known <= FORGET)
        cover = covered(has)
        volume = found_by_volume(w, calendar(os.path.join(HERE, "quarter-ends.csv.gz")))
        out["results days, SEC time"] = {"coverage": cover, "audit": min(cover.values()) >= 0.60, "volume_days_right": audit_days(w, *volume, list(zip(e.n[results], e.s[results], e.s[results])))["right"],
                                         "exam": exam(w, W, lambda i, n: strength(w, known, i, n), S)}
        out["where gains sit, SEC time"] = where_gains_sit(w, W, by_company(zip(e.n[results], e.s[results])), {})
        count = np.zeros((T, N))
        np.add.at(count, (e.s[~results].to_numpy(), e.n[~results].to_numpy()), 1)
        total = np.cumsum(count, axis=0)
        recent = total - np.vstack([np.zeros((AHEAD, N)), total[:-AHEAD]])
        ever = np.zeros(N, bool)
        ever[e.n.unique()] = True
        half = w["days"][W[len(W) // 2]["i"]]
        first = np.mean([corr(place(recent[d["i"]][d["list"]]), d["after"]) for d in W if w["days"][d["i"]] < half])
        sign, cover = (1 if first > 0 else -1), covered(np.repeat(ever[None], T, axis=0))
        out["company news filings"] = {"coverage": cover, "audit": min(cover.values()) >= 0.60, "direction": "more is good" if sign > 0 else "more is bad", "order_first_half": float(first),
                                       "exam": exam(w, W, lambda i, n: sign * recent[i][n].astype(float), S, after=half)}
    if x.shorts:
        z = np.load(x.shorts)
        f = lambda k: pd.DataFrame(z[k].astype(float), z["days"].astype(str), z["names"].astype(str)).reindex(index=w["days"], columns=w["names"]).to_numpy(float)      # noqa: E731
        short, total = f("short"), f("total")
        b, inside = np.load(x.bars), (w["days"] >= FIRST) & (w["days"] <= LAST)
        there = float((np.nansum(total, axis=1)[inside] > 0).mean())
        with np.errstate(all="ignore"):
            part = (total / b["v"])[inside][w["on"][inside]]
            five = pm.roll(short, 5, "sum", 4) / pm.roll(total, 5, "sum", 4)
        cover = covered(np.isfinite(five))
        fits = float(np.mean((part[np.isfinite(part)] >= 0.05) & (part[np.isfinite(part)] <= 0.70)))
        out["short-sale share"] = {"sessions_with_a_file": there, "coverage": cover, "total_between_5_and_70_percent_of_volume": fits, "audit": there >= 0.95 and min(cover.values()) >= 0.60 and fits >= 0.95,
                                   "exam": exam(w, W, lambda i, n: -five[i][n], S)}
    for k, v in out.items():
        if "exam" in v:
            show_exam(f"== {k}: coverage {v['coverage']}, audit {'passed' if v['audit'] else 'NOT passed'}" + (f", direction from the first half: {v['direction']}" if "direction" in v else ""), v["exam"])
    good = [k for k, v in out.items() if "exam" in v and v["audit"] and v["exam"]["pass"]]
    print("== passed audit and exam:", good or "none", "->", "this reopens the question of buying data" if good else "nothing here speaks for buying data")
    json.dump(out | {"passed": good}, open(f"{x.out}/sources.json", "w"), indent=1)


# ---------------------------------------------------------------- self-test on made-up markets
def fake(seed, drift=0.0, names=300, T=1900):
    """A made-up market with results days four times a year: heavy volume, a jump, and with `drift` a slow move the same way over the next 40 sessions."""
    r = np.random.default_rng(seed)
    z, vix = pm.fake(seed, names=names, T=T)
    days = pd.bdate_range("2009-06-01", periods=T)
    base, ends = np.log1p(np.nan_to_num(z["total"])), {}
    v = np.exp(r.normal(0, 0.35, (T, names))) * 1e6
    true, d = [], days.to_numpy().astype("datetime64[D]")
    for n in range(names):
        quarter = [np.datetime64("2009-03-31") + int(91.3 * k) * DAY for k in range(34)]
        ends[f"N{n}"] = [(e, k % 4 == 3) for k, e in enumerate(quarter)]
        for e, year in ends[f"N{n}"]:
            s = np.searchsorted(d, e + int(r.integers(22, 45)) * DAY)
            if s < T - 45:
                jump = r.normal(0, 0.06)
                v[s, n] *= 4.5
                base[s, n] += jump
                base[s + 1:s + 41, n] += drift * jump / 40
                true.append((n, s))
    total = np.expm1(base)
    c = 40 * np.exp(np.cumsum(base, axis=0))
    w = gm.bare(pm.world(dict(z, c=c, v=np.maximum(v, 1) * 50, total=np.vstack([np.full((1, names), np.nan), total[1:]]), lookalike=np.zeros(names, bool), days=days.strftime("%Y-%m-%d").to_numpy()), vix))
    usual = np.vstack([np.full((1, names), np.nan), pd.DataFrame(v).rolling(60, min_periods=40).median().to_numpy()[:-1]])
    w["heavy"], w["dollars"] = np.nan_to_num(v / usual), pm.roll(c * v * 50, 20, "median", 15)
    return enrich(w), ends, true


def selftest():
    w, ends, true = fake(1)
    known, windows = found_by_volume(w, ends)
    there = {(n, s) for n, s in true}
    hit = np.mean([(n, r) in there for n, a, b, r, _ in windows if r >= 0 and a > 60 and b < len(w["days"]) - 60])      # both ends of the made-up market hold no planted days
    print(f"results days found by volume: {hit:.0%} right")
    assert hit > 0.95
    cut = 900                                                                # nothing later may change what was known
    late = dict(w, heavy=np.vstack([w["heavy"][:cut], w["heavy"][cut:] * np.random.default_rng(3).uniform(0, 9, w["heavy"][cut:].shape)]))
    assert (found_by_volume(late, ends)[0][:cut] == known[:cut]).all()
    print("a results day known on a date does not depend on later volume")
    sector = np.random.default_rng(2).integers(0, 8, len(w["names"]))

    def two(W, seed):                                                        # two legs that know nothing
        r = np.random.default_rng(seed)
        a, b = r.normal(size=(2, len(w["names"])))
        return [dict(d, learned=place(a[d["list"]]), price=place(b[d["list"]])) for d in W]
    span = dict(start="2010-09-01", stop="2016-06-30")
    passed = []
    for seed in range(4):
        w, ends, _ = fake(10 + seed)
        W, k = weeks(w, sector, **span), found_by_volume(w, ends)[0]
        v = exam(w, W, lambda i, n: strength(w, k, i, n), two(W, seed))
        passed.append(v["pass"])
        print(f"no drift, seed {seed}: order {say(v['order'])}, adds {v['adds'][0]:+.2f}, pass {v['pass']}")
    assert not any(passed)
    w, ends, _ = fake(20, drift=0.6)
    W, k = weeks(w, sector, **span), found_by_volume(w, ends)[0]
    P = [{"i": d["i"], "list": d["list"][d["jumpy"]], "best": d["list"][d["jumpy"]][:20]} for d in W]
    b = Books(w, [p["i"] for p in P], [p["list"] for p in P])
    (r, cost), (q, paid) = b.run([np.arange(20)] * len(P)), gm.track(w["R"], P, "best")
    assert np.allclose(r, q, equal_nan=True) and np.isclose(cost, paid) and np.allclose(b.base, gm.track(w["R"], P, "list", cost=False)[0], equal_nan=True)
    print("the books equal those of #160")
    v = exam(w, W, lambda i, n: strength(w, k, i, n), two(W, 5))
    print(f"planted drift: order {say(v['order'])}, big winners {v['winners']:.1f}%, big losers {v['losers']:.1f}%, adds {v['adds'][0]:+.2f}, pass {v['pass']}")
    assert v["pass"]
    Z = truth(w, sector)
    share, _ = share_for(Z, W, 0.03)
    got = np.mean([np.mean([corr(place(f(d["i"], d["list"])), d["after"]) for d in W]) for s in range(30) for f in [made_up(Z, share, np.random.default_rng(s))]])
    print(f"made-up sentiment asked for an order of 0.030: {got:.3f}")
    assert abs(got - 0.03) < 0.006
    assert np.allclose(bounded([0.9, 0.05, 0.05], np.full(3, 0.2), np.full(3, 0.5)), [0.5, 0.25, 0.25]) and np.allclose(bounded([1, 1, 1], np.full(3, 0.2), np.full(3, 0.5)), 1 / 3)
    x = np.random.default_rng(1).normal(size=(80, 200, 3))
    v = learn_weights(list(x), [a[:, 0] + 0.2 * a[:, 1] + 5 * np.random.default_rng(k).normal(size=200) for k, a in enumerate(x)])
    print("weights when the first leg is far better:", v.round(2))
    assert v[0] == v.max() and abs(v.sum() - 1) < 1e-9 and v.min() >= 0.2 - 1e-9 and v.max() <= 0.6 + 1e-9
    d = {"learned": np.arange(10.0), "price": np.arange(10.0)[::-1]}
    assert (np.argsort(-roles(d, np.arange(10.0)))[:3] == [7, 6, 5]).all()   # 9 and 8 struck out by prices, 1 and 0 by figures
    u = {"days": np.array(["2016-01-04", "2016-01-05", "2016-01-06", "2016-01-07", "2016-01-08", "2016-01-11"])}
    assert list(session_of(u, ["2016-01-05 08:00", "2016-01-05 16:05", "2016-01-08 17:00", "2016-01-09 09:00"])) == [1, 2, 5, 5]
    print("self-test passed")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=["selftest", "bars", "days", "old", "after", "chance", "sources"])
    for k in ("--archive", "--bars", "--sec", "--events", "--shorts", "--draws", "--hold", "--news", "--times", "--older", "--label"):
        a.add_argument(k)
    a.add_argument("--out", default=".")
    x = a.parse_args()
    if x.what == "bars":
        return make_bars(x.archive, x.out)
    return {"selftest": lambda _: selftest(), "days": cmd_days, "old": cmd_old, "after": cmd_after, "chance": cmd_chance, "sources": cmd_sources}[x.what](x)


if __name__ == "__main__":
    main()
