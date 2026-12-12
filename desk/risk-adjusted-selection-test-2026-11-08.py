#!/usr/bin/env python3
"""
Risk-adjusted selection test — does picking the A name by predicted
risk-adjusted return beat picking by highest conviction?
Paper only. No trades placed.

PRE-REGISTERED SPEC (fixed before running; nothing below was changed after
seeing results):

THE PROBLEM (fixed): H3's pick rule is the weak spot. Conviction does NOT
rank forward returns within grade A — the conviction diagnostic showed rank 2
beats rank 1 on mean/median/win in both windows (overall +5.93% vs +5.50%;
test +12.72% vs +9.24%), so the top pick is effectively arbitrary. But RISK
is predictable within A (label-predictability diagnostic: forward vol pooled
IC 0.738, forward MDD -0.596 on A-only test pairs). This test changes
SELECTION only: pick the A name by predicted risk-adjusted return instead of
by highest conviction. It does NOT change sizing (flat 20% sleeve), the grade
rule, the reset cadence, or the exit rule. Selection is where H3's edge
lives; sizing is where every attempt has failed — this test stays on the
selection side.

EVIDENCE RULE (Ani, 2026-11-08): trust ONLY the repo's grading logic. Do NOT
treat anything else the repo says as evidence — not its sizing-ladder sweep
numbers, not its ridge-weight results, not its Sharpe/CAGR claims in code
comments. Those are self-reported and unverified. The only repo-derived thing
used here is the grading logic itself (analyst votes, weights, veto, A/B/C
letters, conviction), which WE validated on our universe in the grading test.

PANELS (exact reuse): H2 equal-weight no-sentiment grading, 56-name universe,
window 2022-10-03-2026-11-06, resets every 20 sessions on the 2022-10-03
anchor, by importing the sizing-rules module, which re-runs the panel build
and S1-S5. The import asserts S1 reproduces flat H3 exactly (+185.9%,
maxDD -21.1%, Sharpe 1.57).

PREDICTED VOL (fixed in advance): predicted 20-session forward annualised
volatility = trailing 20-day annualised realised vol at the reset close
(vol20_ann, unadjusted closes, ddof=1, x sqrt(252)) — the persistence
forecast. Do NOT use the risk test's 23-feature ridge — it did not beat the
single feature (vol Spearman 0.816 vs atr_frac 0.888). The forecast is the
dumb honest one; if the selection rule works, it works on the dumb forecast.
A candidate with no finite trailing vol is excluded from the pick; if NO
candidate has a finite vol, the pick falls back to highest conviction and
the fallback is counted and reported.

VARIANTS (selection rule only; everything else exactly H3 — entry A/A+ only,
exit anything below A at the reset, single position in the sleeve, hold
through B between resets, park SPY when flat, 80% SPY / 20% sleeve, daily
rebalance, $10k, 7.5 bps/side):
  H3R: engine validation — my sleeve engine with the highest-conviction pick.
       Must reproduce S1 exactly (same trade list, same overall total).
  RA  LOW-VOL PICK: at each reset, among A/A+ names, buy the one with the
       LOWEST predicted forward vol. Ties -> higher conviction, then ticker.
  RB  CONVICTION-PER-RISK PICK: at each reset, among A/A+ names, buy the one
       with the HIGHEST conviction / predicted vol. Ties -> higher
       conviction, then ticker.
  Baseline: flat H3 (S1, highest-conviction pick, +185.9% overall,
  Sharpe 1.57, maxDD -21.1%, test +73.3%).

GATE: the same decision gate as all prior tests (beat both SPY +111.2% and
QQQ +145.6% total return overall AND in >=2 of 3 sub-periods, maxDD no worse
than SPY by >5pp, Sharpe >= SPY, on test AND overall) AND beat flat H3 on
overall return WITHOUT worsening drawdown or Sharpe. A variant that improves
Sharpe/drawdown but not total return does NOT beat flat H3 under the agreed
gate — it is reported as such, the gate is not reframed.

SINGLE-TRADE SENSITIVITY: for any variant passing the gate, replace its
largest trade with parking in SPY — does the pass survive? If no variant
passes the gate, run the same check on the best variant by overall total and
label it diagnostic-only (it is not a gate leg).

ROBUSTNESS (fixed in advance): re-run RA and RB with predicted vol defined
from atr_frac instead — predicted vol = ATR14 / price * sqrt(252). The
sqrt(252) factor is a COMMON constant across names at a reset, so it does
not affect any ranking; the robustness test is about ATR ordering vs
realised-vol ordering, and the report states this explicitly. Report whether
each verdict survives the definition change.

MECHANISM CHECK (reported alongside the portfolio results): within A at each
reset, does the new pick rule rank realised risk-adjusted returns? For each
reset with >=3 A names and a full 20-session forward window, compute each A
name's realised 20-session excess return vs SPY and its realised 20-session
forward vol (annualised, daily close returns over the 20 sessions after the
reset close), hence realised Sharpe = excess / realised forward vol (a scaled
Sharpe — the 20-session excess divided by annualised vol; consistent across
names within a reset, which is what the ranking needs). For each rule (H3
highest-conviction, RA low-vol, RB conv/vol, all on the primary vol
definition), record the picked name's realised Sharpe, its rank among the A
names at that reset (1 = highest realised Sharpe), and its realised excess
return. Report per rule, overall and test-period-only: n resets, mean rank
(lower is better), mean realised Sharpe, share of resets where the pick was
rank 1, mean realised excess. Also report the oracle context: mean realised
Sharpe of the best A name per reset and of the average A name per reset.
This separates "the rule picks better names" from "the portfolio got lucky".

HONEST CAVEAT (stated in advance): on the test window, high-vol names had
HIGHER forward excess returns (vol20_ann return IC +0.087 in the diagnostic),
so a low-vol pick rule may give up raw return even while it improves
risk-adjusted return. Report raw total return AND risk-adjusted metrics
(Sharpe, maxDD, Calmar) for every variant so the trade-off is visible, not
hidden.

WALK-FORWARD: tune 2022-10-03-2024-12-31, test 2025-01-02-2026-11-06 unseen.
A variant passes only if it passes the gate on the test period AND overall.
"""
import sys, json, importlib.util, csv
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, OUT)

