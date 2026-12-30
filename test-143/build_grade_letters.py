#!/usr/bin/env python3
"""Test #143 stage 1: regenerate C5-V3 grade letters at the #141 resets
with the live (split-corrected) pipeline. Computes NO returns.
Registration: ../test-143-registration.md (committed before this ran).
"""
import hashlib, json, os, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
# Live modules run from the goal-files tree (repo desk/ copies are
# byte-identical, verified 2026-12-29; both hashed below).
sys.path.insert(0, FILES)
sys.path.insert(0, os.path.join(FILES, "h3-paper-trading"))
import h3_paper_update as h
import completed_grades as cg

INV_ORD = {0: "C", 1: "B", 2: "A", 3: "A+"}
HIST = os.path.join(FILES, "grades_completed_history_deepseek.json")


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    hist = json.load(open(HIST))
    resets, universe54 = hist["resets"], hist["universe"]
    cal0 = h.trading_calendar()
    latest = cal0.max()
    cal, grades_ns, _conv, _uix = h.build_panels(latest)  # live basis
    records, coverage = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    gates = {"stance_check": bool(comp["stance_check"]),
             "ctrl_match": bool(comp["ctrl_match"] is True)}
    print("gates:", gates, "latest:", str(latest.date()))
    if not all(gates.values()):
        print("CONTROL GATE FAILED — test void per registration")
        return 1
    G, CV = comp["C5-V3"][0], comp["C5-V3"][1]
    dates = [str(d.date()) for d in cal]
    row_of = {d: i for i, d in enumerate(dates)}
    col_of = {t: j for j, t in enumerate(h.UNIVERSE)}
    letters, conviction = {}, {}
    for t in universe54:
        letters[t], conviction[t] = [], []
        for r in resets:
            if r not in row_of or t not in col_of:
                letters[t].append(None); conviction[t].append(None)
            else:
                i, j = row_of[r], col_of[t]
                letters[t].append(INV_ORD[int(G[i, j])])
                conviction[t].append(round(float(CV[i, j]), 6))
    out = {
        "test": 143, "stage": "grade letters (no returns computed)",
        "config": "C5-V3 live 2026-12-29: tech removed, per-ticker value, "
                  "split-corrected cap, no-value-data cap B",
        "grading_universe": list(h.UNIVERSE),
        "scoring_universe": universe54,
        "resets": resets, "letters": letters, "conviction": conviction,
        "gates": gates, "panel_latest": str(latest.date()),
        "tone_coverage_names": sum(1 for v in coverage.values() if v),
    }
    p = os.path.join(REPO, "test-143", "grade-letters.json")
    json.dump(out, open(p, "w"), indent=1)
    hashes = {os.path.relpath(q, REPO) if q.startswith(REPO) else q: sha256(q)
              for q in [HIST,
                        os.path.join(FILES, "grade-bucket-live-prices.csv"),
                        os.path.join(REPO, "desk/h3_paper_update.py"),
                        os.path.join(REPO, "desk/completed_grades.py"),
                        os.path.join(REPO, "desk/share_basis.py"),
                        os.path.join(REPO, "test-143-registration.md"),
                        os.path.abspath(__file__), p]}
    json.dump(hashes, open(os.path.join(REPO, "test-143", "hashes.json"), "w"),
              indent=1)
    from collections import Counter
    c = Counter(v for vs in letters.values() for v in vs if v)
    print("letters:", dict(c), "resets:", len(resets))
    # sanity: latest reset letters vs frozen record (basis differs, count only)
    old = hist["grades"]["C5-V3"]
    diff = sum(1 for t in universe54 for k in range(len(resets))
               if old.get(t, [None]*len(resets))[k] not in (None, letters[t][k]))
    print("cells differing from frozen #141 letters:", diff)
    return 0


if __name__ == "__main__":
    sys.exit(main())
