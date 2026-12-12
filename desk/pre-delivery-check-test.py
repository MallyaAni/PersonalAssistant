#!/usr/bin/env python3
"""Regression test for files/pre-delivery-check.py against the Dec 9,
2026 audit failures.

Builds the Dec 9 as-delivered fixtures in /tmp (draft EOD note quoting
SNDK $93.54, the Dec 9 catalyst list as displayed, the Dec 9 peer
averages) and asserts the checker flags each failure class the audit
found. Run: python3 files/pre-delivery-check-test.py

REQUIRED assertions (from the Dec 9 audit — these must flag):
  R1  SNDK $93.54 close mismatch (true close $93.42)
  R2  grade_actions_daily.json stale (Dec 4 vs Dec 9 close)
  R3  past FOMC 2026-12-09 shown as upcoming
  R4  unverified earnings dates: COST 2026-12-10, MU 2026-12-23,
      IREN 2027-02-04, SNDK 2027-02-15 (Yahoo-only)

Also asserted: QQQ $653.84 mismatch (zones say $653.69; +0.61% math
from $649.73 gives $653.69 — the audit missed this one), SNDK trim
zone cent drift ($94.34-$100.06 vs file $94.35-$100.05), peer-average
mismatch + missing construction, and the live-data classes that are
still broken until their fixes land (analyst reasons, valuation
source, Today-banner rule-change annotation, NVDA coherence).

CORRECTED ARITHMETIC (the checker caught the audit's own error):
the four memory bars 1.9/2.89/4.84/5.41 sum to 15.04 and mean
3.76x — the audit's "3.51x simple mean" was wrong. The displayed
3.76x DOES reproduce as the mean of the shown bars; the remaining
B5 defect is only that the construction is unlabeled, plus the
builders average 7.7x, which does not reproduce from the three
shown bars (3.3/3.7/4.1, mean 3.7x).

A clean control run (correct closes/pcts/zones, future verified
catalysts only, correctly labeled averages) must produce NO
closes/catalysts/zones/peer_averages findings.

NOTE: the live-data assertions encode the Dec 9 broken state. When
a fix lands (reasons emitted, valuation source recorded,
rule_change_crossings added, grade_actions rebuilt), update the
corresponding expectation here — do not weaken the checker.
FIXES LANDED Dec 10, 2026 (and the expectations below updated):
reasons are emitted into grades.json by build_grades_snapshot.py
(files/grade_reasons.py), the valuation registry is recorded
(files/data/valuation-sources.json), rule_change_crossings are
merged into every snapshot, grade_actions_daily.json was rebuilt
with per-name history gating (AMZN/NFLX skipped, Option B), and
the coherence check was corrected so an explained divergence
(reasons naming both the "vote" and the "rank" basis) no longer
flags — the check still fires on any unexplained divergence
(verified by the direct-function assertions below). The last live
item — the overnight SNDK cross-check — was fixed Dec 10, 2026
the same way: the writer now computes pct_vs_prior_close from
zones last_close (TradingView's displayed % is never used; spec
+ both overnight cron bodies updated), and the live file's pcts
were recomputed (SNDK -2.55% -> -2.47%). The assertions below
now require the live overnight file to agree with zones.
"""
import json
import os
import subprocess
import sys
import tempfile

GOAL = os.path.join(os.path.expanduser("~"), "workspace",
                    "goals", "daily-end-of-day-stock-analysis")
CHECKER = os.path.join(GOAL, "files", "pre-delivery-check.py")

# Dec 9 EOD note as delivered (abridged to the quoted figures).
NOTE_BAD = """IREN closed $14.29, up 7.04%.
SNDK closed $93.54, up 4.26%.
QQQ closed $653.84, up 0.61%.
SNDK trim into strength inside $94.34-$100.06.
IREN support $12.50-$12.97 held.
"""

NOTE_CLEAN = """IREN closed $14.29, up 7.04%.
SNDK closed $93.42, up 4.26%.
QQQ closed $653.69, up 0.61%.
SNDK trim into strength inside $94.35-$100.05.
IREN support $12.50-$12.97 held.
"""

