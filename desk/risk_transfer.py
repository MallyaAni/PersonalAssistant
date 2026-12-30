#!/usr/bin/env python3
"""Risk-transfer mechanism (Ani directive, 2026-12-06 — LIVE).

When a held name hits a confirmed trim trigger, the trimmed capital is
transferred into the strongest eligible stock instead of cash. Full
pre-registered definition: files/risk-transfer-spec.md. This module
implements that spec and nothing else — it changes no zone, grade, trim
rule or trigger; trim classifications come from trim_context.compute_context
(imported, never reimplemented). Recommendations only — Buddy never trades.

Run with the grades venv (pandas/yfinance):
    files/.venv-grades/bin/python files/risk_transfer.py evaluate
    files/.venv-grades/bin/python files/risk_transfer.py score
    files/.venv-grades/bin/python files/risk_transfer.py --selftest

evaluate  : evaluate triggers/destinations on the zones file's anchor
            close; write hidden_files/risk-transfer-state.json and append
            armed transfers to hidden_files/risk-transfer-ledger.csv.
            --dry-run skips both writes. --as-of YYYY-MM-DD evaluates a
            past close (price history sliced; zones/grades are the
            current files — used by the selftest against their snapshot).
score     : mark every ledger row's transfer / hold / cash legs forward
            from its entry close and report returns + max drawdowns.
alert-diff: diff hidden_files/risk-transfer-state.json against the
            stored alert snapshot (hidden_files/
            risk-transfer-alert-state.json); print an arm / disarm
            alert ONLY on a change, then refresh the snapshot
            atomically. First-ever run seeds the snapshot silently.
            Alerting only — no engine logic runs in this mode.
--selftest: full evaluation table against Friday 2026-12-04 data;
            writes nothing.

Drawdown brake REMOVED by Ani 2026-12-14 ("I want to remove the
brake"): no brake is computed, recorded, alerted, or consulted
anywhere. #72 regime, destination filters, grades and trim rules
are unchanged.

Catalyst guard (Ani, Dec 29, 2026): while a guard event from the
single guard-events file (dashboard/shared/compose/guard-events.json,
via desk/guard_events.py — same file guard.ts and
catalyst_call_guard.py read) is armed, the engine prints "guard on,
no new buys" and names NO destination; triggered trims still fire
(trim-to-cash arm, as when no destination is eligible). Breakout
destinations are OFF until a registered backtest passes
(BREAKOUT_DESTINATIONS_ENABLED); at-support destinations stay
eligible. See desk/decisions-2026-12-29.md.
"""

import argparse
import csv
import importlib.util
import json
import math
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

# ---------------------------------------------------------------------------
# Named constants — mirror files/risk-transfer-spec.md exactly.
# ---------------------------------------------------------------------------
STEP_PCT = 0.15                    # standing trim step transferred
# Test #142 (Claude, 2026-12-29): confirmed-close trim loses to
# holding (-1.12pp/20 sessions after costs, fires 18% of stock-days).
# OFF by default: break is information-only, never a trim reason.
# Re-enable only on a pre-registered test that beats holding.
CONFIRMED_CLOSE_TRIM_ENABLED = False
# Breakout destinations OFF (Ani, Dec 29, 2026): a destination whose
# only location qualification is a breakout close is ineligible
# until a registered backtest of breakout destinations passes.
# At-support destinations remain eligible. Re-enable only on that
# registered pass, never by flipping this on a hunch.
BREAKOUT_DESTINATIONS_ENABLED = False
# Best Buys BUY OFF (Dec 29, 2026): Test #143 FAIL (A/A+ vs B/C
# -0.05pp outside memory); #54/#128 A/A+ breakout win 32% vs B/C
# 52%. Mirror of compose BEST_BUYS_ENABLED: rows stay information
# (grade + closed-above line), pill "WAIT · Not proven", never BUY.
# Buy-line live alerts gated by the same flag in
# scripts/buy_line_alerts.py. Re-enable only on registered pass.
BEST_BUYS_ENABLED = False
# Destinations Hold (Buddy decision, Ani delegated, Dec 29, 2026):
# Test #144 destination rules both FAIL (at-support -0.15pp,
# breakout -0.61pp vs holding); grade was the only remaining reason
# to name a destination and the old record has A/A+ outside memory
# trailing B/C by 2.6pp. Test #143 then FAILED too (A/A+ minus B/C
# -0.05pp, t -0.05). No destination is named until a registered rule
# passes on unseen data. Triggered names read Hold, never TRIM-to-cash.
DESTINATIONS_ENABLED = False
PRIOR_ZONES_MAX_AGE_DAYS = 7       # stale prior zones never fire
DEST_CAP_PCT_OF_EQUITY = 0.35      # destination total-position cap
CORR_MAX = 0.80                    # source<->dest 60d correlation must be <
CORR_WINDOW = 60                   # sessions
CORR_MIN_PAIRS = 30                # minimum paired returns for a correlation
RS_WINDOW = 20                     # trailing sessions, relative strength
RS_TOP_DECILE = 0.10               # destination RS rank cutoff
MAX_EXTENSION_ATR = 1.0            # max ATRs above 21 EMA for a destination
ROOM_MIN_ATR = 1.5                 # min room to strength zone, in ATR
DEST_SUPPORT_MIN_DIST_ATR = 0.5    # min distance above own support floor
EARNINGS_EXCLUDE_TRADING_DAYS = 5  # destination earnings exclusion window
EARNINGS_HALVE_DAYS = 14           # calendar days -> step halved
REGIME_VIX_MAX = 25.0              # #72 gate leg (close-based)
REGIME_VIX_MAX_1D_CHG_PCT = 10.0   # #72 gate leg (close-based)
HISTORY_CALENDAR_DAYS = 560        # fetch span: covers corr/RS windows

# Leveraged products — hard-excluded from the rotation logic entirely
# (Ani, 2026-12-06: "leveraged products will not be in the rotation
# logic"). A leveraged product is a derivative of a non-leveraged
# reference name: its price is derived from the underlying and its
# daily-reset leverage decays, so the logic keys off the reference name
# only (IREN), never the leveraged wrapper (IRE). A blocklisted ticker
# is never a destination (excluded by type BEFORE RS ranking), never a
# transfer source, and is out of the aggregate-equity base. Seeded with
# IRE — the leveraged ticker present in the zones universe (2x IREN
# single-stock fund) — plus the standard leveraged index/sector funds
# so they are excluded if they ever enter the graded universe. Neither
# the zones file nor grades.json carries a fund name/description field,
# so this maintained blocklist is the enforcement mechanism (spec).
LEVERAGED_BLOCKLIST = frozenset({
    "IRE",                  # 2x IREN single-stock fund (in zones universe)
    "TQQQ", "SQQQ",         # 3x / -3x Nasdaq-100
    "SOXL", "SOXS",         # 3x / -3x semiconductors
    "UPRO", "SPXU",         # 3x / -3x S&P 500
})

# #72 basket membership — frozen in files/subsector-rotation-test-72-2026-11-12.py
BASKETS = {
    "Builders": ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"],
    "Chips": ["NVDA", "AMD", "AVGO", "ARM", "TSM", "ASML", "AMAT", "KLAC",
              "LRCX", "ANET", "CRDO"],
    "Memory": ["MU", "SNDK", "WDC", "STX"],
}
BASKET_ORDER = ["Builders", "Chips", "Memory"]  # #72 tie-break order
BASKET_OF = {t: b for b, members in BASKETS.items() for t in members}

