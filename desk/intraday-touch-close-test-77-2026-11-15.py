#!/usr/bin/env python3
"""Test #77 — Intraday touch vs close-through, and morning/afternoon direction flips.

Registered 2026-11-15 in experiment-register.md BEFORE this run (see the #77 entry
for the fixed definitions and verdict bars; nothing here may be tuned after seeing
outcomes).

Data: Yahoo Finance chart API.
  - 15-minute bars, range=60d  -> sessions, morning/afternoon returns, touches.
  - Daily bars,    range=1y    -> prior-day high/low, daily 21 EMA (closes up to
                                  the prior session, held fixed intraday).
Outputs (same directory):
  intraday-touch-close-test-77-2026-11-15-sessions.csv  (one row per symbol-session, Q1)
  intraday-touch-close-test-77-2026-11-15-events.csv    (one row per touch event, Q2)
  intraday-touch-close-test-77-2026-11-15-results.json  (headline stats)
  intraday-touch-close-test-77-2026-11-15-verify.txt    (hand-check dump)
Study only — reads nothing from, and writes nothing to, any live track.
"""
import csv
import json
import math
import os
import time
import urllib.request
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
HERE = os.path.dirname(os.path.abspath(__file__))
TAG = "intraday-touch-close-test-77-2026-11-15"
SYMBOLS = ["QQQ", "SPY", "IREN", "CRWV", "NBIS", "APLD",
           "CIFR", "WULF", "CORZ", "NVDA", "AMD", "MU"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}

SESSION_OPEN = dtime(9, 30)
SESSION_LAST_BAR = dtime(15, 45)
NOON_BAR = dtime(11, 45)          # its close is the 12:00 price
MIN_BARS_FULL_SESSION = 20        # full session = 26 bars; half-day = 14


def fetch_chart(symbol, interval, rng):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
           f"?interval={interval}&range={rng}")
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            result = payload["chart"]["result"][0]
            ts = result["timestamp"]
            q = result["indicators"]["quote"][0]
            bars = []
            for i, t in enumerate(ts):
                o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
                if None in (o, h, l, c):
                    continue
                bars.append({"ts": t, "open": o, "high": h, "low": l, "close": c,
                             "volume": q["volume"][i] if q.get("volume") else None})
            return bars
        except Exception as e:  # retry transient failures
            last_err = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"fetch failed for {symbol} {interval}/{rng}: {last_err}")


def build_sessions(bars15):
    """Group 15m bars into completed regular sessions (ET)."""
    by_date = {}
    for b in bars15:
        dt = datetime.fromtimestamp(b["ts"], ET)
        if not (SESSION_OPEN <= dt.time() < dtime(16, 0)):
            continue
        b = dict(b, dt=dt)
        by_date.setdefault(dt.date(), []).append(b)
    sessions = {}
    dropped = []
    for d, bs in sorted(by_date.items()):
        bs.sort(key=lambda x: x["ts"])
        complete = len(bs) >= MIN_BARS_FULL_SESSION and bs[-1]["dt"].time() == SESSION_LAST_BAR
        if complete:
            sessions[d] = bs
        else:
            dropped.append((str(d), len(bs)))
    return sessions, dropped


def daily_maps(bars1d):
    """date -> (high, low, close) and date -> EMA21 as of that date's close."""
    rows = []
    for b in bars1d:
        d = datetime.fromtimestamp(b["ts"], ET).date()
        rows.append((d, b["high"], b["low"], b["close"]))
    rows.sort()
    daily = {d: (h, l, c) for d, h, l, c in rows}
    closes = [c for _, _, _, c in rows]
    ema = {}
    k = 2.0 / 22.0
    if len(closes) >= 21:
        e = sum(closes[:21]) / 21.0
        ema[rows[20][0]] = e
        for i in range(21, len(closes)):
            e = closes[i] * k + e * (1 - k)
            ema[rows[i][0]] = e
    return daily, ema, [d for d, _, _, _ in rows]


def bucket_of(t):
    if t < dtime(11, 0):
        return "09:30-11:00"
    if t < dtime(13, 0):
        return "11:00-13:00"
    if t < dtime(15, 0):
        return "13:00-15:00"
    return "15:00-16:00"


