#!/usr/bin/env python3
"""
Label-predictability diagnostic — Ani's precondition before any pre-trained
model test: "if your features or label is an unpredictable thing it wont
work." Paper only. No trades placed.

Fixed in advance (2026-11-08):
- Reuse the grading test's panels exactly (H2 equal-weight no-sentiment
  grading, 56-name universe, window 2022-10-03-2026-11-06, resets every 20
  sessions on the anchor 2022-10-03), by importing the sizing-rules module,
  which re-runs the panel build + S1-S5 (S1 reproduction asserted there).
- LABELS (each tested separately):
  (a) 20-session forward excess return vs SPY from the reset close
  (b) 20-session forward raw return
  (c) RISK labels: 20-session forward realised vol (annualised) and
      20-session forward max drawdown (negative number; more negative = worse)
- FEATURES (fixed list, all point-in-time at the reset close, no look-ahead):
  grade (G2 ordinal), conviction (C2), four analyst stances (F/T/V/R_ST),
  four analyst scores (FUND/TECH/VALUE/ROT_SCORE), trailing returns 5/10/20/60d,
  20-day realised vol, distance to 9/21/50/200-day EMAs, distance to 200-day
  SMA (the ML test's dist_200d), ATR14/close, SPY above/below 200-day,
  QQQ above/below 200-day. This list INCLUDES the 9 features of the ML sizing
  test. No features added after seeing results.
- POPULATIONS: PRIMARY = all (reset, name) pairs (the full cross-section a
  ranker would rank). SECONDARY = A-only pairs (grade A at the reset — the
  decision-relevant population for picking/sizing). Both reported; the verdict
  bar is applied to each separately and both verdicts are stated.
- IC: mean per-reset Spearman IC (feature ranks formed within each reset,
  cross-sectional ranks from data available at that reset) — the standard
  cross-sectional IC — plus pooled Spearman across all pairs in the window,
  for overall and test-alone (resets >= 2025-01-02). Quintile spread:
  per reset, top-quintile minus bottom-quintile mean forward label, averaged
  across resets (discrete features with <=5 distinct values use top distinct
  value minus bottom distinct value; binary features use 1-minus-0).
- MODELS (one each, fixed in advance): ridge regression (alpha=1.0) on the
  return labels and logistic regression (C=1.0) on the sign of excess, both
  on ALL features, trained on tune only (resets whose 20-session forward
  window ends <= 2024-12-31), test R^2 / AUC reported. NaN features imputed
  with the tune median (fit on tune only). VALIDATION: reproduce the ML-test
  logistic (9 features, A-only) and check its test AUC ~0.37 as reported.
- VERDICT (fixed in advance): a label is "predictable enough to bother" ONLY
  if some feature (or the small all-feature model) achieves |IC| >= 0.05 on
  the test period (mean per-reset IC is the primary measure), or a
  top-minus-bottom quintile spread >= 3pp on the test period. Applied to
  return labels and risk labels separately.

EVIDENCE RULE (Ani, 2026-11-08): trust ONLY the repo's grading logic.
Nothing else the repo says is used as evidence.
"""
import sys, json, importlib.util, csv
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, OUT)

_spec = importlib.util.spec_from_file_location(
    "sizing_rules", f"{OUT}/sizing-rules-test-2026-11-08.py")
sz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sz)

from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, r2_score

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
ORD, UNIVERSE = sz.ORD, sz.UNIVERSE
start_idx = sz.start_idx

tune_end = int(cal.get_loc("2024-12-31"))
test_start = int(cal.get_loc("2025-01-02"))
TEST_START_TS = pd.Timestamp("2025-01-02")

# ---------------- derived PIT series ----------------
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
ML9 = ["conviction", "value_score", "tech_stance", "rot_stance", "vol20_ann",
       "dist_200d_sma", "spy_above_200", "qqq_above_200", "atr_frac"]

