#!/usr/bin/env python3
"""Tests for share_basis.py (Claude spec 2.1, split-adjusted cap).

Fixtures only -- no network. Covers:
- split after basis multiplies the count (SNDK shape);
- cover-page count as of the split ex-date is NOT multiplied
  (already post-split; multiplying would double-count);
- weighted-average retroactive restatement does not double-count
  (NVDA shape: 2.494B filed pre-split and 24.94B filed post-split
  both adjust to 24.94B, never 249.4B);
- latest period wins within a filing, not max value (pts.sort bug);
- cascade chaining (dei cover beats a stale balance-sheet tag;
  a fresher weighted count beats a stale cover count);
- stop rule: remaining >=1.8x step => no data, scoped to window;
- validated step (IREN shape): latest count within 15% of Yahoo
  quoted cap clears no-data, Yahoo sharesOutstanding appended as
  current cover-equivalent; cap mismatch stays no-data; Yahoo
  shares that do not self-validate (CRWV shape) are not appended;
- Yahoo chart parsing: closes+splits from one response, ex-date in
  exchange-local time;
- cache: closes+splits cached together, stale cache on fetch failure.

Run: python3 share_basis_test.py
"""
import datetime
import json
import os
import sys
import tempfile

FILES = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, FILES)
import share_basis as sb  # noqa: E402

D = datetime.date
FORMS = {"10-K", "10-Q", "20-F", "6-K"}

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


def facts(tax, concept, entries):
    return {tax: {concept: {"units": {"shares": entries}}}}


def merge(*docs):
    out = {}
    for doc in docs:
        for tax, concepts in doc.items():
            out.setdefault(tax, {}).update(concepts)
    return out


def entry(filed, end, val, form="10-Q", start=None):
    e = {"filed": filed, "end": end, "val": val, "form": form}
    if start:
        e["start"] = start
    return e


SNDK_SPLIT = [sb.SplitEvent(D(2026, 11, 20), 8.0, 1.0)]
NVDA_SPLIT = [sb.SplitEvent(D(2024, 6, 10), 10.0, 1.0)]


def t_split_after_basis():
    # Cover count as of 2026-10-26, 8:1 ex-date 2026-11-20 after it.
    f = facts("dei", "EntityCommonStockSharesOutstanding",
              [entry("2026-10-30", "2026-10-26", 142_289_365)])
    s = sb.point_in_time_shares(f, SNDK_SPLIT, FORMS)
    assert len(s.points) == 1
    assert s.points[0].basis == D(2026, 10, 26), s.points[0]
    assert s.points[0].adjusted == 142_289_365 * 8, s.points[0]
    # Cap at the post-split close is the real ~$98.5B, not $12.3B.
    cap = s.points[0].adjusted * 86.52
    assert 98e9 < cap < 99e9, cap
    assert s.no_data_reason is None


def t_cover_on_split_day_no_double_count():
    # As-of date IS the ex-date: count already post-split.
    f = facts("dei", "EntityCommonStockSharesOutstanding",
              [entry("2026-11-25", "2026-11-20", 1_138_314_920)])
    s = sb.point_in_time_shares(f, SNDK_SPLIT, FORMS)
    assert s.points[0].factor == 1.0, s.points[0]
    assert s.points[0].adjusted == 1_138_314_920
    # Day before the ex-date still multiplies.
    f2 = facts("dei", "EntityCommonStockSharesOutstanding",
               [entry("2026-11-25", "2026-11-19", 142_289_365)])
    s2 = sb.point_in_time_shares(f2, SNDK_SPLIT, FORMS)
    assert s2.points[0].adjusted == 142_289_365 * 8


def t_weighted_retro_adjusted_no_double_count():
    # NVDA shape: pre-split filing 2.494B, post-split filing restates
    # the same era at 24.94B. Basis=filed, so only the first is
    # multiplied; both land at 24.94B and no step fires.
    f = facts("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic", [
        entry("2024-02-21", "2024-01-28", 2_494_000_000,
              form="10-K", start="2023-01-30"),
        entry("2025-02-26", "2025-01-26", 24_940_000_000,
              form="10-K", start="2024-01-29"),
    ])
    s = sb.point_in_time_shares(f, NVDA_SPLIT, FORMS)
    assert [p.adjusted for p in s.points] == [24_940_000_000] * 2, s.points
    assert s.no_data_reason is None, s.no_data_reason


def t_latest_period_not_max_value():
    # One filing, comparative (older, larger) + current period.
    f = facts("us-gaap", "CommonStockSharesOutstanding", [
        entry("2026-10-30", "2026-07-03", 146_000_000),
        entry("2026-10-30", "2026-10-02", 144_000_000),
    ])
    s = sb.point_in_time_shares(f, [], FORMS)
    assert len(s.points) == 1
    assert s.points[0].val == 144_000_000, s.points[0]
    assert s.points[0].end == D(2026, 10, 2)


