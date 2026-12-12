#!/usr/bin/env python3
"""Test #80 — independent hand-check (Ani's 2026-11-11 verification protocol).

Written as a SEPARATE code path from the main #80 script: fresh Yahoo daily
pulls, the 21 EMA rebuilt with an independent implementation (explicit
running recursion over the close list, values printed around the prior
session for eyeball checking), the extension arm recomputed NUMERICALLY
from level vs vwap_at_touch (not from #78's vwap_side string), and the hold
flag recomputed from session_close vs the level. Six events spanning the
claim cell, with-trend, counter un-extended and FLAT, including the two
registered sanity cases (IREN in Nov 2026 must be DOWN; NVDA/MU in Sep 2026
UP). Output is printed and saved to the -verify-output.txt file.
"""
import csv
import json
import os
import time
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
HERE = os.path.dirname(os.path.abspath(__file__))
EVENTS80 = os.path.join(HERE, "intraday-trend-vwap-test-80-2026-11-15-events.csv")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}

PICKS = [
    ("IREN", "2026-11-03", "PDH"),   # claim cell: DOWN trend, up touch, extended
    ("MU",   "2026-09-01", "PDH"),   # with-trend, UP sanity case
    ("QQQ",  "2026-09-16", "PDL"),   # with-trend: DOWN trend, down touch, extended
    ("QQQ",  "2026-09-28", "PDL"),   # counter-trend un-extended
    ("QQQ",  "2026-08-21", "EMA21"), # FLAT trend
    ("NVDA", "2026-09-01", "PDL"),   # UP sanity case, counter un-extended
]


def fetch_daily(symbol):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
           f"?interval=1d&range=1y")
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            r = payload["chart"]["result"][0]
            out = []
            for i, t in enumerate(r["timestamp"]):
                c = r["indicators"]["quote"][0]["close"][i]
                if c is None:
                    continue
                out.append((datetime.fromtimestamp(t, ET).date(), c))
            out.sort()
            return out
        except Exception as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"daily fetch failed {symbol}: {last}")


def ema21_series(closes):
    """Independent implementation: seed = mean of first 21 closes, then the
    standard recursion written as an explicit running loop."""
    if len(closes) < 21:
        return {}
    alpha = 2.0 / (21 + 1)
    val = 0.0
    for c in closes[:21]:
        val += c
    val /= 21.0
    series = {20: val}
    for i in range(21, len(closes)):
        val = alpha * closes[i] + (1.0 - alpha) * val
        series[i] = val
    return series


def main():
    rows = list(csv.DictReader(open(EVENTS80)))
    lines = []
    ok_all = True
    for sym, date_s, ltype in PICKS:
        row = next(r for r in rows if r["symbol"] == sym
                   and r["date"] == date_s and r["level_type"] == ltype)
        daily = fetch_daily(sym)
        dates = [d for d, _ in daily]
        closes = [c for _, c in daily]
        ema = ema21_series(closes)
        d = datetime.strptime(date_s, "%Y-%m-%d").date()
        pidx = max(i for i, x in enumerate(dates) if x < d)
        pd = dates[pidx]
        close_pd, ema_pd, ema_back = closes[pidx], ema[pidx], ema[pidx - 5]
        if close_pd > ema_pd and ema_pd > ema_back:
            label = "UP"
        elif close_pd < ema_pd and ema_pd < ema_back:
            label = "DOWN"
        else:
            label = "FLAT"
        level = float(row["level_value"])
        vwap = float(row["vwap_at_touch"])
        if row["direction"] == "up":
            arm = "extended" if level > vwap else "unextended"
            hold = float(row["session_close"]) > level
        else:
            arm = "extended" if level < vwap else "unextended"
            hold = float(row["session_close"]) < level
        checks = {
            "trend": label == row["trend_daily"],
            "arm": arm == row["arm"],
            "hold": hold == (row["hold_through"] == "True"),
            "prior_session": str(pd) == row["prior_session"],
            "prior_close": abs(close_pd - float(row["prior_close"])) < 0.01,
            "ema_pd": abs(ema_pd - float(row["prior_ema21"])) < 0.01,
            "ema_5back": abs(ema_back - float(row["prior_ema21_5back"])) < 0.01,
        }
        ok = all(checks.values())
        ok_all &= ok
        lines.append(
            f"{sym} {date_s} {ltype} ({row['direction']} touch): prior session {pd} "
            f"close={close_pd:.2f} EMA21={ema_pd:.2f} EMA21-5={ema_back:.2f} -> {label}; "
            f"level={level:.2f} vs VWAP={vwap:.2f} -> {arm}; "
            f"close={float(row['session_close']):.2f} -> hold={hold}; "
            f"checks={checks} => {'AGREE' if ok else 'MISMATCH'}")
        # eyeball window: closes/EMA around the prior session
        win = []
        for j in range(pidx - 6, pidx + 1):
            win.append(f"{dates[j]} C={closes[j]:.2f} EMA={ema[j]:.2f}")
        lines.append("   window: " + " | ".join(win))
    lines.append(f"ALL SIX HAND-CHECKS AGREE: {ok_all}")
    txt = "\n".join(lines)
    print(txt)
    with open(os.path.join(HERE,
              "intraday-trend-vwap-test-80-2026-11-15-verify-output.txt"), "w") as f:
        f.write(txt + "\n")


if __name__ == "__main__":
    main()
