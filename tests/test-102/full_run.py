"""Test #102 full run: 129 downgrade events, A1-A13. Cache only.
Modes: picks (exec-chain contract picks -> picks.json for phase2 hists),
run (arms A/B/C/D/Hold + ablations + sensitivities, A6, pass bars)."""
import datetime, json, math, pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import pilot_v2 as P
from greeks import greeks, iv_from_quote

BASE = P.BASE; CACHE = P.CACHE; DATA = P.DATA
EVENTS = json.loads((BASE / "events.json").read_text())
EARN = json.loads((DATA / "earnings_dates.json").read_text())
FREE_START = pd.Timestamp("2023-06-01")

# hist-only mark index (avoid loading 8k seed chains)
_hist_idx = None
def hist_index():
    global _hist_idx
    if _hist_idx is not None: return _hist_idx
    idx = {}
    for f in CACHE.glob("hist_*.csv"):
        parts = f.stem.split("_"); sym, exp, strike, right = parts[1], parts[2], float(parts[3]), parts[4][0]
        try: df = pd.read_csv(f)
        except Exception: continue
        if df.empty: continue
        ch = P.norm_chain(df)
        dcol = [c for c in df.columns if c.lower() in ("date", "timestamp", "created")][0]
        dates = pd.to_datetime(df[dcol], utc=True).dt.date
        for d, r in zip(dates, ch.itertuples()):
            idx.setdefault((sym, datetime.date.fromisoformat(exp), strike, right), []).append((d, r.bid, r.ask))
    for k in idx: idx[k] = sorted(set(idx[k]))
    _hist_idx = idx; return idx

def quote_on(sym, exp, strike, right, date, max_age=7):
    rows = hist_index().get((sym, exp, strike, right), [])
    cand = [x for x in rows if x[0] <= date and (date - x[0]).days <= max_age]
    return cand[-1] if cand else None
P.quote_on = quote_on  # marks + buybacks from contract hists

def pick(ch, spot, date, right, zero_vol=False, td=0.30, band=(21, 45), greeks_on=True, zone=None):
    _raw = ch
    ch = ch.copy(); ch["dte"] = [(e - date).days for e in ch["exp"]]
    ch = ch[(ch.right == right) & (ch.dte >= band[0]) & (ch.dte <= band[1]) & (ch.bid > 0)]
    if not zero_vol: ch = ch[ch.volume > 0]
    mid = (ch.bid + ch.ask) / 2
    ch = ch[(ch.ask - ch.bid) <= [max(0.25 * m, 0.10) for m in mid]]
    if ch.empty: return None
    target_dte = { (21,45):35, (7,14):10, (45,60):52 }[band]
    exp = min(ch.exp.unique(), key=lambda e: (abs((e - date).days - target_dte), -(e - date).days))
    isp = implied_spot(_raw, date, exp)
    f = round(isp / spot) if isp and isp / spot > 1.4 else 1  # split factor
    spot_u = isp if f > 1 else spot
    if zone is not None: zone = zone * f
    best = None
    for row in ch[ch.exp == exp].itertuples():
        T = max((exp - date).days, 1) / 365
        q = iv_from_quote(row.bid, row.ask, spot_u, row.strike, T, P.R, right)
        if not q: continue
        g = greeks(spot_u, row.strike, T, P.R, q["iv"], right)
        if greeks_on and abs(g["gamma"]) > 0.05: continue
        if zone is not None:  # A11 strike placement within delta bounds
            ok_zone = (row.strike >= zone and right == "C") or (row.strike <= zone and right == "P")
            score = (0 if ok_zone and 0.15 <= abs(g["delta"]) <= 0.45 else 1,
                     abs(abs(g["delta"]) - td))
        else:
            score = (0, abs(abs(g["delta"]) - td))
        cand = dict(exp=exp, strike=float(row.strike) / f, right=right, bid=float(row.bid) / f,
                    ask=float(row.ask) / f, volume=float(row.volume), iv=q["iv"],
                    strike_raw=float(row.strike), split_f=f, **g)
        if best is None or score < best[0]: best = (score, cand)
    return best[1] if best else None