def t_weighted_latest_end_shortest_duration():
    # Quarter and year-to-date at the same end: quarter wins.
    f = facts("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic", [
        entry("2026-08-13", "2026-06-30", 366_765_000,
              start="2026-01-01"),
        entry("2026-08-13", "2026-06-30", 486_591_000,
              start="2026-04-01"),
        entry("2026-08-13", "2025-06-30", 209_626_000,
              start="2025-04-01"),
    ])
    s = sb.point_in_time_shares(f, [], FORMS)
    assert len(s.points) == 1
    assert s.points[0].val == 486_591_000, s.points[0]


def t_cascade_chains_across_eras():
    # WMT shape: balance-sheet tag stops in 2012, cover is current.
    f = merge(
        facts("us-gaap", "CommonStockSharesOutstanding",
              [entry("2012-03-27", "2012-01-31", 3_418_000_000,
                     form="10-K")]),
        facts("dei", "EntityCommonStockSharesOutstanding",
              [entry("2026-11-30", "2026-11-25", 7_918_469_898)]),
    )
    s = sb.point_in_time_shares(f, [sb.SplitEvent(D(2024, 2, 26), 3, 1)],
                                FORMS, window_start=D(2022, 1, 3))
    assert s.points[-1].kind == "cover"
    assert s.points[-1].adjusted == 7_918_469_898
    # The 2012 count split-adjusts x3 to 10.254B, comparable to the
    # current cover count: no remaining step, no stop-rule firing.
    assert s.points[0].adjusted == 3_418_000_000 * 3
    assert s.no_data_reason is None, s.no_data_reason
    # IREN shape: stale cover, fresher weighted count wins by date.
    f2 = merge(
        facts("dei", "EntityCommonStockSharesOutstanding",
              [entry("2026-05-08", "2026-04-30", 357_000_000)]),
        facts("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic",
              [entry("2026-11-05", "2026-09-30", 398_600_000,
                     start="2026-07-01")]),
    )
    s2 = sb.point_in_time_shares(f2, [], FORMS)
    assert [p.kind for p in s2.points] == ["cover", "weighted"]
    assert s2.points[-1].adjusted == 398_600_000


def t_stop_rule_and_window():
    f = facts("dei", "EntityCommonStockSharesOutstanding", [
        entry("2021-11-15", "2021-11-10", 1_981_527),
        entry("2022-03-31", "2022-03-28", 100_700_099, form="10-K"),
        entry("2022-05-10", "2022-05-06", 101_000_000),
    ])
    s = sb.point_in_time_shares(f, [], FORMS, window_start=D(2022, 1, 3))
    assert s.no_data_reason is not None and "50.82x" in s.no_data_reason
    # Same step entirely before the window: panel never uses the
    # pre-step count, so no contamination.
    s2 = sb.point_in_time_shares(f, [], FORMS, window_start=D(2022, 6, 1))
    assert s2.no_data_reason is None, s2.no_data_reason
    # A split-explained step is not a remaining step.
    f3 = facts("dei", "EntityCommonStockSharesOutstanding", [
        entry("2026-10-30", "2026-10-26", 142_289_365),
        entry("2027-01-30", "2027-01-25", 1_140_000_000),
    ])
    s3 = sb.point_in_time_shares(f3, SNDK_SPLIT, FORMS,
                                 window_start=D(2022, 1, 3))
    assert s3.no_data_reason is None, s3.no_data_reason


def t_validated_step_iren():
    # IREN shape: 1.90x issuance step in window, latest EDGAR point
    # weighted 398.6M filed 2026-11-05; Yahoo quoted cap ~$5.99B,
    # sharesOutstanding 424.36M. Ani 2026-12-29: data exists.
    f = merge(
        facts("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic", [
            entry("2024-08-01", "2024-06-30", 140_000_000,
                  start="2024-04-01"),
            entry("2024-11-26", "2024-09-30", 266_000_000,
                  start="2024-07-01"),
            entry("2026-11-05", "2026-09-30", 398_557_846,
                  start="2026-07-01"),
        ]))
    s = sb.point_in_time_shares(f, [], FORMS, window_start=D(2022, 1, 3))
    assert s.no_data_reason is not None  # 1.90x step fires first
    ok = sb.validate_step_series(
        s, quoted_cap=5.99e9, latest_close=13.97,
        quoted_shares=424_357_381, quoted_price=14.12,
        as_of=D(2026, 12, 29))
    assert ok and s.no_data_reason is None, s.no_data_reason
    assert "validated as real issuance" in s.provenance
    # Yahoo count appended, effective fetch date, not backdated.
    assert s.points[-1].adjusted == 424_357_381
    assert s.points[-1].filed == D(2026, 12, 29)
    assert s.points[-1].concept == "YahooSharesOutstanding"
    cap = s.points[-1].adjusted * 13.97
    assert 5.8e9 < cap < 6.0e9, cap