_spec = importlib.util.spec_from_file_location(
    "sizing_rules", f"{OUT}/sizing-rules-test-2026-11-08.py")
sz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sz)

T, N = sz.T, sz.N
cal, ADJ, CLOSE = sz.cal, sz.ADJ, sz.CLOSE
SPY_ADJ = sz.SPY_ADJ
G2, C2 = sz.G2, sz.C2
ATR14 = sz.ATR14
RESETS = sorted(sz.RESETS)
RESETS_SET = sz.RESETS
ORD, GRADES, UNIVERSE = sz.ORD, sz.GRADES, sz.UNIVERSE
COST, START_CAP = sz.COST, sz.START_CAP
uix = sz.uix
start_idx = sz.start_idx

tune_end = int(cal.get_loc("2024-12-31"))
test_start = int(cal.get_loc("2025-01-02"))

SQRT252 = float(np.sqrt(252))

# ---------------- predicted vol ----------------
# PRED_VOL[i, j]: trailing 20-day annualised realised vol at session i (the
# persistence forecast). NaN where realised_vol_ann returns None.
PRED_VOL = np.full((T, N), np.nan)
for i in RESETS:
    for j in range(N):
        v = sz.realised_vol_ann(j, i)
        if v is not None and np.isfinite(v) and v > 0:
            PRED_VOL[i, j] = v

# PRED_VOL_ATR[i, j]: ATR-based annualised vol = ATR14/price * sqrt(252).
# The sqrt(252) factor is a COMMON constant across names at a reset, so it
# does not affect any ranking; the robustness test is about ATR ordering vs
# realised-vol ordering.
with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
    PRED_VOL_ATR = np.where(np.isfinite(ATR14) & (ADJ > 0), ATR14 / ADJ * SQRT252, np.nan)

# Coverage diagnostics: A-name (reset, name) pairs with no finite vol.
n_none_vol = 0
for i in RESETS:
    for j in range(N):
        if int(G2[i, j]) >= ORD["A"] and not np.isfinite(PRED_VOL[i, j]):
            n_none_vol += 1
