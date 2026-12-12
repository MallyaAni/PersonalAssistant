#!/usr/bin/env python3
"""Test #78 — Intraday touch hold-through conditioned on VWAP.

Follow-up to #77 (registered 2026-11-15 in experiment-register.md BEFORE this
run; see the #78 entry for the fixed definitions and verdict bars — nothing
here may be tuned after seeing outcomes).

Events are #77 Q2's, byte-for-byte: first intraday reach of prior-day high
(from below), prior-day low (from above), or the fixed prior-day daily 21 EMA
(from either side); hold-through = session close beyond the level in the
touch direction. The one new variable: cumulative session VWAP (typical
price x volume over regular-session 15m bars UP TO AND INCLUDING the touch
bar — no look-ahead), and the level's position vs that VWAP at the touch.

Data: Yahoo Finance chart API (15m range=60d; 1d range=1y), same as #77.
Outputs (same directory):
  intraday-vwap-test-78-2026-11-15-events.csv    (one row per touch, VWAP fields)
  intraday-vwap-test-78-2026-11-15-sessions.csv  (one row per symbol-session)
  intraday-vwap-test-78-2026-11-15-results.json  (headline stats + verdict)
  intraday-vwap-test-78-2026-11-15-verify.txt    (bar + cumulative-VWAP dump)
Study only — reads nothing from, and writes nothing to, any live track.
"""
import csv
import json
import os
import time
import urllib.request
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
HERE = os.path.dirname(os.path.abspath(__file__))
TAG = "intraday-vwap-test-78-2026-11-15"
SYMBOLS = ["QQQ", "SPY", "IREN", "CRWV", "NBIS", "APLD",
           "CIFR", "WULF", "CORZ", "NVDA", "AMD", "MU"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
BASELINE_77 = 0.551  # #77 unconditional hold-through rate (512 touches)

SESSION_OPEN = dtime(9, 30)
SESSION_LAST_BAR = dtime(15, 45)
MIN_BARS_FULL_SESSION = 20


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
        except Exception as e:
            last_err = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"fetch failed for {symbol} {interval}/{rng}: {last_err}")


def build_sessions(bars15):
    """Group 15m bars into completed regular sessions (ET). Identical to #77."""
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
    """date -> (high, low, close); date -> EMA21 as of that close; date -> ATR14
    as of that close (14-session simple mean of true range, incl. that day)."""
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
    atr = {}
    trs = []
    for i, (d, h, l, c) in enumerate(rows):
        if i == 0:
            tr = h - l
        else:
            pc = rows[i - 1][3]
            tr = max(h - l, abs(h - pc), abs(l - pc))
        trs.append(tr)
        if len(trs) >= 14:
            atr[d] = sum(trs[-14:]) / 14.0
    return daily, ema, atr, [d for d, _, _, _ in rows]


def bucket_of(t):
    if t < dtime(11, 0):
        return "09:30-11:00"
    if t < dtime(13, 0):
        return "11:00-13:00"
    if t < dtime(15, 0):
        return "13:00-15:00"
    return "15:00-16:00"


def cum_vwap_series(bs):
    """Cumulative VWAP after each bar (typical price x volume). Bars with
    missing/zero volume contribute nothing; VWAP carries forward."""
    out = []
    pv = 0.0
    v = 0.0
    last = None
    for b in bs:
        vol = b["volume"]
        if vol:
            tp = (b["high"] + b["low"] + b["close"]) / 3.0
            pv += tp * vol
            v += vol
            last = pv / v
        out.append(last)
    return out


def rate(rows):
    return (sum(1 for r in rows if r["hold_through"]) / len(rows)) if rows else None


def split_stats(rows):
    return {"n": len(rows), "hold_rate": rate(rows)}