CATALYSTS_BAD = [
    {"date": "2026-12-09", "kind": "fomc", "label": "FOMC decision"},
    {"date": "2026-12-10", "kind": "cpi", "label": "CPI"},
    {"date": "2026-12-14", "kind": "earnings", "ticker": "ORCL",
     "label": "ORCL earnings"},
    {"date": "2026-12-10", "kind": "earnings", "ticker": "COST",
     "label": "COST earnings"},
    {"date": "2026-12-23", "kind": "earnings", "ticker": "MU",
     "label": "MU earnings"},
    {"date": "2027-02-04", "kind": "earnings", "ticker": "IREN",
     "label": "IREN earnings"},
    {"date": "2027-02-15", "kind": "earnings", "ticker": "SNDK",
     "label": "SNDK earnings"},
    {"date": "2026-12-15", "kind": "ppi", "label": "PPI"},
]

CATALYSTS_CLEAN = [
    {"date": "2026-12-10", "kind": "cpi", "label": "CPI"},
    {"date": "2026-12-14", "kind": "earnings", "ticker": "ORCL",
     "label": "ORCL earnings"},
    {"date": "2026-12-15", "kind": "ppi", "label": "PPI"},
]

AVERAGES_BAD = {"groups": {
    "memory": {"members": {"SNDK": 1.9, "MU": 2.89, "WDC": 4.84,
                           "STX": 5.41},
               "average": 3.76, "construction": None,
               "as_of": "2026-12-09"},
    "memory_mean_wrong": {"members": {"SNDK": 1.9, "MU": 2.89,
                                      "WDC": 4.84, "STX": 5.41},
                          "average": 3.51, "construction": "mean",
                          "as_of": "2026-12-09"},
    "builders": {"members": {"IREN": 3.3, "CRWV": 3.7, "NBIS": 4.1},
                 "average": 7.7, "construction": None,
                 "as_of": "2026-12-09"},
}}

AVERAGES_CLEAN = {"groups": {
    "memory": {"members": {"SNDK": 1.9, "MU": 2.89, "WDC": 4.84,
                           "STX": 5.41},
               "average": 3.76, "construction": "mean",
               "as_of": "2026-12-09"},
}}

PRIORS = {"SNDK": 89.60, "IREN": 13.35, "QQQ": 649.73}


def run_checker(tmp, note, catalysts, averages, priors):
    note_p = os.path.join(tmp, "note.md")
    cat_p = os.path.join(tmp, "catalysts.json")
    avg_p = os.path.join(tmp, "averages.json")
    pri_p = os.path.join(tmp, "priors.json")
    with open(note_p, "w") as f:
        f.write(note)
    with open(cat_p, "w") as f:
        json.dump(catalysts, f)
    with open(avg_p, "w") as f:
        json.dump(averages, f)
    with open(pri_p, "w") as f:
        json.dump(priors, f)
    out = subprocess.run(
        [sys.executable, CHECKER, "--as-of", "2026-12-09",
         "--note-file", note_p, "--catalysts", cat_p,
         "--averages", avg_p, "--prior-closes", pri_p],
        capture_output=True, text=True, cwd=GOAL)
    try:
        summary = json.loads(out.stdout)
    except Exception:
        print("CHECKER OUTPUT UNPARSEABLE\nstdout:", out.stdout,
              "\nstderr:", out.stderr)
        sys.exit(1)
    return out.returncode, summary


def has(summary, kind, needle):
    return any(f["kind"] == kind and needle in f["detail"]
               for f in summary["findings"])


