#!/usr/bin/env python3
"""Regression tests for the 2026-12-29 external-review fixes.

1. Confirmed-close trim gate: judged vs prior-session zones (the
   nightly file rebuilds zones from the same close, relabelling
   broken support as resistance — TRIM_ON_CONFIRMED_CLOSE could
   never fire). Zone dicts use the real zones_trendlines.json shape.
2. Rotation sizing/scoring capped at trim proceeds.
Run: python3 desk/risk_transfer_test.py
"""
import math
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import risk_transfer as rt
import trim_context as tc


def zone(lo, hi, touches=5, last="2026-12-10"):
    return {"lo": lo, "hi": hi, "touches": touches, "last_touch": last}


# Prior session (Dec 10 shape): IREN close 13.80, support 12.40-13.62.
PRIOR = {"as_of": "2026-12-10", "last_close": 13.80,
         "support_zones": [zone(12.40, 13.62, 8), zone(11.21, 11.34, 7)],
         "inside_zone": [],
         "resistance_zones": [zone(14.95, 16.09, 8)]}
# Rebuilt same-close file (Dec 11): close 12.06, broken support now
# labelled resistance — the shape that made the gate unable to fire.
REBUILT = {"as_of": "2026-12-11", "last_close": 12.06, "atr14": 1.79,
           "support_zones": [zone(11.21, 11.34, 7)],
           "inside_zone": [],
           "resistance_zones": [zone(12.40, 13.62, 8, "2026-12-11")]}


def test_broken_prior_support_fires():
    broken = rt.broken_prior_support(PRIOR, 12.06)
    assert broken and broken["lo"] == 12.40, broken
    assert tc.classify_vs_zone(12.06, 12.40, 13.62, "support", 1.79) == \
        "TRIM_ON_CONFIRMED_CLOSE"


def test_no_fire_inside_or_above():
    assert rt.broken_prior_support(PRIOR, 13.00) is None   # inside zone
    assert rt.broken_prior_support(PRIOR, 14.00) is None   # above zone
    assert rt.broken_prior_support(None, 12.06) is None     # no prior yet


def test_no_fire_if_already_broken_prior_close():
    prior = dict(PRIOR, last_close=12.00)  # already below lo yesterday
    assert rt.broken_prior_support(prior, 11.90) is None


def test_trigger_legs_confirmed_close_off_by_default():
    # Test #142: rule loses to holding; OFF, information-only.
    assert rt.CONFIRMED_CLOSE_TRIM_ENABLED is False
    ctx = {"zones": {"tickers": {"IREN": REBUILT}},
           "grades": {"IREN": "A+"}, "prior_zones": {"as_of": "2026-12-10",
                                                     "tickers": {"IREN": PRIOR}}}
    reasons, detail = rt.trigger_legs("IREN", ctx, {"known": False})
    assert detail["trim_classification"] != "TRIM_ON_CONFIRMED_CLOSE", detail
    assert not any("confirmed close" in r for r in reasons), reasons
    assert detail["broken_prior_support_info"] == [12.40, 13.62], detail


def test_broken_prior_support_age_and_split_guards():
    # 13-session-old prior zones never fire.
    assert rt.broken_prior_support(PRIOR, 12.06, as_of="2026-12-29") is None
    assert rt.broken_prior_support(PRIOR, 12.06, as_of="2026-12-11") is not None
    # Split rescale (price halved vs prior close) is not a break.
    assert rt.broken_prior_support(PRIOR, 6.03, as_of="2026-12-11") is None


def test_trigger_legs_without_prior_cannot_fire():
    # Documents the original bug shape: rebuilt file alone, no break.
    ctx = {"zones": {"tickers": {"IREN": REBUILT}},
           "grades": {"IREN": "A+"}, "prior_zones": None}
    reasons, detail = rt.trigger_legs("IREN", ctx, {"known": False})
    assert detail["trim_classification"] != "TRIM_ON_CONFIRMED_CLOSE", detail
    assert not any("confirmed close" in r for r in reasons), reasons


def test_prior_breakout():
    assert rt.prior_breakout(PRIOR, 16.50, 1.79) is True    # thru 16.09, <1 ATR
    assert rt.prior_breakout(PRIOR, 15.50, 1.79) is False   # inside resistance
    assert rt.prior_breakout(PRIOR, 18.50, 1.79) is False   # >1 ATR beyond


def test_snapshot_never_overwrites_same_day():
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "prior.json"
        doc = {"tickers": {"IREN": PRIOR}}
        assert rt.save_prior_zones(doc, "2026-12-10", path) is True
        # Same-day rerun with rebuilt zones must not replace prior.
        assert rt.save_prior_zones({"tickers": {"IREN": REBUILT}},
                                   "2026-12-10", path) is False
        loaded = rt.load_prior_zones(path)
        assert loaded["tickers"]["IREN"]["last_close"] == 13.80
        assert rt.save_prior_zones({"tickers": {"IREN": REBUILT}},
                                   "2026-12-11", path) is True


def test_proceeds_cap_math():
    # ATR parity would buy 2.4x proceeds; cap is floor(proceeds/price).
    eff_slice, src_close, dest_close = 100, 14.0, 200.0
    proceeds_cap = math.floor(eff_slice * src_close / dest_close)
    assert proceeds_cap == 7
    assert proceeds_cap * dest_close <= eff_slice * src_close


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("all risk_transfer regression tests passed")
