#!/usr/bin/env python3
"""
Test #42 — modelling. Reads ranker_features_{primary,weekly}.csv (built by
ranker_build_features.py) and runs the pre-registered learning-to-rank
comparison EXACTLY as registered:

  * Learners: EXACTLY THREE — LightGBM LambdaRank (primary), ridge-on-ranks,
    random-forest ranker. Compared on the TRAIN window's inner walk-forward
    split (fit 2022-2023, score 2024, first 2024 grid point embargoed).
    Final test score = rank-average of GBM + ridge UNLESS one learner
    beats BOTH others by >= 0.02 inner IC, in which case it alone is used.
    One small GBM hyperparameter set (3 candidates) chosen on the inner
    split only. Ridge/RF hyperparameters fixed a priori (not tuned).
  * Splits: train 2022-2024 / test 2025-2026; first test grid point
    embargoed (dropped) at the boundary; same inside the inner split.
  * Features: cross-sectionally rank-transformed within each prediction
    date (percentile rank among finite values; NaN preserved for GBM,
    median-rank 0.5 imputed for ridge/RF). Regime (Group 5) features are
    NOT rank-transformed (constant within a date); z-scored on train rows.
  * Labels: raw and vol-scaled excess vs SPY; primary arm 20-session at
    resets, secondary arm 5-session at weekly points.
  * Baselines: grade-vote IC on the identical test sample; the #23 bar
    0.109. Kill criterion: the chosen score must beat BOTH.
  * Ablations: full vs without-vol-features; full vs Group-1-only;
    full vs without-Group-7 (identical learner configuration as full).
  * Placebo: labels permuted within each date, identical pipeline
    (including inner selection); test IC must be ~0.
Outputs ranker_results.json + ranker_scores_{primary,weekly}.csv (the
final test scores per date/name, for the conditional portfolio check).
"""
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, rankdata
import lightgbm as lgb
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
RANDOM_STATE = 42
BAR_IC = 0.109

meta = json.load(open(f"{FILES}/ranker_feature_meta.json"))
ALL_FEATURES = meta["features"]
G1_FEATURES = ["fund_score", "tech_score", "value_score", "rot_score", "sent_score",
               "c5eq_conviction", "vote_margin", "analyst_disagreement", "grade_streak",
               "tone_guidance", "tone_demand", "tone_guidance_change", "tone_pricing",
               "tone_freshness"]
VOL_FEATURES = ["risk_pred_vol", "risk_pred_vol_change", "realized_vol_20",
                "realized_vol_60", "realized_vol_252", "vol_of_vol"]
G7_FEATURES = ["si_change", "si_days_to_cover", "si_level", "ins_net_value",
               "ins_txn_count", "ins_buyers", "ins_cluster", "earn_gap_last",
               "earn_drift_since", "subsector_rs_20", "subsector_rs_63",
               "basket_breadth", "liquidity_adv20", "dollar_vol_trend"]
REGIME_PREFIX = "regime_"

GBM_CANDIDATES = [
    dict(n_estimators=300, learning_rate=0.05, num_leaves=15, min_child_samples=40,
         subsample=0.8, colsample_bytree=0.8),
    dict(n_estimators=200, learning_rate=0.05, num_leaves=31, min_child_samples=30,
         subsample=0.9, colsample_bytree=0.7),
    dict(n_estimators=500, learning_rate=0.03, num_leaves=7, min_child_samples=60,
         subsample=0.8, colsample_bytree=0.9),
]

def pct_rank(vals):
    """Percentile rank in (0, 1] among finite values; NaN preserved."""
    out = np.full(len(vals), np.nan)
    ok = np.isfinite(vals)
    if ok.sum() >= 2:
        out[ok] = rankdata(vals[ok], method="average") / ok.sum()
    elif ok.sum() == 1:
        out[ok] = 1.0
    return out

