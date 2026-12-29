#!/usr/bin/env python3
"""Single-source catalyst guard events (Ani, Dec 29, 2026).

One events file — dashboard/shared/compose/guard-events.json, fields
date / label / scope / approved_by / date_approved (optional
end_date for multi-day events) — is read by all three guard readers:
dashboard/shared/compose/guard.ts (bundled JSON import),
desk/catalyst_call_guard.py, and desk/risk_transfer.py (both via
this module). Armed window, identical in guard.ts/time.ts: from the
5th NYSE session strictly before the event's first day through the
1st NYSE session strictly after its last day, inclusive of the
non-session days inside that span. Sessions are counted on the NYSE
calendar, never weekdays: the Jan 1, 2027 chip-law event (a holiday)
arms Thu Dec 24, 2026 (5th session before: Dec 31/30/29/28/24)
through Mon Jan 4, 2027 (1st session after).

Only scope "all" events arm the guard (elections / major policy);
FOMC/CPI/jobs/PPI are context and never appear here (test #89).

Deployment: when the desk modules run from a copied files/ directory
outside the repo, the events file is found at the repo path below;
a guard-events.json copied alongside this module also works. If no
readable file is found the guard fails CLOSED (armed, no new buys)
rather than silently naming destinations — trims are unaffected.
"""
import json
from datetime import date, timedelta
from pathlib import Path

# NYSE full-day holidays 2026-2027. Mirror of the table in
# scripts/shadow_intraday_scenarios.py and dashboard/shared/compose/
# time.ts — extend all three before 2028. Early closes (e.g.
# Dec 24, 2026) are sessions and arm/count normally.
NYSE_HOLIDAYS = frozenset(
    "2026-01-01 2026-01-19 2026-02-16 2026-04-03 2026-05-25 2026-06-19 "
    "2026-07-03 2026-09-07 2026-11-26 2026-12-25 2027-01-01 2027-01-18 "
    "2027-02-15 2027-03-26 2027-05-31 2027-06-18 2027-07-05 2027-09-06 "
    "2027-11-25 2027-12-24".split())

GUARD_EVENTS_CANDIDATES = (
    Path(__file__).resolve().parent.parent
    / "dashboard" / "shared" / "compose" / "guard-events.json",
    Path.home() / "workspace" / "stock-system" / "dashboard"
    / "shared" / "compose" / "guard-events.json",
    Path(__file__).resolve().parent / "guard-events.json",
)

SESSIONS_BEFORE = 5
SESSIONS_AFTER = 1


class GuardEventsError(Exception):
    """Guard events file missing/invalid — surfaced, never defaulted."""


def _parse(s):
    return date.fromisoformat(str(s)[:10])


def is_nyse_session(day):
    return day.weekday() < 5 and day.isoformat() not in NYSE_HOLIDAYS


def _session_shift(day, sessions):
    """The date `sessions` NYSE sessions strictly before/after day."""
    step = timedelta(days=1 if sessions > 0 else -1)
    remaining = abs(sessions)
    cur = day
    while remaining:
        cur += step
        if is_nyse_session(cur):
            remaining -= 1
    return cur


def armed_window(event_date, end_date=None):
    """(start, end) calendar dates the guard is armed, inclusive."""
    start = _session_shift(_parse(event_date), -SESSIONS_BEFORE)
    end = _session_shift(_parse(end_date or event_date), SESSIONS_AFTER)
    return start, end


def armed_dates(event):
    """Every calendar date in the event's armed window, ISO strings."""
    start, end = armed_window(event["date"], event.get("end_date"))
    out, cur = [], start
    while cur <= end:
        out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def load_guard_events(path=None):
    """Guard events (scope "all" only) from the single events file."""
    candidates = [Path(path)] if path else list(GUARD_EVENTS_CANDIDATES)
    for cand in candidates:
        if not cand.exists():
            continue
        try:
            doc = json.loads(cand.read_text())
        except (OSError, ValueError) as exc:
            raise GuardEventsError(
                f"guard events file unreadable: {cand}: {exc}") from exc
        rows = doc.get("events") if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            raise GuardEventsError(
                f"guard events file has no events list: {cand}")
        events = []
        for row in rows:
            # Fail closed on ANY malformed row (Dec 29, 2026): a
            # mistyped scope or missing label must arm the guard,
            # never silently drop the event and disarm it.
            if not isinstance(row, dict):
                raise GuardEventsError(
                    f"guard event not an object: {row!r} ({cand})")
            for field in ("date", "label", "scope",
                          "approved_by", "date_approved"):
                if not isinstance(row.get(field), str) or not row[field].strip():
                    raise GuardEventsError(
                        f"guard event missing {field}: {row!r} ({cand})")
            if row["scope"] != "all":
                raise GuardEventsError(
                    f"guard event scope must be 'all', got "
                    f"{row['scope']!r}: {row!r} ({cand})")
            _parse(row["date"])
            if row.get("end_date"):
                _parse(row["end_date"])
            _parse(row["date_approved"])
            events.append(row)
        return events
    raise GuardEventsError(
        "guard events file not found (looked in: "
        + ", ".join(str(c) for c in candidates) + ")")


def guard_status(as_of, events=None):
    """Guard state on `as_of` (date or ISO string).

    Returns {armed, armed_events: [{date,label,armed_from,
    armed_through}], notice, text}. `notice` is the
    "no guard event on file after <date>" line once every event's
    armed window has passed (or the file is empty). A missing or
    unreadable file fails closed: armed, with the reason in `text`.
    """
    day = _parse(as_of)
    if events is None:
        try:
            events = load_guard_events()
        except (GuardEventsError, ValueError) as exc:
            text = (f"guard on, no new buys — {exc}; failing closed, "
                    f"no destination named; trims unaffected")
            return {"armed": True, "armed_events": [], "notice": None,
                    "text": text}
    armed_events = []
    last_event_date = None
    any_window_open_or_future = False
    for event in events:
        start, end = armed_window(event["date"], event.get("end_date"))
        if last_event_date is None or event["date"] > last_event_date:
            last_event_date = event["date"]
        if end >= day:
            any_window_open_or_future = True
        if start <= day <= end:
            armed_events.append({
                "date": event["date"], "label": event["label"],
                "armed_from": start.isoformat(),
                "armed_through": end.isoformat(),
            })
    notice = None
    if not any_window_open_or_future:
        notice = (f"no guard event on file after {last_event_date}"
                  if last_event_date else
                  "no guard event on file")
    if armed_events:
        names = "; ".join(
            f"{e['label']} (armed {e['armed_from']} through "
            f"{e['armed_through']})" for e in armed_events)
        text = (f"guard on, no new buys — {names}; "
                f"no destination named; trims unaffected")
    elif notice:
        text = f"guard off — {notice}"
    else:
        nxt = min(events, key=lambda e: e["date"])
        start, end = armed_window(nxt["date"], nxt.get("end_date"))
        text = (f"guard off — next guard event {nxt['date']} "
                f"({nxt['label']}), armed {start.isoformat()} "
                f"through {end.isoformat()}")
    return {"armed": bool(armed_events), "armed_events": armed_events,
            "notice": notice, "text": text}
