#!/usr/bin/env python3
"""Replay tests for short_put_strike_alerts. Synthetic positions only."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from short_put_strike_alerts import build_levels, evaluate, short_put_positions

# Synthetic: strike 100, supports at 132 (within 40%), 111 (near the
# 110 multiple -> multiple dropped), 95 (below strike -> excluded),
# 150 (above 40% cap -> excluded); a resistance edge is ignored.
ZONE_LEVELS = [
    {"name": "sup_lo_132.00", "value": 132.0, "side": "support",
     "zone_lo": 132.0, "zone_hi": 136.0, "touches": 3},
    {"name": "sup_lo_111.00", "value": 111.0, "side": "support",
     "zone_lo": 111.0, "zone_hi": 114.0, "touches": 5},
    {"name": "sup_lo_95.00", "value": 95.0, "side": "support",
     "zone_lo": 95.0, "zone_hi": 97.0, "touches": 2},
    {"name": "sup_lo_150.00", "value": 150.0, "side": "support",
     "zone_lo": 150.0, "zone_hi": 155.0, "touches": 2},
    {"name": "res_lo_140.00", "value": 140.0, "side": "resistance",
     "zone_lo": 140.0, "zone_hi": 145.0, "touches": 2},
]
POS = {"contracts": 10, "strike": 100.0, "expiry": "2029-01-19"}
LEVELS = build_levels(100.0, ZONE_LEVELS)
T0 = 1_800_000_000


def run(price, state, epoch=T0, levels=LEVELS, today="2026-12-24",
        prior=130.0, as_of="2026-12-23", window=True, pos=POS, fp="fp1"):
    return evaluate("XYZ", price, levels, fp, prior, as_of, today, epoch,
                    state, pos, first_poll_window=window)


def main():
    found = short_put_positions({"position_details": {
        "XYZ": {"kind": "short_put", "contracts": 10, "strike": 100.0},
        "ABC": {"kind": "shares", "shares": 5},
        "DEF_PUT": {"kind": "short_put", "contracts": 3, "strike": 50.0},
        "GHI": {"kind": "short_put", "contracts": 0, "strike": 50.0},
    }})
    assert list(found) == ["XYZ", "DEF"], found  # DEF_PUT normalized (2026-12-29)

    values = [lv["value"] for lv in LEVELS]
    # supports 132/111 kept; multiples 125/115/105/100 kept; 110 dropped
    # as a near-duplicate of support 111.
    assert values == [132.0, 125.0, 115.0, 111.0, 105.0, 100.0], values

    # Gap down through 125 and 115 at the open: prior close seeds sides.
    payload, state, info = run(114.0, {})
    assert payload and info["gap_seed"], (payload, info)
    assert {c["direction"] for c in payload["crossed"]} == {"down"}
    assert len(payload["lines"]) == 2
    assert "crossed below" in payload["lines"][0]
    assert "14.0% above strike" in payload["lines"][1]

    # Whipsaw back above 115 within cooldown, <1% beyond: suppressed.
    payload, state, info = run(115.5, state, epoch=T0 + 300)
    assert payload is None and info["suppressed"] >= 1, (payload, info)

    # Dip back below (suppressed, sides update), then reclaim with
    # >=1% beyond the cooled level bypasses the cooldown.
    payload, state, info = run(114.5, state, epoch=T0 + 450)
    assert payload is None and info["suppressed"] >= 1, (payload, info)
    payload, state, info = run(117.0, state, epoch=T0 + 600)
    assert payload and "reclaimed" in payload["lines"][0], payload

    # Cross below the strike itself.
    payload, state, info = run(99.0, state, epoch=T0 + 7200)
    assert payload and "the strike" in payload["lines"][0], payload
    assert "At/below strike" in payload["lines"][1]

    # Mid-session zones rebuild re-seeds: no false cross.
    _, state, _ = run(130.0, {})
    payload, _, info = run(114.0, state, epoch=T0 + 3600, fp="fp2")
    assert payload is None and info["fingerprint_changed"], (payload, info)

    # Rolled strike re-seeds silently.
    rolled = {"contracts": 10, "strike": 90.0, "expiry": "2029-01-19"}
    payload, _, _ = run(95.0, state, epoch=T0 + 3600,
                        levels=build_levels(90.0, ZONE_LEVELS), pos=rolled)
    assert payload is None, payload

    # First install mid-session (outside first-poll window) seeds silently.
    payload, _, info = run(114.0, {}, window=False)
    assert payload is None and not info["gap_seed"]

    # No cross, no alert.
    payload, _, _ = run(130.0, {})
    assert payload is None

    print("short_put_strike_alerts replay tests: PASS (9 cases)")


if __name__ == "__main__":
    main()
