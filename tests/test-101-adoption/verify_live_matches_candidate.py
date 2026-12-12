#!/usr/bin/env python3
"""Verify the adopted live C5-V3 (completed_grades.py, technical removed)
is byte-identical to test #101's candidate_grades on the Dec 9 panels,
and that the old-rule capture matches the #101 current_grades baseline.
Run with the grades venv. Exits non-zero on any mismatch.
"""
import importlib.util
import json
import sys

import numpy as np
import pandas as pd

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, f"{FILES}/h3-paper-trading")
sys.path.insert(0, FILES)
import h3_paper_update as h  # noqa: E402
import completed_grades as cg  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "cand101_grades",
    f"{FILES}/test-101-grade-repair/candidate_grades.py")
cand101 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cand101)

LATEST = pd.Timestamp("2026-12-09")


def main():
    cal2, grades_ns, _conv_ns, _uix = h.build_panels(LATEST)
    records, _cov = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal2, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    assert comp["stance_check"] and comp["ctrl_match"] is True, (
        f"control check failed: stance_check={comp['stance_check']}, "
        f"ctrl_match={comp['ctrl_match']}")
    # Rebuild st5/cv5 exactly as completed_from_panels does.
    fp = h.LAST_ANALYST_PANELS
    f_cv = h.conviction_from_ranks(h.percentile_rank(fp["fund_score"]))
    t_cv = h.conviction_from_ranks(h.percentile_rank(fp["tech_score"]))
    v_cv = h.conviction_from_ranks(h.percentile_rank(fp["value_score"]))
    r_cv = h.conviction_from_ranks(h.percentile_rank(fp["rot_score"]))
    _ss, s_st, s_cv = cg.sentiment_panels(cal2, list(h.UNIVERSE), records)
    st5 = {"fundamental": fp["fund_stance"], "technical": fp["tech_stance"],
           "value": fp["value_stance"], "rotation": fp["rot_stance"],
           "sentiment": s_st}
    cv5 = {"fundamental": f_cv, "technical": t_cv, "value": v_cv,
           "rotation": r_cv, "sentiment": s_cv}
    g_cand, _v, c_cand, _w = cand101.candidate_grades(st5, cv5)
    g_live, c_live = comp["C5-V3"][0], comp["C5-V3"][1]
    assert np.array_equal(g_live, g_cand), "live C5-V3 grades != #101 candidate"
    assert np.allclose(c_live, c_cand, atol=1e-12), \
        "live C5-V3 convictions != #101 candidate"
    print("live C5-V3 == #101 candidate_grades on all panel rows "
          f"({g_live.shape[0]} sessions x {g_live.shape[1]} names)")
    # Old-rule capture cross-check.
    g_old, _v2, c_old, _w2 = cand101.current_grades(st5, cv5)
    old = json.load(open(f"{FILES}/test-101-adoption/old-rule-dec9.json"))
    mism = [(t, old["tickers"][t]["grade"], cg.letter(g_old[-1, j]))
            for j, t in enumerate(h.UNIVERSE)
            if old["tickers"][t]["grade"] != cg.letter(g_old[-1, j])]
    assert not mism, f"old-rule capture mismatches: {mism}"
    print("old-rule capture == #101 current_grades at Dec 9 (56/56)")
    # Grade movers on the Dec 9 close (old rule -> new rule).
    movers = [(t, old["tickers"][t]["grade"], cg.letter(g_live[-1, j]),
               round(float(c_old[-1, j]), 3), round(float(c_live[-1, j]), 3))
              for j, t in enumerate(h.UNIVERSE)
              if old["tickers"][t]["grade"] != cg.letter(g_live[-1, j])]
    print(f"grade movers on Dec 9 close: {len(movers)}")
    for t, og, ng, oc, nc in movers:
        print(f"  {t}: {og} -> {ng} (conv {oc} -> {nc})")


if __name__ == "__main__":
    main()
