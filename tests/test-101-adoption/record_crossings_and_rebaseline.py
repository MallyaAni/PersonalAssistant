#!/usr/bin/env python3
"""Record the #101 adoption in the rule-change registry and re-baseline
the grade-change tracker on the new snapshot (Dec 9 close, 4-analyst
rule) — the same pattern as the Dec 9 soft-veto re-baseline.

Crossings are recorded with from/to EQUAL to the tracker diff
(Dec 8 snapshot -> new-rule Dec 9), because the pre-delivery guard
compares registry entries against exactly that diff. For CRWV/MU/SNDK
the Dec 8 snapshot grade (B) is the pre-Dec-9 hard-veto grade, so the
crossing B->A+ spans TWO adopted rule changes; the note says so and
the prior Dec 9 entry (B->A, soft veto) is left untouched in the file.

Run with plain python3. Idempotent guard: refuses to run twice (checks
for an existing Dec 10 re-baseline entry).
"""
import datetime
import json
import os

GOAL = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis"
GRADES = f"{GOAL}/files/h3-paper-trading/grades.json"
REGISTRY = f"{GOAL}/files/h3-paper-trading/rule_change_crossings.json"
SNAPS = f"{GOAL}/hidden_files/deepmatter-tracking/snapshots.jsonl"
LATEST = f"{GOAL}/hidden_files/deepmatter-tracking/latest.json"

# Tracker diff D (Dec 8 snapshot -> new-rule Dec 9), verified before run.
DIFF = {
    "APLD": ("C", "B"), "COHR": ("C", "B"), "CORZ": ("C", "B"),
    "CRWV": ("B", "A+"), "GOOGL": ("B", "A"), "IREN": ("C", "B"),
    "MU": ("B", "A+"), "SNDK": ("B", "A+"), "STX": ("B", "A"),
    "WDC": ("B", "A"),
}
SPANNING = {"CRWV", "MU", "SNDK"}


def main():
    g = json.load(open(GRADES))
    assert g["latest_close"] == "2026-12-09", g["latest_close"]
    new9 = {r["ticker"]: r["grade"] for r in g["daily_grades"]}
    lines = [l for l in open(SNAPS).read().splitlines() if l.strip()]
    snaps = [json.loads(l) for l in lines]
    dec8 = [s for s in snaps if s["desk_as_of"] == "2026-12-08"][-1]
    if any("re-baselined 2026-12-10" in (s.get("source") or "")
           for s in snaps):
        print("Dec 10 re-baseline already recorded; refusing to run twice.")
        return 1
    # Verify D matches the live diff before writing anything.
    live_diff = {t: (dec8["grades"][t], new9[t])
                 for t in dec8["grades"] if dec8["grades"][t] != new9[t]}
    assert live_diff == DIFF, f"diff mismatch: {live_diff} != {DIFF}"
    # Every mover's prior_grade must equal its new grade (erasure case).
    for t in DIFF:
        row = next(r for r in g["daily_grades"] if r["ticker"] == t)
        assert row["prior_grade"] == row["grade"], (
            f"{t}: prior_grade {row['prior_grade']} != {row['grade']}; "
            "crossing basis differs from the Dec 9 pattern — stop.")

    reg = json.load(open(REGISTRY))
    entries = reg["entries"]
    for t in sorted(DIFF):
        frm, to = DIFF[t]
        if t in SPANNING:
            note = ("Technical analyst removed Dec 10, 2026 (Ani's "
                    "adoption of test #101). This crossing spans two "
                    "adopted rule changes: the Dec 8 snapshot grade was "
                    "B under the pre-Dec-9 hard veto; the soft veto "
                    "(Dec 9) took it to A on the Dec 9 close (see the "
                    "prior registry entry B->A) and the technical "
                    "removal took it to A+ on the same close. The "
                    "tracker diff is B->A+; the note records the "
                    "composition so the banner's rule-change label "
                    "stays honest.")
        else:
            note = ("Technical analyst removed Dec 10, 2026 (Ani's "
                    "adoption of test #101). The grade was "
                    f"{frm} under the 5-analyst soft-veto rule and "
                    f"{to} under the 4-analyst rule on the same Dec 9 "
                    "close — a rule-change crossing, not a market "
                    "upgrade.")
        entries.append({"date": "2026-12-09", "ticker": t, "from": frm,
                        "to": to, "rule": "technical analyst removed "
                        "(test #101 adoption)", "note": note})
    with open(REGISTRY, "w") as f:
        json.dump(reg, f, indent=1)
    print(f"registry: +{len(DIFF)} entries "
          f"({len(entries)} total)")

    tracked = sorted(dec8["grades"])
    changed_txt = ", ".join(
        f"{t} {DIFF[t][0]}→{DIFF[t][1]}" for t in sorted(DIFF))
    now = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=-5))
    ).isoformat(timespec="seconds")
    annotation = (
        "local close-based snapshot (grades.json) — tracker "
        "re-baselined 2026-12-10 at Ani's direction: technical "
        "analyst removed (test #101 adoption — grade now from 4 "
        "analysts: fundamental, sentiment, value, rotation); "
        f"{changed_txt} restated under the new rule; prior closes "
        "untouched")
    snap = {"captured_at": now, "desk_as_of": "2026-12-09",
            "source": annotation,
            "grades": {t: new9[t] for t in tracked}}
    with open(SNAPS, "a") as f:
        f.write(json.dumps(snap) + "\n")
    with open(LATEST, "w") as f:
        json.dump(snap, f, indent=1)
    print("tracker re-baselined: snapshots.jsonl + latest.json updated "
          f"to desk_as_of 2026-12-09 ({len(tracked)} tracked names)")


if __name__ == "__main__":
    main()
