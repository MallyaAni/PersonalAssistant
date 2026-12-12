#!/usr/bin/env python3
"""Zones v3 candidate builder — VOLUME-PROFILE shelves (test #40,
pre-registered 2026-11-09 in experiment-register.md BEFORE this script
was written).

Ani's decision (2026-11-09, on the #39 verdict): one final zones attempt
with a genuinely different information source. v1 (swing pivots, 1y) and
v2 (swing pivots, full history + weekly + provisional) both failed the
same placebo bar (+6.1pp and +2.7pp vs the +10pp bar). This construction
uses volume-at-price instead of swing extremes. PRE-AGREED: if #40 fails,
the zones line closes; if it passes, the verdict goes to Ani before any
re-promotion. This script writes zones_vp_candidate.json ONLY — it does
not touch zones_trendlines.json, the hook, the crons, the dashboard, or
any decision logic. Zones stay demoted throughout.

Registered construction (point-in-time at knowledge date k):
- Window: trailing 252 sessions ending at k. History: full available
  daily history (cap ~5y; IREN from its Nov 2021 listing) — the same
  cached series as #39 (data/zones_v2/, bars through 2026-11-06).
- Price grid: bin width = 0.25 x ATR(14) at k (mean of last 14 true
  ranges, builder's method); grid anchored at the window's lowest low.
- Volume-at-price: each session's volume distributed across the bins
  overlapped by its [low, high] range in proportion to overlap length
  (bin receives volume * overlap / (high - low)); a zero-range session
  assigns its full volume to the bin containing its close.
- Median bin volume = median over bins that received any volume (> 0).
- SHELF: a maximal contiguous run of bins each >= 1.5 x median bin
  volume; band = [lowest bin's low edge, highest bin's high edge].
  Strength = (shelf total volume / bins in shelf) / median bin volume.
  youngest_idx = the most recent session in the window whose range
  overlapped the shelf band (the age analog of the swing builds).
- Keep rule (same as v2, for comparability): nearest 3 shelves entirely
  below the close as supports, nearest 3 entirely above as resistances,
  plus any shelf the close sits inside.
- APPROXIMATION, stated honestly: daily bars smear each session's
  volume uniformly across its whole low-high range; true intraday
  volume-at-price is not available historically.

The point-in-time build function (build_zones_vp) is shared verbatim
with the test script volume-profile-zones-test-2026-11-09.py, which
imports it. The build also returns pivot_prices (trailing-252 fractal
swing extremes) and cluster_width (= one bin width) for the protocol's
placebo machinery, exactly as the v1/v2 builds did.
"""

import importlib.util
import json
import math
import os
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "zones_vp_candidate.json")

spec = importlib.util.spec_from_file_location(
    "bz2", os.path.join(HERE, "build_zones_v2.py"))
bz2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bz2)

load_csv = bz2.load_csv            # data/zones_v2/ cache (has volume)
atr_series = bz2.atr_series
pivot_flags = bz2.pivot_flags
TICKERS = bz2.TICKERS

WINDOW = 252             # trailing sessions for the volume profile
BIN_FRAC = 0.25          # bin width, x ATR(14) at the knowledge date
HVN_MULT = 1.5           # shelf threshold, x median bin volume
PIVOT_W = 5              # fractal width for the placebo virgin-check set


