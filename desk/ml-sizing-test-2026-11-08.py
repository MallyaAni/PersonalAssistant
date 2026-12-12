#!/usr/bin/env python3
"""
ML sizing test — one small pre-registered ML variant, sizing ONLY.
Paper only. No trades placed.

PRE-REGISTERED SPEC (fixed before running; nothing below was changed after
seeing results):
- Benchmark to beat: flat H3 (80% SPY / 20% H2 grade sleeve, flat sizing):
  +185.9% overall, Sharpe 1.57, maxDD -21.1%, test +73.3%. The sizing-rules
  test found NO sizing rule beats it (vol +100.7%, ATR +148.2%,
  conviction +183.3% but fails single-trade sensitivity, half-Kelly +131.7%).
- Selection FIXED for this variant: H2 grade system — entry at A/A+ only,
  exit anything below A at resets, single position in the sleeve, tie-break
  highest conviction. Reset every 20 sessions, park SPY when flat. $10k,
  7.5 bps/side, window 2022-10-03-2026-11-06, 54 tradeable names,
  no-sentiment replication (A+ never fires). Reuses the sizing-rules
  script's panels and engines verbatim by importing it as a module.
- TARGET (ONE, chosen in advance — classification, not regression): y = 1 if
  the candidate A name's 20-session forward total return (Adj Close) minus
  SPY's 20-session forward total return is > 0, else 0. Regression was NOT
  tested and the better of the two was NOT kept: with ~130 tune samples and
  a 20-session return distribution dominated by a few huge winners, a
  regression target would be fitted to outliers (MU +269%); the sign of the
  excess return is the robust signal for a sizing decision, which is about
  sizing up vs sizing down, not about forecasting the magnitude.
- SAMPLES: every (reset, name) with H2 grade A at the reset. Training
  samples are resets whose 20-session forward window ends on or before the
  training cutoff (strict: no label may use prices from the test period).
- FEATURES (9, all point-in-time at the reset close, no look-ahead):
  1. conviction — C2 summed conviction (the tie-break value)
  2. value_score — value analyst percentile rank; NaN -> 0.5
  3. tech_stance — technical analyst stance (-1/0/1)
  4. rot_stance — rotation analyst stance (-1/0/1)
  5. vol20_ann — 20-day annualised realised vol of the name
  6. dist_200d — (Adj Close - SMA200) / SMA200; NaN -> 0
  7. spy_above_200 — 1 if SPY Adj Close above its SMA200 else 0
  8. qqq_above_200 — 1 if QQQ Adj Close above its SMA200 else 0
  9. atr_frac — ATR14 / Adj Close
  NaN fallbacks are fixed constants stated here, not fitted.
- MODEL (ONE, chosen in advance): sklearn LogisticRegression(C=1.0,
  solver='lbfgs', max_iter=1000), features standardised with StandardScaler
  fitted on the training split only. No hyperparameter tuning, no tuning on
  the test period. Justification: ~130 tune samples and 9 features is a
  small-data problem; a linear model is the right complexity — it outputs a
  calibrated probability for the sizing map, its coefficients are
  interpretable as feature importance, and it cannot memorise the training
  set the way a tree ensemble with many leaves could. The repo's ridge
  lesson is the caution here: fitted weights looked better in-sample and
  failed walk-forward. A small regularised linear model is the version of
  ML least likely to repeat that mistake. NO deep learning, NO DGX needed.
- SIZING MAP (fixed in advance): f = clamp(0.25 + 1.5*(p - 0.5), 0.25, 1.0)
  where p is the model's predicted probability — i.e. p=0.5 -> 0.25,
  p=1.0 -> 1.0, linear in between. f is set at ENTRY only; share count is
  held until the exit (mirror S3/S4). Remainder of the sleeve parked in SPY.
- WALK-FORWARD (primary): train on tune 2022-10-03-2024-12-31 ONLY, apply
  to test 2025-01-02-2026-11-06 unseen. M1.
- ALTERNATE SPLIT (secondary): train on tune + resets through 2025-06-30
  (labels ending <= 2025-06-30), apply to entries on/after 2025-07-01.
  M2 uses the tune model for entries before 2025-07-01 and the extended
  model after. Report the 2025-07-01-2026-11-06 sub-period vs SPY/QQQ and
  the model's AUC on that period. M2.
- GATE (same as before, PLUS the H3 bar): beat BOTH SPY (+111.2% overall /
  +28.2% test) and QQQ (+145.6% / +29.7%) total return overall AND in at
  least 2 of 3 sub-periods, maxDD no worse than SPY by >5pp, Sharpe >= SPY
  — AND beat flat H3 (+185.9% overall, Sharpe 1.57, maxDD -21.1%,
  test +73.3%) on overall return WITHOUT worsening drawdown or Sharpe.
  A variant that passes the old gate but not flat H3 is NOT an improvement.
  Single-trade sensitivity: largest trade replaced by parking in SPY from
  entry — does the pass survive?
- VERDICT: if M1 fails, keep flat H3; ML sizing does not earn adoption.
  Do NOT test multiple models and keep the best; do NOT tune
  hyperparameters on the test period; do NOT add features after seeing
  results. One model, one transform, one verdict.

EVIDENCE RULE (Ani, 2026-11-08): trust ONLY the repo's grading logic.
Nothing else the repo says is used as evidence.
"""
import sys, json, importlib.util, csv
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, OUT)

