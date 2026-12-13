"""Test #102 follow-up (Ani directed 2026-12-12 evening): timing/churn decomposition.
EXPLORATORY / POST-HOC. Cache only, no network, no key. Same fills/costs/PIT as full_run.
Reproduces A/C/D first (assert vs full_results_raw.json), then new arms:
  D_no_restore      initial D choice only, zero switches
  D_restore_strong  restore only on breakout strength: s>=m20+1.0ATR AND s>prior-20d high
                    (recut unchanged); original restore was s>=m20+0.5ATR
  C_zone_gated      C but puts sold only if spot <= PIT support*1.02, else = A (cash)
"""
import datetime, json, math, pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import pilot_v2 as P
import full_run as F

BASE = P.BASE; DATA = P.DATA
RAW = json.loads((BASE / "full_results_raw.json").read_text())
RAW_BY = {(e["sym"], e["trigger"]): e for e in RAW["events"]}
VIX = pd.read_csv(DATA / "vix_close.csv", parse_dates=["Date"]).set_index("Date")["VIX_close"]

def stats(arm):
    vals = [x for _, x in arm.path]; peak, mdd = vals[0], 0.0
    for x in vals: peak = max(peak, x); mdd = min(mdd, x / peak - 1)
    return {"ret60": vals[-1] / arm.start_value - 1, "maxdd": mdd,
            "premium": arm.premium, "switches": arm.switches,
            "assigned": arm.assigned, "called": arm.called, "no_trade": arm.no_trade,
            "path": [round(v / arm.start_value, 6) for v in vals]}

def run_d_variant(ctx, iv_pct, earn_in_life, mode):
    """mode: orig | no_restore | restore_strong. Mirrors full_run.run_d defaults."""
    sym, px, spot, exec_i, exec_date, ch = ctx["sym"], ctx["px"], ctx["spot"], ctx["exec_i"], ctx["exec_date"], ctx["ch"]
    sup, res = F.zones(px, ctx["idx"], spot)
    call = F.pick(ch, spot, exec_date, "C", False, 0.30, (21, 45), True, res)
    put = F.pick(ch, spot, exec_date, "P", False, 0.30, (21, 45), True, sup)
    rv20 = float(px.iloc[exec_i - 20:exec_i].pct_change().std() * math.sqrt(252))
    cut = 150 * min(max(rv20 / 0.40, 0.7), 1.8)
    if res and spot >= res: cut *= 1.25
    if sup and spot <= sup * 1.02: cut *= 0.75
    v = float(VIX.asof(px.index[ctx["idx"]])) if len(VIX) else None
    v5 = float(VIX.asof(px.index[ctx["idx"] - 5])) if ctx["idx"] >= 5 and len(VIX) else None
    crash = v is not None and (v >= 30 or (v >= 25 and v5 and v / v5 - 1 >= 0.20))
    gate = 50
    if v is not None:
        if 20 <= v < 30 and v5 and v < v5 * 1.05: gate = min(gate, 40)
        if v < 15: gate = max(gate, 65)
    if crash: cut = 250.0
    skew = None
    if put and iv_pct is not None:
        atm = P.atm_iv(ch, spot, exec_date)
        if atm: skew = put["iv"] - atm
    d = P.Arm("D", spot); choice = "A"
    mean20 = float(px.iloc[exec_i - 20:exec_i].mean())
    near_sup = (sup and spot <= sup * 1.02) or spot < mean20
    if iv_pct is not None and iv_pct >= gate and not earn_in_life:
        if near_sup and put and not crash and (skew is None or skew >= 0): choice = "C"
        elif call: choice = "B"
    if choice == "B" and call:
        d.sell_opt(call, min(max(1, round(cut / (100 * abs(call["delta"])))), 10))
    elif choice == "C" and put:
        d.sell_stock(P.TRIM, spot); P.sell_puts(d, put, cut, spot)
    else:
        choice = "A"; d.sell_stock(P.TRIM, spot)
    d.state = "trimmed"; d.last_switch = 0
    switches, delta_path, shares_path = [], [], []
    for j in range(61):
        i = exec_i + j; date = px.index[i].date(); s = float(px.iloc[i])
        P.mark(d, sym, date, s)
        delta_path.append(round(d.delta_eq(s, date), 1)); shares_path.append(d.shares)
        if j == 60: break
        if mode != "no_restore" and d.switches < 4 and j - d.last_switch >= 5 and j > 0:
            m20 = float(px.iloc[i - 20:i].mean()); atr = float(px.iloc[i - 14:i].diff().abs().mean())
            deq = d.delta_eq(s, date)
            if mode == "restore_strong":
                restore = (d.state == "trimmed" and s >= m20 + 1.0 * atr
                           and s > float(px.iloc[i - 20:i].max()) and deq <= 950)
            else:
                restore = d.state == "trimmed" and s >= m20 + 0.5 * atr and deq <= 950
            recut = d.state == "restored" and s <= m20 - 0.5 * atr and deq >= 900
            if restore or recut:
                ns = float(px.iloc[i + 1])
                kind = "restore" if restore else "recut"
                if restore:
                    for o in list(d.opts):
                        q = F.quote_on(sym, o["exp"], o.get("strike_raw", o["strike"]), o["right"], date)
                        d.buy_opt(o, q[2] / o.get("split_f", 1) if q and q[2] > 0 else o["ask"])
                    if d.shares < P.NORM: d.buy_stock(P.NORM - d.shares, ns)
                    d.state = "restored"
                else:
                    if d.shares > P.NORM - P.TRIM: d.sell_stock(d.shares - (P.NORM - P.TRIM), ns)
                    d.state = "trimmed"
                d.switches += 1; d.last_switch = j
                fwd = {}
                for h in (5, 10, 20):
                    if i + 1 + h < len(px): fwd[f"fwd{h}"] = float(px.iloc[i + 1 + h] / ns - 1)
                switches.append({"day": j, "signal_date": str(date), "exec_price": ns,
                                  "kind": kind, "delta_eq_before": round(deq, 1), **fwd})
    return d, choice, switches, delta_path, shares_path

