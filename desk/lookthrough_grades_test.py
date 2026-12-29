#!/usr/bin/env python3
"""Tests for lookthrough_grades.py staleness flagging and prior-grade
display (external review Dec 29, 2026, Finding 4):

- hand-entered Samsung / SK hynix stances carry as-of + expiry;
  past expiry they are flagged stale in the result and reasons,
  with grade math unchanged;
- prior_grade shows the real prior look-through letter when one is
  supplied (a downgrade displays as a downgrade), and is None —
  never the current letter, never the panel prior — when it is not.

Run: python3 lookthrough_grades_test.py
"""
import datetime
import os
import sys

FILES = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, FILES)
import lookthrough_grades as lt  # noqa: E402

passed = failed = 0


def check(name, fn):
    global passed, failed
    try:
        fn()
        passed += 1
        print(f"  PASS: {name}")
    except AssertionError as e:
        failed += 1
        print(f"  FAIL: {name} — {e}")


FRESH = datetime.date(2026, 12, 29)
STALE = datetime.date(2027, 2, 15)


def board():
    return {"MU": {"ticker": "MU", "grade": "A+", "conviction": 1.0,
                   "stances": {"fund": 1, "value": 1, "rot": 1,
                               "sent": 1}}}


def t_foreign_stances_dated():
    for key, spec in lt.FOREIGN_STANCES.items():
        as_of = datetime.date.fromisoformat(spec["as_of"])
        expires = datetime.date.fromisoformat(spec["expires"])
        assert expires > as_of, (key, spec)


def t_fresh_not_flagged():
    r = lt.lookthrough("DRAM", board(), today=FRESH)
    assert r["stale_foreign_stances"] == [], r["stale_foreign_stances"]
    assert r["staleness_warning"] is None
    keys = {s["key"] for s in r["foreign_stances"]}
    assert keys == {"SAMSUNG", "SKHYNIX"}, keys
    assert all(not s["stale"] for s in r["foreign_stances"])
    assert "stale" not in r["reasons"]["fund"]


def t_stale_flagged_math_unchanged():
    fresh = lt.lookthrough("DRAM", board(), today=FRESH)
    stale = lt.lookthrough("DRAM", board(), today=STALE)
    assert set(stale["stale_foreign_stances"]) == {"SAMSUNG", "SKHYNIX"}
    w = stale["staleness_warning"]
    assert w and "Samsung" in w and "SK hynix" in w and "stale" in w, w
    assert "2026-10-29" in w and "2027-01-31" in w, w
    assert w in stale["reasons"]["fund"]
    assert w in stale["reasons"]["sent"]
    # Flag only: grade, votes, stances, conviction identical.
    for k in ("grade", "votes", "stances", "weighted_stances",
              "conviction", "coverage_pct"):
        assert stale[k] == fresh[k], (k, stale[k], fresh[k])


def t_expiry_boundary():
    # On the expiry date itself the stance is still current.
    on = lt.foreign_stance_status("SAMSUNG", datetime.date(2027, 1, 31))
    after = lt.foreign_stance_status("SAMSUNG", datetime.date(2027, 2, 1))
    assert on["stale"] is False and after["stale"] is True


def t_smh_only_skhynix():
    r = lt.lookthrough("SMH", board(), today=STALE)
    assert r["stale_foreign_stances"] == ["SKHYNIX"], \
        r["stale_foreign_stances"]
    assert "Samsung" not in r["staleness_warning"]


def t_no_foreign_no_warning():
    r = lt.lookthrough("VOO", board(), today=STALE)
    assert r["foreign_stances"] == []
    assert r["staleness_warning"] is None


def t_downgrade_displays():
    # Empty board: DRAM grades B on the foreign stances alone.
    daily = [{"ticker": "DRAM", "grade": "C", "prior_grade": "C"}]
    lt.apply_lookthrough(daily, prior_grades={"DRAM": "A+"},
                         today=FRESH)
    dram = daily[0]
    assert dram["grade"] == "B", dram["grade"]
    assert dram["prior_grade"] == "A+", dram["prior_grade"]


