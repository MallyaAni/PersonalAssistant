#!/usr/bin/env python3
"""Test #78 — INDEPENDENT verification (Ani's 2026-11-11 protocol).

Written as a separate code path from intraday-vwap-test-78-2026-11-15.py:
fresh Yahoo fetch, its own session builder, its own EMA21, and VWAP at the
touch bar computed by direct slice sums (not the main script's incremental
carry). Checks:
  A. Five touch events from the #78 events CSV (first event in each of the
     four direction x VWAP-side cells, plus the first EMA21 event not
     already picked) recomputed end-to-end: level, touch bar, cumulative
     VWAP at the touch bar, above/below classification, hold flag.
  B. Known-signal sanity over ALL sessions of all 12 names: the final-bar
     cumulative VWAP must lie inside the session's [low, high].
  C. Known-signal: any #78 event whose level equals its session's high must
     classify above (or at) VWAP — VWAP cannot exceed the session's maximum
     typical price. (Mirror check for session low run alongside, extra.)
Prints PASS/FAIL lines; exits nonzero on any failure.
"""
import csv
import json
import os
import sys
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
failures = []


def note(ok, msg):
    print(("PASS  " if ok else "FAIL  ") + msg)
    if not ok:
        failures.append(msg)


def fetch(symbol, interval, rng):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
           f"?interval={interval}&range={rng}")
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            r = payload["chart"]["result"][0]
            q = r["indicators"]["quote"][0]
            out = []
            for i, t in enumerate(r["timestamp"]):
                o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
                if None in (o, h, l, c):
                    continue
                out.append((t, o, h, l, c, q["volume"][i]))
            return out
        except Exception:
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"fetch failed {symbol}")


def sessions_of(bars15):
    by = {}
    for t, o, h, l, c, v in bars15:
        dt = datetime.fromtimestamp(t, ET)
        if dtime(9, 30) <= dt.time() < dtime(16, 0):
            by.setdefault(dt.date(), []).append(
                {"dt": dt, "open": o, "high": h, "low": l, "close": c, "volume": v})
    ok = {}
    for d, bs in by.items():
        bs.sort(key=lambda b: b["dt"])
        if len(bs) >= 20 and bs[-1]["dt"].time() == dtime(15, 45):
            ok[d] = bs
    return ok


def daily_series(bars1d):
    rows = []
    for t, o, h, l, c, v in bars1d:
        rows.append((datetime.fromtimestamp(t, ET).date(), h, l, c))
    rows.sort()
    return rows


def ema21_asof(rows, upto_date):
    closes = [c for d, h, l, c in rows if d <= upto_date]
    if len(closes) < 21:
        return None
    e = sum(closes[:21]) / 21.0
    k = 2.0 / 22.0
    for c in closes[21:]:
        e = c * k + e * (1 - k)
    return e


def vwap_through(bs, idx):
    """Direct slice-sum VWAP over bars[0..idx] — independent of main script."""
    num = sum(((b["high"] + b["low"] + b["close"]) / 3.0) * b["volume"]
              for b in bs[: idx + 1] if b["volume"])
    den = sum(b["volume"] for b in bs[: idx + 1] if b["volume"])
    return num / den if den else None


