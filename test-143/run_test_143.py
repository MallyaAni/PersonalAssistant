#!/usr/bin/env python3
"""Test #143 scoring — ONE run per registration ../test-143-registration.md.
Grade letters were committed (ce0953b5) before this script existed.
Validation first: reproduce Test #141 headline from frozen letters;
abort if it does not match (machinery check, known numbers).
"""
import csv, json, math, os, sys
import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
MEMORY = {"MU", "SNDK", "STX", "WDC"}
H = 20

px = pd.read_csv(os.path.join(FILES, "grade-bucket-live-prices.csv"),
                 index_col=0, parse_dates=True)
cal = px.index[px["SPY"].notna()]
pos = {d: i for i, d in enumerate(cal)}
hist = json.load(open(os.path.join(FILES, "grades_completed_history_deepseek.json")))
letters_doc = json.load(open(os.path.join(REPO, "test-143", "grade-letters.json")))
resets, universe = hist["resets"], hist["universe"]
assert resets == letters_doc["resets"] and universe == letters_doc["scoring_universe"]


def fwd(t, i):
    p0, p1 = px.at[cal[i], t], px.at[cal[i + H], t]
    if pd.isna(p0) or pd.isna(p1) or p0 <= 0:
        return None
    return float(p1 / p0 - 1.0)


# ---- machinery validation: reproduce #141 (frozen letters, vs SPY) ----
rows141 = []
for ri, r in enumerate(resets):
    d = pd.Timestamp(r)
    if d not in pos or pos[d] + H >= len(cal):
        continue
    spy = fwd("SPY", pos[d])
    for t in universe:
        g = hist["grades"]["C5-V3"].get(t, [None] * len(resets))[ri]
        ret = fwd(t, pos[d]) if g in ("A+", "A", "B", "C") else None
        if ret is not None:
            rows141.append((g, ret - spy))
chk = {b: (len([1 for g, _ in rows141 if g == b]),
           float(np.mean([x for g, x in rows141 if g == b])))
       for b in ("A+", "A", "B", "C")}
expected = {"A+": (150, 0.0491), "A": (219, 0.0117),
            "B": (623, 0.0214), "C": (1753, 0.0227)}
for b, (n, m) in expected.items():
    assert chk[b][0] == n and abs(chk[b][1] - m) < 0.0006, (b, chk[b])
print("validation: #141 reproduced", {b: (n, round(m, 4)) for b, (n, m) in chk.items()})

# ---- Test #143 rows ----
def build_rows(shift=0):
    rows, used, excluded, skipped = [], [], [], 0
    for ri, r in enumerate(resets):
        d = pd.Timestamp(r)
        i = pos.get(d, -1) + shift
        if i < 0 or i + H >= len(cal):
            excluded.append(r); continue
        qqq = fwd("QQQ", i)
        raw = []
        for t in universe:
            if t in MEMORY:
                continue
            g = letters_doc["letters"][t][ri]
            if g not in ("A+", "A", "B", "C"):
                continue
            ret = fwd(t, i)
            if ret is None:
                skipped += 1; continue
            raw.append({"reset": r, "start": str(cal[i].date()),
                        "end": str(cal[i + H].date()), "ticker": t,
                        "grade": g, "ret": ret, "qqq_ret": qqq})
        if not raw:
            excluded.append(r); continue
        board = float(np.mean([x["ret"] for x in raw]))
        for x in raw:
            x["board_mean"] = board
            x["board_rel"] = x["ret"] - board
            x["excess_qqq"] = x["ret"] - qqq
        rows += raw; used.append(r)
    return rows, used, excluded, skipped


def primary(rows, cost=0.001):
    spreads, aa_means = [], []
    for r in sorted({x["reset"] for x in rows}):
        aa = [x["board_rel"] for x in rows if x["reset"] == r and x["grade"] in ("A+", "A")]
        bc = [x["board_rel"] for x in rows if x["reset"] == r and x["grade"] in ("B", "C")]
        if aa and bc:
            spreads.append(float(np.mean(aa) - np.mean(bc) - cost))
            aa_means.append(float(np.mean(aa)))
    s = np.array(spreads)
    t = float(s.mean() / (s.std(ddof=1) / math.sqrt(len(s)))) if len(s) > 1 else None
    return {"n_resets": len(s), "mean_spread_net": float(s.mean()),
            "median_spread": float(np.median(s)), "t": t,
            "win_rate_resets": float((s > 0).mean()),
            "aa_board_rel_mean_per_reset": float(np.mean(aa_means)),
            "spreads": [float(x) for x in s]}


rows, used, excluded, skipped = build_rows()
prim = primary(rows)
stress = primary(rows, cost=0.0025)
half = len(used) // 2
first = primary([x for x in rows if x["reset"] in used[:half]])
second = primary([x for x in rows if x["reset"] in used[half:]])
shift_m = primary(build_rows(-5)[0])
shift_p = primary(build_rows(+5)[0])

# label shuffle within reset
rng = np.random.default_rng(143)
by_reset = {r: [x for x in rows if x["reset"] == r] for r in used}
shuffle_means = []
for _ in range(1000):
    sp = []
    for r, xs in by_reset.items():
        grades = rng.permutation([x["grade"] for x in xs])
        aa = [x["board_rel"] for x, g in zip(xs, grades) if g in ("A+", "A")]
        bc = [x["board_rel"] for x, g in zip(xs, grades) if g in ("B", "C")]
        if aa and bc:
            sp.append(np.mean(aa) - np.mean(bc) - 0.001)
    shuffle_means.append(float(np.mean(sp)))
