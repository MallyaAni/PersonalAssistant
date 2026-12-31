#!/usr/bin/env python3
"""Test #175, piece 2: a technical analyst that sees the turn before the cross. Day, week and month, each alone and together.

  python3 analyst.py selftest
  python3 analyst.py look --bars bars-fair.npz --rows rows-fair                                     the study years only
  python3 analyst.py run  --bars bars-fair.npz --rows rows-fair --fresh-bars bars-fresh.npz --fresh-rows rows-fresh --third google.npz --out DIR            the three other sets, once

What is measured: analysis-rules.md. Signs, scores and bars: ../test-175-registration.md
"""
import argparse
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", k) for k in ("test-173", "test-174")]
import exits as x  # noqa: E402
import fresh as fr  # noqa: E402

p, s, f, fg, place, zero, corr = fr.p, fr.s, fr.f, fr.fg, fr.place, fr.zero, fr.s.corr
HORIZONS = (5, 10, 20, 60)
FRAMES = {"day": (1, 130, 50), "week": (5, 130, 50), "month": (21, 60, 36)}  # sessions a bar, bars used, bars needed for the 50
LINES = ("price over 9", "9 over 21", "21 over 50")
EARLY = ("slope", "curve", "gap 9/21 opening", "gap 21/50 opening", "price pulling away", "gap 21/50 in five bars")
VOLUME = ("over VWAP day", "over VWAP week", "over VWAP month", "buying day", "buying week", "buying month", "volume rising")
RANGE = ("range shrinking",)
TURN = {k: 1 for k in FRAMES}                                                # set to -1 by the rule for looking, see SIGNS
SIGNS = os.path.join(HERE, "signs.json")


# ---------------------------------------------------------------- readings
def ema(bars, seen, n):
    """Exponential average of the newest bar. bars: newest first, one column a company. seen: bars that exist."""
    w = (1 - 2 / (n + 1)) ** np.arange(len(bars))[:, None] * seen
    return (w * bars).sum(0) / np.maximum(w.sum(0), 1e-12)


def frame(path, first, i, names, swing, step, use, need):
    """The nine readings of one frame at session i, in units of the usual move of one bar. Nothing after session i is touched."""
    k = i - step * np.arange(use + 7)
    k = k[k >= 0]
    B, S = path[np.ix_(k, names)], (k[:, None] >= first[names][None, :]).astype(float)
    age, unit = S.sum(0), swing * step ** 0.5
    e = {(n, back): ema(B[back:back + use], S[back:back + use], n) for n in (9, 21, 50) for back in (0, 3, 6) if len(B) > back}
    if (50, 6) not in e:
        return {r: np.full(len(names), np.nan) for r in (*LINES, *EARLY)} | {"g50": np.full(len(names), np.nan), "g50 before": np.full(len(names), np.nan)}
    g9, g50 = (lambda b: e[9, b] - e[21, b]), (lambda b: e[21, b] - e[50, b])
    out = {"price over 9": B[0] - e[9, 0], "9 over 21": g9(0), "21 over 50": g50(0), "slope": e[21, 0] - e[21, 3], "curve": e[21, 0] - 2 * e[21, 3] + e[21, 6], "gap 9/21 opening": g9(0) - g9(3),
           "gap 21/50 opening": g50(0) - g50(3), "price pulling away": (B[0] - e[21, 0]) - (B[3] - e[21, 3]), "gap 21/50 in five bars": g50(0) + 5 / 3 * (g50(0) - g50(3)), "g50": g50(0), "g50 before": g50(3)}
    long = {"21 over 50", "gap 21/50 opening", "gap 21/50 in five bars", "g50", "g50 before"}
    return {r: np.where(age >= (need + 6 if r in long else 27), v / unit, np.nan) for r, v in out.items()}


def with_volume(E, c, v):
    """Money traded each day and running sums, where prices and volume of the day are known."""
    money = np.nan_to_num(np.asarray(c, float) * np.asarray(v, float))
    P = np.exp(E["path"])
    r = np.diff(E["path"], axis=0, prepend=E["path"][:1])
    run = lambda a: np.vstack([np.zeros((1, a.shape[1])), np.cumsum(a, axis=0)])                      # noqa: E731
    E["money"], E["pieces"], E["signed"] = run(money), run(money / P), run(money * np.sign(r))
    return E


