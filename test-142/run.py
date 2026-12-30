#!/usr/bin/env python3
"""Test #142 stage runner: confirmed-close support trim vs holding.

Design is fixed in test-142-registration.md. Usage:
  python3 run_test_142.py --bars bars.csv --repo <repo root> --out results.json [--count-only]
bars.csv columns: date,open,high,low,close,volume,Name (split-adjusted).
"""
import argparse, csv, hashlib, importlib.util, json, re, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np

EXTRA_SEEN = {"NFLX", "D"}
WARM, HOLD, HOLD5, COST = 252, 20, 5, 0.10


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def ema21(c):
    out = np.full(len(c), np.nan)
    out[20] = np.mean(c[:21])
    for i in range(21, len(c)):
        out[i] = c[i] * 2 / 22 + out[i - 1] * 20 / 22
    return out


def zones_on(zv, highs, lows, close, atr):
    """Current nightly construction at one session, from pivots already confirmed."""
    def bands(points):
        out = []
        for z in zv.cluster(points, 0.5 * atr):
            lo, hi = z["lo"], z["hi"]
            if lo == hi:
                lo, hi = lo - 0.25 * atr, hi + 0.25 * atr
            out.append({"lo": round(lo, 2), "hi": round(hi, 2), "touches": z["touches"]})
        return out
    sup, res = bands(lows), bands(highs)
    support = sorted((z for z in sup if z["hi"] < close), key=lambda z: -z["hi"])[:3]
    inside = [z for z in sup + res if z["lo"] <= close <= z["hi"]]
    return {"last_close": close, "support_zones": support, "inside_zone": inside}