def sign(x):
    return 1 if x > 0 else (-1 if x < 0 else 0)


def main():
    session_rows = []
    event_rows = []
    coverage = {}
    verify_dump = []

    for sym in SYMBOLS:
        bars15 = fetch_chart(sym, "15m", "60d")
        bars1d = fetch_chart(sym, "1d", "1y")
        sessions, dropped = build_sessions(bars15)
        daily, ema_series, daily_dates = daily_maps(bars1d)
        dates_sorted = sorted(sessions.keys())
        coverage[sym] = {
            "sessions": len(dates_sorted),
            "first": str(dates_sorted[0]) if dates_sorted else None,
            "last": str(dates_sorted[-1]) if dates_sorted else None,
            "dropped_sessions": dropped,
        }

        for d in dates_sorted:
            bs = sessions[d]
            # prior daily session (strictly before d) for PDH/PDL and EMA21
            prior = [x for x in daily_dates if x < d]
            if not prior:
                continue
            pd = prior[-1]
            pdh, pdl, _ = daily[pd]
            ema21 = ema_series.get(pd)
            s_open = bs[0]["open"]
            s_close = bs[-1]["close"]

            # ---- Q1: morning / afternoon ----
            noon = next((b for b in bs if b["dt"].time() == NOON_BAR), None)
            if noon is not None:
                m_ret = noon["close"] / s_open - 1.0
                a_ret = s_close / noon["close"] - 1.0
                ms, asg = sign(m_ret), sign(a_ret)
                flip = (ms != 0 and asg != 0 and ms != asg)
                usable = (ms != 0 and asg != 0)
            else:
                m_ret = a_ret = None
                flip = None
                usable = False
            session_rows.append({
                "symbol": sym, "date": str(d), "n_bars": len(bs),
                "open": s_open, "close": s_close,
                "morning_ret": None if m_ret is None else round(m_ret, 6),
                "afternoon_ret": None if a_ret is None else round(a_ret, 6),
                "flip_usable": usable, "flip": flip,
            })

            # ---- Q2: touches ----
            def add_event(level_type, level_value, direction, touch_bar, hold):
                event_rows.append({
                    "symbol": sym, "date": str(d), "level_type": level_type,
                    "level_value": round(level_value, 4), "direction": direction,
                    "touch_time_et": touch_bar["dt"].strftime("%H:%M"),
                    "bucket": bucket_of(touch_bar["dt"].time()),
                    "session_close": s_close, "hold_through": hold,
                })

            # (i) prior-day high from below
            if s_open < pdh:
                for b in bs:
                    if b["high"] >= pdh:
                        add_event("PDH", pdh, "up", b, s_close > pdh)
                        break
            # (ii) prior-day low from above
            if s_open > pdl:
                for b in bs:
                    if b["low"] <= pdl:
                        add_event("PDL", pdl, "down", b, s_close < pdl)
                        break
            # (iii) daily 21 EMA (prior-close value, fixed intraday), either side
            if ema21 is not None:
                if s_open < ema21:
                    for b in bs:
                        if b["high"] >= ema21:
                            add_event("EMA21", ema21, "up", b, s_close > ema21)
                            break
                elif s_open > ema21:
                    for b in bs:
                        if b["low"] <= ema21:
                            add_event("EMA21", ema21, "down", b, s_close < ema21)
                            break

        # ---- verification dump for this symbol (first + a flip session) ----
        sym_sessions = [r for r in session_rows if r["symbol"] == sym]
        picks = []
        if sym_sessions:
            picks.append(sym_sessions[0]["date"])
        flip_row = next((r for r in sym_sessions if r["flip"]), None)
        if flip_row and flip_row["date"] not in picks:
            picks.append(flip_row["date"])
        for pdate in picks:
            d = datetime.strptime(pdate, "%Y-%m-%d").date()
            bs = sessions[d]
            prior = [x for x in daily_dates if x < d]
            pd = prior[-1]
            pdh, pdl, _ = daily[pd]
            verify_dump.append(
                f"\n== {sym} {pdate} (prior session {pd}: PDH={pdh:.2f} PDL={pdl:.2f} "
                f"EMA21={ema_series.get(pd)})\n")
            for b in bs:
                verify_dump.append(
                    f"  {b['dt'].strftime('%H:%M')} O={b['open']:.2f} H={b['high']:.2f} "
                    f"L={b['low']:.2f} C={b['close']:.2f}")
            evs = [e for e in event_rows if e["symbol"] == sym and e["date"] == pdate]
            for e in evs:
                verify_dump.append(f"  EVENT {e}")

    # ---------------- Q1 stats ----------------
    usable = [r for r in session_rows if r["flip_usable"]]
    n = len(usable)
    flips = sum(1 for r in usable if r["flip"])
    flip_rate = flips / n if n else float("nan")
    m_up = sum(1 for r in usable if r["morning_ret"] > 0) / n if n else float("nan")
    a_up = sum(1 for r in usable if r["afternoon_ret"] > 0) / n if n else float("nan")
    indep = m_up * (1 - a_up) + (1 - m_up) * a_up
    q1_supported = (n >= 300 and (flip_rate - indep) >= 0.05 and (flip_rate - 0.50) >= 0.05)
    q1_verdict = ("SUPPORTED" if q1_supported else
                  ("INCONCLUSIVE" if n < 300 else "NOT SUPPORTED"))

    # ---------------- Q2 stats ----------------
    def rate(rows):
        return (sum(1 for r in rows if r["hold_through"]) / len(rows)) if rows else None

    buckets = ["09:30-11:00", "11:00-13:00", "13:00-15:00", "15:00-16:00"]
    by_bucket = {b: [e for e in event_rows if e["bucket"] == b] for b in buckets}
    by_type = {}
    for lt in ("PDH", "PDL", "EMA21"):
        rows = [e for e in event_rows if e["level_type"] == lt]
        by_type[lt] = {"n": len(rows), "hold_rate": rate(rows)}
    overall_hold = rate(event_rows)
    early, late = by_bucket[buckets[0]], by_bucket[buckets[-1]]
    early_rate, late_rate = rate(early), rate(late)
    if len(early) < 40 or len(late) < 40:
        q2_verdict = "INCONCLUSIVE"
    elif early_rate is not None and late_rate is not None and (late_rate - early_rate) >= 0.10:
        q2_verdict = "SUPPORTED"
    else:
        q2_verdict = "NOT SUPPORTED"

    results = {
        "test": 77,
        "run_date": "2026-11-15",
        "coverage": coverage,
        "q1": {
            "symbol_sessions_total": len(session_rows),
            "usable_n": n,
            "excluded_zero_or_missing": len(session_rows) - n,
            "flips": flips,
            "flip_rate": flip_rate,
            "morning_up_rate": m_up,
            "afternoon_up_rate": a_up,
            "independence_baseline": indep,
            "gap_vs_independence_pp": None if math.isnan(flip_rate) else (flip_rate - indep) * 100,
            "gap_vs_50_pp": None if math.isnan(flip_rate) else (flip_rate - 0.50) * 100,
            "verdict": q1_verdict,
        },
        "q2": {
            "total_touches": len(event_rows),
            "overall_hold_rate": overall_hold,
            "by_bucket": {b: {"n": len(by_bucket[b]), "hold_rate": rate(by_bucket[b])}
                          for b in buckets},
            "by_level_type": by_type,
            "earliest_vs_latest_pp": (None if (early_rate is None or late_rate is None)
                                      else (late_rate - early_rate) * 100),
            "verdict": q2_verdict,
        },
    }

    with open(os.path.join(HERE, TAG + "-sessions.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(session_rows[0].keys()))
        w.writeheader()
        w.writerows(session_rows)
    with open(os.path.join(HERE, TAG + "-events.csv"), "w", newline="") as f:
        if event_rows:
            w = csv.DictWriter(f, fieldnames=list(event_rows[0].keys()))
            w.writeheader()
            w.writerows(event_rows)
    with open(os.path.join(HERE, TAG + "-results.json"), "w") as f:
        json.dump(results, f, indent=2, default=str)
    with open(os.path.join(HERE, TAG + "-verify.txt"), "w") as f:
        f.write("\n".join(verify_dump))

    print(json.dumps(results, indent=2, default=str))


if __name__ == "__main__":
    main()