pct = float((np.array(shuffle_means) < prim["mean_spread_net"]).mean())

# buckets + QQQ baseline
buckets = {}
for b in ("A+", "A", "B", "C", "A/A+", "B/C", "ALL"):
    sel = [x for x in rows if b == "ALL" or x["grade"] == b
           or (b == "A/A+" and x["grade"] in ("A+", "A"))
           or (b == "B/C" and x["grade"] in ("B", "C"))]
    buckets[b] = {"n_rows": len(sel),
                  "n_resets": len({x["reset"] for x in sel}),
                  "board_rel_mean": float(np.mean([x["board_rel"] for x in sel])),
                  "board_rel_median": float(np.median([x["board_rel"] for x in sel])),
                  "excess_qqq_mean": float(np.mean([x["excess_qqq"] for x in sel])),
                  "ret_mean": float(np.mean([x["ret"] for x in sel]))}

# regime / vol splits (per reset)
regime, vol = {}, {}
trail = {}
for r in used:
    i = pos[pd.Timestamp(r)]
    q = px["QQQ"].reindex(cal).values.astype(float)
    trail[r] = float(np.log(q[i - 19:i + 1] / q[i - 20:i]).std()) if i >= 20 else np.nan
med_vol = float(np.nanmedian(list(trail.values())))
for name, pred in [("qqq_fwd_up", lambda r: fwd("QQQ", pos[pd.Timestamp(r)]) > 0),
                   ("qqq_fwd_down", lambda r: fwd("QQQ", pos[pd.Timestamp(r)]) <= 0)]:
    sel = [x for x in rows if pred(x["reset"])]
    regime[name] = primary(sel) if sel else None
for name, pred in [("vol_low", lambda r: trail[r] <= med_vol),
                   ("vol_high", lambda r: trail[r] > med_vol)]:
    sel = [x for x in rows if pred(x["reset"])]
    vol[name] = primary(sel) if sel else None
for d in (regime, vol):
    for v in d.values():
        if v: v.pop("spreads", None)

bar = {
    "i_primary_pos_t2": bool(prim["mean_spread_net"] > 0 and prim["t"] >= 2.0),
    "ii_both_halves_pos": bool(first["mean_spread_net"] > 0 and second["mean_spread_net"] > 0),
    "iii_beats_shifts": bool(prim["mean_spread_net"] > shift_m["mean_spread_net"]
                             and prim["mean_spread_net"] > shift_p["mean_spread_net"]),
    "iv_aa_beats_board": bool(buckets["A/A+"]["board_rel_mean"] > 0),
    "v_stress_sign": bool(stress["mean_spread_net"] > 0),
}
verdict = "PASS" if all(bar.values()) else "FAIL"
mono = [buckets[b]["board_rel_mean"] for b in ("A+", "A", "B", "C")]

out = {"test": 143, "verdict": verdict, "bar": bar,
       "resets_used": used, "resets_excluded": excluded,
       "rows": len(rows), "skipped_missing_price": skipped,
       "memory_removed": sorted(MEMORY),
       "primary_net_0.10pct": prim, "stress_0.25pct": {k: v for k, v in stress.items() if k != "spreads"},
       "first_half": {k: v for k, v in first.items() if k != "spreads"},
       "second_half": {k: v for k, v in second.items() if k != "spreads"},
       "shift_minus5": {k: v for k, v in shift_m.items() if k != "spreads"},
       "shift_plus5": {k: v for k, v in shift_p.items() if k != "spreads"},
       "label_shuffle_percentile": pct,
       "buckets": buckets, "monotonic_Aplus_A_B_C": bool(mono == sorted(mono, reverse=True)),
       "regime": regime, "vol": vol,
       "validation_141": {b: {"n": n, "mean_excess_spy": m} for b, (n, m) in chk.items()}}
json.dump(out, open(os.path.join(REPO, "test-143", "results.json"), "w"), indent=1)
with open(os.path.join(REPO, "test-143", "rows.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["reset", "start", "end", "ticker", "grade",
                                      "ret", "board_mean", "board_rel",
                                      "qqq_ret", "excess_qqq"])
    w.writeheader()
    for x in rows:
        w.writerow({k: x[k] for k in w.fieldnames})
print(json.dumps({k: out[k] for k in ("verdict", "bar", "rows",
      "skipped_missing_price", "label_shuffle_percentile",
      "monotonic_Aplus_A_B_C")}, indent=1))
print("primary", {k: prim[k] for k in prim if k != "spreads"})
print("buckets", {b: (v["n_rows"], round(v["board_rel_mean"], 4)) for b, v in buckets.items()})
print("halves", round(first["mean_spread_net"], 4), round(second["mean_spread_net"], 4),
      "shifts", round(shift_m["mean_spread_net"], 4), round(shift_p["mean_spread_net"], 4),
      "stress", round(stress["mean_spread_net"], 4))
print("regime", {k: (v["n_resets"], round(v["mean_spread_net"], 4)) for k, v in regime.items()})
print("vol", {k: (v["n_resets"], round(v["mean_spread_net"], 4)) for k, v in vol.items()})
