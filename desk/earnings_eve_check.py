#!/usr/bin/env python3
"""Earnings-eve decision ping (Ani, 2026-12-06).

When a held name reports earnings on the NEXT trading day, the day-before
runs (pre-close check step 2e, EOD note section 0f) must lead with a
decision line while Ani can still act. This script is the shared check
both runs call: it prints the ping lines (stdout) only when a name is
due, and nothing otherwise. Dedupe lives in
hidden_files/earnings-eve-state.json, keyed by ticker|earnings-date, so
a name pings exactly once per eve across both runs.

Gates, all mandatory:
  * VERIFIED DATES ONLY. A date pings only if it is recorded in
    files/data/earnings_verified.json — company-sourced dates (the
    company's own press release / IR / earnings-call statement). The
    Yahoo-sourced dates in files/data/earnings_dates.json alone NEVER
    ping (the 2026-11-30 CRDO failure: Yahoo carried Nov 30, Credo's
    own release said Dec 1, and the wrong date flowed into a live
    decision).
  * TRACKING EXCLUSIONS (Ani, 2026-12-06 — same rules as
    hidden_files/overnight_level_alerts.py, applied to the structured
    position_details map in current-holdings.json): small positions
    (shares worth less than SMALL_POSITION_MAX_USD at the zones file's
    last close — AVAV's single share is the standing case) and very
    long-term sold puts (expiry more than LONG_PUT_MIN_MONTHS months
    out — the ASTS Jan 2029 puts) never ping.
  * Trading-day arithmetic goes through ~/hooks/scripts/
    market-calendar.sh (weekends + the hardcoded NYSE holiday table),
    never hand-rolled weekday math alone.

Price, operative support, distance and quality come from
files/zones_trendlines.json (last_close) and files/trim_context.py
(compute_context, imported — never reimplemented), exactly as the
risk-transfer engine reads them. The operative support is the engine's
own definition (risk_transfer.operative_support: support_zones +
inside_zone, judged at the last close).

Ping format (2 lines per name, house alert format):
  Earnings eve — ORCL reports tomorrow (after the close). 600 sh,
  price $97.52, support $97.29–$99.87 (inside the zone, established).
  Decide before the print: hold, trim, or ride it.

Usage:
  earnings_eve_check.py [--run LABEL] [--today YYYY-MM-DD]
                        [--dry-run] [--trace]
  Path overrides for testing: --holdings --earnings --verified
  --zones --state. Exit 0 on a clean evaluation (pings or silence);
  non-zero only on unreadable inputs.
"""
import argparse
import calendar
import importlib.util
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")

BASE = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis"
DEFAULT_HOLDINGS = f"{BASE}/hidden_files/current-holdings.json"
DEFAULT_EARNINGS = f"{BASE}/files/data/earnings_dates.json"
DEFAULT_VERIFIED = f"{BASE}/files/data/earnings_verified.json"
DEFAULT_ZONES = f"{BASE}/files/zones_trendlines.json"
DEFAULT_STATE = f"{BASE}/hidden_files/earnings-eve-state.json"
CALENDAR_SH = "/home/hatch/hooks/scripts/market-calendar.sh"

# Tracking exclusions — Ani, 2026-12-06 (identical constants and
# semantics to hidden_files/overnight_level_alerts.py).
SMALL_POSITION_MAX_USD = 1000.0
LONG_PUT_MIN_MONTHS = 12

_spec = importlib.util.spec_from_file_location(
    "trim_context", f"{BASE}/files/trim_context.py")
trim_context = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(trim_context)


def load_json(path):
    with open(path) as f:
        return json.load(f)


def save_json_atomic(path, doc):
    tmp = f"{path}.tmp"
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=1)
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# NYSE calendar — via ~/hooks/scripts/market-calendar.sh, the shared gate.
# ---------------------------------------------------------------------------

def mc_status(d):
    out = subprocess.run(
        ["bash", CALENDAR_SH, d.isoformat()],
        capture_output=True, text=True, timeout=15)
    return json.loads(out.stdout)["status"]


def is_trading_day(d):
    return d.weekday() < 5 and mc_status(d) != "holiday"


def next_trading_day(d):
    d = d + timedelta(days=1)
    while not is_trading_day(d):
        d += timedelta(days=1)
    return d


