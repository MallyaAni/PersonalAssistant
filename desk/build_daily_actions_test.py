#!/usr/bin/env python3
"""Tests for build_daily_actions.py gates:

- Option A frozen-history gate (Ani Dec 25, 2026): past adopted
  resets are the frozen record, never re-derived; backfill
  revisions are disclosed, not fatal; a corrupted or silently
  restated frozen record still hard-fails; legitimately appended
  live-basis resets do not trip the pin.
- IREN A-day disclosure (external review Dec 29, 2026, Finding 8):
  an IREN A day is disclosed in gates, never fatal — the build
  writes actions/markers for all names.

Run: .venv-grades/bin/python build_daily_actions_test.py
"""
import copy
import importlib.util
import json
import os
import sys

import numpy as np

FILES = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "build_daily_actions", f"{FILES}/build_daily_actions.py")
bda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bda)

hist = json.load(open(f"{FILES}/grades_completed_history_deepseek.json"))
passed = failed = 0


def check(name, fn):
    global passed, failed
    try:
        fn()
        passed += 1
        print(f"  PASS: {name}")
    except AssertionError as e:
        failed += 1
        print(f"  FAIL: {name} — {e}")


def expect_value_error(mutated):
    try:
        bda.verify_frozen_history(mutated)
    except ValueError:
        return
    raise AssertionError("verify_frozen_history did not raise")


def t_real_record_passes():
    sl = bda.verify_frozen_history(hist)
    assert len(sl["resets"]) == 53, len(sl["resets"])
    assert len(sl["universe"]) == 54
    cells = sum(v is not None for recs in sl["grades"].values()
                for v in recs)
    assert cells == 2862, cells


def t_live_reset_excluded():
    sl = bda.frozen_slice(hist)
    assert "2026-12-23" not in sl["resets"]
    assert sl["resets"][-1] == "2026-11-24"


def t_corrupt_grade_fails():
    m = copy.deepcopy(hist)
    t = m["universe"][0]
    m["grades"]["C5-V3"][t][0] = (
        "C" if m["grades"]["C5-V3"][t][0] != "C" else "B")
    expect_value_error(m)


def t_corrupt_reset_fails():
    m = copy.deepcopy(hist)
    m["resets"][0] = "2022-10-04"
    expect_value_error(m)


def t_invalid_letter_fails():
    m = copy.deepcopy(hist)
    m["grades"]["C5-V3"][m["universe"][0]][0] = "Z"
    expect_value_error(m)


def t_truncated_record_fails():
    m = copy.deepcopy(hist)
    m["grades"]["C5-V3"][m["universe"][0]] = \
        m["grades"]["C5-V3"][m["universe"][0]][:-1]
    expect_value_error(m)


def t_appended_live_reset_ok():
    m = copy.deepcopy(hist)
    m["resets"].append("2027-01-20")
    for t in m["grades"]["C5-V3"]:
        m["grades"]["C5-V3"][t].append("B")
    m["extensions"].append({
        "resets": ["2027-01-20"],
        "by": "build_grades_snapshot.py pickup",
        "at": "2027-01-20T16:11:20-05:00",
        "note": "test"})
    sl = bda.verify_frozen_history(m)
    assert len(sl["resets"]) == 53


def t_restated_history_fails():
    # Option B restatement (rewriting a frozen cell to match today's
    # recomputation, e.g. ORCL 2022-10-03 B -> C) must trip the pin:
    # it is Ani's decision, never a silent builder fix.
    m = copy.deepcopy(hist)
    k = m["resets"].index("2022-10-03")
    assert m["grades"]["C5-V3"]["ORCL"][k] == "B"
    m["grades"]["C5-V3"]["ORCL"][k] = "C"
    expect_value_error(m)


def t_iren_zero_a_days_proceeds():
    g = bda.iren_a_day_gate(0, 0)
    assert g["proceed"] is True
    assert g["iren_a_days"] == 0 and g["iren_a_days_zero"] is True
    assert g["note"] is None


def t_iren_a_day_disclosed_not_fatal():
    g = bda.iren_a_day_gate(3, 1)
    assert g["proceed"] is True
    assert g["iren_a_days"] == 3 and g["iren_a_episodes"] == 1
    assert g["iren_a_days_zero"] is False
    assert g["note"] and "disclosed" in g["note"], g["note"]


def t_iren_a_day_stats_and_sleeve():
    # Synthetic panel: IREN grades A for two sessions, MU stays B.
    # The A-days are counted and IREN enters the sleeve like any
    # other name (so actions/markers write for it too).
    G = np.array([[bda.ORD["B"], bda.ORD["B"]],
                  [bda.ORD["A"], bda.ORD["B"]],
                  [bda.ORD["A+"], bda.ORD["B"]],
                  [bda.ORD["B"], bda.ORD["B"]]])
    CV = np.full(G.shape, 0.5)
    days, eps = bda.a_day_stats(G, 0, 0)
    assert (days, eps) == (2, 1), (days, eps)
    intervals = bda.simulate_daily_sleeve(
        ["d0", "d1", "d2", "d3"], G, CV, ["IREN", "MU"], 0)
    assert intervals == [{"ticker": "IREN", "in_i": 1, "out_i": 3}], \
        intervals


def t_no_fatal_iren_gate_in_source():
    src = open(f"{FILES}/build_daily_actions.py").read()
    assert "IREN GATE FAILED" not in src
    assert '"IREN daily A-days == 0": iren_days == 0' not in src
    assert '"IREN has no markers"' not in src


for name, fn in [
        ("real frozen record passes pin + structure", t_real_record_passes),
        ("live-basis reset excluded from frozen slice", t_live_reset_excluded),
        ("corrupted grade cell fails gate", t_corrupt_grade_fails),
        ("corrupted reset date fails gate", t_corrupt_reset_fails),
        ("invalid grade letter fails gate", t_invalid_letter_fails),
        ("truncated grade record fails gate", t_truncated_record_fails),
        ("appended live-basis reset does not trip pin",
         t_appended_live_reset_ok),
        ("silent restatement of a frozen cell fails gate",
         t_restated_history_fails),
        ("IREN zero A-days proceeds, no note",
         t_iren_zero_a_days_proceeds),
        ("IREN A day disclosed, not fatal",
         t_iren_a_day_disclosed_not_fatal),
        ("IREN A-days counted and sleeve includes IREN",
         t_iren_a_day_stats_and_sleeve),
        ("no fatal IREN gate left in source",
         t_no_fatal_iren_gate_in_source)]:
    check(name, fn)

print(f"{passed}/{passed + failed} pass")
sys.exit(1 if failed else 0)
