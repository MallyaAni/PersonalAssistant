"""Test #109 frozen 2026-12-13. Long-dated put conversion, MODELED pricing.
See ../test-109-registration.md and ../test-109-research-memo.md.
Reuses #107 events/ctx/gates; LEAPS entry/marks are BS with IV anchored to
the real cached short-dated chain. No LEAPS quotes exist in cache."""
import datetime, importlib.util, json, math, pathlib, sys
import numpy as np, pandas as pd

FILES = pathlib.Path(__file__).parent.parent
spec = importlib.util.spec_from_file_location("t107", FILES / "test-107" / "run.py")
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
P = T.P
sys.path.insert(0, str(FILES / "test-102"))
from greeks import bs_price, greeks

BASE = pathlib.Path(__file__).parent
R_RATE = 0.04
EXPIRIES = [180, 365, 730]
DELTAS = [0.16, 0.30]
SLEEVES = [150, 300, 500]  # shares of 1000 norm
CELLS = [(e, d, s) for e in EXPIRIES for d in DELTAS for s in SLEEVES]
MGMT_CELLS = [(365, d, s) for d in DELTAS for s in SLEEVES]
def cname(e, d, s, mgmt=False):
    return f"{e}d_d{int(d*100)}_s{int(s/10)}" + ("_mgmt" if mgmt else "")

def gates_ok(ctx):
    if ctx["vix"] >= 30 or ctx["vix_spike"]: return "vix"
    if not ((ctx["iv_pct"] is not None and ctx["iv_pct"] >= 50) or
            (ctx["skew"] is not None and ctx["skew"] >= 3)): return "iv_skew"
    return None

def entry_iv(ctx, T_days, delta, term_factor=1.0):
    atm = ctx["atm"]
    if not atm: return None
    skew_add = 0.0
    if ctx["skew"] is not None:
        skew_add = (ctx["skew"] / 100.0) * math.sqrt(45.0 / T_days) * (delta / 0.25)
    return max(0.05, atm * term_factor + skew_add)

def strike_for_delta(spot, T_years, iv, target_delta):
    lo, hi = spot * 0.05, spot * 1.5
    for _ in range(100):
        mid = (lo + hi) / 2
        d = abs(greeks(spot, mid, T_years, R_RATE, iv, "P")["delta"])
        if d < target_delta: lo = mid
        else: hi = mid
    return (lo + hi) / 2

def simulate(ctx, expiry_days, delta, sleeve, horizon=60, mgmt=False,
             term_factor=1.0, haircut=0.07, vix_exp=0.25):
    """Returns dict ret, maxdd, choice, premium, strike_dist, assigned, exits.
    Norm 1000 shares; sleeve shares sold, sleeve/100 put contracts sold."""
    px, i0, spot = ctx["px"], ctx["i"], ctx["spot"]
    if i0 + horizon >= len(px): return None
    shares, cash = 1000.0, 0.0
    put = None; premium = 0.0; strike_dist = None; choice = "hold"
    why = gates_ok(ctx)
    iv0 = entry_iv(ctx, expiry_days, delta, term_factor) if why is None else None
    if iv0:
        T_y = expiry_days / 365.0
        K = strike_for_delta(spot, T_y, iv0, delta)
        mid = bs_price(spot, K, T_y, R_RATE, iv0, "P")
        bid = mid * (1 - haircut)
        contracts = sleeve / 100.0
        shares -= sleeve
        cash += sleeve * spot * (1 - 0.00075)
        cash += bid * 100 * contracts - 0.65 * contracts
        premium = bid * 100 * contracts
        strike_dist = K / spot - 1
        put = dict(K=K, contracts=contracts, bid=bid, iv0=iv0,
                   exp_date=ctx["date"] + datetime.timedelta(days=expiry_days))
        choice = "convert"
    else:
        choice = "hold_" + (why or "no_iv")
    vix0 = ctx["vix"]
    path = []; assigned = 0; exits = 0; early = 0
    for j in range(horizon + 1):
        i = i0 + j; date = px.index[i].date(); s = float(px.iloc[i])
        if put and j > 0:
            tau = (put["exp_date"] - date).days / 365.0
            if tau <= 0:
                if s < put["K"]:
                    shares += put["contracts"] * 100
                    cash -= put["contracts"] * 100 * put["K"]; assigned += 1
                else:
                    n = put["contracts"] * 100
                    shares += n; cash -= n * s * (1 + 0.00075)
                put = None
            else:
                vix_t = float(T.VIX.asof(px.index[i]))
                iv_t = put["iv0"] * (vix_t / vix0) ** vix_exp if vix0 > 0 else put["iv0"]
                val = bs_price(s, put["K"], tau, R_RATE, iv_t, "P")
                intr = max(put["K"] - s, 0.0)
                # early assignment: extrinsic < interest on strike cash
                if s < put["K"] and (val - intr) < put["K"] * (1 - math.exp(-R_RATE * tau)):
                    shares += put["contracts"] * 100
                    cash -= put["contracts"] * 100 * put["K"]
                    assigned += 1; early += 1; put = None
                elif mgmt:
                    ask = val * 1.07
                    if ask <= 0.50 * put["bid"]:
                        cash -= ask * 100 * put["contracts"] + 0.65 * put["contracts"]
                        n = put["contracts"] * 100
                        shares += n; cash -= n * s * (1 + 0.00075)
                        exits += 1; put = None
        v = cash + shares * s
        if put:
            tau = max((put["exp_date"] - date).days, 0) / 365.0
            vix_t = float(T.VIX.asof(px.index[i]))
            iv_t = put["iv0"] * (vix_t / vix0) ** vix_exp if vix0 > 0 else put["iv0"]
            v -= put["contracts"] * 100 * bs_price(s, put["K"], tau, R_RATE, iv_t, "P")
        path.append(v)
    start = 1000.0 * spot
    vals = [v / start for v in path]
    peak, mdd = vals[0], 0.0
    for x in vals:
        peak = max(peak, x); mdd = min(mdd, x / peak - 1)
    return dict(ret=vals[-1] - 1, maxdd=mdd, choice=choice, premium=premium,
                sleeve_value=sleeve * spot, strike_dist=strike_dist,
                assigned=assigned, early=early, exits=exits)

