"""Test #107 frozen 2026-12-13. Cache only. See ../test-107-registration.md"""
import datetime, json, math, pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "test-102"))
import pilot_v2 as P, full_run as F
from greeks import greeks, iv_from_quote
import importlib.util
spec = importlib.util.spec_from_file_location("t103", pathlib.Path(__file__).parent.parent / "test-103" / "run.py")
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)

BASE = pathlib.Path(__file__).parent
NAMES = ["AMAT","AMD","ANET","APLD","AVGO","CAT","CDNS","CLS","COHR","CORZ","ETN","GE","GOOGL","IREN","JNJ","KLAC","KO","LIN","LLY","LRCX","META","MU","NEE","NVDA","ORCL","SNDK","SNPS","STX","WDC"]
VIX = pd.read_csv(P.DATA / "vix_close.csv", parse_dates=["Date"]).set_index("Date")["VIX_close"]
EARN = F.EARN

def pick(ch, spot, date, right, bound, spread=0.25, zero_vol=False):
    ch = ch.copy(); ch["dte"] = [(e - date).days for e in ch["exp"]]
    ch = ch[(ch.right == right) & (ch.dte >= 21) & (ch.dte <= 45) & (ch.bid > 0) & (ch.ask > ch.bid)]
    if not zero_vol: ch = ch[ch.volume > 0]
    mid = (ch.bid + ch.ask) / 2
    ch = ch[(ch.ask - ch.bid) <= spread * mid]
    if ch.empty: return None
    for exp in sorted(ch.exp.unique(), key=lambda e: (abs((e - date).days - 35), -(e - date).days)):
        got = T._pick_at_exp(ch, spot, date, right, bound, exp)
        if got: return got
    return None

def earn_in_life(sym, date):
    for d in EARN.get(sym, []):
        try: ed = datetime.date.fromisoformat(str(d)[:10])
        except Exception: continue
        if date < ed <= date + datetime.timedelta(days=45): return True
    return False

def ctx_at(sym, px, i):
    spot = float(px.iloc[i]); date = px.index[i].date()
    ch = P.chain(sym, date)
    if ch is None: return None
    sup, res = F.zones(px, i, spot)
    atm = F.atm_iv2(ch, spot, date)
    seed = F.seed_iv(sym, px, i)
    iv_pct = float(np.mean([v < atm for v in seed]) * 100) if atm and len(seed) >= 20 else None
    peak = float(px.iloc[max(0, i - 60):i + 1].max()); dd = 1 - spot / peak
    R = min(max(dd / (1 - dd) if dd < 1 else 1.24, 0.10), 1.24)
    v = float(VIX.asof(px.index[i])); v5 = float(VIX.asof(px.index[i - 5]))
    return dict(sym=sym, px=px, i=i, date=date, spot=spot, ch=ch, sup=sup, res=res,
                dist=(spot / sup - 1 if sup else None), room=(res / spot - 1 if res else None),
                ret5=float(px.iloc[i] / px.iloc[i - 5] - 1), atm=atm, iv_pct=iv_pct,
                skew=T.skew_pts(ch, spot, date, atm), dd60=dd, R=R, vix=v,
                vix_spike=(v5 > 0 and v / v5 - 1 >= 0.20), earn=earn_in_life(sym, date))

def analyst_put(ctx, spread=0.25, zero_vol=False, gates=True):
    if ctx["sup"] is None: return None, "no_support"
    if gates:
        if ctx["earn"]: return None, "earnings"
        if ctx["vix"] >= 30 or ctx["vix_spike"]: return None, "vix"
        if not ((ctx["iv_pct"] is not None and ctx["iv_pct"] >= 50) or
                (ctx["skew"] is not None and ctx["skew"] >= 3)): return None, "iv_skew"
    put = pick(ctx["ch"], ctx["spot"], ctx["date"], "P", ctx["sup"], spread, zero_vol)
    return (put, "put" if put else "no_contract")

