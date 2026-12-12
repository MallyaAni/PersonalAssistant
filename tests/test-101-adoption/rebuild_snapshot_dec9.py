#!/usr/bin/env python3
"""Rebuild the live grades snapshot from the last COMPLETED close
(2026-12-09) under the adopted #101 rule (technical analyst removed).

Why capped: the plain builder run would take yfinance's Dec 10 partial
bar as "latest" (as the 09:34 off-cycle rebuild did) — grades must be
computed from completed closes only. This driver patches ONLY the
fetch step to return 2026-12-09; the builder, panels, tone layer and
grade code run unmodified. Run with the grades venv.
"""
import sys

import pandas as pd

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, f"{FILES}/h3-paper-trading")
sys.path.insert(0, FILES)
import h3_paper_update as h  # noqa: E402


def capped_fetch():
    return pd.Timestamp("2026-12-09"), [
        "capped at last completed close 2026-12-09 for the #101 "
        "adoption rebuild (Dec 10 partial bar excluded)"]


h.fetch_new_bars = capped_fetch
import build_grades_snapshot as bgs  # noqa: E402

if __name__ == "__main__":
    sys.exit(bgs.main())