FILES_DIR = Path(__file__).resolve().parent
GOAL_DIR = FILES_DIR.parent
ZONES_PATH = FILES_DIR / "zones_trendlines.json"
GRADES_PATH = FILES_DIR / "h3-paper-trading" / "grades.json"
EARNINGS_PATH = FILES_DIR / "data" / "earnings_dates.json"
HOLDINGS_PATH = GOAL_DIR / "hidden_files" / "current-holdings.json"
STATE_PATH = GOAL_DIR / "hidden_files" / "risk-transfer-state.json"
LEDGER_PATH = GOAL_DIR / "hidden_files" / "risk-transfer-ledger.csv"
ALERT_SNAPSHOT_PATH = (GOAL_DIR / "hidden_files" /
                       "risk-transfer-alert-state.json")
# Prior-session zones snapshot (2026-12-29 fix): the zones file is
# rebuilt nightly from the same close it is judged against, so broken
# support relabels as resistance and TRIM_ON_CONFIRMED_CLOSE could
# never fire. evaluate() snapshots each session's zones here and the
# next session's close is judged against them.
PRIOR_ZONES_PATH = (GOAL_DIR / "hidden_files" /
                    "risk-transfer-prior-zones.json")

_spec = importlib.util.spec_from_file_location(
    "trim_context", FILES_DIR / "trim_context.py")
trim_context = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(trim_context)

_gspec = importlib.util.spec_from_file_location(
    "guard_events", FILES_DIR / "guard_events.py")
guard_events = importlib.util.module_from_spec(_gspec)
_gspec.loader.exec_module(guard_events)


def apply_guard_to_eligible(eligible, guard):
    """While the catalyst guard is armed, no destination is eligible
    to be named — selection gets an empty list. Trims unaffected."""
    return [] if guard["armed"] else eligible


def guard_status(as_of):
    """Shared guard state (desk/guard_events.py) — same armed dates
    guard.ts and catalyst_call_guard.py compute from the same file.
    Missing/unreadable file fails closed (armed, no destination)."""
    return guard_events.guard_status(as_of)


class RiskTransferError(Exception):
    """Missing/invalid input — always surfaced, never silently defaulted."""


# ---------------------------------------------------------------------------
# Static inputs
# ---------------------------------------------------------------------------

def _load_json(path):
    if not path.exists():
        raise RiskTransferError(f"required input missing: {path}")
    with open(path) as fh:
        return json.load(fh)


def load_inputs():
    zones = _load_json(ZONES_PATH)
    grades_doc = _load_json(GRADES_PATH)
    grades = {row["ticker"]: row.get("grade")
              for row in grades_doc.get("daily_grades", [])}
    if not grades:
        raise RiskTransferError("grades.json carries no daily_grades")
    earnings = _load_json(EARNINGS_PATH)
    holdings = _load_json(HOLDINGS_PATH)
    positions = holdings.get("position_details")
    if not positions:
        raise RiskTransferError("current-holdings.json has no position_details")
    anchor = max(e.get("as_of") for e in zones["tickers"].values()
                 if e.get("as_of"))
    return {
        "zones": zones, "grades": grades,
        "grades_as_of": grades_doc.get("grades_as_of"),
        "earnings": earnings, "positions": positions, "anchor": anchor,
    }


# ---------------------------------------------------------------------------
# Price history (yfinance via the grades venv)
# ---------------------------------------------------------------------------

def fetch_history(symbols, anchor):
    """Daily bars up to and including the anchor date.

    Returns {symbol: {"close": Series, "ret": Series}} — close is the raw
    Close (levels), ret is the daily return from Adj Close when present
    (else Close), matching the spec.
    """
    import pandas as pd
    import yfinance as yf

    anchor_d = date.fromisoformat(anchor)
    start = (anchor_d - timedelta(days=HISTORY_CALENDAR_DAYS)).isoformat()
    end = (anchor_d + timedelta(days=1)).isoformat()
    symbols = sorted(set(symbols))
    raw = yf.download(symbols, start=start, end=end, auto_adjust=False,
                      progress=False, threads=True)
    if raw is None or len(raw) == 0:
        raise RiskTransferError("yfinance returned no price history")
    out = {}
    for sym in symbols:
        try:
            close = raw["Close"][sym].dropna()
            adj = raw["Adj Close"][sym].dropna() if "Adj Close" in raw else close
        except Exception:
            continue
        if len(close) == 0:
            continue
        close.index = pd.to_datetime(close.index).tz_localize(None).normalize()
        adj.index = pd.to_datetime(adj.index).tz_localize(None).normalize()
        base = adj if len(adj) == len(close) else close
        out[sym] = {"close": close, "ret": base.pct_change().dropna()}
    return out


def _at(series, anchor):
    """Value of a series at the last session <= anchor (None if absent)."""
    s = series[series.index <= anchor]
    if len(s) == 0:
        return None
    return float(s.iloc[-1])


def trailing_return(hist, sym, anchor, sessions=RS_WINDOW):
    """Total return over the last `sessions` sessions ending at anchor."""
    if sym not in hist:
        return None
    close = hist[sym]["close"]
    s = close[close.index <= anchor]
    if len(s) <= sessions:
        return None
    return float(s.iloc[-1] / s.iloc[-1 - sessions] - 1.0)


# ---------------------------------------------------------------------------
# Zones helpers (operative support / strength, from the file — never memory)
# ---------------------------------------------------------------------------

def support_zones(entry):
    zones = list(entry.get("support_zones", []))
    zones += list(entry.get("inside_zone", []))
    return zones


def operative_support(entry, price):
    """(zone, state) — state in inside / above / below_all / none."""
    zones = support_zones(entry)
    if not zones:
        return None, "none"
    for z in zones:
        if z["lo"] <= price <= z["hi"]:
            return z, "inside"
    below = [z for z in zones if z["hi"] < price]
    if below:
        return max(below, key=lambda z: z["hi"]), "above"
    return min(zones, key=lambda z: z["lo"]), "below_all"


def trim_trigger_context(ticker, entry, price):
    """trim_context classification vs the operative support zone."""
    zone, _state = operative_support(entry, price)
    if zone is None:
        return None
    return trim_context.compute_context(
        ticker, lo=float(zone["lo"]), hi=float(zone["hi"]), price=price)


def load_prior_zones(path=PRIOR_ZONES_PATH):
    """Prior-session zones snapshot, or None (first run seeds it)."""
    if not path.exists():
        return None
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and doc.get("tickers") else None


def save_prior_zones(zones_doc, anchor, path=PRIOR_ZONES_PATH):
    """Snapshot this session's zones for the next session's close.

    Never overwrites a snapshot from the same or a later anchor, so a
    same-day rerun cannot replace prior zones with today's rebuilt
    file (that would reintroduce the can't-fire bug).
    """
    existing = load_prior_zones(path)
    if existing and str(existing.get("as_of", "")) >= anchor:
        return False
    tickers = {}
    for t, e in zones_doc.get("tickers", {}).items():
        tickers[t] = {
            "as_of": e.get("as_of"), "last_close": e.get("last_close"),
            "support_zones": e.get("support_zones", []),
            "inside_zone": e.get("inside_zone", []),
            "resistance_zones": e.get("resistance_zones", []),
        }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"as_of": anchor, "tickers": tickers}, indent=1))
    os.replace(tmp, path)
    return True