def zones(px, i, spot):
    """A11 PIT: 5-session fractal pivots on closes <=i, cluster 0.5*ATR14."""
    c = px.iloc[:i + 1].values
    if len(c) < 60: return None, None
    atr = float(np.mean(np.abs(np.diff(c[-15:])))) or spot * 0.02
    piv = []
    for j in range(2, len(c) - 2):
        w = c[j - 2:j + 3]
        if c[j] == w.max() or c[j] == w.min(): piv.append(c[j])
    if not piv: return None, None
    piv = sorted(piv); clusters = [[piv[0]]]
    for p in piv[1:]:
        if p - clusters[-1][-1] <= 0.5 * atr: clusters[-1].append(p)
        else: clusters.append([p])
    cents = [float(np.mean(cl)) for cl in clusters if len(cl) >= 2] or [float(np.mean(cl)) for cl in clusters]
    sup = max([x for x in cents if x < spot], default=None)
    res = min([x for x in cents if x > spot], default=None)
    return sup, res

def implied_spot(ch, date, exp):
    """Put-call parity spot (unadjusted) — price files are split-adjusted,
    option strikes are not (ANET/KLAC/LRCX/NVDA/AVGO pre-split events)."""
    sub = ch[(ch.exp == exp) & (ch.bid > 0) & (ch.ask > ch.bid)].copy()
    sub["mid"] = (sub.bid + sub.ask) / 2
    piv = sub.pivot_table(index="strike", columns="right", values="mid", aggfunc="first").dropna()
    if piv.empty or "C" not in piv or "P" not in piv: return None
    T = max((exp - date).days, 1) / 365
    s = piv["C"] - piv["P"] + piv.index * math.exp(-P.R * T)
    return float(s.median())

def atm_iv2(ch, spot, date):
    ch = ch.copy(); ch["dte"] = [(e - date).days for e in ch["exp"]]
    ch = ch[(ch.dte >= 21) & (ch.dte <= 45) & (ch.bid > 0) & (ch.ask > ch.bid)]
    if ch.empty: return None
    exp = min(ch.exp.unique(), key=lambda e: abs((e - date).days - 35))
    spot = implied_spot(ch, date, exp) or spot
    sub = ch[ch.exp == exp]
    otm = sub[((sub.right == "C") & (sub.strike >= spot)) | ((sub.right == "P") & (sub.strike <= spot))]
    if otm.empty: otm = sub
    for _, row in otm.iloc[(otm.strike - spot).abs().argsort()].head(10).iterrows():
        q = iv_from_quote(row.bid, row.ask, spot, row.strike,
                          max((exp - date).days, 1) / 365, P.R, row.right)
        if q and 0.03 < q["iv"] < 3: return q["iv"]
    return None
P.atm_iv = atm_iv2

_seed_cache = {}
def seed_iv(sym, px, exec_i):
    """A13 hybrid reference IVs from cached seed chains."""
    vals = []
    for q in range(max(0, exec_i - 252), exec_i):
        if (exec_i - q) % 5 == 0 or exec_i - q <= 60:
            d = px.index[q]
            if d < FREE_START: continue
            key = (sym, str(d.date()))
            if key not in _seed_cache:
                ch = P.chain(sym, d.date())
                _seed_cache[key] = P.atm_iv(ch, float(px.iloc[q]), d.date()) if ch is not None else None
                P._chain_cache.pop(f"chain_{sym}_{d.date()}.csv", None)
            if _seed_cache[key]: vals.append(_seed_cache[key])
    return vals

def event_ctx(e):
    sym = e["name"]; px = P.prices(sym)
    trig = pd.Timestamp(e["date"])
    if trig not in px.index: return None
    idx = px.index.get_loc(trig); exec_i = idx + 1
    if exec_i + 60 >= len(px): return {"excluded": "forward window", "sym": sym, "trigger": e["date"]}
    exec_date = px.index[exec_i].date(); spot = float(px.iloc[exec_i])
    ch = P.chain(sym, exec_date)
    if ch is None: return {"excluded": "exec chain missing", "sym": sym, "trigger": e["date"]}
    return dict(sym=sym, px=px, idx=idx, exec_i=exec_i, exec_date=exec_date, spot=spot, ch=ch, trigger=e["date"])