# ---------------- samples ----------------
def forward_labels(i, j):
    """(excess, raw, fwd vol ann, fwd max drawdown) over sessions i..i+20."""
    r = ADJ[i + 20, j] / ADJ[i, j] - 1
    rs = SPY_ADJ[i + 20] / SPY_ADJ[i] - 1
    lr = LOGRET[i + 1:i + 21, j]
    lr = lr[np.isfinite(lr)]
    fv = float(np.std(lr, ddof=1) * np.sqrt(252)) if len(lr) >= 19 else np.nan
    px = ADJ[i:i + 21, j]
    runmax = np.maximum.accumulate(px)
    mdd = float(np.min(px / runmax - 1)) if np.all(np.isfinite(px)) else np.nan
    return float(r - rs), float(r), fv, mdd

rows = []
for i in RESETS:
    if i + 20 > T - 1:
        continue
    dt = cal[i]
    for j in range(N):
        ex, rw, fv, mdd = forward_labels(i, j)
        if not (np.isfinite(ex) and np.isfinite(rw)):
            continue
        row = {"reset": dt, "i": i, "ticker": UNIVERSE[j],
               "is_A": bool(int(G2[i, j]) >= ORD["A"]),
               "excess_20d": ex, "raw_20d": rw,
               "fwd_vol_20d": fv, "fwd_mdd_20d": mdd}
        for name, mat in FEATURES.items():
            row[name] = float(mat[i, j]) if np.isfinite(mat[i, j]) else np.nan
        rows.append(row)

df = pd.DataFrame(rows)
print(f"\nsamples: {len(df)} (reset,name) pairs | resets {df['reset'].nunique()} | "
      f"A-only {int(df['is_A'].sum())} | test resets "
      f"{df.loc[df['reset'] >= TEST_START_TS, 'reset'].nunique()}", flush=True)
df.to_csv(f"{OUT}/label_predictability_rows.csv", index=False)

# ---------------- IC + quintile spread ----------------
LABELS = ["excess_20d", "raw_20d", "fwd_vol_20d", "fwd_mdd_20d"]

def per_reset_ic(sub, feat, label):
    """Mean per-reset Spearman IC across resets in sub (n>=8 finite pairs)."""
    ics = []
    for _, g in sub.groupby("reset"):
        gg = g[[feat, label]].dropna()
        if len(gg) >= 8 and gg[feat].nunique() >= 2 and gg[label].nunique() >= 2:
            rho, _ = spearmanr(gg[feat], gg[label])
            if np.isfinite(rho):
                ics.append(float(rho))
    ics = np.array(ics)
    if len(ics) == 0:
        return {"mean_ic": None, "std_ic": None, "t": None, "n_resets": 0}
    se = float(ics.std(ddof=1) / np.sqrt(len(ics))) if len(ics) > 1 else None
    return {"mean_ic": float(ics.mean()),
            "std_ic": float(ics.std(ddof=1)) if len(ics) > 1 else 0.0,
            "t": float(ics.mean() / se) if se else None,
            "n_resets": int(len(ics))}

def pooled_ic(sub, feat, label):
    gg = sub[[feat, label]].dropna()
    if len(gg) < 10 or gg[feat].nunique() < 2 or gg[label].nunique() < 2:
        return None
    rho, _ = spearmanr(gg[feat], gg[label])
    return float(rho) if np.isfinite(rho) else None

def quintile_spread(sub, feat, label):
    """Per reset: top-quintile minus bottom-quintile mean label, averaged.
    Discrete features (<=5 distinct values in the reset) use top distinct
    value minus bottom distinct value; binary features use 1-minus-0."""
    spreads = []
    for _, g in sub.groupby("reset"):
        gg = g[[feat, label, "ticker"]].dropna()
        if len(gg) < 10:
            continue
        vals = gg[feat].values
        distinct = np.unique(vals)
        if len(distinct) <= 2:
            hi = gg.loc[gg[feat] == distinct[-1], label]
            lo = gg.loc[gg[feat] == distinct[0], label]
            if len(hi) and len(lo):
                spreads.append(float(hi.mean() - lo.mean()))
            continue
        # rank into 5 equal-count groups (deterministic tie-break by ticker)
        order = np.lexsort((gg["ticker"].values, vals))
        ranked = gg.iloc[order]
        nq = len(ranked) // 5
        if nq < 2:
            continue
        top = ranked.iloc[-nq:][label].mean()
        bot = ranked.iloc[:nq][label].mean()
        spreads.append(float(top - bot))
    spreads = np.array(spreads)
    if len(spreads) == 0:
        return {"qspread": None, "n_resets": 0}
    return {"qspread": float(spreads.mean()), "n_resets": int(len(spreads))}