def baseline(ctx, sleeve, horizon=60):
    """Hold (sleeve=0) or Cash sleeve. Returns ret/maxdd."""
    px, i0, spot = ctx["px"], ctx["i"], ctx["spot"]
    if i0 + horizon >= len(px): return None
    cash = sleeve * spot * (1 - 0.00075) if sleeve else 0.0
    shares = 1000.0 - sleeve
    vals = [(cash + shares * float(px.iloc[i0 + j])) / (1000.0 * spot)
            for j in range(horizon + 1)]
    peak, mdd = vals[0], 0.0
    for x in vals:
        peak = max(peak, x); mdd = min(mdd, x / peak - 1)
    return dict(ret=vals[-1] - 1, maxdd=mdd)

def util(ret, R):
    x = (1 + ret) / (1 + R) - 1
    return x ** 0.88 if x >= 0 else -2.25 * ((-x) ** 0.88)

def boot_ci(d, seed=109):
    rng = np.random.default_rng(seed); d = np.asarray(d, float)
    b = [rng.choice(d, len(d), replace=True).mean() for _ in range(4000)]
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]

SENS = [("term0.85", dict(term_factor=0.85)), ("term1.15", dict(term_factor=1.15)),
        ("hair14", dict(haircut=0.14)), ("vixexp0", dict(vix_exp=0.0)),
        ("vixexp0.5", dict(vix_exp=0.5))]

def main():
    events = []
    for sym, i in T.find_events():
        px = P.prices(sym); ctx = T.ctx_at(sym, px, i)
        if ctx is None: continue
        ev = {"sym": sym, "date": str(ctx["date"]), "spot": ctx["spot"],
              "atm_iv": ctx["atm"], "skew": ctx["skew"], "R": ctx["R"],
              "arms": {}, "sens": {}, "arms252": {}}
        ev["arms"]["Hold"] = baseline(ctx, 0)
        for s in SLEEVES:
            ev["arms"][f"Cash{int(s/10)}"] = baseline(ctx, s)
        for (e, d, s) in CELLS:
            ev["arms"][cname(e, d, s)] = simulate(ctx, e, d, s)
        for (e, d, s) in MGMT_CELLS:
            ev["arms"][cname(e, d, s, True)] = simulate(ctx, e, d, s, mgmt=True)
        for sname, kw in SENS:
            ev["sens"][sname] = {cname(e, d, s): simulate(ctx, e, d, s, **kw)
                                 for (e, d, s) in CELLS}
        # secondary 252-session horizon where data allows
        if baseline(ctx, 0, 252):
            ev["arms252"]["Hold"] = baseline(ctx, 0, 252)
            for s in SLEEVES:
                ev["arms252"][f"Cash{int(s/10)}"] = baseline(ctx, s, 252)
            for (e, d, s) in CELLS:
                ev["arms252"][cname(e, d, s)] = simulate(ctx, e, d, s, horizon=252)
        # placebo: 5 random non-strength dates, same symbol
        rng = np.random.default_rng(109 + i)
        cand = [j for j in range(80, len(px) - 61)
                if px.index[j] >= pd.Timestamp("2023-06-01")
                and P.chain(sym, px.index[j].date()) is not None]
        draws = []; tries = 0
        while len(draws) < 5 and tries < 300 and cand:
            tries += 1; j = int(rng.choice(cand))
            pctx = T.ctx_at(sym, px, j)
            if pctx is None or pctx["dist"] is None: continue
            if pctx["dist"] >= 0.10 and pctx["ret5"] >= 0.05: continue
            hold = baseline(pctx, 0)
            row = {}
            for (e, d, s) in CELLS:
                r = simulate(pctx, e, d, s)
                row[cname(e, d, s)] = r["ret"] - hold["ret"]
            draws.append(row)
        ev["placebo_excess"] = {cname(e, d, s):
                                float(np.mean([dr[cname(e, d, s)] for dr in draws])) if draws else None
                                for (e, d, s) in CELLS}
        events.append(ev)
        print(sym, ev["date"], "atm", ctx["atm"], "conv365d30s30",
              ev["arms"]["365d_d30_s30"]["choice"], flush=True)
    (BASE / "results_raw.json").write_text(json.dumps({"events": events}, indent=1, default=str))
    summarise(events)

