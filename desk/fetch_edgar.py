#!/usr/bin/env python3
"""Fetch SEC EDGAR company facts for the 55 tickers and cache raw JSON.
Respects SEC fair-access: max 10 req/s, 0.2s sleep between requests.
User-Agent declared per SEC guidance."""
import json, os, time, urllib.request

UA = {"User-Agent": "Buddy Research contact REDACTED@example.com"}
OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/edgar"
os.makedirs(OUT, exist_ok=True)

TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]

def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()

tickers = json.load(open("/tmp/company_tickers.json"))
cik = {v["ticker"]: v["cik_str"] for v in tickers.values()}

summary = {}
for t in TICKERS:
    path = f"{OUT}/{t}.json"
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        print(f"{t}: cached")
        summary[t] = "cached"
        continue
    c = cik.get(t)
    if c is None:
        print(f"{t}: NO CIK")
        summary[t] = "no-cik"
        continue
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(c):010d}.json"
    try:
        data = get(url)
        open(path, "wb").write(data)
        j = json.loads(data)
        facts = j.get("facts", {})
        print(f"{t}: CIK {c} facts taxonomies {list(facts.keys())}")
        summary[t] = "fetched"
    except Exception as e:
        print(f"{t}: ERROR {e}")
        summary[t] = f"error: {e}"
    time.sleep(0.2)

json.dump(summary, open(f"{OUT}/_fetch_summary.json", "w"), indent=1)
print("done")
