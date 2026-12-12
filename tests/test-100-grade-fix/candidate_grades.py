#!/usr/bin/env python3
"""
Test #100 — candidate fix module. RESEARCH ONLY, nothing live reads this file.

Diagnosis (from the Part 1/2 audit): the TECHNICAL analyst is the weakest
component of the C5-V3 grade — the only analyst whose stance is
anti-predictive. At 20 sessions: technical +1 names return +1.44% vs -1 names
+2.26% (inverted ordering); technical-conviction IC -0.003 (pooled) / +0.01
per-date t; Fama-MacBeth coefficient -0.0078 (t -1.82) on stances alone and
-0.0121 (t -2.64) controlling for total conviction. Every other analyst is
neutral-to-positive (sentiment FM +0.0100, t +2.83; value IC +0.065, per-date
t +2.48). The technical analyst also drives the Dec 8 SNDK lone-flip pathology
(A+ -> B on a single 0 -> -1 flip while conviction barely moved).

THE FIX (one change only): remove the technical analyst from the grade.
Its stance is neutralised (0), its conviction zeroed, its weight set to 0.0,
and it leaves the veto set. Every other weight, threshold, and rule is
byte-identical to the live rule (soft veto, value weight 3, rotation 0.5).
The `both_bullish` A-path (fundamental AND technical bullish) closes as a
consequence — it is a technical-analyst contribution. The vote scale is
unchanged: analyst_weights normalises the remaining weights so an all-bullish
vote still sums to 4.5.

`candidate_grades` is the proposal. `inverted_grades` is a DIAGNOSTIC arm
only (does the negative coefficient mean the signal is exactly backwards?) —
it is NOT the proposal; dropping a no-signal analyst is defensible, inverting
one bets the backwards relationship persists.
"""
import sys

import numpy as np

sys.path.insert(0, "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files")
sys.path.insert(0, "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading")

import completed_grades as cg  # noqa: E402

ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}


def _neutralise_technical(st5, cv5):
    st = dict(st5)
    cv = dict(cv5)
    st["technical"] = np.zeros_like(st5["technical"])
    cv["technical"] = np.zeros_like(cv5["technical"])
    w = dict(cg.V3_W)
    w["technical"] = 0.0
    return st, cv, w


def candidate_grades(st5, cv5):
    """C5-V3 minus the technical analyst; soft veto over the remaining
    veto set (fundamental, sentiment, value). Returns (grades, votes,
    conviction, weights) exactly as grade_stances_gen does."""
    st, cv, w = _neutralise_technical(st5, cv5)
    return cg.grade_stances_gen(
        st, cv, w, veto=True,
        veto_names=("fundamental", "sentiment", "value"), veto_mode="soft")


def inverted_grades(st5, cv5):
    """DIAGNOSTIC ONLY: technical stance and conviction sign-flipped, soft
    veto over the full set. Tests whether the negative coefficient is an
    exactly-backwards signal rather than noise."""
    st = dict(st5)
    cv = dict(cv5)
    st["technical"] = -st5["technical"]
    cv["technical"] = -cv5["technical"]
    return cg.grade_stances_gen(
        st, cv, cg.V3_W, veto=True,
        veto_names=("fundamental", "technical", "sentiment", "value"),
        veto_mode="soft")


def current_grades(st5, cv5):
    """The live rule (soft veto, all five analysts) for the paired baseline."""
    return cg.grade_stances_gen(
        st5, cv5, cg.V3_W, veto=True,
        veto_names=("fundamental", "technical", "sentiment", "value"),
        veto_mode="soft")


def hard_veto_grades(st5, cv5):
    """Pre-Dec-9 rule, used only as a harness-validation control: #93's arm A
    returned +384.0% at 10 bps through this same simulation."""
    return cg.grade_stances_gen(
        st5, cv5, cg.V3_W, veto=True,
        veto_names=("fundamental", "technical", "sentiment", "value"),
        veto_mode="hard")