def broken_prior_support(prior_entry, price, as_of=None):
    """Nearest prior-session support zone this close broke, or None.

    A zone counts only if it was unbroken at the prior close
    (prior last_close >= zone lo) and this close is below its lo —
    a confirmed close beyond support (trim_context's definition).
    """
    if not prior_entry:
        return None
    prior_close = prior_entry.get("last_close")
    # Age limit: zones >7 calendar days old (e.g. 13 sessions) never fire.
    if as_of and prior_entry.get("as_of"):
        try:
            age = (date.fromisoformat(str(as_of)[:10])
                   - date.fromisoformat(str(prior_entry["as_of"])[:10])).days
            if age < 0 or age > PRIOR_ZONES_MAX_AGE_DAYS:
                return None
        except ValueError:
            return None
    # Split guard: a >40% one-step drop vs prior close is a split
    # rescale, not a support break (zones are pre-split scale).
    if prior_close and float(prior_close) > 0 and price < 0.6 * float(prior_close):
        return None
    broken = [z for z in support_zones(prior_entry)
              if price < float(z["lo"])
              and (prior_close is None or float(prior_close) >= float(z["lo"]))]
    if not broken:
        return None
    return min(broken, key=lambda z: float(z["lo"]))


def prior_breakout(prior_entry, price, atr):
    """True if price closed through a prior-session resistance zone
    (within 1 ATR above its hi, prior close at/below hi)."""
    if not prior_entry:
        return False
    prior_close = prior_entry.get("last_close")
    return any(float(z["hi"]) < price <= float(z["hi"]) + 1.0 * atr
               and (prior_close is None or float(prior_close) <= float(z["hi"]))
               for z in prior_entry.get("resistance_zones", []))


# ---------------------------------------------------------------------------
# Regime (#72, close-based legs)
# ---------------------------------------------------------------------------

def evaluate_regime(hist, zones, anchor):
    qqq = zones["tickers"].get("QQQ")
    if qqq is None or "^VIX" not in hist:
        return {"known": False, "reason": "QQQ zones entry or VIX history missing"}
    qqq_close = float(qqq["last_close"])
    ema21 = float(qqq["ema21"])
    vix = hist["^VIX"]["close"]
    vix_s = vix[vix.index <= anchor]
    if len(vix_s) < 2:
        return {"known": False, "reason": "VIX history too short"}
    # Close inputs must be the anchor close, not whatever yfinance had
    # published when this ran: prefer the zones file's VIX last_close when
    # its as_of is the anchor (zones is rebuilt from the completed close;
    # yfinance daily bars can lag a session at the 20:00 run — Dec 10, 2026
    # the regime read Dec 9 closes instead of the Dec 10 closes).
    # The 1d change is then vs the prior history bar.
    vix_entry = zones["tickers"].get("VIX")
    if (vix_entry is not None and vix_entry.get("as_of") == anchor
            and vix_entry.get("last_close") is not None):
        vix_close = float(vix_entry["last_close"])
        last_hist_date = vix_s.index[-1].strftime("%Y-%m-%d")
        prev_idx = -1 if last_hist_date < anchor else -2
        vix_chg = 100.0 * (vix_close / float(vix_s.iloc[prev_idx]) - 1.0)
    else:
        vix_close = float(vix_s.iloc[-1])
        vix_chg = 100.0 * (vix_s.iloc[-1] / vix_s.iloc[-2] - 1.0)
    legs = {
        "qqq_above_ema21": qqq_close > ema21,
        "vix_below_max": vix_close < REGIME_VIX_MAX,
        "vix_1d_chg_ok": vix_chg <= REGIME_VIX_MAX_1D_CHG_PCT,
    }
    gate_on = all(legs.values())
    basket_rs = {}
    for name in BASKET_ORDER:
        rets = [trailing_return(hist, t, anchor) for t in BASKETS[name]]
        rets = [r for r in rets if r is not None]
        basket_rs[name] = (sum(rets) / len(rets)) if rets else None
    leader = None
    if gate_on:
        best = None
        for name in BASKET_ORDER:  # frozen tie-break order
            v = basket_rs[name]
            if v is not None and (best is None or v > best):
                best, leader = v, name
    return {
        "known": True, "gate_on": gate_on, "legs": legs,
        "qqq_close": qqq_close, "qqq_ema21": ema21,
        "vix_close": round(vix_close, 2), "vix_1d_chg_pct": round(vix_chg, 2),
        "basket_rs20": {k: (round(v, 4) if v is not None else None)
                        for k, v in basket_rs.items()},
        "leader": leader,
    }



# ---------------------------------------------------------------------------
# Earnings helpers
# ---------------------------------------------------------------------------

def next_earnings(earnings_doc, ticker, anchor):
    """(date_str, None) for the next report after anchor, else (None, reason)."""
    entry = earnings_doc.get(ticker)
    if entry is None:
        return None, "no earnings entry on file"
    if entry.get("error"):
        return None, f"earnings entry flagged: {entry['error']}"
    future = [d for d in entry.get("dates", []) if d > anchor]
    if not future:
        return None, "earnings dates on file are all in the past (stale)"
    return min(future), None


def trading_days_until(hist, anchor, target):
    """Sessions strictly after anchor, up to and including target date.

    Uses the QQQ session calendar inside the fetched window and extends
    by weekday count beyond it (future earnings dates are not yet
    sessions). Market holidays inside the extension are not modelled —
    named approximation in the spec's calendar note.
    """
    import pandas as pd
    cal = hist["QQQ"]["close"].index
    inside = sum(1 for d in cal if anchor < d.strftime("%Y-%m-%d") <= target)
    last = cal[-1].strftime("%Y-%m-%d")
    extra = 0
    if target > last:
        d = date.fromisoformat(last) + timedelta(days=1)
        end = date.fromisoformat(target)
        while d <= end:
            if d.weekday() < 5:
                extra += 1
            d += timedelta(days=1)
    return inside + extra


# ---------------------------------------------------------------------------
# Destination eligibility and selection
# ---------------------------------------------------------------------------

def relative_strength(hist, anchor, universe):
    """RS vs QQQ over RS_WINDOW, ranked over the graded universe only
    (spec: destination ranking is over the graded universe). Returns
    ({ticker: rs}, {ticker: rank}, n)."""
    qqq_rs = trailing_return(hist, "QQQ", anchor)
    if qqq_rs is None:
        raise RiskTransferError("QQQ trailing return unavailable — cannot rank RS")
    rs = {}
    for sym in universe:
        if sym in ("QQQ", "^VIX") or sym not in hist:
            continue
        r = trailing_return(hist, sym, anchor)
        if r is not None:
            rs[sym] = r - qqq_rs
    ranked = sorted(rs, key=lambda t: rs[t], reverse=True)
    ranks = {t: i + 1 for i, t in enumerate(ranked)}
    return rs, ranks, len(ranked)


