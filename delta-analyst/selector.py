#!/usr/bin/env python3
"""Delta risk analyst structure selector (alert-only integration).

Ani's design: at a strength trigger, do not apply a fixed template.
Differentiate short-dated vs long-dated and choose strike/expiry by
risk vs opportunity cost AT THAT MOMENT. Candidate grid spans the
full term structure: weekly (7d/14d), monthly (30d), 45d, 3mo, 6mo,
1yr, 2yr, 3yr; strikes -10%..-40%; sleeves 30%/50%.

Engine: Test #109 Monte Carlo (test-109/mc.py) conditioned on
current state:
  - spot distance to support / room to resistance -> drift mix
    (far above support + little room = mean-reversion heavier)
  - grade -> drift mix (A/A+ bull-heavier, C bear-heavier)
  - vol regime: path vol = realized vol; entry IV = VRP x vol +
    maturity-flattened skew (short-dated skew is richer, so weekly
    premium is genuinely competitive when IV is extreme)
  - catalyst days away -> jump intensity concentrated in the
    first sessions, which is exactly when a weekly put pays
  - sleeve size is a candidate dimension, scored not assumed

Premium at mid (Ani: fills at mid), no haircut. Modeled: no real
LEAPS/weekly chain quote source exists in this system (Yahoo
options endpoint 401); IV is proxied from realized vol x VRP.

Scoring (transparent, per candidate, vs holding all shares):
  score = 0.5 * DDimp60_pp + DDimp_full_pp
        + 0.4 * median_wealth_delta_pts   (per 100 start)
        + 0.4 * mean_wealth_delta_pts
        + 0.2 * rally_wealth_delta_pts    (opportunity cost, <=0)
        - 1.0 * assignment_rate           (gamma/assignment churn)
DDimp60 uses a common 60-session tactical window so a weekly is
judged on the window it actually protects, not excluded by a
2-year yardstick; DDimp_full still counts long-dated protection.
Assignment/gamma risk is reported per candidate and penalized.

Alert-only: this recommends, Ani decides and executes.
"""
import argparse, json, math, sys
import numpy as np
from scipy.special import ndtr
from scipy.stats import norm

R = 0.04
STEPS = 504          # 2yr scoring horizon, sessions
EXPIRIES = [7, 14, 30, 45, 90, 180, 365, 730, 1095]   # calendar days
STRIKES = [-0.10, -0.20, -0.30, -0.40]
SLEEVES = [0.30, 0.50]
SKEW = {-0.10: 0.05, -0.20: 0.10, -0.30: 0.14, -0.40: 0.17}