def _median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return None
    if n % 2:
        return s[n // 2]
    return 0.5 * (s[n // 2 - 1] + s[n // 2])


def build_zones_vp(bars, k, atrs, hf=None, lf=None, window=WINDOW,
                   bin_frac=BIN_FRAC, hvn_mult=HVN_MULT):
    """Volume-profile shelves as computable at end of session k
    (point-in-time). Output shape mirrors build_zones_v2.build_zones_v2
    so the tracked-band walk consumes it unchanged; shelf dicts carry
    lo/hi/youngest_idx plus strength and volume diagnostics. hf/lf are
    the full-series fractal pivot flags (computed once by callers that
    build at many knowledge dates); only flags at indices <= k-5 are
    read, so passing full-series flags is point-in-time safe."""
    if atrs is None:
        atrs = atr_series(bars)
    atr = atrs[k]
    if atr is None:
        return None
    start = max(0, k - window + 1)
    win = bars[start:k + 1]
    last = bars[k]["close"]
    binw = bin_frac * atr
    if binw <= 0:
        return None
    lo0 = min(b["low"] for b in win)
    hi_max = max(b["high"] for b in win)
    nbins = int(math.floor((hi_max - lo0) / binw)) + 1
    vols = [0.0] * nbins
    last_touch = [-1] * nbins      # youngest contributing session per bin
    contrib = [set() for _ in range(nbins)]   # sessions per bin
    for j, b in enumerate(win):
        i = start + j
        lo, hi, v = b["low"], b["high"], float(b["volume"] or 0)
        if v <= 0:
            continue
        if hi <= lo:
            bi = int(math.floor((b["close"] - lo0) / binw))
            bi = min(max(bi, 0), nbins - 1)
            vols[bi] += v
            last_touch[bi] = i
            contrib[bi].add(i)
            continue
        rng = hi - lo
        b0 = int(math.floor((lo - lo0) / binw))
        b1 = min(int(math.floor((hi - lo0) / binw)), nbins - 1)
        for bi in range(b0, b1 + 1):
            edge_lo = lo0 + bi * binw
            ov = min(hi, edge_lo + binw) - max(lo, edge_lo)
            if ov > 0:
                vols[bi] += v * ov / rng
                last_touch[bi] = i
                contrib[bi].add(i)
    traded = [v for v in vols if v > 0]
    if not traded:
        return None
    med = _median(traded)
    if med is None or med <= 0:
        return None
    thresh = hvn_mult * med
    total_vol = sum(vols)
    shelves = []
    bi = 0
    while bi < nbins:
        if vols[bi] >= thresh:
            s = bi
            while bi + 1 < nbins and vols[bi + 1] >= thresh:
                bi += 1
            e = bi
            tot = sum(vols[s:e + 1])
            sess = set()
            for x in range(s, e + 1):
                sess |= contrib[x]
            shelves.append({
                "lo": lo0 + s * binw,
                "hi": lo0 + (e + 1) * binw,
                "n_bins": e - s + 1,
                "total_volume": tot,
                "strength": (tot / (e - s + 1)) / med,
                "vol_share": tot / total_vol if total_vol else 0.0,
                "sessions": len(sess),
                "youngest_idx": max(last_touch[s:e + 1]),
                "last_touch": bars[max(last_touch[s:e + 1])]["date"],
            })
        bi += 1
    support = sorted([z for z in shelves if z["hi"] < last],
                     key=lambda z: z["hi"], reverse=True)[:3]
    resistance = sorted([z for z in shelves if z["lo"] > last],
                        key=lambda z: z["lo"])[:3]
    inside = [z for z in shelves if z["lo"] <= last <= z["hi"]]
    # placebo virgin-check set: trailing-252 fractal swing extremes,
    # builder semantics (pivot at i usable only when i+5 <= k)
    if hf is None or lf is None:
        hf, lf = pivot_flags(bars, PIVOT_W)
    pivots = ([bars[i]["high"] for i in range(start + PIVOT_W,
                                             k - PIVOT_W + 1) if hf[i]]
              + [bars[i]["low"] for i in range(start + PIVOT_W,
                                               k - PIVOT_W + 1) if lf[i]])
    return {"atr": atr, "last_close": last, "support": support,
            "resistance": resistance, "inside": inside,
            "sup_all": [z for z in shelves if z["hi"] < last],
            "res_all": [z for z in shelves if z["lo"] > last],
            "shelves_all": shelves,
            "pivot_prices": pivots, "cluster_width": binw,
            "bin_width": binw, "median_bin_volume": med,
            "threshold_volume": thresh}


# ------------------------------------------------------------- candidate

def fmt_shelf(z):
    return {"lo": round(z["lo"], 2), "hi": round(z["hi"], 2),
            "strength": round(z["strength"], 2),
            "vol_share_pct": round(100 * z["vol_share"], 1),
            "n_bins": z["n_bins"], "sessions": z["sessions"],
            "last_touch": z["last_touch"]}


def _near(band_lo, band_hi, ref_lo, ref_hi, tol):
    """Overlap, or edge gap <= tol (one bin width, as registered)."""
    if band_lo <= ref_hi and ref_lo <= band_hi:
        return True, 0.0
    gap = ref_lo - band_hi if band_hi < ref_lo else band_lo - ref_hi
    return gap <= tol, round(gap, 2)


def main():
    out = {"generated_at": datetime.now(timezone.utc).isoformat(),
           "method": ("zones v3 candidate — VOLUME-PROFILE shelves "
                      "(test #40, pre-registered 2026-11-09): trailing "
                      "252 sessions of daily bars; volume distributed "
                      "across 0.25xATR(14) price bins in proportion to "
                      "each session's low-high overlap with the bin "
                      "(daily-bar approximation — volume smeared "
                      "uniformly across the day's range; true intraday "
                      "volume-at-price unavailable historically); shelf "
                      "= maximal contiguous run of bins each >= 1.5x "
                      "the median traded-bin volume; nearest-3 keep "
                      "rule as v2. CANDIDATE ONLY — not wired into any "
                      "decision surface; zones stay demoted."),
           "tickers": {}, "construction_checks": {}}
    built = {}
    for t in TICKERS:
        bars = [b for b in load_csv(t) if b["date"] <= "2026-11-06"]
        atrs = atr_series(bars)
        z = build_zones_vp(bars, len(bars) - 1, atrs)
        built[t] = (bars, z)
        out["tickers"][t] = {
            "as_of": bars[-1]["date"],
            "history": {"bars": len(bars),
                        "span": [bars[0]["date"], bars[-1]["date"]]},
            "last_close": round(z["last_close"], 2),
            "atr14": round(z["atr"], 2),
            "bin_width": round(z["bin_width"], 2),
            "median_bin_volume": round(z["median_bin_volume"], 0),
            "shelves_total": len(z["shelves_all"]),
            "support_shelves": [fmt_shelf(x) for x in z["support"]],
            "resistance_shelves": [fmt_shelf(x) for x in z["resistance"]],
            "inside_shelf": [fmt_shelf(x) for x in z["inside"]]}
        print(f"{t}: {len(bars)} bars {bars[0]['date']}..{bars[-1]['date']} "
              f"close {z['last_close']:.2f} ATR {z['atr']:.2f} "
              f"bin {z['bin_width']:.2f} — {len(z['shelves_all'])} shelves, "
              f"{len(z['support'])} sup / {len(z['resistance'])} res kept")

    # Registered construction sanity checks
    _, z_q = built["QQQ"]
    q_near = z_q["resistance"][0] if z_q["resistance"] else None
    q_ok, q_gap = (False, None)
    if q_near:
        q_ok, q_gap = _near(q_near["lo"], q_near["hi"],
                            709.35, 725.97, z_q["bin_width"])
    _, z_i = built["IREN"]
    i_near = z_i["resistance"][0] if z_i["resistance"] else None
    i_ok, i_gap = (False, None)
    if i_near:
        i_ok, i_gap = _near(i_near["lo"], i_near["hi"],
                            39.34, 45.73, z_i["bin_width"])
    out["construction_checks"] = {
        "qqq_overhead_shelf_near_709.35_725.97": {
            "nearest_resistance_shelf":
                fmt_shelf(q_near) if q_near else None,
            "reference": [709.35, 725.97], "edge_gap": q_gap,
            "pass": bool(q_ok)},
        "iren_overhead_shelf_near_39.34_45.73": {
            "nearest_resistance_shelf":
                fmt_shelf(i_near) if i_near else None,
            "reference": [39.34, 45.73], "edge_gap": i_gap,
            "pass": bool(i_ok)}}
    print("\nCONSTRUCTION SANITY CHECKS:")
    print(json.dumps(out["construction_checks"], indent=1))

    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
