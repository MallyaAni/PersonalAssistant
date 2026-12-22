#!/usr/bin/env python3
"""Tests for grade_change_why (Ani approved 2026-12-22)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grade_change_why import WHY_UNAVAILABLE, grade_change_why

FAIL = []


def chk(name, got, want):
    if got != want:
        FAIL.append(f"{name}: got {got!r}, want {want!r}")
    else:
        print(f"PASS {name}: {got!r}")


def row(grade, fund=0, value=0, rot=0, sent=0, conviction=0.0, veto_cap=None):
    return {
        "grade": grade,
        "stances": {"fund": fund, "value": value, "rot": rot, "sent": sent},
        "conviction": conviction,
        "veto_cap": veto_cap,
    }


# One factor flips.
chk(
    "one factor flips",
    grade_change_why(row("A", value=0), row("C", value=-1)),
    "value turned negative",
)
chk(
    "one factor turns positive",
    grade_change_why(row("B", sent=0), row("A", sent=1)),
    "earnings read turned positive",
)
chk(
    "factor moves to neutral",
    grade_change_why(row("A", fund=1), row("B", fund=0)),
    "fundamentals moved to neutral",
)

# Multiple factors change: material (weighted) order, value first.
chk(
    "multiple factors",
    grade_change_why(
        row("A", fund=1, value=0, rot=1, sent=1),
        row("C", fund=1, value=-1, rot=0, sent=0),
    ),
    "value turned negative; earnings read moved to neutral; "
    "price strength vs peers moved to neutral",
)

# No stance change but the overall score crosses the grade line.
chk(
    "score crosses, no flip",
    grade_change_why(
        row("B", fund=1, conviction=0.4), row("A", fund=1, conviction=1.2)
    ),
    "no single factor flipped — the overall score crossed the grade line",
)
chk(
    "no flip, no score data",
    grade_change_why(
        {"grade": "B", "stances": {"fund": 1, "value": 0, "rot": 0, "sent": 0}},
        {"grade": "A", "stances": {"fund": 1, "value": 0, "rot": 0, "sent": 0}},
    ),
    "no single factor flipped",
)

# Missing prior factor data: say unavailable, never invent.
chk(
    "missing prior row",
    grade_change_why(None, row("C", value=-1)),
    WHY_UNAVAILABLE,
)
chk(
    "prior stances not stored",
    grade_change_why({"grade": "A"}, row("C", value=-1)),
    WHY_UNAVAILABLE,
)
chk(
    "prior stances incomplete",
    grade_change_why(
        {"grade": "A", "stances": {"fund": 1, "value": 0}}, row("C", value=-1)
    ),
    WHY_UNAVAILABLE,
)

# No grade change: no why.
chk("unchanged grade", grade_change_why(row("B"), row("B", value=-1)), None)

# A newly binding cap with no factor flip is named.
chk(
    "cap newly binds",
    grade_change_why(
        row("A+", fund=-1, sent=1), row("A", fund=-1, sent=1, veto_cap="A")
    ),
    "a negative read capped the grade",
)

if FAIL:
    print("\nFAILURES:")
    for f in FAIL:
        print(" ", f)
    sys.exit(1)
print("\nALL PASS")
