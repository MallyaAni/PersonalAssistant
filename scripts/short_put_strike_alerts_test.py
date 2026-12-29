#!/usr/bin/env python3
"""Regression tests for short_put_strike_alerts (finding 7: holding
keys with underscore, e.g. IREN_PUT, were skipped). Synthetic only."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from short_put_strike_alerts import short_put_positions


def main():
    found = short_put_positions({"position_details": {
        # Put keyed "<TICKER>_PUT" next to a shares entry for the
        # same name: must be covered, under the underlying ticker
        # (zones/price lookups downstream key on it).
        "XYZ": {"kind": "shares", "shares": 100},
        "XYZ_PUT": {"kind": "short_put", "contracts": 10, "strike": 20.0,
                    "expiry": "2029-01-19"},
        "ABC": {"kind": "short_put", "contracts": 30, "strike": 20.0,
                "expiry": "2029-01-19"},
        # Closed/placeholder entries stay excluded, underscore or not.
        "DEF_PUT": {"kind": "none", "contracts": 0, "strike": 50.0},
        "GHI": {"kind": "short_put", "contracts": 0, "strike": 50.0},
        "_note": "free-text note, not a position",
    }})
    assert sorted(found) == ["ABC", "XYZ"], found
    assert found["XYZ"] == {"contracts": 10, "strike": 20.0,
                            "expiry": "2029-01-19"}, found["XYZ"]
    assert found["ABC"]["contracts"] == 30

    assert short_put_positions({}) == {}
    assert short_put_positions({"position_details": None}) == {}

    print("short_put_strike_alerts underscore-key tests: PASS")


if __name__ == "__main__":
    main()
