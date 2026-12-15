#!/usr/bin/env python3
"""Build point-in-time fundamental-gate timelines from cached SEC EDGAR
company facts (data/edgar/<TICKER>.json). Writes data/edgar_gate/<T>.json
(entries: [available_date, pass, source, detail]) plus _coverage.json.

Parsing rules (learned from the data, documented here):
- A 10-Q reports BOTH the 3-month quarter and the year-to-date value for
  the same concept/end/fp. They are distinguished by `start`: quarter
  entries span ~90 days; YTD entries span from the fiscal-year start.
  Quarterly series uses only ~80-100 day durations (97/98-day quarters
  from 53-week years included); FY entries ~350-372 days.
- Comparative columns in later filings repeat older periods, and 8-Ks
  re-report values months later. For each (start, end) we keep the
  EARLIEST-filed periodic filing (10-K/10-Q/20-F/6-K and /A amendments);
  8-K/DEF 14A entries are ignored for availability. Restated values from
  later amendments are therefore not picked up — documented limitation,
  restatements are rare and the rule is point-in-time safe (no look-ahead).
- Q4 is NOT reported as a quarter: Q4 = FY (10-K/20-F) minus the three
  10-Q quarters of that fiscal year. Q4's filed date is the FY filed date.
- TTM entry for the k-th quarter (k>=7, i.e. 8 quarters of history):
  TTM = sum of quarters k-3..k, prior TTM = sum k-7..k-4, available =
  the `filed` date of quarter k's filing. Annual FY entries are added
  only where they add a new available date (quarterly TTM wins on a tie).
  Annual-only filers (20-F: NBIS, TSM) get annual entries only.
- GrossProfit: tagged where present (per quarter, with derived fallback
  for quarters where the tag is missing); otherwise derived as
  Revenue - Cost, Cost = the candidate with the most quarterly periods
  (CostOfRevenue, CostOfGoodsSold, CostOfGoodsAndServicesSold). The
  derivation is VALIDATED on tickers that tag GrossProfit (derived vs
  tagged, median rel diff and % within 0.5%). Banks (JPM) and tickers
  with no cost line at all cannot compute margin (c) -> gate never passes.
- Revenue: primary concept = most quarterly periods; missing period ends
  filled from the other candidates. Currency: USD preferred; EUR/TWD
  fallback per concept (ASML reports EUR, TSM TWD) — margin and growth
  are currency-invariant within a ticker, disclosed in coverage.
- No filing before the signal date => gate FAIL ("missing")."""
import json, os
import pandas as pd

EDGAR_DIR = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/edgar"
OUT_DIR = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/edgar_gate"
os.makedirs(OUT_DIR, exist_ok=True)
TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
REV_CANDS = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"]
REV_CANDS_IFRS = ["Revenue"]
COST_CANDS = ["CostOfRevenue", "CostOfGoodsSold", "CostOfGoodsAndServicesSold"]
COST_CANDS_IFRS = ["CostOfSales"]
PERIODIC_FORMS = {"10-K", "10-K/A", "10-Q", "10-Q/A", "20-F", "20-F/A", "6-K", "6-K/A"}

def concept_series(facts, taxonomy, concept):
    """(start, end) -> (val, filed, form). Earliest-filed periodic filing
    wins (see module docstring). Currency: USD preferred, else the
    currency with the most entries. Returns (series, currency)."""
    node = facts.get(taxonomy, {}).get(concept, {})
    units = node.get("units", {})
    if not units:
        return {}, None
    cur = "USD" if "USD" in units and units["USD"] else max(units, key=lambda u: len(units[u]))
    out = {}
    for e in units.get(cur, []):
        if e.get("form") not in PERIODIC_FORMS:
            continue
        try:
            val = float(e["val"]); filed = pd.Timestamp(e["filed"]); end = pd.Timestamp(e["end"])
            start = pd.Timestamp(e["start"]) if e.get("start") else None
        except Exception:
            continue
        key = (start, end)
        if key not in out or filed < out[key][1]:
            out[key] = (val, filed, e.get("form"))
    return out, cur

def split_series(series):
    quarters, fys = [], []
    for (start, end), (val, filed, form) in series.items():
        if start is None:
            continue
        dur = (end - start).days
        if 80 <= dur <= 100:
            quarters.append({"end": end, "val": val, "filed": filed, "form": form})
        elif 350 <= dur <= 372:
            fys.append({"end": end, "val": val, "filed": filed, "form": form})
    quarters.sort(key=lambda d: d["end"])
    fys.sort(key=lambda d: d["end"])
    return quarters, fys

