#!/usr/bin/env python3
"""Regenerate the peer-groups extract the pre-delivery guard verifies.

The dashboard's peer bars are built from the valuation-forward
rich-flag log (files/valuation-forward/rich-flag-log.csv), which is
written from the dashboard payload per the test #76 procedure: one
row per ticker per date with its EV/forward-sales and its peer group.
The guard (files/pre-delivery-check.py, check_peer_averages) verifies
that a displayed peer average reproduces from its member set, so it
needs the extract as an input file. The extract is built faithfully
from the log's latest date: groups with their member EV/fwd-sales,
average = simple mean, construction "mean", as_of = the log's latest
date.

Usage:
  python3 files/write_peer_groups_extract.py

Writes hidden_files/peer-groups-latest.json (atomically). The guard
defaults to it when --averages is absent, but only when its as_of
equals the latest close — a stale extract does not clear the check.
The EOD cron step 0g writes the same shape from the getdashboard
payload; this script is the log-based equivalent for bare runs and
for any run where the dashboard payload is not at hand.
"""
import csv
import json
import os
import statistics
import sys
import tempfile

GOAL = os.path.join(os.path.expanduser("~"), "workspace",
                    "goals", "daily-end-of-day-stock-analysis")
FILES = os.path.join(GOAL, "files")
HIDDEN = os.path.join(GOAL, "hidden_files")
RICH_FLAG_LOG = os.path.join(FILES, "valuation-forward",
                             "rich-flag-log.csv")
OUT = os.path.join(HIDDEN, "peer-groups-latest.json")


def main():
    with open(RICH_FLAG_LOG, newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("rich-flag log is empty; writing nothing")
        return 1
    latest = max(r["date"] for r in rows)
    groups = {}
    for r in rows:
        if r["date"] != latest:
            continue
        group = r["peer_group"]
        groups.setdefault(group, {})[r["ticker"]] = float(
            r["ev_fwd_sales"])
    out = {
        "as_of": latest,
        "source": ("files/valuation-forward/rich-flag-log.csv, latest "
                   f"date {latest}; built by "
                   "files/write_peer_groups_extract.py"),
        "groups": {
            group: {
                "members": members,
                "average": round(statistics.mean(members.values()), 2),
                "construction": "mean",
                "as_of": latest,
            }
            for group, members in sorted(groups.items())
        },
    }
    fd, tmp = tempfile.mkstemp(dir=HIDDEN, prefix="peer-groups.",
                               suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(out, f, indent=1)
    os.replace(tmp, OUT)
    print(f"wrote {OUT} (as_of {latest}, "
          f"{len(out['groups'])} groups, "
          f"{sum(len(g['members']) for g in out['groups'].values())} "
          f"members)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