def main():
    session_rows = []
    event_rows = []
    coverage = {}
    verify_dump = []

    for sym in SYMBOLS:
        bars15 = fetch_chart(sym, "15m", "60d")
        bars1d = fetch_chart(sym, "1d", "1y")
        sessions, dropped = build_sessions(bars15)
        daily, ema_series, atr_series, daily_dates = daily_maps(bars1d)
        dates_sorted = sorted(sessions.keys())
        coverage[sym] = {
            "sessions": len(dates_sorted),
            "first": str(dates_sorted[0]) if dates_sorted else None,
            "last": str(dates_sorted[-1]) if dates_sorted else None,
            "dropped_sessions": dropped,
        }

        for d in dates_sorted:
            bs = sessions[d]
            prior = [x for x in daily_dates if x < d]
            if not prior:
                continue
            pd = prior[-1]
            pdh, pdl, _ = daily[pd]
            ema21 = ema_series.get(pd)
            atr14 = atr_series.get(pd)
            s_open = bs[0]["open"]
            s_close = bs[-1]["close"]
            vw = cum_vwap_series(bs)

            session_rows.append({
                "symbol": sym, "date": str(d), "n_bars": len(bs),
                "open": s_open, "close": s_close,
                "day_high": max(b["high"] for b in bs),
                "day_low": min(b["low"] for b in bs),
                "final_vwap": None if vw[-1] is None else round(vw[-1], 4),
            })

            def add_event(level_type, level_value, direction, idx, hold):
                v = vw[idx]
                if v is None:
                    side = "unknown"
                    dist_pct = None
                    dist_atr = None
                else:
                    diff = level_value - v
                    if abs(diff) < 1e-9:
                        side = "at"
                    elif diff > 0:
                        side = "above"
                    else:
                        side = "below"
                    dist_pct = round(diff / v * 100.0, 4)
                    dist_atr = (round(diff / atr14, 4)
                                if atr14 else None)
                event_rows.append({
                    "symbol": sym, "date": str(d), "level_type": level_type,
                    "level_value": round(level_value, 4), "direction": direction,
                    "touch_time_et": bs[idx]["dt"].strftime("%H:%M"),
                    "bucket": bucket_of(bs[idx]["dt"].time()),
                    "session_close": s_close, "hold_through": hold,
                    "vwap_at_touch": None if v is None else round(v, 4),
                    "touch_bar_close": bs[idx]["close"],
                    "vwap_side": side,
                    "dist_pct": dist_pct, "dist_atr": dist_atr,
                })

            # (i) prior-day high from below — identical to #77
            if s_open < pdh:
                for i, b in enumerate(bs):
                    if b["high"] >= pdh:
                        add_event("PDH", pdh, "up", i, s_close > pdh)
                        break
            # (ii) prior-day low from above — identical to #77
            if s_open > pdl:
                for i, b in enumerate(bs):
                    if b["low"] <= pdl:
                        add_event("PDL", pdl, "down", i, s_close < pdl)
                        break
            # (iii) daily 21 EMA (prior-close, fixed), either side — identical to #77
            if ema21 is not None:
                if s_open < ema21:
                    for i, b in enumerate(bs):
                        if b["high"] >= ema21:
                            add_event("EMA21", ema21, "up", i, s_close > ema21)
                            break
                elif s_open > ema21:
                    for i, b in enumerate(bs):
                        if b["low"] <= ema21:
                            add_event("EMA21", ema21, "down", i, s_close < ema21)
                            break

        # ---- verification dump: first session + first session with an event ----
        sym_dates = [str(x) for x in dates_sorted]
        picks = []
        if sym_dates:
            picks.append(sym_dates[0])
        ev_date = next((e["date"] for e in event_rows if e["symbol"] == sym), None)
        if ev_date and ev_date not in picks:
            picks.append(ev_date)
        for pdate in picks:
            d = datetime.strptime(pdate, "%Y-%m-%d").date()
            bs = sessions[d]
            vw = cum_vwap_series(bs)
            prior = [x for x in daily_dates if x < d]
            pd = prior[-1]
            pdh, pdl, _ = daily[pd]
            verify_dump.append(
                f"\n== {sym} {pdate} (prior session {pd}: PDH={pdh:.2f} PDL={pdl:.2f} "
                f"EMA21={ema_series.get(pd)} ATR14={atr_series.get(pd)})\n")
            for i, b in enumerate(bs):
                verify_dump.append(
                    f"  {b['dt'].strftime('%H:%M')} O={b['open']:.2f} H={b['high']:.2f} "
                    f"L={b['low']:.2f} C={b['close']:.2f} V={b['volume']} "
                    f"cumVWAP={None if vw[i] is None else round(vw[i], 4)}")
            evs = [e for e in event_rows if e["symbol"] == sym and e["date"] == pdate]
            for e in evs:
                verify_dump.append(f"  EVENT {e}")

    # ---------------- VWAP-conditioned stats ----------------
    above = [e for e in event_rows if e["vwap_side"] == "above"]
    below = [e for e in event_rows if e["vwap_side"] == "below"]
    at = [e for e in event_rows if e["vwap_side"] == "at"]
    unknown = [e for e in event_rows if e["vwap_side"] == "unknown"]
    pooled_gap = (rate(above) - rate(below)) if above and below else None

    def subset(direction):
        a = [e for e in event_rows
             if e["direction"] == direction and e["vwap_side"] == "above"]
        b = [e for e in event_rows
             if e["direction"] == direction and e["vwap_side"] == "below"]
        gap = (rate(a) - rate(b)) if a and b else None
        return {"above": split_stats(a), "below": split_stats(b), "gap_pp":
                None if gap is None else round(gap * 100, 2)}

    up_sub = subset("up")
    down_sub = subset("down")
    cells = {}
    for direction in ("up", "down"):
        for side in ("above", "below"):
            rows = [e for e in event_rows
                    if e["direction"] == direction and e["vwap_side"] == side]
            cells[f"{direction}_{side}"] = split_stats(rows)

    # ---------------- verdict (registered bars) ----------------
    if len(above) < 100 or len(below) < 100:
        verdict = "INCONCLUSIVE"
        verdict_reason = (f"pooled split underpowered: above n={len(above)}, "
                          f"below n={len(below)} (floor 100 each)")
    elif pooled_gap is None or abs(pooled_gap) < 0.10:
        verdict = "NOT SUPPORTED"
        verdict_reason = (f"pooled gap {None if pooled_gap is None else round(pooled_gap*100,2)}pp "
                          f"< 10pp bar")
    else:
        consistent = False
        for sub in (up_sub, down_sub):
            g = sub["gap_pp"]
            if g is not None and (g > 0) == (pooled_gap > 0) and abs(g) >= 10.0:
                consistent = True
        if consistent:
            verdict = "SUPPORTED"
            verdict_reason = ("pooled gap >= 10pp and at least one direction "
                              "subset agrees in sign at >= 10pp")
        else:
            verdict = "NOT SUPPORTED"
            verdict_reason = ("pooled gap >= 10pp but no direction subset "
                              "agrees in sign at >= 10pp")

    results = {
        "test": 78,
        "run_date": "2026-11-15",
        "follows": 77,
        "baseline_77_unconditional_hold_rate": BASELINE_77,
        "coverage": coverage,
        "total_touches": len(event_rows),
        "overall_hold_rate": rate(event_rows),
        "pooled": {
            "above": split_stats(above),
            "below": split_stats(below),
            "at_n": len(at),
            "unknown_n": len(unknown),
            "gap_pp": None if pooled_gap is None else round(pooled_gap * 100, 2),
        },
        "by_direction": {"up": up_sub, "down": down_sub},
        "cells": cells,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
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