def merge_series(series_list):
    """Merge several concept series by (start, end); earlier series win."""
    out = {}
    for s in series_list:
        for k, v in s.items():
            out.setdefault(k, v)
    return out

def build_timeline(t):
    cov = {"ticker": t, "taxonomy": None, "revenue_concept": None,
           "cost_concept": None, "gp_source": None, "currency": None,
           "n_quarters": 0, "first_quarter_end": None, "first_available": None,
           "n_entries": 0, "sources": [], "note": "", "gp_validation": None,
           "median_ttm_margin": None}
    try:
        raw = json.load(open(f"{EDGAR_DIR}/{t}.json"))
    except Exception as e:
        cov["note"] = f"no EDGAR file: {e}"
        return [], cov
    facts = raw.get("facts", {})
    # --- taxonomy + revenue concept ---
    taxonomy = None; rev_series = None; ni_concept = None
    for tax, rev_cands, ni_c in (("us-gaap", REV_CANDS, "NetIncomeLoss"),
                                 ("ifrs-full", REV_CANDS_IFRS, "ProfitLoss")):
        if tax not in facts:
            continue
        cand_series = []
        for c in rev_cands:
            s, cur = concept_series(facts, tax, c)
            cand_series.append((c, s, cur))
        # primary = most quarterly periods
        scored = []
        for c, s, cur in cand_series:
            q, _ = split_series(s)
            scored.append((len(q), c, s, cur))
        scored.sort(reverse=True)
        if scored and scored[0][0] > 0:
            _ni_cands = ["NetIncomeLoss", "ProfitLoss"] if tax == "us-gaap" else ["ProfitLoss"]
            ni_s = merge_series([concept_series(facts, tax, c)[0] for c in _ni_cands])
            ni_q, ni_fy = split_series(ni_s)
            if len(ni_q) > 0 or len(ni_fy) > 0:
                taxonomy = tax; ni_concept = ni_c
                # merge revenue candidates (primary first, fill gaps)
                ordered = [s for _, _, s, _ in sorted(scored, key=lambda x: -x[0])]
                rev_series = merge_series(ordered)
                cov["currency"] = scored[0][3]
                cov["revenue_concept"] = scored[0][1]
                break
        # annual-only fallback: any FY data?
        _ni_cands = ["NetIncomeLoss", "ProfitLoss"] if tax == "us-gaap" else ["ProfitLoss"]
        ni_s = merge_series([concept_series(facts, tax, c)[0] for c in _ni_cands])
        _, ni_fy = split_series(ni_s)
        if ni_fy:
            for c, s, cur in cand_series:
                _, fy = split_series(s)
                if fy:
                    taxonomy = tax; ni_concept = ni_c
                    rev_series = merge_series([s for _, _, s, _ in scored])
                    cov["currency"] = cur
                    cov["revenue_concept"] = c
                    break
        if taxonomy:
            break
    cov["taxonomy"] = taxonomy
    if taxonomy is None:
        cov["note"] = "no usable revenue+net-income facts (ETF or no income statement)"
        return [], cov
    # Net income: merge NetIncomeLoss + ProfitLoss — some filers switch
    # tags over time (CAT: NetIncomeLoss -> ProfitLoss after 2011).
    ni_cands = ["NetIncomeLoss", "ProfitLoss"] if taxonomy == "us-gaap" else ["ProfitLoss"]
    ni_s = merge_series([concept_series(facts, taxonomy, c)[0] for c in ni_cands])
    gp_s, _ = concept_series(facts, taxonomy, "GrossProfit")
    # cost: MERGE all candidates by (start, end) — companies switch cost
    # concepts over time (e.g. CostOfGoodsSold -> CostOfGoodsAndServicesSold
    # ~2017-2018); a single concept goes stale. Primary = most quarterly
    # periods; fill missing period ends from the other candidates.
    cost_cands = COST_CANDS if taxonomy == "us-gaap" else COST_CANDS_IFRS
    scored_cost = []
    for c in cost_cands:
        s, _ = concept_series(facts, taxonomy, c)
        q, _ = split_series(s)
        scored_cost.append((len(q), c, s))
    scored_cost.sort(key=lambda x: -x[0])
    cost_s = merge_series([s for _, _, s in scored_cost])
    cost_c = "+".join(c for n, c, _ in scored_cost if n > 0) or None
    cov["cost_concept"] = cost_c
    # Derived-GP exclusions: the Revenue - Cost derivation is demonstrably
    # wrong for these tickers (verified against the filing's own gross
    # profit via the yfinance cross-check of the same filing): UNH's
    # CostOfGoodsSold is not its medical cost (derived margin 88% vs true
    # ~20%); CIFR's tagged CostOfRevenue ($15.4m, Q3'26) is a fraction of
    # the filing's cost of revenue ($53.9m); SLB's cost tags end 2018 and
    # the derived margin (~19-22%) straddles the 20% test while the true
    # margin is ~17%. For these, derived GP is not used at all.
    EXCLUDE_DERIVED = {"UNH", "CIFR", "SLB"}
    if t in EXCLUDE_DERIVED and len(split_series(gp_s)[0]) == 0 and len(split_series(gp_s)[1]) == 0:
        cov["gp_source"] = None
        cov["note"] = ("derived gross profit excluded: Revenue - Cost does not match "
                       "this filer's own gross profit (cross-checked against the filing); "
                       "margin (c) cannot be computed; gate never passes")
        return [], cov
    gp_q, gp_fy = split_series(gp_s)
    cov["gp_source"] = "tagged GrossProfit" if len(gp_q) > 0 or len(gp_fy) > 0 else (
        f"derived Revenue - {cost_c}" if cost_c else None)
    if cov["gp_source"] is None:
        cov["note"] = "no GrossProfit line and no cost line — margin (c) cannot be computed; gate never passes"
        return [], cov
    # --- per-period series ---
    rev_q, rev_fy = split_series(rev_series)
    ni_q, ni_fy = split_series(ni_s)
    cost_q, cost_fy = split_series(cost_s)
    rev_by = {d["end"]: d for d in rev_q}
    ni_by = {d["end"]: d for d in ni_q}
    gp_by = {d["end"]: d for d in gp_q}
    cost_by = {d["end"]: d for d in cost_q}
    # --- GP derivation validation FIRST: if Revenue - Cost does not
    # reproduce the tagged GrossProfit where both exist (<50% of
    # overlapping quarters within 0.5%, n>=3), the derivation is not
    # trusted for this ticker and derived GP is NOT used as a fallback
    # for quarters where the tag is missing (GE, CAT, COST). Tagged GP
    # is always used where present.
    allow_derived = True
    if (len(gp_q) > 0 or len(gp_fy) > 0) and cost_c:
        diffs = []
        for end in sorted(set(rev_by) & set(gp_by) & set(cost_by)):
            derived = rev_by[end]["val"] - cost_by[end]["val"]
            tagged = gp_by[end]["val"]
            if tagged:
                diffs.append(abs(derived - tagged) / abs(tagged))
        if diffs:
            within = sum(1 for d in diffs if d <= 0.005) / len(diffs)
            cov["gp_validation"] = {"n_overlap": len(diffs),
                                    "median_rel_diff": float(pd.Series(diffs).median()),
                                    "pct_within_0.5pct": float(within)}
            if len(diffs) >= 10 and within < 0.5:
                allow_derived = False
    cov["derived_fallback_allowed"] = allow_derived
    quarters = []
    for end in sorted(set(rev_by) | set(ni_by)):
        if end not in rev_by or end not in ni_by:
            continue
        gp = None
        if end in gp_by:
            gp = gp_by[end]["val"]
        elif allow_derived and end in cost_by:
            gp = rev_by[end]["val"] - cost_by[end]["val"]
        quarters.append({"end": end, "rev": rev_by[end]["val"],
                         "ni": ni_by[end]["val"], "gp": gp,
                         "filed": rev_by[end]["filed"]})
    rev_fy_by = {d["end"]: d for d in rev_fy}
    ni_fy_by = {d["end"]: d for d in ni_fy}
    gp_fy_by = {d["end"]: d for d in gp_fy}
    cost_fy_by = {d["end"]: d for d in cost_fy}
    fys = []
    for end in sorted(set(rev_fy_by) & set(ni_fy_by)):
        gp = None
        if end in gp_fy_by:
            gp = gp_fy_by[end]["val"]
        elif allow_derived and end in cost_fy_by:
            gp = rev_fy_by[end]["val"] - cost_fy_by[end]["val"]
        fys.append({"end": end, "rev": rev_fy_by[end]["val"],
                    "ni": ni_fy_by[end]["val"], "gp": gp,
                    "filed": rev_fy_by[end]["filed"]})
    qends = {d["end"] for d in quarters}
    for fy in fys:
        end = fy["end"]
        prior = [d for d in quarters if d["end"] < end and d["end"] > end - pd.Timedelta(days=400)]
        prior = sorted(prior, key=lambda d: d["end"])[-3:]
        if len(prior) == 3 and end not in qends:
            gp4 = None
            if fy["gp"] is not None and all(p["gp"] is not None for p in prior):
                gp4 = fy["gp"] - sum(p["gp"] for p in prior)
            quarters.append({"end": end,
                             "rev": fy["rev"] - sum(p["rev"] for p in prior),
                             "ni": fy["ni"] - sum(p["ni"] for p in prior),
                             "gp": gp4, "filed": fy["filed"]})
    quarters.sort(key=lambda d: d["end"])
    cov["n_quarters"] = len(quarters)
    cov["first_quarter_end"] = str(quarters[0]["end"].date()) if quarters else None
    # --- TTM entries ---
    entries = []
    margins = []
    for k in range(7, len(quarters)):
        cur = quarters[k-3:k+1]; prior = quarters[k-7:k-3]
        if any(d["rev"] is None or d["ni"] is None or d["gp"] is None for d in cur + prior):
            continue
        ttm_rev = sum(d["rev"] for d in cur); prior_rev = sum(d["rev"] for d in prior)
        ttm_gp = sum(d["gp"] for d in cur); ttm_ni = sum(d["ni"] for d in cur)
        if ttm_rev <= 0 or prior_rev <= 0:
            continue
        growth = ttm_rev/prior_rev - 1
        gm = ttm_gp/ttm_rev
        margins.append(gm)
        entries.append((quarters[k]["filed"],
                        bool(growth > 0 and ttm_ni > 0 and gm > 0.20),
                        "quarterly-TTM-EDGAR",
                        {"rev_growth": growth, "net_income_ttm": ttm_ni, "gross_margin": gm,
                         "quarter_end": str(quarters[k]["end"].date())}))
    have_dates = set(e[0] for e in entries)
    for j in range(1, len(fys)):
        fy, pf = fys[j], fys[j-1]
        if fy["rev"] is None or pf["rev"] is None or fy["gp"] is None or fy["ni"] is None:
            continue
        if fy["rev"] <= 0 or pf["rev"] <= 0:
            continue
        if fy["filed"] in have_dates:
            continue
        growth = fy["rev"]/pf["rev"] - 1; gm = fy["gp"]/fy["rev"]
        margins.append(gm)
        entries.append((fy["filed"],
                        bool(growth > 0 and fy["ni"] > 0 and gm > 0.20),
                        "annual-FY-EDGAR",
                        {"rev_growth": growth, "net_income_ttm": fy["ni"], "gross_margin": gm,
                         "fy_end": str(fy["end"].date())}))
    entries.sort(key=lambda e: e[0])
    cov["n_entries"] = len(entries)
    cov["first_available"] = str(entries[0][0].date()) if entries else None
    cov["last_entry"] = str(entries[-1][0].date()) if entries else None
    # stale: no new gate entry in the last 2 years of the window — the
    # latest entry keeps governing later signals (per the gate rule), but
    # the (c) decision for those signals rests on old data; flagged, and
    # the report must say whether the decision could plausibly flip.
    cov["stale"] = bool(entries and entries[-1][0] < pd.Timestamp("2024-11-06"))
    cov["sources"] = sorted(set(e[2] for e in entries))
    if margins:
        cov["median_ttm_margin"] = float(pd.Series(margins).median())
    if not entries:
        cov["note"] = (f"no valid gate entry could be built (quarters={len(quarters)}, "
                       f"fy_entries={len(fys)}; likely GP/NI missing for most periods)")
    return entries, cov

if __name__ == "__main__":
    all_cov = {}
    for t in TICKERS:
        entries, cov = build_timeline(t)
        all_cov[t] = cov
        json.dump([[str(e[0].date()), e[1], e[2], e[3]] for e in entries],
                  open(f"{OUT_DIR}/{t}.json", "w"), indent=1, default=str)
        if cov["n_entries"] > 0:
            print(f"{t}: {cov['taxonomy']}({cov['currency']}) rev={cov['revenue_concept']} gp={cov['gp_source']} "
                  f"quarters={cov['n_quarters']} first_q={cov['first_quarter_end']} "
                  f"first_gate={cov['first_available']} entries={cov['n_entries']} "
                  f"med_margin={cov['median_ttm_margin']} gp_valid={cov['gp_validation']}")
        else:
            print(f"{t}: NO GATE — {cov['note']} (taxonomy={cov['taxonomy']}, rev={cov['revenue_concept']}, cost={cov['cost_concept']})")
    json.dump(all_cov, open(f"{OUT_DIR}/_coverage.json", "w"), indent=1, default=str)
    print("\ntickers with gate:", sum(1 for c in all_cov.values() if c["n_entries"] > 0), "of", len(TICKERS))