def pooled_quintile_spread(sub, feat, label):
    """Pooled fallback for thin populations (A-only): rank ALL pairs in sub by
    the feature, top-quintile minus bottom-quintile mean label. Binary /
    discrete features use 1-minus-0 / top distinct value minus bottom."""
    gg = sub[[feat, label]].dropna()
    if len(gg) < 10:
        return None
    vals = gg[feat].values
    distinct = np.unique(vals)
    if len(distinct) <= 2:
        hi = gg.loc[gg[feat] == distinct[-1], label]
        lo = gg.loc[gg[feat] == distinct[0], label]
        return float(hi.mean() - lo.mean()) if len(hi) and len(lo) else None
    order = np.argsort(vals, kind="stable")
    ranked = gg.iloc[order]
    nq = len(ranked) // 5
    if nq < 2:
        return None
    return float(ranked.iloc[-nq:][label].mean() - ranked.iloc[:nq][label].mean())

def analyse(sub, scope):
    out = {}
    for label in LABELS:
        out[label] = {}
        for feat in FEAT_NAMES:
            ic = per_reset_ic(sub, feat, label)
            out[label][feat] = {
                "mean_ic": ic["mean_ic"], "ic_std": ic["std_ic"],
                "ic_t": ic["t"], "ic_n_resets": ic["n_resets"],
                "pooled_ic": pooled_ic(sub, feat, label),
                "qspread": quintile_spread(sub, feat, label)["qspread"],
                "qspread_n_resets": quintile_spread(sub, feat, label)["n_resets"],
                "pooled_qspread": pooled_quintile_spread(sub, feat, label),
                "n": int(sub[[feat, label]].dropna().shape[0]),
            }
    return out

test_df = df[df["reset"] >= TEST_START_TS]
a_df = df[df["is_A"]]
a_test_df = test_df[test_df["is_A"]]

print("\ncomputing ICs (all-names overall + test; A-only overall + test)...", flush=True)
res_all = analyse(df, "all")
res_all_test = analyse(test_df, "all-test")
res_A = analyse(a_df, "A-only")
res_A_test = analyse(a_test_df, "A-only-test")

# ---------------- small all-feature models ----------------
def build_xy(sub, feat_names):
    X = sub[feat_names].values.astype(float)
    return X

def fit_eval(feat_names, label, model_kind):
    """Train on tune (forward window ends <= 2024-12-31), test on test resets."""
    train = df[(df["i"] + 20 <= tune_end)]
    test = df[df["reset"] >= TEST_START_TS]
    Xtr = build_xy(train, feat_names)
    Xte = build_xy(test, feat_names)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med)
    Xte = np.where(np.isfinite(Xte), Xte, med)
    sc = StandardScaler().fit(Xtr)
    Xtr_s, Xte_s = sc.transform(Xtr), sc.transform(Xte)
    if model_kind == "ridge":
        m = Ridge(alpha=1.0)
        m.fit(Xtr_s, train[label].values)
        pred = m.predict(Xte_s)
        return {"train_n": int(len(train)), "test_n": int(len(test)),
                "test_r2": float(r2_score(test[label].values, pred)),
                "test_pred_std": float(np.std(pred)),
                "test_label_std": float(np.std(test[label].values))}
    m = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)
    ytr = (train["excess_20d"].values > 0).astype(int)
    yte = (test["excess_20d"].values > 0).astype(int)
    m.fit(Xtr_s, ytr)
    proba = m.predict_proba(Xte_s)[:, 1]
    return {"train_n": int(len(train)), "test_n": int(len(test)),
            "test_auc": float(roc_auc_score(yte, proba)),
            "test_pos_rate": float(yte.mean()),
            "coef": {f: float(c) for f, c in zip(feat_names, m.coef_[0])}}

