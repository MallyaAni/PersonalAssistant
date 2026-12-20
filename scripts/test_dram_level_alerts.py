#!/usr/bin/env python3
"""Replay tests for dram_level_alerts.evaluate. Synthetic levels only."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dram_level_alerts import evaluate, held_shares

ZONES = {
    "fingerprint": "fp1",
    "levels": [
        {"name": "sup_lo_90.00", "value": 90.0, "side": "support",
         "zone_lo": 90.0, "zone_hi": 92.0, "touches": 2, "last_touch": "x"},
        {"name": "sup_hi_92.00", "value": 92.0, "side": "support",
         "zone_lo": 90.0, "zone_hi": 92.0, "touches": 2, "last_touch": "x"},
        {"name": "res_lo_110.00", "value": 110.0, "side": "resistance",
         "zone_lo": 110.0, "zone_hi": 112.0, "touches": 2, "last_touch": "x"},
        {"name": "res_hi_112.00", "value": 112.0, "side": "resistance",
         "zone_lo": 110.0, "zone_hi": 112.0, "touches": 2, "last_touch": "x"},
    ],
}
T0 = 1_800_000_000


def run(price, state, epoch=T0, zones=ZONES, today="2026-12-21",
        prior=100.0, as_of="2026-12-18", window=True):
    return evaluate(price, zones, prior, as_of, today, epoch, state, 10,
                    first_poll_window=window)


def main():
    assert held_shares({"position_details": {"DRAM": {"kind": "shares", "shares": 5}}}) == 5
    assert held_shares({"position_details": {"DRAM": {"kind": "none", "shares": 0}}}) == 0
    assert held_shares({}) == 0

    # Gap down through support at the open: prior close seeds sides.
    payload, state, info = run(89.0, {})
    assert payload and info["gap_seed"], (payload, info)
    assert {c["direction"] for c in payload["crossed"]} == {"down"}
    assert len(payload["lines"]) == 2
    assert "crossed below support" in payload["lines"][0]

    # Whipsaw back above within cooldown, <1% beyond: suppressed.
    payload, state, info = run(90.5, state, epoch=T0 + 300)
    assert payload is None and info["suppressed"] >= 1, (payload, info)

    # Material move >=1% beyond a cooled level bypasses the cooldown.
    payload, state, info = run(89.5, state, epoch=T0 + 600)
    assert payload is None and info["suppressed"] >= 1  # whipsaw, suppressed
    payload, state, info = run(93.5, state, epoch=T0 + 900)
    assert payload and payload["crossed"], (payload, info)

    # Alias edges at the same value dedupe to one alert entry.
    alias = {"fingerprint": "fpA", "levels": [
        {"name": "sup_hi_92.00", "value": 92.0, "side": "support",
         "zone_lo": 90.0, "zone_hi": 92.0, "touches": 2, "last_touch": "x"},
        {"name": "res_lo_92.00", "value": 92.0, "side": "resistance",
         "zone_lo": 92.0, "zone_hi": 94.0, "touches": 2, "last_touch": "x"},
    ]}
    payload, _, info = run(91.0, {}, zones=alias)
    assert payload and len(payload["crossed"]) == 1 and info["suppressed"] == 1

    # Mid-session zones rebuild re-seeds at current price: no false cross.
    _, state, _ = run(100.0, {})
    rebuilt = dict(ZONES, fingerprint="fp2")
    payload, _, info = run(89.0, state, epoch=T0 + 3600, zones=rebuilt)
    assert payload is None and info["fingerprint_changed"], (payload, info)

    # No cross, no alert; first install mid-session seeds silently.
    payload, _, _ = run(100.0, {}, window=False)
    assert payload is None
    payload, _, info = run(89.0, {}, window=False)
    assert payload is None and not info["gap_seed"]

    # Gap up through resistance.
    payload, _, _ = run(113.0, {})
    assert payload and "crossed above resistance" in payload["lines"][0]

    print("dram_level_alerts replay tests: PASS (8 cases)")


if __name__ == "__main__":
    main()
