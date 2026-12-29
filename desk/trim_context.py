#!/usr/bin/env python3
"""ATR context gate for trim calls (Ani directive, 2026-12-06).

Computes the volatility / level-quality context that must accompany every
trim call BEFORE any trim language is used:

  * distance from price to the decision level in $, % and ATR units
  * level quality from the zones file's touch counts (1 touch = fragile)
  * proximity classification (inside zone / within PROXIMITY_ATR of an
    unbroken support / clear / beyond the level)
  * ATR-scaled expected ranges for 1 day and N days (sqrt(t) scaling)
  * a derived action classification -- WAIT / TRIM_INTO_STRENGTH /
    TRIM_ON_CONFIRMED_CLOSE -- chosen by the computed state, plus a
    framing sentence assembled from the computed values

This module computes CONTEXT AND FRAMING ONLY. It changes no trigger, no
level, no grade logic and no trim size: closes vs zones still decide.

Everything is computed at call time from a FRESH read of
zones_trendlines.json (never cached, never hardcoded). The level passed
in must match a zone actually present in the file for that ticker --
otherwise the module exits non-zero with a clear error. No silent
fallbacks.

Usage:
    python3 trim_context.py IREN --level 13.56
    python3 trim_context.py ORCL --zone 97.29 99.87
    python3 trim_context.py IREN --zone 17.97 18.54 --price 17.60
    python3 trim_context.py IREN --level 13.56 --price 14.31 --days 5
    python3 trim_context.py IREN --level 13.56 --framing-only

Importable:
    from trim_context import compute_context
    ctx = compute_context("IREN", lo=13.56, hi=13.56)          # price = file last_close
    ctx = compute_context("IREN", lo=13.56, hi=13.56, price=14.31)
"""

import argparse
import json
import math
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Named parameters -- the ONLY fixed numbers in this module.
# Everything else is derived from the zones file and the caller's inputs.
# ---------------------------------------------------------------------------

# Ani's proximity rule (2026-12-06): price within this many ATRs above an
# unbroken support level = selling there is selling into support -> WAIT.
PROXIMITY_ATR = 0.5

# Level-quality labels, from the zones file's touch counts.
FRAGILE_TOUCHES = 1      # a level tested this many times (or fewer) is fragile
ESTABLISHED_TOUCHES = 3  # a level tested at least this many times is established

# Default horizon for the multi-day ATR-scaled expected range (days).
DEFAULT_RANGE_DAYS = 2

# A caller-supplied level matches a file zone when both edges agree to
# within this many dollars (zones are stored to the cent).
MATCH_TOLERANCE = 0.011

# Zones file: sits next to this module; read fresh on every call.
DEFAULT_ZONES_PATH = Path(__file__).resolve().parent / "zones_trendlines.json"


class TrimContextError(Exception):
    """Raised for any missing/invalid input -- never silently defaulted."""


# ---------------------------------------------------------------------------
# Data access -- fresh read on every call, no caching anywhere.
# ---------------------------------------------------------------------------

def load_zones(zones_path=None):
    path = Path(zones_path) if zones_path else DEFAULT_ZONES_PATH
    if not path.exists():
        raise TrimContextError(f"zones file not found: {path}")
    with open(path) as fh:
        return json.load(fh), str(path)


def get_ticker(zones_data, ticker):
    tickers = zones_data.get("tickers", {})
    if ticker not in tickers:
        raise TrimContextError(
            f"ticker {ticker!r} not in zones file "
            f"({len(tickers)} tickers present)"
        )
    return tickers[ticker]


def iter_zones(entry):
    """Yield (source_list, side, zone) for every daily zone of a ticker."""
    for zone in entry.get("support_zones", []):
        yield "support_zones", "support", zone
    for zone in entry.get("resistance_zones", []):
        yield "resistance_zones", "resistance", zone
    # A zone the current price sits inside acts as support-side context
    # (tested-not-broken while price holds in/above it).
    for zone in entry.get("inside_zone", []):
        yield "inside_zone", "support", zone


def resolve_zone(entry, ticker, lo, hi, side=None):
    """Match the caller's level against a zone actually in the file.

    Returns (zone_dict, side, source_list). Raises TrimContextError when
    no file zone matches -- a level the file does not carry is an error,
    never an invitation to improvise one.
    """
    matches = []
    for source, zone_side, zone in iter_zones(entry):
        if (abs(zone["lo"] - lo) <= MATCH_TOLERANCE
                and abs(zone["hi"] - hi) <= MATCH_TOLERANCE):
            if side is None or side == zone_side:
                matches.append((zone, zone_side, source))
    if not matches:
        available = [
            f"{src} [{z['lo']:.2f}-{z['hi']:.2f}] x{z['touches']}"
            for src, _, z in iter_zones(entry)
        ]
        raise TrimContextError(
            f"level [{lo}, {hi}]"
            + (f" (side={side})" if side else "")
            + f" not found in zones file for {ticker}. "
            f"Zones on file: " + ("; ".join(available) if available else "none")
        )
    # Prefer an exact side-list match over an inside_zone duplicate.
    matches.sort(key=lambda m: 0 if m[2] != "inside_zone" else 1)
    zone, zone_side, source = matches[0]
    return zone, zone_side, source