# Import the sizing-rules module: re-runs its panel build + S1-S5 (verifies S1
# reproduces H3) and exposes every panel/engine as globals. Selection, costs
# and evaluation are therefore byte-identical to the sizing test.
_spec = importlib.util.spec_from_file_location(
    "sizing_rules", f"{OUT}/sizing-rules-test-2026-11-08.py")
sz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sz)

from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score

T, N = sz.T, sz.N
cal, ADJ, CLOSE = sz.cal, sz.ADJ, sz.CLOSE
SPY_ADJ = sz.SPY_ADJ
G2, C2 = sz.G2, sz.C2
F_ST, T_ST, V_ST, R_ST = sz.F_ST, sz.T_ST, sz.V_ST, sz.R_ST
VALUE_SCORE = sz.VALUE_SCORE
ATR14 = sz.ATR14
RESETS = sorted(sz.RESETS)
ORD, GRADES = sz.ORD, sz.GRADES
COST, START_CAP = sz.COST, sz.START_CAP
uix, UNIVERSE = sz.uix, sz.UNIVERSE
start_idx = sz.start_idx

tune_end = int(cal.get_loc("2024-12-31"))
test_start = int(cal.get_loc("2025-01-02"))
alt_cut = int(cal.get_loc("2025-06-30"))
alt_start = int(cal.get_loc("2025-07-01"))

# ---------------- features ----------------
def sma200(mat):
    return pd.DataFrame(mat).rolling(200, min_periods=200).mean().values

SMA200 = sma200(ADJ)
SPY_SMA200 = pd.Series(SPY_ADJ).rolling(200, min_periods=200).mean().values
QQQ_ADJ = sz.adj["QQQ"].reindex(cal).values.astype(float)
QQQ_SMA200 = pd.Series(QQQ_ADJ).rolling(200, min_periods=200).mean().values

def features_at(i, j):
    """9 pre-registered features for (session i, name j), PIT at reset close."""
    conv = float(C2[i, j])
    vs = float(VALUE_SCORE[i, j]) if np.isfinite(VALUE_SCORE[i, j]) else 0.5
    ts = float(T_ST[i, j])
    rs = float(R_ST[i, j])
    vol = sz.realised_vol_ann(j, i)
    if vol is None:
        vol = 0.40
    d200 = float((ADJ[i, j] - SMA200[i, j]) / SMA200[i, j]) if np.isfinite(SMA200[i, j]) and SMA200[i, j] != 0 else 0.0
    spy_ab = 1.0 if (np.isfinite(SPY_SMA200[i]) and SPY_ADJ[i] > SPY_SMA200[i]) else 0.0
    qqq_ab = 1.0 if (np.isfinite(QQQ_SMA200[i]) and QQQ_ADJ[i] > QQQ_SMA200[i]) else 0.0
    atr = float(ATR14[i, j] / ADJ[i, j]) if np.isfinite(ATR14[i, j]) and ADJ[i, j] > 0 else 0.05
    return np.array([conv, vs, ts, rs, vol, d200, spy_ab, qqq_ab, atr], dtype=float)

FEAT_NAMES = ["conviction", "value_score", "tech_stance", "rot_stance",
              "vol20_ann", "dist_200d", "spy_above_200", "qqq_above_200", "atr_frac"]

