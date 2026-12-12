#!/usr/bin/env python3
"""VIX zone context for the decision reads (Ani directive, 2026-12-06:
"Add VIX zones as context").

Reports where the VIX close sits relative to its own support /
resistance zones — the SAME full-history swing-zone construction the
stocks carry (files/zones_trendlines.json, "VIX" entry, built from
^VIX) — alongside the two standing VIX RULE LINES, so the pre-close
and end-of-day reads can frame the volatility backdrop in one line.

CONTEXT ONLY. Ani's standing doctrine: VIX is a context/timing layer,
never a standalone trigger, and EMAs are never decision levels. This
module emits NO classification and NO recommendation, changes no
trigger, no gate and no brake mechanic:

  * the risk-transfer drawdown brake still trips on a VIX close >= 30
    and releases below 30 (files/risk_transfer.py) — a zone-based
    brake release is a separate future decision for Ani, NOT made here;
  * the #72 regime gate still wants a VIX prior close < 25 with a
    1-day change <= +10% — the 25 line below is that rule's level,
    quoted as a rule line, not a zone.

The zones are market-derived levels; the 30 / 25 lines are RULE LINES
(Ani's standing rules). The output keeps the two kinds visibly
distinct — a zone is never presented as a rule and a rule line is
never presented as a zone.

Everything is computed at call time from a FRESH read of
zones_trendlines.json (never cached, never hardcoded). The VIX close
is the zones entry's last_close — the ^VIX daily close of the entry's
as_of date, from the same Yahoo daily series the zones build fetched.
If the VIX entry is missing the module exits non-zero with a clear
error. No silent fallbacks.

Usage:
    python3 vix_context.py                  # full JSON context
    python3 vix_context.py --framing-only   # just the one-line framing

Importable:
    from vix_context import compute_vix_context
    ctx = compute_vix_context()
"""

import argparse
import json
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Named parameters -- the ONLY fixed numbers in this module.
# Everything else is derived from the zones file.
# ---------------------------------------------------------------------------

# Ani's standing VIX rule lines (NOT zones — quoted as rules, with the
# mechanic that owns each one):
BRAKE_LINE = 30.0   # risk-transfer drawdown brake: trips on a VIX close
                    # >= this line, releases below it (risk_transfer.py)
GATE_LINE = 25.0    # #72 regime gate: wants a VIX prior close < this
                    # line (with the 1-day change <= +10% leg)

# Level-quality labels, from the zones file's touch counts — the same
# vocabulary as trim_context.py (1 touch = fragile, 3+ = established).
FRAGILE_TOUCHES = 1
ESTABLISHED_TOUCHES = 3

# Zones file: sits next to this module; read fresh on every call.
DEFAULT_ZONES_PATH = Path(__file__).resolve().parent / "zones_trendlines.json"

# The zones-file key of the VIX context entry (fetched from ^VIX by
# build_zones_trendlines.py — see FETCH_SYMBOLS there).
VIX_KEY = "VIX"


class VixContextError(Exception):
    """Raised for any missing/invalid input -- never silently defaulted."""


# ---------------------------------------------------------------------------
# Data access -- fresh read on every call, no caching anywhere.
# ---------------------------------------------------------------------------

def load_zones(zones_path=None):
    path = Path(zones_path) if zones_path else DEFAULT_ZONES_PATH
    if not path.exists():
        raise VixContextError(f"zones file not found: {path}")
    with open(path) as fh:
        return json.load(fh), str(path)


def quality_label(touches):
    if touches <= FRAGILE_TOUCHES:
        return "fragile"
    if touches < ESTABLISHED_TOUCHES:
        return "developing"
    return "established"


# ---------------------------------------------------------------------------
# Computation -- every number below is derived from the zones file.
# ---------------------------------------------------------------------------

def _zone_view(zone, close, side):
    """A file zone plus its distance from the close (near edge)."""
    if zone is None:
        return None
    lo, hi = float(zone["lo"]), float(zone["hi"])
    if side == "support":
        dist = close - hi          # near edge of a below-close zone
    else:
        dist = lo - close          # near edge of an above-close zone
    touches = int(zone["touches"])
    return {
        "lo": lo,
        "hi": hi,
        "touches": touches,
        "last_touch": zone.get("last_touch"),
        "quality": quality_label(touches),
        "distance_points": round(dist, 2),
        "distance_pct": round(100.0 * dist / close, 2) if close else 0.0,
    }


def _rule_line_view(line, close, name, mechanic):
    """A standing rule line (NOT a zone) and where the close sits vs it."""
    dist = line - close
    return {
        "name": name,
        "level": line,
        "kind": "rule_line",
        "mechanic": mechanic,
        "close_position": "below" if close < line else (
            "above" if close > line else "at"),
        "distance_points": round(dist, 2),
        "distance_pct": round(100.0 * dist / close, 2) if close else 0.0,
    }