# ---------------------------------------------------------------------------
# Computation -- every number below is derived from the inputs.
# ---------------------------------------------------------------------------

def quality_label(touches):
    if touches <= FRAGILE_TOUCHES:
        return "fragile"
    if touches < ESTABLISHED_TOUCHES:
        return "developing"
    return "established"


def expected_range(price, atr, days):
    """ATR-scaled expected range: +/- ATR * sqrt(days) around price."""
    half = atr * math.sqrt(days)
    return {
        "days": days,
        "half_width": round(half, 2),
        "half_width_pct": round(100.0 * half / price, 2),
        "low": round(price - half, 2),
        "high": round(price + half, 2),
    }



def classify_vs_zone(price, lo, hi, side, atr):
    """Action classification of a price vs one zone (Ani, 2026-12-06).

    The only sanctioned executions: trim/rotate into strength on a
    bounce TO the strength level, or trim on a confirmed CLOSE beyond
    the decision level. Everything else is WAIT. Extracted 2026-12-29
    so callers can classify a close against the PRIOR session's zones:
    the nightly zones file is rebuilt from the same close it is judged
    against, so a broken support is relabelled resistance and
    TRIM_ON_CONFIRMED_CLOSE could never fire from that file alone
    (external review, 2026-12-29; verified 0/464 support zones with
    price below lo in the Dec 29 file).
    """
    if lo <= price <= hi:
        return "TRIM_INTO_STRENGTH" if side == "resistance" else "WAIT"
    if side == "support":
        return "TRIM_ON_CONFIRMED_CLOSE" if price < lo else "WAIT"
    # resistance, price outside the zone
    if price > hi or (lo - price) / atr <= PROXIMITY_ATR:
        return "TRIM_INTO_STRENGTH"
    return "WAIT"


def compute_context(ticker, lo, hi, price=None, side=None,
                    days=DEFAULT_RANGE_DAYS, zones_path=None):
    """Compute the full ATR context for one ticker / decision level.

    ticker : symbol, must exist in the zones file
    lo, hi : decision level or zone edges; must match a zone in the file
    price  : price to judge from (default: the file's last_close)
    side   : optional 'support' / 'resistance' disambiguation
    days   : horizon for the multi-day expected range
    """
    ticker = ticker.upper()
    zones_data, zones_file = load_zones(zones_path)
    entry = get_ticker(zones_data, ticker)

    atr = entry.get("atr14")
    if not atr:
        raise TrimContextError(f"{ticker}: no atr14 in zones file")
    if price is None:
        price = entry.get("last_close")
        price_source = "zones_file last_close"
        if price is None:
            raise TrimContextError(f"{ticker}: no last_close in zones file")
    else:
        price_source = "argument"
    price = float(price)

    zone, zone_side, zone_source = resolve_zone(entry, ticker, lo, hi, side)
    zlo, zhi = float(zone["lo"]), float(zone["hi"])
    touches = int(zone["touches"])
    quality = quality_label(touches)
    width = zhi - zlo

    # --- position of price relative to the zone ---------------------------
    if zlo <= price <= zhi:
        state = "inside_zone"
        near_edge = None
        dist_usd = 0.0
    elif price > zhi:
        state = "above_zone"
        near_edge = zhi
        dist_usd = price - zhi
    else:
        state = "below_zone"
        near_edge = zlo
        dist_usd = zlo - price
    dist_atr = dist_usd / atr
    dist_pct = 100.0 * dist_usd / price if price else 0.0

    proximity_fires = (
        zone_side == "support"
        and state == "above_zone"
        and dist_atr <= PROXIMITY_ATR
    )
    classification = classify_vs_zone(price, zlo, zhi, zone_side, atr)

    ctx = {
        "ticker": ticker,
        "as_of": entry.get("as_of"),
        "zones_file": zones_file,
        "zones_generated_at": zones_data.get("generated_at"),
        "price": round(price, 2),
        "price_source": price_source,
        "atr14": atr,
        "atr_pct_of_price": round(100.0 * atr / price, 2),
        "level": {
            "lo": zlo,
            "hi": zhi,
            "side": zone_side,
            "source_list": zone_source,
            "touches": touches,
            "last_touch": zone.get("last_touch"),
            "quality": quality,
            "width_usd": round(width, 2),
            "width_atr": round(width / atr, 2),
        },
        "position": {
            "state": state,
            "distance_to_near_edge_usd": round(dist_usd, 2),
            "distance_pct": round(dist_pct, 2),
            "distance_atr": round(dist_atr, 2),
        },
        "proximity_rule": {
            "threshold_atr": PROXIMITY_ATR,
            "fires": proximity_fires,
        },
        "expected_ranges": {
            "1d": expected_range(price, atr, 1),
            f"{days}d": expected_range(price, atr, days),
        },
        "classification": classification,
    }
    ctx["framing"] = build_framing(ctx)
    return ctx


