#!/usr/bin/env python3
"""Regression tests for trend_change (finding 9: unfinished 15m bars
fed the EMA cross). Synthetic bars only."""
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from trend_change import ET, completed_closes


def ts(hour, minute):
    return int(datetime(2026, 12, 29, hour, minute, tzinfo=ET).timestamp())


def main():
    stamps = [ts(9, 30), ts(9, 45), ts(10, 0)]
    closes = [10.0, 10.5, 11.0]

    # 10:07 ET: the 10:00 bar is still forming — excluded.
    ref = datetime(2026, 12, 29, 10, 7, tzinfo=ET)
    assert completed_closes(stamps, closes, ref) == [10.0, 10.5]
    # 10:14:59: still not complete.
    ref = datetime(2026, 12, 29, 10, 14, 59, tzinfo=ET)
    assert completed_closes(stamps, closes, ref) == [10.0, 10.5]
    # 10:15 sharp: the 10:00 bar has completed — included.
    ref = datetime(2026, 12, 29, 10, 15, tzinfo=ET)
    assert completed_closes(stamps, closes, ref) == [10.0, 10.5, 11.0]
    # Replay upto exactly at a bar start: that bar is not yet known.
    ref = datetime(2026, 12, 29, 10, 0, tzinfo=ET)
    assert completed_closes(stamps, closes, ref) == [10.0, 10.5]
    # Naive ref is read as ET, same result.
    assert completed_closes(stamps, closes, datetime(2026, 12, 29, 10, 7)) == [10.0, 10.5]
    # Missing closes are skipped, not zero-filled.
    ref = datetime(2026, 12, 29, 11, 0, tzinfo=ET)
    assert completed_closes(stamps, [10.0, None, 11.0], ref) == [10.0, 11.0]
    # A ref before the first bar completes: nothing.
    assert completed_closes(stamps, closes, ref - timedelta(hours=2)) == []

    print("trend_change completed-bar tests: PASS")


if __name__ == "__main__":
    main()