def destination_check(ticker, ctx_in, rs, ranks, rs_n, anchor, hist):
    """Evaluate every eligibility filter for one candidate.

    Returns a dict of per-filter results; 'eligible' is the AND of all.
    """
    zones = ctx_in["zones"]["tickers"]
    grades = ctx_in["grades"]
    out = {"ticker": ticker}
    entry = zones.get(ticker)
    if entry is None:
        out.update(eligible=False, reason="not in zones file")
        return out
    price = float(entry["last_close"])
    atr = entry.get("atr14")
    ema21 = entry.get("ema21")
    out["price"] = price
    if not atr or ema21 is None:
        out.update(eligible=False, reason="atr14/ema21 missing in zones file")
        return out
    out["atr14"] = atr

    grade = grades.get(ticker)
    out["grade"] = grade
    out["grade_ok"] = grade in ("A+", "A")

    zone, state = operative_support(entry, price)
    out["support_state"] = state
    out["support_zone"] = ([zone["lo"], zone["hi"]] if zone else None)
    out["support_ok"] = state in ("inside", "above")
    if zone is not None:
        out["support_dist_atr"] = round((price - zone["lo"]) / atr, 2)
        out["safety_ok"] = out["support_dist_atr"] >= DEST_SUPPORT_MIN_DIST_ATR
    else:
        out["support_dist_atr"] = None
        out["safety_ok"] = False

    out["extension_atr"] = round((price - float(ema21)) / atr, 2)
    out["extension_ok"] = out["extension_atr"] <= MAX_EXTENSION_ATR

    edate, eerr = next_earnings(ctx_in["earnings"], ticker, anchor)
    out["next_earnings"] = edate
    if edate is None:
        # No future date on file: if it reported recently, next print is
        # ~a quarter away, not imminent (ORCL Dec 14 2026). Only a name
        # with no earnings history at all (ETF/no data) fails closed.
        past=[d for d in (ctx_in["earnings"].get(ticker) or {}).get("dates",[]) if d<=anchor]
        if past and (date.fromisoformat(anchor)-date.fromisoformat(past[-1])).days<=75:
            out["earnings_ok"]=True
            out["earnings_reason"]=f"reported {past[-1]}; next not yet scheduled"
        else:
            out["earnings_ok"]=False
            out["earnings_reason"]=eerr
        out["earnings_trading_days"] = None
        out["earnings_calendar_days"] = None
    else:
        td = trading_days_until(hist, anchor, edate)
        cd = (date.fromisoformat(edate) - date.fromisoformat(anchor)).days
        out["earnings_trading_days"] = td
        out["earnings_calendar_days"] = cd
        out["earnings_ok"] = td > EARNINGS_EXCLUDE_TRADING_DAYS

    out["rs"] = round(rs[ticker], 4) if ticker in rs else None
    out["rs_rank"] = ranks.get(ticker)
    cutoff = math.ceil(RS_TOP_DECILE * rs_n) if rs_n else 0
    out["rs_cutoff_rank"] = cutoff
    out["rs_ok"] = out["rs_rank"] is not None and out["rs_rank"] <= cutoff

    overhead = [z for z in entry.get("resistance_zones", []) if z["lo"] > price]
    if overhead:
        near = min(overhead, key=lambda z: z["lo"])
        out["strength_zone"] = [near["lo"], near["hi"]]
        out["room_atr"] = round((near["lo"] - price) / atr, 2)
        out["room_ok"] = out["room_atr"] >= ROOM_MIN_ATR
    else:
        out["strength_zone"] = None
        out["room_atr"] = None
        out["room_ok"] = True
        out["room_note"] = "no overhead zone on file — room test n/a"

    # Test #126 (Dec 14 2026): stacked gates picked nothing (V0 picks
    # 12% of resets, mean ~0). Live eligibility = grade + location +
    # room + earnings. RS/safety/extension are ranking/info only.
    # Location: inside support or within 0.5 ATR above support hi.
    # A breakout close within 1 ATR above a resistance zone hi also
    # counted until Dec 29, 2026, when Ani turned breakout
    # destinations OFF until a registered backtest passes
    # (BREAKOUT_DESTINATIONS_ENABLED, default False).
    at_support = bool(zone) and state in ("inside","above") and \
        (price - zone["hi"]) <= 0.5 * atr
    # Breakout judged vs PRIOR session resistance when available: in
    # the same-close rebuilt file a broken resistance relabels as
    # support, so this check could never fire either (2026-12-29).
    prior_entry = (ctx_in.get("prior_zones") or {}).get("tickers", {}).get(ticker)
    if prior_entry:
        breakout = prior_breakout(prior_entry, price, atr)
    else:
        breakout = any(z["hi"] < price <= z["hi"] + 1.0 * atr
                       for z in entry.get("resistance_zones", []))
    out["at_support"] = bool(at_support)
    out["breakout"] = bool(breakout)
    out["breakout_destinations_enabled"] = BREAKOUT_DESTINATIONS_ENABLED
    out["location_ok"] = bool(
        at_support or (breakout and BREAKOUT_DESTINATIONS_ENABLED))
    # At-support wins the label: a name both at support and breaking
    # out is eligible as at-support even while breakouts are off.
    out["location"] = ("at_support" if at_support
                       else "breakout" if breakout else "mid_zone")
    if breakout and BREAKOUT_DESTINATIONS_ENABLED:
        out["room_ok"] = True
    checks = [out["grade_ok"], out["support_ok"], out["location_ok"],
              out["earnings_ok"], out["room_ok"]]
    out["eligible"] = all(checks)
    failed = [k for k in ("grade_ok", "support_ok", "location_ok",
                          "earnings_ok", "room_ok")
              if not out[k]]
    out["failed"] = failed
    return out


def correlation(hist, src, dst, anchor):
    """60-session daily-return correlation; (value, None) or (None, reason)."""
    import pandas as pd
    if src not in hist or dst not in hist:
        return None, "price history missing for correlation"
    a = hist[src]["ret"]
    b = hist[dst]["ret"]
    a = a[a.index <= anchor].iloc[-CORR_WINDOW:]
    b = b[b.index <= anchor].iloc[-CORR_WINDOW:]
    joined = pd.concat([a, b], axis=1, join="inner").dropna()
    if len(joined) < CORR_MIN_PAIRS:
        return None, f"only {len(joined)} paired returns (< {CORR_MIN_PAIRS})"
    return float(joined.iloc[:, 0].corr(joined.iloc[:, 1])), None


# ---------------------------------------------------------------------------
# Trigger evaluation (per held shares name)
# ---------------------------------------------------------------------------

def trigger_legs(ticker, ctx_in, regime):
    """Returns (fired_reasons, detail). Reuses trim_context — never re-derives."""
    zones = ctx_in["zones"]["tickers"]
    entry = zones[ticker]
    price = float(entry["last_close"])
    reasons = []
    detail = {"price": price}

    ctx = trim_trigger_context(ticker, entry, price)
    detail["trim_classification"] = ctx["classification"] if ctx else None
    if (not CONFIRMED_CLOSE_TRIM_ENABLED
            and detail["trim_classification"] == "TRIM_ON_CONFIRMED_CLOSE"):
        detail["trim_classification"] = "WAIT"
    # Confirmed-close break judged vs PRIOR session zones (2026-12-29):
    # same-close rebuilt zones relabel broken support as resistance.
    prior_entry = (ctx_in.get("prior_zones") or {}).get("tickers", {}).get(ticker)
    broken = broken_prior_support(prior_entry, price,
                                  as_of=entry.get("as_of"))
    if broken is not None and not CONFIRMED_CLOSE_TRIM_ENABLED:
        # Information only (Test #142): record, never instruct.
        detail["broken_prior_support_info"] = [float(broken["lo"]),
                                              float(broken["hi"])]
        if detail.get("trim_classification") == "TRIM_ON_CONFIRMED_CLOSE":
            detail["trim_classification"] = "WAIT"
        broken = None
    if broken is not None:
        detail["trim_classification"] = "TRIM_ON_CONFIRMED_CLOSE"
        detail["broken_prior_support"] = [float(broken["lo"]), float(broken["hi"])]
        reasons.append(
            f"confirmed close beyond support ${float(broken['lo']):.2f}-"
            f"${float(broken['hi']):.2f} (prior-session zone, "
            f"trim_context: TRIM_ON_CONFIRMED_CLOSE)")
    elif (CONFIRMED_CLOSE_TRIM_ENABLED and ctx
          and ctx["classification"] == "TRIM_ON_CONFIRMED_CLOSE"):
        lvl = ctx["level"]
        reasons.append(
            f"confirmed close beyond support ${lvl['lo']:.2f}-${lvl['hi']:.2f} "
            f"(trim_context: TRIM_ON_CONFIRMED_CLOSE)")

    grade = ctx_in["grades"].get(ticker)
    detail["grade"] = grade
    if grade is not None and grade not in ("A+", "A"):
        reasons.append(f"live grade {grade} below A")

    basket = BASKET_OF.get(ticker)
    detail["basket"] = basket
    if basket and regime.get("known"):
        if not regime["gate_on"]:
            reasons.append(f"#72 regime risk-off (gate off) — {basket} basket")
        elif regime.get("leader") != basket:
            reasons.append(
                f"#72 regime: {basket} is not the leading basket "
                f"(leader: {regime.get('leader')})")
    return reasons, detail