def make_picks():
    picks, seen, excl = [], set(), []
    for e in EVENTS:
        ctx = event_ctx(e)
        if ctx is None or "excluded" in ctx: excl.append(ctx or {"sym": e["name"], "excluded": "no price"}); continue
        end = ctx["px"].index[ctx["exec_i"] + 60].date()
        for right in "CP":
            for td, band in [(0.30, (21, 45)), (0.25, (21, 45)), (0.35, (21, 45)),
                             (0.30, (7, 14)), (0.30, (45, 60))]:
                for zv in [False, True]:
                    c = pick(ctx["ch"], ctx["spot"], ctx["exec_date"], right, zv, td, band)
                    if not c: continue
                    key = (ctx["sym"], str(c["exp"]), c.get("strike_raw", c["strike"]), right)
                    if key in seen: continue
                    seen.add(key)
                    picks.append({"sym": ctx["sym"], "exp": str(c["exp"]), "strike": c.get("strike_raw", c["strike"]),
                                  "right": right, "start": str(ctx["exec_date"]), "end": str(end)})
    (BASE / "picks.json").write_text(json.dumps(picks))
    print(f"picks {len(picks)} contracts, excluded events {len(excl)}: {excl[:10]}")

VARIANTS = {  # name -> kwargs overrides for D
    "D": {}, "D_noVIX": {"vix_on": False}, "D_noGreeks": {"greeks_on": False},
    "D_noZone": {"zone_on": False}, "D_noVolScale": {"volscale": False},
    "D_noSkew": {"skew_on": False},
    "D_iv40": {"gate_shift": -10}, "D_iv60": {"gate_shift": 10},
    "D_delta25": {"td": 0.25}, "D_delta35": {"td": 0.35},
    "D_dte_short": {"band": (7, 14)}, "D_dte_long": {"band": (45, 60)},
    "D_zerovol": {"zero_vol": True},
}

def run_d(ctx, vix, seed, iv_pct, earn_in_life, **kw):
    sym, px, spot, exec_i, exec_date, ch = ctx["sym"], ctx["px"], ctx["spot"], ctx["exec_i"], ctx["exec_date"], ctx["ch"]
    td = kw.get("td", 0.30); band = kw.get("band", (21, 45)); zv = kw.get("zero_vol", False)
    greeks_on = kw.get("greeks_on", True); zone_on = kw.get("zone_on", True)
    sup, res = zones(px, ctx["idx"], spot) if zone_on else (None, None)
    call = pick(ch, spot, exec_date, "C", zv, td, band, greeks_on, res if zone_on else None)
    put = pick(ch, spot, exec_date, "P", zv, td, band, greeks_on, sup if zone_on else None)
    rv20 = float(px.iloc[exec_i - 20:exec_i].pct_change().std() * math.sqrt(252))
    cut = 150 * (min(max(rv20 / 0.40, 0.7), 1.8) if kw.get("volscale", True) else 1.0)
    if zone_on and res and spot >= res: cut *= 1.25
    if zone_on and sup and spot <= sup * 1.02: cut *= 0.75
    v = float(vix.asof(px.index[ctx["idx"]])) if len(vix) else None
    v5 = float(vix.asof(px.index[ctx["idx"] - 5])) if ctx["idx"] >= 5 and len(vix) else None
    crash = kw.get("vix_on", True) and v is not None and (v >= 30 or (v >= 25 and v5 and v / v5 - 1 >= 0.20))
    gate = 50 + kw.get("gate_shift", 0)
    if kw.get("vix_on", True) and v is not None:
        if 20 <= v < 30 and v5 and v < v5 * 1.05: gate = min(gate, 40 + kw.get("gate_shift", 0))
        if v < 15: gate = max(gate, 65 + kw.get("gate_shift", 0))
    if crash: cut = 250.0
    # skew A7: 25d put IV - ATM IV
    skew = None
    if put and iv_pct is not None:
        atm = P.atm_iv(ch, spot, exec_date)
        if atm: skew = put["iv"] - atm
    d = P.Arm("D", spot); choice = "A"; mean20 = float(px.iloc[exec_i - 20:exec_i].mean())
    near_sup = (sup and spot <= sup * 1.02) or spot < mean20
    if iv_pct is not None and iv_pct >= gate and not earn_in_life:
        if near_sup and put and not crash and (not kw.get("skew_on", True) or skew is None or skew >= 0):
            choice = "C"
        elif call: choice = "B"
    if choice == "B" and call:
        d.sell_opt(call, min(max(1, round(cut / (100 * abs(call["delta"])))), 10))
    elif choice == "C" and put:
        d.sell_stock(P.TRIM, spot); P.sell_puts(d, put, cut, spot)
    else:
        choice = "A"; d.sell_stock(P.TRIM, spot)
    d.state = "trimmed"; d.last_switch = 0
    for j in range(61):
        i = exec_i + j; date = px.index[i].date(); s = float(px.iloc[i])
        P.mark(d, sym, date, s)
        if j == 60: break
        if d.switches < 4 and j - d.last_switch >= 5 and j > 0:
            m20 = float(px.iloc[i - 20:i].mean()); atr = float(px.iloc[i - 14:i].diff().abs().mean())
            deq = d.delta_eq(s, date)
            restore = d.state == "trimmed" and s >= m20 + 0.5 * atr and deq <= 950
            recut = d.state == "restored" and s <= m20 - 0.5 * atr and deq >= 900
            if restore or recut:
                ns = float(px.iloc[i + 1])
                if restore:
                    for o in list(d.opts):
                        q = quote_on(sym, o["exp"], o.get("strike_raw", o["strike"]), o["right"], date)
                        d.buy_opt(o, q[2] / o.get("split_f", 1) if q and q[2] > 0 else o["ask"])
                    if d.shares < P.NORM: d.buy_stock(P.NORM - d.shares, ns)
                    d.state = "restored"
                else:
                    if d.shares > P.NORM - P.TRIM: d.sell_stock(d.shares - (P.NORM - P.TRIM), ns)
                    d.state = "trimmed"
                d.switches += 1; d.last_switch = j
    return d, choice, cut, v, crash