def bs_put(S, K, T, sigma):
    T = np.maximum(T, 1e-6); sigma = np.maximum(sigma, 1e-4)
    d1 = (np.log(S / K) + (R + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    return K * np.exp(-R * T) * ndtr(-d2) - S * ndtr(-d1)


def bs_put_delta(S, K, T, sigma):
    T = np.maximum(T, 1e-6)
    d1 = (np.log(S / K) + (R + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
    return ndtr(d1) - 1.0


def bs_put_gamma(S, K, T, sigma):
    T = np.maximum(T, 1e-6); sigma = np.maximum(sigma, 1e-4)
    d1 = (np.log(S / K) + (R + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
    return norm.pdf(d1) / (S * sigma * np.sqrt(T))


def drift_mix(state):
    """Condition regime probabilities on state. Base #109 mix."""
    bull, flat, bear = 0.45, 0.35, 0.20
    grade = (state.get("grade") or "").upper()
    if grade in ("A+", "A"):
        bull += 0.10; bear -= 0.05; flat -= 0.05
    elif grade.startswith("C") or grade.startswith("D"):
        bear += 0.10; bull -= 0.10
    dist = state.get("dist_to_support")       # fraction above support
    if dist is not None and dist >= 0.25:     # stretched far from support
        bear += 0.08; bull -= 0.08
    room = state.get("room_to_resistance")    # fraction to resistance
    if room is not None and room <= 0.05:     # spike into resistance
        bear += 0.08; bull -= 0.08
    cat = state.get("catalyst_days")
    if cat is not None and cat <= 10:
        bear += 0.05; flat -= 0.05
    mix = np.clip([bull, flat, bear], 0.05, None)
    return tuple(mix / mix.sum())


def gen_paths(sigma_bar, state, n=6000, seed=109):
    rng = np.random.default_rng(seed)
    mix = drift_mix(state)
    regime = rng.choice(3, size=n, p=mix)
    mu = np.zeros((n, STEPS))
    mu[regime == 0, :] = 0.25
    mu[regime == 2, :126] = -0.35
    phi, eta_sd = 0.97, 0.08
    ln_sig = np.full(n, math.log(sigma_bar))
    sig = np.empty((n, STEPS))
    for t in range(STEPS):
        ln_sig = (1 - phi) * math.log(sigma_bar) + phi * ln_sig \
            + eta_sd * rng.standard_normal(n)
        sig[:, t] = np.exp(ln_sig)
    z = rng.standard_normal((n, STEPS))
    jump_p = np.full(STEPS, 2 / 252)
    cat = state.get("catalyst_days")
    if cat is not None and cat <= 15:
        # catalyst jump risk concentrated around the event window
        lo = max(0, int(cat * 5 / 7) - 2); hi = min(STEPS, lo + 6)
        jump_p[lo:hi] = 0.10
    jumps = (rng.random((n, STEPS)) < jump_p) * \
        rng.normal(-0.05, 0.06, (n, STEPS))
    r = (mu + 2 * 0.05) / 252 - 0.5 * sig**2 / 252 \
        + sig / np.sqrt(252) * z + jumps
    logp = np.cumsum(r, axis=1)
    price = 100.0 * np.exp(np.hstack([np.zeros((n, 1)), logp]))
    return price, mix


def iv_path(price, sigma_bar, vrp):
    cum = np.log(price / 100.0)
    lev = np.exp(-0.6 * np.minimum(cum, 0))
    return vrp * sigma_bar * np.clip(lev, 0.7, 2.2)


def simulate(price, iv, strike_dist, expiry_days, sleeve_frac,
             trigger_floor=90.0):
    """Wealth per 100 start (returned x100). Sleeve shares sold, put
    sold at mid, assignment/rebuy at expiry, then RE-DECIDE: roll
    into a fresh same-structure conversion while the strength
    trigger persists (price >= trigger_floor, i.e. still >=10%
    above the support that triggered), else hold shares. This is
    what makes term structures comparable as strategies: a weekly
    is a repeated tactical hedge, a 2yr is one long conversion."""
    n = price.shape[0]
    sleeve = sleeve_frac * 100.0          # shares of 100 norm
    contracts = sleeve / 100.0
    skew_add = SKEW[strike_dist] * min(1.0, math.sqrt(180 / expiry_days))
    T0 = expiry_days / 365.0
    K = np.full(n, 100.0 * (1 + strike_dist))
    iv_entry = float(iv[0, 0]) + skew_add
    mid = float(bs_put(100.0, K[0], T0, iv_entry))
    shares = np.full(n, 100.0 - sleeve)
    cash = np.full(n, sleeve * 100.0 * (1 - 0.00075)
                   + mid * 100 * contracts - 0.65 * contracts)
    alive = np.ones(n, bool)
    assigned = np.zeros(n, bool)
    rolls = np.zeros(n, int)
    exp_step = min(STEPS, max(1, round(expiry_days * 252 / 365)))
    next_exp = np.full(n, exp_step)
    entry_step = np.zeros(n, int)
    wealth = np.empty((n, STEPS + 1))
    val = np.zeros(n)
    for t in range(STEPS + 1):
        s = price[:, t]
        if t > 0 and alive.any():
            tau_days = expiry_days - (t - entry_step) * 365 / 252
            tau = np.maximum(tau_days / 365.0, 0.0)
            expiring = alive & (t >= next_exp)
            if expiring.any():
                itm = expiring & (s < K); otm = expiring & (s >= K)
                shares[itm] += contracts * 100
                cash[itm] -= contracts * 100 * K[itm]
                assigned[itm] = True
                shares[otm] += contracts * 100
                cash[otm] -= contracts * 100 * s[otm] * (1 + 0.00075)
                alive[expiring] = False
                # re-decide: roll while trigger persists
                roll = expiring & (s >= trigger_floor) & (t < STEPS)
                if roll.any():
                    K[roll] = s[roll] * (1 + strike_dist)
                    iv_r = iv[roll, t] + skew_add
                    prem = bs_put(s[roll], K[roll], T0, iv_r)
                    shares[roll] -= contracts * 100
                    cash[roll] += contracts * 100 * s[roll] * (1 - 0.00075) \
                        + prem * 100 * contracts - 0.65 * contracts
                    alive[roll] = True
                    entry_step[roll] = t
                    next_exp[roll] = min(STEPS, t + exp_step)
                    rolls[roll] += 1
            live = alive & (t < next_exp)
            if live.any():
                iv_t = iv[:, t] + skew_add * np.sqrt(
                    np.maximum(tau, 0.01) / T0)
                val = bs_put(s, K, np.maximum(tau, 1e-6), iv_t)
                intr = np.maximum(K - s, 0)
                early = live & (s < K) & \
                    ((val - intr) < K * (1 - np.exp(-R * np.maximum(tau, 0))))
                if early.any():
                    shares[early] += contracts * 100
                    cash[early] -= contracts * 100 * K[early]
                    assigned[early] = True; alive[early] = False
        v = cash + shares * s
        if alive.any() and t > 0:
            # reuse this step's put value for marking (computed above
            # for live paths; newly rolled paths marked at premium)
            v = v - alive * contracts * 100 * np.where(
                t < next_exp, val, 0.0)
        wealth[:, t] = v
    return dict(wealth=wealth, mid=mid, iv_entry=iv_entry,
                delta=float(abs(bs_put_delta(100.0, 100*(1+strike_dist),
                                             T0, iv_entry))),
                gamma=float(bs_put_gamma(100.0, 100*(1+strike_dist),
                                         T0, iv_entry)),
                assigned_rate=float(assigned.mean()),
                mean_rolls=float(rolls.mean()))


def maxdd(wealth):
    peak = np.maximum.accumulate(wealth, axis=1)
    return (wealth / peak - 1).min(axis=1)


def select(state, n_paths=6000, seed=109, sleeve=None):
    """state: spot, dist_to_support, room_to_resistance, rv60,
    grade, catalyst_days, vrp (optional). Returns ranked table."""
    sigma = float(state.get("rv60") or 0.60)
    vrp = float(state.get("vrp") or 1.15)
    price, mix = gen_paths(sigma, state, n=n_paths, seed=seed)
    iv = iv_path(price, sigma, vrp)
    hold_w = price.copy()  # per 100 start
    hold_dd = maxdd(hold_w); hold_dd60 = maxdd(hold_w[:, :61])
    end_ret = price[:, -1] / 100 - 1
    rally = end_ret > 0.30
    rows = []
    for expiry in EXPIRIES:
        for strike in STRIKES:
            for sleeve in ([sleeve] if sleeve else SLEEVES):
                floor = 100.0 / (1 + (state.get("dist_to_support") or 0.10)) * 1.10
                res = simulate(price, iv, strike, expiry, sleeve, trigger_floor=floor)
                w = res["wealth"] / 100.0  # per 100 start
                dd_imp = float(maxdd(w).mean() - hold_dd.mean()) * 100
                dd60_imp = float(maxdd(w[:, :61]).mean()
                                 - hold_dd60.mean()) * 100
                med_d = float(np.median(w[:, -1]) - np.median(hold_w[:, -1]))
                mean_d = float(w[:, -1].mean() - hold_w[:, -1].mean())
                rally_d = float((w[rally, -1] - hold_w[rally, -1]).mean()) \
                    if rally.any() else 0.0
                score = (0.5 * dd60_imp + dd_imp + 0.4 * med_d
                         + 0.4 * mean_d + 0.2 * rally_d
                         - 1.0 * res["assigned_rate"])
                rows.append(dict(
                    expiry_days=expiry, strike_dist=strike,
                    sleeve=sleeve, score=round(score, 3),
                    dd_improve_pp=round(dd_imp, 2),
                    dd60_improve_pp=round(dd60_imp, 2),
                    median_vs_hold=round(med_d, 2),
                    mean_vs_hold=round(mean_d, 2),
                    rally_vs_hold=round(rally_d, 2),
                    premium_mid_pct_spot=round(res["mid"], 2),
                    entry_delta=round(res["delta"], 3),
                    entry_gamma=round(res["gamma"], 4),
                    assignment_rate=round(res["assigned_rate"], 3),
                    mean_rolls=round(res["mean_rolls"], 1),
                    iv_entry=round(res["iv_entry"], 3)))
    rows.sort(key=lambda r: -r["score"])
    return dict(state=state, sigma=sigma, vrp=vrp, drift_mix=list(mix),
                n_paths=n_paths, ranked=rows,
                best=rows[0], runner_up=rows[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True, help="JSON state object")
    ap.add_argument("--paths", type=int, default=6000)
    ap.add_argument("--sleeve", type=float, default=None, help="force sleeve frac (score-sized live rule)")
    args = ap.parse_args()
    out = select(json.loads(args.state), n_paths=args.paths, sleeve=args.sleeve)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
