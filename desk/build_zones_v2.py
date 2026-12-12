#!/usr/bin/env python3
"""Zones v2 candidate builder (test #39, pre-registered 2026-11-09 in
experiment-register.md BEFORE this script was written).

Ani's decision (2026-11-09): the v1 swing zones FAILED their placebo
validation (zones-validation-2026-11-09.md — pooled edge +6.1pp vs the
+10pp bar) and were DEMOTED from every decision surface. This script builds
the v2 CANDIDATE for re-testing under the same bar. It writes
zones_v2_candidate.json ONLY — it does not touch zones_trendlines.json,
the hook, the crons, the dashboard, or any decision logic. Zones re-enter
decisions only if the re-test passes AND Ani approves.

Registered v2 construction (point-in-time at knowledge date k):
- Swing extremes pooled from three sources:
  (i) DAILY fractal pivots (5 bars each side, builder semantics — >= / <=
      so ties count; a pivot at bar i is used only when i+5 <= k) over the
      trailing 252 sessions;
  (ii) WEEKLY fractal pivots (5 bars each side on weekly bars resampled
      from daily) for structure OLDER than the trailing 252 sessions — a
      weekly pivot is usable at k only once its 5-week confirmation window
      has fully elapsed by k, and its extreme date precedes the trailing
      window (disjoint from the daily set by construction);
  (iii) PROVISIONAL pivots — the zones-validation Part 2a asymmetric-
      confirmation definition (an extreme in the last 5 bars that is the
      max/min over its visible window) — pooled with the confirmed
      extremes (index ranges are disjoint from the confirmed set) and
      FLAGGED provisional wherever they contribute to a zone.
- History: full available daily history, cap ~5 years (Yahoo range=5y;
  IREN from its Nov 2021 listing).
- Clustering: the v1 builder's greedy seed clustering at 0.75 x ATR(14)
  (ATR = mean of the last 14 true ranges at k, builder's method);
  zone = [min, max] of member extremes; touch counts kept.
- Keep rule unchanged from v1: nearest 3 support clusters with hi < close,
  nearest 3 resistance with lo > close, plus any zone the close sits in.

The point-in-time build function (build_zones_v2) is shared verbatim with
the re-test script zones-v2-retest-2026-11-09.py, which imports it.

Candidate output per ticker: as_of, history span, last close, ATR(14),
cluster width, support/resistance/inside zones with touches, last_touch,
provisional flag + count, and member sources (daily/weekly/provisional).
Registered construction checks are scored at the end (validation's
zone/near rule: inside a band = zone; within one cluster width of a band
edge = near): IREN support at/near $17.16-17.22; QQQ provisional support
at/near $647.05.
"""

import csv
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "zones_v2_candidate.json")
DATA = os.path.join(HERE, "data", "zones_v2")

TICKERS = ["IREN", "QQQ", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ",
           "NVDA", "MSFT", "MU", "WDC", "STX", "SNDK", "AMD", "AVGO", "PLTR",
           "AAPL", "ETN", "CRDO", "COHR", "ANET", "CLS"]
W = 5                    # fractal window (daily and weekly), builder semantics
CLUSTER_FRAC = 0.75      # registered v2 clustering width, x ATR(14)
WINDOW = 252             # trailing window for daily pivots (sessions)


# ------------------------------------------------------------ data loading

def fetch_bars(ticker):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
           f"?range=5y&interval=1d")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    res = data["chart"]["result"][0]
    ts = res["timestamp"]
    q = res["indicators"]["quote"][0]
    bars = []
    for i in range(len(ts)):
        if q["close"][i] is None:
            continue
        bars.append({
            "date": datetime.fromtimestamp(ts[i], tz=timezone.utc).date().isoformat(),
            "open": q["open"][i], "high": q["high"][i],
            "low": q["low"][i], "close": q["close"][i],
            "volume": q["volume"][i] or 0,
        })
    return bars


