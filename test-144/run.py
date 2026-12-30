#!/usr/bin/env python3
"""Test #144 runner: destination location rules. Design fixed in test-144-registration.md.
  python3 run_test_144.py --prices p1/prices.csv p2/prices.csv p3/prices.csv --seen seen.txt --repo <root> --out results.json [--count-only]
"""
import argparse, hashlib, importlib.util, json, re, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import pandas as pd

WARM, HOLD, LAST_SIGNAL = 252, 20, "2014-01-31"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m)
    return m


def zones_on(zv, highs, lows, close, atr):
    """Nightly construction at one session from pivots already confirmed."""
    def bands(points):
        out = []
        for z in zv.cluster(points, 0.5 * atr):
            lo, hi = z["lo"], z["hi"]
            if lo == hi:
                lo, hi = lo - 0.25 * atr, hi + 0.25 * atr
            out.append({"lo": round(lo, 2), "hi": round(hi, 2)})
        return out
    sup, res = bands(lows), bands(highs)
    return {"last_close": close,
            "support_zones": sorted((z for z in sup if z["hi"] < close), key=lambda z: -z["hi"])[:3],
            "resistance_zones": sorted((z for z in res if z["lo"] > close), key=lambda z: z["lo"])[:3],
            "inside_zone": [z for z in sup + res if z["lo"] <= close <= z["hi"]]}


def location(eng, today, before, atr):
    """(at_support_and_room, breakout, room) with the engine's own functions."""
    price = today["last_close"]
    zone, state = eng.operative_support(today, price)
    if state not in ("inside", "above"):
        return False, False, np.nan
    over = [z["lo"] for z in today["resistance_zones"] if z["lo"] > price]
    room = (min(over) - price) / atr if over else np.inf
    at = (price - zone["hi"]) <= 0.5 * atr
    return at and room >= 1.5, before is not None and eng.prior_breakout(before, price, atr), room