def compute_vix_context(zones_path=None):
    """Compute the VIX zone context from a fresh zones-file read.

    Returns a dict: close (+ its source and as_of), position state
    (inside a zone / between zones), the nearest support and
    resistance zones with touch quality and distances, the two rule
    lines (brake 30, #72 gate 25) kept distinct from zones, and a
    one-line framing sentence. Context only — no classification, no
    recommendation.
    """
    zones_data, zones_file = load_zones(zones_path)
    tickers = zones_data.get("tickers", {})
    if VIX_KEY not in tickers:
        raise VixContextError(
            f"{VIX_KEY!r} entry not in zones file "
            f"({len(tickers)} tickers present) — run "
            f"build_zones_trendlines.py to build it"
        )
    entry = tickers[VIX_KEY]

    close = entry.get("last_close")
    if close is None:
        raise VixContextError("VIX entry carries no last_close")
    close = float(close)
    price_source = ("zones file last_close (^VIX daily close, "
                    f"as_of {entry.get('as_of')})")

    inside_list = entry.get("inside_zone", [])
    support = _zone_view(
        (entry.get("support_zones") or [None])[0], close, "support")
    resistance = _zone_view(
        (entry.get("resistance_zones") or [None])[0], close, "resistance")

    if inside_list:
        # The construction can file more than one inside zone (a
        # support-side and a resistance-side cluster can both contain
        # the close). Report them all plus their combined band, and
        # name the strongest (most touches) as the headline zone.
        zones_in = [{
            "lo": float(z["lo"]),
            "hi": float(z["hi"]),
            "touches": int(z["touches"]),
            "last_touch": z.get("last_touch"),
            "quality": quality_label(int(z["touches"])),
        } for z in inside_list]
        state = "inside_zone"
        inside_view = {
            "band_lo": min(z["lo"] for z in zones_in),
            "band_hi": max(z["hi"] for z in zones_in),
            "zones": zones_in,
            "strongest": max(zones_in, key=lambda z: z["touches"]),
        }
    else:
        state = "between_zones"
        inside_view = None

    ctx = {
        "ticker": VIX_KEY,
        "as_of": entry.get("as_of"),
        "zones_file": zones_file,
        "zones_generated_at": zones_data.get("generated_at"),
        "close": round(close, 2),
        "price_source": price_source,
        "context_only": True,
        "position": {"state": state, "inside_zone": inside_view},
        "nearest_support": support,
        "nearest_resistance": resistance,
        "rule_lines": {
            "brake": _rule_line_view(
                BRAKE_LINE, close, "drawdown_brake",
                "risk-transfer brake trips on a VIX close >= 30, "
                "releases below 30 (mechanic unchanged by this module)"),
            "gate72": _rule_line_view(
                GATE_LINE, close, "regime_gate_72",
                "#72 regime gate wants a VIX prior close < 25 "
                "(with the 1-day change <= +10% leg)"),
        },
    }
    ctx["framing"] = build_framing(ctx)
    return ctx


# ---------------------------------------------------------------------------
# Framing -- one line, assembled from the computed values only.
# ---------------------------------------------------------------------------

def _zone_text(z):
    if z["lo"] == z["hi"]:
        return f"{z['lo']:.2f}"
    return f"{z['lo']:.2f}-{z['hi']:.2f}"


def _zone_brief(z):
    return (f"{_zone_text(z)} ({z['quality']}, {z['touches']} touch"
            f"{'es' if z['touches'] != 1 else ''})")


def build_framing(ctx):
    close = ctx["close"]
    pos = ctx["position"]
    sup, res = ctx["nearest_support"], ctx["nearest_resistance"]
    brake = ctx["rule_lines"]["brake"]
    gate = ctx["rule_lines"]["gate72"]

    if pos["state"] == "inside_zone":
        iv = pos["inside_zone"]
        band = {"lo": iv["band_lo"], "hi": iv["band_hi"]}
        s = iv["strongest"]
        s_paren = (f"{s['quality']}, {s['touches']} touch"
                   f"{'es' if s['touches'] != 1 else ''}")
        if len(iv["zones"]) == 1:
            head = (f"VIX {close:.2f} — inside its "
                    f"{_zone_text(band)} zone ({s_paren})")
        else:
            head = (f"VIX {close:.2f} — inside its "
                    f"{_zone_text(band)} zone band "
                    f"({len(iv['zones'])} overlapping zones; strongest "
                    f"{_zone_text(s)} — {s_paren})")
    else:
        head = f"VIX {close:.2f} — between zones"
    parts = [head]

    if sup is not None:
        parts.append(
            f"nearest support {_zone_brief(sup)}, "
            f"{sup['distance_points']:.2f} pts ({sup['distance_pct']:.1f}%) below")
    else:
        parts.append("no support zone on file below")
    if res is not None:
        parts.append(
            f"nearest resistance {_zone_brief(res)}, "
            f"{res['distance_points']:.2f} pts ({res['distance_pct']:.1f}%) above")
    else:
        parts.append("no resistance zone on file above")

    def _rule_phrase(view, label):
        d = view["distance_points"]
        if view["close_position"] == "below":
            return f"{label} {view['level']:.0f} is {abs(d):.2f} pts " \
                   f"({abs(view['distance_pct']):.1f}%) above"
        if view["close_position"] == "above":
            return f"{label} {view['level']:.0f} is {abs(d):.2f} pts " \
                   f"({abs(view['distance_pct']):.1f}%) below"
        return f"close sits exactly on {label} {view['level']:.0f}"

    parts.append(
        "rule lines (not zones): "
        + _rule_phrase(brake, "brake line") + "; "
        + _rule_phrase(gate, "#72 gate line"))
    parts.append("context only — VIX levels set no decision")
    return "; ".join(parts) + "."


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="VIX zone context (context only — never a trigger).")
    ap.add_argument("--zones", default=None,
                    help="zones file path (default: zones_trendlines.json "
                         "beside this script)")
    ap.add_argument("--framing-only", action="store_true",
                    help="print only the framing line")
    args = ap.parse_args(argv)

    try:
        ctx = compute_vix_context(zones_path=args.zones)
    except VixContextError as exc:
        print(f"vix_context: error: {exc}", file=sys.stderr)
        return 2

    if args.framing_only:
        print(ctx["framing"])
    else:
        print(json.dumps(ctx, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
