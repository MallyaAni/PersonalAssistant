#!/usr/bin/env python3
"""After #169 and #170 were read, no bar: the same systems with today's letter and with the scales. Forty variants of each averaged, points a year after costs.
  python3 letter_or_scale.py --bars bars.npz --fair bars-fair.npz --rows rows-fair"""
import argparse

import numpy as np

import fair as f

p = argparse.ArgumentParser(description=__doc__)
for k in ("--bars", "--fair", "--rows"):
    p.add_argument(k, required=True)
a = p.parse_args()
s, K, KEYS = f.s, 100 * 252 / f.s.WEEK, ("letter", "scale, no charts", "scale, charts equal", "scale, charts half")
for name, E in (("old years", s.old_era(a.bars)), ("unseen years", s.later_era(a.bars)), ("unseen years, fair list", s.cached("fair-later", None))):
    S = s.space(E, KEYS)
    for g in s.SCOPES:
        x = {k: np.mean([r for q, r in S["return"].items() if q[0] == k and q[1] == g], 0) for k in KEYS}
        D = np.column_stack([K * (x[k] - x["letter"]) for k in KEYS[1:]])
        m, t = s.t_values(D)
        h = len(D) // 2
        print(f"{name:24s} {g:6s} growth a year: letter {s.yearly(x['letter']):5.1f}%, half charts {s.yearly(x['scale, charts half']):5.1f}%, QQQ {s.yearly(S['qqq']):5.1f}% | against the letter: "
              + ", ".join(f"{k.split(', ')[1]} {u:+.1f} (t {v:+.1f})" for k, u, v in zip(KEYS[1:], m, t)) + f" | half charts by halves {D[:h, 2].mean():+.1f} {D[h:, 2].mean():+.1f}")
