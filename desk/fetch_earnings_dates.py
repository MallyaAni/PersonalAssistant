#!/usr/bin/env python3
"""Fetch historical earnings dates for the 56-name universe via yfinance
and cache them to data/earnings_dates.json.

Earnings dates are historical facts (as reported by Yahoo on the fetch
date). A company's earnings date is normally announced 2-4 weeks ahead,
so using the actual date as the known-scheduled date is the standard
point-in-time approximation for a catalyst guard; dates that shifted after
announcement are a small residual error, noted in the report.
ETFs (QQQ, SPY, VIXY, SCHD, XLE) have no earnings; they are recorded as
missing and their earnings guard is skipped.
"""
import json, time, sys
import yfinance as yf

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM","AMZN","NFLX","ASTS","AVAV"]

# Verified overrides: dates confirmed against the company's own announcement
# (press release / IR), which outrank the Yahoo feed. A refetch must never
# silently revert a verified date. Format: ticker -> {"add": [...], "remove": [...]}
# CRDO 2026-12-01: Credo's Nov 11, 2026 Business Wire release sets earnings for
# Tue Dec 1, 2026 AMC; the Yahoo feed carried 2026-11-30, which flowed into a
# live short-put decision on Nov 30, 2026 before the correction landed.
VERIFIED_OVERRIDES = {
    "CRDO": {"add": ["2026-12-01"], "remove": ["2026-11-30"]},
}

result = {}
for t in TICKERS:
    dates = []
    err = None
    try:
        ed = yf.Ticker(t).get_earnings_dates(limit=30)
        if ed is not None and len(ed):
            dates = sorted(str(d.date()) for d in ed.index)
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
    ov = VERIFIED_OVERRIDES.get(t)
    if ov:
        dates = sorted((set(dates) | set(ov.get("add", []))) - set(ov.get("remove", [])))
    result[t] = {"dates": dates, "error": err}
    print(f"{t}: {len(dates)} dates" + (f" ERR {err}" if err else ""), flush=True)
    time.sleep(0.5)

json.dump(result, open(f"{OUT}/data/earnings_dates.json", "w"), indent=1)
n_missing = sum(1 for t in TICKERS if not result[t]["dates"])
print(f"done. tickers with no earnings dates: {n_missing} -> "
      f"{[t for t in TICKERS if not result[t]['dates']]}")