def one_name(job):
    name, d, o, h, l, c, listed, zv_path, eng_path = job
    zv, eng = load_module("zv", zv_path), load_module("eng", eng_path)
    bars = [{"date": x, "open": a, "high": b, "low": e, "close": f} for x, a, b, e, f in zip(d, o, h, l, c)]
    n = len(bars); atrs = zv.atr_series(bars); hf, lf = zv.pivot_flags(bars, 5)
    A, B, R = np.zeros(n, bool), np.zeros(n, bool), np.full(n, np.nan)
    highs, lows, before = [], [], None
    for k in range(n):
        p = k - 5
        if p >= 5:
            if hf[p]: highs.append((p, h[p], d[p]))
            if lf[p]: lows.append((p, l[p], d[p]))
        need = listed[k] or (k + 1 < n and listed[k + 1])
        today = zones_on(zv, highs, lows, float(c[k]), atrs[k]) if need and atrs[k] else None
        if listed[k] and today is not None:
            A[k], B[k], R[k] = location(eng, today, before, atrs[k])
        before = today
    return name, A, B, R


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", nargs="+", required=True); ap.add_argument("--seen", required=True)
    ap.add_argument("--repo", required=True); ap.add_argument("--out", required=True); ap.add_argument("--count-only", action="store_true")
    a = ap.parse_args(); repo = Path(a.repo)
    zv_path = str(repo / "desk/zones-validation-2026-11-09.py")
    src = (repo / "desk/risk_transfer.py").read_text()
    grab = lambda f: re.search(rf"^def {f}\(.*?(?=^def |^# ---)", src, re.S | re.M).group(0)
    eng_path = str(Path(a.out).with_name("_location_from_engine.py"))
    Path(eng_path).write_text("\n\n".join(grab(f) for f in ("support_zones", "operative_support", "prior_breakout")))

    seen = set(Path(a.seen).read_text().split())
    df = pd.concat([pd.read_csv(p, dtype={"symbol": str}) for p in a.prices], ignore_index=True)
    df = df[~df.symbol.isin(seen)].drop_duplicates(["symbol", "date"])
    df = df[(df[["open", "high", "low", "close", "adj_close"]] > 0).all(axis=1)]
    count = df.groupby("date").size(); cal = sorted(count[count > 0.5 * count.median()].index)   # real sessions only
    df = df[df.date.isin(cal)]; pos = {x: i for i, x in enumerate(cal)}; T = len(cal)
    names, jobs, ADJ, LIST, CL = [], [], [], [], []
    for name, g in df.groupby("symbol", sort=True):
        if len(g) < WARM + 30:
            continue
        g = g.sort_values("date"); f = (g.adj_close / g.close).values
        step = np.r_[1.0, f[1:] / f[:-1]]; split = np.where((step >= 1.2) | (step <= 1 / 1.2), step, 1.0)
        scale = np.r_[np.cumprod(split[::-1])[::-1][1:], 1.0]          # splits after this bar
        o, h, l, c = (g[x].values / scale for x in ("open", "high", "low", "close"))
        r = g.adj_close.values[1:] / g.adj_close.values[:-1]
        if len(r) and (r.max() > 3 or r.min() < 0.25):
            continue
        pc = np.r_[np.nan, c[:-1]]
        atr = pd.Series(np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))).rolling(14).mean().values
        dv = pd.Series(g.close.values * g.volume.values / scale).rolling(20).median().values
        ok = (g.close.values >= 5) & (dv >= 20e6) & (atr / c >= 0.03) & (np.arange(len(g)) >= WARM)
        ix = np.array([pos[x] for x in g.date.values]); ok &= g.date.values <= LAST_SIGNAL
        if not ok.any():
            continue
        jobs.append((name, g.date.values.tolist(), o, h, l, c, ok, zv_path, eng_path)); names.append(name)
        row = np.full(T, np.nan); row[ix] = g.adj_close.values; ADJ.append(row)
        row = np.zeros(T, bool); row[ix] = ok; LIST.append(row)
        row = np.full(T, np.nan); row[ix] = c; CL.append(row)
    with Pool() as pool:
        out = pool.map(one_name, jobs, chunksize=4)
    ADJ, LIST, CL = np.array(ADJ), np.array(LIST), np.array(CL); S = {}; ROOM = np.full(LIST.shape, np.nan)
    for q in ("A", "B"):
        S[q] = np.zeros(LIST.shape, bool)
    for i, (nm, A, B, R) in enumerate(out):
        ix = np.array([pos[x] for x in jobs[i][1]]); S["A"][i, ix], S["B"][i, ix], ROOM[i, ix] = A, B, R
    prev = pd.DataFrame(CL.T).ffill(limit=3).T.values
    roll = lambda w, fn: getattr(pd.DataFrame(prev.T).rolling(w), fn)().T.values
    hi20, lo20 = roll(20, "max"), roll(20, "min")
    with np.errstate(all="ignore"):
        S["A_line"] = LIST & ((CL - lo20) / (hi20 - lo20) <= 0.2)
        ph = np.c_[np.full((len(CL), 1), np.nan), hi20[:, :-1]]; above = CL > ph
        S["B_line"] = LIST & above & ~np.c_[np.zeros((len(CL), 1), bool), above[:, :-1]]
    W = np.where(LIST.any(0))[0]; W = np.arange(W[0], W[-1] + 1); N = len(W)
    L = LIST[:, W]; E = {k: v[:, W] & L for k, v in S.items()}
    sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    res = {"prices_sha256": [sha(p) for p in a.prices], "names": len(names), "signal_window": [cal[W[0]], cal[W[-1]]], "sessions": N,
           "list_size_median": int(np.median(L.sum(0))),
           "counts": {k: {"picks": int(e.sum()), "dates": int(e.any(0).sum()), "share_of_list_pct": round(100 * e.sum() / L.sum(), 1)} for k, e in E.items()}}
    if a.count_only:
        Path(a.out).write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1)); return

    def excess(h):
        with np.errstate(all="ignore"):
            fwd = 100 * (ADJ[:, W + 1 + h] / ADJ[:, W + 1] - 1)
            return fwd, fwd - np.nanmean(np.where(L, fwd, np.nan), axis=0)
    F20, X20 = excess(HOLD); F5, X5 = excess(5)

    def by_date(e, x):
        ok = e & np.isfinite(x); n = ok.sum(0)
        with np.errstate(all="ignore"):
            return np.where(n > 0, np.where(ok, x, 0).sum(0) / n, np.nan)
    mean = lambda e, x: float(np.nanmean(by_date(e, x)))
    X_all = np.where(np.isfinite(X20), X20, np.nan)
    idx = np.r_[1.0, np.cumprod(1 + np.nan_to_num(np.nanmean(np.where(LIST[:, :-1], ADJ[:, 1:] / ADJ[:, :-1] - 1, np.nan), axis=0)))]
    ma = pd.Series(idx).rolling(200).mean().values; up = (idx >= ma)[W]
    rng = np.random.default_rng(144); half = np.arange(N) < N // 2; res["arms"] = {}
    for k in ("A", "B"):
        e, line = E[k], E[k + "_line"]; m = mean(e, X20)
        sh = np.array([mean(np.roll(e, j, axis=1) & L, X20) for j in range(21, N - 20)])
        d = by_date(e, X20); boot = []
        for _ in range(2000):
            ix = (rng.integers(0, N, N // 21 + 1)[:, None] + np.arange(21)).ravel()[:N] % N; boot.append(np.nanmean(d[ix]))
        r = {"picks": int((e & np.isfinite(X20)).sum()), "dates": int(np.isfinite(d).sum()), "excess_pp": round(m, 3),
             "ci95_block": [round(float(x), 2) for x in np.percentile(boot, [2.5, 97.5])], "beats_shifted_pct": round(100 * float((m > sh).mean()), 1),
             "shifted_mean_pp": round(float(sh.mean()), 3), "one_line_rule_pp": round(mean(line, X20), 3),
             "first_half_pp": round(float(np.nanmean(d[half])), 3), "second_half_pp": round(float(np.nanmean(d[~half])), 3)}
        legs = [m > 0, r["beats_shifted_pct"] >= 97.5, m > mean(line, X20), r["first_half_pp"] > 0 and r["second_half_pp"] > 0]
        enough = r["picks"] >= 300 and r["dates"] >= 100
        r["legs"] = [bool(x) for x in legs]; r["verdict"] = "PASS" if all(legs) and enough else ("FAIL" if enough else "INCONCLUSIVE")
        r["report_only"] = {"plus5_excess_pp": round(mean(e, X5), 3), "plain_return_pct": round(mean(e, F20), 2), "list_return_pct": round(mean(L, F20), 2),
                            "market_up_pp": round(float(np.nanmean(d[up])), 3), "market_down_pp": round(float(np.nanmean(d[~up])), 3), "market_down_dates": int(np.isfinite(d[~up]).sum())}
        if k == "A":                                   # engine's ranking: most room, then 20-session strength
            with np.errstate(all="ignore"):
                rs = ADJ[:, W] / ADJ[:, W - 20] - 1
            score = np.where(e, np.minimum(ROOM[:, W], 1e6) * 1e3 + np.nan_to_num(rs), -np.inf); top = np.zeros_like(e)
            has = e.any(0); top[score.argmax(0)[has], np.where(has)[0]] = True; q = by_date(top, X20)
            r["report_only"]["engine_single_pick"] = {"dates": int(np.isfinite(q).sum()), "mean_excess_pp": round(float(np.nanmean(q)), 3),
                "median_excess_pp": round(float(np.nanmedian(q)), 3), "beats_list_pct": round(100 * float((q[np.isfinite(q)] > 0).mean()), 1)}
        res["arms"][k] = r
    Path(a.out).write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
