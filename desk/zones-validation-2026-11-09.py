#!/usr/bin/env python3
"""Zones validation (2026-11-09) — OFFLINE ONLY. Does not touch the live
builder, hook, crons, or any decision logic. Scratch prototype code.

Question (Ani): are the support/resistance zones "properly done and used in
the decision too?" Usage is known; this tests whether the zones as
constructed MEAN anything, and quantifies construction gaps.

ZONE METHOD UNDER TEST (as in h3-paper-trading/build_zones_trendlines.py,
2026-11-09): fractal swing pivots (w=5 bars each side, >= / <= so ties
count); swing extremes clustered greedily by seed within
cluster_width = 0.5 * ATR(14) (simple mean of last 14 true ranges);
zone = [min, max] of members; live keep rule: nearest 3 support clusters
with hi < last close, nearest 3 resistance with lo > last close.

PART 1 DESIGN (fixed before running; one correction disclosed):
- Walk-forward, point-in-time. Knowledge date k: zones built ONLY from bars
  up to k. Build window: trailing 252 bars ending at k (mirrors the live
  builder's 1y fetch); a second walk uses an EXPANDING window (all bars up
  to k, min 252) for the zone-age analysis.
- Reaction definition: entry = a close inside the band, approached from
  outside (support: previous close > band.hi). Over the NEXT 5 sessions,
  reference = entry close, ATR = ATR at the entry session: support SUCCESS
  if a session high >= entry + 1.0*ATR occurs before any close
  < band.lo - 0.25*ATR (failure checked first within a session); FAIL if
  the failure close comes first; NO-REACTION if neither (counts as not
  reacted). Resistance symmetric.
- PLACEBO (one fixed method): every kept real band is shifted AWAY from
  price by 2xATR (support down, resistance up); the shifted band must be
  virgin — no swing extreme of the build window within the band extended
  by one cluster width on both sides — else shift 3xATR, then 4xATR, else
  dropped that day (drops counted).
- PRIMARY COMPARISON — tracked bands: real and placebo bands are defined
  at a knowledge date and then TRACKED forward identically (live until
  entered, gapped through, or 60 sessions old; a band's territory cannot
  be redefined until price closes back outside it on the approach side —
  the re-arm rule). Both arms get identical geometry, tracking, entry and
  reaction rules; only the price location differs (swing history vs none).
  CORRECTION DISCLOSURE: the first implementation re-defined placebo bands
  daily and checked entry only on the next session, which required a
  >2xATR one-day landing inside a narrow band — mechanically unreachable
  (0 events from ~17,000 placed bands). It was replaced by this tracked
  design, applied to BOTH arms, before any verdict was drawn.
- PRODUCTION REFERENCE: a separate daily-rebuild walk (bands rebuilt every
  session exactly as the live system does; entry when the close enters
  that day's band; re-arm on close back outside) gives the real zones'
  production-faithful reaction rate. Real arms only.
- VERDICT BAR (pre-stated): zones are decision-grade only if the pooled
  tracked real reaction rate beats tracked placebo by >= +10pp AND real >
  placebo in a majority of tickers with >= 3 real and >= 3 placebo events.
- Zone AGE at event: sessions between the band's DEFINITION date and the
  youngest swing extreme in the source zone. Buckets: <63 (<3mo),
  63-252 (3-12mo), >252 (>12mo). Placebo inherits its source zone's age.
  (Trailing-252 definitions cap age at ~12mo; the expanding walk
  populates >12mo.)

PART 2: offline prototypes — (a) provisional zones from asymmetric-confirm
pivots, (b) history windows 1y/2y/full-daily/weekly-full scored against
Ani's known levels, (c) congestion shelves, (d) Part 1 pooled rates at
cluster widths 0.35/0.75 xATR and fractal widths 3/8.
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "zones_validation")
TICKERS = ["IREN", "QQQ", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ",
           "NVDA", "MSFT", "MU", "WDC", "STX", "SNDK", "AMD", "AVGO", "PLTR",
           "AAPL", "ETN", "CRDO", "COHR", "ANET", "CLS"]
WARMUP = 252          # bars before the first knowledge date
FWD = 5               # reaction window (sessions after entry)
TRACK_MAX = 60        # sessions a tracked band stays live


def load(ticker, fname=None):
    path = os.path.join(DATA, fname or f"{ticker}.csv")
    bars = []
    with open(path) as f:
        for row in csv.DictReader(f):
            bars.append({"date": row["date"], "open": float(row["open"]),
                         "high": float(row["high"]), "low": float(row["low"]),
                         "close": float(row["close"]),
                         "volume": float(row["volume"])})
    return bars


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


def cluster(points, width):
    """points: [(idx, price, date)] chronological; builder's greedy seed
    clustering; member indices retained for the age analysis."""
    clusters = []
    for idx, price, date in points:
        placed = False
        for c in clusters:
            if abs(price - c["seed"]) <= width:
                c["members"].append((idx, price, date))
                c["lo"] = min(c["lo"], price)
                c["hi"] = max(c["hi"], price)
                placed = True
                break
        if not placed:
            clusters.append({"seed": price, "members": [(idx, price, date)],
                             "lo": price, "hi": price})
    out = []
    for c in clusters:
        out.append({"lo": c["lo"], "hi": c["hi"],
                    "touches": len(c["members"]),
                    "youngest_idx": max(m[0] for m in c["members"]),
                    "last_touch": max(m[2] for m in c["members"]),
                    "members": [(m[1], m[2]) for m in c["members"]]})
    return out


def build_zones(bars, k, hf, lf, w=5, cluster_frac=0.5, window=252,
                atrs=None):
    """Zones as the live builder computes them at end of session k.
    window=None -> expanding (all bars 0..k)."""
    if atrs is None:
        atrs = atr_series(bars)
    atr = atrs[k]
    if atr is None:
        return None
    start = 0 if window is None else max(0, k - window + 1)
    last = bars[k]["close"]
    highs = [(i, bars[i]["high"], bars[i]["date"])
             for i in range(start + w, k - w + 1) if hf[i]]
    lows = [(i, bars[i]["low"], bars[i]["date"])
            for i in range(start + w, k - w + 1) if lf[i]]
    width = cluster_frac * atr
    sup_all = cluster(lows, width)
    res_all = cluster(highs, width)
    support = sorted([z for z in sup_all if z["hi"] < last],
                     key=lambda z: z["hi"], reverse=True)[:3]
    resistance = sorted([z for z in res_all if z["lo"] > last],
                        key=lambda z: z["lo"])[:3]
    inside = [z for z in sup_all + res_all if z["lo"] <= last <= z["hi"]]
    all_prices = [p for _, p, _ in highs] + [p for _, p, _ in lows]
    return {"atr": atr, "last_close": last, "support": support,
            "resistance": resistance, "inside": inside,
            "sup_all": sup_all, "res_all": res_all,
            "pivot_prices": all_prices, "cluster_width": width}


def overlaps(a_lo, a_hi, b_lo, b_hi):
    return a_lo <= b_hi and b_lo <= a_hi


def _reaction(bars, closes, side, band, e, atr):
    ref = closes[e]
    if side == "support":
        target, fail_line = ref + 1.0 * atr, band["lo"] - 0.25 * atr
        for s in range(e + 1, e + FWD + 1):
            if closes[s] < fail_line:
                return "fail"
            if bars[s]["high"] >= target:
                return "success"
    else:
        target, fail_line = ref - 1.0 * atr, band["hi"] + 0.25 * atr
        for s in range(e + 1, e + FWD + 1):
            if closes[s] > fail_line:
                return "fail"
            if bars[s]["low"] <= target:
                return "success"
    return "none"


def run_walk_daily(bars, hf, lf, w=5, cluster_frac=0.5, window=252):
    """Production-faithful real-only walk: bands rebuilt every session."""
    n = len(bars)
    atrs = atr_series(bars)
    closes = [b["close"] for b in bars]
    events = []
    spent = {"support": [], "resistance": []}
    for k in range(WARMUP - 1, n - FWD - 2):
        atr = atrs[k]
        if atr is None:
            continue
        z = build_zones(bars, k, hf, lf, w, cluster_frac, window, atrs)
        if z is None:
            continue
        e = k + 1
        for side in ("support", "resistance"):
            kept = []
            for sb in spent[side]:
                if side == "support" and closes[k] > sb["hi"]:
                    continue
                if side == "resistance" and closes[k] < sb["lo"]:
                    continue
                kept.append(sb)
            spent[side] = kept
            for band in z[side]:
                outside = (closes[k] > band["hi"] if side == "support"
                           else closes[k] < band["lo"])
                entered = band["lo"] <= closes[e] <= band["hi"]
                if not (outside and entered):
                    continue
                if any(overlaps(band["lo"], band["hi"], sb["lo"], sb["hi"])
                       for sb in spent[side]):
                    continue
                events.append({
                    "kind": "real", "side": side, "entry_idx": e,
                    "entry_date": bars[e]["date"],
                    "band_lo": round(band["lo"], 2),
                    "band_hi": round(band["hi"], 2),
                    "outcome": _reaction(bars, closes, side, band, e, atr),
                    "age_sessions": k - band["youngest_idx"]})
                spent[side].append({"lo": band["lo"], "hi": band["hi"]})
    return events


def run_walk_tracked(bars, hf, lf, w=5, cluster_frac=0.5, window=252):
    """Controlled comparison: real + placebo bands defined at knowledge
    dates and tracked forward under identical rules."""
    n = len(bars)
    atrs = atr_series(bars)
    closes = [b["close"] for b in bars]
    events = []
    live = {"real": {"support": [], "resistance": []},
            "placebo": {"support": [], "resistance": []}}
    spent = {"real": {"support": [], "resistance": []},
             "placebo": {"support": [], "resistance": []}}
    stats = {"placebo_offered": 0, "placebo_dropped": 0,
             "defined": {"real": 0, "placebo": 0},
             "expired": {"real": 0, "placebo": 0},
             "gapped": {"real": 0, "placebo": 0}}

    for t in range(WARMUP - 1, n):
        # (a) entry / retirement for live bands, using closes t-1 -> t
        if t >= 1:
            for kind in ("real", "placebo"):
                for side in ("support", "resistance"):
                    still = []
                    for band in live[kind][side]:
                        entered = band["lo"] <= closes[t] <= band["hi"]
                        from_outside = (
                            closes[t - 1] > band["hi"] if side == "support"
                            else closes[t - 1] < band["lo"])
                        gapped = (closes[t] < band["lo"]
                                  if side == "support"
                                  else closes[t] > band["hi"])
                        if entered and from_outside:
                            if t + FWD <= n - 1 and atrs[t] is not None:
                                events.append({
                                    "kind": kind, "side": side,
                                    "entry_idx": t,
                                    "entry_date": bars[t]["date"],
                                    "def_idx": band["def_idx"],
                                    "lag": t - band["def_idx"],
                                    "band_lo": round(band["lo"], 2),
                                    "band_hi": round(band["hi"], 2),
                                    "outcome": _reaction(
                                        bars, closes, side, band, t,
                                        atrs[t]),
                                    "age_sessions": band["age"]})
                            spent[kind][side].append(
                                {"lo": band["lo"], "hi": band["hi"]})
                        elif gapped:
                            stats["gapped"][kind] += 1
                        elif t - band["def_idx"] > TRACK_MAX:
                            stats["expired"][kind] += 1
                        else:
                            still.append(band)
                    live[kind][side] = still
        # (b) definitions from the build at t
        if t > n - 2:
            continue
        atr = atrs[t]
        if atr is None:
            continue
        z = build_zones(bars, t, hf, lf, w, cluster_frac, window, atrs)
        if z is None:
            continue
        for kind in ("real", "placebo"):
            kept = []
            for sb in spent[kind]["support"]:
                if closes[t] > sb["hi"]:
                    continue
                kept.append(sb)
            spent[kind]["support"] = kept
            kept = []
            for sb in spent[kind]["resistance"]:
                if closes[t] < sb["lo"]:
                    continue
                kept.append(sb)
            spent[kind]["resistance"] = kept
        for side, sign in (("support", -1), ("resistance", +1)):
            for src in z[side]:
                age = t - src["youngest_idx"]
                # real arm
                cand = {"lo": src["lo"], "hi": src["hi"], "def_idx": t,
                        "age": age}
                blocked = any(
                    overlaps(cand["lo"], cand["hi"], b["lo"], b["hi"])
                    for b in live["real"][side] + spent["real"][side])
                if not blocked:
                    live["real"][side].append(cand)
                    stats["defined"]["real"] += 1
                # placebo arm: shifted, virgin-checked
                stats["placebo_offered"] += 1
                placed = None
                for mult in (2.0, 3.0, 4.0):
                    lo = src["lo"] + sign * mult * atr
                    hi = src["hi"] + sign * mult * atr
                    ext_lo = lo - z["cluster_width"]
                    ext_hi = hi + z["cluster_width"]
                    if not any(ext_lo <= p <= ext_hi
                               for p in z["pivot_prices"]):
                        placed = {"lo": lo, "hi": hi, "def_idx": t,
                                  "age": age}
                        break
                if placed is None:
                    stats["placebo_dropped"] += 1
                    continue
                blocked = any(
                    overlaps(placed["lo"], placed["hi"], b["lo"], b["hi"])
                    for b in live["placebo"][side] + spent["placebo"][side])
                if not blocked:
                    live["placebo"][side].append(placed)
                    stats["defined"]["placebo"] += 1
    return events, stats


def summarize(events):
    out = {}
    for kind in ("real", "placebo"):
        ev = [e for e in events if e["kind"] == kind]
        succ = sum(1 for e in ev if e["outcome"] == "success")
        out[kind] = {"events": len(ev), "success": succ,
                     "fail": sum(1 for e in ev if e["outcome"] == "fail"),
                     "none": sum(1 for e in ev if e["outcome"] == "none"),
                     "rate": (succ / len(ev)) if ev else None}
    return out


def age_bucket(age):
    if age < 63:
        return "<3mo"
    if age <= 252:
        return "3-12mo"
    return ">12mo"


def bucketize(events):
    buckets = {}
    for kind in ("real", "placebo"):
        buckets[kind] = {}
        for bk in ("<3mo", "3-12mo", ">12mo"):
            sub = [e for e in events if e["kind"] == kind
                   and age_bucket(e["age_sessions"]) == bk]
            succ = sum(1 for e in sub if e["outcome"] == "success")
            buckets[kind][bk] = {"events": len(sub), "success": succ,
                                 "rate": (succ / len(sub)) if sub else None}
    return buckets


# ---------------------------------------------------------------- Part 2 ---

def zones_at_end(bars, w=5, cluster_frac=0.5):
    """One-shot zone build over the whole series (as the live builder does
    when handed a history of that length), evaluated at the last bar."""
    hf, lf = pivot_flags(bars, w)
    atrs = atr_series(bars)
    return build_zones(bars, len(bars) - 1, hf, lf, w, cluster_frac,
                       window=None, atrs=atrs)


def provisional_pivots(bars, w=5):
    """Asymmetric-confirmation pivots in the unconfirmed tail: index i in
    the last w bars whose extreme is the max/min over [i-w, end] — visible
    on a chart today, invisible to the fractal method for up to w more
    sessions. Returns (prov_highs, prov_lows) as (idx, price, date)."""
    n = len(bars)
    ph, pl = [], []
    for i in range(max(w, n - w), n):
        seg_h = [bars[j]["high"] for j in range(i - w, n)]
        seg_l = [bars[j]["low"] for j in range(i - w, n)]
        if bars[i]["high"] == max(seg_h):
            ph.append((i, bars[i]["high"], bars[i]["date"]))
        if bars[i]["low"] == min(seg_l):
            pl.append((i, bars[i]["low"], bars[i]["date"]))
    return ph, pl


def part2a(ticker, bars):
    """Provisional zones for one ticker on its latest-1y series."""
    w = 5
    hf, lf = pivot_flags(bars, w)
    atrs = atr_series(bars)
    k = len(bars) - 1
    base = build_zones(bars, k, hf, lf, w, 0.5, window=None, atrs=atrs)
    ph, pl = provisional_pivots(bars, w)
    highs = [(i, bars[i]["high"], bars[i]["date"])
             for i in range(w, k - w + 1) if hf[i]] + ph
    lows = [(i, bars[i]["low"], bars[i]["date"])
            for i in range(w, k - w + 1) if lf[i]] + pl
    highs.sort(key=lambda p: p[0])
    lows.sort(key=lambda p: p[0])
    width = 0.5 * base["atr"]
    sup_all = cluster(lows, width)
    res_all = cluster(highs, width)
    last = bars[k]["close"]
    support = sorted([z for z in sup_all if z["hi"] < last],
                     key=lambda z: z["hi"], reverse=True)[:3]
    resistance = sorted([z for z in res_all if z["lo"] > last],
                        key=lambda z: z["lo"])[:3]
    fmt = lambda zs: [{"lo": round(z["lo"], 2), "hi": round(z["hi"], 2),
                       "touches": z["touches"],
                       "last_touch": z["last_touch"]} for z in zs]
    return {"as_of": bars[k]["date"], "last_close": round(last, 2),
            "atr": round(base["atr"], 2),
            "provisional_pivots": {
                "highs": [(d, round(p, 2)) for _, p, d in ph],
                "lows": [(d, round(p, 2)) for _, p, d in pl]},
            "confirmed_support": fmt(base["support"]),
            "confirmed_resistance": fmt(base["resistance"]),
            "with_provisional_support": fmt(support),
            "with_provisional_resistance": fmt(resistance)}


def resample_weekly(bars):
    from datetime import datetime
    weeks = {}
    for b in bars:
        iso = datetime.fromisoformat(b["date"]).isocalendar()
        key = (iso[0], iso[1])
        if key not in weeks:
            weeks[key] = {"date": b["date"], "open": b["open"],
                          "high": b["high"], "low": b["low"],
                          "close": b["close"], "volume": b["volume"]}
        else:
            wb = weeks[key]
            wb["high"] = max(wb["high"], b["high"])
            wb["low"] = min(wb["low"], b["low"])
            wb["close"] = b["close"]
            wb["date"] = b["date"]
            wb["volume"] += b["volume"]
    return [weeks[k] for k in sorted(weeks)]


def score_levels(zbuild, levels):
    """For each known level: inside a cluster band (zone), within one
    cluster width of a band edge (near), or absent; nearest band included."""
    atr = zbuild["atr"]
    width = zbuild["cluster_width"]
    all_zones = zbuild["sup_all"] + zbuild["res_all"]
    out = {}
    for lv in levels:
        best = None
        for z in all_zones:
            if z["lo"] <= lv <= z["hi"]:
                d = 0.0
            elif lv < z["lo"]:
                d = z["lo"] - lv
            else:
                d = lv - z["hi"]
            if best is None or d < best[0]:
                best = (d, z)
        d, z = best
        status = "zone" if d == 0 else ("near" if d <= width else "absent")
        out[str(lv)] = {"status": status,
                        "nearest_band": [round(z["lo"], 2), round(z["hi"], 2)],
                        "distance": round(d, 2),
                        "distance_atr": round(d / atr, 2),
                        "touches": z["touches"]}
    return out


def part2b(ticker, levels):
    latest = os.path.join(DATA, f"{ticker}_latest.csv")
    bars_1y = load(ticker, f"{ticker}_latest.csv") \
        if os.path.exists(latest) else load(ticker)[-250:]
    bars_2y = load(ticker)
    bars_full = load(ticker, f"{ticker}_5y.csv")
    weekly = resample_weekly(bars_full)
    res = {"levels": levels, "windows": {}}

    def kept(z):
        f = lambda zs: [{"lo": round(x["lo"], 2), "hi": round(x["hi"], 2),
                         "touches": x["touches"],
                         "last_touch": x["last_touch"]} for x in zs]
        return f(z["support"]), f(z["resistance"])

    for name, bars in (("1y", bars_1y), ("2y", bars_2y),
                       ("full_daily", bars_full)):
        z = zones_at_end(bars)
        sup, resis = kept(z)
        res["windows"][name] = {
            "bars": len(bars), "span": [bars[0]["date"], bars[-1]["date"]],
            "atr": round(z["atr"], 2),
            "n_clusters": len(z["sup_all"]) + len(z["res_all"]),
            "support_kept": sup, "resistance_kept": resis,
            "scores": score_levels(z, levels)}
    zw = zones_at_end(weekly)
    sup, resis = kept(zw)
    res["windows"]["weekly_full"] = {
        "bars": len(weekly), "span": [weekly[0]["date"], weekly[-1]["date"]],
        "atr_weekly": round(zw["atr"], 2),
        "n_clusters": len(zw["sup_all"]) + len(zw["res_all"]),
        "support_kept": sup, "resistance_kept": resis,
        "scores": score_levels(zw, levels)}
    return res


def part2c(ticker, bars, sessions=120):
    """Congestion prototype: densest contiguous band of width 1.0xATR
    (bins of 0.25xATR) by close count over the trailing `sessions`."""
    import math
    tail = bars[-sessions:]
    atrs = atr_series(bars)
    atr = atrs[len(bars) - 1]
    closes = [b["close"] for b in tail]
    lo = min(closes)
    binw = 0.25 * atr
    nbins = int(math.ceil((max(closes) - lo) / binw)) + 1
    counts = [0] * nbins
    for c in closes:
        counts[int((c - lo) / binw)] += 1
    width_bins = 4  # 1.0 x ATR
    cand = sorted(((sum(counts[s:s + width_bins]), s)
                   for s in range(0, nbins - width_bins + 1)), reverse=True)
    bands, used = [], []
    for cnt, s in cand:
        band_lo = lo + s * binw
        band_hi = band_lo + width_bins * binw
        if any(not (band_hi < u[0] or band_lo > u[1]) for u in used):
            continue
        used.append((band_lo, band_hi))
        bands.append({"lo": round(band_lo, 2), "hi": round(band_hi, 2),
                      "closes_inside": cnt,
                      "share_pct": round(100.0 * cnt / len(closes), 1)})
        if len(bands) == 2:
            break
    return {"as_of": tail[-1]["date"], "sessions": sessions,
            "atr": round(atr, 2), "last_close": round(closes[-1], 2),
            "congestion_bands": bands}


# ------------------------------------------------------------------ main ---

def main():
    results = {"part1_tracked": {}, "part1_daily_reference": {},
               "per_ticker_tracked": {}, "age": {}, "sensitivity": {},
               "part2a": {}, "part2b": {}, "part2c": {}}
    pooled_tr, pooled_tr_exp = [], []
    per_ticker = {}

    for t in TICKERS:
        bars = load(t)
        hf, lf = pivot_flags(bars, 5)
        ev_tr, st_tr = run_walk_tracked(bars, hf, lf, 5, 0.5, window=252)
        ev_ex, _ = run_walk_tracked(bars, hf, lf, 5, 0.5, window=None)
        ev_d = run_walk_daily(bars, hf, lf, 5, 0.5, window=252)
        for e in ev_tr + ev_ex + ev_d:
            e["ticker"] = t
        pooled_tr.extend(ev_tr)
        pooled_tr_exp.extend(ev_ex)
        s_tr = summarize(ev_tr)
        s_d = summarize(ev_d)
        per_ticker[t] = {"tracked": s_tr,
                         "daily_real_rate": s_d["real"]["rate"],
                         "daily_real_events": s_d["real"]["events"],
                         "tracked_stats": st_tr,
                         "bars": len(bars),
                         "span": [bars[0]["date"], bars[-1]["date"]]}
        f = lambda x: None if x is None else round(x, 3)
        print(f"{t}: tracked real {s_tr['real']['events']} ev "
              f"{f(s_tr['real']['rate'])} | placebo "
              f"{s_tr['placebo']['events']} ev {f(s_tr['placebo']['rate'])} "
              f"| daily-ref real {s_d['real']['events']} ev "
              f"{f(s_d['real']['rate'])}")

    results["part1_tracked"] = {"pooled": summarize(pooled_tr),
                                "n_events": len(pooled_tr)}
    results["per_ticker_tracked"] = per_ticker
    daily_all = []
    for t in TICKERS:
        pass  # daily pooled recomputed below from per-ticker is lossy; rerun:
    pooled_daily = []
    for t in TICKERS:
        bars = load(t)
        hf, lf = pivot_flags(bars, 5)
        pooled_daily.extend(run_walk_daily(bars, hf, lf, 5, 0.5, window=252))
    results["part1_daily_reference"] = summarize(pooled_daily)
    results["age"] = {
        "trailing252": bucketize(pooled_tr),
        "expanding": bucketize(pooled_tr_exp),
        "expanding_pooled": summarize(pooled_tr_exp)}
    lags = [e["lag"] for e in pooled_tr if e["kind"] == "placebo"]
    lags_r = [e["lag"] for e in pooled_tr if e["kind"] == "real"]
    if lags:
        results["part1_tracked"]["placebo_lag_mean"] = \
            round(sum(lags) / len(lags), 1)
    if lags_r:
        results["part1_tracked"]["real_lag_mean"] = \
            round(sum(lags_r) / len(lags_r), 1)

    for label, (cf, w) in {"cluster_0.35": (0.35, 5),
                           "cluster_0.75": (0.75, 5),
                           "fractal_3": (0.5, 3),
                           "fractal_8": (0.5, 8)}.items():
        evs = []
        for t in TICKERS:
            bars = load(t)
            hf, lf = pivot_flags(bars, w)
            ev, _ = run_walk_tracked(bars, hf, lf, w, cf, window=252)
            evs.extend(ev)
        results["sensitivity"][label] = summarize(evs)
        s = results["sensitivity"][label]
        f = lambda x: None if x is None else round(x, 3)
        print(f"{label}: real {s['real']['events']} {f(s['real']['rate'])}"
              f" | placebo {s['placebo']['events']} "
              f"{f(s['placebo']['rate'])}")

    for t in ("IREN", "QQQ"):
        results["part2a"][t] = part2a(t, load(t, f"{t}_latest.csv"))
    results["part2b"]["IREN"] = part2b(
        "IREN", [17.16, 15.23, 23.34, 24.50, 27.59, 30.68])
    results["part2b"]["QQQ"] = part2b("QQQ", [608, 647.05, 658.21, 662.41])
    for t in ("IREN", "QQQ"):
        results["part2c"][t] = part2c(t, load(t))

    out = os.path.join(HERE, "zones_validation_results.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=1)
    print(f"\nwrote {out}")
    print("TRACKED POOLED:", json.dumps(results["part1_tracked"], indent=1))
    print("DAILY REF:", json.dumps(results["part1_daily_reference"],
                                   indent=1))
    print("AGE:", json.dumps(results["age"], indent=1))


if __name__ == "__main__":
    main()