n_none_vol_atr = 0
for i in RESETS:
    for j in range(N):
        if int(G2[i, j]) >= ORD["A"] and not np.isfinite(PRED_VOL_ATR[i, j]):
            n_none_vol_atr += 1
print(f"Predicted-vol coverage: A-name (reset,name) pairs with no finite "
      f"trailing vol20: {n_none_vol} | no finite ATR vol: {n_none_vol_atr}",
      flush=True)

# ---------------- pick functions ----------------
# cands: list of (j, ticker, conviction) for A/A+ names at the reset.
# Each pick returns ((j, ticker, conviction), fallback_used).
def _fallback_pick(cands):
    return sorted(cands, key=lambda c: (-c[2], c[1]))[0], True

def pick_h3(i, cands, volmat):
    return _fallback_pick(cands)[0], False

def pick_lowvol(i, cands, volmat):
    finite = [c for c in cands if np.isfinite(volmat[i, c[0]]) and volmat[i, c[0]] > 0]
    if not finite:
        return _fallback_pick(cands)
    return sorted(finite, key=lambda c: (volmat[i, c[0]], -c[2], c[1]))[0], False

def pick_convvol(i, cands, volmat):
    finite = [c for c in cands if np.isfinite(volmat[i, c[0]]) and volmat[i, c[0]] > 0]
    if not finite:
        return _fallback_pick(cands)
    return sorted(finite, key=lambda c: (-(c[2] / volmat[i, c[0]]), -c[2], c[1]))[0], False

