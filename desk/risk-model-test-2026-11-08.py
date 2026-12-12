#!/usr/bin/env python3
"""
Risk-model test — the model predicts RISK, not return.
Paper only. No trades placed. The paper trade stays flat H3, unchanged.

THE PROBLEM FIRST (Ani, 2026-11-08: "risk model is needed for sure"):
The label-predictability diagnostic proved forward VOLATILITY and DRAWDOWN are
predictable (forward vol IC 0.888, t=101, from atr_frac/vol20_ann; forward
max drawdown IC -0.717, t=-23) while forward RETURN is effectively
unpredictable (ridge predicts the wrong way on test, R^2 -0.173, logistic AUC
0.478). The risk model serves ONE decision only: how much of the 20% sleeve
to hold at each reset, and whether to stay parked when predicted risk is
extreme. It does NOT pick names (grades do that) and does NOT size by
conviction. Selection is fixed as H3 in every variant: entry at A/A+ only,
highest-conviction A, exit below A, 80/20 blend, 7.5 bps/side.

PRE-REGISTERED DESIGN (fixed before running; nothing below was changed after
seeing results):
- TARGETS: for the held name at each reset, 20-session forward realised vol
  (annualised) and 20-session forward max drawdown (negative fraction).
- FEATURES: the diagnostic's 23 point-in-time features at the reset close,
  copied verbatim from the diagnostic script (same panels, same formulas).
  No features added after seeing results.
- MODELS (one each, fixed in advance):
  * Ridge regression (alpha=1.0) -> fwd_vol_20d.
  * Ridge regression (alpha=1.0) -> fwd_mdd_20d.
  * Logistic regression (C=1.0) -> P(fwd_mdd_20d < -0.15).
  All trained on TUNE pairs only (forward window ends <= 2024-12-31),
  StandardScaler fit on tune only, NaN imputed with the tune median (fit on
  tune only). Training population: ALL (reset, name) tune pairs (n~1,401),
  as the diagnostic's models were — vol clustering is a cross-sectional
  phenomenon and A-only tune pairs are too few (~149). A-only test metrics
  reported as a secondary check.
- DUMB BASELINE the model must beat: atr_frac alone — test IC 0.888 for vol,
  -0.717 for MDD (diagnostic). The model's test-period predicted-vs-actual
  Spearman must beat those |IC|s out-of-sample, or the model adds nothing
  over a single feature. Also reported: vol20_ann alone (0.856 / -0.685).
- PREDICTION SANITY CLIP (fixed in advance): predicted forward vol is
  clipped to [0.05, 2.00] before the f computation (a ridge can predict a
  negative vol; vol cannot be negative). No other post-processing.
- RULES (each its own variant, selection fixed as H3):
  (a) R1 VOL-TARGETING: sleeve exposure f = clamp(0.15 / predicted_fwd_vol,
      0.25, 1.0), target 15% fixed in advance (same target as the regime
      test). f set at entry, held until exit (share count held, mirror S3/S4).
      Remainder of sleeve parked in SPY.
  (b) R2 DRAWDOWN GUARD: if the ridge's predicted 20-session max drawdown
      for the candidate/holding is worse than -15% at a reset, do not enter /
      exit to SPY for that period; otherwise hold flat H3 sizing (f=1.0).
      The logistic P(MDD<-15%) is a diagnostic only, NOT the guard trigger.
  (c) R3 BOTH: vol-targeting f + drawdown guard together.
- BASELINES each variant must beat:
  (1) flat H3 (S1, reproduced: +185.9% overall, Sharpe 1.57, maxDD -21.1%,
      test +73.3%);
  (2) the trailing-vol rule S2 (+100.7%) — the model must beat the simple
      trailing-vol rule too, or the model adds nothing over a rule already
      tested.
- GATE: same decision gate as all prior tests (beat BOTH SPY +111.2% and QQQ
  +145.6% overall AND in >=2 of 3 sub-periods, maxDD no worse than SPY by
  >5pp, Sharpe >= SPY, on test AND overall) AND beat flat H3 on overall
  return without worsening drawdown or Sharpe.
- SINGLE-TRADE SENSITIVITY: for any variant passing the gate AND beating
  flat H3, replace the largest trade with parking in SPY — does the pass
  survive?
- ROBUSTNESS (fixed in advance): re-run R1 at target vols 10% and 20%, and
  R2 at guard thresholds -10% and -20%. Same models, only the rule parameter
  varies. Report whether the verdict survives.
- VERDICT: if no variant beats flat H3, the risk model does not earn adoption
  as a sleeve rule — report that, and state what the risk model IS still good
  for (e.g. a dashboard/alert layer: predicted vol/drawdown shown next to
  each holding so Ani can judge exposure herself).

EVIDENCE RULE (Ani, 2026-11-08): trust ONLY the repo's grading logic.
Nothing else the repo says is used as evidence.

CAVEAT STATED IN ADVANCE: the risk models are trained on tune only and
applied to ALL resets, including tune resets — so predictions on tune resets
are in-sample for the model. The test-period leg (2025-01-02-2026-11-06) is
the clean out-of-sample read; the overall leg mixes in-sample model
predictions on tune with out-of-sample predictions on test. This is the same
convention as the ML sizing test (M1). The model-diagnostic section reports
test-period metrics only, so the model verdict itself is fully out-of-sample.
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

from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, r2_score
from scipy.stats import spearmanr

T, N = sz.T, sz.N
cal, ADJ, CLOSE = sz.cal, sz.ADJ, sz.CLOSE
LOGRET = sz.LOGRET
SPY_ADJ = sz.SPY_ADJ
G2, C2 = sz.G2, sz.C2
F_ST, T_ST, V_ST, R_ST = sz.F_ST, sz.T_ST, sz.V_ST, sz.R_ST
FUND_SCORE, TECH_SCORE = sz.FUND_SCORE, sz.TECH_SCORE
VALUE_SCORE, ROT_SCORE = sz.VALUE_SCORE, sz.ROT_SCORE
ATR14 = sz.ATR14
RESETS = sorted(sz.RESETS)
ORD, GRADES, UNIVERSE = sz.ORD, sz.GRADES, sz.UNIVERSE
COST, START_CAP = sz.COST, sz.START_CAP
uix = sz.uix
start_idx = sz.start_idx

tune_end = int(cal.get_loc("2024-12-31"))
test_start = int(cal.get_loc("2025-01-02"))
TEST_START_TS = pd.Timestamp("2025-01-02")

# ---------------- features (copied verbatim from the diagnostic script) ----------------
def sma(mat, n):
    return pd.DataFrame(mat).rolling(n, min_periods=n).mean().values

EMA9 = sz.ema_arr(ADJ, 9)
EMA21 = sz.ema_arr(ADJ, 21)
EMA50 = sz.ema_arr(ADJ, 50)
EMA200 = sz.ema_arr(ADJ, 200)
SMA200 = sma(ADJ, 200)
SPY_SMA200 = pd.Series(SPY_ADJ).rolling(200, min_periods=200).mean().values
QQQ_ADJ = sz.adj["QQQ"].reindex(cal).values.astype(float)
QQQ_SMA200 = pd.Series(QQQ_ADJ).rolling(200, min_periods=200).mean().values

def dist(mat):
    with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
        return np.where(np.isfinite(mat) & (mat != 0), (ADJ - mat) / mat, np.nan)

DIST_EMA9, DIST_EMA21 = dist(EMA9), dist(EMA21)
DIST_EMA50, DIST_EMA200 = dist(EMA50), dist(EMA200)
DIST_SMA200 = dist(SMA200)

def trail_ret(k):
    with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
        out = np.full_like(ADJ, np.nan)
        out[k:] = ADJ[k:] / ADJ[:-k] - 1
        return out

RET5, RET10, RET20, RET60 = trail_ret(5), trail_ret(10), trail_ret(20), trail_ret(60)

VOL20 = np.full((T, N), np.nan)
for j in range(N):
    for i in range(T):
        v = sz.realised_vol_ann(j, i)
        if v is not None:
            VOL20[i, j] = v

ATR_FRAC = np.where(np.isfinite(ATR14) & (ADJ > 0), ATR14 / ADJ, np.nan)
SPY_AB = np.where(np.isfinite(SPY_SMA200) & (SPY_ADJ > SPY_SMA200), 1.0, 0.0)
QQQ_AB = np.where(np.isfinite(QQQ_SMA200) & (QQQ_ADJ > QQQ_SMA200), 1.0, 0.0)

FEATURES = {
    "conviction": C2,
    "grade_ord": G2.astype(float),
    "fund_stance": F_ST.astype(float),
    "tech_stance": T_ST.astype(float),
    "value_stance": V_ST.astype(float),
    "rot_stance": R_ST.astype(float),
    "fund_score": FUND_SCORE,
    "tech_score": TECH_SCORE,
    "value_score": VALUE_SCORE,
    "rot_score": ROT_SCORE,
    "ret_5d": RET5,
    "ret_10d": RET10,
    "ret_20d": RET20,
    "ret_60d": RET60,
    "vol20_ann": VOL20,
    "dist_ema9": DIST_EMA9,
    "dist_ema21": DIST_EMA21,
    "dist_ema50": DIST_EMA50,
    "dist_ema200": DIST_EMA200,
    "dist_200d_sma": DIST_SMA200,
    "atr_frac": ATR_FRAC,
    "spy_above_200": np.broadcast_to(SPY_AB[:, None], (T, N)).astype(float),
    "qqq_above_200": np.broadcast_to(QQQ_AB[:, None], (T, N)).astype(float),
}
FEAT_NAMES = list(FEATURES.keys())

# ---------------- labels (same construction as the diagnostic) ----------------
def forward_risk_labels(i, j):
    """(20-session forward realised vol ann, 20-session forward max drawdown)
    over sessions i..i+20, from the reset close at i."""
    lr = LOGRET[i + 1:i + 21, j]
    lr = lr[np.isfinite(lr)]
    fv = float(np.std(lr, ddof=1) * np.sqrt(252)) if len(lr) >= 19 else np.nan
    px = ADJ[i:i + 21, j]
    runmax = np.maximum.accumulate(px)
    mdd = float(np.min(px / runmax - 1)) if np.all(np.isfinite(px)) else np.nan
    return fv, mdd

rows = []
for i in RESETS:
    if i + 20 > T - 1:
        continue
    dt = cal[i]
    for j in range(N):
        fv, mdd = forward_risk_labels(i, j)
        if not (np.isfinite(fv) and np.isfinite(mdd)):
            continue
        row = {"reset": dt, "i": i, "ticker": UNIVERSE[j],
               "is_A": bool(int(G2[i, j]) >= ORD["A"]),
               "fwd_vol_20d": fv, "fwd_mdd_20d": mdd}
        for name, mat in FEATURES.items():
            row[name] = float(mat[i, j]) if np.isfinite(mat[i, j]) else np.nan
        rows.append(row)

df = pd.DataFrame(rows)
print(f"\nrisk samples: {len(df)} (reset,name) pairs | resets {df['reset'].nunique()} | "
      f"A-only {int(df['is_A'].sum())} | test resets "
      f"{df.loc[df['reset'] >= TEST_START_TS, 'reset'].nunique()}", flush=True)
df.to_csv(f"{OUT}/risk_model_rows.csv", index=False)

train_df = df[df["i"] + 20 <= tune_end]
test_df = df[df["reset"] >= TEST_START_TS]
a_test_df = test_df[test_df["is_A"]]
print(f"train (tune) n={len(train_df)} | test n={len(test_df)} | A-only test n={len(a_test_df)}", flush=True)
print(f"test MDD<-15% base rate: all {float((test_df['fwd_mdd_20d'] < -0.15).mean()):.3f} | "
      f"A-only {float((a_test_df['fwd_mdd_20d'] < -0.15).mean()):.3f}", flush=True)

# ---------------- fit the three models (tune only) ----------------
def prep(sub):
    X = sub[FEAT_NAMES].values.astype(float)
    return X

Xtr = prep(train_df)
med = np.nanmedian(Xtr, axis=0)
med = np.where(np.isfinite(med), med, 0.0)
Xtr_i = np.where(np.isfinite(Xtr), Xtr, med)
sc = StandardScaler().fit(Xtr_i)
Xtr_s = sc.transform(Xtr_i)

def predict_all(model):
    """Predictions for every (reset, name) pair in df, using the fitted model."""
    X = prep(df)
    X_i = np.where(np.isfinite(X), X, med)
    return model.predict(sc.transform(X_i))

ridge_vol = Ridge(alpha=1.0).fit(Xtr_s, train_df["fwd_vol_20d"].values)
ridge_mdd = Ridge(alpha=1.0).fit(Xtr_s, train_df["fwd_mdd_20d"].values)
logit = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)
logit.fit(Xtr_s, (train_df["fwd_mdd_20d"].values < -0.15).astype(int))

pred_vol_all = predict_all(ridge_vol)
pred_mdd_all = predict_all(ridge_mdd)
pred_p_all = logit.predict_proba(sc.transform(np.where(np.isfinite(prep(df)), prep(df), med)))[:, 1]
df["pred_vol"] = pred_vol_all
df["pred_mdd"] = pred_mdd_all
df["pred_p_mdd15"] = pred_p_all

def spearman(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 10:
        return None
    rho, _ = spearmanr(a[m], b[m])
    return float(rho) if np.isfinite(rho) else None

def model_diagnostics(sub, label):
    te = sub[sub["reset"] >= TEST_START_TS]
    a_te = te[te["is_A"]]
    out = {}
    for scope, s in (("all", te), ("A-only", a_te)):
        out[scope] = {
            "n": int(len(s)),
            "vol_r2": float(r2_score(s["fwd_vol_20d"], s["pred_vol"])),
            "vol_spearman": spearman(s["pred_vol"].values, s["fwd_vol_20d"].values),
            "mdd_r2": float(r2_score(s["fwd_mdd_20d"], s["pred_mdd"])),
            "mdd_spearman": spearman(s["pred_mdd"].values, s["fwd_mdd_20d"].values),
            "logit_auc": float(roc_auc_score((s["fwd_mdd_20d"] < -0.15).astype(int),
                                             s["pred_p_mdd15"])) if len(np.unique((s["fwd_mdd_20d"] < -0.15).astype(int))) > 1 else None,
            "mdd15_base_rate": float((s["fwd_mdd_20d"] < -0.15).mean()),
        }
    return out

diag = model_diagnostics(df, None)
print("\n=== Model diagnostics (test period only, out-of-sample) ===", flush=True)
for scope, d in diag.items():
    print(f"{scope}: n={d['n']} | vol R2 {d['vol_r2']:.3f} Spearman {d['vol_spearman']:.3f} "
          f"| mdd R2 {d['mdd_r2']:.3f} Spearman {d['mdd_spearman']:.3f} "
          f"| logit AUC {d['logit_auc']:.3f} (base rate {d['mdd15_base_rate']:.3f})", flush=True)
print("Dumb baselines (diagnostic test ICs): vol atr_frac 0.888 / vol20_ann 0.856; "
      "mdd atr_frac -0.717 / vol20_ann -0.685", flush=True)

# top ridge coefficients (standardised, tune fit) — what the model leans on
for name, m in (("vol", ridge_vol), ("mdd", ridge_mdd)):
    coefs = sorted(zip(FEAT_NAMES, m.coef_), key=lambda x: -abs(x[1]))[:6]
    print(f"ridge-{name} top |coef|: " +
          ", ".join(f"{f} {c:+.3f}" for f, c in coefs), flush=True)

# ---------------- predictions at every reset (for the sleeve engine) ----------------
# Features at any reset i for any name j, predicted with the tune-trained models.
def predict_at(i, j):
    x = np.array([FEATURES[f][i, j] for f in FEAT_NAMES], dtype=float)
    x = np.where(np.isfinite(x), x, med)
    xs = sc.transform(x.reshape(1, -1))
    pv = float(ridge_vol.predict(xs)[0])
    pm = float(ridge_mdd.predict(xs)[0])
    return pv, pm

PRED_VOL = {}
PRED_MDD = {}
for i in RESETS:
    for j in range(N):
        pv, pm = predict_at(i, j)
        PRED_VOL[(i, j)] = pv
        PRED_MDD[(i, j)] = pm
print(f"predictions built for {len(PRED_VOL)} (reset,name) pairs", flush=True)

# ---------------- sleeve engine (mirrors run_sleeve share accounting) ----------------
def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def run_sleeve_risk(grades, conviction, mode, target=0.15, guard=-0.15, cost=COST):
    """Selection IDENTICAL to run_grade/run_sleeve (H2 grades, resets every 20
    sessions, entry highest-conviction A/A+, exit below A at the reset, park
    SPY when flat). Only the dollars invested differ, via the risk rule:
      mode 'vol':   f at entry = clamp(target / pred_fwd_vol, 0.25, 1.0)
                    (pred vol clipped to [0.05, 2.0] first); held till exit.
      mode 'guard': f = 1.0, but if pred_fwd_mdd < guard at a reset, do not
                    enter / exit the holding to SPY for that period.
      mode 'both':  vol-targeting f + drawdown guard together.
    Costs mirror run_sleeve's leg convention: 7.5 bps on the dollars moved
    (park->holding sale + buy on entry; sell + park-buy on exit)."""
    assert mode in ("vol", "guard", "both")
    S = START_CAP
    holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; entry_f = None
    entry_pv = None; entry_pm = None
    h = 0.0; park_shares = 0.0; cash = START_CAP
    values = []; trades = []; in_days = 0; park_days = 0
    f_sum = 0.0; f_days = 0; f_entries = []
    guard_blocks = []; guard_exits = []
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
                j = uix[holding]
                exit_now = int(grades[i, j]) < ORD["A"]
                guard_exit = False
                if not exit_now and mode in ("guard", "both"):
                    pm = PRED_MDD.get((i, j))
                    if pm is not None and pm < guard:
                        guard_exit = True
                if exit_now or guard_exit:
                    px = float(ADJ[i, j])
                    proceeds = h * px * (1 - cost)
                    trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                                   "in_px": entry_px, "out_px": px,
                                   "net": (px / entry_px) * (1 - cost) ** 2 - 1,
                                   "hold_days": i - entry_idx, "entry_grade": None,
                                   "entry_f": entry_f, "entry_pv": entry_pv, "entry_pm": entry_pm,
                                   "guard_exit": bool(guard_exit)})
                    cash += proceeds
                    if guard_exit:
                        guard_exits.append({"ticker": holding, "date": str(dt.date()),
                                            "pred_mdd": PRED_MDD.get((i, j))})
                    holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None; entry_f = None
                    entry_pv = None; entry_pm = None
                    h = 0.0
            if holding is None:
                cands = [(float(conviction[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(grades[i, j]) >= ORD["A"]]
                if cands:
                    cands.sort(reverse=True)
                    cv, t = cands[0]; j = uix[t]
                    pm = PRED_MDD.get((i, j))
                    pv = PRED_VOL.get((i, j))
                    blocked = (mode in ("guard", "both")) and (pm is not None) and (pm < guard)
                    if blocked:
                        guard_blocks.append({"ticker": t, "date": str(dt.date()),
                                             "pred_mdd": pm, "pred_vol": pv, "conviction": cv})
                    else:
                        px = float(ADJ[i, j])
                        S_tot = park_shares * float(SPY_ADJ[i]) + cash
                        if mode in ("vol", "both"):
                            pv_c = min(max(pv, 0.05), 2.0) if (pv is not None and np.isfinite(pv)) else None
                            f_entry = clamp(target / pv_c, 0.25, 1.0) if pv_c else 1.0
                        else:
                            f_entry = 1.0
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
                            entry_f = f_entry; entry_pv = pv; entry_pm = pm
                            holding = t
                            f_entries.append({"ticker": t, "date": str(dt.date()), "f": f_entry,
                                              "pred_vol": pv, "pred_mdd": pm, "conviction": cv,
                                              "atr14": float(ATR14[i, j]) if np.isfinite(ATR14[i, j]) else None})
                            trades.append({"ticker": t, "in": str(dt.date()), "out": None,
                                           "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                           "entry_grade": GRADES[3 - int(grades[i, j])],
                                           "entry_f": f_entry, "entry_pv": pv, "entry_pm": pm,
                                           "guard_exit": False})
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
            "avg_f": (f_sum / f_days) if f_days else None, "f_entries": f_entries,
            "guard_blocks": guard_blocks, "guard_exits": guard_exits}

# ---------------- run the variants ----------------
results = {}

def eval_sleeve(vid, label, sleeve_res, sizing_desc):
    bv, bd = sz.blend_curve(sleeve_res["values"])
    rec, _, _ = sz.evaluate(vid, label, bv, bd,
                            {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                             "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec["sizing"] = sizing_desc
    rec["avg_invested_fraction"] = sleeve_res.get("avg_f")
    rec["f_entries"] = sleeve_res.get("f_entries")
    rec["guard_blocks"] = sleeve_res.get("guard_blocks")
    rec["guard_exits"] = sleeve_res.get("guard_exits")
    return rec, bv, bd

def friction_drag(vid, label, make_sleeve):
    sleeve_f = make_sleeve(cost=0.0)
    bv_f, bd_f = sz.blend_curve(sleeve_f["values"])
    rec_f, _, _ = sz.evaluate(vid + "f", label + " frictionless", bv_f, bd_f,
                              {"trades": sleeve_f["trades"], "in_days": sleeve_f["in_days"],
                               "park_days": sleeve_f["park_days"], "open": sleeve_f["open"]})
    return rec_f

# Baselines from the imported sizing module (already run there, S1 asserted).
S1 = sz.results["S1"]
S2 = sz.results["S2"]
print(f"\nBaselines: S1 flat H3 overall {S1['overall']['total']*100:.1f}% Sharpe {S1['overall']['sharpe']:.2f} "
      f"maxDD {S1['overall']['maxDD']*100:.1f}% test {S1['test']['total']*100:.1f}% PASS={S1['PASS']}", flush=True)
print(f"           S2 trailing-vol overall {S2['overall']['total']*100:.1f}% Sharpe {S2['overall']['sharpe']:.2f} "
      f"maxDD {S2['overall']['maxDD']*100:.1f}% test {S2['test']['total']*100:.1f}% PASS={S2['PASS']}", flush=True)
assert abs(S1["overall"]["total"] - 1.859) < 0.01, "S1 does not reproduce H3 total"

def beats_h3(rec):
    return (rec["overall"]["total"] > S1["overall"]["total"]
            and rec["overall"]["maxDD"] >= S1["overall"]["maxDD"]
            and rec["overall"]["sharpe"] >= S1["overall"]["sharpe"])

def beats_s2(rec):
    return (rec["overall"]["total"] > S2["overall"]["total"]
            and rec["overall"]["maxDD"] >= S2["overall"]["maxDD"]
            and rec["overall"]["sharpe"] >= S2["overall"]["sharpe"])

VARIANTS = [
    ("R1", "Risk model: vol-targeting f=clamp(15%/predicted forward vol, 0.25, 1.0), set at entry",
     lambda cost: run_sleeve_risk(G2, C2, "vol", target=0.15, cost=cost)),
    ("R2", "Risk model: drawdown guard — no entry / exit if predicted 20d MDD < -15%",
     lambda cost: run_sleeve_risk(G2, C2, "guard", guard=-0.15, cost=cost)),
    ("R3", "Risk model: vol-targeting + drawdown guard together",
     lambda cost: run_sleeve_risk(G2, C2, "both", target=0.15, guard=-0.15, cost=cost)),
]
sleeves = {}
for vid, label, make in VARIANTS:
    print(f"\n=== {vid} {label} ===", flush=True)
    sl = sz.attach_entry_grades(make(COST))
    sleeves[vid] = sl
    rec, bv, bd = eval_sleeve(vid, label, sl, vid)
    rec_f = friction_drag(vid, label, make)
    rec["friction_drag_pp"] = (rec_f["overall"]["total"] - rec["overall"]["total"]) * 100
    rec["beats_flat_H3"] = bool(beats_h3(rec))
    rec["beats_trailing_vol_S2"] = bool(beats_s2(rec))
    rec["vs_H3_overall_pp"] = (rec["overall"]["total"] - S1["overall"]["total"]) * 100
    rec["vs_H3_test_pp"] = (rec["test"]["total"] - S1["test"]["total"]) * 100
    rec["IMPROVEMENT"] = bool(rec["PASS"] and rec["beats_flat_H3"])
    results[vid] = rec
    print(f"{vid}: overall {rec['overall']['total']*100:.1f}% Sharpe {rec['overall']['sharpe']:.2f} "
          f"maxDD {rec['overall']['maxDD']*100:.1f}% gates {rec['gates_beaten']}/3 "
          f"test {rec['test']['total']*100:.1f}% avg_f "
          f"{rec['avg_invested_fraction'] if rec['avg_invested_fraction'] is None else round(rec['avg_invested_fraction'], 3)} "
          f"trades {rec['trades']} guard_blocks {len(rec['guard_blocks'])} guard_exits {len(rec['guard_exits'])} "
          f"PASS={rec['PASS']} beats_H3={rec['beats_flat_H3']} IMPROVEMENT={rec['IMPROVEMENT']}", flush=True)
    with open(f"{OUT}/trades_risk_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net",
                                          "hold_days", "entry_grade", "entry_f", "entry_pv",
                                          "entry_pm", "guard_exit"])
        w.writeheader()
        for tr in sl["trades"]:
            w.writerow({k: tr.get(k) for k in ["ticker", "in", "out", "in_px", "out_px", "net",
                                               "hold_days", "entry_grade", "entry_f", "entry_pv",
                                               "entry_pm", "guard_exit"]})

# ---------------- single-trade sensitivity (candidates only) ----------------
single_trade = {}
for vid, rec in results.items():
    if not (rec["PASS"] and rec["beats_flat_H3"]):
        continue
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
                         "without_PASS": rec_m["PASS"]}
    print(f"{vid}: largest trade {tr['ticker']} {tr['in']}..{tr['out'] or 'open'} {tr['ret']*100:+.1f}% "
          f"-> overall {rec_m['overall']['total']*100:.1f}% (was {rec['overall']['total']*100:.1f}%) "
          f"test {rec_m['test']['total']*100:.1f}% PASS={rec_m['PASS']}", flush=True)

# ---------------- robustness (fixed in advance) ----------------
robust = {}
ROBUST_SPECS = [
    ("R1_t10", "R1 vol-targeting, target 10%",
     lambda cost: run_sleeve_risk(G2, C2, "vol", target=0.10, cost=cost)),
    ("R1_t20", "R1 vol-targeting, target 20%",
     lambda cost: run_sleeve_risk(G2, C2, "vol", target=0.20, cost=cost)),
    ("R2_g10", "R2 drawdown guard, threshold -10%",
     lambda cost: run_sleeve_risk(G2, C2, "guard", guard=-0.10, cost=cost)),
    ("R2_g20", "R2 drawdown guard, threshold -20%",
     lambda cost: run_sleeve_risk(G2, C2, "guard", guard=-0.20, cost=cost)),
]
for vid, label, make in ROBUST_SPECS:
    sl = sz.attach_entry_grades(make(COST))
    rec, bv, bd = eval_sleeve(vid, label, sl, vid)
    rec["beats_flat_H3"] = bool(beats_h3(rec))
    rec["vs_H3_overall_pp"] = (rec["overall"]["total"] - S1["overall"]["total"]) * 100
    robust[vid] = rec
    print(f"{vid}: overall {rec['overall']['total']*100:.1f}% Sharpe {rec['overall']['sharpe']:.2f} "
          f"maxDD {rec['overall']['maxDD']*100:.1f}% test {rec['test']['total']*100:.1f}% "
          f"avg_f {rec['avg_invested_fraction'] if rec['avg_invested_fraction'] is None else round(rec['avg_invested_fraction'], 3)} "
          f"PASS={rec['PASS']} beats_H3={rec['beats_flat_H3']}", flush=True)

# ---------------- save ----------------
results["__meta__"] = {
    "model_diagnostics_test_period": diag,
    "dumb_baselines": {"vol_atr_frac_ic": 0.888, "vol_vol20_ic": 0.856,
                       "mdd_atr_frac_ic": -0.717, "mdd_vol20_ic": -0.685},
    "single_trade": single_trade,
    "robustness": robust,
    "flat_H3_benchmark": {"overall_total": S1["overall"]["total"],
                          "overall_sharpe": S1["overall"]["sharpe"],
                          "overall_maxDD": S1["overall"]["maxDD"],
                          "test_total": S1["test"]["total"]},
    "trailing_vol_S2_benchmark": {"overall_total": S2["overall"]["total"],
                                  "overall_sharpe": S2["overall"]["sharpe"],
                                  "overall_maxDD": S2["overall"]["maxDD"],
                                  "test_total": S2["test"]["total"]},
    "benchmarks": {"SPY_overall": sz.BENCH["overall"]["SPY"], "QQQ_overall": sz.BENCH["overall"]["QQQ"],
                   "SPY_test": sz.BENCH["test"]["SPY"], "QQQ_test": sz.BENCH["test"]["QQQ"]},
}
json.dump(results, open(f"{OUT}/risk_model_results.json", "w"), indent=1, default=str)
print("\nALL:", {k: {"PASS": v["PASS"], "IMPROVEMENT": v.get("IMPROVEMENT")} for k, v in results.items() if k != "__meta__"}, flush=True)
print("ROBUSTNESS:", {k: {"PASS": v["PASS"], "beats_H3": v["beats_flat_H3"]} for k, v in robust.items()}, flush=True)