def volume(E, i, names):
    take = lambda a, n: a[i + 1][names] - a[max(0, i + 1 - n)][names]        # noqa: E731
    out = {}
    with np.errstate(all="ignore"):
        for k, n, m in (("day", 20, 20), ("week", 100, 60), ("month", 250, 120)):
            out[f"over VWAP {k}"] = (E["path"][i][names] - np.log(take(E["money"], n) / take(E["pieces"], n))) / E["now"] / n ** 0.5
            out[f"buying {k}"] = take(E["signed"], m) / take(E["money"], m)
        out["volume rising"] = np.log(take(E["money"], 10) / 10) - np.log(take(E["money"], 60) / 60)
    return {k: np.where(np.isfinite(a), a, np.nan) for k, a in out.items()}


def read(E):
    """Every reading of every date as a place in the list of the day, pointed upwards, and the raw gaps the crosses need."""
    path, first, shift = E["path"], E["first"], E["shift"]
    r = np.diff(path, axis=0, prepend=path[:1])
    for d in E["dates"]:
        i, n = d["i"] + shift, d["list"]
        E["now"] = d["raw_swing"]
        up = np.zeros(len(n))
        for k, (step, use, need) in FRAMES.items():
            v = frame(path, first, i, n, d["raw_swing"], step, use, need)
            for q in (*LINES, *EARLY):
                d[f"{k} {q}"] = place(v[q])
            d[f"{k} g50"], d[f"{k} g50 before"] = v["g50"], v["g50 before"]
            up += sum(np.nan_to_num(np.sign(v[q]), nan=0.0) for q in LINES)
        d["alignment"] = up
        d["range shrinking"] = place(-np.log(np.maximum(r[i - 9:i + 1][:, n].std(0), 1e-6) / d["raw_swing"]))
        if "money" in E:
            for k, v in volume(E, i, n).items():
                d[k] = place(v)
    return E


