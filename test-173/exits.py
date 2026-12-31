#!/usr/bin/env python3
"""Test #173, piece 7: which exit helps on its own? Every stock of the fair list is bought every week and held 60 sessions. A rule may sell it earlier. The money then goes into the average stock of the same third by swing.
What a rule adds is what the sold stock did afterwards against that average.

  python3 exits.py selftest
  python3 exits.py run --bars bars-fair.npz --rows rows-fair --third google.npz --out DIR          both eras, once

Rules, groups and bars: ../test-173-registration.md
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "test-170"))
import fair as f  # noqa: E402

s = f.s
HOLD, ROUND_TRIP, LUCK = 60, 2 * s.COST / 100, 0.025
RULES = ("close below the 9-day EMA", "two closes below the 21-day EMA", "close below the 50-day average", "close below the 200-day average", "week closes below the 21-week EMA", "8% under the purchase",
         "20% under the purchase", "3 usual moves under the high", "25% under the high", "25% over the purchase", "RSI over 75", "scale falls into the lower half", "letter falls to C")
GROUPS, OWN = ("all", "jumpy"), RULES[5:10]                                  # OWN: rules that depend on the purchase itself


# ---------------------------------------------------------------- signals known at each close
def ema(x, n, first):
    """Exponential average of each column, started at its first price."""
    a, out, last = 2 / (n + 1), np.empty_like(x), x[0].copy()
    for t in range(len(x)):
        last = np.where(t <= first, x[t], last + a * (x[t] - last))
        out[t] = last
    return out


def average(x, n):
    c = np.cumsum(np.vstack([np.zeros((1, x.shape[1])), x]), axis=0)
    out = np.full_like(x, np.nan)
    out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def rsi(x, n=14):
    d = np.diff(x, axis=0, prepend=x[:1])
    up, down = (pd.DataFrame(np.maximum(k * d, 0)).ewm(alpha=1 / n, adjust=False).mean().to_numpy() for k in (1, -1))
    return 100 * up / np.maximum(up + down, 1e-12)


def signals(E):
    """For each rule that does not depend on the purchase: signal[t] = sell at the next close, state[t] = already on the selling side. Sessions of the era only."""
    x, shift, first, days = E["path"], E["shift"], E["first"], E["w"]["days"].astype("datetime64[D]")
    T = len(x) - shift
    age = np.arange(len(x))[:, None] - first[None, :]
    out = {}

    def add(name, state, need, only=None):
        state = (state & (age >= need))[shift:]
        out[name] = (state if only is None else state & only[:, None], state)
    add(RULES[0], x < ema(x, 9, first), 30)
    b = x < ema(x, 21, first)
    add(RULES[1], b & np.vstack([np.zeros((1, x.shape[1]), bool), b[:-1]]), 60)
    add(RULES[2], x < average(x, 50), 50)
    add(RULES[3], x < average(x, 200), 200)
    all_days = E.get("all days", days)
    week = (all_days.astype("datetime64[D]").astype(int) + 3) // 7            # weeks from Monday to Sunday
    ends = np.append(week[1:] != week[:-1], False)
    w = x[ends]
    low = np.zeros_like(b)
    low[ends] = w < ema(w, 21, np.searchsorted(np.where(ends)[0], first))
    low = pd.DataFrame(np.where(ends[:, None], low, np.nan)).ffill().fillna(0).to_numpy(bool)
    add(RULES[4], low, 210, ends[shift:])
    add(RULES[10], rsi(x) > 75, 30)
    N = x.shape[1]
    for name, key, bad in ((RULES[11], "scale, charts half", lambda v: v < 0), (RULES[12], "letter", lambda v: v < 1)):
        if key in E["dates"][0]:
            sig, state = np.zeros((T, N), bool), np.zeros((T, N), bool)
            for k, d in enumerate(E["dates"]):
                v = s.place(d[key]) if key != "letter" else d[key]
                hit = d["list"][bad(np.nan_to_num(v, nan=9))]
                sig[d["i"], hit] = True
                state[d["i"]: E["dates"][k + 1]["i"] if k + 1 < len(E["dates"]) else T, hit] = True
            out[name] = (sig, state)
    return out


# ---------------------------------------------------------------- what each rule does to every purchase
def third(d):
    return np.where(d["swing"] > 1 / 6, 2, np.where(d["swing"] < -1 / 6, 0, 1))


def positions(P, k, g):
    """P: log path of each purchase, purchase at 0. k: session of the sale, 0 if none. g: third by swing. Growth of the money with the rule and what the rule added, before costs."""
    m, n = len(P) - 1, np.arange(P.shape[1])
    A = np.stack([np.exp(P[m] - P)[:, g == c].mean(1) if (g == c).any() else np.ones(m + 1) for c in range(3)])         # from each session to the end: the average stock of the third
    at_sale, rest = np.exp(P[k, n]), np.exp(P[m] - P[k, n])
    gain = np.where(k > 0, at_sale * (A[g, k] - rest), 0.0)
    return np.exp(P[m]) + gain, gain, at_sale


def weekly(E, seed=173):
    """For every week, rule and group: what the rule added, before and after costs, the share sold. And the outcome of every single purchase."""
    x, S = E["w"]["path"], signals(E)
    rules = [r for r in RULES if r in S or r in OWN]
    dates, rng = [d for d in E["dates"] if d["i"] + 1 + HOLD < len(x)], np.random.default_rng(seed)
    V, C, sold, after = (np.full((len(dates), len(rules), 2), np.nan) for _ in range(4))
    end = {r: [] for r in ("held", *rules, *(f"random, {r}" for r in rules))}
    jumpy = []
    for t, d in enumerate(dates):
        e, n, g = d["i"] + 1, d["list"], third(d)
        P = x[e: e + HOLD + 1][:, n] - x[e, n]
        high, swing = np.maximum.accumulate(P, axis=0), d["raw_swing"]
        own = dict(zip(OWN, (P < np.log(0.92), P < np.log(0.80), P < high - 3 * swing, P < high + np.log(0.75), P > np.log(1.25))))
        end["held"].append(np.exp(P[HOLD]).astype("float32"))
        jumpy.append(g == 2)
        for j, r in enumerate(rules):
            hit = own[r] if r in own else S[r][0][e: e + HOLD + 1][:, n] & ~S[r][1][e, n]           # a stock that stands on the selling side at the purchase is left alone
            hit = hit[1: HOLD - 1]
            k = np.where(hit.any(0), hit.argmax(0) + 2, 0)                    # signal at the close of session k - 1, sale at the close of k
            F, gain, at_sale = positions(P, k, g)
            other = np.empty_like(k)
            for c in range(3):
                w = np.where(g == c)[0]
                other[w] = k[rng.permutation(w)]
            end[r].append(F.astype("float32"))
            end[f"random, {r}"].append(positions(P, other, g)[0].astype("float32"))
            for q, who in enumerate((np.ones(len(n), bool), g == 2)):
                V[t, j, q], sold[t, j, q] = gain[who].mean(), (k[who] > 0).mean()
                C[t, j, q] = (gain - ROUND_TRIP * at_sale * (k > 0))[who].mean()
                after[t, j, q] = gain[who & (k > 0)].mean() if (who & (k > 0)).any() else np.nan
    return {"rules": rules, "days": [d["day"] for d in dates], "before": V, "after costs": C, "sold": sold, "each sale": after, "end": {k: np.concatenate(v) for k, v in end.items()}, "jumpy": np.concatenate(jumpy)}


YEAR = 100 * 252 / HOLD


def tail(v):
    """Average result of the worst twentieth, in percent."""
    n = max(1, len(v) // 20)
    return float(100 * (np.partition(v, n)[:n].mean() - 1))


def summary(E):
    W = weekly(E)
    names = [f"{r} | {g}" for r in W["rules"] for g in GROUPS]
    D = YEAR * W["before"].reshape(len(W["days"]), -1)
    x, half = s.family(names, D), len(D) // 2
    m, t = s.t_values(YEAR * W["after costs"].reshape(len(D), -1))
    out = {}
    for k, n in enumerate(names):
        j, q = divmod(k, 2)
        r, who = W["rules"][j], W["jumpy"] if q else np.ones(len(W["jumpy"]), bool)
        out[n] = {**x[n], "after costs": float(m[k]), "t after costs": float(t[k]), "sold": float(W["sold"][:, j, q].mean()), "each sale": float(100 * np.nanmean(W["each sale"][:, j, q])),
                  "after costs, halves": [float(YEAR * W["after costs"][:half, j, q].mean()), float(YEAR * W["after costs"][half:, j, q].mean())],
                  "worst twentieth": [tail(W["end"][z][who]) for z in ("held", r, f"random, {r}")], "wide": [float(100 * W["end"][z][who].std()) for z in ("held", r, f"random, {r}")]}
    return out, W


def show(title, out, W, old=None):
    print(f"\n{title}: {len(W['days'])} weeks of purchases, {W['days'][0]} to {W['days'][-1]}, {len(W['jumpy'])} purchases")
    print("rule | group: share sold | what each sale added before costs, % | points a year before costs (t), halves | after costs (t) | luck does as well | worst twentieth of purchases, %: held, with the rule, sold at random as often")
    for n, v in out.items():
        print(f"  {n:46s} {100 * v['sold']:4.0f}% | {v['each sale']:+5.2f} | {v['value']:+5.2f} (t {v['t']:+.1f}) {v['halves'][0]:+.2f} {v['halves'][1]:+.2f} | {v['after costs']:+5.2f} (t {v['t after costs']:+.1f}) | {100 * v['p']:5.1f}% | "
              + ", ".join(f"{q:.0f}" for q in v["worst twentieth"]) + (f" | old years {old[n]['value']:+.2f} (t {old[n]['t']:+.1f})" if old and n in old else ""))


def third_era(path):
    """1998 to 2010, large US companies that still existed in 2017 (Test #154's thirty-year file). Shown only."""
    w = s.fc.old_world(path)
    seen = np.isfinite(w["R"])
    E = {"w": w, "dates": [], "path": w["path"], "shift": 0, "first": np.where(seen.any(0), seen.argmax(0), 10 ** 6)}
    for i in range(420, len(w["days"]) - 30, s.WEEK):
        if "1995-09" <= w["days"][i] <= "2010-12-31":
            n = np.where(w["on"][i] & ~w["marked"] & ~w["board"] & np.isfinite(w["x"]["swing"][i]))[0]
            if len(n) >= 150:
                E["dates"].append({"i": i, "day": str(w["days"][i]), "list": n, "swing": s.place(w["x"]["swing"][i][n]), "raw_swing": w["x"]["swing"][i][n]})
    return E


def eras(a, only=None):
    O = f.era("old", a.bars, a.rows, only)
    if only is not None:
        return O
    L = f.era("later", a.bars)
    L["all days"] = np.concatenate([O["w"]["days"][:L["shift"]], L["w"]["days"]])
    return O, L


def run(a):
    O, L = eras(a)
    old, Wo = summary(O)
    new, Wn = summary(L)
    show("old years, fair list, with the companies that failed", old, Wo)
    show("unseen years, fair list, only companies that still exist", new, Wn, old)
    left, Ws = summary(eras(a, f.alive()))
    show("old years again, only companies that still exist: what the missing losers do to an exit", left, Ws)
    if a.third:
        far, Wt = summary(third_era(a.third))
        show("1995 to 2010, large companies that still existed in 2017, no bar", far, Wt)
    passed, bars = [], {}
    for n, v in new.items():
        b = {"knows: luck does as well in at most 2.5%": v["p"] <= LUCK and v["value"] > 0, "knows in both halves": min(v["halves"]) > 0, "pays after costs": v["after costs"] > 0, "held before: same sign on old years": old[n]["value"] > 0}
        bars[n] = {k: bool(q) for k, q in b.items()}
        passed += [n] if all(b.values()) else []
    print("\nPIECE 7:", "PASSES ALONE with " + ", ".join(passed) if passed else "NO EXIT PASSES")
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        json.dump({"unseen": new, "old": old, "old, survivors only": left, "1995 to 2010": far if a.third else None, "bars": bars, "passed": passed}, open(os.path.join(a.out, "results.json"), "w"), indent=1)


# ---------------------------------------------------------------- self-test
def made_up(planted, seed):
    """300 random stocks over 1,600 sessions. planted: after a close below the 50-day average a stock falls 0.3% a day for 20 sessions."""
    rng, T, N = np.random.default_rng(seed), 1600, 300
    r = rng.normal(0, 0.02, (T, N))
    if planted:
        x, left = np.zeros((T, N)), np.zeros(N)
        for t in range(1, T):
            x[t] = x[t - 1] + r[t] - 0.003 * (left > 0)
            left = np.maximum(left - 1, 0)
            if t >= 51:
                left = np.where((x[t] < x[t - 49: t + 1].mean(0)) & (x[t - 1] >= x[t - 50: t].mean(0)), 20, left)
    else:
        x = np.cumsum(r, axis=0)
    days = np.arange(np.datetime64("2000-01-03"), np.datetime64("2000-01-03") + 3000)
    days = days[np.is_busday(days)][:T].astype(str)
    E = {"w": {"path": x, "days": days}, "path": x, "shift": 0, "first": np.zeros(N, int), "dates": []}
    for i in range(300, T - 1, 5):
        E["dates"].append({"i": i, "day": days[i], "list": np.arange(N), "swing": s.place(rng.random(N)), "raw_swing": np.full(N, 0.02)})
    return E


def selftest():
    P = np.log(np.array([[1, 1.0, 1.0], [0.9, 1.1, 1.0], [0.8, 1.2, 1.0], [0.4, 1.8, 1.0]]))
    F, gain, _ = positions(P, np.array([2, 0, 0]), np.zeros(3, int))
    assert np.allclose(gain, [0.8 * ((0.5 + 1.5 + 1.0) / 3 - 0.5), 0, 0]) and np.allclose(F, [0.4 + gain[0], 1.8, 1.0]), "sold at 0.8, the average stock ends where it was, the sold one halves"
    low = []
    for k in range(12):
        out, _ = summary(made_up(False, k))
        low.append(min(v["p"] for v in out.values()))
    out, _ = summary(made_up(True, 1))
    v = out[f"{RULES[2]} | all"]
    assert v["p"] < 0.01 and v["value"] > 0 and v["t"] > 4, "a planted fall after the 50-day average is not found"
    print(f"self-test passed. Noise reaches 5% in {np.mean(np.array(low) <= 0.05):.0%} of 12 made-up worlds. A planted fall after the 50-day average: {v['value']:+.1f} points a year (t {v['t']:+.1f}), each sale {v['each sale']:+.1f}%")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("what", choices=("selftest", "run"))
    for k in ("--bars", "--rows", "--third", "--out"):
        a.add_argument(k)
    a = a.parse_args()
    selftest() if a.what == "selftest" else run(a)


if __name__ == "__main__":
    main()
