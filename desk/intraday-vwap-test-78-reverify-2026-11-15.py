#!/usr/bin/env python3
"""Clean-room re-verification of test #78 (written 2026-11-15, from scratch).

Ani challenged #78's correctness; her standard is 100% certainty before a
verdict is relied on. This script is an INDEPENDENT implementation: it does not
import, read, or reuse #78's (or #77's) code. It re-derives everything from
fresh Yahoo Finance chart-API data using only the registered definitions:

  - Universe: QQQ SPY IREN CRWV NBIS APLD CIFR WULF CORZ NVDA AMD MU.
  - Window: the 60 completed regular sessions 2026-08-21 .. 2026-11-13
    (a session is complete iff it has >= 20 regular-session 15m bars and its
    last bar starts at 15:45 ET).
  - Levels per session, from daily bars: prior trading day's high (PDH),
    prior trading day's low (PDL), and the daily 21 EMA as of the prior
    session's close (SMA-21 seed, k = 2/22), held fixed intraday.
  - Touch = first 15m bar reaching the level from the open's side:
      PDH: open < PDH and bar high >= PDH            (direction up)
      PDL: open > PDL and bar low  <= PDL            (direction down)
      EMA: open < EMA and bar high >= EMA (up), or
           open > EMA and bar low  <= EMA (down)
    One event per symbol-session per level type. A gap through the level at
    the open is not a touch.
  - Hold-through: session close strictly beyond the level in the touch
    direction.
  - VWAP at the touch: cumulative sum of (typical price * volume) / cumulative
    volume over the session's bars up to AND INCLUDING the touch bar, where
    typical price = (high + low + close) / 3. Bars after the touch bar never
    enter. Classification compares the LEVEL price to that VWAP:
    above / below / at.

It then compares the rebuilt events, one by one, against #78's saved events
CSV (identity = symbol + date + level type; fields compared = touch time,
VWAP side, hold flag; level value and VWAP value compared numerically), and
recomputes the pooled headline rates.

Outputs: intraday-vwap-test-78-reverify-2026-11-15-results.json (alongside),
plus a printed summary. Study only; touches no live track.
"""

import csv
import json
import os
import sys
import time
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
BASE = os.path.dirname(os.path.abspath(__file__))
REF78 = os.path.join(BASE, "intraday-vwap-test-78-2026-11-15-events.csv")
OUTJSON = os.path.join(BASE, "intraday-vwap-test-78-reverify-2026-11-15-results.json")

NAMES = ["QQQ", "SPY", "IREN", "CRWV", "NBIS", "APLD",
         "CIFR", "WULF", "CORZ", "NVDA", "AMD", "MU"]
FIRST_SESSION = "2026-08-21"
LAST_SESSION = "2026-11-13"
N_SESSIONS = 60

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                         "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                         "Version/17.4 Safari/605.1.15"}


def get_chart(ticker, interval, span):
    """Return list of (epoch, o, h, l, c, v) tuples with complete OHLC."""
    url = ("https://query2.finance.yahoo.com/v8/finance/chart/"
           f"{ticker}?interval={interval}&range={span}&includePrePost=false")
    err = None
    for pause in (0, 3, 6):
        if pause:
            time.sleep(pause)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS),
                                        timeout=40) as r:
                doc = json.loads(r.read())
            res = doc["chart"]["result"][0]
            quote = res["indicators"]["quote"][0]
            out = []
            for i, t in enumerate(res["timestamp"]):
                o, h, l, c = (quote["open"][i], quote["high"][i],
                              quote["low"][i], quote["close"][i])
                if o is None or h is None or l is None or c is None:
                    continue
                v = quote["volume"][i] if quote.get("volume") else None
                out.append((t, o, h, l, c, v))
            return out
        except Exception as exc:  # noqa: BLE001 - retry then surface
            err = exc
    raise SystemExit(f"chart fetch failed for {ticker}: {err}")


def regular_sessions(bars15):
    """Map ISO date -> list of bar dicts for completed regular sessions."""
    grouped = {}
    for t, o, h, l, c, v in bars15:
        dt = datetime.fromtimestamp(t, NY)
        hhmm = dt.hour * 60 + dt.minute
        if 9 * 60 + 30 <= hhmm < 16 * 60:
            grouped.setdefault(dt.date().isoformat(), []).append(
                {"start": dt.strftime("%H:%M"), "o": o, "h": h, "l": l,
                 "c": c, "v": v if v is not None else 0})
    done = {}
    for day, rows in grouped.items():
        rows.sort(key=lambda r: r["start"])
        if len(rows) >= 20 and rows[-1]["start"] == "15:45":
            done[day] = rows
    return done


def daily_levels(bars1d):
    """Return (sorted_dates, {date: (hi, lo)}, {date: ema21_at_close})."""
    per_day = {}
    for t, o, h, l, c, v in bars1d:
        day = datetime.fromtimestamp(t, NY).date().isoformat()
        per_day[day] = (h, l, c)
    dates = sorted(per_day)
    ema_at = {}
    if len(dates) >= 21:
        val = sum(per_day[d][2] for d in dates[:21]) / 21.0
        ema_at[dates[20]] = val
        alpha = 2.0 / 22.0
        for d in dates[21:]:
            val = per_day[d][2] * alpha + val * (1.0 - alpha)
            ema_at[d] = val
    return dates, per_day, ema_at


def prefix_vwap(rows):
    """Cumulative VWAP after each bar (prefix sums; independent path)."""
    num, den, series = 0.0, 0.0, []
    for r in rows:
        typical = (r["h"] + r["l"] + r["c"]) / 3.0
        num += typical * r["v"]
        den += r["v"]
        series.append(num / den if den > 0 else None)
    return series


