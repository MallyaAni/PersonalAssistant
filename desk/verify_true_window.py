#!/usr/bin/env python3
"""Verification: true-window (2022-10-03 based) stats for flat H3 vs G-H3.

During the guard test, a window inconsistency was found in the shared
evaluation path: blend_curve returns a 1029-long curve starting
2022-10-03, but evaluate() re-applies slice_norm, which chops the first
start_idx (188) sessions — so the "overall" / "tune" / "G1" figures
reported for every BLENDED variant (H3, S1-S5, D0-D3, G-H3) are measured
from ~Jul 2023 (bd[188]), NOT from 2022-10-03, while the BENCH benchmarks
are measured from 2022-10-03. The test period (2025+) is unaffected
(it starts after the chop point).

This script recomputes both variants on the TRUE Oct-2022 window using
the same stats() function, to check whether the guard verdict changes.
It does not modify any prior result; it only adds corrected numbers.
"""
import importlib.util
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
_spec = importlib.util.spec_from_file_location(
    "guard_h3", f"{OUT}/guard-augmented-h3-test-2026-11-08.py")
g = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g)

sz = g.sz
bv_s1, bd = g.blend_curve(sz.sleeves["S1"]["values"])
sleeve_g = g.run_guard_sleeve(guard_on=True)
bv_g, _ = g.blend_curve(sleeve_g["values"])

print("chop point bd[188] =", bd[188].date(), " start_idx =", g.start_idx)
print("blended curve length:", len(bv_s1), " sessions; full calendar:", g.T)

PERIODS = {"overall": ("2022-10-03", "2026-11-06"), "tune": ("2022-10-03", "2024-12-31"),
           "test": ("2025-01-02", "2026-11-06"),
           "G1": ("2022-10-03", "2023-12-29"), "G2": ("2024-01-02", "2025-10-24"),
           "G3": ("2025-10-27", "2026-11-06"),
           "test Jan-Oct 2025": ("2025-01-02", "2025-10-24")}

def wstats(values, a, b):
    s = pd.Series(values, index=pd.DatetimeIndex(bd)).loc[a:b]
    return sz.stats(list(s.values), s.index)

for name, bv in [("flat H3 (S1)", bv_s1), ("G-H3", bv_g)]:
    print(f"\n--- {name} TRUE-WINDOW stats ---")
    for pname, (a, b) in PERIODS.items():
        st = wstats(bv, a, b)
        print(f"  {pname}: total {st['total']*100:.1f}% Sharpe {st['sharpe']:.2f} "
              f"maxDD {st['maxDD']*100:.1f}% Calmar {st['calmar']:.2f}")

# true-window single-trade sensitivity (splice method) for both
for name, sleeve_vals, trade in [
        ("flat H3 (S1)", sz.sleeves["S1"]["values"], sz.largest_trade(sz.sleeves["S1"])),
        ("G-H3", sleeve_g["values"], sz.largest_trade(sleeve_g))]:
    mod = sz.sleeve_without_trade(sleeve_vals, trade)
    bv_m, _ = g.blend_curve(mod)
    st = wstats(bv_m, "2022-10-03", "2026-11-06")
    st_t = wstats(bv_m, "2025-01-02", "2026-11-06")
    print(f"\n{name} without {trade['ticker']} {trade['in']} ({trade['ret']*100:+.1f}%): "
          f"TRUE overall {st['total']*100:.1f}% Sharpe {st['sharpe']:.2f} maxDD {st['maxDD']*100:.1f}% "
          f"test {st_t['total']*100:.1f}%")
