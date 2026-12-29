#!/usr/bin/env python3
"""Tests for attach_prior_support_zones (2026-12-29 dashboard trim gate).

Real zone shape from zones_trendlines.json (IREN Dec 28/29, 2026):
support band {lo, hi, touches, last_touch}, inside_zone same shape.
Run: python3 desk/build_zones_trendlines_test.py
"""
import copy
import importlib.util
import os
import sys

_spec = importlib.util.spec_from_file_location(
    "bzt", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "build_zones_trendlines.py"))
bzt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bzt)

SUP = [{"lo": 13.24, "hi": 13.88, "touches": 8, "last_touch": "2026-12-28"},
       {"lo": 12.5, "hi": 12.97, "touches": 11, "last_touch": "2026-12-28"}]
INSIDE = [{"lo": 13.9, "hi": 14.4, "touches": 5, "last_touch": "2026-12-28"}]
NEW_SUP = [{"lo": 12.5, "hi": 12.97, "touches": 11, "last_touch": "2026-12-29"}]


def entry(as_of, close, sup, inside=None, prior=None, prior_as_of=None):
    e = {"as_of": as_of, "last_close": close, "support_zones": sup,
         "inside_zone": inside or [], "resistance_zones": []}
    if prior is not None:
        e["prior_support_zones"] = prior
        e["prior_zones_as_of"] = prior_as_of
    return e


def check(name, cond):
    print(("PASS" if cond else "FAIL"), name)
    if not cond:
        sys.exit(1)


# 1. Prior session file: its support+inside become prior; a close below
#    prior lo is then a judgeable break (dashboard: lo > close).
new = {"IREN": entry("2026-12-29", 13.10, NEW_SUP)}
old = {"tickers": {"IREN": entry("2026-12-28", 13.97, SUP, INSIDE)}}
bzt.attach_prior_support_zones(new, old)
check("prior = old support+inside",
      new["IREN"]["prior_support_zones"] == SUP + INSIDE)
check("prior_as_of stamped", new["IREN"]["prior_zones_as_of"] == "2026-12-28")
check("break judgeable", any(z["lo"] > 13.10
                             for z in new["IREN"]["prior_support_zones"]))

# 2. Same-session rerun must not overwrite prior with today's zones.
rerun = {"IREN": entry("2026-12-29", 13.10, NEW_SUP)}
bzt.attach_prior_support_zones(rerun, {"tickers": copy.deepcopy(new)})
check("same-day rerun keeps prior",
      rerun["IREN"]["prior_support_zones"] == SUP + INSIDE)

# 3. First seed, same-session file without prior field, snapshot older:
#    seed from risk-transfer snapshot.
seed = {"IREN": entry("2026-12-29", 14.12, SUP)}
snap = {"as_of": "2026-12-28",
        "tickers": {"IREN": entry("2026-12-28", 13.97, SUP, INSIDE)}}
bzt.attach_prior_support_zones(seed, {"tickers": copy.deepcopy(seed)}, snap)
check("seed from snapshot", seed["IREN"]["prior_support_zones"] == SUP + INSIDE)

# 4. First seed, no older snapshot: seed from own support+inside; judged
#    vs same close it cannot fire (support hi < close, inside lo <= close).
seed2 = {"IREN": entry("2026-12-29", 14.12, SUP, INSIDE)}
bzt.attach_prior_support_zones(seed2, {"tickers": copy.deepcopy(seed2)},
                               {"as_of": "2026-12-29", "tickers": {}})
check("seed from own zones",
      seed2["IREN"]["prior_support_zones"] == SUP + INSIDE)
check("seed cannot fire same close",
      not any(z["lo"] > 14.12 for z in seed2["IREN"]["prior_support_zones"]))

# 5. No existing file at all: empty prior, no crash.
fresh = {"IREN": entry("2026-12-29", 14.12, SUP)}
bzt.attach_prior_support_zones(fresh, None, None)
check("fresh empty prior", fresh["IREN"]["prior_support_zones"] == [])

print("all pass")
