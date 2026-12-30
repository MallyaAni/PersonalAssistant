#!/usr/bin/env python3
"""Test #148: mask names/dates/products, rescore 929 releases with DeepSeek."""
import json, os, re, sys, threading, time
sys.path.insert(0, "/home/hatch/workspace/stock-system/desk")
import importlib.util
spec = importlib.util.spec_from_file_location(
    "ds", "/home/hatch/workspace/stock-system/desk/score_tone_layer_deepseek.py")
ds = importlib.util.module_from_spec(spec); spec.loader.exec_module(ds)
from concurrent.futures import ThreadPoolExecutor, as_completed

NAMES = {
 "AAPL":["Apple","iPhone","iPad","Mac","Tim Cook","Luca Maestri"],
 "AMAT":["Applied Materials"], "AMD":["Advanced Micro Devices","Ryzen","EPYC","Lisa Su"],
 "ANET":["Arista"], "APLD":["Applied Digital"], "ARM":["Arm Holdings","Arm"],
 "ASML":["ASML"], "AVGO":["Broadcom"], "CAT":["Caterpillar"], "CDNS":["Cadence"],
 "CIFR":["Cipher"], "CLS":["Celestica"], "COHR":["Coherent"], "COP":["ConocoPhillips"],
 "CORZ":["Core Scientific"], "COST":["Costco"], "CRDO":["Credo"], "CRWV":["CoreWeave"],
 "CVX":["Chevron"], "EOG":["EOG"], "ETN":["Eaton"], "GE":["GE Aerospace","General Electric"],
 "GOOGL":["Alphabet","Google","YouTube","Sundar Pichai"], "HD":["Home Depot"],
 "IREN":["IREN","Iris Energy"], "JNJ":["Johnson & Johnson","Johnson"],
 "JPM":["JPMorgan","JPMorganChase","Jamie Dimon"], "KLAC":["KLA"],
 "KO":["Coca-Cola","Coke"], "LIN":["Linde"], "LLY":["Eli Lilly","Lilly"],
 "LRCX":["Lam Research"], "META":["Meta","Facebook","Instagram","Mark Zuckerberg"],
 "MSFT":["Microsoft","Azure","Satya Nadella","Windows","Office"],
 "MU":["Micron"], "NBIS":["Nebius"], "NEE":["NextEra"],
 "NVDA":["NVIDIA","Nvidia","Jensen Huang","CUDA","Blackwell","Hopper"],
 "ORCL":["Oracle","Larry Ellison"], "PG":["Procter & Gamble","P&G"],
 "PLTR":["Palantir","Alex Karp"], "SLB":["SLB","Schlumberger"],
 "SNDK":["SanDisk"], "SNPS":["Synopsys"], "STX":["Seagate"],
 "TSM":["TSMC","Taiwan Semiconductor"], "UNH":["UnitedHealth","UnitedHealthcare"],
 "WDC":["Western Digital"], "WMT":["Walmart"], "WULF":["TeraWulf"],
 "XOM":["ExxonMobil","Exxon"],
}
ALL_NAMES = sorted({n for v in NAMES.values() for n in v}, key=len, reverse=True)
MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"

def mask(text, ticker):
    t = text
    for n in ALL_NAMES + [ticker]:
        t = re.sub(r"\b" + re.escape(n) + r"(?:'s|’s)?\b", "[COMPANY]", t, flags=re.I)
    t = re.sub(MONTHS + r"\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+(?:19|20)\d{2}", "[DATE]", t)
    t = re.sub(MONTHS + r"\.?\s+(?:19|20)\d{2}", "[DATE]", t)
    t = re.sub(r"\b(?:19|20)\d{2}\b", "[DATE]", t)
    t = re.sub(r"\b(?:fiscal\s+)?(?:first|second|third|fourth)\s+quarter\b", "[QUARTER]", t, flags=re.I)
    t = re.sub(r"\bQ[1-4]\b", "[QUARTER]", t)
    t = re.sub(r"\bFY\s?\d{2,4}\b", "[DATE]", t)
    t = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "[DATE]", t)
    t = re.sub(r"EX-99\.1\s*\d*\s*\S+\.htm", "EX-99.1", t)
    return t

CKPT = "/home/hatch/workspace/stock-system/test-148/checkpoint.jsonl"
lock = threading.Lock()

def main():
    items = ds.corpus()
    print("corpus", len(items), flush=True)
    done = {}
    if os.path.exists(CKPT):
        for line in open(CKPT):
            if line.strip():
                r = json.loads(line); done[(r["ticker"], r["accession"])] = r
    todo = [(t, r) for t, r in items if (t, r["accession"]) not in done]
    print("todo", len(todo), flush=True)
    def work(item):
        t, rel = item
        text = open(f"{ds.SRC_DIR}/inputs/{t}__{rel['accession']}.txt").read()
        masked = mask(text, t)
        for attempt in range(4):
            try:
                p = ds.call_deepseek(masked)
                rec = {"ticker": t, "accession": rel["accession"],
                       "reaction_date": rel["reaction_date"],
                       "guidance": ds._clip(p["guidance"], -1, 1),
                       "demand": ds._clip(p["demand"], -1, 1),
                       "pricing": ds._clip(p["pricing"], -1, 1),
                       "capex": ds._clip(p["capex"], -1, 1),
                       "supply_constrained": ds._clip(p["supply_constrained"], 0, 1)}
                with lock:
                    with open(CKPT, "a") as f: f.write(json.dumps(rec) + "\n")
                return rec, None
            except Exception as e:
                err = f"{type(e).__name__}: {e}"; time.sleep(3 * (attempt + 1))
        return None, (t, rel["accession"], err)
    fails = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(work, it) for it in todo]
        for i, fu in enumerate(as_completed(futs), 1):
            rec, err = fu.result()
            if err: fails.append(err); print("FAIL", err, flush=True)
            if i % 50 == 0: print(i, "/", len(todo), flush=True)
    print("done fails", len(fails), flush=True)

if __name__ == "__main__":
    if "--mask-check" in sys.argv:
        t = open(f"{ds.SRC_DIR}/inputs/AAPL__0000320193-22-000006.txt").read()
        print(mask(t, "AAPL")[:900])
    else:
        main()