def rebuild_events(ticker):
    bars15 = get_chart(ticker, "15m", "60d")
    bars1d = get_chart(ticker, "1d", "1y")
    sessions = regular_sessions(bars15)
    window = [d for d in sorted(sessions) if d <= LAST_SESSION][-N_SESSIONS:]
    dates, per_day, ema_at = daily_levels(bars1d)
    events = []
    for day in window:
        rows = sessions[day]
        prior_days = [d for d in dates if d < day]
        if not prior_days:
            continue
        prev = prior_days[-1]
        pdh, pdl = per_day[prev][0], per_day[prev][1]
        ema = ema_at.get(prev)
        open0 = rows[0]["o"]
        close_last = rows[-1]["c"]
        vwap_series = prefix_vwap(rows)

        def record(level_name, level, direction, idx):
            w = vwap_series[idx]
            if w is None:
                side = "unknown"
            elif level > w:
                side = "above"
            elif level < w:
                side = "below"
            else:
                side = "at"
            held = close_last > level if direction == "up" else close_last < level
            events.append({
                "symbol": ticker, "date": day, "level_type": level_name,
                "level_value": level, "direction": direction,
                "touch_time_et": rows[idx]["start"],
                "session_close": close_last, "hold_through": held,
                "vwap_at_touch": w, "vwap_side": side,
            })

        if open0 < pdh:
            for i, r in enumerate(rows):
                if r["h"] >= pdh:
                    record("PDH", pdh, "up", i)
                    break
        if open0 > pdl:
            for i, r in enumerate(rows):
                if r["l"] <= pdl:
                    record("PDL", pdl, "down", i)
                    break
        if ema is not None and open0 < ema:
            for i, r in enumerate(rows):
                if r["h"] >= ema:
                    record("EMA21", ema, "up", i)
                    break
        elif ema is not None and open0 > ema:
            for i, r in enumerate(rows):
                if r["l"] <= ema:
                    record("EMA21", ema, "down", i)
                    break
    return window, events


def as_bool(x):
    return str(x).strip().lower() == "true"


def main():
    mine = []
    coverage = {}
    for ticker in NAMES:
        window, evs = rebuild_events(ticker)
        coverage[ticker] = {"sessions": len(window),
                            "first": window[0] if window else None,
                            "last": window[-1] if window else None}
        mine.extend(evs)
        print(f"{ticker}: {len(window)} sessions, {len(evs)} events",
              file=sys.stderr)

    with open(REF78, newline="") as f:
        ref = list(csv.DictReader(f))

    def key(e):
        return (e["symbol"], e["date"], e["level_type"])

    mine_by_key = {key(e): e for e in mine}
    ref_by_key = {key(e): e for e in ref}

    mismatches = []
    exact = 0
    max_vwap_rel = 0.0
    max_level_abs = 0.0
    for k in sorted(set(mine_by_key) | set(ref_by_key)):
        if k not in mine_by_key:
            mismatches.append({"key": k, "kind": "only_in_78"})
            continue
        if k not in ref_by_key:
            mismatches.append({"key": k, "kind": "only_in_reverify"})
            continue
        m, r = mine_by_key[k], ref_by_key[k]
        problems = []
        if m["touch_time_et"] != r["touch_time_et"]:
            problems.append(f"touch_time mine={m['touch_time_et']} ref78={r['touch_time_et']}")
        if m["vwap_side"] != r["vwap_side"]:
            problems.append(f"side mine={m['vwap_side']} ref78={r['vwap_side']}")
        if m["hold_through"] != as_bool(r["hold_through"]):
            problems.append(f"hold mine={m['hold_through']} ref78={r['hold_through']}")
        if m["direction"] != r["direction"]:
            problems.append(f"direction mine={m['direction']} ref78={r['direction']}")
        lvl_diff = abs(m["level_value"] - float(r["level_value"]))
        max_level_abs = max(max_level_abs, lvl_diff)
        if lvl_diff > 0.011:
            problems.append(f"level mine={m['level_value']:.4f} ref78={r['level_value']}")
        ref_vwap = float(r["vwap_at_touch"])
        if m["vwap_at_touch"] is None:
            problems.append("vwap mine=None")
        else:
            rel = abs(m["vwap_at_touch"] - ref_vwap) / ref_vwap if ref_vwap else 0.0
            max_vwap_rel = max(max_vwap_rel, rel)
            if rel > 0.001:
                problems.append(f"vwap mine={m['vwap_at_touch']:.4f} ref78={ref_vwap} rel={rel:.5f}")
        if problems:
            mismatches.append({"key": k, "kind": "field_mismatch",
                               "problems": problems})
        else:
            exact += 1

    def rate(evs):
        return (sum(1 for e in evs if e["hold_through"]) / len(evs)) if evs else None

    above = [e for e in mine if e["vwap_side"] == "above"]
    below = [e for e in mine if e["vwap_side"] == "below"]
    at = [e for e in mine if e["vwap_side"] == "at"]
    unknown = [e for e in mine if e["vwap_side"] == "unknown"]
    summary = {
        "reverify_of": 78,
        "run_date": "2026-11-15",
        "coverage": coverage,
        "events_mine": len(mine),
        "events_ref78": len(ref),
        "events_compared": len(set(mine_by_key) & set(ref_by_key)),
        "exact_matches": exact,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "max_level_abs_diff": max_level_abs,
        "max_vwap_rel_diff": max_vwap_rel,
        "headline_mine": {
            "unconditional_hold_rate": rate(mine),
            "above": {"n": len(above), "hold_rate": rate(above)},
            "below": {"n": len(below), "hold_rate": rate(below)},
            "at_n": len(at), "unknown_n": len(unknown),
        },
        "headline_ref78": {"unconditional": 0.5508, "above": 0.5370, "below": 0.5661},
    }
    with open(OUTJSON, "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
