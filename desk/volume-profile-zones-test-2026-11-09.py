#!/usr/bin/env python3
"""Test #40 — volume-profile shelves vs the same placebo bar (2026-11-09).

Pre-registered in experiment-register.md BEFORE the builder was written
(third and final zones construction, per Ani's 2026-11-09 decision on
the #39 verdict: demote zones, rebuild, re-test — and on the #39 FAIL,
one last attempt with a genuinely different information source).

PROTOCOL: the zones-validation tracked-band walk, verbatim. The reaction
function (_reaction), the summary/age-bucket helpers and the walk's
tracking, entry, re-arm, expiry and placebo machinery are taken from
zones-validation-2026-11-09.py unchanged (_reaction/summarize/bucketize
are imported from that file; run_walk_tracked_vp below is the #39
script's run_walk_tracked_v2 with ONLY the zone-builder call swapped,
plus one additive change: each tracked band carries its source shelf's
strength, and each event records it, for the registered strength-
tercile report). Constants identical: WARMUP 252, FWD 5, TRACK_MAX 60.

THE ONE CHANGE vs #39: bands are built by build_zones_vp.build_zones_vp
— volume-profile shelves (trailing 252 sessions of daily bars; volume
distributed across 0.25xATR(14) bins by low-high overlap fraction; shelf
= maximal contiguous run of bins each >= 1.5x the median traded-bin
volume; v2 keep rule). Daily-bar approximation: volume is smeared
uniformly across each session's range; true intraday volume-at-price
is not available historically.

BAR (unchanged): pooled tracked REAL reaction rate beats PLACEBO by
>= +10pp AND real > placebo in a majority of tickers with >= 3 events
on both arms.

PRE-AGREED CONSEQUENCE: FAIL = the zones line closes (context-only
permanently, absent a new instruction from Ani). PASS = verdict to Ani
first; no automatic re-integration either way.
"""
import importlib.util
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

spec = importlib.util.spec_from_file_location(
    "zv", os.path.join(HERE, "zones-validation-2026-11-09.py"))
zv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zv)

spec2 = importlib.util.spec_from_file_location(
    "bvp", os.path.join(HERE, "build_zones_vp.py"))
bvp = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(bvp)

_reaction = zv._reaction
summarize = zv.summarize
bucketize = zv.bucketize

TICKERS = bvp.TICKERS
WARMUP = 252          # bars before the first knowledge date (verbatim)
FWD = 5               # reaction window (verbatim)
TRACK_MAX = 60        # sessions a tracked band stays live (verbatim)
END_DATE = "2026-11-06"


def overlaps(a_lo, a_hi, b_lo, b_hi):
    return a_lo <= b_hi and b_lo <= a_hi


def run_walk_tracked_vp(bars, hf, lf):
    """zones-v2-retest-2026-11-09.py's run_walk_tracked_v2, verbatim
    except the build call (build_zones_v2 -> build_zones_vp) and the
    additive strength field carried from source shelf to event."""
    n = len(bars)
    atrs = bvp.atr_series(bars)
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
                                    "age_sessions": band["age"],
                                    "strength": band.get("strength")})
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
        z = bvp.build_zones_vp(bars, t, atrs, hf, lf)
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
                        "age": age, "strength": src["strength"]}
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
                                  "age": age, "strength": src["strength"]}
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