def main():
    tmp = tempfile.mkdtemp(prefix="pre-delivery-regression-")
    failures = []

    def check(name, cond):
        print(("PASS " if cond else "FAIL ") + name)
        if not cond:
            failures.append(name)

    rc, bad = run_checker(tmp, NOTE_BAD, CATALYSTS_BAD, AVERAGES_BAD,
                          PRIORS)
    check("checker exits 1 on Dec 9 fixtures", rc == 1)
    check("R1 SNDK $93.54 close mismatch flagged",
          has(bad, "closes", "SNDK close $93.54"))
    check("R1b SNDK price/% pair contradiction flagged "
          "($93.54 implies +4.40%, not +4.26%)",
          has(bad, "closes", "the price and the % disagree"))
    check("QQQ $653.84 close mismatch flagged (zones $653.69)",
          has(bad, "closes", "QQQ close $653.84"))
    check("SNDK trim-zone cent drift flagged ($94.34-$100.06)",
          has(bad, "zones", "$94.34-$100.06"))
    check("R2 grade_actions fresh, not flagged (rebuilt Dec 10, 2026; "
          "Option B per-name gating, AMZN/NFLX skipped)",
          not has(bad, "grade_actions", "stale") and
          not any(f["kind"] == "grade_actions"
                  for f in bad["findings"]))
    check("R3 past FOMC 2026-12-09 flagged",
          has(bad, "catalysts", "2026-12-09") and
          any(f["kind"] == "catalysts" and "FOMC" in f["where"]
              for f in bad["findings"]))
    for t, d in [("COST", "2026-12-10"), ("MU", "2026-12-23"),
                 ("IREN", "2027-02-04"), ("SNDK", "2027-02-15")]:
        check(f"R4 {t} earnings {d} unverified flagged",
              has(bad, "catalysts", f"{t} earnings {d} is not "
              "company-verified"))
    check("B5 peer-average construction missing flagged",
          has(bad, "peer_averages", "construction"))
    check("B5 peer-average math mismatch flagged (3.51 vs 3.76)",
          has(bad, "peer_averages", "recompute to 3.76"))
    check("S1 valuation source recorded, not flagged",
          not any(f["kind"] == "valuation_source"
                  for f in bad["findings"]))
    check("B1 analyst reasons emitted, not flagged",
          not any(f["kind"] == "analyst_reasons"
                  for f in bad["findings"]))
    check("B3 rule-change crossings recorded, not flagged",
          not any(f["kind"] == "today_banner"
                  for f in bad["findings"]))
    check("S5 NVDA A/-0.139 coherence explained by its reasons, not "
          "flagged",
          not has(bad, "coherence", "NVDA"))
    check("no strip-label findings (QQQ is labeled benchmark)",
          not any(f["kind"] == "strip_labels"
                  for f in bad["findings"]))
    # FIXED Dec 10, 2026: the overnight writer now computes
    # pct_vs_prior_close from zones last_close (TradingView's
    # displayed % is never used), and the live file's pcts were
    # recomputed (SNDK -2.55% -> -2.47%). The cross-check must
    # now find the live overnight file consistent with zones.
    check("overnight cross-check finds the live file consistent "
          "with zones (fixed Dec 10, 2026)",
          not any(f["kind"] == "closes" and "overnight" in f["where"]
                  for f in bad["findings"]))

    # Direct-function checks for the coherence correction (Dec 10,
    # 2026): the check must still fire on an unexplained divergence
    # and stay silent on an explained one.
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "pre_delivery_check", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    filler = {a: "x" * 30 for a in ("fund", "tech", "value", "rot",
                                    "sent")}
    mod.findings.clear()
    mod.check_analyst_reasons({"daily_grades": [
        {"ticker": "TEST", "grade": "A", "conviction": -0.5,
         "reasons": dict(filler)}]})
    check("coherence still flags an unexplained A/negative-conviction",
          any(f["kind"] == "coherence" for f in mod.findings))
    mod.findings.clear()
    mod.check_analyst_reasons({"daily_grades": [
        {"ticker": "TEST", "grade": "A", "conviction": -0.5,
         "reasons": {"value": "Note: the A grade comes from the "
                             "analysts' votes, while the -0.50 "
                             "conviction is a separate rank-based "
                             "score."}}]})
    check("coherence does not flag an explained divergence",
          not any(f["kind"] == "coherence" for f in mod.findings))

    rc2, clean = run_checker(tmp, NOTE_CLEAN, CATALYSTS_CLEAN,
                             AVERAGES_CLEAN, PRIORS)
    for kind in ("catalysts", "zones", "peer_averages"):
        check(f"clean control: no {kind} findings",
              not any(f["kind"] == kind for f in clean["findings"]))
    check("clean control: no note-derived closes findings",
          not any(f["kind"] == "closes"
                  and f["where"].startswith("note:")
                  for f in clean["findings"]))
    check("clean control: fully clean, no findings at all",
          rc2 == 0 and len(clean["findings"]) == 0)

    print(f"\nDec 9 fixture findings: "
          f"{bad['findings_by_kind']}")
    print(f"Clean control findings: "
          f"{clean['findings_by_kind']}")
    if failures:
        print(f"\nREGRESSION FAILED: {len(failures)} assertion(s): "
              + "; ".join(failures))
        return 1
    print("\nREGRESSION PASSED: all Dec 9 failure classes flag, "
          "clean control is fully clean, and the Dec 10 fixes hold "
          "(reasons, valuation source, rule-change crossings, fresh "
          "grade actions, explained coherence, overnight pct "
          "recomputed from zones closes).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
