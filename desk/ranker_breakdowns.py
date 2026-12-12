#!/usr/bin/env python3
"""
Test #42 — reporting breakdowns + feature-label diagnostic.
Reads ranker_scores_{primary,weekly}_*.csv (final test scores from
ranker_model.py) and the feature CSVs. Produces ranker_breakdowns.json:

  * Test IC breakdowns of the final score (reporting only, per the
    registration): by liquidity third (adv20 terciles over test rows),
    by sub-sector, by regime state (QQQ vs its 200-day; VIX tercile of
    test dates).
  * Feature-label correlation diagnostic on the TRAIN WINDOW ONLY
    (primary arm, raw 20-session label): per-feature mean per-date
    Spearman IC, plus the same within liquidity thirds and sub-sectors.
    Known-signal features' signs are checked here against the desk's
    priors (analyst scores / momentum / RS positive).
"""
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
meta = json.load(open(f"{FILES}/ranker_feature_meta.json"))
FEATURES = meta["features"]

def ic_subset(df, score_col, label_col, mask_series=None, min_n=5):
    ics = []
    for d, g in df.groupby("date"):
        if mask_series is not None:
            g = g[mask_series.loc[g.index]]
        s = g[score_col].values.astype(float); y = g[label_col].values.astype(float)
        ok = np.isfinite(s) & np.isfinite(y)
        if ok.sum() >= min_n:
            ic, _ = spearmanr(s[ok], y[ok])
            if np.isfinite(ic):
                ics.append(float(ic))
    return {"mean_ic": float(np.mean(ics)) if ics else float("nan"), "n_dates": len(ics)}

def main():
    out = {"breakdowns": {}, "diagnostic_train": {}}
    prim = pd.read_csv(f"{FILES}/ranker_features_primary.csv")
    for lab_name, lab_col in (("raw20", "label_raw20"), ("volscaled20", "label_volscaled20")):
        sc = pd.read_csv(f"{FILES}/ranker_scores_primary_{lab_name}.csv")
        m = prim.merge(sc[["date", "ticker", "_final"]], on=["date", "ticker"], how="inner")
        bd = {}
        # liquidity thirds (terciles of adv20 across pooled test rows)
        qs = m["adv20"].quantile([1 / 3, 2 / 3]).values
        for name, mask in (("low", m["adv20"] <= qs[0]),
                           ("mid", (m["adv20"] > qs[0]) & (m["adv20"] <= qs[1])),
                           ("high", m["adv20"] > qs[1])):
            bd[f"liquidity_{name}"] = ic_subset(m, "_final", lab_col, mask)
        for gname, g in m.groupby("subsector"):
            if g["ticker"].nunique() >= 5:
                bd[f"subsector_{gname}"] = ic_subset(m, "_final", lab_col,
                                                     m["subsector"] == gname)
        # regime splits are by DATE, so compute on date subsets directly
        def ic_dates(frame):
            ics = []
            for d, g in frame.groupby("date"):
                s = g["_final"].values.astype(float); y = g[lab_col].values.astype(float)
                ok = np.isfinite(s) & np.isfinite(y)
                if ok.sum() >= 5:
                    ic, _ = spearmanr(s[ok], y[ok])
                    if np.isfinite(ic):
                        ics.append(float(ic))
            return {"mean_ic": float(np.mean(ics)) if ics else float("nan"), "n_dates": len(ics)}
        bd["regime_qqq_above_200"] = ic_dates(m[m["qqq_above_200"] == True])
        bd["regime_qqq_below_200"] = ic_dates(m[m["qqq_above_200"] == False])
        vix_by_date = m.groupby("date")["vix_level"].first()
        tq = vix_by_date.quantile([1 / 3, 2 / 3]).values
        for name, dmask in (("vix_low", vix_by_date <= tq[0]),
                            ("vix_mid", (vix_by_date > tq[0]) & (vix_by_date <= tq[1])),
                            ("vix_high", vix_by_date > tq[1])):
            bd[f"regime_{name}"] = ic_dates(m[m["date"].isin(vix_by_date[dmask].index)])
        out["breakdowns"][lab_name] = bd
    # ---- feature-label diagnostic, TRAIN window only (primary, raw20) ----
    train = prim[prim["date"] <= "2024-12-31"]
    lab = "label_raw20"
    diag = {}
    qs = train["adv20"].quantile([1 / 3, 2 / 3]).values
    liq_masks = {"low": train["adv20"] <= qs[0],
                 "mid": (train["adv20"] > qs[0]) & (train["adv20"] <= qs[1]),
                 "high": train["adv20"] > qs[1]}
    for f in FEATURES:
        if f not in train.columns:
            continue
        d = {"all": ic_subset(train, f, lab)}
        for name, mask in liq_masks.items():
            d[f"liq_{name}"] = ic_subset(train, f, lab, mask)
        for gname in sorted(train["subsector"].unique()):
            if train[train["subsector"] == gname]["ticker"].nunique() >= 5:
                d[f"sub_{gname}"] = ic_subset(train, f, lab, train["subsector"] == gname)
        diag[f] = d
    out["diagnostic_train"] = diag
    json.dump(out, open(f"{FILES}/ranker_breakdowns.json", "w"), indent=1, default=str)
    top = sorted(diag.items(), key=lambda kv: -(kv[1]["all"]["mean_ic"] if np.isfinite(kv[1]["all"]["mean_ic"]) else -9))
    print("diagnostic (train, raw20) — top 12 by feature IC:")
    for k, v in top[:12]:
        print(f"  {k:28s} {v['all']['mean_ic']:+.3f} (n_dates={v['all']['n_dates']})")
    print("bottom 8:")
    for k, v in top[-8:]:
        print(f"  {k:28s} {v['all']['mean_ic']:+.3f}")
    print("DONE", flush=True)

if __name__ == "__main__":
    main()