class Transformer:
    """Fits regime z-score stats on train rows; rank transform is per-date
    and stateless."""
    def __init__(self, features):
        self.features = features
        self.regime_cols = [f for f in features if f.startswith(REGIME_PREFIX)]
        self.stats = {}
    def fit(self, df):
        for c in self.regime_cols:
            v = df[c].values.astype(float)
            m = np.nanmean(v) if np.isfinite(v).any() else 0.0
            s = np.nanstd(v) if np.isfinite(v).any() else 1.0
            self.stats[c] = (float(m), float(s) if s > 0 else 1.0)
        return self
    def transform(self, df):
        X = np.full((len(df), len(self.features)), np.nan)
        dates = df["date"].values
        for k, c in enumerate(self.features):
            col = df[c].values.astype(float)
            if c in self.regime_cols:
                m, s = self.stats[c]
                X[:, k] = (col - m) / s
            else:
                out = np.full(len(df), np.nan)
                for d in np.unique(dates):
                    mask = dates == d
                    out[mask] = pct_rank(col[mask])
                X[:, k] = out
        return X
    def impute_vector(self):
        """Per-column imputation for ridge/RF: cross-sectional ranks take
        the median rank 0.5; regime z-scores take 0 (the train mean)."""
        return np.array([0.0 if c in self.regime_cols else 0.5 for c in self.features])

def label_pct(df, label_col):
    y = np.full(len(df), np.nan)
    dates = df["date"].values
    lab = df[label_col].values.astype(float)
    for d in np.unique(dates):
        mask = dates == d
        y[mask] = pct_rank(lab[mask])
    return y

def fit_gbm(X, y_pct, groups, params):
    rel = np.where(np.isfinite(y_pct), np.clip((y_pct * 10).astype(int), 0, 10), 0)
    m = lgb.LGBMRanker(objective="lambdarank", random_state=RANDOM_STATE,
                       n_jobs=2, verbose=-1, **params)
    m.fit(X, rel, group=groups)
    return m

def _impute(X, imp):
    return np.where(np.isfinite(X), X, imp[None, :])

def fit_ridge(X, y_pct, imp):
    m = Ridge(alpha=10.0)
    m.fit(_impute(X, imp), y_pct)
    return m

def fit_rf(X, y_pct, imp):
    m = RandomForestRegressor(n_estimators=400, max_depth=6, min_samples_leaf=20,
                               random_state=RANDOM_STATE, n_jobs=2)
    m.fit(_impute(X, imp), y_pct)
    return m

def predict(model, kind, X, imp):
    if kind == "gbm":
        return model.predict(X)
    return model.predict(_impute(X, imp))

def mean_ic_frame(df, score_col, label_col, min_n=5):
    """Mean per-date Spearman IC + counts. df must carry score_col."""
    ics, dates_used, rows_used = [], [], 0
    for d, g in df.groupby("date"):
        ok = np.isfinite(g[score_col].values) & np.isfinite(g[label_col].values)
        if ok.sum() >= min_n:
            ic, _ = spearmanr(g[score_col].values[ok], g[label_col].values[ok])
            if np.isfinite(ic):
                ics.append(float(ic)); dates_used.append(d); rows_used += int(ok.sum())
    return {"mean_ic": float(np.mean(ics)) if ics else float("nan"),
            "n_dates": len(ics), "n_rows": rows_used,
            "ic_by_date": {str(d): v for d, v in zip(dates_used, ics)}}

def ndcg_at_5(df, score_col, label_col):
    vals = []
    for d, g in df.groupby("date"):
        ok = np.isfinite(g[score_col].values) & np.isfinite(g[label_col].values)
        if ok.sum() < 5:
            continue
        gg = g[ok]
        rel = np.clip((pct_rank(gg[label_col].values) * 10).astype(int), 0, 10)
        order = np.argsort(-gg[score_col].values)[:5]
        dcg = float(np.sum(rel[order] / np.log2(np.arange(2, 2 + len(order)))))
        ideal = np.sort(rel)[::-1][:5]
        idcg = float(np.sum(ideal / np.log2(np.arange(2, 2 + len(ideal)))))
        if idcg > 0:
            vals.append(dcg / idcg)
    return float(np.mean(vals)) if vals else float("nan"), len(vals)