def save_csv(ticker, bars):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, f"{ticker}.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "open", "high", "low", "close", "volume"])
        for b in bars:
            w.writerow([b["date"], b["open"], b["high"], b["low"],
                        b["close"], b["volume"]])


def load_csv(ticker):
    bars = []
    with open(os.path.join(DATA, f"{ticker}.csv")) as f:
        for row in csv.DictReader(f):
            bars.append({"date": row["date"], "open": float(row["open"]),
                         "high": float(row["high"]), "low": float(row["low"]),
                         "close": float(row["close"]),
                         "volume": float(row["volume"])})
    return bars


# --------------------------------------- shared primitives (copied verbatim
# from zones-validation-2026-11-09.py so the re-test is protocol-identical)

def atr_series(bars):
    trs = [None]
    for i in range(1, len(bars)):
        h, l, pc = bars[i]["high"], bars[i]["low"], bars[i - 1]["close"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    out = [None] * len(bars)
    for i in range(14, len(bars)):
        window = trs[i - 13:i + 1]
        if all(v is not None for v in window):
            out[i] = sum(window) / 14.0
    return out


def pivot_flags(bars, w):
    n = len(bars)
    hf = [False] * n
    lf = [False] * n
    H = [b["high"] for b in bars]
    L = [b["low"] for b in bars]
    for i in range(w, n - w):
        if all(H[i] >= H[j] for j in range(i - w, i + w + 1)):
            hf[i] = True
        if all(L[i] <= L[j] for j in range(i - w, i + w + 1)):
            lf[i] = True
    return hf, lf


# ------------------------------------------------------- v2 construction

def resample_weekly_full(bars):
    """Weekly bars from daily bars, tracking the daily index and date of
    each week's extreme (needed for age + window membership)."""
    weeks = {}
    order = []
    for i, b in enumerate(bars):
        iso = datetime.fromisoformat(b["date"]).isocalendar()
        key = (iso[0], iso[1])
        if key not in weeks:
            weeks[key] = {"first": i, "last": i, "high": b["high"],
                          "high_idx": i, "low": b["low"], "low_idx": i,
                          "close": b["close"]}
            order.append(key)
        else:
            wk = weeks[key]
            wk["last"] = i
            if b["high"] > wk["high"]:
                wk["high"], wk["high_idx"] = b["high"], i
            if b["low"] < wk["low"]:
                wk["low"], wk["low_idx"] = b["low"], i
            wk["close"] = b["close"]
    return [weeks[k] for k in order]


def weekly_pivot_records(bars, w=W):
    """Weekly fractal pivots (5-week window, builder semantics). Each record
    carries the extreme's daily index/price/date and the confirm date — the
    last daily bar of week j+5, the first date the pivot is knowable."""
    weeks = resample_weekly_full(bars)
    H = [wk["high"] for wk in weeks]
    L = [wk["low"] for wk in weeks]
    recs = []
    for j in range(w, len(weeks) - w):
        confirm = bars[weeks[j + w]["last"]]["date"]
        if all(H[j] >= H[m] for m in range(j - w, j + w + 1)):
            idx = weeks[j]["high_idx"]
            recs.append({"side": "high", "idx": idx, "price": H[j],
                         "date": bars[idx]["date"], "confirm_date": confirm})
        if all(L[j] <= L[m] for m in range(j - w, j + w + 1)):
            idx = weeks[j]["low_idx"]
            recs.append({"side": "low", "idx": weeks[j]["low_idx"], "price": L[j],
                         "date": bars[idx]["date"], "confirm_date": confirm})
    return recs


def provisional_at(bars, k, w=W):
    """Asymmetric-confirmation pivots as of bar k — the zones-validation
    Part 2a definition applied to the series truncated at k: index i in the
    last w bars whose extreme is the max/min over [i-w, k]."""
    n = k + 1
    ph, pl = [], []
    for i in range(max(w, n - w), n):
        seg_h = [bars[j]["high"] for j in range(i - w, n)]
        seg_l = [bars[j]["low"] for j in range(i - w, n)]
        if bars[i]["high"] == max(seg_h):
            ph.append((i, bars[i]["high"], bars[i]["date"]))
        if bars[i]["low"] == min(seg_l):
            pl.append((i, bars[i]["low"], bars[i]["date"]))
    return ph, pl


def cluster_v2(points, width):
    """The v1 builder's greedy seed clustering, with member sources kept.
    points: [(idx, price, date, kind)] chronological, kind in
    {daily, weekly, provisional}."""
    clusters = []
    for idx, price, date, kind in points:
        placed = False
        for c in clusters:
            if abs(price - c["seed"]) <= width:
                c["members"].append((idx, price, date, kind))
                c["lo"] = min(c["lo"], price)
                c["hi"] = max(c["hi"], price)
                placed = True
                break
        if not placed:
            clusters.append({"seed": price,
                             "members": [(idx, price, date, kind)],
                             "lo": price, "hi": price})
    out = []
    for c in clusters:
        kinds = [m[3] for m in c["members"]]
        out.append({"lo": c["lo"], "hi": c["hi"],
                    "touches": len(c["members"]),
                    "youngest_idx": max(m[0] for m in c["members"]),
                    "last_touch": max(m[2] for m in c["members"]),
                    "provisional": "provisional" in kinds,
                    "n_provisional": kinds.count("provisional"),
                    "sources": sorted(set(kinds)),
                    "members": [(m[1], m[2]) for m in c["members"]]})
    return out


def build_zones_v2(bars, k, hf, lf, weekly_recs, atrs, w=W,
                   cluster_frac=CLUSTER_FRAC, window=WINDOW):
    """v2 zones as computable at end of session k (point-in-time). Output
    shape mirrors the validation's build_zones so the tracked-band walk
    consumes it unchanged."""
    if atrs is None:
        atrs = atr_series(bars)
    atr = atrs[k]
    if atr is None:
        return None
    start = max(0, k - window + 1)
    last = bars[k]["close"]
    kdate = bars[k]["date"]
    win_start_date = bars[start]["date"]
    highs = [(i, bars[i]["high"], bars[i]["date"], "daily")
             for i in range(start + w, k - w + 1) if hf[i]]
    lows = [(i, bars[i]["low"], bars[i]["date"], "daily")
            for i in range(start + w, k - w + 1) if lf[i]]
    for r in weekly_recs:
        if r["confirm_date"] <= kdate and r["date"] < win_start_date:
            pt = (r["idx"], r["price"], r["date"], "weekly")
            (highs if r["side"] == "high" else lows).append(pt)
    ph, pl = provisional_at(bars, k, w)
    highs += [(i, p, d, "provisional") for i, p, d in ph]
    lows += [(i, p, d, "provisional") for i, p, d in pl]
    highs.sort(key=lambda p: (p[0], p[3]))
    lows.sort(key=lambda p: (p[0], p[3]))
    width = cluster_frac * atr
    sup_all = cluster_v2(lows, width)
    res_all = cluster_v2(highs, width)
    support = sorted([z for z in sup_all if z["hi"] < last],
                     key=lambda z: z["hi"], reverse=True)[:3]
    resistance = sorted([z for z in res_all if z["lo"] > last],
                        key=lambda z: z["lo"])[:3]
    inside = [z for z in sup_all + res_all if z["lo"] <= last <= z["hi"]]
    all_prices = [p for _, p, _, _ in highs] + [p for _, p, _, _ in lows]
    return {"atr": atr, "last_close": last, "support": support,
            "resistance": resistance, "inside": inside,
            "sup_all": sup_all, "res_all": res_all,
            "pivot_prices": all_prices, "cluster_width": width}


# ------------------------------------------------------------- candidate

def fmt_zone(z):
    return {"lo": round(z["lo"], 2), "hi": round(z["hi"], 2),
            "touches": z["touches"], "last_touch": z["last_touch"],
            "provisional": z["provisional"],
            "n_provisional": z["n_provisional"], "sources": z["sources"]}


def score_level(zbuild, lv, zones):
    """The validation's zone/near scoring: inside a band = 'zone'; within
    one cluster width of a band edge = 'near'; else 'absent'."""
    width = zbuild["cluster_width"]
    best = None
    for z in zones:
        if z["lo"] <= lv <= z["hi"]:
            d = 0.0
        elif lv < z["lo"]:
            d = z["lo"] - lv
        else:
            d = lv - z["hi"]
        if best is None or d < best[0]:
            best = (d, z)
    d, z = best
    return {"level": lv,
            "status": "zone" if d == 0 else ("near" if d <= width else "absent"),
            "nearest_band": [round(z["lo"], 2), round(z["hi"], 2)],
            "distance": round(d, 2), "touches": z["touches"],
            "provisional": z["provisional"], "sources": z["sources"]}


def main():
    out = {"generated_at": datetime.now(timezone.utc).isoformat(),
           "method": ("zones v2 candidate (test #39, pre-registered "
                      "2026-11-09): daily fractal pivots (5-bar) over the "
                      "trailing 252 sessions + weekly fractal pivots "
                      "(5-bar) for older structure + provisional "
                      "unconfirmed pivots (flagged), full available daily "
                      "history (cap ~5y; IREN from its 2021 listing), "
                      "greedy seed clustering at 0.75x ATR(14), nearest-3 "
                      "keep rule as v1. CANDIDATE ONLY — not wired into "
                      "any decision surface."),
           "tickers": {}, "construction_checks": {}}
    built = {}
    for t in TICKERS:
        bars = fetch_bars(t)
        save_csv(t, bars)
        hf, lf = pivot_flags(bars, W)
        atrs = atr_series(bars)
        recs = weekly_pivot_records(bars)
        z = build_zones_v2(bars, len(bars) - 1, hf, lf, recs, atrs)
        built[t] = (bars, z)
        out["tickers"][t] = {
            "as_of": bars[-1]["date"],
            "history": {"bars": len(bars),
                        "span": [bars[0]["date"], bars[-1]["date"]]},
            "last_close": round(z["last_close"], 2),
            "atr14": round(z["atr"], 2),
            "cluster_width": round(z["cluster_width"], 2),
            "support_zones": [fmt_zone(x) for x in z["support"]],
            "resistance_zones": [fmt_zone(x) for x in z["resistance"]],
            "inside_zone": [fmt_zone(x) for x in z["inside"]]}
        print(f"{t}: {len(bars)} bars {bars[0]['date']}..{bars[-1]['date']} "
              f"close {z['last_close']:.2f} ATR {z['atr']:.2f} — "
              f"{len(z['support'])} sup / {len(z['resistance'])} res")

    # Registered construction checks
    bars_i, z_i = built["IREN"]
    chk_a = [score_level(z_i, lv, z_i["sup_all"]) for lv in (17.16, 17.22)]
    bars_q, z_q = built["QQQ"]
    chk_b_all = score_level(z_q, 647.05, z_q["sup_all"] + z_q["res_all"])
    sup_bands = [x for x in z_q["sup_all"] if x["hi"] < z_q["last_close"]]
    prov_sup = [x for x in sup_bands if x["provisional"]]
    chk_b_prov = (score_level(z_q, 647.05, prov_sup) if prov_sup else
                  {"level": 647.05, "status": "absent",
                   "note": "no provisional support band exists"})
    out["construction_checks"] = {
        "iren_support_near_17.16_17.22": chk_a,
        "iren_pass": any(c["status"] in ("zone", "near") for c in chk_a),
        "qqq_647.05_all_bands": chk_b_all,
        "qqq_647.05_provisional_support": chk_b_prov,
        "qqq_pass": chk_b_prov["status"] in ("zone", "near")}
    print("\nCONSTRUCTION CHECKS:")
    print(json.dumps(out["construction_checks"], indent=1))

    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
