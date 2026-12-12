#!/usr/bin/env python3
"""
Multi-name sleeve test — DIVERSIFICATION, not sizing.
Paper only. No trades placed.

QUESTION (Ani, 2026-11-08): SNDK graded A at the Oct 27 reset (conviction
2.11) but has no Buy, because the H3 sleeve holds ONE name at a time and MU
(A, 2.275) occupies it. SNDK was never bought in the 4-year backtest for the
same reason. Does holding several A-graded names at once fix H3's
single-trade dependence (MU +269% carries the pass)?

PRE-REGISTERED SPEC (fixed before running; nothing below was changed after
seeing results):
- Selection FIXED: H2 grade system — entry at A/A+ only, exit anything below
  A at resets, reset every 20 sessions on the backtest anchor grid
  (2022-10-03), park SPY when flat. No-sentiment replication (A+ never
  fires). 56-name universe (54 tradeable), yfinance prices, EDGAR facts,
  window 2022-10-03-2026-11-06, $10k, 7.5 bps/side. Panels and evaluation
  reused verbatim by importing the sizing-rules script as a module.
- VARIANTS (all full portfolios: 80% SPY + 20% sleeve):
    D0: Baseline H3, single position, flat sizing — reproduce exactly
        (+185.9% overall, Sharpe 1.57, maxDD -21.1%, test +73.3%).
    D1: up to 3 names, EQUAL weight within the sleeve (each 1/3 of sleeve
        = 6.67% of account).
    D2: up to 5 names, EQUAL weight within the sleeve (each 1/5 of sleeve
        = 4% of account).
    D3: up to 3 names, CONVICTION-weighted within the sleeve (weight
        proportional to conviction at the reset, no cap beyond the sleeve
        total).
- RESET RULES (identical for D1-D3, fixed in advance):
  - At each reset, hold any sleeve name still grading A; SELL any sleeve
    name grading below A (full exit of that name).
  - Fill empty slots with the highest-conviction A names not already held,
    until slots are full or no A names remain.
  - If a held name is still A but falls out of the top-N by conviction
    while another A name ranks higher, HOLD it anyway (no rotation between
    A names — same rule as H3; only below-A triggers a sale).
  - Rebalance the sleeve to target weights at each reset; costs 7.5
    bps/side apply to every sleeve buy/sell/rebalance trade that changes
    share counts. Park unfilled sleeve cash in SPY.
  - If no name grades A, the whole sleeve parks in SPY.
- WEIGHT DEFINITION (stated explicitly, because the task text leaves one
  degree of freedom): target weights sum to k/N of the sleeve, where k is
  the number of names actually held after fills and N the slot cap — i.e.
  empty slots park in SPY, for D1, D2 AND D3 (the task's "park unfilled
  sleeve cash in SPY" applies to all three). Within the held names:
  D1/D2 split the k/N equally (1/N each); D3 splits it in proportion to
  conviction (w_i = (k/N) * max(conv_i, 0.05) / sum(max(conv, 0.05)) over
  held names). "No cap beyond the sleeve total" in D3 means one name may
  take more than 1/N of the sleeve when its conviction dominates; the
  sleeve total itself is the only cap.
- COST CONVENTION (mirrors run_sleeve): targets are SOURCE-dollar
  allocations; a buy funded from cash yields shares worth (1-cost) of the
  cash used, a buy funded from a park sale yields (1-cost)^2 (park-sale
  leg + buy leg). Sells realise (1-cost) of the dollars sold. Parking
  leftover cash pays (1-cost). Trade nets reported are price-based
  (out/in)*(1-cost)^2 - 1, same as prior tests; portfolio totals come
  from the value series.
- WALK-FORWARD: tune 2022-10-03-2024-12-31, test 2025-01-02-2026-11-06
  unseen. A variant passes only if it passes the gate on the test period
  AND overall. Sub-periods G1/G2/G3 as in prior tests.
- GATE (same as before): beat BOTH SPY (+111.2% overall, Sharpe 1.24,
  maxDD -18.8%) and QQQ (+145.6%, Sharpe 1.14, maxDD -22.8%) total return
  overall AND in at least 2 of 3 sub-periods, max drawdown no worse than
  SPY by more than 5pp, Sharpe at least as good as SPY. Test-period
  benchmarks computed separately.
- VERDICT RULE (fixed in advance): a multi-name variant becomes the
  candidate to replace flat H3 in the paper trade ONLY if it passes the
  gate AND survives single-trade sensitivity (pass intact without its
  largest trade). Beating flat H3 on return alone is not enough, and
  passing the gate while still single-trade dependent is not an
  improvement. If none qualifies: stay with flat H3; diversification as
  tested does not fix the dependence. Changing the paper trade needs Ani's
  explicit go-ahead in any case — this script changes nothing.
- SINGLE-TRADE SENSITIVITY (re-run method): the simulation is re-run with
  the largest trade excluded — the ticker is barred from candidacy over the
  trade's [entry, exit) window and one slot stays blocked (parked in SPY)
  for that window. Everything else runs identically. For the single-name
  D0 this must reproduce H3's known without-MU figure (+114.6%, FAIL);
  that agreement validates the method. (An earlier return-splice draft of
  this function was dropped: it recorded holding values pre-trade, so the
  entry session's value was 0 and the counterfactual sleeve collapsed.)

EVIDENCE RULE (Ani, 2026-11-08): trust ONLY the repo's grading logic.
Nothing else the repo says is used as evidence.
"""
import sys, json, importlib.util, csv
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, OUT)