print("\nfitting small models (all features, tune-trained)...", flush=True)
models = {}
models["ridge_excess_all"] = fit_eval(FEAT_NAMES, "excess_20d", "ridge")
models["ridge_raw_all"] = fit_eval(FEAT_NAMES, "raw_20d", "ridge")
models["logit_sign_excess_all"] = fit_eval(FEAT_NAMES, "excess_20d", "logit")

# Validation: reproduce the ML-test logistic (9 features, A-only).
def fit_eval_Aonly(feat_names):
    train = df[(df["i"] + 20 <= tune_end) & (df["is_A"])]
    test = df[(df["reset"] >= TEST_START_TS) & (df["is_A"])]
    Xtr = build_xy(train, feat_names); Xte = build_xy(test, feat_names)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med)
    Xte = np.where(np.isfinite(Xte), Xte, med)
    sc = StandardScaler().fit(Xtr)
    m = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)
    ytr = (train["excess_20d"].values > 0).astype(int)
    yte = (test["excess_20d"].values > 0).astype(int)
    m.fit(sc.transform(Xtr), ytr)
    proba = m.predict_proba(sc.transform(Xte))[:, 1]
    return {"train_n": int(len(train)), "test_n": int(len(test)),
            "test_auc": float(roc_auc_score(yte, proba)),
            "test_pos_rate": float(yte.mean())}

models["logit_sign_excess_Aonly_ML9_validation"] = fit_eval_Aonly(ML9)
print("models:", json.dumps(models, default=str, indent=1), flush=True)

# ---------------- verdicts ----------------
def best_feature(res, label, key="mean_ic"):
    cands = [(f, res[label][f][key]) for f in FEAT_NAMES
             if res[label][f][key] is not None]
    cands.sort(key=lambda kv: -abs(kv[1]))
    return cands[0] if cands else (None, None)

def verdict_for(res, label, model_metric=None):
    """Bar: some feature |mean per-reset IC| >= 0.05 on test, or per-reset
    quintile spread >= 3pp. (All-names population.)
    NOTE on the model leg: the metric is the ridge's test-period Spearman
    between predicted and actual. It must be POSITIVE (>= +0.05) to count:
    a negative correlation means the tune-trained model predicts the WRONG
    WAY on test — that is evidence against predictability, not for it, and
    taking |.| would credit a reversed model. The feature legs keep |.|
    (a single feature's sign is fixed by construction — you would use it
    with its observed sign); the model leg does not get that treatment
    because the model LEARNED its signs on tune and they flipped."""
    bf, bic = best_feature(res, label)
    bq = max(((f, res[label][f]["qspread"]) for f in FEAT_NAMES
              if res[label][f]["qspread"] is not None),
             key=lambda kv: abs(kv[1]), default=(None, None))
    ic_pass = bic is not None and abs(bic) >= 0.05
    q_pass = bq[1] is not None and abs(bq[1]) >= 0.03
    m_pass = model_metric is not None and model_metric >= 0.05
    passed = bool(ic_pass or q_pass or m_pass)
    return {"PASS_predictable": passed,
            "best_feature_by_abs_mean_ic": {"feature": bf, "mean_ic": bic},
            "best_quintile_spread": {"feature": bq[0], "spread": bq[1]},
            "ic_bar_met": bool(ic_pass), "quintile_bar_met": bool(q_pass),
            "model_bar_met": bool(m_pass)}

