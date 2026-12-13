"""Test #102 follow-up B: covered-call upside decomposition + B-gated (EXPLORATORY post-hoc).
B_gated_hold: sell calls ONLY if room to PIT resistance <=5% (upside capped);
  otherwise hold 1000 sh uncovered (=Hold that event).
B_gated_cash: same gate; otherwise trim to cash (=A that event).
Sensitivity room<=2%. Same fills/costs/PIT as full_run. Cache only."""
import json, math, pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import pilot_v2 as P, full_run as F
from followup import stats, nw_t, RAW_BY

BASE = P.BASE
GRADES = {(e["name"], e["date"]): (e["from_grade"], e["to_grade"]) for e in F.EVENTS}

def main():
    ev = []
    for e in F.EVENTS:
        ctx = F.event_ctx(e)
        if ctx is None or "excluded" in ctx: continue
        sym, px, spot, exec_i, exec_date = ctx["sym"], ctx["px"], ctx["spot"], ctx["exec_i"], ctx["exec_date"]
        raw = RAW_BY[(sym, ctx["trigger"])]
        rv20 = float(px.iloc[exec_i - 20:exec_i].pct_change().std() * math.sqrt(252))
        cut = 150 * min(max(rv20 / 0.40, 0.7), 1.8)
        sup, res = F.zones(px, ctx["idx"], spot)
        room = (res / spot - 1) if res else None
        call = F.pick(ctx["ch"], spot, exec_date, "C")
        arms = {}
        a = P.Arm("A", spot); a.sell_stock(P.TRIM, spot); arms["A"] = a
        arms["Hold"] = P.Arm("Hold", spot)
        def make_b(nm, gate_room):
            arm = P.Arm(nm, spot)
            capped = gate_room is not None and room is not None and room <= gate_room
            if gate_room is None or capped:
                if call: arm.sell_opt(call, min(max(1, round(cut / (100 * abs(call["delta"])))), 10))
                else: arm.sell_stock(P.TRIM, spot); arm.no_trade += 1
            elif nm.endswith("_cash"):
                arm.sell_stock(P.TRIM, spot)
            # else hold uncovered: do nothing
            return arm
        arms["B"] = make_b("B", None)
        arms["B_gated_hold"] = make_b("B_gated_hold", 0.05)
        arms["B_gated_cash"] = make_b("B_gated_cash", 0.05)
        arms["B_gated2_hold"] = make_b("B_gated2_hold", 0.02)
        for j in range(61):
            i = exec_i + j; date = px.index[i].date(); s = float(px.iloc[i])
            for arm in arms.values(): P.mark(arm, sym, date, s)
        fwd = [float(x) for x in px.iloc[exec_i:exec_i + 61]]
        fg, tg = GRADES[(sym, ctx["trigger"])]
        ev.append({"sym": sym, "trigger": ctx["trigger"], "exec": str(exec_date), "spot": spot,
                   "from_grade": fg, "to_grade": tg, "iv_pct": raw["iv_pct"], "room_to_res": room,
                   "sup": sup, "res": res,
                   "spot_vs_mean20": spot / float(px.iloc[exec_i - 20:exec_i].mean()) - 1,
                   "prior20_ret": float(px.iloc[exec_i - 1] / px.iloc[exec_i - 21] - 1),
                   "end_ret": fwd[-1] / spot - 1, "max_ret": max(fwd) / spot - 1,
                   "call": ({"strike": call["strike"], "bid": call["bid"], "delta": call["delta"],
                             "strike_over_spot": call["strike"] / spot} if call else None),
                   "arms": {nm: stats(arm) for nm, arm in arms.items()}})
    maxdiff = max(abs(e["arms"]["B"]["ret60"] - RAW_BY[(e["sym"], e["trigger"])]["arms"]["B"]["ret60"]) for e in ev)
    print("REPRO B max |ret diff|", maxdiff, "n", len(ev))
    (BASE / "followup_b_results.json").write_text(json.dumps({"events": ev, "repro_b_max_diff": maxdiff}, indent=1, default=str))
    def pp(x): return round(100 * float(x), 2)
    summ = {}
    for nm in ev[0]["arms"]:
        rets = np.array([e["arms"][nm]["ret60"] for e in ev]); dds = np.array([e["arms"][nm]["maxdd"] for e in ev])
        row = {"mean_ret": float(rets.mean()), "mean_maxdd": float(dds.mean()),
               "calmar": float(rets.mean() / abs(dds.mean())),
               "called": int(sum(e["arms"][nm]["called"] for e in ev)),
               "premium": float(sum(e["arms"][nm]["premium"] for e in ev))}
        for base in ["A", "B", "Hold"]:
            if nm != base:
                sp = rets - np.array([e["arms"][base]["ret60"] for e in ev])
                row[f"vs_{base}_pp"] = pp(sp.mean()); row[f"t_vs_{base}"] = round(float(nw_t(sp)), 2)
        summ[nm] = row
        print(nm, f"ret {pp(rets.mean()):+.2f}% DD {pp(dds.mean()):.2f}% Cal {row['calmar']:.3f} called {row['called']}",
              {k: v for k, v in row.items() if k.startswith(("vs_", "t_vs"))})
    print("gate room<=5% n", sum(1 for e in ev if e["room_to_res"] is not None and e["room_to_res"] <= 0.05),
          "room<=2% n", sum(1 for e in ev if e["room_to_res"] is not None and e["room_to_res"] <= 0.02),
          "no res n", sum(1 for e in ev if e["room_to_res"] is None))
    def bucket(label, keyfn, bins):
        print("\nBUCKET", label); rows = []
        for lo, hi, name in bins:
            sel = [e for e in ev if keyfn(e) is not None and lo <= keyfn(e) < hi]
            if not sel: continue
            ba = np.array([e["arms"]["B"]["ret60"] - e["arms"]["A"]["ret60"] for e in sel])
            bh = np.array([e["arms"]["B"]["ret60"] - e["arms"]["Hold"]["ret60"] for e in sel])
            dd = np.array([e["arms"]["B"]["maxdd"] - e["arms"]["A"]["maxdd"] for e in sel])
            rows.append({"bucket": name, "n": len(sel), "B_A_pp": pp(ba.mean()), "B_Hold_pp": pp(bh.mean()),
                         "DDdiff_pp": pp(dd.mean()), "called": int(sum(e["arms"]["B"]["called"] for e in sel))})
            print(f"  {name:20s} n={len(sel):3d} B-A {pp(ba.mean()):+.2f}pp B-Hold {pp(bh.mean()):+.2f}pp DDdiff {pp(dd.mean()):+.2f}pp called {rows[-1]['called']}")
        summ[label] = rows
    bucket("room_to_res", lambda e: e["room_to_res"], [(0, 0.02, "room <=2%"), (0.02, 0.05, "room 2-5%"), (0.05, 0.10, "room 5-10%"), (0.10, 9, "room >10%")])
    bucket("spot_vs_mean20", lambda e: e["spot_vs_mean20"], [(-1, -0.05, "<-5% vs m20"), (-0.05, 0, "-5..0"), (0, 0.05, "0..5"), (0.05, 9, ">5")])
    bucket("iv_pct", lambda e: e["iv_pct"], [(0, 40, "iv<40"), (40, 60, "iv40-60"), (60, 80, "iv60-80"), (80, 101, "iv80+")])
    bucket("end_ret_realized", lambda e: e["end_ret"], [(-1, -0.10, "end <-10%"), (-0.10, 0, "end -10..0"), (0, 0.15, "end 0..15"), (0.15, 9, "end >15%")])
    for tg in ["B", "C"]:
        sel = [e for e in ev if e["to_grade"] == tg]
        ba = np.array([e["arms"]["B"]["ret60"] - e["arms"]["A"]["ret60"] for e in sel])
        print(f"to_grade {tg} n={len(sel)} B-A {pp(ba.mean()):+.2f}pp called {sum(e['arms']['B']['called'] for e in sel)}")
    sel = [e for e in ev if e["arms"]["B"]["called"] > 0]
    ba = np.array([e["arms"]["B"]["ret60"] - e["arms"]["A"]["ret60"] for e in sel])
    print(f"called-away events n={len(sel)} B-A {pp(ba.mean()):+.2f}pp; not called n={len(ev)-len(sel)} "
          f"B-A {pp(np.mean([e['arms']['B']['ret60']-e['arms']['A']['ret60'] for e in ev if e['arms']['B']['called']==0])):+.2f}pp")
    (BASE / "followup_b_summary.json").write_text(json.dumps(summ, indent=1, default=str))

if __name__ == "__main__":
    main()