# ---------------------------------------------------------------------------
# Evaluate
# ---------------------------------------------------------------------------

LEDGER_FIELDS = [
    "date", "source", "trigger_reasons", "source_shares_held", "slice_pct",
    "slice_shares", "source_close", "source_atr14", "destination",
    "dest_shares", "dest_close", "dest_atr14", "dest_pct_of_equity",
    "corr_src_dest", "dest_rs_rank", "dest_rs_universe_n",
    "cf_hold_shares", "cf_cash_value", "notes",
]


def _read_ledger_rows():
    """Ledger rows normalized to LEDGER_FIELDS.

    The drawdown-brake removal (2026-12-14) dropped brake_state from
    LEDGER_FIELDS but the on-disk CSV kept the old header, so rows
    appended after the change are one field short and shift left under
    the old header (2026-12-15 row: cf_hold_shares landed in
    brake_state). Parse by row length: a row matching LEDGER_FIELDS is
    new-schema; a row matching the old header drops brake_state.
    """
    if not LEDGER_PATH.exists():
        return []
    with open(LEDGER_PATH, newline="") as fh:
        raw = [r for r in csv.reader(fh) if r]
    if not raw:
        return []
    header, body = raw[0], raw[1:]
    rows = []
    for r in body:
        if len(r) == len(LEDGER_FIELDS):
            rows.append(dict(zip(LEDGER_FIELDS, r)))
        elif len(r) == len(header):
            d = dict(zip(header, r))
            rows.append({k: d.get(k, "") for k in LEDGER_FIELDS})
        else:
            raise RiskTransferError(
                f"ledger row has {len(r)} fields, expected "
                f"{len(LEDGER_FIELDS)} or {len(header)}: {r}")
    return rows