def arm_stats(a):
    vals = [x for _, x in a.path]; peak, mdd = vals[0], 0.0
    for x in vals: peak = max(peak, x); mdd = min(mdd, x / peak - 1)
    prem_ledger = sum(e[5] * 100 * e[4] for e in a.ledger if e[0] == "sell_opt")
    return {"ret60": vals[-1] / a.start_value - 1, "maxdd": mdd, "premium": a.premium,
            "premium_ledger_diff": abs(prem_ledger - a.premium), "switches": a.switches,
            "assigned": a.assigned, "called": a.called, "bs_marks": a.bs_marks,
            "chain_marks": a.chain_marks, "no_trade": a.no_trade, "collateral": a.collateral,
            "final": vals[-1], "ledger": a.ledger}

def run_all():
    vix = pd.read_csv(DATA / "vix_close.csv", parse_dates=["Date"]).set_index("Date")["VIX_close"]
    results, excl = [], []
    for e in EVENTS:
        ctx = event_ctx(e)
        if ctx is None or "excluded" in ctx:
            excl.append(ctx or {"sym": e["name"], "trigger": e["date"], "excluded": "no price"}); continue
        sym, px, spot, exec_date = ctx["sym"], ctx["px"], ctx["spot"], ctx["exec_date"]
        seed = seed_iv(sym, px, ctx["exec_i"])
        iv_now = P.atm_iv(ctx["ch"], spot, exec_date)
        iv_pct = float(np.mean([s < iv_now for s in seed]) * 100) if iv_now and len(seed) >= 20 else None
        earn_dates = [datetime.date.fromisoformat(x) for x in EARN.get(sym, {}).get("dates", [])]
        earn_in_life = any(exec_date < x <= exec_date + datetime.timedelta(days=45) for x in earn_dates)
        rv20 = float(px.iloc[ctx["exec_i"] - 20:ctx["exec_i"]].pct_change().std() * math.sqrt(252))
        cut = 150 * min(max(rv20 / 0.40, 0.7), 1.8)
        arms = {}
        a = P.Arm("A", spot); a.sell_stock(P.TRIM, spot); arms["A"] = a
        arms["Hold"] = P.Arm("Hold", spot)
        call = pick(ctx["ch"], spot, exec_date, "C"); put = pick(ctx["ch"], spot, exec_date, "P")
        b = P.Arm("B", spot)
        if call: b.sell_opt(call, min(max(1, round(cut / (100 * abs(call["delta"])))), 10))
        else: b.sell_stock(P.TRIM, spot); b.no_trade += 1
        arms["B"] = b
        c_ = P.Arm("C", spot); c_.sell_stock(P.TRIM, spot)
        if put: P.sell_puts(c_, put, cut, spot)
        else: c_.no_trade += 1
        arms["C"] = c_
        # zero-vol sensitivity B/C
        for nm, right in [("B_zerovol", "C"), ("C_zerovol", "P")]:
            cc = pick(ctx["ch"], spot, exec_date, right, zero_vol=True)
            arm = P.Arm(nm, spot)
            if nm.startswith("C"): arm.sell_stock(P.TRIM, spot)
            if cc:
                if right == "C": arm.sell_opt(cc, min(max(1, round(cut / (100 * abs(cc["delta"])))), 10))
                else: P.sell_puts(arm, cc, cut, spot)
            else:
                if right == "C": arm.sell_stock(P.TRIM, spot)
                arm.no_trade += 1
            arms[nm] = arm
        meta = {}
        for vn, kw in VARIANTS.items():
            d, choice, dcut, v, crash = run_d(ctx, vix, seed, iv_pct, earn_in_life, **kw)
            arms[vn] = d; meta[vn] = {"choice": choice, "cut": dcut, "crash": bool(crash)}
        for j in range(61):
            i = ctx["exec_i"] + j; date = px.index[i].date(); s = float(px.iloc[i])
            for nm, arm in arms.items():
                if nm not in VARIANTS: P.mark(arm, sym, date, s)  # D variants marked inside run_d
        results.append({"sym": sym, "trigger": ctx["trigger"], "exec": str(exec_date), "spot": spot,
                        "iv": iv_now, "iv_pct": iv_pct, "seed_pts": len(seed), "rv20": rv20,
                        "earn_in_life": earn_in_life, "meta": meta,
                        "arms": {n: arm_stats(a) for n, a in arms.items()}})
        print(sym, ctx["trigger"], "seed", len(seed), "iv_pct", iv_pct, flush=True)
    out = {"events": results, "excluded": excl}
    (BASE / "full_results_raw.json").write_text(json.dumps(out, indent=1, default=str))
    print(f"done {len(results)} events, excluded {len(excl)}")
    summarise(out)