# ---------------- sleeve engine ----------------
def run_grade_pick(grades, conviction, pick_fn, volmat, cost=COST):
    """Verbatim copy of the sizing module's run_grade, with the candidate
    selection replaced by pick_fn(i, cands, volmat). Everything else — reset
    cadence, hold-through-B, exit below A at the reset, park SPY when flat,
    cost convention — is identical, so a highest-conviction pick_fn must
    reproduce S1 exactly."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0
    pick_info = []; n_fallback = 0
    for i, dt in enumerate(cal):
        if holding is not None:
            j = uix[holding]
            prev = float(ADJ[i-1, j]) if i > 0 else float(ADJ[i, j])
            cur = float(ADJ[i, j])
            value = value * (cur / prev)
            if i >= start_idx:
                in_days += 1
        elif park_shares > 0:
            value = park_shares * float(SPY_ADJ[i])
            if i >= start_idx:
                park_days += 1
        if i in RESETS_SET:
            if holding is not None:
                if int(grades[i, uix[holding]]) < ORD["A"]:
                    exit_val = value * (1 - cost)
                    trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                                   "in_px": entry_px, "out_px": float(ADJ[i, uix[holding]]),
                                   "net": exit_val / entry_val - 1, "hold_days": i - entry_idx,
                                   "entry_grade": None})
                    value = exit_val; holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None
            if holding is None:
                cands = [(j, t, float(conviction[i, j])) for j, t in enumerate(UNIVERSE)
                         if int(grades[i, j]) >= ORD["A"]]
                if cands:
                    (pj, pt, pcv), fb = pick_fn(i, cands, volmat)
                    if fb:
                        n_fallback += 1
                    j = uix[pt]
                    px = float(ADJ[i, j])
                    if park_shares > 0:
                        value = park_shares * float(SPY_ADJ[i]) * (1 - cost); park_shares = 0.0
                    invest = value * (1 - cost)
                    holding = pt; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
                    value = invest
                    pv = float(volmat[i, pj]) if np.isfinite(volmat[i, pj]) else None
                    pick_info.append({"ticker": pt, "date": str(dt.date()), "conviction": pcv,
                                      "pred_vol": pv, "fallback": bool(fb)})
                    trades.append({"ticker": pt, "in": str(dt.date()), "out": None,
                                   "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                   "entry_grade": GRADES[3 - int(grades[i, j])]})
                elif park_shares == 0:
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
        values.append(value)
    closed = [tr for tr in trades if tr["out"] is not None]
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days, "open": holding,
            "pick_info": pick_info, "n_fallback": n_fallback}

# ---------------- evaluation helpers ----------------
def eval_variant(vid, label, sleeve_res, rule_desc):
    bv, bd = sz.blend_curve(sleeve_res["values"])
    rec, _, _ = sz.evaluate(vid, label, bv, bd,
                            {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                             "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec["selection_rule"] = rule_desc
    rec["pick_info"] = sleeve_res.get("pick_info")
    rec["n_fallback"] = sleeve_res.get("n_fallback")
    return rec, bv, bd

def friction_drag(vid, label, make_sleeve):
    sleeve_f = make_sleeve(cost=0.0)
    bv_f, bd_f = sz.blend_curve(sleeve_f["values"])
    rec_f, _, _ = sz.evaluate(vid + "f", label + " frictionless", bv_f, bd_f,
                              {"trades": sleeve_f["trades"], "in_days": sleeve_f["in_days"],
                               "park_days": sleeve_f["park_days"], "open": sleeve_f["open"]})
    return rec_f

# ---------------- mechanism check ----------------
def fwd_realised_vol_ann(j, i, n=20):
    """Annualised realised vol of daily close returns over the 20 sessions
    AFTER session i (sessions i+1..i+20, 19 returns). Same convention as
    realised_vol_ann, forward instead of trailing."""
    if i + n >= T:
        return None
    r = pd.Series(CLOSE[i+1:i+n+1, j]).pct_change().dropna()
    if len(r) < n - 1:
        return None
    v = float(r.std(ddof=1) * np.sqrt(252))
    return v if v > 0 and np.isfinite(v) else None

def mechanism_check():
    """For each reset with >=3 A names and a full 20-session forward window,
    the realised 20-session Sharpe of the name each rule would pick, and its
    rank among the A names at that reset (1 = highest realised Sharpe).
    Uses the PRIMARY vol definition (trailing vol20)."""
    rows = []
    rules = {"H3_highest_conviction": pick_h3, "RA_low_vol": pick_lowvol,
             "RB_conv_per_vol": pick_convvol}
    for i in RESETS:
        if i + 20 >= T:
            continue
        cands = [(j, t, float(C2[i, j])) for j, t in enumerate(UNIVERSE)
                 if int(G2[i, j]) >= ORD["A"]]
        if len(cands) < 3:
            continue
        # realised 20-session excess and forward vol per A name
        realised = {}
        for (j, t, cv) in cands:
            r = ADJ[i+20, j] / ADJ[i, j] - 1
            rs = SPY_ADJ[i+20] / SPY_ADJ[i] - 1
            fv = fwd_realised_vol_ann(j, i)
            if not (np.isfinite(r) and np.isfinite(rs)):
                continue
            excess = float(r - rs)
            sharpe = float(excess / fv) if (fv is not None and fv > 0) else None
            realised[t] = {"excess": excess, "fwd_vol": fv, "sharpe": sharpe}
        sharpes = sorted([v["sharpe"] for v in realised.values() if v["sharpe"] is not None],
                         reverse=True)
        if len(sharpes) < 3:
            continue
        oracle_best = sharpes[0]
        oracle_mean = float(np.mean(sharpes))
        for rname, pfn in rules.items():
            (pj, pt, pcv), _ = pfn(i, cands, PRED_VOL)
            rv = realised.get(pt)
            if rv is None or rv["sharpe"] is None:
                continue
            rank = int(sharpes.index(rv["sharpe"]) + 1) if rv["sharpe"] in sharpes else None
            rows.append({"date": str(cal[i].date()), "i": i, "rule": rname,
                         "picked": pt, "n_A": len(cands),
                         "realised_sharpe": rv["sharpe"], "rank": rank,
                         "realised_excess": rv["excess"],
                         "oracle_best_sharpe": oracle_best,
                         "oracle_mean_sharpe": oracle_mean,
                         "test_period": bool(i >= test_start)})
    return rows

def summarise_mechanism(rows):
    out = {}
    for rname in ("H3_highest_conviction", "RA_low_vol", "RB_conv_per_vol"):
        for scope, sel in (("overall", lambda r: True),
                           ("test", lambda r: r["test_period"])):
            sub = [r for r in rows if r["rule"] == rname and sel(r)]
            ranks = [r["rank"] for r in sub if r["rank"] is not None]
            sharpes = [r["realised_sharpe"] for r in sub]
            excess = [r["realised_excess"] for r in sub]
            out[f"{rname}__{scope}"] = {
                "n_resets": len(sub),
                "mean_rank": float(np.mean(ranks)) if ranks else None,
                "median_rank": float(np.median(ranks)) if ranks else None,
                "share_rank1": float(np.mean([1 if r == 1 else 0 for r in ranks])) if ranks else None,
                "mean_realised_sharpe": float(np.mean(sharpes)) if sharpes else None,
                "mean_realised_excess": float(np.mean(excess)) if excess else None,
            }
    # oracle context
    for scope, sel in (("overall", lambda r: r["rule"] == "H3_highest_conviction"),
                       ("test", lambda r: r["rule"] == "H3_highest_conviction" and r["test_period"])):
        sub = [r for r in rows if sel(r)]
        out[f"oracle__{scope}"] = {
            "n_resets": len(sub),
            "mean_best_sharpe": float(np.mean([r["oracle_best_sharpe"] for r in sub])) if sub else None,
            "mean_mean_sharpe": float(np.mean([r["oracle_mean_sharpe"] for r in sub])) if sub else None,
        }
    return out

# ---------------- run ----------------
results = {}
sleeves = {}

print("\n=== H3R engine validation: my engine + highest-conviction pick ===", flush=True)
sleeve_H3R = sz.attach_entry_grades(run_grade_pick(G2, C2, pick_h3, PRED_VOL))
sleeves["H3R"] = sleeve_H3R
S1 = sz.results["S1"]
s1_vals = sz.sleeves["S1"]["values"]
max_diff = float(np.max(np.abs(np.array(sleeve_H3R["values"]) - np.array(s1_vals))))
s1_trades = [(t["ticker"], t["in"], t["out"]) for t in sz.sleeves["S1"]["trades"]]
h3r_trades = [(t["ticker"], t["in"], t["out"]) for t in sleeve_H3R["trades"]]
print(f"H3R vs S1: max |value diff| = {max_diff:.2e}; trade lists identical: "
      f"{s1_trades == h3r_trades}", flush=True)
assert max_diff < 1e-6, "engine does not reproduce run_grade"
assert s1_trades == h3r_trades, "engine trade list differs from S1"
print("Engine reproduces S1 exactly. Proceeding.", flush=True)
rec_H3R, _, _ = eval_variant("H3R", "Engine validation: highest-conviction pick (must equal S1)",
                             sleeve_H3R, "highest conviction (H3)")
results["H3R"] = rec_H3R
print(f"H3R: overall {rec_H3R['overall']['total']*100:.1f}% Sharpe {rec_H3R['overall']['sharpe']:.2f} "
      f"maxDD {rec_H3R['overall']['maxDD']*100:.1f}% test {rec_H3R['test']['total']*100:.1f}% "
      f"PASS={rec_H3R['PASS']} (S1: {S1['overall']['total']*100:.1f}% / {S1['PASS']})", flush=True)

VARIANTS = [
    ("RA", "Low-vol pick: buy the A/A+ name with the lowest predicted forward vol (trailing vol20)",
     pick_lowvol, PRED_VOL, "lowest predicted forward vol (trailing vol20)"),
    ("RB", "Conviction-per-risk pick: buy the A/A+ name with the highest conviction / predicted vol",
     pick_convvol, PRED_VOL, "highest conviction / predicted vol"),
]
for vid, label, pfn, volmat, rule_desc in VARIANTS:
    print(f"\n=== {vid} {label} ===", flush=True)
    sl = sz.attach_entry_grades(run_grade_pick(G2, C2, pfn, volmat))
    sleeves[vid] = sl
    rec, bv, bd = eval_variant(vid, label, sl, rule_desc)
    rec_f = friction_drag(vid, label, lambda cost, p=pfn, v=volmat: sz.attach_entry_grades(
        run_grade_pick(G2, C2, p, v, cost=cost)))
    rec["friction_drag_pp"] = (rec_f["overall"]["total"] - rec["overall"]["total"]) * 100
    results[vid] = rec
    print(f"{vid}: overall {rec['overall']['total']*100:.1f}% Sharpe {rec['overall']['sharpe']:.2f} "
          f"maxDD {rec['overall']['maxDD']*100:.1f}% Calmar {rec['overall']['calmar']:.2f} "
          f"gates {rec['gates_beaten']}/3 test {rec['test']['total']*100:.1f}% "
          f"trades {rec['trades']} win {rec['win_rate'] if rec['win_rate'] is None else round(rec['win_rate'], 2)} "
          f"fallbacks {rec['n_fallback']} PASS={rec['PASS']}", flush=True)

# ---------------- gate vs flat H3 ----------------
def beats_h3(rec):
    return (rec["overall"]["total"] > S1["overall"]["total"]
            and rec["overall"]["maxDD"] >= S1["overall"]["maxDD"]
            and rec["overall"]["sharpe"] >= S1["overall"]["sharpe"])
for vid in ("RA", "RB"):
    rec = results[vid]
    rec["beats_flat_H3"] = bool(beats_h3(rec))
    rec["vs_H3_overall_pp"] = (rec["overall"]["total"] - S1["overall"]["total"]) * 100
    rec["vs_H3_test_pp"] = (rec["test"]["total"] - S1["test"]["total"]) * 100
    rec["IMPROVEMENT"] = bool(rec["PASS"] and rec["beats_flat_H3"])
    print(f"{vid}: PASS(old gate)={rec['PASS']} beats_flat_H3={rec['beats_flat_H3']} "
          f"vs H3 overall {rec['vs_H3_overall_pp']:+.1f}pp test {rec['vs_H3_test_pp']:+.1f}pp "
          f"IMPROVEMENT={rec['IMPROVEMENT']}", flush=True)

# ---------------- single-trade sensitivity ----------------
single_trade = {}
check_ids = [vid for vid in ("RA", "RB") if results[vid]["PASS"]]
diagnostic_only = False
if not check_ids:
    best = max(("RA", "RB"), key=lambda v: results[v]["overall"]["total"])
    check_ids = [best]
    diagnostic_only = True
    print(f"\nNo variant passed the gate; single-trade check runs on the best variant "
          f"({best}) as a DIAGNOSTIC ONLY.", flush=True)
print("\n=== Single-trade sensitivity (largest trade replaced by SPY parking) ===", flush=True)
for vid in check_ids:
    sl = sleeves[vid]
    tr = sz.largest_trade(sl)
    mod_values = sz.sleeve_without_trade(sl["values"], tr)
    bv_m, bd_m = sz.blend_curve(mod_values)
    rec_m, _, _ = sz.evaluate(vid + "_noTop", f"{vid} without largest trade",
                              bv_m, bd_m, {"trades": sl["trades"], "in_days": sl["in_days"],
                                           "park_days": sl["park_days"], "open": sl["open"]})
    single_trade[vid] = {"largest_trade": tr,
                         "without_overall_total": rec_m["overall"]["total"],
                         "without_test_total": rec_m["test"]["total"],
                         "without_PASS": rec_m["PASS"],
                         "diagnostic_only": diagnostic_only}
    print(f"{vid}: largest trade {tr['ticker']} {tr['in']}..{tr['out'] or 'open'} {tr['ret']*100:+.1f}% "
          f"-> overall {rec_m['overall']['total']*100:.1f}% (was {results[vid]['overall']['total']*100:.1f}%) "
          f"test {rec_m['test']['total']*100:.1f}% PASS={rec_m['PASS']}", flush=True)

# ---------------- robustness: ATR-based predicted vol ----------------
robustness = {}
for vid, label, pfn, rule_desc in [
        ("RAa", "Low-vol pick, ATR-based predicted vol", pick_lowvol, "lowest ATR-based predicted vol"),
        ("RBa", "Conviction-per-risk pick, ATR-based predicted vol", pick_convvol, "highest conviction / ATR-based predicted vol")]:
    print(f"\n=== {vid} {label} (robustness) ===", flush=True)
    sl = sz.attach_entry_grades(run_grade_pick(G2, C2, pfn, PRED_VOL_ATR))
    sleeves[vid] = sl
    rec, bv, bd = eval_variant(vid, label, sl, rule_desc)
    rec["beats_flat_H3"] = bool(beats_h3(rec))
    rec["vs_H3_overall_pp"] = (rec["overall"]["total"] - S1["overall"]["total"]) * 100
    rec["vs_H3_test_pp"] = (rec["test"]["total"] - S1["test"]["total"]) * 100
    rec["IMPROVEMENT"] = bool(rec["PASS"] and rec["beats_flat_H3"])
    robustness[vid] = rec
    print(f"{vid}: overall {rec['overall']['total']*100:.1f}% Sharpe {rec['overall']['sharpe']:.2f} "
          f"maxDD {rec['overall']['maxDD']*100:.1f}% gates {rec['gates_beaten']}/3 "
          f"test {rec['test']['total']*100:.1f}% PASS={rec['PASS']} "
          f"beats_flat_H3={rec['beats_flat_H3']}", flush=True)

# ---------------- mechanism check ----------------
print("\n=== Mechanism check: does the pick rule rank realised risk-adjusted returns within A? ===", flush=True)
mech_rows = mechanism_check()
mech_summary = summarise_mechanism(mech_rows)
for k, v in mech_summary.items():
    print(f"{k}: {v}", flush=True)

# ---------------- save ----------------
for vid, sl in sleeves.items():
    with open(f"{OUT}/trades_rasel_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net",
                                          "hold_days", "entry_grade"])
        w.writeheader()
        for tr in sl["trades"]:
            w.writerow({k: tr.get(k) for k in ["ticker", "in", "out", "in_px", "out_px", "net",
                                               "hold_days", "entry_grade"]})
    with open(f"{OUT}/picks_rasel_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "date", "conviction", "pred_vol", "fallback"])
        w.writeheader()
        for p in sl.get("pick_info", []):
            w.writerow(p)

with open(f"{OUT}/rasel_mechanism_rows.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["date", "i", "rule", "picked", "n_A", "realised_sharpe",
                                      "rank", "realised_excess", "oracle_best_sharpe",
                                      "oracle_mean_sharpe", "test_period"])
    w.writeheader()
    for r in mech_rows:
        w.writerow(r)

results["__meta__"] = {
    "predicted_vol_primary": "trailing 20-day annualised realised vol at reset close (vol20_ann, unadjusted closes, ddof=1, x sqrt(252)); persistence forecast",
    "predicted_vol_robustness": "ATR14/price * sqrt(252); sqrt(252) is a common constant across names at a reset and does not affect rankings",
    "coverage": {"a_pairs_no_finite_trailing_vol": n_none_vol,
                 "a_pairs_no_finite_atr_vol": n_none_vol_atr},
    "engine_validation": {"H3R_max_abs_value_diff_vs_S1": max_diff,
                          "H3R_trade_list_identical_to_S1": s1_trades == h3r_trades},
    "single_trade": single_trade,
    "single_trade_diagnostic_only": diagnostic_only,
    "robustness": {k: {"overall_total": v["overall"]["total"], "sharpe": v["overall"]["sharpe"],
                       "maxDD": v["overall"]["maxDD"], "test_total": v["test"]["total"],
                       "PASS": v["PASS"], "beats_flat_H3": v["beats_flat_H3"]} for k, v in robustness.items()},
    "mechanism": mech_summary,
    "flat_H3_benchmark": {"overall_total": S1["overall"]["total"],
                          "overall_sharpe": S1["overall"]["sharpe"],
                          "overall_maxDD": S1["overall"]["maxDD"],
                          "test_total": S1["test"]["total"]},
    "benchmarks": {"SPY_overall": sz.BENCH["overall"]["SPY"], "QQQ_overall": sz.BENCH["overall"]["QQQ"],
                   "SPY_test": sz.BENCH["test"]["SPY"], "QQQ_test": sz.BENCH["test"]["QQQ"]},
}
json.dump(results, open(f"{OUT}/risk_adjusted_selection_results.json", "w"), indent=1, default=str)
print("\nALL:", {k: {"PASS": v["PASS"], "IMPROVEMENT": v.get("IMPROVEMENT")} for k, v in results.items() if k != "__meta__"}, flush=True)
print("Mechanism summary:", json.dumps(mech_summary, default=str), flush=True)
