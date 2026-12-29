#!/usr/bin/env python3
"""15-minute EMA 9/21 trend-change check (Ani, Dec 28, 2026).

Lesson: on Mon Dec 28, 2026 the IREN VWAP-extension trim alert fired
while the 15m 9 EMA was crossing above the 21 EMA and both were
curving up together — a potential trend change. Ani: "these are great
adding opportunities for trend change." A VWAP stretch into a fresh
9/21 up-cross is NOT a trim window; it is a hold/add-opportunity flag.

Definition (plain, no tuning): on 15m bars, EMA9 > EMA21, both EMAs
rising vs 2 bars ago, and EMA9 was at/below EMA21 within the last 8
bars (2 hours) — i.e. the cross is fresh and the pair is curving up
together. Returns dict or None. Pure function over closes for tests.
"""
import json, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")


def ema_series(closes, n):
    k = 2 / (n + 1)
    e = None
    out = []
    for c in closes:
        e = c if e is None else c * k + e * (1 - k)
        out.append(e)
    return out


def check_closes(closes):
    """closes: 15m closes oldest->newest. Returns dict if trend-change."""
    if len(closes) < 30:
        return None
    e9 = ema_series(closes, 9)
    e21 = ema_series(closes, 21)
    i = len(closes) - 1
    if not (e9[i] > e21[i]):
        return None
    if not (e9[i] > e9[i - 2] and e21[i] > e21[i - 2]):
        return None
    fresh = any(e9[j] <= e21[j] for j in range(max(0, i - 8), i))
    if not fresh:
        return None
    return {"ema9_15m": round(e9[i], 2), "ema21_15m": round(e21[i], 2),
            "spread_pct": round((e9[i] / e21[i] - 1) * 100, 2)}


BAR_SECS = 15 * 60


def completed_closes(timestamps, closes, ref):
    """Closes of 15m bars completed by ref (datetime; naive = ET).

    Yahoo timestamps are bar STARTS, so a bar counts only once
    start + 15m <= ref. The in-progress bar's close is a partial
    print that moves every poll (and, in replay, the bar's final
    close leaking in before it existed) — it must not feed the
    EMA cross until the bar completes."""
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=ET)
    ref_ts = ref.timestamp()
    return [float(c) for ts, c in zip(timestamps, closes)
            if c is not None and ts + BAR_SECS <= ref_ts]


def check(ticker, upto=None):
    """Live/replay check. upto: datetime ET — only 15m bars completed
    by it (live: completed by now ET)."""
    u = (f"https://query2.finance.yahoo.com/v8/finance/chart/{ticker}"
         f"?interval=15m&range=5d&includePrePost=true")
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    r = json.load(urllib.request.urlopen(req, timeout=20))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    ref = upto if upto is not None else datetime.now(ET)
    closes = completed_closes(r["timestamp"], q["close"], ref)
    out = check_closes(closes)
    if out:
        # Ani Dec 28, 2026, later same day: the add-opportunity holds until
        # the DAILY 21 EMA test — rejection there (+2% day, high $14.07 =
        # daily 21 EMA) is where the trim alert would have been right.
        try:
            u2 = (f"https://query2.finance.yahoo.com/v8/finance/chart/{ticker}"
                  f"?interval=1d&range=3mo")
            req2 = urllib.request.Request(u2, headers={"User-Agent": "Mozilla/5.0"})
            r2 = json.load(urllib.request.urlopen(req2, timeout=20))["chart"]["result"][0]
            dc = [float(c) for c in r2["indicators"]["quote"][0]["close"] if c]
            out["daily_ema21"] = round(ema_series(dc, 21)[-1], 2)
        except Exception:
            pass
    return out


if __name__ == "__main__":
    import sys
    print(json.dumps(check(sys.argv[1] if len(sys.argv) > 1 else "IREN")))