def verdict_for_A(res, label, model_metric=None):
    """A-only variant of the bar. DESIGN NOTE (documented, not post-hoc):
    per-reset ICs are undefined for A-only — A sets average 4.45 names per
    reset on test (max 7), below the 8-name minimum for a rank correlation,
    and per-reset quintiles need >=10 names. So the A-only bar uses the
    POOLED test Spearman IC and the POOLED quintile spread, same thresholds
    (|IC| >= 0.05, |spread| >= 3pp). The bar value is unchanged; only the
    estimator adapts to the thin population. Pooled ICs confound
    cross-sectional and time-series variation and are reported as such."""
    bf, bic = best_feature(res, label, key="pooled_ic")
    bq = max(((f, res[label][f]["pooled_qspread"]) for f in FEAT_NAMES
              if res[label][f]["pooled_qspread"] is not None),
             key=lambda kv: abs(kv[1]), default=(None, None))
    ic_pass = bic is not None and abs(bic) >= 0.05
    q_pass = bq[1] is not None and abs(bq[1]) >= 0.03
    m_pass = model_metric is not None and model_metric >= 0.05
    passed = bool(ic_pass or q_pass or m_pass)
    return {"PASS_predictable": passed,
            "best_feature_by_abs_pooled_ic": {"feature": bf, "pooled_ic": bic},
            "best_pooled_quintile_spread": {"feature": bq[0], "spread": bq[1]},
            "ic_bar_met": bool(ic_pass), "quintile_bar_met": bool(q_pass),
            "model_bar_met": bool(m_pass),
            "note": "pooled IC / pooled quintile spread: per-reset measures undefined for A-only (mean 4.45 names/reset)"}

# Model bar: ridge test R^2 is not an IC; convert to an IC-like scale via
# correlation between predicted and actual on test. Recompute quickly:
def pred_corr(feat_names, label):
    train = df[(df["i"] + 20 <= tune_end)]
    test = df[df["reset"] >= TEST_START_TS]
    Xtr = build_xy(train, feat_names); Xte = build_xy(test, feat_names)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med)
    Xte = np.where(np.isfinite(Xte), Xte, med)
    sc = StandardScaler().fit(Xtr)
    m = Ridge(alpha=1.0)
    m.fit(sc.transform(Xtr), train[label].values)
    pred = m.predict(sc.transform(Xte))
    rho, _ = spearmanr(pred, test[label].values)
    return float(rho)

models["ridge_excess_all"]["test_pred_spearman"] = pred_corr(FEAT_NAMES, "excess_20d")
models["ridge_raw_all"]["test_pred_spearman"] = pred_corr(FEAT_NAMES, "raw_20d")

# Same tune-trained models, evaluated on A-only test pairs only (for the
# A-only verdicts — the all-names metric must not leak into them).
def pred_corr_Aonly(feat_names, label):
    train = df[(df["i"] + 20 <= tune_end)]
    test = df[(df["reset"] >= TEST_START_TS) & (df["is_A"])]
    Xtr = build_xy(train, feat_names); Xte = build_xy(test, feat_names)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med)
    Xte = np.where(np.isfinite(Xte), Xte, med)
    sc = StandardScaler().fit(Xtr)
    m = Ridge(alpha=1.0)
    m.fit(sc.transform(Xtr), train[label].values)
    pred = m.predict(sc.transform(Xte))
    rho, _ = spearmanr(pred, test[label].values)
    return float(rho)

def logit_auc_Aonly(feat_names):
    train = df[(df["i"] + 20 <= tune_end)]
    test = df[(df["reset"] >= TEST_START_TS) & (df["is_A"])]
    Xtr = build_xy(train, feat_names); Xte = build_xy(test, feat_names)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med)
    Xte = np.where(np.isfinite(Xte), Xte, med)
    sc = StandardScaler().fit(Xtr)
    m = LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)
    ytr = (train["excess_20d"].values > 0).astype(int)
    yte = (test["excess_20d"].values > 0).astype(int)
    m.fit(sc.transform(Xtr), ytr)
    proba = m.predict_proba(sc.transform(Xte))[:, 1]
    return float(roc_auc_score(yte, proba))

models["ridge_excess_Aonly_eval"] = {
    "test_n": int(((df["reset"] >= TEST_START_TS) & (df["is_A"])).sum()),
    "test_pred_spearman_on_A_only": pred_corr_Aonly(FEAT_NAMES, "excess_20d")}
