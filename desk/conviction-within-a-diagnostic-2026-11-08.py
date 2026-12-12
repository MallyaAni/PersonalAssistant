#!/usr/bin/env python3
"""
Conviction-within-A diagnostic — does conviction rank forward returns WITHIN
grade A? Is the top-conviction A pick genuinely better than the 2nd and 3rd
A names, or is the top pick luck? Paper only. No trades placed.

Diagnostic, not a new system. Fixed in advance (2026-11-08, approved by Ani):
- Reuse the grading test's replication exactly (H2 equal-weight no-sentiment
  grading, 56-name universe, yfinance prices, EDGAR facts, window
  2022-10-03-2026-11-06, resets every 20 sessions on the anchor 2022-10-03),
  by importing the sizing-rules module, which re-runs the panel build.
- At every reset, list the names grading A, rank by conviction (1 = highest).
  Forward return = fixed 20-session forward excess vs SPY from the reset
  close, regardless of grade changes (tests the ranking, not the holding rule).
- Report rank 1 / 2 / 3 / 4+ pooled: n, mean excess, median, win rate,
  overall AND test-alone (resets >= 2025-01-02). Also: A-count distribution
  per reset, average conviction gap rank1-rank2, Spearman correlation between
  conviction and forward excess across all A name-sessions (overall + test).
- Secondary check: same rank table under H1 (value-3) grades. Both reported,
  neither picked after the fact.

EVIDENCE RULE (Ani, 2026-11-08): trust ONLY the repo's grading logic.
Nothing else the repo says is used as evidence.

VERDICT RULE (fixed in advance): conviction ranks returns within A ONLY if
rank-1 mean excess exceeds rank-2 by at least 1pp AND rank-2 exceeds rank-3
(or rank 1 exceeds the pooled rest by at least 1pp when rank 3 is thin) on
BOTH the overall window AND the test period alone. Otherwise: no reliable
within-A ranking — the top pick is not demonstrably better than other A names,
and H3's edge is the A-vs-B/C ranking, not the top pick.
"""
import sys, json, importlib.util, csv
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, OUT)

# Import the sizing-rules module: re-runs its panel build + S1-S5 and exposes
# every panel/engine as globals (same replication as the grading test).
_spec = importlib.util.spec_from_file_location(
    "sizing_rules", f"{OUT}/sizing-rules-test-2026-11-08.py")
sz = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sz)

T, N = sz.T, sz.N
cal, ADJ = sz.cal, sz.ADJ
SPY_ADJ = sz.SPY_ADJ
G1, C1 = sz.G1, sz.C1
G2, C2 = sz.G2, sz.C2
RESETS = sz.RESETS
ORD = sz.ORD
UNIVERSE = sz.UNIVERSE
start_idx = sz.start_idx

TEST_START = pd.Timestamp("2025-01-02")

def collect(grades, conviction):
    """One row per (reset, A name): rank by conviction within the reset's A set,
    fixed 20-session forward excess vs SPY. Resets with i+20 >= T are excluded
    (incomplete forward window)."""
    rows = []
    ties = 0
    for i in sorted(RESETS):
        if i + 20 >= T:
            continue
        dt = cal[i]
        a_idx = [j for j in range(N) if int(grades[i, j]) >= ORD["A"]]
        if not a_idx:
            rows.append({"reset": dt, "n_A": 0, "ticker": None, "rank": None,
                         "conviction": None, "excess": None})
            continue
        # rank by conviction desc; ticker as deterministic tie-break
        ranked = sorted(a_idx, key=lambda j: (-float(conviction[i, j]), UNIVERSE[j]))
        convs = [float(conviction[i, j]) for j in ranked]
        if len(set(convs)) < len(convs):
            ties += 1
        rs = SPY_ADJ[i + 20] / SPY_ADJ[i] - 1
        for r, j in enumerate(ranked, start=1):
            ret = ADJ[i + 20, j] / ADJ[i, j] - 1
            if np.isfinite(ret) and np.isfinite(rs):
                rows.append({"reset": dt, "n_A": len(a_idx), "ticker": UNIVERSE[j],
                             "rank": r, "conviction": float(conviction[i, j]),
                             "excess": float(ret - rs)})
    return rows, ties

def bucket_stats(rows):
    """Rank-bucket table for a list of rows (rank 1/2/3/4+ pooled)."""
    def stats(sub):
        ex = np.array([r["excess"] for r in sub], dtype=float)
        if len(ex) == 0:
            return {"n": 0, "mean": None, "median": None, "win": None}
        return {"n": int(len(ex)), "mean": float(np.mean(ex)),
                "median": float(np.median(ex)), "win": float((ex > 0).mean())}
    out = {}
    for label, pred in (("rank1", lambda r: r["rank"] == 1),
                        ("rank2", lambda r: r["rank"] == 2),
                        ("rank3", lambda r: r["rank"] == 3),
                        ("rank4plus", lambda r: r["rank"] is not None and r["rank"] >= 4),
                        ("rank2plus", lambda r: r["rank"] is not None and r["rank"] >= 2),
                        ("all_A", lambda r: r["rank"] is not None)):
        out[label] = stats([r for r in rows if pred(r)])
    return out

def a_count_dist(rows):
    """Distribution of A-name counts per reset (one entry per reset)."""
    seen = {}
    for r in rows:
        seen[r["reset"]] = r["n_A"]
    counts = list(seen.values())
    dist = {"n_resets": len(counts),
            "n_0A": int(sum(1 for c in counts if c == 0)),
            "n_1A": int(sum(1 for c in counts if c == 1)),
            "n_2A": int(sum(1 for c in counts if c == 2)),
            "n_3plusA": int(sum(1 for c in counts if c >= 3)),
            "mean_A_per_reset": float(np.mean(counts)) if counts else None,
            "max_A": int(max(counts)) if counts else None}
    return dist

