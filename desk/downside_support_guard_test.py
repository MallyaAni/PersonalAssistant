#!/usr/bin/env python3
"""Regression tests for downside_support_guard.py.

Fixture is the Dec 17, 2026 SNDK case (zones as_of Dec 16 close):
close $92.01, first daily support $64.62-$69.82 (24.1% below),
nearer references daily pivot $90.48 / S1 $88.38 / S2 $84.76 /
weekly inside-zone low $83.79 (weekly support $57.79-$71.46).
Synthetic zones data so the tests do not drift with the live file.
Run: python3 files/downside_support_guard_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from downside_support_guard import check_downside_support_text

ZONES = {"tickers": {
    # The Dec 17 SNDK gap, verbatim from zones_trendlines.json.
    "SNDK": {
        "last_close": 92.01,
        "support_zones": [{"lo": 64.62, "hi": 69.82},
                          {"lo": 22.88, "hi": 24.94}],
        "pivots_day": {"p": 90.48, "s1": 88.38, "s2": 84.76},
        "zones_weekly": {
            "inside": [{"lo": 83.79, "hi": 97.46}],
            "support": [{"lo": 57.79, "hi": 71.46}]},
    },
    # Control: first daily support within 10% of the close.
    "AAA": {
        "last_close": 100.0,
        "support_zones": [{"lo": 92.0, "hi": 95.0}],
        "pivots_day": {"p": 99.0, "s1": 97.0, "s2": 94.0},
        "zones_weekly": {"inside": [], "support": []},
    },
    # Control: far daily support but no nearer reference in file
    # (pivots above the close, no weekly zones).
    "CCC": {
        "last_close": 100.0,
        "support_zones": [{"lo": 70.0, "hi": 75.0}],
        "pivots_day": {"p": 101.0, "s1": 100.5, "s2": 100.2},
        "zones_weekly": {"inside": [], "support": []},
    },
    # Weekly support is the only nearer reference.
    "DDD": {
        "last_close": 100.0,
        "support_zones": [{"lo": 70.0, "hi": 75.0}],
        "pivots_day": {"p": 101.0, "s1": 100.5, "s2": 100.2},
        "zones_weekly": {"inside": [],
                         "support": [{"lo": 88.0, "hi": 92.0}]},
    },
}}

passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {extra}")


def blocked(text, ticker="SNDK"):
    f = check_downside_support_text(text, ZONES)
    return len(f) == 1 and f[0]["where"] == ticker


def clean(text):
    return check_downside_support_text(text, ZONES) == []


# 1. The Dec 17 failure: far daily zone cited as the support.
f = check_downside_support_text(
    "SNDK support is far below at $64.62-$69.82.", ZONES)
check("dec17 far-only SNDK support blocked",
      len(f) == 1 and f[0]["where"] == "SNDK", str(f))
check("finding names the nearer references",
      f and "$90.48" in f[0]["detail"] and "$88.38" in f[0]["detail"]
      and "$83.79" in f[0]["detail"], str(f))

# 2. Honest framing: nearer first, far zone labeled deeper. Passes.
check("nearer first + deeper far zone passes", clean(
    "SNDK downside: first $90.48 pivot / $88.38 S1, then $83.79 "
    "weekly-zone low; deeper floor $64.62-$69.82 only if the whole "
    "congestion band fails."))

# 3. Nearer reference cited alone passes.
check("nearer cited alone passes", clean(
    "SNDK support first at $90.48 pivot, then $88.38 S1."))

# 4. No downside language passes, even citing the far zone as a
#    plain level with no support/downside framing.
check("no downside language passes", clean(
    "SNDK closed $92.01. Daily zone on the board: $64.62-$69.82."))

# 5. Support within 10% of the close: citing it alone passes.
check("support within 10% passes", clean(
    "AAA support is $92.00-$95.00, floor nearby."))

# 6. Far zone first, nearer after: still blocked (first downside).
check("far cited before nearer blocked", blocked(
    "SNDK support $64.62-$69.82 is the deeper floor; nearer pivot "
    "$90.48."))

# 7. Nearer first but far zone with no deeper label: blocked.
check("far zone without deeper label blocked", blocked(
    "SNDK support $90.48 pivot first, then $64.62-$69.82."))

# 8. Downside language with no citation at all: blocked.
check("air-below framing with no citation blocked", blocked(
    "SNDK has a lot of air below here, downside is wide open."))

# 9. Rounded nearer quotes count (tolerance $0.50 / 1%).
check("rounded nearer quotes pass", clean(
    "SNDK support at the $90 pivot and $88 S1; deeper floor "
    "$64.62-$69.82."))

# 10. An invented level that matches no nearer reference does not
#     satisfy the guard.
check("invented level does not satisfy", blocked(
    "SNDK support at $86.50, plenty of room above it."))

# 11. Single price inside the far zone counts as citing it.
check("price inside far zone blocked", blocked(
    "SNDK could drop to $67 support."))

# 12. 'drop to' a nearer reference passes.
check("drop to nearer reference passes", clean(
    "SNDK could drop to $88.38 S1 first."))

# 13. Far daily support but no nearer reference in file: passes.
check("no nearer reference in file passes", clean(
    "CCC support is far below at $70.00-$75.00."))

# 14. Weekly support as the only nearer reference.
check("weekly-support nearer cited passes", clean(
    "DDD support first at $92.00 weekly; deeper floor "
    "$70.00-$75.00."))
check("weekly-support nearer skipped blocked", blocked(
    "DDD support is far below at $70.00-$75.00.", ticker="DDD"))

# 14b. SNDK weekly support $57.79-$71.46 overlaps the far daily
#      zone — same floor, not a nearer reference. Citing its hi
#      alone does not satisfy the guard.
check("overlapping weekly support hi does not satisfy", blocked(
    "SNDK support at $71.46 weekly."))

# 15. Attribution: downside language about another name does not
#     trigger SNDK, and another name's nearer citation does not
#     satisfy SNDK.
check("other ticker's downside framing does not trigger SNDK",
      clean("AAA support is $92.00-$95.00. SNDK closed $92.01."))
check("other ticker's citation does not satisfy SNDK", blocked(
    "AAA support first at $99.00 pivot. "
    "SNDK support is far below at $64.62-$69.82."))

# 16. Carry-forward: downside sentence after the ticker headline
#     is still attributed to that ticker.
check("headline carry-forward attribution blocked", blocked(
    "SNDK into MU earnings tonight.\n"
    "Support is far below at $64.62-$69.82."))
check("headline carry-forward honest framing passes", clean(
    "SNDK into MU earnings tonight.\n"
    "Downside first hits $90.48 pivot / $88.38 S1, then $83.79; "
    "deeper floor $64.62-$69.82."))

print(f"\n{passed}/{passed + failed} assertions pass")
sys.exit(1 if failed else 0)
