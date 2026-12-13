"""Test #108 frozen 2026-12-13. Delta optimization. See ../test-108-registration.md
Reuses #107 events/ctx/mechanics exactly; only strike/expiry selection changes."""
import datetime, importlib.util, json, math, pathlib
import numpy as np, pandas as pd

FILES = pathlib.Path(__file__).parent.parent
spec = importlib.util.spec_from_file_location("t107", FILES / "test-107" / "run.py")
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
P, F = T.P, T.F
from greeks import greeks, iv_from_quote

BASE = pathlib.Path(__file__).parent
DELTAS = [0.16, 0.30, 0.40, 0.50]
DTES = [45, 60]
BANDS = {45: (38, 52), 60: (53, 75)}
CELLS = [(d, t) for t in DTES for d in DELTAS]
def cname(d, t): return f"d{int(d*100)}_{t}dte"

def earn_until(sym, date, exp):
    for dd in T.EARN.get(sym, []):
        try: ed = datetime.date.fromisoformat(str(dd)[:10])
        except Exception: continue
        if date < ed <= exp: return True
    return False

def pick_delta(ctx, target_delta, target_dte):
    ch, spot, date = ctx["ch"].copy(), ctx["spot"], ctx["date"]
    lo, hi = BANDS[target_dte]
    ch["dte"] = [(e - date).days for e in ch["exp"]]
    ch = ch[(ch.right == "P") & (ch.dte >= lo) & (ch.dte <= hi) & (ch.bid > 0)
            & (ch.ask > ch.bid) & (ch.volume > 0)]
    mid = (ch.bid + ch.ask) / 2
    ch = ch[(ch.ask - ch.bid) <= 0.25 * mid]
    if ch.empty: return None
    exp = min(ch.exp.unique(), key=lambda e: (abs((e - date).days - target_dte), -(e - date).days))
    isp = F.implied_spot(ch, date, exp)
    f = round(isp / spot) if isp and isp / spot > 1.4 else 1
    spot_u = isp if f > 1 else spot
    sub = ch[(ch.exp == exp) & (ch.strike <= spot_u)]
    best = None
    for row in sub.itertuples():
        t = max((exp - date).days, 1) / 365
        q = iv_from_quote(row.bid, row.ask, spot_u, row.strike, t, P.R, "P")
        if not q: continue
        g = greeks(spot_u, row.strike, t, P.R, q["iv"], "P")
        cand = dict(exp=exp, strike=float(row.strike) / f, right="P",
                    bid=float(row.bid) / f, ask=float(row.ask) / f,
                    volume=float(row.volume), iv=q["iv"],
                    strike_raw=float(row.strike), split_f=f, **g)
        key = (abs(abs(g["delta"]) - target_delta), cand["strike"])
        if best is None or key < best[0]: best = (key, cand)
    if best is None or best[0][0] > 0.07: return None
    return best[1]

def gates_ok(ctx):
    if ctx["vix"] >= 30 or ctx["vix_spike"]: return "vix"
    if not ((ctx["iv_pct"] is not None and ctx["iv_pct"] >= 50) or
            (ctx["skew"] is not None and ctx["skew"] >= 3)): return "iv_skew"
    return None

def simulate_cell(ctx, target_delta, target_dte):
    """#107 simulate() loop verbatim, contract from pick_delta."""
    spot, px, sym = ctx["spot"], ctx["px"], ctx["sym"]
    a = T.Arm(cname(target_delta, target_dte), spot)
    a.put_delta = None; a.put_strike_dist = None; a.put_dte = None
    why = gates_ok(ctx)
    put = None
    if why is None:
        put = pick_delta(ctx, target_delta, target_dte)
        if put is None: why = "no_contract"
        elif earn_until(sym, ctx["date"], put["exp"]): why, put = "earnings", None
    if put:
        a.sell_stock(P.TRIM, spot); a.sell_opt(put, 1.5); a.choice = "convert"
        a.put_delta = abs(put["delta"]); a.put_strike_dist = put["strike"] / spot - 1
        a.put_dte = (put["exp"] - ctx["date"]).days
    else:
        a.choice = "hold_" + why; a.no_trade += 1
    for j in range(61):
        i = ctx["i"] + j; date = px.index[i].date(); s = float(px.iloc[i])
        rebuy = 0.0
        if j > 0:
            for o in list(a.opts):
                if date >= o["exp"]:
                    if o["right"] == "P" and s >= o["strike"]:
                        rebuy += abs(o["contracts"]) * 100
                    continue
                q = F.quote_on(sym, o["exp"], o.get("strike_raw", o["strike"]), o["right"], date)
                if q and q[2] > 0:
                    ask = q[2] / o.get("split_f", 1)
                    if ask <= 0.10 * o["bid"]:
                        a.buy_opt(o, ask); a.exits += 1; rebuy += P.TRIM
        P.mark(a, sym, date, s)
        if rebuy > 0:
            a.buy_stock(rebuy, s); a.rebuys += 1
            a.path[-1] = (a.path[-1][0], a.cash + a.shares * s)
        v = a.cash + a.shares * s
        for o in a.opts:
            intr = max(o["strike"] - s, 0) if o["right"] == "P" else max(s - o["strike"], 0)
            v += o["contracts"] * 100 * intr
        a.path_intr.append(v)
    st = T.stats(a, ctx["R"])
    st.update(put_delta=a.put_delta, put_strike_dist=a.put_strike_dist, put_dte=a.put_dte,
              sleeve_value=P.TRIM * spot)
    return st

