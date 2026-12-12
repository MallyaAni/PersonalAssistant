#!/usr/bin/env python3
"""Diagnostic for test #92 fidelity failure: full mismatch breakdown.
Rebuilds the panel exactly as test-92 does, compares arm A vs the archived
daily actions file, and vs the reset history (grades_completed_history_
deepseek.json, C5-V3). Read-only except writing the mismatch table."""
import json
import os
import sys
from collections import Counter
from datetime import date

import numpy as np
import pandas as pd

FILES = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, FILES + "/h3-paper-trading")
sys.path.insert(0, FILES + "/repo_port")

import completed_grades as cg  # noqa: E402
import h3_paper_update as h  # noqa: E402

ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
GRADES = ("A+", "A", "B", "C")


def letter(g):
    return GRADES[3 - int(g)]


def main():
    # Panel on the FROZEN 54-name universe (the archived daily panel's
    # universe): the live UNIVERSE grew to 56 on Dec 4 (AMZN/NFLX), and
    # cross-sectional percentile ranks shift with universe composition.
    arch54 = json.load(open(f"{FILES}/h3-paper-trading/grade_actions_daily.json"))["universe"]
    h.UNIVERSE = list(arch54)
    cal0 = h.trading_calendar()
    latest = cal0.max()
    cal2, grades_ns, _conv, uix = h.build_panels(latest)
    records, _cov = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal2, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    print("gates:", comp["stance_check"], comp["ctrl_match"], flush=True)
    fp = h.LAST_ANALYST_PANELS
    st5 = {"fundamental": fp["fund_stance"], "technical": fp["tech_stance"],
           "value": fp["value_stance"], "rotation": fp["rot_stance"],
           "sentiment": comp["s_st"]}
    cv5 = {"fundamental": h.conviction_from_ranks(h.percentile_rank(fp["fund_score"])),
           "technical": h.conviction_from_ranks(h.percentile_rank(fp["tech_score"])),
           "value": h.conviction_from_ranks(h.percentile_rank(fp["value_score"])),
           "rotation": h.conviction_from_ranks(h.percentile_rank(fp["rot_score"])),
           "sentiment": comp["s_cv"]}
    g_a, _v, c_a, _w = cg.grade_stances_gen(st5, cv5, cg.V3_W,
                                            veto=True, veto_names=cg.VETO5)
    dates = [d.date() for d in cal2]
    date_idx = {d: i for i, d in enumerate(dates)}

    arch = json.load(open(f"{FILES}/h3-paper-trading/grade_actions_daily.json"))
    uni54 = arch["universe"]
    mism = []
    for t in uni54:
        jj = uix[t]
        rows = {date.fromisoformat(r["date"]): r for r in arch["actions"][t]}
        for ds in arch["sessions"]:
            d = date.fromisoformat(ds)
            if d not in date_idx:
                continue
            mine = letter(g_a[date_idx[d], jj])
            if mine != rows[d]["grade"]:
                mism.append({"ticker": t, "date": ds, "mine": mine,
                             "archived": rows[d]["grade"],
                             "my_conv": round(float(c_a[date_idx[d], jj]), 3),
                             "arch_conv": rows[d]["conviction"]})
    json.dump(mism, open(f"{FILES}/test-92-fidelity-mismatches.json", "w"), indent=1)
    print(f"mismatches: {len(mism)}")
    print("by ticker:", Counter(m["ticker"] for m in mism).most_common(10))
    print("by year:", Counter(m["date"][:4] for m in mism))
    print("by direction (mine->archived):",
          Counter((m["mine"], m["archived"]) for m in mism).most_common(10))
    # per-ticker date ranges
    for t, n in Counter(m["ticker"] for m in mism).most_common(8):
        ds = sorted(m["date"] for m in mism if m["ticker"] == t)
        print(f"  {t}: n={n} {ds[0]}..{ds[-1]}")

    # reset-history comparison: my panel vs grades_completed_history_deepseek
    hist = json.load(open(f"{FILES}/grades_completed_history_deepseek.json"))
    resets = hist["resets"]
    rmism = []
    for k, d in enumerate(resets):
        dd = date.fromisoformat(d)
        if dd not in date_idx:
            continue
        for t in uni54:
            if t not in hist["grades"]["C5-V3"]:
                continue
            mine = letter(g_a[date_idx[dd], uix[t]])
            theirs = hist["grades"]["C5-V3"][t][k]
            if mine != theirs:
                rmism.append({"ticker": t, "reset": d, "mine": mine,
                              "history": theirs})
    print(f"reset-history mismatches: {len(rmism)} over "
          f"{len(resets) * len(uni54)} cells")
    if rmism:
        print("by ticker:", Counter(m["ticker"] for m in rmism).most_common(10))
        print("sample:", json.dumps(rmism[:10], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