def strength_terciles(events):
    """Registered secondary report: pooled events split by source-shelf
    volume multiple; cut points from the pooled REAL events' strengths,
    applied to both arms (placebo inherits its source shelf's strength)."""
    rs = sorted(e["strength"] for e in events
                if e["kind"] == "real" and e.get("strength") is not None)
    if len(rs) < 3:
        return {"cuts": None}
    c1 = rs[len(rs) // 3]
    c2 = rs[(2 * len(rs)) // 3]

    def bk(s):
        if s is None:
            return "unknown"
        if s < c1:
            return "T1 (weakest)"
        if s < c2:
            return "T2"
        return "T3 (strongest)"

    out = {"cuts": [round(c1, 3), round(c2, 3)], "arms": {}}
    for kind in ("real", "placebo"):
        out["arms"][kind] = {}
        for name in ("T1 (weakest)", "T2", "T3 (strongest)"):
            sub = [e for e in events if e["kind"] == kind
                   and bk(e.get("strength")) == name]
            succ = sum(1 for e in sub if e["outcome"] == "success")
            out["arms"][kind][name] = {
                "events": len(sub), "success": succ,
                "rate": (succ / len(sub)) if sub else None}
    return out


def side_split(events):
    out = {}
    for kind in ("real", "placebo"):
        out[kind] = {}
        for side in ("support", "resistance"):
            sub = [e for e in events if e["kind"] == kind
                   and e["side"] == side]
            succ = sum(1 for e in sub if e["outcome"] == "success")
            out[kind][side] = {"events": len(sub), "success": succ,
                               "rate": (succ / len(sub)) if sub else None}
    return out


def main():
    results = {"test": 40, "date": "2026-11-09",
               "construction": "zones v3 volume-profile shelves "
                               "(build_zones_vp.py): trailing 252 "
                               "sessions, volume distributed across "
                               "0.25xATR(14) bins by low-high overlap "
                               "fraction (daily-bar approximation), "
                               "shelf = contiguous bins each >= 1.5x "
                               "median traded-bin volume, v2 keep rule",
               "protocol": "zones-validation tracked-band walk verbatim "
                           "(via the #39 script's pattern); bars "
                           "through 2026-11-06; WARMUP 252, FWD 5, "
                           "TRACK_MAX 60",
               "per_ticker": {}, "events": []}
    pooled = []
    for t in TICKERS:
        bars = [b for b in bvp.load_csv(t) if b["date"] <= END_DATE]
        hf, lf = bvp.pivot_flags(bars, 5)
        ev, st = run_walk_tracked_vp(bars, hf, lf)
        for e in ev:
            e["ticker"] = t
        pooled.extend(ev)
        results["per_ticker"][t] = {"tracked": summarize(ev),
                                    "tracked_stats": st,
                                    "bars": len(bars),
                                    "span": [bars[0]["date"], bars[-1]["date"]]}
        s = summarize(ev)
        f = lambda x: None if x is None else round(x, 3)
        print(f"{t}: tracked real {s['real']['events']} ev {f(s['real']['rate'])}"
              f" | placebo {s['placebo']['events']} ev {f(s['placebo']['rate'])}")

    pooled_s = summarize(pooled)
    r, p = pooled_s["real"], pooled_s["placebo"]
    edge = None
    se = None
    if r["rate"] is not None and p["rate"] is not None:
        edge = r["rate"] - p["rate"]
        se = math.sqrt(r["rate"] * (1 - r["rate"]) / r["events"]
                       + p["rate"] * (1 - p["rate"]) / p["events"])
    qualifying = []
    wins = 0
    for t, d in results["per_ticker"].items():
        tr = d["tracked"]
        if tr["real"]["events"] >= 3 and tr["placebo"]["events"] >= 3:
            qualifying.append(t)
            if tr["real"]["rate"] > tr["placebo"]["rate"]:
                wins += 1
    results["pooled"] = pooled_s
    results["edge_pp"] = None if edge is None else round(100 * edge, 1)
    results["edge_se_pp"] = None if se is None else round(100 * se, 1)
    results["majority"] = {"qualifying_tickers": qualifying,
                           "real_beats_placebo": wins,
                           "of": len(qualifying),
                           "majority_met": wins > len(qualifying) / 2}
    results["bar"] = {"edge_bar_pp": 10.0,
                      "edge_met": edge is not None and edge >= 0.10,
                      "majority_met": results["majority"]["majority_met"]}
    results["bar"]["passed"] = (results["bar"]["edge_met"]
                                and results["bar"]["majority_met"])
    results["age"] = bucketize(pooled)
    results["strength_terciles"] = strength_terciles(pooled)
    results["side_split"] = side_split(pooled)
    results["events"] = pooled

    out = os.path.join(HERE, "zones_vp_retest_results.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=1)
    print(f"\nwrote {out}")
    print("POOLED:", json.dumps(pooled_s, indent=1))
    print(f"EDGE: {results['edge_pp']}pp (SE {results['edge_se_pp']}pp) "
          f"| majority {wins}/{len(qualifying)} "
          f"| BAR PASSED: {results['bar']['passed']}")
    print("AGE:", json.dumps(results["age"], indent=1))
    print("STRENGTH:", json.dumps(results["strength_terciles"], indent=1))
    print("SIDE:", json.dumps(results["side_split"], indent=1))


if __name__ == "__main__":
    main()