def together(d, keys):
    z = np.column_stack([d[k] for k in keys])
    return place(np.where(np.isfinite(z).sum(1) >= (len(keys) + 1) // 2, np.nanmean(np.where(np.isfinite(z), z, np.nan), 1), np.nan))


def scores(E, turn, dropped):
    """Lines and early readings on each frame and together, alignment, volume. turn: frames read the other way round. dropped: readings left out of their score."""
    for d in E["dates"]:
        for kind, names in (("lines", LINES), ("early", EARLY)):
            for k in FRAMES:
                d[f"{kind}, {k}"] = turn[f"{kind}, {k}"] * together(d, [f"{k} {q}" for q in names if f"{k} {q}" not in dropped])
            d[f"{kind}, all"] = place(sum(zero(d[f"{kind}, {k}"]) for k in FRAMES))
        if "money" in E:
            d["volume"] = together(d, [k for k in VOLUME if k not in dropped])
    return E


# ---------------------------------------------------------------- the learned score: weights from the evidence alone
FEATURES = (*[f"{k} {q}" for k in FRAMES for q in (*LINES, *EARLY)], *RANGE)


def rows_of(E):
    out = []
    for d in E["dates"]:
        y = d["after 20"]
        i = d["i"] + 21
        out.append((str(E["w"]["days"][i]) if i < len(E["w"]["days"]) else "9999", np.column_stack([zero(d[k]) for k in FEATURES]), None if y is None else zero(y)))
    return out


def ridge(rows):
    X, y = np.vstack([r[1] for r in rows]), np.concatenate([r[2] for r in rows])
    return np.linalg.solve(X.T @ X + 0.3 * len(X) / 12 * np.eye(X.shape[1]), X.T @ y)


def learned(E, past):
    """Each January a new ridge regression on every row, of any set given, whose 20-session answer was complete by November 25. Returns the weights by year."""
    done, W = np.array([r[0] for r in past]), {}
    for d in E["dates"]:
        y = d["day"][:4]
        if y not in W:
            use = [r for r, k in zip(past, done < f"{int(y) - 1}-11-26") if k and r[2] is not None]
            W[y] = ridge(use) if len(use) >= 100 else None
        d["learned"] = np.full(len(d["list"]), np.nan) if W[y] is None else place(np.column_stack([zero(d[k]) for k in FEATURES]) @ W[y])
    return W


# ---------------------------------------------------------------- crosses: seen coming, avoided, entered, sold
def bar_lines(E):
    """Completed calendar bars: gap 9/21 and gap 21/50 on day, week and month, one line a bar, with the session each bar ends on."""
    path, first, shift = E["path"], E["first"], E["shift"]
    days = np.asarray(E.get("all days", E["w"]["days"])).astype("datetime64[D]")
    keys = {"day": np.arange(len(days)), "week": (days.astype(int) + 3) // 7, "month": days.astype("datetime64[M]").astype(int)}
    out = {}
    for k, key in keys.items():
        end = np.where(np.append(key[1:] != key[:-1], k == "day"))[0]
        b, born = path[end], np.searchsorted(end, first)
        e = {n: x.ema(b, n, born) for n in (9, 21, 50)}
        age = np.arange(len(end))[:, None] - born[None, :]
        need = 36 if k == "month" else 50
        out[k] = (end - shift, np.where(age >= 27, e[9] - e[21], np.nan), np.where(age >= need, e[21] - e[50], np.nan))
    return out


def ahead(g):
    """Where the gap will stand in five bars if the last three go on."""
    before = np.vstack([np.full((3, g.shape[1]), np.nan), g[:-3]])
    return g + 5 / 3 * (g - before)


def spread(E, end, bars, fill):
    """A reading of completed bars, carried forward to every session of the era."""
    T, out = len(E["w"]["days"]), np.full((len(E["w"]["days"]), bars.shape[1]), np.nan)
    ok = (end >= 0) & (end < T)
    if (end < 0).any():
        out[0] = bars[np.where(end < 0)[0][-1]]
    out[end[ok]] = bars[ok]
    return pd.DataFrame(out.astype("float32")).ffill().to_numpy() if fill else out


def announced(E, B, frame_="week", within=8):
    """How well the early reading sees a cross of 21 under 50 (and over) coming, on completed bars, companies on the list only."""
    end, _, g = B[frame_]
    a, T = ahead(g), len(g)
    on = np.zeros(g.shape, bool)
    for k in range(T):
        if 0 <= end[k] < len(E["w"]["days"]):
            on[k] = E["w"]["on"][end[k]]
    res = {}
    for name, sign in (("down", 1), ("up", -1)):
        s_, w_ = sign * g, sign * a
        base, warn, came_b, came_w, seen, lead = 0, 0, 0, 0, [], []
        for k in range(3, T - within):
            safe = on[k] & (s_[k] > 0) & np.isfinite(w_[k])
            later = (s_[k + 1:k + 1 + within] < 0).any(0)
            call = safe & (w_[k] < 0)
            base, warn, came_b, came_w = base + (safe & ~call).sum(), warn + call.sum(), came_b + (safe & ~call & later).sum(), came_w + (call & later).sum()
        for k in range(12, T):
            cross = on[k] & (s_[k] < 0) & (s_[k - 1] > 0)
            for c in np.where(cross)[0]:
                n = 0
                while n < 12 and w_[k - 1 - n, c] < 0 and s_[k - 1 - n, c] > 0:
                    n += 1
                seen.append(n > 0)
                lead.append(n)
        res[name] = {"crosses": len(seen), "announced at least a bar before": float(np.mean(seen)), "middle lead in bars": float(np.median(lead)), "two bars or more": float(np.mean(np.array(lead) >= 2)),
                     f"cross within {within} bars after a warning": came_w / max(warn, 1), "without one": came_b / max(base, 1), "warnings": int(warn)}
    return res


GROUPS = ("week 21 under 50", "week 21 under 50, new", "week 21 under 50 announced", "day 21 under 50, new", "all lines down", "week 21 over 50, new", "week 21 over 50 announced", "day 21 over 50, new", "all lines up")


def groups(E, B):
    """At each date: who stands where. new: crossed within the last four weeks (day: five sessions). announced: not crossed yet, but in five bars if it goes on."""
    L = {}
    for k in ("day", "week"):
        end, _, g = B[k]
        n = 4 if k == "week" else 5
        old = np.vstack([np.full((n, g.shape[1]), np.nan), g[:-n]])
        L[k] = [spread(E, end, q, True) for q in (g, old, ahead(g))]
    for d in E["dates"]:
        i, n = d["i"], d["list"]
        g, old, a = (q[i][n] for q in L["week"])
        dg, dold, _ = (q[i][n] for q in L["day"])
        with np.errstate(invalid="ignore"):
            d["who"] = {"week 21 under 50": g < 0, "week 21 under 50, new": (g < 0) & (old > 0), "week 21 under 50 announced": (g > 0) & (a < 0), "day 21 under 50, new": (dg < 0) & (dold > 0), "all lines down": d["alignment"] <= -8,
                        "week 21 over 50, new": (g > 0) & (old < 0), "week 21 over 50 announced": (g < 0) & (a > 0), "day 21 over 50, new": (dg > 0) & (dold < 0), "all lines up": d["alignment"] >= 8}


def group_money(E, scope, h):
    """Weekly growth of each group less that of its list, bought every week, held h sessions, before costs."""
    G, _, _ = s.market(E)
    out, size = np.full((len(G), len(GROUPS)), np.nan), np.zeros(len(GROUPS))
    P = []
    for d in E["dates"]:
        k = s.inside(d, scope)
        P.append(([d["list"][k & d["who"][g]] for g in GROUPS], d["list"][k]))
        size += [len(q) for q in P[-1][0]]
    for t in range(len(G)):
        for j in range(len(GROUPS)):
            b = [G[t][q[0][j]].mean() - G[t][q[1]].mean() for q in P[max(0, t - h // s.WEEK + 1):t + 1] if len(q[0][j]) >= 5]
            if b:
                out[t, j] = np.mean(b)
    return 100 * 252 / s.WEEK * out, size / len(P)


EXITS = ("day 9 crosses under 21", "day 21 crosses under 50", "week 9 crosses under 21", "week 21 crosses under 50", "month 9 crosses under 21", "week 21/50 cross announced", "day 21/50 cross announced", "day and week both 21 under 50")


def exit_signals(E, B):
    """The same crosses as sell signals for the program of #173."""
    out = {}
    day = {k: spread(E, B[k][0], (B[k][1] < 0).astype(float), True) > 0 for k in B}, {k: spread(E, B[k][0], (B[k][2] < 0).astype(float), True) > 0 for k in B}
    soon = {k: spread(E, B[k][0], ((B[k][2] < 0) | (ahead(B[k][2]) < 0)).astype(float), True) > 0 for k in ("day", "week")}
    for name, state in ((EXITS[0], day[0]["day"]), (EXITS[1], day[1]["day"]), (EXITS[2], day[0]["week"]), (EXITS[3], day[1]["week"]), (EXITS[4], day[0]["month"]), (EXITS[5], soon["week"]), (EXITS[6], soon["day"]), (EXITS[7], day[1]["day"] & day[1]["week"])):
        out[name] = (state, state)
    return out


def exit_table(E, B):
    keep = x.RULES, x.signals
    x.RULES, x.signals = EXITS, lambda e: exit_signals(e, B)
    try:
        return x.summary(E)
    finally:
        x.RULES, x.signals = keep


# ---------------------------------------------------------------- the four sets
def answers(E):
    keep, p.HORIZONS = p.HORIZONS, HORIZONS
    try:
        p.answers(E)
    finally:
        p.HORIZONS = keep
    return E


def ready(E, c=None, v=None):
    for d in E["dates"]:                                                     # what the grade of #169 needs is not needed here
        for k in [k for k in d if k.startswith(("scale", "change", "charts", "daily", "weekly", "monthly", "guests", "X"))]:
            d.pop(k)
    if c is not None:
        with_volume(E, c, v)
    return read(answers(E))


def study(a):
    z = np.load(a.bars)
    return ready(f.era("old", a.bars, a.rows), z["c"], z["v"])


def later(a):
    E = f.era("later", a.bars)
    E["all days"] = np.concatenate([np.load(a.bars)["days"].astype(str)[:E["shift"]], E["w"]["days"].astype(str)])
    return ready(E)


def smaller(a):
    keep, fr.pm.world = fr.pm.world, fr.fresh_world
    try:
        E = f.era("old", a.fresh_bars, a.fresh_rows)
    finally:
        fr.pm.world = keep
    thin = [k for k, d in enumerate(E["dates"]) if len(d["list"]) < 300]
    E["dates"] = E["dates"][thin[-1] + 1:]
    z = np.load(a.fresh_bars)
    return ready(E, z["c"], z["v"])


def long_ago(a):
    E, z = x.third_era(a.third), np.load(a.third)
    for d in E["dates"]:
        d["beta"], d["size"] = place(E["w"]["beta"][d["i"]][d["list"]]), place(E["w"]["dollars"][d["i"]][d["list"]])
    days, _, q, _ = s.md.qqq()
    E["qqq"] = pd.Series(np.cumsum(np.log1p(q)), days).reindex(E["w"]["days"]).ffill().bfill().to_numpy()
    gap = [k for k in range(1, len(E["dates"])) if E["dates"][k]["i"] - E["dates"][k - 1]["i"] != s.WEEK]
    E["dates"] = E["dates"][gap[-1]:] if gap else E["dates"]
    return ready(E, z["c"], z["v"])


# ---------------------------------------------------------------- tables
def order(E, key, h, scope="all"):
    out = []
    for d in E["dates"]:
        y, k = d[f"after {h}"], s.inside(d, scope)
        v = d[key][k]
        out.append(np.nan if y is None or np.isfinite(v).sum() < 60 else corr(zero(place(v)), zero(place(y[k]))))
    return np.array(out)


def line(E, key):
    cells = []
    for h in HORIZONS:
        v = order(E, key, h)
        if np.isfinite(v).sum() < 30:
            cells.append(f"{h:2d}: too few       ")
            continue
        m, t = s.t_values(v[:, None])
        cells.append(f"{h:2d}: {m[0]:+.4f} (t {t[0]:+.1f})")
    return " | ".join(cells)


def title(E, name):
    return f"{name}: {len(E['dates'])} weekly dates, {E['dates'][0]['day']} to {E['dates'][-1]['day']}, about {np.median([len(d['list']) for d in E['dates']]):.0f} companies"


def crosses(E, name, out=None):
    B = bar_lines(E)
    print(f"\n{name}: is the weekly 21/50 cross seen coming? completed weeks")
    a = announced(E, B)
    for k, v in a.items():
        print(f"  cross {k}: {v['crosses']} of them, {100 * v['announced at least a bar before']:.0f}% announced a week or more before, {100 * v['two bars or more']:.0f}% two or more, middle lead {v['middle lead in bars']:.0f} weeks. "
              f"After a warning {100 * v['cross within 8 bars after a warning']:.0f}% cross within 8 weeks, without one {100 * v['without one']:.0f}%")
    groups(E, B)
    print("  what the stocks did afterwards against the average stock of the list, points a year before costs (t), halves")
    keep = {}
    for g in ("all", "jumpy"):
        for h in (20, 60):
            D, n = group_money(E, g, h)
            half = len(D) // 2
            for j, q in enumerate(GROUPS):
                ok = np.isfinite(D[:, j])
                if ok.sum() < 60:
                    continue
                m, t = s.t_values(D[ok, j][:, None])
                keep[f"{q} | {g} | {h}"] = {"companies": float(n[j]), "value": float(m[0]), "t": float(t[0]), "halves": [float(np.nanmean(D[:half, j])), float(np.nanmean(D[half:, j]))]}
    for g in ("all", "jumpy"):
        for q in GROUPS:
            if f"{q} | {g} | 20" in keep:
                a20, a60 = keep[f"{q} | {g} | 20"], keep[f"{q} | {g} | 60"]
                print(f"    {g:5s} {q:28s} ({a20['companies']:4.0f} a week): 20 sessions {a20['value']:+5.1f} (t {a20['t']:+.1f}) {a20['halves'][0]:+.1f} {a20['halves'][1]:+.1f} | 60 sessions {a60['value']:+5.1f} (t {a60['t']:+.1f}) {a60['halves'][0]:+.1f} {a60['halves'][1]:+.1f}")
    ex, W = exit_table(E, B)
    print("  sold on a cross instead of held 60 sessions: share sold | points a year before costs (t) | after costs (t) | worst twentieth held, sold, sold at random as often")
    for n, v in ex.items():
        print(f"    {n:40s} {100 * v['sold']:3.0f}% | {v['value']:+5.2f} (t {v['t']:+.1f}) | {v['after costs']:+5.2f} (t {v['t after costs']:+.1f}) | " + ", ".join(f"{q:.0f}" for q in v["worst twentieth"]))
    if out is not None:
        out[name] = {"announced": a, "groups": keep, "exits": ex}
    return keep, ex


def look(a):
    E = study(a)
    print(title(E, "study years"))
    print("\nevery reading, order after 5, 10, 20 and 60 sessions")
    T = {}
    for k in FRAMES:
        for q in (*LINES, *EARLY):
            print(f"  {k:5s} {q:24s} " + line(E, f"{k} {q}"))
    for q in (*RANGE, *VOLUME, "alignment"):
        print(f"  {q:30s} " + line(E, q))
    plain = {f"{kind}, {k}": 1 for kind in ("lines", "early") for k in FRAMES}
    scores(E, plain, ())
    t20 = lambda key: float(s.t_values(order(E, key, 20)[:, None])[1][0])   # noqa: E731
    turn = {k: -1 if t20(k) < -2 else 1 for k in plain}                      # rule 2
    dropped = [f"{k} {q}" for kind, names in (("lines", LINES), ("early", EARLY)) for k in FRAMES for q in names if turn[f"{kind}, {k}"] * t20(f"{k} {q}") < -2]          # rule 3
    dropped += [k for k in VOLUME if t20(k) < -2]
    print("\nturned round by rule 2:", [k for k, v in turn.items() if v < 0] or "none", "| dropped by rule 3:", dropped or "none")
    json.dump({"turn": turn, "dropped": dropped}, open(SIGNS, "w"), indent=1)
    scores(E, turn, dropped)
    past = rows_of(E)
    learned(E, past)
    print("\nscores")
    for k in (*plain, "lines, all", "early, all", "alignment", "volume", "learned"):
        print(f"  {k:16s} " + line(E, k))
    w = ridge([r for r in past if r[2] is not None])
    print("\nweights of the learned score from all study years, largest first: " + ", ".join(f"{FEATURES[j]} {100 * w[j] / np.abs(w).sum():+.0f}%" for j in np.argsort(-np.abs(w))[:12]))
    crosses(E, "study years")


# ---------------------------------------------------------------- the other sets, once
RANKED = (*[f"{kind}, {k}" for kind in ("lines", "early") for k in (*FRAMES, "all")], "alignment", "learned")
AVOID, ENTER, SHARE = GROUPS[:5], GROUPS[5:], 0.025 / 3                      # three questions share the 2.5%


def money(E, key, h):
    """Best less worst fifth before costs and best fifth less list after costs, points a year, with halves."""
    o, r, q, _ = p.fifths(E, key, h)
    D = 100 * 252 / s.WEEK * np.column_stack([o[:, 0] - o[:, 1], r - o[:, 2], r - q])
    ok = np.isfinite(D).all(1)
    if ok.sum() < 60:
        return None
    m, t = s.t_values(D[ok])
    cut = ok.nonzero()[0] < len(D) // 2
    return {"best less worst": float(m[0]), "t": float(t[0]), "halves": [float(D[ok][cut, 0].mean()), float(D[ok][~cut, 0].mean())], "best after costs against list": float(m[1]), "t list": float(t[1]), "against QQQ": float(m[2])}


def judged(E, name, out, cost):
    """Everything about one set: order of the ten scores, their money, crosses, groups and exits."""
    s.result.__defaults__ = (cost,)
    print("\n" + "=" * 20 + f" {title(E, name)}")
    tries = {f"{k}, {h}": order(E, k, h) for k in RANKED for h in HORIZONS}
    tries = {k: v for k, v in tries.items() if np.isfinite(v).sum() >= 60}
    o = s.family(tries, np.column_stack(list(tries.values())))
    print("order (t), halves, luck does as well | best less worst fifth, points a year (t), halves | best fifth after costs against its list")
    for k, v in o.items():
        key, h = k.rsplit(", ", 1)
        v["money"] = m = money(E, key, int(h))
        print(f"  {k:18s} {v['value']:+.4f} (t {v['t']:+.1f}) {v['halves'][0]:+.3f} {v['halves'][1]:+.3f}, {100 * v['p']:5.1f}%" + (f" | {m['best less worst']:+5.1f} (t {m['t']:+.1f}) {m['halves'][0]:+.1f} {m['halves'][1]:+.1f} | {m['best after costs against list']:+.1f}" if m else ""))
    if "money" in E:
        print("  volume             " + line(E, "volume"))
    out[name] = {"order": o}
    box = {}
    crosses(E, name, box)
    out[name] |= box[name]


def set_of(a, which):
    signs = json.load(open(SIGNS))
    E = {"study": study, "later": later, "smaller": smaller, "long ago": long_ago}[which](a)
    return scores(E, signs["turn"], signs["dropped"])


def run(a):
    os.makedirs(a.out, exist_ok=True)
    past, out = [], {}
    for which, name, cost in (("long ago", "large companies, 1998 to 2010", 0.10), ("study", None, None), ("smaller", "smaller companies, 2012 to 2017", 0.25), ("later", "main list, 2017 to 2026", 0.10)):
        E = set_of(a, which)
        mine = rows_of(E)
        W = learned(E, past + mine if which != "smaller" else past)
        past += mine if which != "smaller" else []                           # the smaller companies are never trained on
        if name:
            judged(E, name, out, cost)
        else:
            tries = {f"{k}, {h}": order(E, k, h) for k in RANKED for h in HORIZONS}
            out["study"] = {"order": {k: float(s.t_values(v[:, None])[0][0]) for k, v in tries.items() if np.isfinite(v).sum() >= 60}}
            B = bar_lines(E)
            groups(E, B)
            out["study"]["groups"] = {f"{q} | {g} | {h}": float(np.nanmean(group_money(E, g, h)[0][:, j])) for g in ("all", "jumpy") for h in (20, 60) for j, q in enumerate(GROUPS)}
            out["study"]["exits"] = {k: v["value"] for k, v in exit_table(E, B)[0].items()}
        if which == "later":
            w = W[max(W)]
            out["weights"] = {FEATURES[j]: float(w[j] / np.abs(w).sum()) for j in np.argsort(-np.abs(w))}
            print("\nweights of the learned score at the last January, largest first: " + ", ".join(f"{k} {100 * v:+.0f}%" for k, v in list(out["weights"].items())[:12]))
            D = {f"{q} | {g} | {h}": (-1 if q in AVOID else 1) * group_money(E, g, h)[0][:, j] for g in ("all", "jumpy") for h in (20, 60) for j, q in enumerate(GROUPS)}
            D = {k: v for k, v in D.items() if np.isfinite(v).sum() >= 60}
            out["groups"] = s.family(D, np.column_stack(list(D.values())))
        del E
    main, rest = out["main list, 2017 to 2026"], [out[k] for k in ("smaller companies, 2012 to 2017", "large companies, 1998 to 2010")]
    passed = []
    print("\nBARS on the main list, 2017 to 2026. Luck may do as well in at most 0.8% of cases for each of the three questions")
    for k, v in main["order"].items():
        m = v["money"]
        b = {"knows": v["p"] <= SHARE and v["value"] > 0, "both halves": min(v["halves"]) > 0, "pays, both halves": m is not None and min(m["halves"]) > 0, "pays after costs": m is not None and m["best after costs against list"] > 0, "study years": out["study"]["order"].get(k, 0) > 0,
             "repeats": all(k in r["order"] and r["order"][k]["value"] > 0 for r in rest)}
        v["bars"] = {q: bool(z) for q, z in b.items()}
        passed += [f"order: {k}"] if all(b.values()) else []
    for k, v in out["groups"].items():
        sign = -1 if k.split(" | ")[0] in AVOID else 1
        b = {"knows": v["p"] <= SHARE and v["value"] > 0, "both halves": min(v["halves"]) > 0, "study years": sign * out["study"]["groups"][k] > 0, "repeats": all(k in r["groups"] and sign * r["groups"][k]["value"] > 0 for r in rest)}
        v["bars"] = {q: bool(z) for q, z in b.items()}
        passed += [("avoid: " if sign < 0 else "enter: ") + k] if all(b.values()) else []
    for k, v in main["exits"].items():
        b = {"knows": v["p"] <= SHARE and v["value"] > 0, "both halves": min(v["halves"]) > 0, "pays after costs": v["after costs"] > 0, "study years": out["study"]["exits"][k] > 0, "repeats": all(r["exits"][k]["value"] > 0 for r in rest)}
        v["bars"] = {q: bool(z) for q, z in b.items()}
        passed += [f"exit: {k}"] if all(b.values()) else []
    for name, part in (("order", main["order"]), ("avoid or enter", out["groups"]), ("exit", main["exits"])):
        best = sorted(part.items(), key=lambda kv: kv[1]["p"])[:4]
        print(f"  {name}: " + "; ".join(f"{k} t {v['t']:+.1f}, luck {100 * v['p']:.1f}%, " + ("all bars met" if all(v["bars"].values()) else "missed " + ", ".join(q for q, z in v["bars"].items() if not z)) for k, v in best))
    out["passed"] = passed
    print("\nPIECE 2:", "PASSES ALONE with " + "; ".join(passed) if passed else "DOES NOT PASS")
    json.dump(out, open(os.path.join(a.out, "results.json"), "w"), indent=1)


def weights(a):
    """After the run: the learned score's weights of every January, as the run used them, for tests on other companies (#177)."""
    past, W = [], None
    for which in ("long ago", "study", "later"):
        E = set_of(a, which)
        past += rows_of(E)
        W = learned(E, past)
        del E
    last = json.load(open(os.path.join(HERE, "results.json")))["weights"]
    w = W[max(W)]
    assert max(abs(w[k] / np.abs(w).sum() - last[q]) for k, q in enumerate(FEATURES)) < 1e-9, "not the weights of the run"
    json.dump({"features": list(FEATURES), "weights": {y: [float(v) for v in w] for y, w in W.items()}}, open(os.path.join(HERE, "weights-by-year.json"), "w"), indent=1)
    print("weights of", ", ".join(W), "written, the last ones equal those of the run")


# ---------------------------------------------------------------- self-test
def selftest():
    rng, T, N = np.random.default_rng(3), 1500, 200
    r = rng.normal(0, 0.02, (T, N))
    path = np.cumsum(r, axis=0)
    first, names, swing = np.zeros(N, int), np.arange(N), np.full(N, 0.02)
    a = frame(path, first, 1200, names, swing, 5, 130, 50)
    changed = path.copy()
    changed[1201:] += 5
    b = frame(changed, first, 1200, names, swing, 5, 130, 50)
    assert all(np.array_equal(a[k], b[k]) for k in a), "a price after the day changed a reading"
    long = pd.DataFrame(path[::1]).ewm(span=21, adjust=False).mean().to_numpy()
    assert np.abs(ema(path[1200 - np.arange(400)], np.ones((400, N)), 21) - long[1200]).max() < 1e-9, "ema"
    straight = np.tile(0.01 * np.arange(T)[:, None], (1, 3))
    v = frame(straight, np.zeros(3, int), 1200, np.arange(3), np.full(3, 0.02), 1, 130, 50)
    assert np.allclose(v["curve"], 0, atol=0.02) and (v["slope"] > 1.4).all() and (v["21 over 50"] > 0).all(), "a straight climb has a slope and no curve"
    g = np.array([[3.0], [2.5], [2.0], [1.5], [1.0], [0.5], [-0.5]])
    assert ahead(g)[3, 0] < 0 < ahead(g)[3, 0] + 2.6, "a gap that closes half a unit a bar is announced"
    print("self-test passed")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=("selftest", "look", "run", "weights"))
    for k in ("--bars", "--rows", "--fresh-bars", "--fresh-rows", "--third", "--out"):
        a.add_argument(k)
    a = a.parse_args()
    {"selftest": lambda: selftest(), "look": lambda: look(a), "run": lambda: run(a), "weights": lambda: weights(a)}[a.what]()


if __name__ == "__main__":
    main()