class Arm(P.Arm):
    def __init__(s, name, spot):
        super().__init__(name, spot); s.choice = name; s.exit_bs = 0; s.exits = 0
        s.rebuys = 0; s.path_intr = []

def simulate(ctx, mode, spread=0.25, zero_vol=False):
    spot, px, sym = ctx["spot"], ctx["px"], ctx["sym"]
    a = Arm(mode, spot)
    if mode == "Cash":
        a.sell_stock(P.TRIM, spot); a.choice = "cash"
    elif mode in ("Analyst", "ConvertAlways", "Placebo"):
        put, why = analyst_put(ctx, spread, zero_vol, gates=(mode != "ConvertAlways"))
        if put:
            a.sell_stock(P.TRIM, spot); a.sell_opt(put, 1.5); a.choice = "convert"
        else:
            a.choice = "hold_" + why; a.no_trade += 1
    elif mode == "Cover":
        bound = ctx["res"] if ctx["res"] else spot * 1.10
        call = pick(ctx["ch"], spot, ctx["date"], "C", bound, spread, zero_vol)
        if call:
            a.sell_opt(call, 1.5); a.choice = "cover"
        else:
            a.choice = "hold_no_contract"; a.no_trade += 1
    for j in range(61):
        i = ctx["i"] + j; date = px.index[i].date(); s = float(px.iloc[i])
        rebuy = 0.0
        if j > 0:
            for o in list(a.opts):
                if date >= o["exp"]:
                    if o["right"] == "P" and s >= o["strike"]:
                        rebuy += abs(o["contracts"]) * 100  # expiry OTM: re-enter
                    continue
                q = F.quote_on(sym, o["exp"], o.get("strike_raw", o["strike"]), o["right"], date)
                if q and q[2] > 0:
                    ask = q[2] / o.get("split_f", 1)
                    if ask <= 0.10 * o["bid"]:  # profit-take, real quote only
                        a.buy_opt(o, ask); a.exits += 1; rebuy += P.TRIM
        P.mark(a, sym, date, s)  # assignment handled here at expiry
        if rebuy > 0:
            a.buy_stock(rebuy, s); a.rebuys += 1
            a.path[-1] = (a.path[-1][0], a.cash + a.shares * s)
        # intrinsic-only mark sensitivity
        v = a.cash + a.shares * s
        for o in a.opts:
            intr = max(o["strike"] - s, 0) if o["right"] == "P" else max(s - o["strike"], 0)
            v += o["contracts"] * 100 * intr
        a.path_intr.append(v)
    return a

def stats(a, R):
    vals = [x / a.start_value for _, x in a.path]
    peak, mdd = vals[0], 0.0
    for x in vals: peak = max(peak, x); mdd = min(mdd, x / peak - 1)
    term = vals[-1] / (1 + R); x = term - 1
    util = x ** 0.88 if x >= 0 else -2.25 * ((-x) ** 0.88)
    wealth = [v / (1 + R) for v in vals]
    reach = [j for j, w in enumerate(wealth) if w >= 1]
    prem_ledger = sum(e[5] * 100 * e[4] for e in a.ledger if e[0] == "sell_opt")
    vi = [x / a.start_value for x in a.path_intr]; pk, mddi = vi[0], 0.0
    for x in vi: pk = max(pk, x); mddi = min(mddi, x / pk - 1)
    return {"ret60": vals[-1] - 1, "maxdd": mdd, "maxdd_intr": mddi, "choice": a.choice,
            "premium": a.premium, "premium_ledger_diff": abs(prem_ledger - a.premium),
            "assigned": a.assigned, "called": a.called, "no_trade": a.no_trade,
            "bs_marks": a.bs_marks, "chain_marks": a.chain_marks, "rebuys": a.rebuys,
            "exit_bs": a.exit_bs, "exits": a.exits, "utility": util,
            "p_be": 1.0 if reach else 0.0, "ledger": a.ledger}

