#!/usr/bin/env python3
"""Capture the OLD-rule (5-analyst soft-veto C5-V3) grades at the Dec 9,
2026 close, BEFORE the #101 adoption changes completed_grades.py.

Run with the grades venv. Writes files/test-101-adoption/old-rule-dec9.json
with per-ticker grade + conviction at the last row (2026-12-09) and the
prior row (2026-12-08), so the adoption diff is computed on the same close
under both rules. Point-in-time: panels are built through 2026-12-09 only.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, f"{FILES}/h3-paper-trading")
sys.path.insert(0, FILES)
import h3_paper_update as h  # noqa: E402
import completed_grades as cg  # noqa: E402

LATEST = pd.Timestamp("2026-12-09")
OUT = f"{FILES}/test-101-adoption/old-rule-dec9.json"


def main():
    cal2, grades_ns, _conv_ns, _uix = h.build_panels(LATEST)
    records, _cov = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal2, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    assert comp["stance_check"] and comp["ctrl_match"] is True, (
        f"control check failed: stance_check={comp['stance_check']}, "
        f"ctrl_match={comp['ctrl_match']}")
    grades, conv = comp["C5-V3"][0], comp["C5-V3"][1]
    assert str(cal2[-1].date()) == "2026-12-09", f"last row {cal2[-1]}"
    out = {"as_of": "2026-12-09", "rule": "C5-V3 5-analyst soft veto "
           "(pre-#101 adoption)", "tickers": {}}
    for j, t in enumerate(h.UNIVERSE):
        out["tickers"][t] = {
            "grade": cg.letter(grades[-1, j]),
            "conviction": round(float(conv[-1, j]), 3),
            "prior_grade": cg.letter(grades[-2, j]),
            "prior_conviction": round(float(conv[-2, j]), 3),
        }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
    print(f"wrote {OUT}: {len(out['tickers'])} names, "
          f"last row {cal2[-1].date()}")
    # Validate against the tracker's Dec 9 baseline (same close, old rule).
    lat = json.load(open(
        "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/"
        "hidden_files/deepmatter-tracking/latest.json"))
    assert lat["desk_as_of"] == "2026-12-09"
    mism = [(t, lat["grades"][t], out["tickers"][t]["grade"])
            for t in lat["grades"]
            if t in out["tickers"] and lat["grades"][t] != out["tickers"][t]["grade"]]
    print(f"tracker-baseline agreement: {len(lat['grades']) - len(mism)}/"
          f"{len(lat['grades'])} tracked names match; mismatches: {mism}")


if __name__ == "__main__":
    main()
