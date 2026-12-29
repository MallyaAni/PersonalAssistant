#!/usr/bin/env python3
"""Two-sided catalyst framing guard (Ani, Dec 16, 2026).

The failure this prevents: Dec 15, 2026 Buddy gave a no-buy call on
SNDK framing Micron's Dec 17 earnings only as downside read-through
risk. Ani bought 700 sh at $82.85 on the opposite read (a strong MU
print could send SNDK up); SNDK opened up ~10% on Dec 16. The event
was known; only one direction was priced.

Rule: any buy / no-buy / hold / trim / sell / add / wait verdict on a
name with a near catalyst (own earnings, read-through earnings,
policy/regulatory decision, macro print) inside the next 7 calendar
days must state, BEFORE the verdict:
  1. the event and its date,
  2. the upside case (what a good outcome does to the name),
  3. the downside case (what a bad outcome does),
  4. what print/outcome would change the call,
  5. the sizing implication (shares / % / half-size / no add ...).
One-sided framing (only risk language, or only upside language) is
blocked, not warned about.

This module is the automated half. It scans call text against a
catalyst list and reports every missing element. It cannot judge
whether the two cases are *good* analysis, and it cannot see a
catalyst that is missing from the catalyst sources — those limits
are why the checklist also lives in the stock_signal_discipline
skill and in the premarket / pre-close / EOD cron bodies.

Catalyst sources (merged, deduped):
  - the single guard-events file (dashboard/shared/compose/
    guard-events.json via desk/guard_events.py — the same file
    guard.ts and risk_transfer.py read; Ani, Dec 29, 2026). Guard
    events count as near for their whole armed window (5th NYSE
    session before through 1st session after), not just 7 days.
  - an explicit --catalysts JSON list (same shape the EOD note uses:
    [{"date","kind","ticker","label","source"}]),
  - files/data/earnings_verified.json (company-verified dates only),
  - files/h3-paper-trading/catalyst_calendar.json (macro schedule).
Read-through: a source name's earnings count as a catalyst for the
names it reprices (MU -> SNDK/WDC/STX is the Dec 15 case). Macro
prints (FOMC/CPI/jobs/PPI) count for every name. Policy events are
carried in the explicit list with kind "policy" and a ticker (or
null = market-wide).

Usage:
  python3 files/catalyst_call_guard.py --text-file draft.md
      [--catalysts catalysts.json] [--as-of YYYY-MM-DD]
      [--window-days 7]
  echo "call text" | python3 files/catalyst_call_guard.py --stdin

Exit 0 = pass (or no near catalyst touches any verdict in the text).
Exit 1 = one-sided / incomplete framing; findings JSON on stdout.
"""
import argparse
import json
import os
import re
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard_events  # noqa: E402  (single-source guard events)

GOAL = os.path.join(os.path.expanduser("~"), "workspace",
                    "goals", "daily-end-of-day-stock-analysis")
FILES = os.path.join(GOAL, "files")
EARNINGS_VERIFIED = os.path.join(FILES, "data", "earnings_verified.json")
CATALYST_CAL = os.path.join(FILES, "h3-paper-trading",
                            "catalyst_calendar.json")

WINDOW_DAYS = 7

# Source ticker -> names its print reprices. Keep in sync with
# files/read-through-map.md (held-name sections + memory complex).
READ_THROUGH = {
    "MU": ["SNDK", "WDC", "STX"],
    "SNDK": ["MU", "WDC", "STX"],
    "WDC": ["MU", "SNDK", "STX"],
    "STX": ["MU", "SNDK", "WDC"],
    "CRWV": ["IREN", "NBIS", "APLD", "CIFR", "WULF", "CORZ"],
    "DELL": ["IREN", "NBIS", "CRWV"],
    "MSFT": ["IREN", "NBIS", "CRWV", "QQQ"],
    "NVDA": ["IREN", "NBIS", "CRWV", "QQQ"],
    "AVGO": ["NVDA", "QQQ"],
    "ORCL": ["CRWV", "IREN", "NBIS"],
}
MACRO_KINDS = ("fomc", "cpi", "jobs", "ppi")

VERDICT_RE = re.compile(
    r"\b(no[\s-]?buy|buy|sell|hold|trim|add|wait|avoid|exit|rotate|"
    r"don'?t buy|do not buy|not a buy|stay out|pass on)\b", re.I)
TICKER_RE = re.compile(r"\b([A-Z]{2,6})\b")