def summarise(events):
    n = len(events)
    hold_ret = np.array([e["arms"]["Hold"]["ret"] for e in events])
    hold_dd = np.array([e["arms"]["Hold"]["maxdd"] for e in events])
    gated = sum(1 for e in events
                if not e["arms"]["365d_d30_s30"]["choice"].startswith(("hold_vix", "hold_iv")))
    print(f"events {n} names {len({e['sym'] for e in events})} gated {gated}")
    print(f"Hold ret {100*hold_ret.mean():+.2f}% DD {100*hold_dd.mean():.2f}%")
    for s in SLEEVES:
        cr = np.array([e["arms"][f"Cash{int(s/10)}"]["ret"] for e in events])
        cd = np.array([e["arms"][f"Cash{int(s/10)}"]["maxdd"] for e in events])
        print(f"Cash{int(s/10)} ret {100*cr.mean():+.2f}% DD {100*cd.mean():.2f}%")
    cells = {}
    all_cells = [(e, d, s, False) for (e, d, s) in CELLS] + \
                [(e, d, s, True) for (e, d, s) in MGMT_CELLS]
    for (e, d, s, mg) in all_cells:
        nm = cname(e, d, s, mg)
        r = np.array([ev["arms"][nm]["ret"] for ev in events])
        dd = np.array([ev["arms"][nm]["maxdd"] for ev in events])
        cash = np.array([ev["arms"][f"Cash{int(s/10)}"]["ret"] for ev in events])
        conv = [ev["arms"][nm] for ev in events if ev["arms"][nm]["choice"] == "convert"]
        excess = float(np.mean(r - hold_ret))
        plac = float(np.mean([ev["placebo_excess"][nm] for ev in events
                              if ev["placebo_excess"].get(nm) is not None])) if not mg else None
        cells[nm] = dict(
            mean_ret=float(r.mean()), mean_dd=float(dd.mean()),
            calmar=float(r.mean() / abs(dd.mean())),
            vs_cash=float((r - cash).mean()), vs_cash_ci=boot_ci(r - cash),
            dd_improve=float(dd.mean() - hold_dd.mean()),
            convert=len(conv), convert_rate_gated=len(conv) / gated if gated else 0,
            premium_pct_sleeve=float(np.mean([c["premium"] / c["sleeve_value"] for c in conv])) if conv else None,
            mean_strike_dist=float(np.mean([c["strike_dist"] for c in conv])) if conv else None,
            early_assigned=int(sum(c["early"] for c in conv)),
            assigned=int(sum(c["assigned"] for c in conv)),
            exits=int(sum(c["exits"] for c in conv)),
            excess_ret=excess, placebo_excess=plac,
            p_be=float(np.mean([(1 + ev["arms"][nm]["ret"]) / (1 + ev["R"]) >= 1 for ev in events])),
            mean_utility=float(np.mean([util(ev["arms"][nm]["ret"], ev["R"]) for ev in events])))
        c = cells[nm]
        print(f"{nm:16s} ret {100*c['mean_ret']:+6.2f}% DD {100*c['mean_dd']:6.2f}% "
              f"DDimp {100*c['dd_improve']:+5.2f}pp vsCash {100*c['vs_cash']:+5.2f}pp "
              f"CI[{100*c['vs_cash_ci'][0]:+.2f},{100*c['vs_cash_ci'][1]:+.2f}] conv {c['convert']} "
              f"prem% {100*c['premium_pct_sleeve']:.1f} Kdist {100*c['mean_strike_dist']:.1f}% "
              f"early {c['early_assigned']} placEx {None if plac is None else round(100*plac,2)}")
    # sensitivity signs
    sens_out = {}
    for sname, _ in SENS:
        sens_out[sname] = {}
        for (e, d, s) in CELLS:
            nm = cname(e, d, s)
            r = np.array([ev["sens"][sname][nm]["ret"] for ev in events])
            dd = np.array([ev["sens"][sname][nm]["maxdd"] for ev in events])
            cash = np.array([ev["arms"][f"Cash{int(s/10)}"]["ret"] for ev in events])
            sens_out[sname][nm] = dict(vs_cash=float((r - cash).mean()),
                                       dd_improve=float(dd.mean() - hold_dd.mean()))
    # bars
    def neighbors(e, d, s):
        out = []
        ei, di, si = EXPIRIES.index(e), DELTAS.index(d), SLEEVES.index(s)
        for j in (ei - 1, ei + 1):
            if 0 <= j < len(EXPIRIES): out.append(cname(EXPIRIES[j], d, s))
        for j in (di - 1, di + 1):
            if 0 <= j < len(DELTAS): out.append(cname(e, DELTAS[j], s))
        for j in (si - 1, si + 1):
            if 0 <= j < len(SLEEVES): out.append(cname(e, d, SLEEVES[j]))
        return out
    bars = {}
    for (e, d, s) in CELLS:
        nm = cname(e, d, s); c = cells[nm]
        nb = neighbors(e, d, s)
        nb_ok = [cells[x]["vs_cash"] > 0 and cells[x]["dd_improve"] > 0 for x in nb]
        robust = all(sens_out[sn][nm]["vs_cash"] > 0 and sens_out[sn][nm]["dd_improve"] >= 0.01
                     for sn, _ in SENS)
        bars[nm] = dict(
            b1_return=bool(c["vs_cash"] > 0 and c["vs_cash_ci"][0] > 0),
            b2_dd=bool(c["dd_improve"] >= 0.01),
            b3_neighbors=bool(sum(nb_ok) >= math.ceil(len(nb) / 2)),
            b4_robust=bool(robust),
            b5_convert=bool(c["convert_rate_gated"] >= 0.40),
            neighbors=nb, neighbors_ok=nb_ok)
        bars[nm]["ALL"] = all(bars[nm][k] for k in
                              ("b1_return", "b2_dd", "b3_neighbors", "b4_robust", "b5_convert"))
        print(nm, {k: v for k, v in bars[nm].items() if k.startswith("b") or k == "ALL"})
    # secondary 252
    ev252 = [e for e in events if e["arms252"]]
    sec = {}
    if ev252:
        h252 = np.mean([e["arms252"]["Hold"]["ret"] for e in ev252])
        hd252 = np.mean([e["arms252"]["Hold"]["maxdd"] for e in ev252])
        print(f"252s subset n={len(ev252)} Hold ret {100*h252:+.2f}% DD {100*hd252:.2f}%")
        for (e, d, s) in CELLS:
            nm = cname(e, d, s)
            r = np.mean([ev["arms252"][nm]["ret"] for ev in ev252])
            dd = np.mean([ev["arms252"][nm]["maxdd"] for ev in ev252])
            cash = np.mean([ev["arms252"][f"Cash{int(s/10)}"]["ret"] for ev in ev252])
            sec[nm] = dict(mean_ret=float(r), mean_dd=float(dd),
                           vs_cash=float(r - cash), dd_improve=float(dd - hd252))
            print(f"252 {nm:14s} ret {100*r:+6.2f}% DD {100*dd:6.2f}% DDimp {100*(dd-hd252):+5.2f}pp vsCash {100*(r-cash):+5.2f}pp")
    verdict = "PASS:" + ",".join(nm for nm in bars if bars[nm]["ALL"]) \
        if any(bars[nm]["ALL"] for nm in bars) else "FAIL"
    print("VERDICT", verdict)
    (BASE / "summary.json").write_text(json.dumps(
        dict(events=n, names=len({e["sym"] for e in events}), gated=gated,
             hold=dict(mean_ret=float(hold_ret.mean()), mean_dd=float(hold_dd.mean())),
             cells=cells, bars=bars, sensitivity=sens_out,
             secondary252=dict(n=len(ev252), cells=sec), verdict=verdict),
        indent=1, default=str))

if __name__ == "__main__":
    main()