def quintile_spread(df, score_col, label_col):
    spreads, mono_top = [], 0
    for d, g in df.groupby("date"):
        ok = np.isfinite(g[score_col].values) & np.isfinite(g[label_col].values)
        if ok.sum() < 10:
            continue
        gg = g[ok]
        q = pd.qcut(gg[score_col].values, 5, labels=False, duplicates="drop")
        if len(np.unique(q)) < 5:
            continue
        means = [gg[label_col].values[q == k].mean() for k in range(5)]
        spreads.append(float(means[-1] - means[0]))
        if means[-1] > means[0]:
            mono_top += 1
    return {"mean_spread": float(np.mean(spreads)) if spreads else float("nan"),
            "n_dates": len(spreads),
            "frac_top_gt_bottom": float(mono_top / len(spreads)) if spreads else float("nan")}

def within_a_pick(df, score_col, label_col):
    diffs, n = [], 0
    ranker_labels, conv_labels = [], []
    for d, g in df.groupby("date"):
        a = g[g["is_A"] & np.isfinite(g[label_col].values) & np.isfinite(g[score_col].values)]
        if len(a) < 2:
            continue
        r_pick = a.loc[a[score_col].idxmax(), label_col]
        c_pick = a.loc[a["c5eq_conviction"].idxmax(), label_col]
        diffs.append(float(r_pick - c_pick)); n += 1
        ranker_labels.append(float(r_pick)); conv_labels.append(float(c_pick))
    return {"mean_diff": float(np.mean(diffs)) if diffs else float("nan"),
            "n_dates": n,
            "ranker_pick_mean_label": float(np.mean(ranker_labels)) if ranker_labels else float("nan"),
            "conviction_pick_mean_label": float(np.mean(conv_labels)) if conv_labels else float("nan")}

