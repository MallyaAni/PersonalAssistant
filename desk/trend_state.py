#!/usr/bin/env python3
"""Per-name trend state for the zones universe — test #84, LOGGING ONLY.

Computes, for every ticker in files/zones_trendlines.json, a point-in-time
daily trend state from daily bars (adjusted closes), using two fixed lenses:

  Lens 1 (level):         close vs its 200-day SMA
                          -> above / below / insufficient_history (<200 sessions)
  Lens 2 (directionality): Kaufman efficiency ratio over the trailing
                          20 sessions, ER20 = |close_t - close_{t-20}|
                          / sum(|daily close changes| over the window)
                          -> directional iff ER20 >= 0.30 (threshold fixed
                          2026-11-28 by Ani's test #83 amendment), chop iff
                          < 0.30; insufficient_history if <21 sessions.

  Combined label:
    trend_up   = above 200d AND directional
    trend_down = below 200d AND directional
    chop       = ER20 < 0.30 (either side of the 200d)
    er_only    = the 200d lens is insufficient_history (ER verdict still
                 reported in lens2)
    no_data    = no bars returned at all

Outputs:
  files/trend-state/trend_state.json         latest session, per ticker
  files/trend-state/trend_state_history.csv  one row per ticker per session;
                                             duplicate (date, ticker) rows
                                             are refused (skipped, reported)

This script feeds NO live rule: it changes no grade, level, entry, or alert.
Registered as experiment #84 (forward, logging-only).
"""

import csv
import json
import os
import sys
from datetime import datetime, timezone

import pandas as pd
import yfinance as yf

BASE = os.path.dirname(os.path.abspath(__file__))
ZONES_PATH = os.path.join(BASE, "zones_trendlines.json")
OUT_DIR = os.path.join(BASE, "trend-state")
JSON_PATH = os.path.join(OUT_DIR, "trend_state.json")
CSV_PATH = os.path.join(OUT_DIR, "trend_state_history.csv")

ER_WINDOW = 20
ER_THRESHOLD = 0.30
SMA_WINDOW = 200

CSV_FIELDS = ["date", "ticker", "close", "sma200", "lens1", "er20", "lens2", "combined"]


def load_universe():
    with open(ZONES_PATH) as f:
        zones = json.load(f)
    # "VIX" is a context-only entry in the zones file (added 2026-12-06
    # for vix_context.py) — it is not a stock and is NOT part of this
    # test's universe; exclude it so the registered universe is
    # unchanged.
    return sorted(t for t in zones["tickers"].keys() if t != "VIX")


def compute_state(closes: pd.Series):
    """closes: adjusted daily closes, oldest -> newest, NaNs dropped."""
    n = len(closes)
    close = float(closes.iloc[-1])
    date = closes.index[-1]

    # Lens 1 — 200-day SMA
    if n >= SMA_WINDOW:
        sma200 = float(closes.iloc[-SMA_WINDOW:].mean())
        lens1 = "above" if close > sma200 else "below"
    else:
        sma200 = None
        lens1 = "insufficient_history"

    # Lens 2 — Kaufman ER20
    if n >= ER_WINDOW + 1:
        window = closes.iloc[-(ER_WINDOW + 1):]
        net = abs(float(window.iloc[-1]) - float(window.iloc[0]))
        path = float(window.diff().abs().iloc[1:].sum())
        er20 = (net / path) if path > 0 else 0.0
        lens2 = "directional" if er20 >= ER_THRESHOLD else "chop"
    else:
        er20 = None
        lens2 = "insufficient_history"

    # Combined
    if lens1 == "insufficient_history":
        combined = "er_only"
    elif lens2 == "chop":
        combined = "chop"
    elif lens2 == "directional" and lens1 == "above":
        combined = "trend_up"
    elif lens2 == "directional" and lens1 == "below":
        combined = "trend_down"
    else:
        # lens1 known but ER not computable (cannot happen when n>=200,
        # kept for safety on gapped data)
        combined = "er_only"

    return {
        "date": date.strftime("%Y-%m-%d"),
        "close": round(close, 4),
        "sma200": (round(sma200, 4) if sma200 is not None else None),
        "lens1": lens1,
        "er20": (round(er20, 4) if er20 is not None else None),
        "lens2": lens2,
        "combined": combined,
        "sessions": n,
    }


def main():
    tickers = load_universe()
    print(f"universe: {len(tickers)} tickers")

    data = yf.download(
        tickers,
        period="2y",
        auto_adjust=True,
        group_by="ticker",
        threads=True,
        progress=False,
    )

    results = {}
    for t in tickers:
        try:
            if isinstance(data.columns, pd.MultiIndex):
                closes = data[t]["Close"].dropna()
            else:
                closes = data["Close"].dropna()
        except Exception:
            closes = pd.Series(dtype=float)
        if len(closes) == 0:
            results[t] = {
                "date": None, "close": None, "sma200": None,
                "lens1": "insufficient_history", "er20": None,
                "lens2": "insufficient_history", "combined": "no_data",
                "sessions": 0,
            }
        else:
            results[t] = compute_state(closes)

    sessions = sorted({r["date"] for r in results.values() if r["date"]})
    latest = sessions[-1] if sessions else None

    os.makedirs(OUT_DIR, exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "session": latest,
        "universe_size": len(tickers),
        "lenses": {
            "lens1": "close vs 200-day SMA (above/below/insufficient_history)",
            "lens2": f"Kaufman ER{ER_WINDOW} >= {ER_THRESHOLD} directional, else chop",
        },
        "tickers": results,
    }
    tmp = JSON_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(payload, f, indent=1)
    os.replace(tmp, JSON_PATH)
    print(f"wrote {JSON_PATH} (session {latest})")

    # History append — refuse duplicate (date, ticker)
    existing = set()
    if os.path.exists(CSV_PATH):
        with open(CSV_PATH, newline="") as f:
            for row in csv.DictReader(f):
                existing.add((row["date"], row["ticker"]))
    new_rows, dupes = [], 0
    for t in tickers:
        r = results[t]
        if r["date"] is None:
            continue
        key = (r["date"], t)
        if key in existing:
            dupes += 1
            continue
        new_rows.append({
            "date": r["date"], "ticker": t,
            "close": r["close"],
            "sma200": ("" if r["sma200"] is None else r["sma200"]),
            "lens1": r["lens1"],
            "er20": ("" if r["er20"] is None else r["er20"]),
            "lens2": r["lens2"], "combined": r["combined"],
        })
    write_header = not os.path.exists(CSV_PATH)
    with open(CSV_PATH, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if write_header:
            w.writeheader()
        w.writerows(new_rows)
    print(f"history: appended {len(new_rows)} rows, refused {dupes} duplicates -> {CSV_PATH}")

    # Distribution summary
    from collections import Counter
    dist = Counter(r["combined"] for r in results.values())
    print("combined distribution:", dict(dist))
    return 0


if __name__ == "__main__":
    sys.exit(main())