def _migrate_ledger_if_needed():
    """Rewrite the ledger under the current header if it still carries
    the pre-brake-removal schema, so future appends align."""
    if not LEDGER_PATH.exists():
        return
    with open(LEDGER_PATH, newline="") as fh:
        header = next(csv.reader(fh), [])
    if header == LEDGER_FIELDS:
        return
    rows = _read_ledger_rows()
    tmp = LEDGER_PATH.with_suffix(".csv.tmp")
    with open(tmp, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=LEDGER_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(LEDGER_PATH)

def aggregate_equity(ctx_in, hist, anchor):
    """Ani's shares positions marked at the anchor close (see spec)."""
    zones = ctx_in["zones"]["tickers"]
    total = 0.0
    parts = {}
    for ticker, pos in sorted(ctx_in["positions"].items()):
        if not isinstance(pos, dict) or pos.get("kind") != "shares":
            continue
        shares = pos.get("shares")
        if not shares:
            continue
        if ticker in LEVERAGED_BLOCKLIST:
            parts[ticker] = ("EXCLUDED — leveraged product, not a rotation "
                             "input (Ani 2026-12-06)")
            continue
        if ticker in zones:
            mark = float(zones[ticker]["last_close"])
        elif ticker in hist:
            mark = _at(hist[ticker]["close"], anchor)
        else:
            mark = None
        if mark is None:
            parts[ticker] = "EXCLUDED — no mark available"
            continue
        value = shares * mark
        parts[ticker] = round(value, 2)
        total += value
    return total, parts


def evaluate(as_of=None, dry_run=False, verbose=False):
    ctx_in = load_inputs()
    anchor = as_of or ctx_in["anchor"]
    prior = load_prior_zones()
    # Only a strictly earlier session's zones may judge this close.
    ctx_in["prior_zones"] = prior if prior and str(prior.get("as_of", "")) < anchor else None
    zones = ctx_in["zones"]["tickers"]

    # "VIX" is a context-only zones entry (added 2026-12-06 for
    # vix_context.py) — not a stock, and yfinance has no "VIX" symbol
    # (it 404s); the regime reads "^VIX", already in this set. Never
    # fetch the zones key as a ticker.
    fetch_syms = set(ctx_in["grades"]) | (set(zones) - {"VIX"}) | {"QQQ", "^VIX"}
    fetch_syms |= {t for t, v in ctx_in["positions"].items()
                   if isinstance(v, dict)}
    for members in BASKETS.values():
        fetch_syms |= set(members)
    hist = fetch_history(fetch_syms, anchor)

    regime = evaluate_regime(hist, ctx_in["zones"], anchor)
    equity, equity_parts = aggregate_equity(ctx_in, hist, anchor)
    rs_universe = {t for t in ctx_in["grades"] if t not in LEVERAGED_BLOCKLIST}
    rs, ranks, rs_n = relative_strength(hist, anchor, rs_universe)

    lines = []
    lines.append(f"RISK TRANSFER — evaluation on the {anchor} close")
    if ctx_in["grades_as_of"] != anchor:
        lines.append(f"  note: grades snapshot as_of {ctx_in['grades_as_of']} "
                     f"(anchor {anchor})")
    if regime.get("known"):
        lines.append(
            f"  #72 regime: gate {'ON' if regime['gate_on'] else 'OFF'} "
            f"(QQQ {regime['qqq_close']:.2f} vs EMA21 {regime['qqq_ema21']:.2f}; "
            f"VIX {regime['vix_close']} {regime['vix_1d_chg_pct']:+.2f}%); "
            f"leader: {regime['leader']}")
    else:
        lines.append(f"  #72 regime: UNKNOWN — {regime.get('reason')}")
    lines.append(f"  Aggregate equity (Ani shares positions): ${equity:,.2f} "
                 f"{equity_parts if verbose else ''}")
    guard = guard_status(anchor)
    lines.append(f"  Catalyst guard: {guard['text']}")

    # Destination candidate table (computed once; shared by all sources).
    # Leveraged products are excluded by type BEFORE any ranking — a
    # blocklisted name never reaches destination_check or the RS ranks.
    candidates = {}
    excluded_by_type = []
    for ticker in sorted(ctx_in["grades"]):
        if ticker in LEVERAGED_BLOCKLIST:
            candidates[ticker] = {
                "ticker": ticker, "eligible": False,
                "excluded_by_type": True,
                "reason": ("leveraged product — excluded by type before "
                           "ranking (Ani 2026-12-06)"),
                "grade": ctx_in["grades"].get(ticker),
                "rs": None, "rs_rank": None, "failed": [],
            }
            excluded_by_type.append(ticker)
            continue
        if ticker not in zones:
            continue
        candidates[ticker] = destination_check(
            ticker, ctx_in, rs, ranks, rs_n, anchor, hist)
    eligible = [c for c in candidates.values() if c["eligible"]]
    eligible.sort(key=lambda c: (-(c["room_atr"] if c["room_atr"] is not None else 1e9),
                                 -(c["rs"] if c["rs"] is not None else -9)))
    if guard["armed"] or not DESTINATIONS_ENABLED:
        # Guard on / destinations held: name NO destination anywhere
        # in the output — selection gets an empty list and the
        # verbose candidate table is suppressed.
        eligible = apply_guard_to_eligible(eligible, guard) if guard["armed"] else []
        if verbose:
            lines.append("  Destination candidates suppressed — "
                         + ("guard on, no new buys." if guard["armed"]
                            else "on Hold, no rule has passed its test."))
    elif verbose:
        lines.append("  Destination candidates (grade A/A+ shown in full; "
                     "others summarised):")
        for c in sorted(candidates.values(),
                        key=lambda c: (c["rs_rank"] is None, c["rs_rank"] or 999)):
            if c.get("excluded_by_type"):
                lines.append(
                    f"    {c['ticker']}: EXCLUDED BY TYPE — leveraged "
                    f"product; never ranked (Ani 2026-12-06).")
                continue
            if c.get("grade") in ("A+", "A") or c["eligible"]:
                lines.append(
                    f"    {c['ticker']}: grade {c.get('grade')} | support "
                    f"{c.get('support_state')} {c.get('support_zone')} "
                    f"(dist {c.get('support_dist_atr')} ATR, safety "
                    f"{'ok' if c.get('safety_ok') else 'FAIL'}) | ext "
                    f"{c.get('extension_atr')} ATR | earnings "
                    f"{c.get('next_earnings')} ({c.get('earnings_trading_days')} td, "
                    f"{'ok' if c.get('earnings_ok') else 'FAIL'}) | RS "
                    f"{c.get('rs')} rank {c.get('rs_rank')}/{rs_n} "
                    f"({'ok' if c.get('rs_ok') else 'FAIL'}) | room "
                    f"{c.get('room_atr')} ATR to {c.get('strength_zone')} "
                    f"({'ok' if c.get('room_ok') else 'FAIL'}) | "
                    f"{'ELIGIBLE' if c['eligible'] else 'failed: ' + ','.join(c['failed'])}")

    if excluded_by_type:
        lines.append("  Excluded by type before ranking (leveraged "
                     "products — Ani 2026-12-06): "
                     + ", ".join(excluded_by_type))

    transfers = []
    blocks = []
    excluded_sources = []
    for ticker, pos in sorted(ctx_in["positions"].items()):
        if not isinstance(pos, dict) or pos.get("kind") != "shares":
            continue
        shares_held = pos.get("shares") or 0
        if ticker in LEVERAGED_BLOCKLIST:
            excluded_sources.append(ticker)
            if verbose:
                blocks.append(
                    f"{ticker}: EXCLUDED as a source — leveraged product; "
                    f"the rotation logic keys off the non-leveraged "
                    f"reference name only (Ani, 2026-12-06). Never a "
                    f"destination, and out of the aggregate-equity base; "
                    f"its own staged exit plan is unaffected.")
            continue
        if ticker not in zones or ticker not in ctx_in["grades"]:
            blocks.append(f"{ticker}: SKIPPED — missing from zones file or "
                          f"grades (fail closed).")
            continue
        reasons, detail = trigger_legs(ticker, ctx_in, regime)
        if verbose:
            blocks.append(
                f"{ticker}: grade {detail['grade']}, trim_context "
                f"{detail['trim_classification']}, basket {detail['basket']} "
                f"-> {'TRIGGERED: ' + '; '.join(reasons) if reasons else 'no trigger'}")
        if not reasons:
            continue
        slice_shares = math.floor(STEP_PCT * shares_held)
        if slice_shares < 1:
            blocks.append(
                f"{ticker}: TRIGGERED ({'; '.join(reasons)}) but the "
                f"{STEP_PCT:.0%} step of {shares_held} sh rounds to "
                f"{slice_shares} sh — no actionable transfer.")
            continue
        # Drawdown brake removed by Ani 2026-12-14: nothing pauses a
        # triggered trim. Destination eligibility (grade A/A+,
        # correlation < CORR_MAX, RS/room/safety/earnings filters)
        # decides rotation vs trim-to-cash, as before.

        # Destination selection: walk the RS ranking, correlation per source.
        chosen = None
        corr_notes = []
        for cand in eligible:
            if cand["ticker"] == ticker:
                continue
            corr, cerr = correlation(hist, ticker, cand["ticker"], anchor)
            # Correlation is info, not a gate (test #126 / Ani Dec 14:
            # same volatility okay). Record it; take room-ranked first.
            if corr is not None and corr >= CORR_MAX:
                corr_notes.append(f"{cand['ticker']}: corr {corr:.2f} (same-trade, noted not gated)")
            chosen = (cand, corr if corr is not None else 0.0)
            break
        src_entry = zones[ticker]
        src_atr = float(src_entry["atr14"])
        src_close = float(src_entry["last_close"])
        if chosen is None:
            why = ("guard on, no new buys" if guard["armed"]
                   else "on Hold, no rule has passed its test"
                   if not DESTINATIONS_ENABLED
                   else "no eligible destination")
            blocks.append(
                f"{ticker}: Hold — triggered ({'; '.join(reasons)}) but "
                f"no destination named ({why}); no trim armed. "
                f"One call: Hold.")
            transfers.append({
                "source": ticker, "destination": None,
                "step_pct": STEP_PCT, "slice_shares": slice_shares,
                "dest_shares": 0, "trigger_reasons": reasons,
                "action": "trim_to_cash",
            })
            _ledger_append(anchor, ticker, reasons, shares_held, STEP_PCT,
                           slice_shares, src_close, src_atr, None, 0, None,
                           None, 0.0, None, None, rs_n,
                           ("guard on, no new buys — no destination named"
                            if guard["armed"]
                            else "on Hold, no rule has passed its test — no destination named"
                            if not DESTINATIONS_ENABLED
                            else "no eligible destination — Hold"),
                           dry_run)
            continue

        cand, corr = chosen
        eff_step = STEP_PCT
        eff_slice = slice_shares
        halve_note = ""
        if (cand.get("earnings_calendar_days") is not None
                and cand["earnings_calendar_days"] <= EARNINGS_HALVE_DAYS):
            eff_slice = math.floor(slice_shares / 2)
            eff_step = STEP_PCT / 2
            halve_note = (f" Step halved: {cand['ticker']} reports "
                          f"{cand['next_earnings']} (within "
                          f"{EARNINGS_HALVE_DAYS} days).")
        dest_entry = zones[cand["ticker"]]
        dest_atr = float(dest_entry["atr14"])
        dest_close = float(dest_entry["last_close"])
        dest_shares = math.floor(eff_slice * src_atr / dest_atr)
        # Cap at sale proceeds (2026-12-29): ATR-parity sizing alone
        # bought a median 2.4x the trimmed value — rotation must not
        # spend money the trim did not raise.
        proceeds_cap = math.floor(eff_slice * src_close / dest_close) if dest_close > 0 else 0
        proceeds_note = ""
        if dest_shares > proceeds_cap:
            dest_shares = proceeds_cap
            proceeds_note = " Size capped at trim proceeds."
        existing = 0
        dpos = ctx_in["positions"].get(cand["ticker"])
        if dpos and dpos.get("kind") == "shares":
            existing = dpos.get("shares") or 0
        cap_room_value = DEST_CAP_PCT_OF_EQUITY * equity - existing * dest_close
        cap_max_shares = math.floor(cap_room_value / dest_close) if dest_close > 0 else 0
        cap_note = ""
        if dest_shares > cap_max_shares:
            dest_shares = max(cap_max_shares, 0)
            cap_note = (f" Size capped by the {DEST_CAP_PCT_OF_EQUITY:.0%} "
                        f"destination cap.")
        if dest_shares < 1:
            blocks.append(
                f"{ticker}: TRIGGERED ({'; '.join(reasons)}). Destination "
                f"{cand['ticker']} selected but the "
                f"{DEST_CAP_PCT_OF_EQUITY:.0%} cap leaves < 1 share — no "
                f"transfer armed.")
            continue
        pct_equity = 100.0 * dest_shares * dest_close / equity if equity else 0.0
        blocks.append(
            f"TRANSFER: {ticker} -> {cand['ticker']} — trim {eff_slice} sh of "
            f"{ticker} ({eff_step:.1%} step of {shares_held} sh) and buy "
            f"{dest_shares} sh of {cand['ticker']} ({pct_equity:.1f}% of "
            f"aggregate equity). Trigger: {'; '.join(reasons)}. Destination: "
            f"grade {cand['grade']}, RS rank {cand['rs_rank']}/{rs_n}, corr "
            f"{corr:.2f} vs {ticker}, room {cand['room_atr']} ATR to "
            f"{cand['strength_zone']}, earnings {cand['next_earnings']} "
            f"({cand['earnings_trading_days']} trading days). Vol-parity: "
            f"{eff_slice} sh x ATR {src_atr:.2f} = {dest_shares} sh x ATR "
            f"{dest_atr:.2f}.{halve_note}{cap_note}{proceeds_note}")
        transfers.append({
            "source": ticker, "destination": cand["ticker"],
            "step_pct": eff_step, "slice_shares": eff_slice,
            "dest_shares": dest_shares, "trigger_reasons": reasons,
            "action": "transfer",
        })
        _ledger_append(anchor, ticker, reasons, shares_held, eff_step,
                       eff_slice, src_close, src_atr, cand["ticker"],
                       dest_shares, dest_close, dest_atr, pct_equity, corr,
                       cand["rs_rank"], rs_n,
                       (halve_note + cap_note + proceeds_note).strip(), dry_run)

    if not blocks:
        lines.append("No held name triggered on this close.")
    lines.extend(blocks)

    state = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "as_of": anchor,
        "regime": {k: regime.get(k) for k in
                   ("known", "gate_on", "leader", "basket_rs20")},
        "aggregate_equity": round(equity, 2),
        "excluded_by_type": excluded_by_type,
        "excluded_sources": excluded_sources,
        "guard": guard,
        "transfers": transfers,
    }
    if not dry_run:
        save_prior_zones(ctx_in["zones"], anchor)
        STATE_PATH.write_text(json.dumps(state, indent=1))
        if not LEDGER_PATH.exists():
            with open(LEDGER_PATH, "w", newline="") as fh:
                csv.DictWriter(fh, fieldnames=LEDGER_FIELDS).writeheader()
    return "\n".join(lines), state