def find_events():
    ev = []
    for sym in NAMES:
        px = P.prices(sym); c = px.values; last = -999
        for i in range(80, len(c) - 61):
            if px.index[i] < pd.Timestamp("2023-06-01") or i - last < 60: continue
            if c[i] / c[i - 5] - 1 < 0.05: continue
            sup, res = F.zones(px, i, float(c[i]))
            if sup is None or c[i] / sup - 1 < 0.10: continue
            last = i
            if P.chain(sym, px.index[i].date()) is None: continue
            ev.append((sym, i))
    return ev

ARMS = {"Hold": ("Hold", {}), "Cash": ("Cash", {}), "Analyst": ("Analyst", {}),
        "ConvertAlways": ("ConvertAlways", {})}

def placebo(ctx, px, sym):
    rng = np.random.default_rng(107 + ctx["i"])
    c = px.values; draws = []
    cand = [j for j in range(80, len(c) - 61)
            if px.index[j] >= pd.Timestamp("2023-06-01")
            and P.chain(sym, px.index[j].date()) is not None]
    tries = 0
    while len(draws) < 20 and tries < 400 and cand:
        tries += 1; j = int(rng.choice(cand))
        pctx = ctx_at(sym, px, j)
        if pctx is None or pctx["dist"] is None: continue
        if pctx["dist"] >= 0.10 and pctx["ret5"] >= 0.05: continue  # non-strength only
        draws.append(stats(simulate(pctx, "Analyst"), ctx["R"]))
    if not draws:
        h = stats(simulate(ctx, "Hold"), ctx["R"]); h["choice"] = "hold_no_placebo"
        return h
    agg = {k: float(np.mean([d[k] for d in draws])) for k in
           ("ret60", "maxdd", "maxdd_intr", "utility", "p_be", "premium")}
    agg.update(choice=f"placebo_{len(draws)}draws",
               assigned=float(np.mean([d["assigned"] for d in draws])),
               called=0, no_trade=0, bs_marks=int(np.mean([d["bs_marks"] for d in draws])),
               chain_marks=int(np.mean([d["chain_marks"] for d in draws])),
               rebuys=float(np.mean([d["rebuys"] for d in draws])),
               exit_bs=0, exits=float(np.mean([d["exits"] for d in draws])),
               premium_ledger_diff=0.0, ledger=[],
               convert_rate=float(np.mean([d["choice"] == "convert" for d in draws])))
    return agg

def main():
    events = []; crossed = 0
    for sym, i in find_events():
        px = P.prices(sym); ctx = ctx_at(sym, px, i)
        if ctx is None: continue
        crossed += int((ctx["ch"].bid > ctx["ch"].ask).sum())
        arms = {n: stats(simulate(ctx, m, **kw), ctx["R"]) for n, (m, kw) in ARMS.items()}
        dctx = ctx_at(sym, px, i + 10) if i + 70 < len(px) else None
        if dctx is not None:
            arms["Delayed"] = stats(simulate(dctx, "Analyst"), ctx["R"])
        else:
            arms["Delayed"] = stats(simulate(ctx, "Hold"), ctx["R"])
            arms["Delayed"]["choice"] = "hold_no_delayed_ctx"
        arms["Placebo"] = placebo(ctx, px, sym)
        events.append({"sym": sym, "date": str(ctx["date"]), "spot": ctx["spot"],
                       "sup": ctx["sup"], "res": ctx["res"], "dist": ctx["dist"], "room": ctx["room"],
                       "ret5": ctx["ret5"], "iv_pct": ctx["iv_pct"], "skew": ctx["skew"],
                       "atm": ctx["atm"], "dd60": ctx["dd60"], "R": ctx["R"], "vix": ctx["vix"],
                       "earn": ctx["earn"], "arms": arms})
        print(sym, ctx["date"], arms["Analyst"]["choice"], flush=True)
    out = {"events": events, "crossed_quotes": crossed}
    (BASE / "results_raw.json").write_text(json.dumps(out, indent=1, default=str))
    summarise(out)

