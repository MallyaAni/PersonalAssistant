#!/usr/bin/env python3
"""Guard-events parity tests (Ani, Dec 29, 2026).

All three readers of the single guard-events file
(dashboard/shared/compose/guard-events.json) must arm on the same
dates: guard.ts (pinned in dashboard/shared/compose/compose.test.ts
with the identical window), catalyst_call_guard.py, and
risk_transfer.py (both via desk/guard_events.py, checked here).
Armed window counts NYSE sessions, not weekdays: the Jan 1, 2027
chip-law event arms Thu Dec 24, 2026 through Mon Jan 4, 2027.
Run: python3 desk/guard_events_test.py
"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalyst_call_guard as ccg
import guard_events as ge
import risk_transfer as rt

EXPECTED_ARMED = [
    "2026-12-24", "2026-12-25", "2026-12-26", "2026-12-27",
    "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31",
    "2027-01-01", "2027-01-02", "2027-01-03", "2027-01-04",
]


def test_single_file_chip_event():
    events = ge.load_guard_events()
    assert len(events) == 1, events
    e = events[0]
    assert e["date"] == "2027-01-01" and e["scope"] == "all", e
    assert e["approved_by"] == "Ani", e
    assert e["date_approved"] == "2026-12-29", e
    assert "Chip law" in e["label"], e


def test_armed_window_counts_nyse_sessions():
    start, end = ge.armed_window("2027-01-01")
    assert (start.isoformat(), end.isoformat()) == \
        ("2026-12-24", "2027-01-04"), (start, end)
    # Dec 24 is an early-close session; Dec 25 / Jan 1 are holidays.
    assert ge.is_nyse_session(date(2026, 12, 24)) is True
    assert ge.is_nyse_session(date(2026, 12, 25)) is False
    assert ge.is_nyse_session(date(2027, 1, 1)) is False
    assert ge.armed_dates(ge.load_guard_events()[0]) == EXPECTED_ARMED


def test_all_python_readers_agree_on_armed_dates():
    day = date(2026, 12, 20)
    while day <= date(2027, 1, 8):
        iso = day.isoformat()
        expected = iso in EXPECTED_ARMED
        assert ge.guard_status(iso)["armed"] is expected, iso
        assert ccg.guard_status(day)["armed"] is expected, iso
        assert rt.guard_status(iso)["armed"] is expected, iso
        day += timedelta(days=1)


def test_guard_texts():
    armed = ge.guard_status("2026-12-29")
    assert armed["text"].startswith("guard on, no new buys"), armed
    assert "armed 2026-12-24 through 2027-01-04" in armed["text"]
    assert "trims unaffected" in armed["text"]
    before = ge.guard_status("2026-12-23")
    assert before["armed"] is False and before["notice"] is None
    after = ge.guard_status("2027-01-05")
    assert after["armed"] is False
    assert after["notice"] == "no guard event on file after 2027-01-01"
    assert after["text"] == \
        "guard off — no guard event on file after 2027-01-01"


def test_missing_file_fails_closed():
    # A missing file must arm (fail closed), not disarm.
    orig = ge.GUARD_EVENTS_CANDIDATES
    try:
        ge.GUARD_EVENTS_CANDIDATES = (Path("/nonexistent/guard-events.json"),)
        status = ge.guard_status("2026-12-29")
    finally:
        ge.GUARD_EVENTS_CANDIDATES = orig
    assert status["armed"] is True, status
    assert status["text"].startswith("guard on, no new buys"), status


def test_bad_guard_file_fails_closed():
    import json, tempfile
    good = {"date": "2027-01-01", "label": "x", "scope": "all",
            "approved_by": "Ani", "date_approved": "2026-12-29"}
    for bad in (dict(good, scope="al"), dict(good, label=""),
                {k: v for k, v in good.items() if k != "label"},
                dict(good, date="not-a-date")):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "guard-events.json"
            f.write_text(json.dumps({"events": [bad]}))
            orig = ge.GUARD_EVENTS_CANDIDATES
            ge.GUARD_EVENTS_CANDIDATES = (f,)
            try:
                status = ge.guard_status("2026-12-29")
            finally:
                ge.GUARD_EVENTS_CANDIDATES = orig
            assert status["armed"] is True, (bad, status)


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("all guard_events tests passed")
