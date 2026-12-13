"""Test #109 MC addendum, frozen 2026-12-13. See ../test-109-mc-registration.md
Strike x expiry structures; delta is an output. Vectorized paths."""
import json, math, pathlib
import numpy as np
from scipy.stats import norm

BASE = pathlib.Path(__file__).parent
R = 0.04
N = 20000
STEPS = 504
STRIKES = [-0.10, -0.20, -0.30]
EXPIRIES = [45, 180, 365, 730]  # calendar days
SLEEVES = [300, 500]

def bs_put(S, K, T, sigma):
    T = np.maximum(T, 1e-6); sigma = np.maximum(sigma, 1e-4)
    d1 = (np.log(S / K) + (R + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    return K * np.exp(-R * T) * norm.cdf(-d2) - S * norm.cdf(-d1)

def bs_put_delta(S, K, T, sigma):
    T = np.maximum(T, 1e-6)
    d1 = (np.log(S / K) + (R + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
    return norm.cdf(d1) - 1.0

def gen_paths(sigma_bar, drift_mix=(0.45, 0.35, 0.20), seed=109):
    rng = np.random.default_rng(seed)
    regime = rng.choice(3, size=N, p=drift_mix)  # 0 bull 1 flat 2 bear
    mu = np.zeros((N, STEPS))
    mu[regime == 0, :] = 0.25
    mu[regime == 2, :126] = -0.35
    phi, eta_sd = 0.97, 0.08
    ln_sig = np.full(N, math.log(sigma_bar))
    sig = np.empty((N, STEPS))
    for t in range(STEPS):
        ln_sig = (1 - phi) * math.log(sigma_bar) + phi * ln_sig + eta_sd * rng.standard_normal(N)
        sig[:, t] = np.exp(ln_sig)
    z = rng.standard_normal((N, STEPS))
    jumps = (rng.random((N, STEPS)) < 2 / 252) * rng.normal(-0.05, 0.06, (N, STEPS))
    r = (mu + 2 * 0.05) / 252 - 0.5 * sig**2 / 252 + sig / np.sqrt(252) * z + jumps  # drift comp: mu = total E[ret] incl jumps
    logp = np.cumsum(r, axis=1)
    price = 100.0 * np.exp(np.hstack([np.zeros((N, 1)), logp]))  # t=0..504
    return price, regime

def iv_path(price, sigma_bar, vrp=1.15):
    cum = np.log(price / 100.0)
    lev = np.exp(-0.6 * np.minimum(cum, 0))
    iv = vrp * sigma_bar * np.clip(lev, 0.7, 2.2)
    return iv

def simulate_structure(price, iv, strike_dist, expiry_days, sleeve, mgmt=False):
    """Wealth path (N x 505) in $ on 1000 sh @100 norm. Returns dict."""
    K = 100.0 * (1 + strike_dist)
    T0 = expiry_days / 365.0
    skew_add = { -0.10: 0.06, -0.20: 0.10, -0.30: 0.14 }[strike_dist] * \
        min(1.0, math.sqrt(180 / expiry_days))
    iv_entry = iv[:, 0] + skew_add
    entry_delta = bs_put_delta(100.0, K, T0, iv_entry)
    mid = bs_put(100.0, K, T0, iv_entry)
    bid = mid * 0.93
    contracts = sleeve / 100.0
    shares = np.full(N, 1000.0 - sleeve)
    cash = sleeve * 100.0 * (1 - 0.00075) + bid * 100 * contracts - 0.65 * contracts
    alive = np.ones(N, bool)
    assigned = np.zeros(N, bool); exited = np.zeros(N, bool)
    wealth = np.empty((N, STEPS + 1))
    delta_path = {}
    exp_step = min(STEPS, round(expiry_days * 252 / 365))
    for t in range(STEPS + 1):
        s = price[:, t]
        if t > 0 and alive.any():
            tau = max((expiry_days - t * 365 / 252) / 365.0, 0.0)
            if t >= exp_step:
                itm = alive & (s < K)
                otm = alive & (s >= K)
                shares[itm] += contracts * 100
                cash[itm] -= contracts * 100 * K
                assigned[itm] = True
                shares[otm] += contracts * 100
                cash[otm] -= contracts * 100 * s[otm] * (1 + 0.00075)
                alive[:] = False
            else:
                iv_t = iv[:, t] + skew_add * math.sqrt(max(tau, 0.01) / T0)
                val = bs_put(s, K, tau, iv_t)
                intr = np.maximum(K - s, 0)
                early = alive & (s < K) & ((val - intr) < K * (1 - math.exp(-R * tau)))
                if early.any():
                    shares[early] += contracts * 100
                    cash[early] -= contracts * 100 * K
                    assigned[early] = True; alive[early] = False
                if mgmt:
                    ask = val * 1.07
                    take = alive & (ask <= 0.5 * bid)
                    if take.any():
                        cash[take] -= ask[take] * 100 * contracts + 0.65 * contracts
                        shares[take] += contracts * 100
                        cash[take] -= contracts * 100 * s[take] * (1 + 0.00075)
                        exited[take] = True; alive[take] = False
        v = cash + shares * s
        if alive.any():
            tau = max((expiry_days - t * 365 / 252) / 365.0, 0.0)
            if tau > 0:
                iv_t = iv[:, t] + skew_add * math.sqrt(tau / T0)
                v = v - alive * contracts * 100 * bs_put(s, K, tau, iv_t)
        wealth[:, t] = v
        if t in (60, 252) or t == exp_step:
            tau = max((expiry_days - t * 365 / 252) / 365.0, 1e-4)
            iv_t = iv[:, t] + skew_add
            d = bs_put_delta(s, K, tau, iv_t)
            delta_path[t] = dict(median=float(np.median(np.abs(d[alive]))) if alive.any() else None,
                                 alive_frac=float(alive.mean()))
    return dict(wealth=wealth, entry_delta=float(np.median(np.abs(entry_delta))),
                premium_pct_sleeve=float(np.median(bid / 100.0)),
                assigned_rate=float(assigned.mean()), exited_rate=float(exited.mean()),
                delta_path=delta_path)

def maxdd(wealth):
    peak = np.maximum.accumulate(wealth, axis=1)
    return (wealth / peak - 1).min(axis=1)

def classify(price):
    end_ret = price[:, -1] / 100 - 1
    trough = price.min(axis=1) / 100 - 1
    scen = np.empty(N, dtype=object)
    scen[:] = "flat_chop"
    scen[(end_ret < -0.15) & (end_ret >= -0.30)] = "grind_down"
    scen[end_ret < -0.30] = "crash"
    scen[(trough < -0.40) & (end_ret >= -0.15) & (end_ret <= 0.30)] = "crash_recovery"
    scen[end_ret > 0.30] = "rally"
    return scen

SCEN = ["rally", "flat_chop", "grind_down", "crash", "crash_recovery"]

def run_regime(sigma_bar, label, drift_mix=(0.45, 0.35, 0.20), vrp=1.15, seed=109):
    price, regime = gen_paths(sigma_bar, drift_mix, seed)
    iv = iv_path(price, sigma_bar, vrp)
    scen = classify(price)
    hold_w = 1000.0 * price
    hold_dd = maxdd(hold_w)
    out = {"label": label, "sigma": sigma_bar, "vrp": vrp, "drift_mix": drift_mix,
           "hold": dict(mean_wealth=float(hold_w[:, -1].mean() / 1000),
                        median_wealth=float(np.median(hold_w[:, -1]) / 1000),
                        mean_dd=float(hold_dd.mean())),
           "scenario_freq": {s: float((scen == s).mean()) for s in SCEN},
           "cells": {}}
    cash_w = {}
    for sleeve in SLEEVES + [150]:
        cw = (1000 - sleeve) * price + sleeve * 100 * (1 - 0.00075)
        cash_w[sleeve] = cw
        out[f"cash{int(sleeve/10)}"] = dict(
            mean_wealth=float(cw[:, -1].mean() / 1000),
            median_wealth=float(np.median(cw[:, -1]) / 1000),
            mean_dd=float(maxdd(cw).mean()))
    cells = [(k, e, s, False) for k in STRIKES for e in EXPIRIES for s in SLEEVES]
    cells += [(-0.20, 365, 150, False)]
    cells += [(k, 365, s, True) for k in STRIKES for s in SLEEVES]
    for (k, e, s, mg) in cells:
        nm = f"K{int(k*100)}_{e}d_s{int(s/10)}" + ("_mgmt" if mg else "")
        res = simulate_structure(price, iv, k, e, s, mgmt=mg)
        w = res["wealth"]; dd = maxdd(w)
        cw = cash_w[s]
        cell = dict(
            entry_delta=res["entry_delta"], premium_pct_sleeve=res["premium_pct_sleeve"],
            assigned_rate=res["assigned_rate"], exited_rate=res["exited_rate"],
            delta_path={str(t): v for t, v in res["delta_path"].items()},
            mean_wealth=float(w[:, -1].mean() / 1000),
            median_wealth=float(np.median(w[:, -1]) / 1000),
            p5_wealth=float(np.percentile(w[:, -1], 5) / 1000),
            cvar5=float(np.sort(w[:, -1])[: N // 20].mean() / 1000),
            mean_dd=float(dd.mean()), dd_p95_worst=float(np.percentile(dd, 5)),
            dd_improve=float(dd.mean() - hold_dd.mean()),
            vs_cash_mean=float((w[:, -1] - cw[:, -1]).mean() / 1000),
            p_beat_cash=float((w[:, -1] > cw[:, -1]).mean()),
            p_beat_hold=float((w[:, -1] > hold_w[:, -1]).mean()),
            wealth60_mean=float(w[:, 60].mean() / 1000),
            dd60_improve=float(maxdd(w[:, :61]).mean() - maxdd(hold_w[:, :61]).mean()),
            scenarios={})
        for sc in SCEN:
            m = scen == sc
            if m.sum() == 0: continue
            cell["scenarios"][sc] = dict(
                freq=float(m.mean()),
                vs_hold=float((w[m, -1] - hold_w[m, -1]).mean() / 1000),
                vs_cash=float((w[m, -1] - cw[m, -1]).mean() / 1000),
                mean_wealth=float(w[m, -1].mean() / 1000))
        out["cells"][nm] = cell
        print(f"{label} {nm:18s} d0 {cell['entry_delta']:.2f} prem% {100*cell['premium_pct_sleeve']:5.1f} "
              f"W {cell['mean_wealth']:7.1f} med {cell['median_wealth']:7.1f} DD {100*cell['mean_dd']:6.1f}% "
              f"DDimp {100*cell['dd_improve']:+5.2f}pp vsCash {cell['vs_cash_mean']:+6.1f} "
              f"P>cash {cell['p_beat_cash']:.2f} P>hold {cell['p_beat_hold']:.2f} asgn {cell['assigned_rate']:.2f}",
              flush=True)
    print(label, "Hold W", out["hold"], "scen", out["scenario_freq"])
    return out

def main():
    results = {}
    results["typical50"] = run_regime(0.50, "typical50")
    results["anilike110"] = run_regime(1.10, "anilike110")
    # sensitivities on typical regime
    results["typical50_vrp100"] = run_regime(0.50, "typical50_vrp100", vrp=1.00)
    results["typical50_bearheavy"] = run_regime(0.50, "typical50_bearheavy",
                                                drift_mix=(0.30, 0.40, 0.30))
    results["anilike110_vrp100"] = run_regime(1.10, "anilike110_vrp100", vrp=1.00)
    # bars
    bars = {}
    for nm in results["typical50"]["cells"]:
        ok = True; detail = {}
        for reg in ("typical50", "anilike110"):
            c = results[reg]["cells"][nm]
            cash_med = results[reg][f"cash{nm.split('_s')[1].split('_')[0]}"]["median_wealth"]
            detail[reg] = dict(
                b1_dd=bool(c["dd_improve"] >= 0.01),
                b2_cash=bool(c["vs_cash_mean"] > 0 and c["p_beat_cash"] >= 0.55),
                b3_median=bool(c["median_wealth"] >= cash_med - 2.0))
            ok &= all(detail[reg].values())
        for reg in ("typical50_vrp100", "typical50_bearheavy", "anilike110_vrp100"):
            c = results[reg]["cells"][nm]
            detail[reg] = dict(b4_signs=bool(c["dd_improve"] > 0 and c["vs_cash_mean"] > 0))
            ok &= detail[reg]["b4_signs"]
        bars[nm] = dict(ALL=bool(ok), detail=detail)
        print(nm, "MC-PASS" if ok else "fail", detail)
    results["bars"] = bars
    (BASE / "mc_summary.json").write_text(json.dumps(results, indent=1, default=str))
    print("MC VERDICT", [nm for nm in bars if bars[nm]["ALL"]] or "FAIL all")

if __name__ == "__main__":
    main()