def main():
    out_events = []
    for e in F.EVENTS:
        ctx = F.event_ctx(e)
        if ctx is None or "excluded" in ctx: continue
        sym, px, spot, exec_i, exec_date = ctx["sym"], ctx["px"], ctx["spot"], ctx["exec_i"], ctx["exec_date"]
        raw = RAW_BY[(sym, ctx["trigger"])]
        iv_pct, earn = raw["iv_pct"], raw["earn_in_life"]
        rv20 = float(px.iloc[exec_i - 20:exec_i].pct_change().std() * math.sqrt(252))
        cut = 150 * min(max(rv20 / 0.40, 0.7), 1.8)
        sup, res = F.zones(px, ctx["idx"], spot)
        arms = {}
        a = P.Arm("A", spot); a.sell_stock(P.TRIM, spot); arms["A"] = a
        arms["Hold"] = P.Arm("Hold", spot)
        put = F.pick(ctx["ch"], spot, exec_date, "P")
        c_ = P.Arm("C", spot); c_.sell_stock(P.TRIM, spot)
        n_put = 0
        if put: n_put = P.sell_puts(c_, put, cut, spot)
        else: c_.no_trade += 1
        arms["C"] = c_
        cz = P.Arm("C_zone_gated", spot); cz.sell_stock(P.TRIM, spot)
        zone_ok = bool(sup and spot <= sup * 1.02)
        if put and zone_ok: P.sell_puts(cz, put, cut, spot)
        else: cz.no_trade += 1
        arms["C_zone_gated"] = cz
        dmeta = {}
        for mode, nm in [("orig", "D"), ("no_restore", "D_no_restore"), ("restore_strong", "D_restore_strong")]:
            d, choice, sw, dpath, spath = run_d_variant(ctx, iv_pct, earn, mode)
            arms[nm] = d
            dmeta[nm] = {"choice": choice, "switch_list": sw, "delta_path": dpath, "shares_path": spath}
        # delta paths for A/C/Hold need marking loop; capture delta each day
        delta_paths = {nm: [] for nm in ["A", "C", "Hold", "C_zone_gated"]}
        for j in range(61):
            i = exec_i + j; date = px.index[i].date(); s = float(px.iloc[i])
            for nm in delta_paths:
                P.mark(arms[nm], sym, date, s)
                delta_paths[nm].append(round(arms[nm].delta_eq(s, date), 1))
        fwd_px = [float(x) for x in px.iloc[exec_i:exec_i + 61]]
        trough_j = int(np.argmin(fwd_px))
        rec = {"sym": sym, "trigger": ctx["trigger"], "exec": str(exec_date), "spot": spot,
               "iv_pct": iv_pct, "rv20": rv20, "sup": sup, "res": res,
               "spot_over_sup": (spot / sup - 1) if sup else None,
               "spot_vs_mean20": spot / float(px.iloc[exec_i - 20:exec_i].mean()) - 1,
               "prior20_ret": float(px.iloc[exec_i - 1] / px.iloc[exec_i - 21] - 1),
               "prior5_ret": float(px.iloc[exec_i - 1] / px.iloc[exec_i - 6] - 1),
               "trough_day": trough_j, "trough_ret": fwd_px[trough_j] / spot - 1,
               "end_ret": fwd_px[-1] / spot - 1,
               "rebound_from_trough": fwd_px[-1] / fwd_px[trough_j] - 1,
               "put": ({"strike": put["strike"], "bid": put["bid"], "delta": put["delta"],
                        "iv": put["iv"], "exp": str(put["exp"]), "contracts": n_put,
                        "strike_over_spot": put["strike"] / spot,
                        "premium_pct_spot": put["bid"] * 100 * n_put / (1000 * spot)} if put else None),
               "zone_ok": zone_ok, "dmeta": dmeta, "delta_paths": delta_paths,
               "arms": {nm: stats(arm) for nm, arm in arms.items()}}
        out_events.append(rec)
        print(sym, ctx["trigger"], "Dsw", arms["D"].switches, flush=True)
    # reproduction check vs raw
    maxdiff = {}
    for nm in ["A", "C", "D", "Hold"]:
        maxdiff[nm] = max(abs(ev["arms"][nm]["ret60"] - RAW_BY[(ev["sym"], ev["trigger"])]["arms"][nm]["ret60"])
                          for ev in out_events)
    print("REPRO max |ret diff| vs full_results_raw:", maxdiff)
    (BASE / "followup_results.json").write_text(json.dumps(
        {"events": out_events, "repro_max_ret_diff": maxdiff}, indent=1, default=str))
    summarise(out_events)

