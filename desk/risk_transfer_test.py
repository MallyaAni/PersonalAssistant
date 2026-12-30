#!/usr/bin/env python3
"""Regression tests for the 2026-12-29 external-review fixes.

1. Confirmed-close trim gate: judged vs prior-session zones (the
   nightly file rebuilds zones from the same close, relabelling
   broken support as resistance — TRIM_ON_CONFIRMED_CLOSE could
   never fire). Zone dicts use the real zones_trendlines.json shape.
2. Rotation sizing/scoring capped at trim proceeds.
3. Dec 29, 2026 decisions: breakout destinations OFF by default
   (at-support stays eligible); catalyst guard armed -> no
   destination named (guard parity dates in guard_events_test.py).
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


def _dest_ctx(entry):
    return {"zones": {"tickers": {"DEST": entry}},
            "grades": {"DEST": "A"},
            # Reported recently, next not scheduled: earnings_ok
            # without needing price history in this unit test.
            "earnings": {"DEST": {"dates": ["2026-12-01"]}},
            "prior_zones": None}


def test_breakout_destinations_off_by_default():
    assert rt.BREAKOUT_DESTINATIONS_ENABLED is False
    # Breakout-only: close 16.50 through resistance hi 16.09
    # (within 1 ATR), support far below (>0.5 ATR above its hi).
    entry = {"as_of": "2026-12-29", "last_close": 16.50, "atr14": 1.0,
             "ema21": 15.0,
             "support_zones": [zone(11.21, 11.34)],
             "inside_zone": [],
             "resistance_zones": [zone(14.95, 16.09)]}
    out = rt.destination_check("DEST", _dest_ctx(entry), {}, {}, 0,
                               "2026-12-29", {})
    assert out["breakout"] is True and out["at_support"] is False, out
    assert out["location"] == "breakout", out
    assert out["location_ok"] is False, out
    assert out["eligible"] is False, out
    # The flag is the gate: flipping it (registered backtest pass
    # only) makes the same breakout eligible.
    rt.BREAKOUT_DESTINATIONS_ENABLED = True
    try:
        out_on = rt.destination_check("DEST", _dest_ctx(entry), {}, {},
                                      0, "2026-12-29", {})
        assert out_on["location_ok"] is True, out_on
        assert out_on["eligible"] is True, out_on
    finally:
        rt.BREAKOUT_DESTINATIONS_ENABLED = False


def test_at_support_destination_stays_eligible():
    # Inside support, room >= 1.5 ATR to overhead resistance.
    entry = {"as_of": "2026-12-29", "last_close": 12.00, "atr14": 1.0,
             "ema21": 12.50,
             "support_zones": [zone(11.21, 12.40)],
             "inside_zone": [],
             "resistance_zones": [zone(14.95, 16.09)]}
    out = rt.destination_check("DEST", _dest_ctx(entry), {}, {}, 0,
                               "2026-12-29", {})
    assert out["at_support"] is True, out
    assert out["location"] == "at_support", out
    assert out["eligible"] is True, out


def test_guard_armed_names_no_destination():
    guard = rt.guard_status("2026-12-29")  # chip-law window
    assert guard["armed"] is True, guard
    assert guard["text"].startswith("guard on, no new buys"), guard
    fake_eligible = [{"ticker": "DEST", "eligible": True}]
    assert rt.apply_guard_to_eligible(fake_eligible, guard) == []
    clear = rt.guard_status("2027-01-05")
    assert clear["armed"] is False, clear
    assert rt.apply_guard_to_eligible(fake_eligible, clear) == fake_eligible
    # Alert label under guard names no destination, not even CASH.
    label = rt._dest_label({"destination": None}, guard)
    assert "guard on, no new buys" in label and "CASH" not in label, label


def test_destinations_hold_and_alert_says_hold():
    assert rt.DESTINATIONS_ENABLED is False
    assert rt.BEST_BUYS_ENABLED is False
    label = rt._dest_label({"destination": None}, {"armed": False})
    assert "Hold" in label and "CASH" not in label, label
    import json, tempfile
    from pathlib import Path as _P
    with tempfile.TemporaryDirectory() as td:
        state = _P(td) / "state.json"; snap = _P(td) / "snap.json"
        snap.write_text(json.dumps({"as_of": "2026-12-28", "guard": {"armed": True},
                                    "transfers": []}))
        state.write_text(json.dumps({
            "as_of": "2026-12-29", "guard": {"armed": True},
            "transfers": [{"source": "IREN", "destination": None,
                           "action": "trim_to_cash", "step_pct": 0.15,
                           "slice_shares": 150,
                           "trigger_reasons": ["live grade B"]}]}))
        alert = rt.alert_diff(state, snap)
        assert alert.startswith("Hold — IREN"), alert
        assert "Risk transfer armed" not in alert and "TRIM" not in alert, alert


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("all risk_transfer regression tests passed")