def _zone_text(level):
    if level["lo"] == level["hi"]:
        return f"${level['lo']:.2f}"
    return f"${level['lo']:.2f}-${level['hi']:.2f}"


def build_framing(ctx):
    """One-to-two-line framing sentence assembled from computed values."""
    t = ctx["ticker"]
    price = ctx["price"]
    atr = ctx["atr14"]
    lvl = ctx["level"]
    pos = ctx["position"]
    zone_txt = _zone_text(lvl)
    qual = (f"{lvl['quality']}, {lvl['touches']} touch"
            f"{'es' if lvl['touches'] != 1 else ''}")
    rng = ctx["expected_ranges"]["1d"]
    vol_txt = (f"ATR ${atr:.2f} ({ctx['atr_pct_of_price']:.1f}% of price; "
               f"1-day expected range ${rng['low']:.2f}-${rng['high']:.2f})")

    if pos["state"] == "inside_zone":
        if lvl["side"] == "resistance":
            return (
                f"{t} at ${price:.2f} is INSIDE the {zone_txt} strength zone "
                f"({qual}) -- trimming here is trimming into strength, the "
                f"sanctioned execution. {vol_txt}."
            )
        return (
            f"{t} at ${price:.2f} is INSIDE the {zone_txt} zone ({qual}) -- "
            f"tested-not-broken; a close inside the zone is not a break and "
            f"no trim is sanctioned here. {vol_txt}."
        )

    if lvl["side"] == "support" and pos["state"] == "above_zone":
        dist_txt = (f"{pos['distance_atr']:.2f} ATR (${pos['distance_to_near_edge_usd']:.2f}, "
                    f"{pos['distance_pct']:.1f}%) above the {zone_txt} support ({qual})")
        if ctx["proximity_rule"]["fires"]:
            return (
                f"WAIT -- {t} at ${price:.2f} sits only {dist_txt}: selling "
                f"here is selling into support. The sanctioned executions are "
                f"a bounce into strength or a confirmed close below "
                f"${lvl['lo']:.2f} -- never front-run the level. {vol_txt}."
            )
        return (
            f"WAIT -- {t} at ${price:.2f} is {dist_txt}, clear of the "
            f"proximity band; no trim is sanctioned until a confirmed close "
            f"below ${lvl['lo']:.2f} or a bounce into strength. {vol_txt}."
        )

    if lvl["side"] == "support" and pos["state"] == "below_zone":
        return (
            f"{t} at ${price:.2f} is beyond the {zone_txt} support ({qual}), "
            f"{pos['distance_atr']:.2f} ATR past its lower edge -- a CLOSE "
            f"here confirms the break and the trim step is earned on the "
            f"close, not before it. {vol_txt}."
        )

    # resistance, price outside the zone
    if ctx["classification"] == "TRIM_INTO_STRENGTH":
        return (
            f"{t} at ${price:.2f} has reached the {zone_txt} strength zone "
            f"({qual}; {pos['distance_atr']:.2f} ATR from its near edge) -- "
            f"trimming into strength is the sanctioned execution. {vol_txt}."
        )
    return (
        f"WAIT -- {t} at ${price:.2f} is {pos['distance_atr']:.2f} ATR "
        f"(${pos['distance_to_near_edge_usd']:.2f}) below the {zone_txt} "
        f"strength zone ({qual}); the strength level has not been reached. "
        f"{vol_txt}."
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="ATR context gate for a trim decision level.")
    ap.add_argument("ticker")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--level", type=float,
                       help="single decision level (must be a point zone in the file)")
    group.add_argument("--zone", type=float, nargs=2, metavar=("LO", "HI"),
                       help="decision zone edges (must match a zone in the file)")
    ap.add_argument("--price", type=float, default=None,
                    help="price to judge from (default: file last_close)")
    ap.add_argument("--side", choices=["support", "resistance"], default=None)
    ap.add_argument("--days", type=int, default=DEFAULT_RANGE_DAYS,
                    help="multi-day horizon for the expected range")
    ap.add_argument("--zones", default=None,
                    help="zones file path (default: zones_trendlines.json beside this script)")
    ap.add_argument("--framing-only", action="store_true",
                    help="print only the framing line")
    args = ap.parse_args(argv)

    if args.level is not None:
        lo = hi = args.level
    else:
        lo, hi = args.zone
    if hi < lo:
        lo, hi = hi, lo

    try:
        ctx = compute_context(args.ticker, lo, hi, price=args.price,
                              side=args.side, days=args.days,
                              zones_path=args.zones)
    except TrimContextError as exc:
        print(f"trim_context: error: {exc}", file=sys.stderr)
        return 2

    if args.framing_only:
        print(ctx["framing"])
    else:
        print(json.dumps(ctx, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