def baseline(ctx, mode):
    st = T.stats(T.simulate(ctx, mode), ctx["R"])
    # locate Analyst107 contract delta from ledger
    st["put_delta"] = None
    if mode == "Analyst" and st["choice"] == "convert":
        put, _ = T.analyst_put(ctx)
        if put: st["put_delta"] = abs(put["delta"])
    return st

def placebo(ctx, px, sym):
    rng = np.random.default_rng(108 + ctx["i"])
    c = px.values; draws = []
    cand = [j for j in range(80, len(c) - 61)
            if px.index[j] >= pd.Timestamp("2023-06-01")
            and P.chain(sym, px.index[j].date()) is not None]
    tries = 0
    while len(draws) < 10 and tries < 400 and cand:
        tries += 1; j = int(rng.choice(cand))
        pctx = T.ctx_at(sym, px, j)
        if pctx is None or pctx["dist"] is None: continue
        if pctx["dist"] >= 0.10 and pctx["ret5"] >= 0.05: continue
        pctx = dict(pctx); pctx["R"] = ctx["R"]  # same reference wealth
        hold = T.stats(T.simulate(pctx, "Hold"), ctx["R"])
        row = {"hold_ret": hold["ret60"], "hold_util": hold["utility"]}
        for d, t in CELLS:
            s = simulate_cell(pctx, d, t)
            row[cname(d, t) + "_excess_ret"] = s["ret60"] - hold["ret60"]
            row[cname(d, t) + "_excess_util"] = s["utility"] - hold["utility"]
        draws.append(row)
    return draws

def main():
    events = []
    for sym, i in T.find_events():
        px = P.prices(sym); ctx = T.ctx_at(sym, px, i)
        if ctx is None: continue
        arms = {"Hold": baseline(ctx, "Hold"), "Cash": baseline(ctx, "Cash"),
                "Analyst107": baseline(ctx, "Analyst")}
        for d, t in CELLS:
            arms[cname(d, t)] = simulate_cell(ctx, d, t)
        events.append({"sym": sym, "date": str(ctx["date"]), "spot": ctx["spot"],
                       "dist": ctx["dist"], "ret5": ctx["ret5"], "R": ctx["R"],
                       "arms": arms, "placebo_draws": placebo(ctx, px, sym)})
        print(sym, ctx["date"], {k: v["choice"] for k, v in arms.items() if k.startswith("d")},
              flush=True)
    out = {"events": events}
    (BASE / "results_raw.json").write_text(json.dumps(out, indent=1, default=str))
    summarise(out)

def boot_ci(d, seed=108):
    rng = np.random.default_rng(seed); d = np.asarray(d, float)
    b = [rng.choice(d, len(d), replace=True).mean() for _ in range(4000)]
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]