def prev_trading_day(d):
    d = d - timedelta(days=1)
    while not is_trading_day(d):
        d -= timedelta(days=1)
    return d


# ---------------------------------------------------------------------------
# Exclusions — Ani, 2026-12-06 (same semantics as overnight_level_alerts.py;
# the price basis here is the zones file's last close).
# ---------------------------------------------------------------------------

def add_months(d, months):
    total = (d.year * 12 + (d.month - 1)) + months
    year, month0 = divmod(total, 12)
    month = month0 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def exclusion_reason(ticker, holdings_doc, zones_entry, today):
    """Short reason string when the name must not ping, else None.
    No structured details -> not excluded (evaluate as before)."""
    details = (holdings_doc.get("position_details") or {}).get(ticker)
    if not details:
        return None
    kind = details.get("kind")
    if kind == "short_put":
        expiry = details.get("expiry")
        if not expiry:
            return None
        try:
            exp = date.fromisoformat(expiry)
        except ValueError:
            return None
        if exp > add_months(today, LONG_PUT_MIN_MONTHS):
            return (f"very long-term sold put (expiry {expiry}, more "
                    f"than {LONG_PUT_MIN_MONTHS} months out)")
        return None
    if kind == "shares":
        shares = details.get("shares")
        if shares is None or zones_entry is None:
            return None
        price = zones_entry.get("last_close")
        if price is None:
            return None
        value = float(shares) * float(price)
        if value < SMALL_POSITION_MAX_USD:
            return (f"small position ({shares} sh x ${float(price):.2f} = "
                    f"${value:,.0f} < ${SMALL_POSITION_MAX_USD:,.0f})")
    return None


# ---------------------------------------------------------------------------
# Operative support — the risk-transfer engine's definition
# (risk_transfer.operative_support), judged at the zones file's last close.
# ---------------------------------------------------------------------------

def operative_support(entry, price):
    zones = list(entry.get("support_zones", []))
    zones += list(entry.get("inside_zone", []))
    if not zones:
        return None
    for z in zones:
        if float(z["lo"]) <= price <= float(z["hi"]):
            return z
    below = [z for z in zones if float(z["hi"]) < price]
    if below:
        return max(below, key=lambda z: float(z["hi"]))
    return min(zones, key=lambda z: float(z["lo"]))


def support_clause(ticker, entry, price):
    zone = operative_support(entry, price)
    if zone is None:
        return None
    lo, hi = float(zone["lo"]), float(zone["hi"])
    touches = zone.get("touches")
    try:
        ctx = trim_context.compute_context(ticker, lo=lo, hi=hi, price=price)
        quality = ctx["level"]["quality"]
        state = ctx["position"]["state"]
        dist = ctx["position"]["distance_atr"]
    except Exception:
        quality, state, dist = None, None, None
    zone_txt = f"${lo:.2f}–${hi:.2f}" if lo != hi else f"${lo:.2f}"
    if state == "inside_zone":
        detail = "inside the zone"
    elif state == "above_zone" and dist is not None:
        detail = f"{dist:.1f} ATR away"
    elif state == "below_zone":
        detail = "price below it"
    else:
        detail = None
    bits = [b for b in (detail, quality) if b]
    if touches is not None and state is None:
        bits.append(f"{touches} touches")
    return f"support {zone_txt} ({', '.join(bits)})" if bits else \
        f"support {zone_txt}"


def position_text(details):
    if not details:
        return None
    if details.get("kind") == "shares" and details.get("shares") is not None:
        return f"{int(details['shares']):,} sh"
    if details.get("kind") == "short_put":
        return (f"short {details.get('contracts')} contracts "
                f"${details.get('strike')} puts exp {details.get('expiry')}")
    return None


TIMING_TEXT = {"AMC": " (after the close)", "BMO": " (before the open)"}