def main():
    with open(os.path.join(HERE, TAG + "-events.csv")) as f:
        events = list(csv.DictReader(f))
    with open(os.path.join(HERE, TAG + "-sessions.csv")) as f:
        sess_rows = {(r["symbol"], r["date"]): r for r in csv.DictReader(f)}

    # ---- pick the 5 hand-check events deterministically ----
    picks = []
    for cell in (("up", "above"), ("up", "below"), ("down", "above"), ("down", "below")):
        e = next((x for x in events
                  if x["direction"] == cell[0] and x["vwap_side"] == cell[1]), None)
        if e:
            picks.append(e)
    picked_keys = {(p["symbol"], p["date"], p["level_type"]) for p in picks}
    extra = next((x for x in events if x["level_type"] == "EMA21"
                  and (x["symbol"], x["date"], x["level_type"]) not in picked_keys), None)
    if extra:
        picks.append(extra)
        picked_keys.add((extra["symbol"], extra["date"], extra["level_type"]))
    # widen beyond the first symbol in CSV order: first event for IREN/MU/NVDA
    for sym in ("IREN", "MU", "NVDA"):
        e = next((x for x in events if x["symbol"] == sym
                  and (x["symbol"], x["date"], x["level_type"]) not in picked_keys), None)
        if e:
            picks.append(e)
            picked_keys.add((e["symbol"], e["date"], e["level_type"]))
    note(len(picks) >= 5, f"hand-check picks: {len(picks)} events selected")

    # ---- fresh data for every symbol (checks B and C need all) ----
    data = {}
    for sym in SYMBOLS:
        b15 = fetch(sym, "15m", "60d")
        b1d = fetch(sym, "1d", "1y")
        data[sym] = (sessions_of(b15), daily_series(b1d))

    # ---- Check A: recompute the 5 events end-to-end ----
    for p in picks:
        sym, datestr, lt = p["symbol"], p["date"], p["level_type"]
        d = datetime.strptime(datestr, "%Y-%m-%d").date()
        sessions, rows = data[sym]
        bs = sessions[d]
        prior_dates = [x[0] for x in rows if x[0] < d]
        pd = prior_dates[-1]
        pdh = next(h for dd, h, l, c in rows if dd == pd)
        pdl = next(l for dd, h, l, c in rows if dd == pd)
        ema = ema21_asof(rows, pd)
        level = {"PDH": pdh, "PDL": pdl, "EMA21": ema}[lt]
        s_open, s_close = bs[0]["open"], bs[-1]["close"]
        idx = None
        if lt == "PDH" and s_open < pdh:
            idx = next((i for i, b in enumerate(bs) if b["high"] >= pdh), None)
            hold = s_close > pdh
        elif lt == "PDL" and s_open > pdl:
            idx = next((i for i, b in enumerate(bs) if b["low"] <= pdl), None)
            hold = s_close < pdl
        elif lt == "EMA21" and ema is not None and s_open < ema:
            idx = next((i for i, b in enumerate(bs) if b["high"] >= ema), None)
            hold = s_close > ema
        elif lt == "EMA21" and ema is not None and s_open > ema:
            idx = next((i for i, b in enumerate(bs) if b["low"] <= ema), None)
            hold = s_close < ema
        tag = f"{sym} {datestr} {lt}"
        note(idx is not None, f"{tag}: touch bar found independently")
        if idx is None:
            continue
        v = vwap_through(bs, idx)
        side = "at" if abs(level - v) < 1e-9 else ("above" if level > v else "below")
        note(abs(level - float(p["level_value"])) < 0.01,
             f"{tag}: level {level:.4f} vs csv {p['level_value']}")
        note(bs[idx]["dt"].strftime("%H:%M") == p["touch_time_et"],
             f"{tag}: touch time {bs[idx]['dt'].strftime('%H:%M')} vs csv {p['touch_time_et']}")
        note(abs(v - float(p["vwap_at_touch"])) < 0.01,
             f"{tag}: VWAP@touch {v:.4f} vs csv {p['vwap_at_touch']}")
        note(side == p["vwap_side"],
             f"{tag}: side {side} vs csv {p['vwap_side']}")
        note(hold == (p["hold_through"] == "True"),
             f"{tag}: hold {hold} vs csv {p['hold_through']}")

    # ---- Check B: final VWAP inside [low, high] for every session ----
    total = 0
    bad = 0
    for sym in SYMBOLS:
        sessions, _ = data[sym]
        for d, bs in sessions.items():
            v = vwap_through(bs, len(bs) - 1)
            lo = min(b["low"] for b in bs)
            hi = max(b["high"] for b in bs)
            total += 1
            if v is None or not (lo - 1e-9 <= v <= hi + 1e-9):
                bad += 1
                print(f"  violation: {sym} {d} final VWAP {v} outside [{lo}, {hi}]")
    note(bad == 0, f"final VWAP within [low, high] in {total - bad}/{total} sessions")

    # ---- Check C: level == session high must classify above/at ----
    n_hi = 0
    bad_hi = 0
    n_lo = 0
    bad_lo = 0
    for e in events:
        sr = sess_rows[(e["symbol"], e["date"])]
        lvl = float(e["level_value"])
        if abs(lvl - float(sr["day_high"])) < 1e-6:
            n_hi += 1
            if e["vwap_side"] not in ("above", "at"):
                bad_hi += 1
        if abs(lvl - float(sr["day_low"])) < 1e-6:
            n_lo += 1
            if e["vwap_side"] not in ("below", "at"):
                bad_lo += 1
    note(bad_hi == 0, f"level == session high: {n_hi} events, {bad_hi} misclassified")
    note(bad_lo == 0, f"level == session low (mirror, extra): {n_lo} events, {bad_lo} misclassified")

    print("\nVERIFY RESULT:", "ALL PASS" if not failures else f"{len(failures)} FAILURE(S)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