def t_unvalidated_step_stays_no_data():
    f = facts("dei", "EntityCommonStockSharesOutstanding", [
        entry("2024-08-01", "2024-07-25", 100_000_000),
        entry("2024-11-26", "2024-11-20", 200_000_000),
    ])
    s = sb.point_in_time_shares(f, [], FORMS, window_start=D(2022, 1, 3))
    # Cap mismatch (200M x $10 = $2B vs $6B quoted): stays no-data.
    ok = sb.validate_step_series(s, quoted_cap=6.0e9, latest_close=10.0)
    assert not ok and s.no_data_reason is not None
    assert "outside 15%" in s.no_data_reason
    # No quote at all: fail closed.
    s2 = sb.point_in_time_shares(f, [], FORMS, window_start=D(2022, 1, 3))
    assert not sb.validate_step_series(s2, None, 10.0)
    assert s2.no_data_reason is not None


def t_yahoo_shares_not_self_validating_not_appended():
    # CRWV shape: EDGAR weighted 559M validates vs quoted cap, but
    # Yahoo sharesOutstanding 472.8M x price != quoted cap (class
    # mismatch) -- EDGAR point stands, nothing appended.
    f = facts("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic", [
        entry("2025-05-15", "2025-03-31", 245_600_000,
              start="2025-01-01"),
        entry("2025-08-13", "2025-06-30", 486_591_000,
              start="2025-04-01"),
        entry("2026-11-12", "2026-09-30", 559_000_000,
              start="2026-07-01"),
    ])
    s = sb.point_in_time_shares(f, [], FORMS, window_start=D(2022, 1, 3))
    ok = sb.validate_step_series(
        s, quoted_cap=31.79e9, latest_close=56.46,
        quoted_shares=472_847_732, quoted_price=56.46,
        as_of=D(2026, 12, 29))
    assert ok and s.no_data_reason is None
    assert s.points[-1].adjusted == 559_000_000, s.points[-1]


def t_reverse_split():
    splits = [sb.SplitEvent(D(2022, 4, 13), 1.0, 6.0)]
    adjusted, factor = sb.adjust_shares(600_000_000, D(2022, 2, 28),
                                        splits)
    assert factor == 1.0 / 6.0 and adjusted == 100_000_000


def t_parse_yahoo_chart():
    # 2026-11-20 09:30 EST = 14:30 UTC; gmtoffset keeps the local date.
    ts = int(datetime.datetime(2026, 11, 20, 14, 30,
                               tzinfo=datetime.timezone.utc).timestamp())
    body = {"chart": {"result": [{
        "meta": {"gmtoffset": -18000},
        "timestamp": [ts - 86400, ts],
        "indicators": {"quote": [{"close": [94.39, 79.24]}]},
        "events": {"splits": {str(ts): {
            "date": ts, "numerator": 8.0, "denominator": 1.0}}},
    }]}}
    closes, splits = sb.parse_yahoo_chart(body)
    assert closes == {D(2026, 11, 19): 94.39, D(2026, 11, 20): 79.24}
    assert splits == [sb.SplitEvent(D(2026, 11, 20), 8.0, 1.0)]


def t_cache_round_trip_and_stale():
    with tempfile.TemporaryDirectory() as tmp:
        calls = []

        def fetcher(ticker):
            calls.append(ticker)
            return sb.CapPrices(
                closes={D(2026, 12, 28): 87.70, D(2026, 12, 29): 86.52},
                splits=SNDK_SPLIT, fetched_at="2026-12-29T00:00:00+00:00")

        cp = sb.load_or_fetch_cap_prices("SNDK", tmp, upto=D(2026, 12, 29),
                                         fetcher=fetcher)
        assert cp.last_close_date == D(2026, 12, 29) and calls == ["SNDK"]
        # Cache reaches upto: no refetch.
        cp2 = sb.load_or_fetch_cap_prices("SNDK", tmp,
                                          upto=D(2026, 12, 29),
                                          fetcher=fetcher)
        assert calls == ["SNDK"] and cp2.splits == SNDK_SPLIT
        # Cache short of upto + fetch failure: stale cache, same scale.
        def boom(ticker):
            raise RuntimeError("network down")
        cp3 = sb.load_or_fetch_cap_prices("SNDK", tmp,
                                          upto=D(2026, 12, 30),
                                          fetcher=boom)
        assert cp3.stale and cp3.last_close_date == D(2026, 12, 29)
        # No cache + fetch failure: propagates (caller marks no-data).
        try:
            sb.load_or_fetch_cap_prices("NVDA", tmp, upto=D(2026, 12, 29),
                                        fetcher=boom)
            raise AssertionError("expected RuntimeError")
        except RuntimeError:
            pass
        doc = json.load(open(os.path.join(tmp, "SNDK.json")))
        assert doc["splits"][0]["ex_date"] == "2026-11-20"
        assert doc["closes"]["2026-12-29"] == 86.52


if __name__ == "__main__":
    for name, fn in sorted(list(globals().items())):
        if name.startswith("t_") and callable(fn):
            check(name, fn)
    print(f"share_basis: {passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