def run_config(df_all, features, label_col, permute=False, seed=0):
    """Full registered pipeline for one (arm df, feature set, label).
    Returns dict with inner ICs, chosen rule, gbm params, test metrics,
    and the test-frame with scores attached (for the full config)."""
    df = df_all.copy()
    if permute:
        rng = np.random.default_rng(seed)
        lab = df[label_col].values.copy()
        dates = df["date"].values
        for d in np.unique(dates):
            mask = np.where(dates == d)[0]
            vals = lab[mask]
            ok = np.isfinite(vals)
            if ok.sum() > 1:
                vals[ok] = rng.permutation(vals[ok])
            lab[mask] = vals
        df[label_col] = lab
    dates_sorted = sorted(df["date"].unique())
    train_dates = [d for d in dates_sorted if d <= "2024-12-31"]
    test_dates_all = [d for d in dates_sorted if d > "2024-12-31"]
    inner_train_dates = [d for d in train_dates if d <= "2023-12-31"]
    inner_test_dates = [d for d in train_dates if d > "2023-12-31"][1:]  # embargo 1
    test_dates = test_dates_all[1:]  # embargo 1 at the train/test boundary
    tr_in = df[df["date"].isin(inner_train_dates)]
    te_in = df[df["date"].isin(inner_test_dates)]
    tr = df[df["date"].isin(train_dates)]
    te = df[df["date"].isin(test_dates)].copy()

    # ---- inner split: GBM param search + learner comparison ----
    tfr = Transformer(features).fit(tr_in)
    X_in_tr = tfr.transform(tr_in); X_in_te = tfr.transform(te_in)
    y_in_tr = label_pct(tr_in, label_col); y_in_te = label_pct(te_in, label_col)
    ok_tr = np.isfinite(y_in_tr)
    # group sizes for GBM: valid-label rows per date, dates in order
    def group_sizes(frame, y):
        gs, keep = [], []
        pos = {idx: k for k, idx in enumerate(frame.index.values)}
        for d, g in frame.groupby("date"):
            idxs = g.index.values
            valid = [i for i in idxs if np.isfinite(y[pos[i]])]
            gs.append(len(valid)); keep.extend(valid)
        return gs, keep
    gs_in, keep_in = group_sizes(tr_in, y_in_tr)
    Xg = X_in_tr[[list(tr_in.index.values).index(i) for i in keep_in]]
    yg = y_in_tr[[list(tr_in.index.values).index(i) for i in keep_in]]
    inner_scores = {}
    best_params, best_gbm_ic = None, -2
    te_in_scores = {}
    for pi, params in enumerate(GBM_CANDIDATES):
        m = fit_gbm(Xg, yg, gs_in, params)
        pred = pd.Series(m.predict(X_in_te), index=te_in.index)
        tmp = te_in.assign(_s=pred.values)
        ic = mean_ic_frame(tmp, "_s", label_col)["mean_ic"]
        if ic > best_gbm_ic:
            best_gbm_ic, best_params = ic, params
        if pi == 0:
            pass
        te_in_scores[f"gbm_p{pi}"] = ic
    m_gbm_in = fit_gbm(Xg, yg, gs_in, best_params)
    pred_gbm_in = pd.Series(m_gbm_in.predict(X_in_te), index=te_in.index)
    inner_gbm = mean_ic_frame(te_in.assign(_s=pred_gbm_in.values), "_s", label_col)["mean_ic"]
    m_ridge_in = fit_ridge(X_in_tr[ok_tr], y_in_tr[ok_tr], tfr.impute_vector())
    pred_ridge_in = pd.Series(predict(m_ridge_in, "ridge", X_in_te, tfr.impute_vector()), index=te_in.index)
    inner_ridge = mean_ic_frame(te_in.assign(_s=pred_ridge_in.values), "_s", label_col)["mean_ic"]
    m_rf_in = fit_rf(X_in_tr[ok_tr], y_in_tr[ok_tr], tfr.impute_vector())
    pred_rf_in = pd.Series(predict(m_rf_in, "rf", X_in_te, tfr.impute_vector()), index=te_in.index)
    inner_rf = mean_ic_frame(te_in.assign(_s=pred_rf_in.values), "_s", label_col)["mean_ic"]
    inner = {"gbm": float(inner_gbm), "ridge": float(inner_ridge), "rf": float(inner_rf)}
    # selection rule
    best_name = max(inner, key=inner.get)
    others = [v for k, v in inner.items() if k != best_name]
    if inner[best_name] - max(others) >= 0.02:
        rule = f"single:{best_name}"
    else:
        rule = "rankavg:gbm+ridge"
    # ---- final fit on full train window, predict test ----
    tfr2 = Transformer(features).fit(tr)
    X_tr = tfr2.transform(tr); X_te = tfr2.transform(te)
    y_tr = label_pct(tr, label_col)
    ok_tr2 = np.isfinite(y_tr)
    gs_tr, keep_tr = group_sizes(tr, y_tr)
    pos_tr = {idx: k for k, idx in enumerate(tr.index.values)}
    rows_tr = [pos_tr[i] for i in keep_tr]
    m_gbm = fit_gbm(X_tr[rows_tr], y_tr[rows_tr], gs_tr, best_params)
    s_gbm = m_gbm.predict(X_te)
    m_ridge = fit_ridge(X_tr[ok_tr2], y_tr[ok_tr2], tfr2.impute_vector())
    s_ridge = predict(m_ridge, "ridge", X_te, tfr2.impute_vector())
    m_rf = fit_rf(X_tr[ok_tr2], y_tr[ok_tr2], tfr2.impute_vector())
    s_rf = predict(m_rf, "rf", X_te, tfr2.impute_vector())
    te = te.assign(_gbm=s_gbm, _ridge=s_ridge, _rf=s_rf)
    # rank-average within date
    def rankavg(frame, cols):
        out = np.full(len(frame), np.nan)
        dates = frame["date"].values
        for d in np.unique(dates):
            mask = dates == d
            parts = []
            for c in cols:
                parts.append(pct_rank(frame[c].values[mask].astype(float)))
            out[mask] = np.nanmean(np.stack(parts), axis=0)
        return out
    if rule == "rankavg:gbm+ridge":
        te["_final"] = rankavg(te, ["_gbm", "_ridge"])
    else:
        te["_final"] = te[{"gbm": "_gbm", "ridge": "_ridge", "rf": "_rf"}[best_name]].values
    res = {"inner_ic": inner, "gbm_param_candidates_ic": {f"p{k}": float(v) for k, v in te_in_scores.items()},
           "gbm_best_params": best_params, "selection_rule": rule,
           "n_train_dates": len(train_dates), "n_test_dates_scored": len(test_dates),
           "test": mean_ic_frame(te, "_final", label_col),
           "test_learner_ics": {k: mean_ic_frame(te, c, label_col)["mean_ic"]
                                for k, c in (("gbm", "_gbm"), ("ridge", "_ridge"), ("rf", "_rf"))},
           "baseline_votes": mean_ic_frame(te, "votes", label_col),
           "ndcg5": ndcg_at_5(te, "_final", label_col),
           "quintile": quintile_spread(te, "_final", label_col),
           "within_a": within_a_pick(te, "_final", label_col),
           "_te": te}
    return res