models["ridge_raw_Aonly_eval"] = {
    "test_n": int(((df["reset"] >= TEST_START_TS) & (df["is_A"])).sum()),
    "test_pred_spearman_on_A_only": pred_corr_Aonly(FEAT_NAMES, "raw_20d")}
models["logit_sign_excess_Aonly_eval"] = {
    "test_n": int(((df["reset"] >= TEST_START_TS) & (df["is_A"])).sum()),
    "test_auc_on_A_only": logit_auc_Aonly(FEAT_NAMES)}

verdicts = {}
for pop, res in (("all_names", res_all_test), ("A_only", res_A_test)):
    verdicts[pop] = {}
    for label in LABELS:
        if pop == "all_names":
            mm = None
            if label == "excess_20d":
                mm = models["ridge_excess_all"]["test_pred_spearman"]
            elif label == "raw_20d":
                mm = models["ridge_raw_all"]["test_pred_spearman"]
            verdicts[pop][label] = verdict_for(res, label, model_metric=mm)
        else:
            mm = None
            if label == "excess_20d":
                mm = models["ridge_excess_Aonly_eval"]["test_pred_spearman_on_A_only"]
            elif label == "raw_20d":
                mm = models["ridge_raw_Aonly_eval"]["test_pred_spearman_on_A_only"]
            verdicts[pop][label] = verdict_for_A(res, label, model_metric=mm)
    print(f"{pop} verdicts:", json.dumps(verdicts[pop], default=str), flush=True)

results = {
    "meta": {
        "window": "2022-10-03 to 2026-11-06",
        "resets": sorted(set(df["reset"].dt.strftime("%Y-%m-%d"))),
        "n_samples_all": int(len(df)), "n_samples_A_only": int(df["is_A"].sum()),
        "n_test_samples_all": int(len(test_df)), "n_test_samples_A_only": int(len(a_test_df)),
        "features": FEAT_NAMES,
        "labels": LABELS,
        "ic_definition": "mean per-reset Spearman IC (ranks formed within each reset); pooled Spearman also reported",
        "quintile_definition": "per reset, top-quintile minus bottom-quintile mean forward label, averaged across resets; discrete features (<=5 distinct values) use top distinct value minus bottom distinct value; binary features use 1-minus-0",
        "verdict_bar": "|mean per-reset IC| >= 0.05 on test, or |quintile spread| >= 3pp on test",
        "tune_cutoff": "forward window ends <= 2024-12-31; test resets >= 2025-01-02",
    },
    "ic_all_overall": res_all,
    "ic_all_test": res_all_test,
    "ic_A_overall": res_A,
    "ic_A_test": res_A_test,
    "models": models,
    "verdicts": verdicts,
}
json.dump(results, open(f"{OUT}/label_predictability_results.json", "w"), indent=1, default=str)

# ---------------- console summary ----------------
def fmt(v):
    return "n/a" if v is None else f"{v:+.3f}"

for pop, res in (("ALL NAMES — test", res_all_test), ("A-ONLY — test", res_A_test)):
    print(f"\n=== {pop} (mean per-reset IC | pooled IC | quintile spread | pooled Qspread) ===", flush=True)
    for label in LABELS:
        print(f"-- {label} --", flush=True)
        key = "mean_ic" if pop.startswith("ALL") else "pooled_ic"
        rows_sorted = sorted(FEAT_NAMES,
                             key=lambda f: -(abs(res[label][f][key] or 0)))
        for f in rows_sorted:
            d = res[label][f]
            print(f"  {f:16s} IC {fmt(d['mean_ic'])} (t={d['ic_t'] if d['ic_t'] is None else round(d['ic_t'], 2)}, "
                  f"nres={d['ic_n_resets']}) pooled {fmt(d['pooled_ic'])} "
                  f"Q {d['qspread'] if d['qspread'] is None else f'{d['qspread']*100:+.2f}%'} "
                  f"pooledQ {d['pooled_qspread'] if d['pooled_qspread'] is None else f'{d['pooled_qspread']*100:+.2f}%'}", flush=True)

print("\nVERDICTS:", json.dumps(verdicts, default=str, indent=1), flush=True)