def summarise(out):
    ev = out["events"]; n = len(ev)
    names = ["Hold", "Cash", "Analyst107"] + [cname(d, t) for d, t in CELLS]
    summ = {}
    for nm in names:
        r = np.array([e["arms"][nm]["ret60"] for e in ev])
        dd = np.array([e["arms"][nm]["maxdd"] for e in ev])
        conv = [e["arms"][nm] for e in ev if e["arms"][nm]["choice"] == "convert"]
        summ[nm] = {
            "mean_ret": float(r.mean()), "med_ret": float(np.median(r)),
            "mean_maxdd": float(dd.mean()), "calmar": float(r.mean() / abs(dd.mean())),
            "mean_utility": float(np.mean([e["arms"][nm]["utility"] for e in ev])),
            "p_be": float(np.mean([e["arms"][nm]["p_be"] for e in ev])),
            "convert": len(conv),
            "premium_pct_sleeve": float(np.mean([c["premium"] / c["sleeve_value"] for c in conv])) if conv and "sleeve_value" in conv[0] else None,
            "assigned_rate": float(np.mean([c["assigned"] > 0 for c in conv])) if conv else None,
            "mean_delta": float(np.mean([c["put_delta"] for c in conv if c.get("put_delta")])) if any(c.get("put_delta") for c in conv) else None,
            "mean_strike_dist": float(np.mean([c["put_strike_dist"] for c in conv if c.get("put_strike_dist") is not None])) if any(c.get("put_strike_dist") is not None for c in conv) else None,
            "mean_dte": float(np.mean([c["put_dte"] for c in conv if c.get("put_dte")])) if any(c.get("put_dte") for c in conv) else None,
            "choices": {c: int(sum(e["arms"][nm]["choice"] == c for e in ev))
                        for c in {e["arms"][nm]["choice"] for e in ev}}}
        s = summ[nm]
        print(f"{nm:12s} ret {100*s['mean_ret']:+.2f}% DD {100*s['mean_maxdd']:.2f}% Cal {s['calmar']:.3f} "
              f"Pbe {s['p_be']:.2f} conv {s['convert']} prem% {s['premium_pct_sleeve']} "
              f"asgn {s['assigned_rate']} delta {s['mean_delta']} dist {s['mean_strike_dist']} dte {s['mean_dte']}")
    gated = [e for e in ev if not e["arms"]["Analyst107"]["choice"].startswith(("hold_earnings", "hold_vix", "hold_iv"))]
    cells = {}
    for d, t in CELLS:
        nm = cname(d, t)
        dret = np.array([e["arms"][nm]["ret60"] - e["arms"]["Cash"]["ret60"] for e in ev])
        excess_ret = float(np.mean([e["arms"][nm]["ret60"] - e["arms"]["Hold"]["ret60"] for e in ev]))
        excess_util = float(np.mean([e["arms"][nm]["utility"] - e["arms"]["Hold"]["utility"] for e in ev]))
        plac_ret = float(np.mean([dr[nm + "_excess_ret"] for e in ev for dr in e["placebo_draws"]]))
        plac_util = float(np.mean([dr[nm + "_excess_util"] for e in ev for dr in e["placebo_draws"]]))
        cells[nm] = {"vs_cash_pp": float(dret.mean()), "vs_cash_ci": boot_ci(dret),
                     "dd_improve_pp": float(summ[nm]["mean_maxdd"] - summ["Hold"]["mean_maxdd"]),
                     "excess_ret": excess_ret, "placebo_excess_ret": plac_ret,
                     "excess_util": excess_util, "placebo_excess_util": plac_util,
                     "convert_rate_gated": summ[nm]["convert"] / len(gated) if gated else 0}
        c = cells[nm]
        print(f"{nm}: vsCash {100*c['vs_cash_pp']:+.2f}pp CI[{100*c['vs_cash_ci'][0]:+.2f},{100*c['vs_cash_ci'][1]:+.2f}] "
              f"DDimp {100*c['dd_improve_pp']:+.2f}pp excess {100*excess_ret:+.2f} vs plac {100*plac_ret:+.2f} "
              f"utilEx {excess_util:+.4f} vs plac {plac_util:+.4f} convRate {c['convert_rate_gated']:.2f}")
    def neighbors(d, t):
        out = []
        i = DELTAS.index(d)
        for j in (i - 1, i + 1):
            if 0 <= j < len(DELTAS): out.append(cname(DELTAS[j], t))
        out.append(cname(d, 60 if t == 45 else 45))
        return out
    bars = {}
    for d, t in CELLS:
        nm = cname(d, t); c = cells[nm]
        nb = neighbors(d, t)
        nb_ok = [cells[x]["vs_cash_pp"] > 0 and cells[x]["dd_improve_pp"] > 0 for x in nb]
        bars[nm] = {"1_return": bool(c["vs_cash_pp"] > 0 and c["vs_cash_ci"][0] > 0),
                    "2_dd": bool(c["dd_improve_pp"] >= 0.01),
                    "3_neighbors": bool(sum(nb_ok) >= math.ceil(len(nb) / 2)),
                    "4_placebo": bool(c["excess_ret"] > c["placebo_excess_ret"] and c["excess_util"] > c["placebo_excess_util"]),
                    "5_convert": bool(c["convert_rate_gated"] >= 0.40),
                    "neighbors": nb, "neighbors_ok": nb_ok}
        bars[nm]["ALL"] = all(bars[nm][k] for k in ("1_return", "2_dd", "3_neighbors", "4_placebo", "5_convert"))
        print(nm, bars[nm])
    verdict = "PASS:" + ",".join(nm for nm in bars if bars[nm]["ALL"]) if any(bars[nm]["ALL"] for nm in bars) else "FAIL"
    print("events", n, "names", len({e['sym'] for e in ev}), "gated", len(gated))
    print("VERDICT", verdict)
    (BASE / "summary.json").write_text(json.dumps(
        {"events": n, "names": len({e['sym'] for e in ev}), "gated": len(gated),
         "summary": summ, "cells": cells, "bars": bars, "verdict": verdict},
        indent=1, default=str))

if __name__ == "__main__":
    main()