def _ledger_append(anchor, source, reasons, shares_held, step_pct,
                   slice_shares, src_close, src_atr, destination, dest_shares,
                   dest_close, dest_atr, pct_equity, corr, rs_rank, rs_n,
                   notes, dry_run):
    if dry_run:
        return
    _migrate_ledger_if_needed()
    exists = LEDGER_PATH.exists()
    seen = {(row["date"], row["source"]) for row in _read_ledger_rows()}
    if (anchor, source) in seen:
        return
    row = {
        "date": anchor, "source": source,
        "trigger_reasons": "; ".join(reasons),
        "source_shares_held": shares_held, "slice_pct": step_pct,
        "slice_shares": slice_shares, "source_close": src_close,
        "source_atr14": src_atr, "destination": destination or "",
        "dest_shares": dest_shares, "dest_close": dest_close or "",
        "dest_atr14": dest_atr or "", "dest_pct_of_equity": round(pct_equity, 2),
        "corr_src_dest": round(corr, 4) if corr is not None else "",
        "dest_rs_rank": rs_rank or "", "dest_rs_universe_n": rs_n,
        "cf_hold_shares": slice_shares,
        "cf_cash_value": round(slice_shares * src_close, 2),
        "notes": notes,
    }
    with open(LEDGER_PATH, "a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=LEDGER_FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerow(row)


# ---------------------------------------------------------------------------
# Arm alerts (alert-diff) — alerting only. Reads the state file the last
# evaluate wrote and diffs it against a stored snapshot; prints alert text
# only on a change, then refreshes the snapshot atomically. The snapshot
# is shared by the pre-close check and the EOD note, so a change alerts
# exactly once, in whichever run sees it first. No engine logic here:
# triggers, ranking and sizing are never recomputed.
# ---------------------------------------------------------------------------

def _fmt_pct(step_pct):
    pct = step_pct * 100.0
    if abs(pct - round(pct)) < 1e-9:
        return f"{int(round(pct))}%"
    return f"{pct:.1f}%"


def _short_trigger(reason):
    m = re.search(r"confirmed close beyond support \$([\d.]+)-\$([\d.]+)",
                  reason)
    if m:
        lo, hi = m.group(1), m.group(2)
        if lo == hi:
            return f"close below ${lo} zone, ATR gate passed"
        return f"close beyond ${lo}-${hi} support zone, ATR gate passed"
    if reason.startswith("live grade "):
        return "grade " + reason[len("live grade "):]
    return reason



def _transfer_key(t):
    return (t.get("source"), t.get("destination"), t.get("action"))


def _dest_label(t, guard=None):
    if t.get("destination"):
        return t["destination"]
    # Guard-armed arm names no destination (Ani, Dec 29, 2026) —
    # not even CASH, which reads as an instruction to sell to cash.
    if guard and guard.get("armed"):
        return "no destination (guard on, no new buys)"
    return "no destination (on Hold, no rule has passed its test)"


def _state_summary(state):
    return {
        "as_of": state.get("as_of"),
        "guard": state.get("guard"),
        "transfers": [
            {"source": t.get("source"),
             "destination": t.get("destination"),
             "action": t.get("action"),
             "step_pct": t.get("step_pct"),
             "slice_shares": t.get("slice_shares"),
             "trigger_reasons": list(t.get("trigger_reasons", []))}
            for t in state.get("transfers", [])
        ],
    }


def _write_json_atomic(path, doc):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1))
    os.replace(tmp, path)


def alert_diff(state_path=STATE_PATH, snapshot_path=ALERT_SNAPSHOT_PATH):
    """Diff the current risk-transfer state against the alert snapshot.

    Returns the alert text ("" when nothing changed). The snapshot is
    refreshed atomically on every run; the first-ever run seeds it from
    the current state and returns "" — the pre-existing state never
    alerts retroactively.
    """
    if not state_path.exists():
        raise RiskTransferError(f"risk-transfer state missing: {state_path}")
    with open(state_path) as fh:
        current = _state_summary(json.load(fh))
    if not snapshot_path.exists():
        snap = dict(current)
        snap["seeded_at"] = datetime.now().astimezone().isoformat()
        _write_json_atomic(snapshot_path, snap)
        return ""
    with open(snapshot_path) as fh:
        previous = json.load(fh)

    blocks = []
    prev_arms = {_transfer_key(t): t for t in previous.get("transfers", [])}
    cur_arms = {_transfer_key(t): t for t in current["transfers"]}
    for key, t in cur_arms.items():
        if key in prev_arms:
            continue
        trig = "; ".join(_short_trigger(r) for r in t["trigger_reasons"])
        if t.get("destination"):
            blocks.append(
                f"Risk transfer armed — {t['source']} → {t['destination']} "
                f"{_fmt_pct(t['step_pct'])} ({t['slice_shares']:,} sh "
                f"{t['source']}).\n"
                f"Trigger: {trig or 'trigger fired'}.\n"
                "Execution is yours — nothing has been traded.")
        else:
            # No destination = Hold (Dec 29, 2026): never alert a
            # trim the page does not show. One call everywhere.
            blocks.append(
                f"Hold — {t['source']}: {_dest_label(t, current.get('guard'))}; "
                f"no trim armed.\n"
                f"Trigger noted: {trig or 'trigger fired'}.")
    for key, t in prev_arms.items():
        if key in cur_arms:
            continue
        if t.get("destination"):
            blocks.append(
                f"Risk transfer disarmed — {t['source']} → {t['destination']} "
                "(trigger cleared; not executed).")
        else:
            blocks.append(
                f"Hold note cleared — {t['source']}: "
                f"{_dest_label(t, previous.get('guard'))} "
                "(trigger cleared; nothing was armed or executed).")
    snap = dict(current)
    snap["seeded_at"] = previous.get("seeded_at")
    snap["updated_at"] = datetime.now().astimezone().isoformat()
    _write_json_atomic(snapshot_path, snap)
    return "\n".join(blocks)