# Import the sizing-rules module: re-runs its panel build + S1-S5 (verifies S1
# reproduces H3) and exposes every panel/engine as globals.
_spec = importlib.util.spec_from_file_location(
    "sizing_rules", f"{OUT}/sizing-rules-test-2026-11-08.py")
sz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sz)

T, N = sz.T, sz.N
cal, ADJ, CLOSE = sz.cal, sz.ADJ, sz.CLOSE
SPY_ADJ = sz.SPY_ADJ
G2, C2 = sz.G2, sz.C2
RESETS = sz.RESETS
ORD, GRADES = sz.ORD, sz.GRADES
COST, START_CAP = sz.COST, sz.START_CAP
uix, UNIVERSE = sz.uix, sz.UNIVERSE
start_idx = sz.start_idx
cal_w = sz.cal_w
blend_curve = sz.blend_curve
evaluate = sz.evaluate
summarise_trades = sz.summarise_trades

print("=== multi-name sleeve engine ===", flush=True)

def run_multi_sleeve(grades, conviction, n_max, weighting, cost=COST, blocked=None):
    """Sleeve-only simulation ($10k) holding up to n_max A names.

    weighting: 'equal' or 'conviction'. Weights sum to k/n_max of the
    sleeve (k = names held after fills); the rest parks in SPY.
    blocked: list of (ticker, i0, i1) — for single-trade sensitivity:
    that ticker is barred from fills for resets i in [i0, i1) and one
    slot stays blocked (parked in SPY) over the same window.
    Returns a run_sleeve-style dict plus avg_names_held, avg_invested_frac,
    reset_holdings, open_list.
    """
    assert weighting in ("equal", "conviction")
    blocked = blocked or []
    holdings = {}          # ticker -> shares
    entry_info = {}        # ticker -> dict(in date/px/weight/conviction/entry_idx)
    park_shares = 0.0
    cash = START_CAP
    values = []
    trades = []            # all entry rows + closed rows (run_grade style)
    in_days = 0
    park_days = 0
    names_sum = 0.0
    inv_sum = 0.0
    inv_days = 0
    reset_holdings = []
    for i, dt in enumerate(cal):
        # mark to market
        S = cash + park_shares * float(SPY_ADJ[i])
        for t, sh in holdings.items():
            S += sh * float(ADJ[i, uix[t]])
        if holdings:
            if i >= start_idx:
                in_days += 1
                names_sum += len(holdings)
                inv = sum(sh * float(ADJ[i, uix[t]]) for t, sh in holdings.items())
                inv_sum += inv / S if S > 0 else 0.0
                inv_days += 1
        elif park_shares > 0 and i >= start_idx:
            park_days += 1
        if i in RESETS:
            # blocked slots / barred tickers at this reset (sensitivity only)
            n_blocked = sum(1 for (bt, b0, b1) in blocked if b0 <= i < b1)
            barred = {bt for (bt, b0, b1) in blocked if b0 <= i < b1}
            n_eff = n_max - n_blocked
            # 1. sell held names grading below A (full exit of that name)
            for t in list(holdings.keys()):
                if int(grades[i, uix[t]]) < ORD["A"]:
                    px = float(ADJ[i, uix[t]])
                    v_cur = holdings[t] * px
                    proceeds = v_cur * (1 - cost)
                    cash += proceeds
                    ei = entry_info.pop(t)
                    trades.append({"ticker": t, "in": ei["in"], "out": str(dt.date()),
                                   "in_px": ei["in_px"], "out_px": px,
                                   "net": (px / ei["in_px"]) * (1 - cost) ** 2 - 1,
                                   "hold_days": i - ei["entry_idx"],
                                   "entry_grade": ei["entry_grade"],
                                   "entry_weight": ei["entry_weight"],
                                   "entry_conviction": ei["entry_conviction"]})
                    del holdings[t]
            # 2. target set: held A names + fill empty slots, highest conviction first
            held = list(holdings.keys())
            slots_free = n_eff - len(held)
            fills = []
            if slots_free > 0:
                cands = [(float(conviction[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(grades[i, j]) >= ORD["A"] and t not in holdings
                         and t not in barred]
                cands.sort(reverse=True)
                fills = [t for _, t in cands[:slots_free]]
            target = held + fills
            k = len(target)
            # 3. target source-dollar allocations
            S_tot = cash + park_shares * float(SPY_ADJ[i])
            for t, sh in holdings.items():
                S_tot += sh * float(ADJ[i, uix[t]])
            weights = {}
            if k > 0:
                base = k / n_max
                if weighting == "equal":
                    for t in target:
                        weights[t] = 1.0 / n_max
                else:
                    raw = {t: max(float(conviction[i, uix[t]]), 0.05) for t in target}
                    tot = sum(raw.values())
                    for t in target:
                        weights[t] = base * raw[t] / tot
            alloc = {t: weights[t] * S_tot for t in target}
            # 4a. sells first (names whose allocation fell below current value)
            for t in list(holdings.keys()):
                if t not in target:
                    continue
                px = float(ADJ[i, uix[t]])
                v_cur = holdings[t] * px
                if v_cur > alloc[t] + 1e-9:
                    sell_val = v_cur - alloc[t]
                    sh_sold = sell_val / px
                    cash += sell_val * (1 - cost)
                    holdings[t] -= sh_sold
            # 4b. buys (new names + top-ups), source dollars; cash first, then park
            for t in target:
                px = float(ADJ[i, uix[t]])
                v_cur = holdings.get(t, 0.0) * px
                need = alloc[t] - v_cur
                if need <= 1e-9:
                    continue
                avail = cash + park_shares * float(SPY_ADJ[i])
                need = min(need, avail)
                if need <= 1e-9:
                    continue
                from_cash = min(need, cash)
                cash -= from_cash
                from_park = need - from_cash
                park_shares -= from_park / float(SPY_ADJ[i])
                buy_cash = from_cash + from_park * (1 - cost)
                new_sh = buy_cash * (1 - cost) / px
                is_new = t not in holdings
                holdings[t] = holdings.get(t, 0.0) + new_sh
                if is_new:
                    entry_info[t] = {"in": str(dt.date()), "in_px": px,
                                     "entry_grade": GRADES[3 - int(grades[i, uix[t]])],
                                     "entry_weight": weights[t],
                                     "entry_conviction": float(conviction[i, uix[t]]),
                                     "entry_idx": i}
                    trades.append({"ticker": t, "in": str(dt.date()), "out": None,
                                   "in_px": px, "out_px": None, "net": None,
                                   "hold_days": None,
                                   "entry_grade": GRADES[3 - int(grades[i, uix[t]])],
                                   "entry_weight": weights[t],
                                   "entry_conviction": float(conviction[i, uix[t]])})
            # 5. park leftover cash
            if cash > 0:
                park_shares += cash * (1 - cost) / float(SPY_ADJ[i])
                cash = 0.0
            reset_holdings.append((str(dt.date()), sorted(holdings.keys()),
                                   {t: round(weights.get(t, 0.0), 4) for t in sorted(holdings.keys())}))
        # recompute sleeve value after reset trades
        if holdings or park_shares > 0 or cash > 0:
            S = cash + park_shares * float(SPY_ADJ[i])
            for t, sh in holdings.items():
                S += sh * float(ADJ[i, uix[t]])
        values.append(S)
    closed = [tr for tr in trades if tr["out"] is not None]
    open_list = []
    for t, ei in entry_info.items():
        j = uix[t]
        unrl = float(ADJ[-1, j]) / ei["in_px"] - 1
        open_list.append({"ticker": t, "in": ei["in"], "in_px": ei["in_px"],
                          "unrealised": unrl, "entry_weight": ei["entry_weight"],
                          "entry_conviction": ei["entry_conviction"],
                          "hold_days": (T - 1) - ei["entry_idx"]})
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days,
            "open": [o["ticker"] for o in open_list], "open_list": open_list,
            "avg_names_held": (names_sum / in_days) if in_days else 0.0,
            "avg_invested_frac": (inv_sum / inv_days) if inv_days else 0.0,
            "reset_holdings": reset_holdings}

def largest_trade_multi(sleeve_res):
    """Largest contributing trade: closed by net return, open by unrealised."""
    best = None
    for tr in sleeve_res["trades"]:
        if tr.get("net") is not None and (best is None or tr["net"] > best["ret"]):
            best = {"ticker": tr["ticker"], "in": tr["in"], "out": tr["out"], "ret": tr["net"]}
    for o in sleeve_res.get("open_list", []):
        if best is None or o["unrealised"] > best["ret"]:
            best = {"ticker": o["ticker"], "in": o["in"], "out": None, "ret": o["unrealised"]}
    return best

def sleeve_without_trade_rerun(n_max, weighting, trade):
    """Counterfactual sleeve curve with one trade excluded: re-run the
    simulation with that (ticker, entry) barred and its slot blocked
    (parked in SPY) over [entry, exit). Dollar-exact."""
    i0 = int(cal.get_loc(trade["in"]))
    i1 = int(cal.get_loc(trade["out"])) if trade["out"] else T - 1
    sl = run_multi_sleeve(G2, C2, n_max, weighting,
                          blocked=[(trade["ticker"], i0, i1)])
    return sl["values"]

def _eval_sleeve(vid, label, sleeve_res):
    bv, bd = blend_curve(sleeve_res["values"])
    rec, _, _ = evaluate(vid, label, bv, bd,
                         {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                          "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec["avg_names_held"] = sleeve_res["avg_names_held"]
    rec["avg_invested_frac"] = sleeve_res["avg_invested_frac"]
    rec["open_list"] = sleeve_res["open_list"]
    rec["reset_holdings"] = sleeve_res["reset_holdings"]
    return rec, bv, bd

def _friction_drag(vid, label, make_sleeve):
    sleeve_f = make_sleeve(cost=0.0)
    bv_f, bd_f = blend_curve(sleeve_f["values"])
    rec_f, _, _ = evaluate(vid + "f", label + " frictionless", bv_f, bd_f,
                           {"trades": sleeve_f["trades"], "in_days": sleeve_f["in_days"],
                            "park_days": sleeve_f["park_days"], "open": sleeve_f["open"]})
    return rec_f["overall"]["total"]

results = {}
sleeves = {}

# ---------------- D0: baseline H3 control (n_max=1 == single position) ----------------
print("\n=== D0 baseline H3 (multi engine, n_max=1, equal) ===", flush=True)
sleeve_D0 = run_multi_sleeve(G2, C2, 1, "equal")
sleeves["D0"] = sleeve_D0
rec_D0, bv_D0, bd_D0 = _eval_sleeve("D0", "Baseline H3: 80% SPY / 20% H2 sleeve, single position, flat",
                                    sleeve_D0)
rec_D0["friction_drag_pp"] = (_friction_drag("D0", "Baseline H3",
    lambda cost: run_multi_sleeve(G2, C2, 1, "equal", cost=cost)) - rec_D0["overall"]["total"]) * 100
results["D0"] = rec_D0
print(f"D0: overall {rec_D0['overall']['total']*100:.1f}% Sharpe {rec_D0['overall']['sharpe']:.2f} "
      f"maxDD {rec_D0['overall']['maxDD']*100:.1f}% gates {rec_D0['gates_beaten']}/3 "
      f"test {rec_D0['test']['total']*100:.1f}% trades {rec_D0['trades']} "
      f"open {rec_D0['open_position']} PASS={rec_D0['PASS']}", flush=True)
# D0 must reproduce the imported S1 (H3) — validation of the new engine.
_s1 = sz.results["S1"]
assert abs(rec_D0["overall"]["total"] - _s1["overall"]["total"]) < 0.01, \
    f"D0 does not reproduce H3 total: {rec_D0['overall']['total']:.4f} vs S1 {_s1['overall']['total']:.4f}"
assert abs(rec_D0["overall"]["maxDD"] - _s1["overall"]["maxDD"]) < 0.01, "D0 maxDD mismatch"
assert abs(rec_D0["overall"]["sharpe"] - _s1["overall"]["sharpe"]) < 0.05, "D0 Sharpe mismatch"
assert [ (t["ticker"], t["in"]) for t in sleeve_D0["trades"] ] == \
       [ (t["ticker"], t["in"]) for t in sz.sleeves["S1"]["trades"] ], "D0 trade list mismatch"
print("D0 reproduces H3 exactly (engine validated against run_grade S1).", flush=True)
with open(f"{OUT}/trades_multi_D0.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net",
                                      "hold_days", "entry_grade", "entry_weight", "entry_conviction"])
    w.writeheader()
    for tr in sleeve_D0["trades"]:
        w.writerow({k: tr.get(k) for k in ["ticker", "in", "out", "in_px", "out_px", "net",
                                           "hold_days", "entry_grade", "entry_weight", "entry_conviction"]})

# ---------------- D1-D3 ----------------
SPECS = [
    ("D1", "Multi-name sleeve: up to 3 names, equal weight (1/3 of sleeve each)",
     3, "equal"),
    ("D2", "Multi-name sleeve: up to 5 names, equal weight (1/5 of sleeve each)",
     5, "equal"),
    ("D3", "Multi-name sleeve: up to 3 names, conviction-weighted",
     3, "conviction"),
]
for vid, label, n_max, weighting in SPECS:
    print(f"\n=== {vid} {label} ===", flush=True)
    sl = run_multi_sleeve(G2, C2, n_max, weighting)
    sleeves[vid] = sl
    rec, bv, bd = _eval_sleeve(vid, label, sl)
    rec["friction_drag_pp"] = (_friction_drag(vid, label,
        lambda cost, n=n_max, w=weighting: run_multi_sleeve(G2, C2, n, w, cost=cost))
        - rec["overall"]["total"]) * 100
    # SNDK: ever bought? (entry rows only — out is None; close rows are
    # separate dicts for the same trade and must not double-count entries)
    sndk = [e for e in sl["entries"] if e["ticker"] == "SNDK" and e["out"] is None]
    rec["sndk_entries"] = [{"in": e["in"], "in_px": e["in_px"],
                            "entry_weight": e.get("entry_weight"),
                            "entry_conviction": e.get("entry_conviction")} for e in sndk]
    results[vid] = rec
    print(f"{vid}: overall {rec['overall']['total']*100:.1f}% Sharpe {rec['overall']['sharpe']:.2f} "
          f"maxDD {rec['overall']['maxDD']*100:.1f}% gates {rec['gates_beaten']}/3 "
          f"test {rec['test']['total']*100:.1f}% trades {rec['trades']} "
          f"avg_names {rec['avg_names_held']:.2f} avg_inv_frac {rec['avg_invested_frac']:.2f} "
          f"open {rec['open_position']} SNDK entries {len(sndk)} PASS={rec['PASS']}", flush=True)
    with open(f"{OUT}/trades_multi_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net",
                                          "hold_days", "entry_grade", "entry_weight", "entry_conviction"])
        w.writeheader()
        for tr in sl["trades"]:
            w.writerow({k: tr.get(k) for k in ["ticker", "in", "out", "in_px", "out_px", "net",
                                               "hold_days", "entry_grade", "entry_weight", "entry_conviction"]})

# ---------------- single-trade sensitivity (passing variants + D0 control) ----------------
print("\n=== Single-trade sensitivity (largest trade excluded, slot parked in SPY) ===", flush=True)
single_trade = {}
_VARIANT_CFG = {"D0": (1, "equal"), "D1": (3, "equal"), "D2": (5, "equal"), "D3": (3, "conviction")}
for vid, rec in list(results.items()):
    # Sensitivity is run for every variant (not just passing ones): the task
    # asks for each variant's largest trade and its share of total return.
    sl = sleeves[vid]
    tr = largest_trade_multi(sl)
    n_max, weighting = _VARIANT_CFG[vid]
    mod_values = sleeve_without_trade_rerun(n_max, weighting, tr)
    bv_m, bd_m = blend_curve(mod_values)
    rec_m, _, _ = evaluate(vid + "_noTop",
                           f"{vid} without largest trade {tr['ticker']} {tr['in']}..{tr['out'] or 'open'} ({tr['ret']*100:.1f}%)",
                           bv_m, bd_m, {"trades": sl["trades"], "in_days": sl["in_days"],
                                        "park_days": sl["park_days"], "open": sl["open"]})
    share = None
    if rec["overall"]["total"] > 0:
        share = (rec["overall"]["total"] - rec_m["overall"]["total"]) / rec["overall"]["total"]
    single_trade[vid] = {"largest_trade": tr,
                         "without_overall_total": rec_m["overall"]["total"],
                         "without_test_total": rec_m["test"]["total"],
                         "without_PASS": rec_m["PASS"],
                         "largest_trade_share_of_total": share}
    print(f"{vid}: largest trade {tr['ticker']} {tr['in']}..{tr['out'] or 'open'} {tr['ret']*100:+.1f}% "
          f"-> overall {rec_m['overall']['total']*100:.1f}% (was {rec['overall']['total']*100:.1f}%, "
          f"share {share*100 if share is not None else float('nan'):.1f}%) "
          f"test {rec_m['test']['total']*100:.1f}% PASS={rec_m['PASS']}", flush=True)
# D0 sensitivity must reproduce the known H3 figure (+114.6%, FAIL).
assert abs(single_trade["D0"]["without_overall_total"] - 1.146) < 0.015, \
    f"D0 sensitivity does not reproduce H3 +114.6%: {single_trade['D0']['without_overall_total']:.4f}"
assert single_trade["D0"]["without_PASS"] is False
print("D0 sensitivity reproduces H3 without-MU (+114.6%, FAIL). Method validated.", flush=True)

results["__meta__"] = {
    "single_trade": single_trade,
    "benchmarks": {"SPY_overall": sz.BENCH["overall"]["SPY"], "QQQ_overall": sz.BENCH["overall"]["QQQ"],
                   "SPY_test": sz.BENCH["test"]["SPY"], "QQQ_test": sz.BENCH["test"]["QQQ"]},
    "weight_definition": "target weights sum to k/N of the sleeve (k = names held after fills); "
                         "empty slots park in SPY. D1/D2: 1/N each. D3: (k/N)*max(conv,0.05)/sum(max(conv,0.05)).",
    "sensitivity_method": "re-run the simulation with the largest trade excluded: ticker barred from fills and one slot blocked (parked in SPY) over [entry, exit); everything else identical.",
}
json.dump(results, open(f"{OUT}/multi_name_sleeve_results.json", "w"), indent=1, default=str)
print("\nALL:", {k: v["PASS"] for k, v in results.items() if k != "__meta__"}, flush=True)
print("SNDK entries:", {k: v.get("sndk_entries") for k, v in results.items() if k != "__meta__"}, flush=True)