def nw_t(x, lag=5):
    x = np.asarray(x, float); n = len(x); e = x - x.mean()
    var = (e @ e) / n
    for l in range(1, lag + 1): var += 2 * (1 - l / (lag + 1)) * (e[l:] @ e[:-l]) / n
    se = math.sqrt(max(var, 0) / n); return float(x.mean() / se) if se > 0 else float("nan")

def boot_ci(d, seed=107):
    rng = np.random.default_rng(seed); d = np.asarray(d, float)
    b = [rng.choice(d, len(d), replace=True).mean() for _ in range(4000)]
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]

def summarise(out):
    ev = out["events"]; n = len(ev)
    put_found = sum(1 for e in ev if e["arms"]["ConvertAlways"]["choice"] == "convert")
    gated = [e for e in ev if not e["arms"]["Analyst"]["choice"].startswith(("hold_earnings", "hold_vix", "hold_iv"))]
    gate = {"events": n, "names": len({e["sym"] for e in ev}), "put_found": put_found}
    gate["pass"] = bool(n >= 50 and gate["names"] >= 15 and put_found >= 25)
    print("GATE", gate)
    summ = {}
    for nm in ev[0]["arms"]:
        r = np.array([e["arms"][nm]["ret60"] for e in ev]); dd = np.array([e["arms"][nm]["maxdd"] for e in ev])
        summ[nm] = {"mean_ret": float(r.mean()), "med_ret": float(np.median(r)),
                    "mean_maxdd": float(dd.mean()), "calmar": float(r.mean() / abs(dd.mean())),
                    "mean_utility": float(np.mean([e["arms"][nm]["utility"] for e in ev])),
                    "p_be": float(np.mean([e["arms"][nm]["p_be"] for e in ev])),
                    "cvar5": float(np.sort(r)[:max(1, int(0.05 * n))].mean()),
                    "premium": float(sum(e["arms"][nm]["premium"] for e in ev)),
                    "assigned": int(sum(e["arms"][nm]["assigned"] for e in ev)),
                    "called": int(sum(e["arms"][nm]["called"] for e in ev)),
                    "bs_marks": int(sum(e["arms"][nm]["bs_marks"] for e in ev)),
                    "chain_marks": int(sum(e["arms"][nm].get("chain_marks",0) for e in ev)),
                    "rebuys": float(sum(e["arms"][nm].get("rebuys",0) for e in ev)),
                    "mean_maxdd_intr": float(np.mean([e["arms"][nm]["maxdd_intr"] for e in ev])),
                    "exit_bs": int(sum(e["arms"][nm]["exit_bs"] for e in ev)),
                    "choices": {c: int(sum(e["arms"][nm]["choice"] == c for e in ev))
                                for c in {e["arms"][nm]["choice"] for e in ev}}}
        s = summ[nm]
        print(f"{nm:18s} ret {100*s['mean_ret']:+.2f}% med {100*s['med_ret']:+.2f}% DD {100*s['mean_maxdd']:.2f}% "
              f"Cal {s['calmar']:.3f} util {s['mean_utility']:+.4f} Pbe {s['p_be']:.2f} CVaR5 {100*s['cvar5']:.1f}% {s['choices']}")
    def paired(nm, field="ret60", base="Cash", subset=None):
        rows = subset if subset is not None else ev
        d = np.array([e["arms"][nm][field] - e["arms"][base][field] for e in rows])
        return {"mean": float(d.mean()), "nw_t": nw_t(d), "boot_ci": boot_ci(d), "n": len(rows)}
    pairs = {nm: paired(nm) for nm in ev[0]["arms"] if nm != "Cash"}
    for nm, p in pairs.items():
        print(f"{nm}-Cash ret {100*p['mean']:+.2f}pp t={p['nw_t']:.2f} CI[{100*p['boot_ci'][0]:+.2f},{100*p['boot_ci'][1]:+.2f}]")
    util_pair = paired("Analyst", "utility"); print("Analyst-Cash utility", util_pair)
    plac = paired("Analyst", "utility", "Placebo"); print("Analyst-Placebo utility", plac)
    d_spread = np.array([e["arms"]["Analyst"]["ret60"] - e["arms"]["Cash"]["ret60"] for e in ev])
    order = np.argsort([e["date"] for e in ev]); thirds = np.array_split(order, 3)
    sub = [float(d_spread[t].mean()) for t in thirds]
    wo5 = float(np.delete(d_spread, np.argsort(d_spread)[-5:]).mean())
    robust = {"dist15": paired("Analyst", subset=[e for e in ev if e["dist"] >= 0.15])["mean"],
              "ret10": paired("Analyst", subset=[e for e in ev if e["ret5"] >= 0.10])["mean"]}
    conv_rate = (sum(1 for e in gated if e["arms"]["Analyst"]["choice"] == "convert") / len(gated)) if gated else 0
    bars = {"gate": gate["pass"],
            "1_utility": bool(util_pair["mean"] > 0 and util_pair["boot_ci"][0] > 0),
            "2_return": bool(pairs["Analyst"]["mean"] > 0 and pairs["Analyst"]["boot_ci"][0] > 0),
            "3_dd_calmar": bool(summ["Analyst"]["mean_maxdd"] >= summ["Hold"]["mean_maxdd"] + 0.01
                                and summ["Analyst"]["calmar"] >= summ["Hold"]["calmar"]
                                and summ["Analyst"]["mean_maxdd_intr"] > summ["Hold"]["mean_maxdd_intr"]),
            "4_p_be": bool(summ["Analyst"]["p_be"] >= summ["Cash"]["p_be"]),
            "5_placebo": bool(plac["mean"] > 0),
            "6_robustness": bool(all(v > 0 for v in robust.values()) and sum(s > 0 for s in sub) >= 2 and wo5 > 0),
            "7_implementable": bool(conv_rate >= 0.40 and (summ["Analyst"]["assigned"] + summ["Analyst"]["rebuys"]) > 0)}
    hand = []
    for e in ev:
        for le in e["arms"]["Analyst"]["ledger"]:
            if le[0] == "sell_opt" and len(hand) < 5:
                ch = P.chain(e["sym"], datetime.date.fromisoformat(e["date"]))
                row = ch[(ch.exp == datetime.date.fromisoformat(le[3])) & (ch.right == le[1]) &
                         (abs(ch.strike - le[2]) < 1e-6)]
                hand.append({"sym": e["sym"], "date": e["date"], "contract": le[1:6],
                             "exact_row": bool(len(row)),
                             "chain_bid": float(row.iloc[0].bid) if len(row) else None})
    a6 = {"crossed_quotes": out["crossed_quotes"],
          "max_premium_ledger_diff": float(max(a["premium_ledger_diff"] for e in ev for a in e["arms"].values())),
          "fill_hand_checks": hand, "iv_pct_null": int(sum(e["iv_pct"] is None for e in ev)),
          "earn_in_life": int(sum(e["earn"] for e in ev)),
          "analyst_convert_rate_gated": conv_rate}
    verdict = "PASS" if all(bars.values()) else "FAIL"
    print("subperiods pp", [round(100 * s, 2) for s in sub], "without_top5 pp", round(100 * wo5, 2))
    print("robust pp", {k: round(100 * v, 2) for k, v in robust.items()})
    print("BARS", bars); print("A6", json.dumps(a6, default=str)); print("VERDICT", verdict)
    (BASE / "summary.json").write_text(json.dumps(
        {"gate": gate, "summary": summ, "paired_vs_Cash": pairs, "utility_pair": util_pair,
         "placebo_pair": plac, "subperiods": sub, "without_top5": wo5, "robust": robust,
         "bars": bars, "a6": a6, "verdict": verdict}, indent=1, default=str))

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "summary":
        summarise(json.loads((BASE / "results_raw.json").read_text()))
    else:
        main()
