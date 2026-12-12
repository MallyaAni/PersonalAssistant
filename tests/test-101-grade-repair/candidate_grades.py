#!/usr/bin/env python3
"""
Test #101 — candidate repair module. RESEARCH ONLY, nothing live reads this.

Diagnosis (from #100 + the #101 pre-registration diagnostics in diagnose.py):
the grade fails its reliability bar because it is used outside its domain of
validity. The repair uses the grade only where it has demonstrated predictive
power, at its own horizon, in its own units:

1. Technical analyst removed (same as #100 CAND): stance neutralised,
   conviction zeroed, weight 0.0, leaves the veto set; soft veto over
   (fundamental, sentiment, value). The technical analyst is anti-predictive
   in BOTH regimes (FM h20: -0.0253 brake-on, -0.0111 brake-off, t -2.33).
2. Selection by conviction rank, not letter buckets: pool = top 10 eligible
   names by candidate conviction at close t, conviction > 0 required. Kills
   the B-vs-C mis-ordering (no buckets) and uses the continuous signal
   (IC t ~ 3.0; FM conviction coefficient positive and significant in BOTH
   regimes: brake-on +0.0244 t +2.35, brake-off +0.0072 t +2.76).
3. Group-validity gate: Builders OUT (IREN, CRWV, NBIS, APLD, CIFR, WULF,
   CORZ, COHR) — the grade anti-predicts there in both regimes on the sim's
   invested (brake-off) days (-2.42% brake-on, -5.34% brake-off; neoclouds
   -8.55% brake-off). Eligible = Memory, Chips, Other (43 names).
4. Regime: NO activation gate. Diagnostics show a brake-on-only gate would
   discard P3's +3.81% brake-off edge (t +1.93); the regime repair is in the
   signal itself (conviction is regime-robust). The sim's brake is unchanged.

`candidate_grades` / `candidate_conviction` are the repaired grade (letters +
conviction, technical removed). `candidate_pool_matrix` is the selection rule.
"""
import sys

import numpy as np

sys.path.insert(0, "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files")
sys.path.insert(0, "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading")
sys.path.insert(0, "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/test-100-grade-fix")

import importlib.util

# Load the #100 module by explicit file path under a distinct name.
# (A plain `import candidate_grades` here would resolve to THIS file — it is
# the test-101 module — and recurse. The distinct name is load-bearing.)
_spec = importlib.util.spec_from_file_location(
    "cand100_grades",
    "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/test-100-grade-fix/candidate_grades.py")
cand100 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cand100)

BUILDERS = ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"]
ETF_POOL_EXCLUDE = {"QQQ", "SCHD", "XLE"}
POOL_K = 10


def candidate_grades(st5, cv5):
    """The repaired grade: #100's technical-removed grade (soft veto over
    fundamental, sentiment, value). Returns (grades, votes, conviction,
    weights) exactly as grade_stances_gen does."""
    return cand100.candidate_grades(st5, cv5)


def current_grades(st5, cv5):
    """The live rule (soft veto, all five analysts) for the paired baseline."""
    return cand100.current_grades(st5, cv5)


def hard_veto_grades(st5, cv5):
    """Pre-Dec-9 rule, harness-validation control only."""
    return cand100.hard_veto_grades(st5, cv5)


def eligible_mask(pool_names):
    """True for pool names inside the grade's valid domain: everything
    except the Builders group (all neoclouds + COHR)."""
    return np.array([t not in BUILDERS for t in pool_names], dtype=bool)


def candidate_pool_matrix(conv_cand, pool_names, valid_mask, K=POOL_K):
    """Pool membership (T x N_pool) for the repair: top K eligible names by
    candidate conviction at each close, conviction > 0 required. The
    conviction > 0 floor never binds at K <= 12 on this panel (diagnostics)
    but is part of the frozen rule: never hold a name the grade scores
    below its cross-sectional centre."""
    T = conv_cand.shape[0]
    pool = np.zeros((T, len(pool_names)), dtype=bool)
    for i in range(T):
        row = conv_cand[i].copy()
        row[~valid_mask] = -np.inf
        order = np.argsort(-row)
        top = [k for k in order[:K]
               if np.isfinite(row[k]) and row[k] > 0]
        pool[i, top] = True
    return pool


def letter_pool_matrix(g_mat, conv_arm, K_guard=20):
    """Pool membership for the #93/#100-style arms: A/A+ names at close t,
    top-K_guard by that arm's conviction when the A/A+ set is larger.
    Byte-identical logic to #100's simulate() pool construction."""
    T = g_mat.shape[0]
    pool = np.zeros_like(g_mat, dtype=bool)
    for i in range(T):
        idx = np.where(g_mat[i] >= 2)[0]
        if len(idx) > K_guard:
            order = idx[np.argsort(-conv_arm[i, idx])]
            idx = order[:K_guard]
        pool[i, idx] = True
    return pool