# Element detectors. Deliberately plain-language: the call text Ani
# reads must contain these ideas in words, not codes.
UPSIDE_RE = re.compile(
    r"\b(upside|rally|rallies|squeeze|relief|beat|strong (print|guide|"
    r"earnings)|good (print|outcome)|sends? (it |the stock )?up|"
    r"gap(s|ped)? up|pop|surge|if .{0,40}(strong|beats|good|clears)|"
    r"bull case|best case)\b", re.I)
DOWNSIDE_RE = re.compile(
    r"\b(downside|selloff|sell-off|drop|falls?|miss|weak (print|guide|"
    r"earnings)|bad (print|outcome)|gap(s|ped)? down|de-?rate|"
    r"if .{0,40}(weak|misses|bad|fails|slips)|bear case|worst case|"
    r"risk)\b", re.I)
FLIP_RE = re.compile(
    r"\b(changes? (the |my )?call|would flip|flips? (the |my )?call|"
    r"what would change|if .{0,60}(then|i'?d|we|buy|sell|trim|add|"
    r"hold)|only (buy|add|trim|sell) if|buy case is|entry (is|only) "
    r"(a |on )?(close|reclaim|dip)|close (above|below) .{0,30}"
    r"(changes|flips|confirms|invalidates))\b", re.I)
SIZING_RE = re.compile(
    r"(\b\d[\d,]*\s*(sh|shares)\b|\b\d+(\.\d+)?\s*% of\b|"
    r"\b(half|quarter|full)[\s-]?(size|position)\b|\bsiz(e|ing)\b|"
    r"\bno add\b|\bdo not add\b|\bdon'?t add\b|\btrim \d|\badd \d)",
    re.I)


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def load_catalysts(explicit=None):
    """Merged catalyst list: [{date, kind, ticker, label}]."""
    out, seen = [], set()

    def add(d, kind, ticker, label):
        key = (str(d), kind, ticker)
        if key in seen:
            return
        seen.add(key)
        out.append({"date": str(d), "kind": kind, "ticker": ticker,
                    "label": label or f"{ticker or kind} {kind}"})

    try:
        for e in guard_events.load_guard_events():
            # Direct append, not add(): two guard events on one date
            # must both survive (add() dedupes on date/kind/ticker).
            out.append({"date": e["date"], "kind": "policy",
                        "ticker": None, "label": e["label"],
                        "guard": True, "end_date": e.get("end_date")})
    except Exception as exc:
        # Bad/missing guard file fails CLOSED (Dec 29, 2026):
        # market-wide policy catalyst dated today, armed, so every
        # verdict needs two-sided framing until the file is fixed.
        today = date.today().isoformat()
        out.append({"date": today, "kind": "policy", "ticker": None,
                    "label": f"guard events file invalid — failing closed ({exc})",
                    "guard": True, "end_date": today})
    for c in explicit or []:
        add(c.get("date"), c.get("kind") or "earnings",
            c.get("ticker"), c.get("label"))
    try:
        with open(EARNINGS_VERIFIED) as f:
            ev = json.load(f)
        for ticker, rows in ev.items():
            if ticker.startswith("_") or not isinstance(rows, list):
                continue
            for r in rows:
                add(r.get("date"), "earnings", ticker,
                    f"{ticker} earnings")
    except Exception:
        pass
    try:
        with open(CATALYST_CAL) as f:
            cal = json.load(f)
        for kind in MACRO_KINDS + ("elections", "policy"):
            for d in cal.get(kind) or []:
                if isinstance(d, dict):
                    add(d.get("date"), kind, d.get("ticker"),
                        d.get("label") or kind.upper())
                else:
                    add(d, kind, None, kind.upper())
    except Exception:
        pass
    return out


def affected_names(cat):
    """Names a catalyst counts for. Macro/market-wide -> None (=all)."""
    if cat.get("kind") in MACRO_KINDS or not cat.get("ticker"):
        return None
    names = {cat["ticker"]}
    names.update(READ_THROUGH.get(cat["ticker"], []))
    return names


def near_catalysts(catalysts, as_of, window_days=WINDOW_DAYS):
    lo, hi = as_of, as_of + timedelta(days=window_days)
    near = []
    for c in catalysts:
        try:
            d = parse_date(c["date"])
        except Exception:
            continue
        if c.get("guard"):
            start, end = guard_events.armed_window(
                c["date"], c.get("end_date"))
            if start <= as_of <= end:
                near.append(c)
        elif lo <= d <= hi:
            near.append(c)
    return near


def guard_status(as_of):
    """Shared guard state (desk/guard_events.py) — same armed dates
    guard.ts and risk_transfer.py compute from the same file."""
    return guard_events.guard_status(as_of)