# ---------------------------------------------------------------------------
# Score
# ---------------------------------------------------------------------------

def score():
    if not LEDGER_PATH.exists():
        return "No ledger yet — no recommendations to score."
    rows = _read_ledger_rows()
    if not rows:
        return "Ledger is empty — no recommendations to score."
    syms = set()
    for r in rows:
        syms.add(r["source"])
        if r["destination"]:
            syms.add(r["destination"])
    latest_anchor = max(r["date"] for r in rows)
    hist = fetch_history(syms, date.today().isoformat())
    lines = [f"RISK TRANSFER — score ({len(rows)} ledger rows)"]
    agg = {"transfer": [], "hold": [], "cash": []}
    matured = 0
    for r in rows:
        entry_date = r["date"]
        src_close = float(r["source_close"])
        slice_shares = int(r["slice_shares"])
        cash_val = slice_shares * src_close
        src_now = None
        if r["source"] in hist:
            s = hist[r["source"]]["close"]
            s = s[s.index > entry_date]
            if len(s):
                src_now = float(s.iloc[-1])
        if src_now is None:
            lines.append(f"{entry_date} {r['source']}: not matured / no later close.")
            continue
        hold_val = slice_shares * src_now
        if r["destination"]:
            d = hist[r["destination"]]["close"]
            d = d[d.index > entry_date]
            if not len(d):
                lines.append(f"{entry_date} {r['source']}: destination has no later close.")
                continue
            # Cap at proceeds (2026-12-29): ledger rows sized by ATR
            # parity alone could exceed the trimmed value and score
            # the excess as profit. Excess shares are not bought;
            # unspent proceeds stay cash.
            dest_entry_close = float(r["dest_close"]) if r.get("dest_close") else None
            eff_dest_shares = int(r["dest_shares"])
            leftover_cash = 0.0
            if dest_entry_close and dest_entry_close > 0:
                eff_dest_shares = min(eff_dest_shares,
                                      math.floor(cash_val / dest_entry_close))
                leftover_cash = cash_val - eff_dest_shares * dest_entry_close
            xfer_val = eff_dest_shares * float(d.iloc[-1]) + leftover_cash
            # max drawdown of each leg over the path since entry
            src_path = hist[r["source"]]["close"]
            src_path = src_path[src_path.index >= entry_date]
            dst_path = hist[r["destination"]]["close"]
            dst_path = dst_path[dst_path.index >= entry_date]
            xfer_path = eff_dest_shares * dst_path + leftover_cash
            hold_path = slice_shares * src_path.reindex(dst_path.index).ffill()
            def max_dd(v):
                peak = v.cummax()
                return float((v / peak - 1.0).min()) if len(v) else 0.0
            dd_x, dd_h = max_dd(xfer_path), max_dd(hold_path)
            lines.append(
                f"{entry_date} {r['source']}->{r['destination']}: transfer "
                f"{100.0 * (xfer_val / cash_val - 1):+.2f}% (maxDD {100*dd_x:.2f}%) | "
                f"hold {100.0 * (hold_val / cash_val - 1):+.2f}% (maxDD {100*dd_h:.2f}%) | "
                f"cash 0.00%")
            agg["transfer"].append(xfer_val / cash_val - 1)
            agg["hold"].append(hold_val / cash_val - 1)
            agg["cash"].append(0.0)
        else:
            lines.append(
                f"{entry_date} {r['source']}->CASH: cash 0.00% | hold "
                f"{100.0 * (hold_val / cash_val - 1):+.2f}%")
            agg["hold"].append(hold_val / cash_val - 1)
            agg["cash"].append(0.0)
        matured += 1
    if agg["transfer"]:
        n = len(agg["transfer"])
        lines.append(
            f"Aggregate over {n} transfer rows: transfer "
            f"{100.0 * sum(agg['transfer']) / n:+.2f}% vs hold "
            f"{100.0 * sum(agg['hold'][:n]) / n:+.2f}% vs cash 0.00% (mean per row).")
    lines.append(f"Matured rows: {matured}. No verdict before 20 matured "
                 f"recommendations (spec).")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Selftest (Friday 2026-12-04 frozen snapshot)
# ---------------------------------------------------------------------------

def selftest():
    print("=== SELFTEST — evaluation on the Friday 2026-12-04 close "
          "(frozen zones/grades snapshot; writes nothing) ===")
    text, _state = evaluate(as_of="2026-12-04", dry_run=True, verbose=True)
    print(text)
    print()
    print("=== SELFTEST — diagnostics (NOT a recommendation) ===")
    ctx_in = load_inputs()
    anchor = "2026-12-04"
    zones = ctx_in["zones"]["tickers"]
    # (zones minus the context-only "VIX" entry — see evaluate())
    fetch_syms = set(ctx_in["grades"]) | (set(zones) - {"VIX"}) | {"QQQ", "^VIX", "IREN", "ORCL"}
    hist = fetch_history(fetch_syms, anchor)
    corr, cerr = correlation(hist, "IREN", "ORCL", anchor)
    print(f"IREN<->ORCL 60-session correlation: "
          f"{corr:.4f}" if corr is not None else f"unavailable ({cerr})")
    src_atr = float(zones["IREN"]["atr14"]); dst_atr = float(zones["ORCL"]["atr14"])
    full_slice = math.floor(STEP_PCT * 8514)
    half_slice = math.floor(full_slice / 2)
    print(f"Hypothetical IREN->ORCL sizing IF ORCL were the chosen "
          f"destination: full step {full_slice} sh; ORCL reports 2026-12-14 "
          f"(within {EARNINGS_HALVE_DAYS} days) so the step halves to "
          f"{half_slice} sh; vol-parity destination shares = "
          f"floor({half_slice} x {src_atr:.2f} / {dst_atr:.2f}) = "
          f"{math.floor(half_slice * src_atr / dst_atr)} sh ORCL.")
    print()
    print("Selftest expectations to hand-check: IREN triggered (grade C; "
          "#72 gate off on the Dec 4 close); ORCL appears in the candidate "
          "table with its Dec 14 earnings (6 trading days / 10 calendar "
          "days out) and its filter results stated; any armed transfer "
          "into a name reporting within 14 days shows the halved step.")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Risk-transfer mechanism (live).")
    ap.add_argument("mode", nargs="?", choices=["evaluate", "score",
                                                "alert-diff"],
                    default="evaluate")
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--state", default=None,
                    help="alert-diff only: state file override (testing)")
    ap.add_argument("--snapshot", default=None,
                    help="alert-diff only: snapshot file override (testing)")
    args = ap.parse_args(argv)
    try:
        if args.selftest:
            selftest()
        elif args.mode == "alert-diff":
            text = alert_diff(
                state_path=Path(args.state) if args.state else STATE_PATH,
                snapshot_path=(Path(args.snapshot) if args.snapshot
                               else ALERT_SNAPSHOT_PATH))
            if text:
                print(text)
        elif args.mode == "score":
            print(score())
        else:
            text, _ = evaluate(as_of=args.as_of, dry_run=args.dry_run,
                               verbose=args.verbose)
            print(text)
    except RiskTransferError as exc:
        print(f"risk_transfer: error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