def nw_t(x, lag=5):
    x = np.asarray(x, float); n = len(x); mu = x.mean(); e = x - mu
    var = (e @ e) / n
    for l in range(1, lag + 1):
        var += 2 * (1 - l / (lag + 1)) * (e[l:] @ e[:-l]) / n
    se = math.sqrt(max(var, 0) / n)
    return mu / se if se > 0 else float("nan")

def summarise(ev):
    names = list(ev[0]["arms"].keys())
    print(f"\nn={len(ev)}")
    summ = {}
    for nm in names:
        rets = np.array([e["arms"][nm]["ret60"] for e in ev])
        dds = np.array([e["arms"][nm]["maxdd"] for e in ev])
        spread = rets - np.array([e["arms"]["A"]["ret60"] for e in ev])
        dd_spread = dds - np.array([e["arms"]["A"]["maxdd"] for e in ev])
        summ[nm] = {"mean_ret": float(rets.mean()), "mean_maxdd": float(dds.mean()),
                    "calmar": float(rets.mean() / abs(dds.mean())),
                    "spread_vs_A_pp": float(100 * spread.mean()), "nw_t_vs_A": float(nw_t(spread)),
                    "dd_diff_vs_A_pp": float(100 * dd_spread.mean()),
                    "switches": int(sum(e["arms"][nm]["switches"] for e in ev)),
                    "no_trade": int(sum(e["arms"][nm]["no_trade"] for e in ev)),
                    "assigned": int(sum(e["arms"][nm]["assigned"] for e in ev))}
        s = summ[nm]
        print(f"{nm:18s} ret {100*s['mean_ret']:+.2f}% DD {100*s['mean_maxdd']:.2f}% Cal {s['calmar']:.3f} "
              f"vsA {s['spread_vs_A_pp']:+.2f}pp t={s['nw_t_vs_A']:.2f} DDdiff {s['dd_diff_vs_A_pp']:+.2f}pp sw={s['switches']}")
    (BASE / "followup_summary.json").write_text(json.dumps(summ, indent=1))

if __name__ == "__main__":
    main()