def t_prior_unknown_is_none_not_current():
    daily = [{"ticker": "DRAM", "grade": "C", "prior_grade": "C"}]
    lt.apply_lookthrough(daily, today=FRESH)
    dram = daily[0]
    # Not the current letter copied over, not the panel prior "C"
    # leaking through as if it were a look-through letter.
    assert dram["prior_grade"] is None, dram["prior_grade"]
    for e in daily:
        assert e["prior_grade"] is None, e


def t_invalid_prior_ignored():
    daily = []
    lt.apply_lookthrough(daily, prior_grades={"DRAM": "Z"},
                         today=FRESH)
    dram = [e for e in daily if e["ticker"] == "DRAM"][0]
    assert dram["prior_grade"] is None


def t_stale_warning_on_entry():
    daily = []
    lt.apply_lookthrough(daily, today=STALE)
    dram = [e for e in daily if e["ticker"] == "DRAM"][0]
    assert set(dram["lookthrough"]["stale_foreign_stances"]) == \
        {"SAMSUNG", "SKHYNIX"}
    assert dram["lookthrough"]["staleness_warning"]
    voo = [e for e in daily if e["ticker"] == "VOO"][0]
    assert voo["lookthrough"]["staleness_warning"] is None


def t_a_plus_to_c_is_sell_not_hold():
    # MU bearish C on the board grades DRAM C today; yesterday's
    # look-through letter was A+. Shows A+ -> C, action Sell (the
    # same transition rule as other rows), never hard-coded Hold.
    daily = [{"ticker": "MU", "grade": "C", "conviction": 0.5,
              "stances": {"fund": -1, "value": -1, "rot": -1,
                          "sent": -1}},
             {"ticker": "DRAM", "grade": "C", "prior_grade": "C"}]
    lt.apply_lookthrough(daily, prior_grades={"DRAM": "A+"},
                         today=FRESH)
    dram = [e for e in daily if e["ticker"] == "DRAM"][0]
    assert dram["prior_grade"] == "A+", dram["prior_grade"]
    assert dram["grade"] == "C", dram["grade"]
    assert dram["action"] == "Sell", dram["action"]


def t_transition_action_matches_other_rows():
    assert lt.transition_action("B", "A") == "Buy"
    assert lt.transition_action("A+", "A") == "Hold"
    assert lt.transition_action("A", "B") == "Sell"
    assert lt.transition_action("B", "C") == "Wait"
    # Unknown prior is not permission.
    assert lt.transition_action(None, "A+") == "Wait"


def t_prior_lookthrough_grades_from_prev_doc():
    prev = {"daily_grades": [
        {"ticker": "DRAM", "grade": "A+", "lookthrough": {"x": 1}},
        {"ticker": "MU", "grade": "A+"},
        {"ticker": "SMH", "grade": "Z", "lookthrough": {"x": 1}},
    ]}
    # Only look-through rows count; panel letters never borrowed.
    assert lt.prior_lookthrough_grades(prev) == {"DRAM": "A+"}
    assert lt.prior_lookthrough_grades(None) == {}


for name, fn in [
        ("foreign stances carry as-of + expiry", t_foreign_stances_dated),
        ("fresh stances not flagged", t_fresh_not_flagged),
        ("stale stances flagged, grade math unchanged",
         t_stale_flagged_math_unchanged),
        ("expiry boundary: stale only past expiry", t_expiry_boundary),
        ("SMH flags SK hynix only", t_smh_only_skhynix),
        ("fund without foreign stances never warns",
         t_no_foreign_no_warning),
        ("downgrade displays real prior grade", t_downgrade_displays),
        ("unknown prior is None, not current letter",
         t_prior_unknown_is_none_not_current),
        ("invalid prior grade ignored", t_invalid_prior_ignored),
        ("staleness warning surfaced on applied entry",
         t_stale_warning_on_entry),
        ("A+ -> C shows downgrade, action Sell not Hold",
         t_a_plus_to_c_is_sell_not_hold),
        ("transition action matches other rows",
         t_transition_action_matches_other_rows),
        ("prior look-through grades from prev doc",
         t_prior_lookthrough_grades_from_prev_doc)]:
    check(name, fn)

print(f"{passed}/{passed + failed} pass")
sys.exit(1 if failed else 0)