def build_samples(cutoff_idx):
    """A-name (reset, name) samples whose 20-session forward window ends on
    or before cutoff_idx. Returns X, y, meta rows."""
    X, y, meta = [], [], []
    for i in RESETS:
        if i + 20 > cutoff_idx:
            continue
        for j in range(N):
            if int(G2[i, j]) < ORD["A"]:
                continue
            r = ADJ[i + 20, j] / ADJ[i, j] - 1
            rs = SPY_ADJ[i + 20] / SPY_ADJ[i] - 1
            if not (np.isfinite(r) and np.isfinite(rs)):
                continue
            X.append(features_at(i, j))
            y.append(1 if (r - rs) > 0 else 0)
            meta.append({"date": str(cal[i].date()), "ticker": UNIVERSE[j],
                         "i": i, "excess_20d": float(r - rs)})
    return np.array(X), np.array(y), meta

def fit_model(X, y):
    sc = StandardScaler().fit(X)
    m = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)
    m.fit(sc.transform(X), y)
    return sc, m

def model_prob(sc, m, i, j):
    x = features_at(i, j).reshape(1, -1)
    return float(m.predict_proba(sc.transform(x))[0, 1])

def frac_from_p(p):
    return float(max(0.25, min(1.0, 0.25 + 1.5 * (p - 0.5))))

# ---------------- training sets ----------------
X_tune, y_tune, meta_tune = build_samples(tune_end)
X_test, y_test, meta_test = build_samples(T - 1)
# test samples = resets in the test window (forward window inside the window)
X_test = np.array([x for x, m in zip(X_test, meta_test) if m["i"] >= test_start])
y_test = np.array([y for y, m in zip(y_test, meta_test) if m["i"] >= test_start])
meta_test = [m for m in meta_test if m["i"] >= test_start]
X_alt_train, y_alt_train, meta_alt_train = build_samples(alt_cut)
X_alt_test, y_alt_test, meta_alt_test = build_samples(T - 1)
X_alt_test = np.array([x for x, m in zip(X_alt_test, meta_alt_test) if m["i"] >= alt_start])
y_alt_test = np.array([y for y, m in zip(y_alt_test, meta_alt_test) if m["i"] >= alt_start])
meta_alt_test = [m for m in meta_alt_test if m["i"] >= alt_start]

print(f"\nML samples: tune n={len(y_tune)} pos_rate={y_tune.mean():.3f} | "
      f"test n={len(y_test)} pos_rate={y_test.mean():.3f} | "
      f"alt-train n={len(y_alt_train)} pos_rate={y_alt_train.mean():.3f} | "
      f"alt-test n={len(y_alt_test)} pos_rate={y_alt_test.mean():.3f}", flush=True)

sc1, m1 = fit_model(X_tune, y_tune)
sc2, m2 = fit_model(X_alt_train, y_alt_train)

def auc(sc, m, X, y):
    if len(np.unique(y)) < 2:
        return None
    return float(roc_auc_score(y, m.predict_proba(sc.transform(X))[:, 1]))

diag = {
    "tune": {"n": int(len(y_tune)), "pos_rate": float(y_tune.mean()),
             "auc_in_sample": auc(sc1, m1, X_tune, y_tune)},
    "test": {"n": int(len(y_test)), "pos_rate": float(y_test.mean()),
             "auc_out_of_sample": auc(sc1, m1, X_test, y_test)},
    "alt_train": {"n": int(len(y_alt_train)), "pos_rate": float(y_alt_train.mean()),
                  "auc_in_sample": auc(sc2, m2, X_alt_train, y_alt_train)},
    "alt_test": {"n": int(len(y_alt_test)), "pos_rate": float(y_alt_test.mean()),
                 "auc_out_of_sample": auc(sc2, m2, X_alt_test, y_alt_test)},
    "coef_tune_model": {name: float(c) for name, c in
                        zip(FEAT_NAMES, m1.coef_[0])},
    "coef_alt_model": {name: float(c) for name, c in
                       zip(FEAT_NAMES, m2.coef_[0])},
}
print("model AUCs:", json.dumps({k: v for k, v in diag.items()
                                 if k in ("tune", "test", "alt_train", "alt_test")}, default=str), flush=True)
print("tune-model standardised coefficients:",
      {k: round(v, 3) for k, v in diag["coef_tune_model"].items()}, flush=True)

