#!/usr/bin/env python3
"""Regression tests for buy_line_alerts (finding 6: fixed winter
timezone + earnings file layout mismatch). Synthetic data only."""
import os
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buy_line_alerts import BEST_BUYS_ENABLED, ET, bars_of, catalyst_from_data


def main():
    assert BEST_BUYS_ENABLED is False  # #143 fail; live pings silent
    # ET must follow DST: EST (-5) in winter, EDT (-4) after the
    # Mar 14, 2027 spring-forward. A fixed -05:00 read every summer
    # bar an hour late.
    assert datetime(2027, 1, 15, 9, 30, tzinfo=ET).utcoffset() == timedelta(hours=-5)
    assert datetime(2027, 3, 15, 9, 30, tzinfo=ET).utcoffset() == timedelta(hours=-4)
    assert datetime(2027, 7, 1, 9, 30, tzinfo=ET).utcoffset() == timedelta(hours=-4)

    # A 09:30 ET summer bar lands at minute 570, not 630.
    ts = int(datetime(2027, 7, 1, 9, 30, tzinfo=ET).timestamp())
    result = {"timestamp": [ts],
              "indicators": {"quote": [{"close": [10.0], "high": [10.0],
                                         "low": [10.0], "volume": [100]}]}}
    bars = bars_of(result, "2027-07-01")
    assert bars and bars[0]["minutes"] == 570 and bars[0]["time"] == "09:30", bars

    today = date(2026, 12, 29)
    # Actual earnings_verified.json shape: {TICKER: [{date, ...}]},
    # plus a "_note" string that must not break parsing.
    actual = {"XYZ": [{"date": "2027-01-04", "timing": "AMC"}],
              "ABC": [{"date": "2026-12-30", "timing": "AMC"}],
              "_note": "company-verified dates only"}
    assert catalyst_from_data(actual, "XYZ", today) == "XYZ earnings 2027-01-04"
    assert catalyst_from_data(actual, "ABC", today) == "ABC earnings 2026-12-30"
    # Outside the 7-day window, past, and unknown ticker: no note.
    assert catalyst_from_data({"XYZ": [{"date": "2027-01-20"}]}, "XYZ", today) is None
    assert catalyst_from_data({"XYZ": [{"date": "2026-12-01"}]}, "XYZ", today) is None
    assert catalyst_from_data(actual, "ZZZ", today) is None
    # Nearest upcoming date wins when several are listed.
    multi = {"XYZ": [{"date": "2027-01-05"}, {"date": "2027-01-02"}]}
    assert catalyst_from_data(multi, "XYZ", today) == "XYZ earnings 2027-01-02"
    # Legacy row shape still accepted.
    legacy = [{"ticker": "XYZ", "eventDate": "2027-01-03"}]
    assert catalyst_from_data(legacy, "XYZ", today) == "XYZ earnings 2027-01-03"
    assert catalyst_from_data({"earnings": legacy}, "XYZ", today) == "XYZ earnings 2027-01-03"
    # Garbage in, None out (never raises into the alert path).
    assert catalyst_from_data(None, "XYZ", today) is None
    assert catalyst_from_data({"XYZ": "nope"}, "XYZ", today) is None

    print("buy_line_alerts tests: PASS (DST offsets, summer bar minutes, "
          "earnings shape/window/legacy)")


if __name__ == "__main__":
    main()
