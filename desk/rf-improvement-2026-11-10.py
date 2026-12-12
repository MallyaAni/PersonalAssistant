#!/usr/bin/env python3
"""
Test #43 — tuned random forest on the #42 ranker problem.
Pre-registered in experiment-register.md (2026-11-10, BEFORE running) at
Ani's direction ("why did the random forest fail? make it better").

Design (exactly as registered):
  * Data: #42's frozen primary panel (ranker_features_primary.csv) reused
    as-is; #41 tone layer frozen inside it. Primary arm only, raw20 label
    primary, vol-scaled20 secondary readout only.
  * Pipeline IDENTICAL to #42 — this script imports ranker_model.py and
    reuses its Transformer / label_pct / mean_ic_frame / G1_FEATURES and
    its split definitions verbatim.
  * Arms: A = G1 (14, ranker_model.G1_FEATURES); B = G1 + G2 risk (21);
    C = full 86 (ranker_feature_meta features).
  * Tuning: pre-declared grid depth {4,6,8,None} x min_leaf {10,20,50} x
    max_features {0.1,0.3,0.5,1.0}, 800 trees, selected by INNER IC only
    (fit <=2023, score 2024 embargoed), independently per arm. Ties break
    toward the more regularized config.
  * Control: #42's fixed RF (400 trees, depth 6, min leaf 20,
    max_features 1.0) per arm; on Arm C it must reproduce #42's published
    RF inner 0.0785 / test 0.0298 (raw20) and votes test 0.0864, else the
    run stops for diagnosis.
  * CONTAMINATION DISCLOSURE: the 2025-26 test window motivated this
    follow-up; its ICs are a labelled REFERENCE, not a holdout verdict.
    Decision metric = inner IC vs the grade vote's inner IC (same dates).
  * Bars (both required): (i) best arm's selected inner IC > votes inner
    IC; (ii) that arm's reference test IC >= 0.060. Else FAIL, ranker
    line stays closed. Nothing goes live either way.
Outputs rf_improvement_results.json.
"""
import json
import time
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import ranker_model as rm

FILES = rm.FILES
RS = 42

meta = json.load(open(f"{FILES}/ranker_feature_meta.json"))
ALL_FEATURES = meta["features"]
G1 = list(rm.G1_FEATURES)  # 14, incl. c5eq_conviction (panel column)
G2 = ["risk_pred_vol", "risk_p_mdd15", "risk_pred_vol_change", "realized_vol_20",
      "realized_vol_60", "realized_vol_252", "vol_of_vol"]
assert len(G1) == 14, len(G1)
assert len(G2) == 7 and all(f in ALL_FEATURES for f in G2), G2
ARMS = {"A_g1": G1, "B_g1_g2": G1 + G2, "C_full": list(ALL_FEATURES)}

GRID = [dict(max_depth=d, min_samples_leaf=ml, max_features=mf)
        for d in (4, 6, 8, None) for ml in (10, 20, 50)
        for mf in (0.1, 0.3, 0.5, 1.0)]
CONTROL_PARAMS = dict(max_depth=6, min_samples_leaf=20, max_features=1.0)
CONTROL_TREES = 400
GRID_TREES = 800
DEPTH_KEY = {4: 0, 6: 1, 8: 2, None: 3}


def fit_rf(X, y, imp, params, n_estimators):
    m = RandomForestRegressor(n_estimators=n_estimators, random_state=RS,
                              n_jobs=2, **params)
    Ximp = np.where(np.isfinite(X), X, imp[None, :])
    ok = np.isfinite(y)
    m.fit(Ximp[ok], y[ok])
    return m


def pred(m, X, imp):
    return m.predict(np.where(np.isfinite(X), X, imp[None, :]))


def ic_of(frame, predictions, label_col):
    return rm.mean_ic_frame(frame.assign(_s=np.asarray(predictions)),
                            "_s", label_col)


def sel_key(entry):
    p = entry["params"]
    return (entry["inner_ic"], p["min_samples_leaf"],
            -DEPTH_KEY[p["max_depth"]], -p["max_features"])