# ---------------- ML sleeve engine ----------------
# Mirror of sz.run_sleeve (same share accounting, same leg-cost convention,
# same selection: H2 grades, resets every 20 sessions, entry highest-
# conviction A/A+, exit below A at the reset, park SPY when flat) with ONE
# change: f at entry comes from the predictor (model probability -> sizing
# map). f is set at entry only; share count held until exit (mirror S3/S4).
def run_sleeve_ml(predictor, cost=COST):
    S = START_CAP
    holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; entry_f = None; entry_p = None
    h = 0.0; park_shares = 0.0; cash = START_CAP
    values = []; trades = []; in_days = 0; park_days = 0
    f_sum = 0.0; f_days = 0; f_entries = []
    for i, dt in enumerate(cal):
        if holding is not None:
            j = uix[holding]
            S = h * float(ADJ[i, j]) + park_shares * float(SPY_ADJ[i]) + cash
            f_t = (h * float(ADJ[i, j]) / S) if S > 0 else 0.0
            if i >= start_idx:
                in_days += 1; f_sum += f_t; f_days += 1
        else:
            S = park_shares * float(SPY_ADJ[i]) + cash
            if i >= start_idx and park_shares > 0:
                park_days += 1
        if i in RESETS:
            if holding is not None:
                if int(G2[i, uix[holding]]) < ORD["A"]:
                    px = float(ADJ[i, uix[holding]])
                    proceeds = h * px * (1 - cost)
                    trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                                   "in_px": entry_px, "out_px": px,
                                   "net": (px / entry_px) * (1 - cost) ** 2 - 1,
                                   "hold_days": i - entry_idx, "entry_grade": None,
                                   "entry_f": entry_f, "entry_p": entry_p})
                    cash += proceeds
                    holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None; entry_f = None; entry_p = None
                    h = 0.0
            if holding is None:
                cands = [(float(C2[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(G2[i, j]) >= ORD["A"]]
                if cands:
                    cands.sort(reverse=True)
                    cv, t = cands[0]; j = uix[t]
                    px = float(ADJ[i, j])
                    S_tot = park_shares * float(SPY_ADJ[i]) + cash
                    p = predictor(i, j)
                    f_entry = frac_from_p(p)
                    I = f_entry * S_tot
                    if I <= 0:
                        pass
                    else:
                        from_cash = min(I, cash)
                        from_park = I - from_cash
                        park_shares -= from_park / float(SPY_ADJ[i])
                        buy_cash = from_cash + from_park * (1 - cost)
                        h = buy_cash * (1 - cost) / px
                        cash -= from_cash
                        entry_px = px; entry_val = h * px; entry_date = dt; entry_idx = i
                        entry_f = f_entry; entry_p = p
                        holding = t
                        f_entries.append({"ticker": t, "date": str(dt.date()), "f": f_entry,
                                          "p": p, "conviction": cv,
                                          "atr14": float(ATR14[i, j]) if np.isfinite(ATR14[i, j]) else None})
                        trades.append({"ticker": t, "in": str(dt.date()), "out": None,
                                       "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                       "entry_grade": GRADES[3 - int(G2[i, j])],
                                       "entry_f": f_entry, "entry_p": p})
                if cash > 0:
                    park_shares += cash * (1 - cost) / float(SPY_ADJ[i])
                    cash = 0.0
        if holding is not None:
            S = h * float(ADJ[i, uix[holding]]) + park_shares * float(SPY_ADJ[i]) + cash
        else:
            S = park_shares * float(SPY_ADJ[i]) + cash
        values.append(S)
    closed = [tr for tr in trades if tr["out"] is not None]
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days, "open": holding,
            "avg_f": (f_sum / f_days) if f_days else None, "f_entries": f_entries}

def eval_sleeve(vid, label, sleeve_res, sizing_desc):
    bv, bd = sz.blend_curve(sleeve_res["values"])
    rec, _, _ = sz.evaluate(vid, label, bv, bd,
                            {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                             "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec["sizing"] = sizing_desc
    rec["avg_invested_fraction"] = sleeve_res.get("avg_f")
    rec["f_entries"] = sleeve_res.get("f_entries")
    return rec, bv, bd

def friction_drag(vid, label, make_sleeve):
    sleeve_f = make_sleeve(cost=0.0)
    bv_f, bd_f = sz.blend_curve(sleeve_f["values"])
    rec_f, _, _ = sz.evaluate(vid + "f", label + " frictionless", bv_f, bd_f,
                              {"trades": sleeve_f["trades"], "in_days": sleeve_f["in_days"],
                               "park_days": sleeve_f["park_days"], "open": sleeve_f["open"]})
    return rec_f

results = {}

# M1: primary — tune-trained model for every entry.
print("\n=== M1 ML sizing, tune-trained model ===", flush=True)
sleeve_M1 = sz.attach_entry_grades(run_sleeve_ml(lambda i, j: model_prob(sc1, m1, i, j)))
rec_M1, bv_M1, bd_M1 = eval_sleeve(
    "M1", "ML sizing: logistic regression on 9 PIT features, tune-trained, f=clamp(0.25+1.5*(p-0.5),0.25,1.0)",
    sleeve_M1, "ml-logit-tune")
rec_M1_f = friction_drag("M1", "ML sizing", lambda cost: sz.attach_entry_grades(
    run_sleeve_ml(lambda i, j: model_prob(sc1, m1, i, j), cost=cost)))
rec_M1["friction_drag_pp"] = (rec_M1_f["overall"]["total"] - rec_M1["overall"]["total"]) * 100
results["M1"] = rec_M1
print(f"M1: overall {rec_M1['overall']['total']*100:.1f}% Sharpe {rec_M1['overall']['sharpe']:.2f} "
      f"maxDD {rec_M1['overall']['maxDD']*100:.1f}% gates {rec_M1['gates_beaten']}/3 "
      f"test {rec_M1['test']['total']*100:.1f}% avg_f "
      f"{rec_M1['avg_invested_fraction'] if rec_M1['avg_invested_fraction'] is None else round(rec_M1['avg_invested_fraction'], 3)} "
      f"trades {rec_M1['trades']} PASS={rec_M1['PASS']}", flush=True)

# M2: alternate split — tune model before 2025-07-01, extended model after.
print("\n=== M2 ML sizing, alternate split (extended model from 2025-07-01) ===", flush=True)
def predictor_M2(i, j):
    if i < alt_start:
        return model_prob(sc1, m1, i, j)
    return model_prob(sc2, m2, i, j)
sleeve_M2 = sz.attach_entry_grades(run_sleeve_ml(predictor_M2))
rec_M2, bv_M2, bd_M2 = eval_sleeve(
    "M2", "ML sizing, alternate split: tune model to 2025-06-30, extended model after",
    sleeve_M2, "ml-logit-alt-split")
rec_M2_f = friction_drag("M2", "ML sizing alt", lambda cost: sz.attach_entry_grades(
    run_sleeve_ml(predictor_M2, cost=cost)))
rec_M2["friction_drag_pp"] = (rec_M2_f["overall"]["total"] - rec_M2["overall"]["total"]) * 100
results["M2"] = rec_M2
print(f"M2: overall {rec_M2['overall']['total']*100:.1f}% Sharpe {rec_M2['overall']['sharpe']:.2f} "
      f"maxDD {rec_M2['overall']['maxDD']*100:.1f}% gates {rec_M2['gates_beaten']}/3 "
      f"test {rec_M2['test']['total']*100:.1f}% avg_f "
      f"{rec_M2['avg_invested_fraction'] if rec_M2['avg_invested_fraction'] is None else round(rec_M2['avg_invested_fraction'], 3)} "
      f"trades {rec_M2['trades']} PASS={rec_M2['PASS']}", flush=True)

# Alternate-split sub-period for M2: 2025-07-01-2026-11-06 vs SPY/QQQ.
m2_sub = sz.sub_stats(bv_M2, bd_M2, "2025-07-01", "2026-11-06")
spy_sub = sz.sub_stats(sz.spy_v, sz.spy_d, "2025-07-01", "2026-11-06")
qqq_sub = sz.sub_stats(sz.qqq_v, sz.qqq_d, "2025-07-01", "2026-11-06")
alt_sub = {"M2": m2_sub, "SPY": spy_sub, "QQQ": qqq_sub,
           "M2_beats_both": bool(m2_sub["total"] > spy_sub["total"] and m2_sub["total"] > qqq_sub["total"])}
print(f"M2 alt sub-period 2025-07-01-2026-11-06: M2 {m2_sub['total']*100:.1f}% "
      f"Sharpe {m2_sub['sharpe']:.2f} maxDD {m2_sub['maxDD']*100:.1f}% | "
      f"SPY {spy_sub['total']*100:.1f}% | QQQ {qqq_sub['total']*100:.1f}% "
      f"beats_both={alt_sub['M2_beats_both']}", flush=True)

# ---------------- comparison vs flat H3 ----------------
S1 = sz.results["S1"]
def beats_h3(rec):
    return (rec["overall"]["total"] > S1["overall"]["total"]
            and rec["overall"]["maxDD"] >= S1["overall"]["maxDD"]
            and rec["overall"]["sharpe"] >= S1["overall"]["sharpe"])
for vid in ("M1", "M2"):
    rec = results[vid]
    rec["beats_flat_H3"] = bool(beats_h3(rec))
    rec["vs_H3_overall_pp"] = (rec["overall"]["total"] - S1["overall"]["total"]) * 100
    rec["vs_H3_test_pp"] = (rec["test"]["total"] - S1["test"]["total"]) * 100
    rec["IMPROVEMENT"] = bool(rec["PASS"] and rec["beats_flat_H3"])
    print(f"{vid}: PASS(old gate)={rec['PASS']} beats_flat_H3={rec['beats_flat_H3']} "
          f"vs H3 overall {rec['vs_H3_overall_pp']:+.1f}pp test {rec['vs_H3_test_pp']:+.1f}pp "
          f"IMPROVEMENT={rec['IMPROVEMENT']}", flush=True)

# ---------------- single-trade sensitivity (if M1 passes the old gate) ----------------
single_trade = {}
for vid, sleeve in (("M1", sleeve_M1), ("M2", sleeve_M2)):
    rec = results[vid]
    if not rec["PASS"]:
        continue
    tr = sz.largest_trade(sleeve)
    mod_values = sz.sleeve_without_trade(sleeve["values"], tr)
    bv_m, bd_m = sz.blend_curve(mod_values)
    rec_m, _, _ = sz.evaluate(vid + "_noTop", f"{vid} without largest trade",
                              bv_m, bd_m, {"trades": sleeve["trades"], "in_days": sleeve["in_days"],
                                           "park_days": sleeve["park_days"], "open": sleeve["open"]})
    single_trade[vid] = {"largest_trade": tr,
                         "without_overall_total": rec_m["overall"]["total"],
                         "without_test_total": rec_m["test"]["total"],
                         "without_PASS": rec_m["PASS"]}
    print(f"{vid}: largest trade {tr['ticker']} {tr['in']}..{tr['out'] or 'open'} {tr['ret']*100:+.1f}% "
          f"-> overall {rec_m['overall']['total']*100:.1f}% (was {rec['overall']['total']*100:.1f}%) "
          f"test {rec_m['test']['total']*100:.1f}% PASS={rec_m['PASS']}", flush=True)

# ---------------- save ----------------
for vid, sleeve in (("M1", sleeve_M1), ("M2", sleeve_M2)):
    with open(f"{OUT}/trades_ml_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net",
                                          "hold_days", "entry_grade", "entry_f", "entry_p"])
        w.writeheader()
        for tr in sleeve["trades"]:
            w.writerow({k: tr.get(k) for k in ["ticker", "in", "out", "in_px", "out_px", "net",
                                               "hold_days", "entry_grade", "entry_f", "entry_p"]})

results["__meta__"] = {
    "model": "LogisticRegression(C=1.0, lbfgs, max_iter=1000), StandardScaler fit on train only",
    "target": "classification: 1 if 20-session forward excess return vs SPY > 0",
    "sizing_map": "f = clamp(0.25 + 1.5*(p-0.5), 0.25, 1.0), set at entry only",
    "features": FEAT_NAMES,
    "diagnostics": diag,
    "alt_sub_period": alt_sub,
    "single_trade": single_trade,
    "flat_H3_benchmark": {"overall_total": S1["overall"]["total"],
                          "overall_sharpe": S1["overall"]["sharpe"],
                          "overall_maxDD": S1["overall"]["maxDD"],
                          "test_total": S1["test"]["total"]},
    "benchmarks": {"SPY_overall": sz.BENCH["overall"]["SPY"], "QQQ_overall": sz.BENCH["overall"]["QQQ"],
                   "SPY_test": sz.BENCH["test"]["SPY"], "QQQ_test": sz.BENCH["test"]["QQQ"]},
}
json.dump(results, open(f"{OUT}/ml_sizing_results.json", "w"), indent=1, default=str)
print("\nALL:", {k: {"PASS": v["PASS"], "IMPROVEMENT": v["IMPROVEMENT"]} for k, v in results.items() if k != "__meta__"}, flush=True)