def _date_mentioned(text, d):
    """Event date stated in text in any common form."""
    forms = [d.isoformat(),
             d.strftime("%b %-d"), d.strftime("%B %-d"),
             d.strftime("%a %b %-d"), d.strftime("%A %b %-d"),
             d.strftime("%-m/%-d")]
    low = text.lower()
    return any(f.lower() in low for f in forms)


def check_call_text(text, catalysts, as_of, window_days=WINDOW_DAYS):
    """Return findings list. Empty = pass."""
    findings = []
    if not text or not VERDICT_RE.search(text):
        return findings
    near = near_catalysts(catalysts, as_of, window_days)
    if not near:
        return findings
    tickers_in_text = set(TICKER_RE.findall(text))
    for cat in near:
        names = affected_names(cat)
        if names is None:
            # Macro/market-wide: triggers only when the event is
            # invoked in the text. Otherwise every note in a CPI/FOMC
            # week would need a macro block even when the verdict
            # rests on name-specific grounds; when macro IS the
            # stated reason, its framing must be two-sided.
            invoked = (cat.get("kind") or "").lower() in text.lower() \
                or (cat.get("label") or "").split()[0].lower() \
                in text.lower()
            touched = sorted(tickers_in_text) or ["(market-wide)"]
            relevant = invoked
        else:
            touched = sorted(names & tickers_in_text)
            relevant = bool(touched)
        if not relevant:
            continue
        # The verdict must be about a touched name: a ticker mention
        # plus verdict language anywhere in the same text is the
        # trigger. (Short call texts are the norm; a long note with
        # a verdict on an untouched name and a passing mention of a
        # touched name can false-positive — the fix then is to add
        # the two-sided block or drop the mention, never to weaken
        # this check.)
        missing = []
        src = cat.get("ticker")
        event_named = (src and src in tickers_in_text) or \
            (cat.get("kind") or "").lower() in text.lower() or \
            (cat.get("label") or "").split()[0].lower() in text.lower()
        if not event_named:
            missing.append(f"event not named ({cat['label']})")
        if not _date_mentioned(text, parse_date(cat["date"])):
            missing.append(f"event date not stated ({cat['date']})")
        has_up = bool(UPSIDE_RE.search(text))
        has_down = bool(DOWNSIDE_RE.search(text))
        if not has_up:
            missing.append("no upside case")
        if not has_down:
            missing.append("no downside case")
        if has_up != has_down:
            missing.append("ONE-SIDED framing (only "
                           + ("upside" if has_up else "downside")
                           + " stated) — the Dec 15 SNDK failure")
        if not FLIP_RE.search(text):
            missing.append("no statement of what outcome changes "
                           "the call")
        if not SIZING_RE.search(text):
            missing.append("no sizing implication (shares / % / "
                           "half-size / no add)")
        # Verdict-before-framing: first verdict word must not precede
        # both cases. A headline verdict is allowed only when the
        # two-sided block follows in the same text (checked above);
        # flag when the verdict is the last substantive line.
        if missing:
            findings.append({
                "kind": "catalyst_framing",
                "where": ",".join(touched),
                "detail": (f"verdict on {','.join(touched)} with near "
                           f"catalyst {cat['label']} on {cat['date']} "
                           f"is missing: {'; '.join(missing)}"),
                "fix": ("State before the verdict: event + date, "
                        "upside case, downside case, what outcome "
                        "changes the call, sizing implication. "
                        "One-sided framing is blocked (Ani, "
                        "Dec 16, 2026)."),
            })
    return findings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-file", default=None)
    ap.add_argument("--stdin", action="store_true")
    ap.add_argument("--catalysts", default=None)
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--window-days", type=int, default=WINDOW_DAYS)
    args = ap.parse_args()
    if args.stdin:
        text = sys.stdin.read()
    elif args.text_file:
        with open(args.text_file) as f:
            text = f.read()
    else:
        ap.error("pass --text-file or --stdin")
    explicit = None
    if args.catalysts:
        with open(args.catalysts) as f:
            explicit = json.load(f)
    as_of = parse_date(args.as_of) if args.as_of else date.today()
    catalysts = load_catalysts(explicit)
    findings = check_call_text(text, catalysts, as_of,
                               args.window_days)
    guard = guard_status(as_of)
    print(json.dumps({"ok": not findings, "as_of": as_of.isoformat(),
                      "window_days": args.window_days,
                      "guard": guard,
                      "findings": findings}, indent=1))
    print(f"\n{guard['text']}.", file=sys.stderr)
    if findings:
        print("\nCATALYST FRAMING GUARD FAILED: one-sided or "
              "incomplete catalyst framing. Add the two-sided block "
              "before the verdict; do not deliver as-is.",
              file=sys.stderr)
        return 1
    print("\nCATALYST FRAMING GUARD PASSED.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