def main():
    t0 = time.time()
    df = pd.read_csv(f"{FILES}/ranker_features_primary.csv")
    dates_sorted = sorted(df["date"].unique())
    train_dates = [d for d in dates_sorted if d <= "2024-12-31"]
    test_dates = [d for d in dates_sorted if d > "2024-12-31"][1:]
    inner_train_dates = [d for d in train_dates if d <= "2023-12-31"]
    inner_test_dates = [d for d in train_dates if d > "2023-12-31"][1:]
    tr_in = df[df["date"].isin(inner_train_dates)]
    te_in = df[df["date"].isin(inner_test_dates)]
    tr = df[df["date"].isin(train_dates)]
    te = df[df["date"].isin(test_dates)].copy()
    print(f"dates: train {len(train_dates)} | inner fit {len(inner_train_dates)} "
          f"| inner score {len(inner_test_dates)} | test scored {len(test_dates)}",
          flush=True)

    votes = {
        "inner_raw20": rm.mean_ic_frame(te_in, "votes", "label_raw20"),
        "test_raw20": rm.mean_ic_frame(te, "votes", "label_raw20"),
        "test_volscaled20": rm.mean_ic_frame(te, "votes", "label_volscaled20"),
    }
    print(f"votes: inner {votes['inner_raw20']['mean_ic']:.4f} "
          f"(n={votes['inner_raw20']['n_dates']}) | test raw "
          f"{votes['test_raw20']['mean_ic']:.4f} | test volscaled "
          f"{votes['test_volscaled20']['mean_ic']:.4f}", flush=True)

    # ---------- fidelity check: Arm C control must reproduce #42 ----------
    tfrF = rm.Transformer(ALL_FEATURES).fit(tr_in)
    Xf_in, Xf_inte = tfrF.transform(tr_in), tfrF.transform(te_in)
    impF = tfrF.impute_vector()
    yf_in = rm.label_pct(tr_in, "label_raw20")
    mF = fit_rf(Xf_in, yf_in, impF, CONTROL_PARAMS, CONTROL_TREES)
    fid_inner = ic_of(te_in, pred(mF, Xf_inte, impF), "label_raw20")["mean_ic"]
    tfrF2 = rm.Transformer(ALL_FEATURES).fit(tr)
    Xf_tr, Xf_te = tfrF2.transform(tr), tfrF2.transform(te)
    impF2 = tfrF2.impute_vector()
    yf_tr = rm.label_pct(tr, "label_raw20")
    mF2 = fit_rf(Xf_tr, yf_tr, impF2, CONTROL_PARAMS, CONTROL_TREES)
    fid_test = ic_of(te, pred(mF2, Xf_te, impF2), "label_raw20")["mean_ic"]
    fidelity = {"controlC_inner": fid_inner, "expected_inner": 0.0785,
                "controlC_test": fid_test, "expected_test": 0.0298,
                "votes_test": votes["test_raw20"]["mean_ic"],
                "expected_votes_test": 0.0864}
    fidelity["pass"] = bool(abs(fid_inner - 0.0785) < 0.002
                            and abs(fid_test - 0.0298) < 0.002
                            and abs(votes["test_raw20"]["mean_ic"] - 0.0864) < 0.002)
    print(f"FIDELITY: control-C inner {fid_inner:.4f} (exp 0.0785) | test "
          f"{fid_test:.4f} (exp 0.0298) | votes test "
          f"{votes['test_raw20']['mean_ic']:.4f} (exp 0.0864) -> "
          f"{'PASS' if fidelity['pass'] else 'FAIL'}", flush=True)
    if not fidelity["pass"]:
        raise SystemExit("Pipeline fidelity check FAILED — stop for diagnosis "
                         "(per the #43 registration).")

    results = {"test": 43, "registration": "experiment-register.md #43 (2026-11-10)",
               "contamination_disclosure": "Test window (2025-26) motivated this "
               "follow-up via #42's known results; test ICs are a labelled "
               "REFERENCE, not a holdout verdict. Decision metric is inner-only.",
               "splits": {"n_train_dates": len(train_dates),
                          "n_inner_fit_dates": len(inner_train_dates),
                          "n_inner_score_dates": len(inner_test_dates),
                          "n_test_scored_dates": len(test_dates)},
               "votes": votes, "fidelity": fidelity, "arms": {}}

    for arm, feats in ARMS.items():
        print(f"\n=== ARM {arm} ({len(feats)} features) ===", flush=True)
        # ---- inner phase: grid selection + control ----
        tfr = rm.Transformer(feats).fit(tr_in)
        X_in_tr, X_in_te = tfr.transform(tr_in), tfr.transform(te_in)
        imp = tfr.impute_vector()
        y_in = rm.label_pct(tr_in, "label_raw20")
        grid = []
        for p in GRID:
            m = fit_rf(X_in_tr, y_in, imp, p, GRID_TREES)
            r = ic_of(te_in, pred(m, X_in_te, imp), "label_raw20")
            grid.append({"params": dict(p),
                         "inner_ic": r["mean_ic"], "n_dates": r["n_dates"],
                         "n_rows": r["n_rows"]})
        best = max(grid, key=lambda e: (e["inner_ic"],
                                        e["params"]["min_samples_leaf"],
                                        -DEPTH_KEY[e["params"]["max_depth"]],
                                        -e["params"]["max_features"]))
        sel = dict(best["params"])
        mc_in = fit_rf(X_in_tr, y_in, imp, CONTROL_PARAMS, CONTROL_TREES)
        ctrl_inner = ic_of(te_in, pred(mc_in, X_in_te, imp), "label_raw20")
        # ---- final phase: fit on full train window ----
        tfr2 = rm.Transformer(feats).fit(tr)
        X_tr, X_te = tfr2.transform(tr), tfr2.transform(te)
        imp2 = tfr2.impute_vector()
        y_tr = rm.label_pct(tr, "label_raw20")
        m_sel = fit_rf(X_tr, y_tr, imp2, sel, GRID_TREES)
        sel_test = ic_of(te, pred(m_sel, X_te, imp2), "label_raw20")
        sel_train = ic_of(tr, pred(m_sel, X_tr, imp2), "label_raw20")
        mc_tr = fit_rf(X_tr, y_tr, imp2, CONTROL_PARAMS, CONTROL_TREES)
        ctrl_test = ic_of(te, pred(mc_tr, X_te, imp2), "label_raw20")
        # ---- vol-scaled readout: selected config refit on vol-scaled labels
        yv_tr = rm.label_pct(tr, "label_volscaled20")
        mv_tr = fit_rf(X_tr, yv_tr, imp2, sel, GRID_TREES)
        vs_test = ic_of(te, pred(mv_tr, X_te, imp2), "label_volscaled20")
        yv_in = rm.label_pct(tr_in, "label_volscaled20")
        mv_in = fit_rf(X_in_tr, yv_in, imp, sel, GRID_TREES)
        vs_inner = ic_of(te_in, pred(mv_in, X_in_te, imp), "label_volscaled20")
        top5 = sorted(grid, key=lambda e: -e["inner_ic"])[:5]
        results["arms"][arm] = {
            "n_features": len(feats), "features": feats,
            "control": {"params": CONTROL_PARAMS, "n_estimators": CONTROL_TREES,
                        "inner": ctrl_inner, "test": ctrl_test},
            "selected": {"params": sel, "n_estimators": GRID_TREES,
                         "inner": {"mean_ic": best["inner_ic"],
                                   "n_dates": best["n_dates"],
                                   "n_rows": best["n_rows"]},
                         "train_insample": sel_train, "test": sel_test},
            "volscaled_readout": {"inner": vs_inner, "test": vs_test},
            "grid_top5": top5, "grid_all": grid}
        print(f"[{arm}] control inner {ctrl_inner['mean_ic']:.4f} / test "
              f"{ctrl_test['mean_ic']:.4f} | selected {sel} inner "
              f"{best['inner_ic']:.4f} | train(in-sample) "
              f"{sel_train['mean_ic']:.4f} | TEST(ref) {sel_test['mean_ic']:.4f} "
              f"| volscaled TEST(ref) {vs_test['mean_ic']:.4f}", flush=True)

    # ---------- verdict against the registered bars ----------
    best_arm = max(results["arms"],
                   key=lambda a: results["arms"][a]["selected"]["inner"]["mean_ic"])
    b = results["arms"][best_arm]
    bar_i = b["selected"]["inner"]["mean_ic"] > votes["inner_raw20"]["mean_ic"]
    bar_ii = b["selected"]["test"]["mean_ic"] >= 0.060
    results["verdict"] = {
        "best_arm_by_inner": best_arm,
        "best_inner_ic": b["selected"]["inner"]["mean_ic"],
        "votes_inner_ic": votes["inner_raw20"]["mean_ic"],
        "bar_i_inner_beats_votes": bool(bar_i),
        "best_reference_test_ic": b["selected"]["test"]["mean_ic"],
        "bar_ii_reference_test_ge_0.060": bool(bar_ii),
        "verdict": "PASS — genuine improvement (earns a forward-confirmation proposal only)"
                   if (bar_i and bar_ii) else
                   "FAIL — ranker line stays closed"}
    print(f"\nVERDICT: best arm {best_arm} inner "
          f"{b['selected']['inner']['mean_ic']:.4f} vs votes inner "
          f"{votes['inner_raw20']['mean_ic']:.4f} -> bar(i) {'PASS' if bar_i else 'FAIL'}"
          f" | reference test {b['selected']['test']['mean_ic']:.4f} vs 0.060 -> "
          f"bar(ii) {'PASS' if bar_ii else 'FAIL'} => {results['verdict']['verdict']}",
          flush=True)
    results["runtime_secs"] = round(time.time() - t0, 1)
    json.dump(results, open(f"{FILES}/rf_improvement_results.json", "w"),
              indent=1, default=str)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