def main():
    results = {"bar_ic": BAR_IC, "arms": {}}
    score_frames = {}
    for arm, fname, labels in (("primary", "ranker_features_primary.csv",
                                (("raw20", "label_raw20"), ("volscaled20", "label_volscaled20"))),
                               ("weekly", "ranker_features_weekly.csv",
                                (("raw5", "label_raw5"), ("volscaled5", "label_volscaled5")))):
        df = pd.read_csv(f"{FILES}/{fname}")
        feats_present = [f for f in ALL_FEATURES if f in df.columns]
        configs = {
            "full": feats_present,
            "no_vol": [f for f in feats_present if f not in VOL_FEATURES],
            "g1_only": [f for f in feats_present if f in G1_FEATURES],
            "no_g7": [f for f in feats_present if f not in G7_FEATURES],
        }
        results["arms"][arm] = {"features_present": feats_present, "labels": {}}
        for lab_name, lab_col in labels:
            results["arms"][arm]["labels"][lab_name] = {}
            chosen = None
            for cfg_name, feats in configs.items():
                r = run_config(df, feats, lab_col)
                te = r.pop("_te")
                results["arms"][arm]["labels"][lab_name][cfg_name] = r
                print(f"[{arm}/{lab_name}/{cfg_name}] inner={r['inner_ic']} rule={r['selection_rule']} "
                      f"testIC={r['test']['mean_ic']:.4f} (n={r['test']['n_dates']}) "
                      f"votesIC={r['baseline_votes']['mean_ic']:.4f}", flush=True)
                if cfg_name == "full":
                    score_frames[(arm, lab_name)] = te[["date", "ticker", "grade", "votes",
                                                        "c5eq_conviction", "is_A", "_gbm", "_ridge",
                                                        "_rf", "_final", lab_col]]
            # placebo on the full config
            rp = run_config(df, configs["full"], lab_col, permute=True, seed=42)
            rp.pop("_te")
            results["arms"][arm]["labels"][lab_name]["placebo_full"] = rp
            print(f"[{arm}/{lab_name}/placebo] testIC={rp['test']['mean_ic']:.4f}", flush=True)
    for (arm, lab_name), te in score_frames.items():
        te.to_csv(f"{FILES}/ranker_scores_{arm}_{lab_name}.csv", index=False)
    json.dump(results, open(f"{FILES}/ranker_results.json", "w"), indent=1, default=str)
    print("DONE", flush=True)

if __name__ == "__main__":
    main()