def conv_gap(rows):
    """Average conviction gap between rank 1 and rank 2, resets with >=2 A names."""
    gaps = []
    by_reset = {}
    for r in rows:
        if r["rank"] in (1, 2):
            by_reset.setdefault(r["reset"], {})[r["rank"]] = r["conviction"]
    for d, dct in by_reset.items():
        if 1 in dct and 2 in dct:
            gaps.append(dct[1] - dct[2])
    return {"n_resets_with_2plus_A": len(gaps),
            "mean_gap_rank1_rank2": float(np.mean(gaps)) if gaps else None,
            "median_gap": float(np.median(gaps)) if gaps else None}

def spearman(rows):
    sub = [r for r in rows if r["rank"] is not None]
    if len(sub) < 5:
        return {"n": len(sub), "rho": None, "p": None}
    rho, p = spearmanr([r["conviction"] for r in sub], [r["excess"] for r in sub])
    return {"n": len(sub), "rho": float(rho), "p": float(p)}

def analyse(vid, label, grades, conviction):
    rows, ties = collect(grades, conviction)
    resets = sorted(set(r["reset"] for r in rows))
    test_rows = [r for r in rows if r["reset"] >= TEST_START]
    res = {"id": vid, "label": label,
           "n_resets_in_window": len(resets),
           "first_reset": str(resets[0].date()) if resets else None,
           "last_reset": str(resets[-1].date()) if resets else None,
           "note": ("Final reset(s) with i+20 beyond data end are excluded "
                    "(incomplete 20-session forward window)."),
           "conviction_ties_within_A_sets": ties,
           "overall": bucket_stats(rows),
           "test": bucket_stats(test_rows),
           "a_count_overall": a_count_dist(rows),
           "a_count_test": a_count_dist(test_rows),
           "conv_gap_overall": conv_gap(rows),
           "conv_gap_test": conv_gap(test_rows),
           "spearman_overall": spearman(rows),
           "spearman_test": spearman(test_rows)}
    return res, rows

results = {}
all_rows = {}
for vid, label, g, c in (("H2", "Equal weights, value 1, veto on (no-sentiment)", G2, C2),
                         ("H1", "Value 3, veto on (no-sentiment)", G1, C1)):
    print(f"\n=== {vid}: {label} ===", flush=True)
    res, rows = analyse(vid, label, g, c)
    results[vid] = res
    all_rows[vid] = rows
    for scope in ("overall", "test"):
        t = res[scope]
        print(f"  {scope}: " + " | ".join(
            f"{k}: n={v['n']}" + (f" mean={v['mean']*100:+.2f}% med={v['median']*100:+.2f}% win={v['win']*100:.0f}%" if v["n"] else "")
            for k, v in t.items()), flush=True)
    print(f"  A-count {res['a_count_overall']} | gap {res['conv_gap_overall']} | "
          f"spearman {res['spearman_overall']}", flush=True)

def verdict(res):
    o, t = res["overall"], res["test"]
    def holds(scope):
        r1, r2, r3 = scope["rank1"], scope["rank2"], scope["rank3"]
        if r1["n"] == 0 or r2["n"] == 0:
            return False, "rank 1 or 2 empty"
        if r1["mean"] - r2["mean"] < 0.01:
            return False, f"rank1-rank2 gap {(r1['mean']-r2['mean'])*100:+.2f}pp < 1pp"
        if r3["n"] >= 10:
            if r2["mean"] - r3["mean"] <= 0:
                return False, f"rank2-rank3 gap {(r2['mean']-r3['mean'])*100:+.2f}pp <= 0"
            return True, (f"rank1 {r1['mean']*100:+.2f}% > rank2 {r2['mean']*100:+.2f}% "
                         f"> rank3 {r3['mean']*100:+.2f}%")
        rest = scope["rank2plus"]
        if r1["mean"] - rest["mean"] < 0.01:
            return False, (f"rank3 thin (n={r3['n']}); rank1-rest gap "
                           f"{(r1['mean']-rest['mean'])*100:+.2f}pp < 1pp")
        return True, (f"rank3 thin (n={r3['n']}); rank1 {r1['mean']*100:+.2f}% > "
                     f"rest {rest['mean']*100:+.2f}% by {(r1['mean']-rest['mean'])*100:.2f}pp")
    ok_o, why_o = holds(o)
    ok_t, why_t = holds(t)
    passed = bool(ok_o and ok_t)
    return {"PASS": passed,
            "overall": {"holds": ok_o, "reason": why_o},
            "test": {"holds": ok_t, "reason": why_t}}

for vid in results:
    results[vid]["verdict"] = verdict(results[vid])
    print(f"{vid} verdict: {results[vid]['verdict']}", flush=True)

json.dump(results, open(f"{OUT}/conviction_within_a_results.json", "w"), indent=1, default=str)
for vid, rows in all_rows.items():
    with open(f"{OUT}/conviction_within_a_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["reset", "n_A", "ticker", "rank", "conviction", "excess"])
        w.writeheader()
        for r in rows:
            w.writerow({"reset": str(r["reset"].date()) if hasattr(r["reset"], "date") else r["reset"],
                        "n_A": r["n_A"], "ticker": r["ticker"], "rank": r["rank"],
                        "conviction": r["conviction"], "excess": r["excess"]})
print("\nVERDICTS:", {k: v["verdict"]["PASS"] for k, v in results.items()}, flush=True)