def nw_t(x, lag=5):
    x = np.asarray(x, float); n = len(x); mu = x.mean(); e = x - mu
    var = (e @ e) / n
    for l in range(1, lag + 1):
        w = 1 - l / (lag + 1); var += 2 * w * (e[l:] @ e[:-l]) / n
    se = math.sqrt(max(var, 0) / n)
    return mu / se if se > 0 else float("nan")

def summarise(out):
    ev = out["events"]; names = sorted({e["sym"] for e in ev})
    print(f"\nGATE: {len(ev)} events / {len(names)} names (need >=100/>=15) "
          f"{'PASS' if len(ev) >= 100 and len(names) >= 15 else 'FAIL'}; excluded {len(out['excluded'])}")
    arm_names = list(ev[0]["arms"].keys())
    summ = {}
    for n in arm_names:
        rets = np.array([e["arms"][n]["ret60"] for e in ev]); dds = np.array([e["arms"][n]["maxdd"] for e in ev])
        cal = rets.mean() / abs(dds.mean()) if dds.mean() else float("nan")
        summ[n] = {"mean_ret": float(rets.mean()), "mean_maxdd": float(dds.mean()), "calmar": float(cal),
                   "premium": float(sum(e["arms"][n]["premium"] for e in ev)),
                   "no_trade": int(sum(e["arms"][n]["no_trade"] for e in ev)),
                   "bs_marks": int(sum(e["arms"][n]["bs_marks"] for e in ev)),
                   "chain_marks": int(sum(e["arms"][n]["chain_marks"] for e in ev)),
                   "called": int(sum(e["arms"][n]["called"] for e in ev)),
                   "assigned": int(sum(e["arms"][n]["assigned"] for e in ev)),
                   "switches": int(sum(e["arms"][n]["switches"] for e in ev))}
        print(f"{n:12s} ret {100*rets.mean():+.2f}% maxDD {100*dds.mean():.2f}% Calmar {cal:.2f} "
              f"prem ${summ[n]['premium']:.0f} no_trade {summ[n]['no_trade']} bs {summ[n]['bs_marks']} "
              f"called {summ[n]['called']} assigned {summ[n]['assigned']} sw {summ[n]['switches']}")
    rng = np.random.default_rng(102)
    def paired(n):
        d = np.array([e["arms"][n]["ret60"] - e["arms"]["A"]["ret60"] for e in ev])
        boots = [rng.choice(d, len(d), replace=True).mean() for _ in range(2000)]
        return {"mean_spread": float(d.mean()), "nw_t": float(nw_t(d)),
                "boot_ci": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]}
    pairs = {n: paired(n) for n in arm_names if n != "A"}
    for n, p in pairs.items():
        print(f"{n}-A spread {100*p['mean_spread']:+.2f}pp NWt {p['nw_t']:.2f} bootCI [{100*p['boot_ci'][0]:+.2f},{100*p['boot_ci'][1]:+.2f}]pp")
    # sub-periods, without-top, bars for D
    d_spread = np.array([e["arms"]["D"]["ret60"] - e["arms"]["A"]["ret60"] for e in ev])
    order = np.argsort([e["trigger"] for e in ev]); thirds = np.array_split(order, 3)
    sub = [float(d_spread[t].mean()) for t in thirds]
    wo_top = float(np.delete(d_spread, np.argmax(d_spread)).mean())
    bars = {
        "1_calmar_and_ret_gt_A": bool(summ["D"]["calmar"] > summ["A"]["calmar"] and summ["D"]["mean_ret"] > summ["A"]["mean_ret"]),
        "2_nw_t>=2_or_boot_excl0": bool(pairs["D"]["nw_t"] >= 2 or pairs["D"]["boot_ci"][0] > 0),
        "3_maxdd_no_worse_1pp": bool(summ["D"]["mean_maxdd"] >= summ["A"]["mean_maxdd"] - 0.01),
        "4_subperiods_2of3": bool(sum(s > 0 for s in sub) >= 2),
        "5_robustness_sign": bool(all(pairs[n]["mean_spread"] > 0 for n in
                                  ["D_iv40", "D_iv60", "D_delta25", "D_delta35", "D_dte_short", "D_dte_long"])),
        "6_without_top_event": bool(wo_top > 0),
    }
    a6 = {"max_premium_ledger_diff": float(max(a["premium_ledger_diff"] for e in ev for a in e["arms"].values())),
          "seed_pts_min_med": [int(min(e["seed_pts"] for e in ev)), int(np.median([e["seed_pts"] for e in ev]))],
          "iv_pct_null": int(sum(e["iv_pct"] is None for e in ev)),
          "earn_in_life": int(sum(e["earn_in_life"] for e in ev)),
          "crash_events": int(sum(e["meta"]["D"]["crash"] for e in ev)),
          "d_choices": {c: int(sum(e["meta"]["D"]["choice"] == c for e in ev)) for c in "ABC"}}
    verdict = "PASS" if all(bars.values()) else "FAIL"
    print("subperiod D-A pp", [round(100 * s, 2) for s in sub], "without-top pp", round(100 * wo_top, 2))
    print("BARS", bars, "\nA6", a6, "\nVERDICT", verdict)
    (BASE / "full_summary.json").write_text(json.dumps(
        {"gate_events": len(ev), "gate_names": len(names), "excluded": out["excluded"],
         "summary": summ, "paired_vs_A": pairs, "subperiod_spread": sub,
         "without_top_spread": wo_top, "bars": bars, "a6": a6, "verdict": verdict}, indent=1, default=str))

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "picks": make_picks()
    elif len(sys.argv) > 1 and sys.argv[1] == "summary":
        summarise(json.loads((BASE / "full_results_raw.json").read_text()))
    else: run_all()
