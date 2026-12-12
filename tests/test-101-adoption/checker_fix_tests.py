#!/usr/bin/env python3
"""Synthetic tests for the two Dec 10, 2026 pre-delivery-check fixes.
Proves the fixes still fire on genuinely bad data (they are bug fixes,
not silencings). Run: python3 files/test-101-adoption/checker_fix_tests.py
"""
import importlib.util
import json
import os
import sys
import tempfile

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
CHECKER = f"{FILES}/pre-delivery-check.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("pre_delivery_check",
                                                  CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    mod = load_mod()
    failures = []

    def check(name, cond):
        print(("PASS " if cond else "FAIL ") + name)
        if not cond:
            failures.append(name)

    # --- Fix 1: freshness uses the zones DATA date -------------------
    from datetime import date
    as_of = date(2026, 12, 9)
    mod.findings.clear()
    mod.check_freshness(
        {"tickers": {"IREN": {"as_of": "2026-12-08"},
                     "SNDK": {"as_of": "2026-12-08"}}},
        {"generated_at": "2026-12-10T10:00:00"}, as_of)
    check("freshness flags zones data older than latest close "
          "(as_of Dec 8 vs close Dec 9)",
          any(f["kind"] == "freshness" for f in mod.findings))
    mod.findings.clear()
    mod.check_freshness(
        {"tickers": {"IREN": {"as_of": "2026-12-09"},
                     "SNDK": {"as_of": "2026-12-09"}}},
        {"generated_at": "2026-12-10T10:00:00"}, as_of)
    check("freshness silent when zones data is the latest close "
          "even though the build ran the next morning",
          not any(f["kind"] == "freshness" for f in mod.findings))

    # --- Fix 2: loop 3 scoped to the crossing's own diff ------------
    tmp = tempfile.mkdtemp(prefix="banner-scope-")
    snaps_path = os.path.join(tmp, "snapshots.jsonl")
    mod.TRACKER_SNAPS = snaps_path

    def write_snaps(entries):
        with open(snaps_path, "w") as f:
            for e in entries:
                f.write(json.dumps(e) + "\n")

    def snap(date, grades, source="local close-based snapshot"):
        return {"captured_at": f"{date}T19:40:00-05:00",
                "desk_as_of": date, "source": source,
                "grades": grades}

    def grades_doc(rows, crossings):
        return {"daily_grades": rows, "rule_change_crossings": crossings}

    def row(t, g, pg):
        return {"ticker": t, "grade": g, "prior_grade": pg,
                "conviction": 0.0}

    # Case A: crossing dated the diff's later date, mismatched -> FLAG.
    write_snaps([snap("2026-12-08", {"AAA": "B"}),
                 snap("2026-12-09", {"AAA": "A"},
                      "x — AAA B→A restated")])
    mod.findings.clear()
    mod.check_today_banner(
        grades_doc([row("AAA", "A", "A")],
                   [{"ticker": "AAA", "from": "B", "to": "B",
                     "date": "2026-12-09", "rule": "test"}]),
        as_of)
    check("loop 3 flags a same-date crossing that disagrees with "
          "its diff (B->B vs B->A)",
          any(f["kind"] == "today_banner" and "AAA" in f["detail"]
              for f in mod.findings))
    # Case B: crossing dated an OLDER date than the diff -> SKIP.
    write_snaps([snap("2026-12-09", {"AAA": "A"}),
                 snap("2026-12-10", {"AAA": "B"},
                      "x — AAA A→B market move")])
    mod.findings.clear()
    mod.check_today_banner(
        grades_doc([row("AAA", "B", "A")],
                   [{"ticker": "AAA", "from": "B", "to": "A",
                     "date": "2026-12-09", "rule": "test"}]),
        date(2026, 12, 10))
    check("loop 3 skips an older-dated crossing against a newer "
          "market diff (no false positive tonight)",
          not any(f["kind"] == "today_banner" and "AAA" in f["detail"]
                  for f in mod.findings))
    # Case C: same-date crossing matching its diff -> silent.
    write_snaps([snap("2026-12-08", {"AAA": "B"}),
                 snap("2026-12-09", {"AAA": "A"},
                      "x — AAA B→A restated")])
    mod.findings.clear()
    mod.check_today_banner(
        grades_doc([row("AAA", "A", "A")],
                   [{"ticker": "AAA", "from": "B", "to": "A",
                     "date": "2026-12-09", "rule": "test"}]),
        as_of)
    check("loop 3 silent when the same-date crossing matches its "
          "diff",
          not any(f["kind"] == "today_banner" for f in mod.findings))
    # Case D: superseded entry (two entries, same ticker) — only the
    # latest is checked.
    write_snaps([snap("2026-12-08", {"AAA": "B"}),
                 snap("2026-12-09", {"AAA": "A+"},
                      "x — AAA B→A+ restated")])
    mod.findings.clear()
    mod.check_today_banner(
        grades_doc([row("AAA", "A+", "A+")],
                   [{"ticker": "AAA", "from": "B", "to": "A",
                     "date": "2026-12-09", "rule": "old"},
                    {"ticker": "AAA", "from": "B", "to": "A+",
                     "date": "2026-12-09", "rule": "new"}]),
        as_of)
    check("loop 3 uses the latest entry per ticker (superseded "
          "B->A ignored, B->A+ matches)",
          not any(f["kind"] == "today_banner" for f in mod.findings))

    if failures:
        print(f"\nFAILED: {len(failures)}: " + "; ".join(failures))
        return 1
    print("\nALL CHECKER-FIX TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
