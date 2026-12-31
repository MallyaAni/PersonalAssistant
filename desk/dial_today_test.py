#!/usr/bin/env python3
"""Tests of desk/dial_today.py. No network.   python3 desk/dial_today_test.py

The live calculator must be the tested rule and nothing else, off by default, and silent when its data is doubtful."""
import csv
import gzip
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "test-162")]
import dial_today as live  # noqa: E402
import market_dial as locked  # noqa: E402  the locked rule of #162

never = lambda d: False  # noqa: E731
always = lambda d: True  # noqa: E731


def closes():
    days, level, r, _ = locked.qqq()
    return [str(d) for d in days], [float(x) for x in 100 * level]


def test_same_rule_as_the_locked_test():
    days, c = closes()
    a, b = live.decisions(c), locked.above(np.array(c))
    assert all((x is None) == np.isnan(y) and (x is None or x == y) for x, y in zip(a, b)), "states differ from test-162"
    own = locked.shares(np.array(c))
    w = live.walk(days, c, days[0], "tested", never)
    changes = [(days[i - 1], int(own[i] == 1.5)) for i in range(1, len(own)) if np.isfinite(own[i]) and (np.isnan(own[i - 1]) or own[i] != own[i - 1])]
    assert w["trades"] == changes, "trades differ from test-162"
    print(f"same states on {len(days)} days and the same {len(changes)} trades as the locked rule")


def test_no_later_close_changes_an_earlier_decision():
    _, c = closes()
    assert live.decisions(c)[:3000] == live.decisions(c[:3000] + [x * 3 for x in c[3000:]])[:3000]


def test_off_by_default():
    d, c = closes()
    assert live.settings("/nowhere/market-dial.json") == (None, "no yes on file")
    assert live.report(d, c, date(2026, 12, 29))["on"] is False
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "s.json"
        for bad in ("", "[]", '{"mode": "on"}', '{"mode": "off", "form": "tested", "yes_date": "2027-01-05", "tqqq_ok": true}', '{"mode": "on", "form": "double", "yes_date": "2027-01-05"}'):
            f.write_text(bad)
            assert live.settings(f)[0] is None, bad
        f.write_text(json.dumps({"mode": "on", "form": "tested", "yes_date": "2027-01-05"}))
        assert live.settings(f) == (None, "the tested form needs Ani's exception for TQQQ")
        f.write_text(json.dumps({"mode": "on", "form": "no borrowing", "yes_date": "2027-01-05"}))
        assert live.settings(f)[0]["form"] == "no borrowing"


def test_buys_wait_for_the_guard_and_sales_do_not():
    d, c = closes()
    free = live.walk(d, c, d[0], "tested", never)["trades"]
    i = next(k for k in range(1, len(free)) if free[k][1] == 1)               # a rise
    day = free[i][0]
    held = live.walk(d, c, d[0], "tested", lambda x: day <= x <= d[d.index(day) + 3])["trades"]
    assert held[i][1] == 1 and held[i][0] == d[d.index(day) + 4], held[i]
    j = next(k for k in range(1, len(free)) if free[k][1] == 0)               # a cut
    assert live.walk(d, c, d[0], "tested", lambda x: x >= free[j][0])["trades"][j] == free[j]
    assert live.walk(d, c, d[0], "tested", always)["trades"] == []


def test_a_guard_without_an_end_stops_the_buy_and_not_the_program():
    """A missing guard file reads as armed on every day."""
    d, c = closes()
    r = live.report(d, c, date.fromisoformat(d[-1]), {"mode": "on", "form": "no borrowing", "yes_date": d[-5]}, armed=always)
    assert r["buy_day"] is None and "waits" in r["text"] and r["holds"] is None, r


def test_mixes_add_up_and_borrow_only_where_allowed():
    for form, m in live.MIX.items():
        for up, mix in m.items():
            assert sum(mix.values()) == 100
            assert (mix["QQQ"] + 3 * mix["TQQQ"]) / 100 == {("tested", 1): 1.5, ("no borrowing", 1): 1.0}.get((form, up), 0.5)
    assert live.put_right({"QQQ": 66, "TQQQ": 34}, "tested", True) and not live.put_right({"QQQ": 68, "TQQQ": 32}, "tested", True)


def test_silent_when_the_data_is_doubtful():
    d, c = closes()
    end = date.fromisoformat(d[-1])
    ok = {"mode": "on", "form": "no borrowing", "yes_date": d[-30]}
    assert "fault" not in live.report(d, c, end, ok, armed=never)
    assert "fewer than 201" in live.report(d[-150:], c[-150:], end, ok, armed=never)["text"]
    assert "not from" in live.report(d[:-1], c[:-1], end, ok, armed=never)["text"]
    assert "looks wrong" in live.report(d, c[:-1] + [c[-1] * 2], end, ok, armed=never)["text"]
    assert "missing" in live.report(d[:-20] + d[-10:], c[:-20] + c[-10:], end, ok, armed=never)["text"]


def test_the_stop():
    """A yes in March 2009 would have been stopped, one in January 2018 not (frozen QQQ of #162)."""
    d, c = closes()
    end = date.fromisoformat(d[-1])
    r = {y: live.report(d, c, end, {"mode": "on", "form": "tested", "yes_date": y, "tqqq_ok": True}, armed=never) for y in ("2009-03-09", "2018-01-02")}
    assert r["2009-03-09"]["stopped"] and "stopped" in r["2009-03-09"]["text"], r
    assert not r["2018-01-02"]["stopped"] and "Holds" in r["2018-01-02"]["text"], r


def test_the_sentence_today():
    """December 30, 2026: below the average, guard armed through January 4."""
    rows = [r for r in csv.DictReader(gzip.open(HERE.parent / "test-163" / "world.csv.gz", "rt")) if r["name"] == "QQQ"]
    d, c = [r["day"] for r in rows], [float(r["close"]) for r in rows]
    r = live.report(d, c, date(2026, 12, 30), preview=True)
    assert r["above"] is False and r["wants"] == {"QQQ": 50, "TQQQ": 0, "bills": 50} and r["buy_day"] == "2027-01-05" and r["on"] is False, r
    print(r["text"])


if __name__ == "__main__":
    for name, f in sorted(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok  ", name)
