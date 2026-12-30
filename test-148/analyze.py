#!/usr/bin/env python3
"""Test #148 analysis: masked vs unmasked tone IC vs 20-session fwd return."""
import csv, json, math, os, urllib.request

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
OUT = "/home/hatch/workspace/stock-system/test-148"

def closes(ticker):
    cache = f"{OUT}/prices_{ticker}.json"
    if os.path.exists(cache):
        return json.load(open(cache))
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
           f"?period1=1577836800&period2=1798761600&interval=1d&events=div,splits")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=60))
    r = d["chart"]["result"][0]
    ts, adj = r["timestamp"], r["indicators"]["adjclose"][0]["adjclose"]
    import datetime
    rows = [[datetime.datetime.utcfromtimestamp(t).strftime("%Y-%m-%d"), a]
            for t, a in zip(ts, adj) if a]
    json.dump(rows, open(cache, "w"))
    return rows

def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i]); rk = [0]*len(xs); i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[order[j+1]] == xs[order[i]]: j += 1
        for k in range(i, j+1): rk[order[k]] = (i + j) / 2
        i = j + 1
    return rk

def spearman(x, y):
    rx, ry = ranks(x), ranks(y); n = len(x)
    mx, my = sum(rx)/n, sum(ry)/n
    cov = sum((a-mx)*(b-my) for a, b in zip(rx, ry))
    vx = sum((a-mx)**2 for a in rx); vy = sum((b-my)**2 for b in ry)
    r = cov / math.sqrt(vx*vy)
    t = r * math.sqrt((n-2) / max(1e-12, 1-r*r))
    return r, t

def tone(rec): return sum(rec[k] for k in ("guidance","demand","pricing","capex"))/4

def main():
    masked = {}
    for line in open(f"{OUT}/checkpoint.jsonl"):
        if line.strip():
            r = json.loads(line); masked[(r["ticker"], r["accession"])] = r
    rows = []
    for fn in sorted(os.listdir(f"{FILES}/tone_layer_deepseek")):
        if not fn.endswith(".json") or fn == "pickup_state.json": continue
        doc = json.load(open(f"{FILES}/tone_layer_deepseek/{fn}"))
        t = doc["ticker"]; px = closes(t); dates = [d for d, _ in px]
        idx = {d: i for i, d in enumerate(dates)}
        for rec in doc["records"]:
            m = masked.get((t, rec["accession"]))
            rd = rec["reaction_date"]
            # first session >= reaction_date
            cand = [d for d in dates if d >= rd]
            if not m or not cand: continue
            i = idx[cand[0]]
            if i + 20 >= len(px): continue
            fwd = px[i+20][1]/px[i][1] - 1
            rows.append({"ticker": t, "accession": rec["accession"],
                         "reaction_date": rd, "fwd20": round(fwd, 6),
                         "tone_unmasked": round(tone(rec), 4),
                         "tone_masked": round(tone(m), 4),
                         "guidance_unmasked": rec["guidance"],
                         "guidance_masked": m["guidance"]})
    with open(f"{OUT}/rows.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    y = [r["fwd20"] for r in rows]
    res = {"n": len(rows)}
    for k in ("tone_unmasked", "tone_masked", "guidance_unmasked", "guidance_masked"):
        r, t = spearman([row[k] for row in rows], y)
        res[k] = {"ic": round(r, 4), "t": round(t, 2)}
    r, t = spearman([row["tone_masked"] for row in rows],
                    [row["tone_unmasked"] for row in rows])
    res["masked_vs_unmasked_corr"] = round(r, 4)
    iu, im = res["tone_unmasked"]["ic"], res["tone_masked"]["ic"]
    res["edge_retained_pct"] = round(100*im/iu, 1) if iu else None
    res["verdict"] = ("KILL: masking removed >50% of edge" if iu and im < 0.5*iu
                      else "SURVIVES >=50%" if res["tone_masked"]["t"] >= 2
                      else "INCONCLUSIVE: retained but t<2")
    json.dump(res, open(f"{OUT}/results.json", "w"), indent=1)
    print(json.dumps(res, indent=1))

if __name__ == "__main__":
    main()
