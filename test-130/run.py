#!/usr/bin/env python3
"""Test #130: congestion (time-at-price) zones vs swing-low zones.
Registered 2026-12-17 in ../test-130-registration.md BEFORE running.
No live levels/dashboard/desk touched."""
import bisect, json, math, os, statistics, time, urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
ZONES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/zones_trendlines.json"

board = sorted(json.load(open(ZONES))["tickers"].keys())
UNIVERSE = [t for t in board if t != "VIX"]

def fetch(t):
    path = os.path.join(CACHE, f"{t}.json")
    if os.path.exists(path):
        return json.load(open(path))
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range=10y&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    res = data["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    bars = []
    for i, ts in enumerate(res["timestamp"]):
        if q["close"][i] is None or q["low"][i] is None or q["high"][i] is None:
            continue
        bars.append([datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat(),
                     q["open"][i], q["high"][i], q["low"][i], q["close"][i]])
    json.dump(bars, open(path, "w"))
    time.sleep(0.15)
    return bars

# bars: [date, open, high, low, close]
def atr_series(bars):
    out = [None] * len(bars)
    trs = [None]
    for i in range(1, len(bars)):
        h, l, pc = bars[i][2], bars[i][3], bars[i-1][4]
        trs.append(max(h-l, abs(h-pc), abs(l-pc)))
    for i in range(14, len(bars)):
        out[i] = sum(trs[i-13:i+1]) / 14.0
    return out

def pivot_lows(bars, w=5):
    L = [b[3] for b in bars]
    return [i for i in range(w, len(bars)-w)
            if all(L[i] <= L[j] for j in range(i-w, i+w+1))]

def control_support(bars, pivs, k, atr):
    """Live construction: greedy seed clustering of confirmed swing lows
    (i+5<=k) within 0.5*ATR; single-member widened +-0.25*ATR;
    first support = cluster hi<close with largest hi."""
    width = 0.5 * atr
    close = bars[k][4]
    clusters = []          # [seed, lo, hi, n]
    seeds_sorted = []      # (seed, cluster_idx)
    for i in pivs:
        if i + 5 > k:
            break
        p = bars[i][3]
        lo_i = bisect.bisect_left(seeds_sorted, (p - width, -1))
        hi_i = bisect.bisect_right(seeds_sorted, (p + width, 10**9))
        cand = [idx for _, idx in seeds_sorted[lo_i:hi_i]]
        if cand:
            c = clusters[min(cand)]   # first-created matching cluster
            c[1] = min(c[1], p); c[2] = max(c[2], p); c[3] += 1
        else:
            bisect.insort(seeds_sorted, (p, len(clusters)))
            clusters.append([p, p, p, 1])
    best = None
    for seed, lo, hi, n in clusters:
        if n == 1:
            lo -= 0.25 * atr; hi += 0.25 * atr
        if hi < close and (best is None or hi > best[1]):
            best = (lo, hi)
    return best  # (lo, hi) or None

def congestion_band(bars, k, atr, bin_frac=0.5, thresh=8):
    w = bin_frac * atr
    close = bars[k][4]
    counts = {}
    for i in range(k-59, k+1):
        lo, hi = bars[i][3], bars[i][2]
        m0, m1 = math.floor(lo / w), math.floor(hi / w)
        for m in range(m0, m1+1):
            counts[m] = counts.get(m, 0) + 1
    best = None
    for m, c in counts.items():
        top = (m + 1) * w
        if c >= thresh and top <= close and top >= 0.85 * close:
            if best is None or top > best[1]:
                best = (m * w, top, c)
    return best  # (lo, hi, sessions) or None

def outcome(bars, k, lo, hi):
    """entry in k+1..k+20 (low<=hi); classify closes e..e+5."""
    for e in range(k+1, k+21):
        if bars[e][3] <= hi:
            for j in range(e, e+6):
                c = bars[j][4]
                if c > hi:
                    return "hold"
                if c < 0.98 * lo:
                    return "break"
            return "unresolved"
    return "no_entry"

def arm_stats(events, arm):
    outs = [e[arm]["outcome"] for e in events]
    entered = [o for o in outs if o != "no_entry"]
    n, ne = len(events), len(entered)
    def pct(x, d): return round(100 * x / d, 2) if d else None
    return {
        "events": n, "entries": ne, "entry_rate_pct": pct(ne, n),
        "holds": entered.count("hold"), "breaks": entered.count("break"),
        "unresolved": entered.count("unresolved"),
        "hold_rate_pct": pct(entered.count("hold"), ne),
        "break_rate_pct": pct(entered.count("break"), ne),
        "unconditional_hold_pct": pct(entered.count("hold"), n),
        "median_distance_pct": round(100 * statistics.median(
            [e[arm]["distance"] for e in events]), 2) if n else None,
    }

def run_variant(data, bin_frac=0.5, thresh=8, suppress=True):
    events = []
    for t, d in data.items():
        bars, atrs = d["bars"], d["atrs"]
        last_event = -10**9
        for k in d["eval_idx"]:
            if suppress and k - last_event <= 20:
                continue
            ctrl = d["control"][k]
            if ctrl is None:
                continue
            close, atr = bars[k][4], atrs[k]
            if (close - ctrl[1]) / close <= 0.10:
                continue
            cong = congestion_band(bars, k, atr, bin_frac, thresh)
            if cong is None:
                continue
            last_event = k
            arms = {
                "congestion": (cong[0], cong[1]),
                "control": ctrl,
                "dumb_m10": (0.90*close - 0.5*atr, 0.90*close),
                "dumb_20dlow": (min(b[3] for b in bars[k-19:k+1]) - 0.5*atr,
                                min(b[3] for b in bars[k-19:k+1])),
            }
            ev = {"ticker": t, "date": bars[k][0], "close": round(close, 2)}
            for name, (lo, hi) in arms.items():
                ev[name] = {"lo": round(lo, 2), "hi": round(hi, 2),
                            "distance": (close - hi) / close,
                            "outcome": outcome(bars, k, lo, hi)}
            ev["congestion"]["sessions_in_bin"] = cong[2]
            fwd_closes = [bars[j][4] for j in range(k+1, k+21)]
            fell5 = min(fwd_closes) <= 0.95 * close
            ev["false_air"] = bool(fell5 and min(fwd_closes) >= cong[0])
            ev["false_air_strict"] = bool(fell5 and min(fwd_closes) > cong[1])
            ev["fell5"] = bool(fell5)
            events.append(ev)
    return events

def summarize(events):
    arms = {a: arm_stats(events, a)
            for a in ("congestion", "control", "dumb_m10", "dumb_20dlow")}
    n = len(events)
    by_year, tickers = {}, set()
    for e in events:
        by_year[e["date"][:4]] = by_year.get(e["date"][:4], 0) + 1
        tickers.add(e["ticker"])
    ev_sorted = sorted(events, key=lambda e: e["date"])
    half = n // 2
    halves = []
    for part in (ev_sorted[:half], ev_sorted[half:]):
        c, s = arm_stats(part, "congestion"), arm_stats(part, "control")
        halves.append({
            "n": len(part),
            "dates": [part[0]["date"], part[-1]["date"]] if part else [],
            "cong_hold_pct": c["hold_rate_pct"], "ctrl_hold_pct": s["hold_rate_pct"],
            "spread_pp": (round(c["hold_rate_pct"] - s["hold_rate_pct"], 2)
                          if c["hold_rate_pct"] is not None and s["hold_rate_pct"] is not None else None)})
    return {
        "n_events": n, "arms": arms, "by_year": by_year,
        "tickers_with_events": len(tickers), "halves": halves,
        "false_air_pct": round(100*sum(e["false_air"] for e in events)/n, 2) if n else None,
        "false_air_strict_pct": round(100*sum(e["false_air_strict"] for e in events)/n, 2) if n else None,
        "fell5_pct": round(100*sum(e["fell5"] for e in events)/n, 2) if n else None,
    }

def main():
    data, failures, spans = {}, [], {}
    for t in UNIVERSE:
        try:
            bars = fetch(t)
        except Exception as ex:
            failures.append({"ticker": t, "error": str(ex)[:200]})
            continue
        if len(bars) < 300:
            spans[t] = {"bars": len(bars), "span": [bars[0][0], bars[-1][0]] if bars else []}
            # still usable for late dates if eval idx exist; keep if possible
        atrs = atr_series(bars)
        pivs = pivot_lows(bars)
        start = next((i for i, b in enumerate(bars) if b[0] >= "2023-01-01"), None)
        eval_idx = []
        if start is not None:
            eval_idx = [k for k in range(start, len(bars)-25, 5)
                        if k >= 260 and atrs[k]]
        control = {k: control_support(bars, pivs, k, atrs[k]) for k in eval_idx}
        data[t] = {"bars": bars, "atrs": atrs, "pivs": pivs,
                   "eval_idx": eval_idx, "control": control}
    print(f"tickers loaded {len(data)}/{len(UNIVERSE)}, failures {failures}")

    # Reproduction check: SNDK 2026-12-16
    d = data["SNDK"]; bars = d["bars"]
    k = next(i for i, b in enumerate(bars) if b[0] == "2026-12-16")
    ctrl = control_support(bars, d["pivs"], k, d["atrs"][k])
    cong = congestion_band(bars, k, d["atrs"][k])
    sndk = {"date": bars[k][0], "close": bars[k][4], "atr14": round(d["atrs"][k], 2),
            "control_support": [round(ctrl[0], 2), round(ctrl[1], 2)],
            "control_distance_pct": round(100*(bars[k][4]-ctrl[1])/bars[k][4], 2),
            "live_zone": [64.62, 69.82], "live_close": 92.01,
            "congestion_band": [round(cong[0], 2), round(cong[1], 2)] if cong else None,
            "congestion_sessions": cong[2] if cong else None,
            "congestion_distance_pct": round(100*(bars[k][4]-cong[1])/bars[k][4], 2) if cong else None}
    sndk["gap_reproduced"] = bool(ctrl and sndk["control_distance_pct"] > 10 and cong)
    print("SNDK check:", json.dumps(sndk))

    events = run_variant(data)
    primary = summarize(events)
    print(json.dumps(primary, indent=1))

    sens = {}
    for name, kw in [("bin_0.35atr", dict(bin_frac=0.35)),
                     ("bin_0.75atr", dict(bin_frac=0.75)),
                     ("thresh_5", dict(thresh=5)),
                     ("thresh_12", dict(thresh=12)),
                     ("overlapping", dict(suppress=False))]:
        ev = run_variant(data, **kw)
        s = summarize(ev)
        sens[name] = {"n_events": s["n_events"],
                      "congestion": s["arms"]["congestion"],
                      "control": s["arms"]["control"],
                      "false_air_pct": s["false_air_pct"]}
        print(name, s["n_events"],
              "cong hold", s["arms"]["congestion"]["hold_rate_pct"],
              "ctrl hold", s["arms"]["control"]["hold_rate_pct"])

    a = primary["arms"]
    bars_check = {
        "1_n": {"events": primary["n_events"],
                "cong_entries": a["congestion"]["entries"],
                "ctrl_entries": a["control"]["entries"],
                "pass": primary["n_events"] >= 100 and a["congestion"]["entries"] >= 100
                        and a["control"]["entries"] >= 100},
        "2_hold_plus5pp": {"cong": a["congestion"]["hold_rate_pct"],
                           "ctrl": a["control"]["hold_rate_pct"],
                           "spread_pp": round(a["congestion"]["hold_rate_pct"]
                                              - a["control"]["hold_rate_pct"], 2),
                           "pass": a["congestion"]["hold_rate_pct"]
                                   >= a["control"]["hold_rate_pct"] + 5},
        "3_break_no_worse": {"cong": a["congestion"]["break_rate_pct"],
                             "ctrl": a["control"]["break_rate_pct"],
                             "pass": a["congestion"]["break_rate_pct"]
                                     <= a["control"]["break_rate_pct"]},
        "4_distance_5pp_nearer": {"cong_median_pct": a["congestion"]["median_distance_pct"],
                                  "ctrl_median_pct": a["control"]["median_distance_pct"],
                                  "pass": a["congestion"]["median_distance_pct"]
                                          <= a["control"]["median_distance_pct"] - 5},
        "5_beat_dumb": {"cong": a["congestion"]["hold_rate_pct"],
                        "dumb_m10": a["dumb_m10"]["hold_rate_pct"],
                        "dumb_20dlow": a["dumb_20dlow"]["hold_rate_pct"],
                        "pass": a["congestion"]["hold_rate_pct"] > a["dumb_m10"]["hold_rate_pct"]
                                and a["congestion"]["hold_rate_pct"] > a["dumb_20dlow"]["hold_rate_pct"]},
        "6_halves_positive": {"halves": primary["halves"],
                              "pass": all(h["spread_pp"] is not None and h["spread_pp"] > 0
                                          for h in primary["halves"])},
    }
    verdict = "PASS" if all(v["pass"] for v in bars_check.values()) and sndk["gap_reproduced"] else "FAIL"
    print("BARS:", json.dumps(bars_check, indent=1))
    print("VERDICT:", verdict)

    out = {"test": 130, "registered": "2026-12-17",
           "universe_board": len(board), "universe_used": len(data),
           "fetch_failures": failures, "short_history": spans,
           "sndk_reproduction": sndk, "primary": primary,
           "sensitivity": sens, "bars": bars_check, "verdict": verdict,
           "events": events}
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1)
    print("wrote results.json")

if __name__ == "__main__":
    main()