def one_name(job):
    name, bars, zv_path, rt_path = job
    zv = load_module("zv", zv_path)
    broken = load_module("bps", rt_path).broken_prior_support
    n = len(bars)
    c = np.array([b["close"] for b in bars])
    atrs = zv.atr_series(bars)
    hf, lf = zv.pivot_flags(bars, 5)
    ema = ema21(c)
    a, b, d20 = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    highs, lows, prior = [], [], None
    for k in range(n):
        p = k - 5                              # a pivot is known 5 sessions later
        if p >= 5:
            if hf[p]: highs.append((p, bars[p]["high"], bars[p]["date"]))
            if lf[p]: lows.append((p, bars[p]["low"], bars[p]["date"]))
        if k >= WARM and prior is not None:
            if broken(prior, c[k]) is not None:
                a[k] = True
                b[k] = c[k - 1] >= ema[k - 1]
            d20[k] = c[k] < c[k - 20:k].min() and not c[k - 1] < c[k - 21:k - 1].min()
        if k >= WARM - 1:
            prior = zones_on(zv, highs, lows, float(c[k]), atrs[k])
    up = np.zeros(n, bool); up[1:] = c[:-1] >= ema[:-1]
    atrp = np.array([np.nan if x is None else 100 * x / y for x, y in zip(atrs, c)])
    return name, c, a, b, d20, d20 & up, atrp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bars", required=True); ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--count-only", action="store_true")
    args = ap.parse_args()
    repo = Path(args.repo)
    zv_path = repo / "desk/zones-validation-2026-11-09.py"
    # Only the trigger function is needed, taken verbatim from the committed engine.
    src = (repo / "desk/risk_transfer.py").read_text()
    grab = lambda f: re.search(rf"^def {f}\(.*?(?=^def |^# ---)", src, re.S | re.M).group(0)
    rt_path = Path(args.out).with_name("_trigger_from_engine.py")
    rt_path.write_text(grab("support_zones") + "\n\n" + grab("broken_prior_support"))
    house = set(json.load(open(repo / "desk/zones_trendlines.json"))["tickers"]) | EXTRA_SEEN

    raw = {}
    for r in csv.DictReader(open(args.bars)):
        if r["Name"] in house or "" in (r["open"], r["high"], r["low"], r["close"]):
            continue
        raw.setdefault(r["Name"], []).append({"date": r["date"], **{k: float(r[k]) for k in ("open", "high", "low", "close")}})
    full = max(len(v) for v in raw.values())
    jobs = [(t, sorted(v, key=lambda x: x["date"]), str(zv_path), str(rt_path)) for t, v in sorted(raw.items()) if len(v) == full]
    dates = [b["date"] for b in jobs[0][1]]
    jobs = [j for j in jobs if [b["date"] for b in j[1]] == dates]
    with Pool() as pool:
        rows = pool.map(one_name, jobs, chunksize=4)
    names = [r[0] for r in rows]
    C = np.array([r[1] for r in rows]); sig = {k: np.array([r[i] for r in rows]) for k, i in (("A", 2), ("B", 3), ("low20", 4), ("low20_ema", 5))}
    ATRP = np.array([r[6] for r in rows])
    T = C.shape[1]; first, last = WARM, T - 1 - 1 - HOLD      # signal dates with a full outcome
    W = np.arange(first, last + 1); N = len(W)
    res = {"bars_sha256": hashlib.sha256(open(args.bars, "rb").read()).hexdigest(), "names": len(names),
           "signal_window": [dates[first], dates[last]], "sessions": N}
    for k, s in sig.items():
        e = s[:, W]; res.setdefault("counts", {})[k] = {"events": int(e.sum()), "dates": int(e.any(0).sum()),
            "share_of_name_days_pct": round(100 * float(e.mean()), 2), "per_name_per_year": round(252 * float(e.mean()), 1)}
    res["counts"]["A_already_below_ema21_pct"] = round(100 * (1 - sig["B"][:, W].sum() / sig["A"][:, W].sum()), 1)
    if args.count_only:
        json.dump(res, open(args.out, "w"), indent=1); print(json.dumps(res, indent=1)); return

    fwd = lambda h: -100 * (C[:, W + 1 + h] / C[:, W + 1] - 1) - COST
    ben20, ben5 = fwd(HOLD), fwd(HOLD5)
    atr_units = ben20 / ATRP[:, W]
    rets = C[:, 1:] / C[:, :-1] - 1; idx = np.concatenate([[1.0], np.cumprod(1 + rets.mean(0))])
    ma200 = np.array([np.nan if i < 199 else idx[i - 199:i + 1].mean() for i in range(T)]); mkt_up = (idx >= ma200)[W]
    half = np.arange(N) < N // 2

    def block_ci(e, ben, rng, L=21, draws=2000):
        s, m = (ben * e).sum(0), e.sum(0); nb = int(np.ceil(N / L)); out = []
        for _ in range(draws):
            ix = (rng.integers(0, N, nb)[:, None] + np.arange(L)).ravel() % N
            out.append(s[ix[:N]].sum() / max(1, m[ix[:N]].sum()))
        return [round(float(x), 2) for x in np.percentile(out, [2.5, 97.5])]

    mean = lambda e, ben: float((ben * e).sum() / e.sum()) if e.sum() else None
    rng = np.random.default_rng(142); res["arms"] = {}
    for k, base in (("A", "low20"), ("B", "low20_ema")):
        e = sig[k][:, W]; b0 = sig[base][:, W]; m = mean(e, ben20)
        sh = np.array([mean(np.roll(e, j, axis=1), ben20) for j in range(21, N - 20)])
        sh5 = np.array([mean(np.roll(e, j, axis=1), ben5) for j in range(21, N - 20)])
        hv = e & (ATRP[:, W] >= 3)
        r = {"events": int(e.sum()), "dates": int(e.any(0).sum()), "mean_benefit_pp": round(m, 3), "ci95_block": block_ci(e, ben20, rng),
             "win_pct": round(100 * float((ben20[e] > 0).mean()), 1), "worst_decile_pp": round(float(np.percentile(ben20[e], 10)), 2),
             "shifted_mean_pp": round(float(sh.mean()), 3), "beats_shifted_pct": round(100 * float((m > sh).mean()), 1),
             "one_line_rule_pp": round(mean(b0, ben20), 3), "one_line_rule_events": int(b0.sum()),
             "first_half_pp": round(mean(e & half, ben20), 3), "second_half_pp": round(mean(e & ~half, ben20), 3)}
        legs = [m > 0, r["beats_shifted_pct"] >= 97.5, m > mean(b0, ben20), r["first_half_pp"] > 0 and r["second_half_pp"] > 0]
        enough = r["events"] >= 300 and r["dates"] >= 100
        r["legs"] = [bool(x) for x in legs]; r["verdict"] = "PASS" if all(legs) and enough else ("FAIL" if enough else "INCONCLUSIVE")
        r["report_only"] = {"plus5_pp": round(mean(e, ben5), 3), "plus5_beats_shifted_pct": round(100 * float((mean(e, ben5) > sh5).mean()), 1),
            "atr_units": round(mean(e, atr_units), 3), "atr3pct_names_pp": round(mean(hv, ben20), 3) if hv.any() else None, "atr3pct_events": int(hv.sum()), "atr3pct_dates": int(hv.any(0).sum()),
            "market_above_200d_pp": round(mean(e & mkt_up, ben20), 3), "market_below_200d_pp": round(mean(e & ~mkt_up, ben20), 3) if (e & ~mkt_up).any() else None, "market_below_events": int((e & ~mkt_up).sum())}
        # sell 15% of what is left at every trigger, proceeds in cash
        endv = {"rule": [], "hold": [], "same_average_amount": []}; dd = {q: [] for q in endv}; left = []
        for i in range(len(names)):
            p = C[i, first:] / C[i, first]; f = np.ones(len(p)); cash = np.zeros(len(p)); sh_, ca = 1.0, 0.0
            for t in range(len(p)):
                if t >= 1 and sig[k][i, first + t - 1]:
                    q = 0.15 * sh_; sh_ -= q; ca += q * p[t] * (1 - COST / 100)
                f[t], cash[t] = sh_, ca
            w = f.mean(); left.append(sh_)
            for q, v in (("rule", f * p + cash), ("hold", p), ("same_average_amount", w * p + (1 - w))):
                endv[q].append(v[-1]); dd[q].append(100 * float((v / np.maximum.accumulate(v) - 1).min()))
        r["report_only"]["position_path"] = {q: {"mean_end_value": round(float(np.mean(endv[q])), 3), "median_worst_drawdown_pct": round(float(np.median(dd[q])), 1)} for q in endv}
        r["report_only"]["median_share_of_position_left_pct"] = round(100 * float(np.median(left)), 1)
        res["arms"][k] = r
    json.dump(res, open(args.out, "w"), indent=1); print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