def evaluate(today, holdings, earnings, verified, zones):
    """Returns (due, rows).
    due: [{ticker, earnings_date, lines}] — names whose verified earnings
    date is the next trading day, not excluded, in holdings-map order.
    rows: per-held-ticker trace dicts for --trace."""
    zones_t = (zones or {}).get("tickers", {})
    nxt = next_trading_day(today)
    due, rows = [], []
    for ticker in holdings.get("tickers", {}):
        details = (holdings.get("position_details") or {}).get(ticker)
        entry = zones_t.get(ticker)
        row = {"ticker": ticker}
        if details and details.get("kind") == "none":
            row["verdict"] = "no position held — skipped"
            rows.append(row)
            continue
        dates = sorted(
            d for d in (earnings.get(ticker, {}) or {}).get("dates", [])
            if d >= today.isoformat())
        row["next_date"] = dates[0] if dates else None
        excl = exclusion_reason(ticker, holdings, entry, today)
        row["exclusion"] = excl
        ver = {v["date"]: v for v in verified.get(ticker, [])}
        row["verified_dates"] = sorted(ver)
        if not dates:
            row["verdict"] = "no earnings date on file"
            rows.append(row)
            continue
        edate = dates[0]
        row["eve"] = prev_trading_day(date.fromisoformat(edate)).isoformat()
        if excl:
            row["verdict"] = f"EXCLUDED — {excl}"
        elif edate not in ver:
            row["verdict"] = ("date is Yahoo-sourced only, NOT "
                              "company-verified — no ping")
        elif edate == nxt.isoformat():
            row["verdict"] = "DUE — pings on this run"
            price = entry.get("last_close") if entry else None
            pos = position_text(details)
            clause = support_clause(ticker, entry, price) \
                if entry and price is not None else None
            timing = TIMING_TEXT.get(ver[edate].get("timing"), "")
            head = f"Earnings eve — {ticker} reports tomorrow{timing}."
            facts = ", ".join(
                x for x in (pos,
                            f"price ${float(price):.2f}"
                            if price is not None else None,
                            clause) if x)
            due.append({
                "ticker": ticker, "earnings_date": edate,
                "lines": [f"{head} {facts}." if facts else head,
                          "Decide before the print: hold, trim, or ride it."],
            })
        else:
            row["verdict"] = f"would ping on {row['eve']} (the eve run)"
        rows.append(row)
    return due, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", default="manual",
                    help="label recorded in the dedupe state")
    ap.add_argument("--today", help="override today (YYYY-MM-DD, ET)")
    ap.add_argument("--dry-run", action="store_true",
                    help="print pings but never write the dedupe state")
    ap.add_argument("--trace", action="store_true",
                    help="print the per-name forward trace; writes nothing")
    ap.add_argument("--holdings", default=DEFAULT_HOLDINGS)
    ap.add_argument("--earnings", default=DEFAULT_EARNINGS)
    ap.add_argument("--verified", default=DEFAULT_VERIFIED)
    ap.add_argument("--zones", default=DEFAULT_ZONES)
    ap.add_argument("--state", default=DEFAULT_STATE)
    args = ap.parse_args(argv)

    try:
        holdings = load_json(args.holdings)
        earnings = load_json(args.earnings)
        verified = load_json(args.verified)
        zones = load_json(args.zones)
    except Exception as e:
        print(f"earnings_eve_check: unreadable input: {e}", file=sys.stderr)
        return 2

    if args.today:
        today = date.fromisoformat(args.today)
    else:
        # ET, never the VM's local zone: the EOD run fires at 20:00 ET,
        # which is already the next UTC day.
        today = datetime.now(ET).date()

    due, rows = evaluate(today, holdings, earnings, verified, zones)

    if args.trace:
        nxt = next_trading_day(today)
        print(f"today {today} (ET) — next trading day {nxt}")
        for r in rows:
            bits = [r["ticker"]]
            if r.get("next_date"):
                bits.append(f"next earnings {r['next_date']}")
            if r.get("eve"):
                bits.append(f"eve {r['eve']}")
            if r.get("verified_dates"):
                bits.append(f"verified: {', '.join(r['verified_dates'])}")
            bits.append(r["verdict"])
            print("  " + " | ".join(bits))
        return 0

    try:
        state = load_json(args.state) \
            if os.path.exists(args.state) else {"pinged": {}}
    except Exception:
        state = {"pinged": {}}
    pinged = state.setdefault("pinged", {})

    fresh = []
    for item in due:
        key = f"{item['ticker']}|{item['earnings_date']}"
        if key in pinged:
            continue
        pinged[key] = {"run": args.run,
                       "at": datetime.now().astimezone().isoformat()}
        fresh.append(item)

    for item in fresh:
        for line in item["lines"]:
            print(line)

    if not args.dry_run:
        try:
            save_json_atomic(args.state, state)
        except Exception as e:
            print(f"earnings_eve_check: state write failed: {e}",
                  file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
