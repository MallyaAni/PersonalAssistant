#!/usr/bin/env python3
"""Test #127 — per-ticker valuation metric. Registration: ../test-127-registration.md
Audit: valuation-metric-audit-2026-12-15.md (goal files).

CONTAMINATION GUARD: Ani adopted the per-ticker metric live on 2026-12-15 and
the live h3_paper_update.py value analyst was edited the same evening. This
test therefore NEVER imports the live value analyst. Control code is the
snapshot copied into this folder before that edit landed
(control_h3_paper_update_snapshot.py = old log TTM P/S vs AI/software sides +
size blend; control_completed_grades_snapshot.py = C5-V3 grading, value
weight 3, soft veto f/s/v, technical removed; control_build_edgar_gate_
snapshot.py = EDGAR parsing). Snapshot modules are pre-seeded in sys.modules
so their internal imports resolve to the snapshots, not live files. Only
DATA caches (prices, EDGAR companyfacts, tone records) are read from the
live goal folder. Candidate is implemented here, independently.

Candidate, exactly as registered (interpretations fixed before any result
was computed by this script):
- Groups = audit table "Proposed group" column, unsplit (neocloud, bigtech,
  aihw, eda, semis, memory, software, consumer, health, industrials, energy).
  The audit's split/anchor notes (staples vs retail, payer vs pharma,
  ANET/CLS/ETN, EDA/software anchoring) are NOT applied: the registration
  says "proposed peer-group median (audit table)" and any split/anchor choice
  beyond the table would be an unregistered edit. JPM (bank) and NEE
  (utility) are neutral in both arms (registration bar 5 allows this in
  place of external peers); ETFs neutral both arms.
- Historical trailing equivalents only, EDGAR filed-date PIT, USD facts only
  (no FX archive; non-USD-only filers = missing multiple, logged):
  neocloud EV/TTM sales, energy EV/TTM EBITDA (operating income + D&A),
  all other non-neutral names trailing P/E = market cap / TTM net income.
  Memory uses P/E (registration lists only these three trailing legs; the
  audit's mid-cycle EV/EBITDA cross-check is not a stance input here).
  EV = cap + net debt (debt - cash, filed balance-sheet instants).
  Non-positive denominator or EV <= 0 or missing leg => no finite multiple,
  stance 0, coverage miss logged with reason. No forward consensus anywhere.
- Stance: +1 if multiple <= 0.80 x group median (median incl. self, finite
  multiples that date), -1 if >= 1.25x, else 0. No persistence smoothing
  (not registered). Same weight 3, same soft veto, same other analysts
  (fundamental/sentiment/rotation stances+convictions from control panels;
  technical zeroed as in live C5-V3). Value conviction (grades do not use
  it) = clip(-log(ratio)/log(1.25), -1, 1).
- Sleeve (house machinery, tests #125/#126): 20-session resets on the
  2022-10-03 anchor grid, grade at reset close, equal-weight A/A+ names
  (cash if none), hold to next reset (fwd 20 sessions), 7.5bp/side on
  turnover. Dumb baseline: universe equal-weight same periods.
- Bars (all must pass): 1 candidate sleeve total return > control (costed);
  2 candidate maxDD no worse than control by >2pp; 3 paired per-reset
  spread (candidate-control period return) t > 0 in both time halves;
  4 every A/A+ grade change attributable to value stance only (verified by
  counterfactual: candidate machinery with control value stance must
  reproduce control grades exactly, other stances identical);
  5 coverage >= 90% of non-ETF name-resets with finite candidate multiple
  (JPM/NEE count as missing in the headline denominator - the stricter
  reading - and are also reported excluded).
Live grades are not touched by this script. Adoption is Ani's decision.
"""
import bisect
import importlib.util
import json
import math
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, os.path.join(HERE, "vendor"))


def load_snapshot(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, filename))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # pre-seed: internal imports get the snapshot
    spec.loader.exec_module(mod)
    return mod


beg = load_snapshot("build_edgar_gate", "control_build_edgar_gate_snapshot.py")
h = load_snapshot("h3_paper_update", "control_h3_paper_update_snapshot.py")
cg = load_snapshot("completed_grades", "control_completed_grades_snapshot.py")

ORD = cg.ORD
EDGAR_DIR = h.EDGAR_DIR

# ---------------- control (old live C5-V3, snapshot code only) ----------------
spy = h.load_history("SPY")
upto = spy.index.max()
cal, ctrl_panel_grades, _conv, _uix = h.build_panels(upto)
panels = h.LAST_ANALYST_PANELS
universe = list(h.UNIVERSE)
records, tone_cov = cg.load_tone_records(universe, tone_dir=f"{FILES}/tone_layer_deepseek")
res = cg.completed_from_panels(cal, universe, panels, records,
                               ctrl_grades=ctrl_panel_grades)
assert res["ctrl_match"], "CTRL reproduction FAILED - stop"
assert res["stance_check"], "stance check FAILED - stop"
control_g = res["C5-V3"][0]
print(f"control reproduced: ctrl_match={res['ctrl_match']} "
      f"stance_check={res['stance_check']} cal {cal[0].date()}..{cal[-1].date()} "
      f"T={len(cal)} N={len(universe)}")

T, N = len(cal), len(universe)
uix = {t: j for j, t in enumerate(universe)}
adj = np.full((T, N), np.nan)
close = np.full((T, N), np.nan)
for j, t in enumerate(universe):
    df = h.load_history(t).reindex(cal)
    adj[:, j] = (df["Adj Close"] if "Adj Close" in df else df["Close"]).values
    close[:, j] = df["Close"].values
fwd20 = np.full_like(adj, np.nan)
fwd20[:-20] = adj[20:] / adj[:-20] - 1.0
anchor = int(np.searchsorted(cal.values, np.datetime64("2022-10-03")))
resets = [i for i in range(anchor, T - 20) if (i - anchor) % 20 == 0]
half = len(resets) // 2
print(f"resets n={len(resets)} {cal[resets[0]].date()}..{cal[resets[-1]].date()} "
      f"halves {half}/{len(resets) - half}")

# ---------------- candidate fundamentals (EDGAR PIT, USD only) ----------------
GROUPS = {
    "neocloud": ["IREN", "WULF", "CIFR", "CORZ", "APLD", "NBIS", "CRWV"],
    "bigtech": ["MSFT", "AAPL", "GOOGL", "META", "AMZN", "NFLX"],
    "aihw": ["ANET", "ETN", "CLS"],
    "eda": ["SNPS", "CDNS"],
    "semis": ["TSM", "COHR", "AMD", "AVGO", "NVDA", "LRCX", "ASML",
              "AMAT", "KLAC", "CRDO", "ARM"],
    "memory": ["MU", "STX", "WDC", "SNDK"],
    "software": ["PLTR", "ORCL"],
    "consumer": ["KO", "PG", "HD", "WMT", "COST"],
    "health": ["JNJ", "LLY", "UNH"],
    "industrials": ["GE", "LIN", "CAT"],
    "energy": ["SLB", "COP", "EOG", "CVX", "XOM"],
    "bank": ["JPM"], "utility": ["NEE"], "etf": ["QQQ", "SCHD", "XLE"],
}
GROUP_OF = {t: g for g, ts in GROUPS.items() for t in ts}
assert sorted(GROUP_OF) == sorted(universe), "group map != universe"
NEUTRAL = {"JPM", "NEE", "QQQ", "SCHD", "XLE"}
METRIC = {}
for t in universe:
    g = GROUP_OF[t]
    METRIC[t] = ("none" if t in NEUTRAL else
                 "ev_sales" if g == "neocloud" else
                 "ev_ebitda" if g == "energy" else "pe")

REV_TAGS = {"us-gaap": beg.REV_CANDS, "ifrs-full": beg.REV_CANDS_IFRS}
NI_TAGS = {"us-gaap": ["NetIncomeLoss", "ProfitLoss"], "ifrs-full": ["ProfitLoss"]}
OP_TAGS = {"us-gaap": ["OperatingIncomeLoss"],
           "ifrs-full": ["ProfitLossFromOperatingActivities"]}
DA_TAGS = {"us-gaap": ["DepreciationDepletionAndAmortization",
                       "DepreciationAndAmortization", "Depreciation"],
           "ifrs-full": ["DepreciationExpense", "AdjustmentsForDepreciationExpense"]}
DEBT_TOTAL_TAGS = {"us-gaap": ["DebtLongtermAndShorttermCombinedAmount", "LongTermDebt",
                               "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"],
                   "ifrs-full": ["Borrowings"]}
DEBT_NC_TAGS = {"us-gaap": ["LongTermDebtNoncurrent",
                            "LongTermDebtAndCapitalLeaseObligations"],
                "ifrs-full": []}
DEBT_CUR_TAGS = {"us-gaap": ["DebtCurrent", "LongTermDebtCurrent",
                             "ConvertibleDebtCurrent",
                             "LongTermDebtAndCapitalLeaseObligationsCurrent"],
                 "ifrs-full": []}
CASH_TAGS = {"us-gaap": ["CashAndCashEquivalentsAtCarryingValue", "Cash",
                         "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
             "ifrs-full": ["CashAndCashEquivalents"]}


def facts_of(t):
    try:
        return json.load(open(f"{EDGAR_DIR}/{t}.json")).get("facts", {})
    except Exception:
        return {}


def ttm_by_end(t, tags_by_tax):
    """{quarter_end: (available_filed, ttm_value)}; USD only; Q4 derived;
    available = max filed among the 4 quarters (strict PIT)."""
    facts = facts_of(t)
    for tax in ("us-gaap", "ifrs-full"):
        if tax not in facts:
            continue
        series_list = []
        for c in tags_by_tax.get(tax, []):
            ser, cur = beg.concept_series(facts, tax, c)
            if ser and cur == "USD":
                series_list.append(ser)
        if not series_list:
            continue
        merged = beg.merge_series(series_list)
        q, fy = beg.split_series(merged)
        by_end = {d["end"]: d for d in q}
        for f in fy:
            prior = sorted([d for d in q if d["end"] < f["end"]
                            and d["end"] > f["end"] - pd.Timedelta(days=400)],
                           key=lambda d: d["end"])[-3:]
            if len(prior) == 3 and f["end"] not in by_end:
                by_end[f["end"]] = {"end": f["end"],
                                    "val": f["val"] - sum(x["val"] for x in prior),
                                    "filed": f["filed"]}
        qs = sorted(by_end.values(), key=lambda d: d["end"])
        out = {}
        for k in range(3, len(qs)):
            win = qs[k - 3:k + 1]
            gaps = [(win[i + 1]["end"] - win[i]["end"]).days for i in range(3)]
            if not all(60 <= g <= 125 for g in gaps):
                continue
            out[win[-1]["end"]] = (max(x["filed"] for x in win),
                                   float(sum(x["val"] for x in win)))
        if out:
            return out
    return {}


def instant_series(t, tags_by_tax):
    """[(filed, end, val)] for the USD tag with most instant entries."""
    facts = facts_of(t)
    best = []
    for tax in ("us-gaap", "ifrs-full"):
        if tax not in facts:
            continue
        for c in tags_by_tax.get(tax, []):
            ser, cur = beg.concept_series(facts, tax, c)
            if cur != "USD":
                continue
            pts = [(filed, end, val) for (start, end), (val, filed, _f)
                   in ser.items() if start is None]
            if len(pts) > len(best):
                best = pts
        if best:
            break
    return sorted(best)


def net_debt_series(t):
    """[(available_filed, value)] debt - cash, PIT by filed date."""
    total = instant_series(t, DEBT_TOTAL_TAGS)
    nc = instant_series(t, DEBT_NC_TAGS)
    cur = instant_series(t, DEBT_CUR_TAGS)
    cash = instant_series(t, CASH_TAGS)
    if not cash or not (total or nc):
        return []

    def asof(pts, filed):
        prior = [x for x in pts if x[0] <= filed]
        return prior[-1][2] if prior else None

    out = []
    for filed in sorted({x[0] for x in total + nc + cur + cash}):
        c = asof(cash, filed)
        if c is None:
            continue
        if nc:
            ncv = asof(nc, filed)
            if ncv is None:
                continue
            curv = asof(cur, filed) if cur else 0.0
            if curv is None:
                continue
            debt = ncv + curv
        else:
            debt = asof(total, filed)
            if debt is None:
                continue
        out.append((filed, float(debt - c)))
    return out


def fill_panel(series_by_end_or_list):
    """Latest value available by each cal date; a later-available older
    period never overwrites a newer period."""
    col = np.full(T, np.nan)
    items = []
    if isinstance(series_by_end_or_list, dict):
        items = [(avail, end, val) for end, (avail, val)
                 in series_by_end_or_list.items()]
    else:
        items = [(avail, avail, val) for avail, val in series_by_end_or_list]
    items.sort()
    best_end = None
    k = 0
    cur = np.nan
    for i, dt in enumerate(cal):
        while k < len(items) and items[k][0] <= dt:
            if best_end is None or items[k][1] >= best_end:
                best_end, cur = items[k][1], items[k][2]
            k += 1
        col[i] = cur
    return col


cap = np.full((T, N), np.nan)
ttm_rev = np.full((T, N), np.nan)
ttm_ni = np.full((T, N), np.nan)
ttm_ebitda = np.full((T, N), np.nan)
net_debt = np.full((T, N), np.nan)
for j, t in enumerate(universe):
    if t in ("QQQ", "SCHD", "XLE"):
        continue
    sh = h.build_shares(t)
    if sh:
        sdates = [d for d, _ in sh]
        svals = [v for _, v in sh]
        shares = np.full(T, np.nan)
        for i, dt in enumerate(cal):
            k = bisect.bisect_right(sdates, dt) - 1
            if k >= 0:
                shares[i] = svals[k]
        cap[:, j] = shares * close[:, j]
    ttm_rev[:, j] = fill_panel(ttm_by_end(t, REV_TAGS))
    ttm_ni[:, j] = fill_panel(ttm_by_end(t, NI_TAGS))
    if METRIC[t] == "ev_ebitda":
        op, da = ttm_by_end(t, OP_TAGS), ttm_by_end(t, DA_TAGS)
        joined = {e: (max(op[e][0], da[e][0]), op[e][1] + da[e][1])
                  for e in set(op) & set(da)}
        ttm_ebitda[:, j] = fill_panel(joined)
    if METRIC[t] in ("ev_sales", "ev_ebitda"):
        net_debt[:, j] = fill_panel(net_debt_series(t))

mult = np.full((T, N), np.nan)
for j, t in enumerate(universe):
    m = METRIC[t]
    if m == "none":
        continue
    ev = cap[:, j] + net_debt[:, j]
    if m == "ev_sales":
        ok = np.isfinite(ev) & (ev > 0) & np.isfinite(ttm_rev[:, j]) & (ttm_rev[:, j] > 0)
        mult[ok, j] = ev[ok] / ttm_rev[ok, j]
    elif m == "ev_ebitda":
        ok = np.isfinite(ev) & (ev > 0) & np.isfinite(ttm_ebitda[:, j]) & (ttm_ebitda[:, j] > 0)
        mult[ok, j] = ev[ok] / ttm_ebitda[ok, j]
    else:
        ok = np.isfinite(cap[:, j]) & (cap[:, j] > 0) & np.isfinite(ttm_ni[:, j]) & (ttm_ni[:, j] > 0)
        mult[ok, j] = cap[ok, j] / ttm_ni[ok, j]

cand_v_st = np.zeros((T, N), dtype=int)
cand_v_cv = np.zeros((T, N))
ratio = np.full((T, N), np.nan)
for g, members in GROUPS.items():
    if g in ("bank", "utility", "etf"):
        continue
    idx = [uix[t] for t in members]
    sub = mult[:, idx]
    with np.errstate(all="ignore"):
        med = np.nanmedian(np.where(np.isfinite(sub), sub, np.nan), axis=1)
    for jj in idx:
        r = mult[:, jj] / med
        ratio[:, jj] = r
        cand_v_st[:, jj] = np.where(np.isfinite(r) & (r <= 0.80), 1,
                                    np.where(np.isfinite(r) & (r >= 1.25), -1, 0))
        with np.errstate(all="ignore"):
            cand_v_cv[:, jj] = np.where(np.isfinite(r) & (r > 0),
                                        np.clip(-np.log(r) / np.log(1.25), -1, 1), 0.0)

# ---------------- grades: one change only (value stance) ----------------
fp = panels
f_cv = h.conviction_from_ranks(h.percentile_rank(fp["fund_score"]))
t_cv = h.conviction_from_ranks(h.percentile_rank(fp["tech_score"]))
v_cv = h.conviction_from_ranks(h.percentile_rank(fp["value_score"]))
r_cv = h.conviction_from_ranks(h.percentile_rank(fp["rot_score"]))
st5 = {"fundamental": fp["fund_stance"], "technical": fp["tech_stance"],
       "value": fp["value_stance"], "rotation": fp["rot_stance"],
       "sentiment": res["s_st"]}
cv5 = {"fundamental": f_cv, "technical": t_cv, "value": v_cv,
       "rotation": r_cv, "sentiment": res["s_cv"]}


def grade_with_value(v_st, v_conv):
    st, cv = dict(st5), dict(cv5)
    st["value"], cv["value"] = v_st, v_conv
    st["technical"] = np.zeros_like(st5["technical"])
    cv["technical"] = np.zeros_like(cv5["technical"])
    w = dict(cg.V3_W)
    w["technical"] = 0.0
    g, _votes, _summed, _w = cg.grade_stances_gen(
        st, cv, w, veto=True,
        veto_names=("fundamental", "sentiment", "value"), veto_mode="soft")
    return g


assert np.array_equal(grade_with_value(fp["value_stance"], v_cv), control_g), \
    "counterfactual reconstruction != control - stop"
candidate_g = grade_with_value(cand_v_st, cand_v_cv)
print("counterfactual (candidate machinery + control value stance) == control exactly")

# ---------------- evaluation ----------------
def evaluate(grades, cost=0.00075):
    periods, bench, prev_w = [], [], np.zeros(N)
    aplus, aa, bc, counts = [], [], [], {g: 0 for g in range(4)}
    picks = []
    for i in resets:
        g, f = grades[i], fwd20[i]
        ok = np.isfinite(f)
        med = np.nanmedian(f[ok])
        for gv in range(4):
            counts[gv] += int((g == gv).sum())
        sel = ok & (g >= ORD["A"])
        w = np.where(sel, 1.0 / max(sel.sum(), 1), 0.0)
        turn = np.abs(w - prev_w).sum()
        periods.append(float(np.nansum(w * np.where(ok, f, 0)) - cost * turn))
        picks.append([universe[j] for j in np.flatnonzero(sel)])
        prev_w = w
        bench.append(float(np.nanmean(f[ok])))
        aplus += list(f[ok & (g == ORD["A+"])] - med)
        aa += list(f[ok & (g >= ORD["A"])] - med)
        bc += list(f[ok & (g < ORD["A"])] - med)
    p, b = np.array(periods), np.array(bench)
    eq = np.cumprod(1 + p)
    dd = float((eq / np.maximum.accumulate(eq) - 1).min())

    def stats(x):
        x = np.array(x)
        return dict(n=int(len(x)), mean=float(x.mean()) if len(x) else None,
                    median=float(np.median(x)) if len(x) else None,
                    hit=float((x > 0).mean()) if len(x) else None)
    return dict(periods=[float(x) for x in p], picks=picks,
                port_total=float(eq[-1] - 1), bench_total=float(np.prod(1 + b) - 1),
                maxdd=dd, period_mean=float(p.mean()), period_std=float(p.std(ddof=1)),
                half1_mean=float(p[:half].mean()), half2_mean=float(p[half:].mean()),
                aplus_excess=stats(aplus), aa_excess=stats(aa),
                spread_aa_bc=(float(np.mean(aa) - np.mean(bc)) if aa and bc else None),
                grade_counts={cg.letter(k): v for k, v in counts.items()})


ctrl = evaluate(control_g)
cand = evaluate(candidate_g)
spread = np.array(cand["periods"]) - np.array(ctrl["periods"])


def tstat(x):
    x = np.asarray(x, dtype=float)
    if len(x) < 2 or x.std(ddof=1) == 0:
        return None
    return float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))))


# churn / attribution at resets
cells = [(i, j) for i in resets for j in range(N)]
grade_diff = [(i, j) for i, j in cells if candidate_g[i, j] != control_g[i, j]]
a_status_diff = [(i, j) for i, j in cells
                 if (candidate_g[i, j] >= ORD["A"]) != (control_g[i, j] >= ORD["A"])]
aplus_diff = [(i, j) for i, j in cells
              if (candidate_g[i, j] == ORD["A+"]) != (control_g[i, j] == ORD["A+"])]
# every differing cell must have a differing value stance (others identical
# by construction, and counterfactual above reproduces control exactly)
unattributed = [(i, j) for i, j in grade_diff
                if cand_v_st[i, j] == fp["value_stance"][i, j]]
churn_by_ticker = {}
for i, j in grade_diff:
    churn_by_ticker.setdefault(universe[j], []).append(
        f"{cal[i].date()} {cg.letter(control_g[i, j])}->{cg.letter(candidate_g[i, j])} "
        f"(value {int(fp['value_stance'][i, j]):+d}->{int(cand_v_st[i, j]):+d})")

# coverage at resets
def missing_reason(i, j):
    t = universe[j]
    if t in ("JPM", "NEE"):
        return "neutral_jpm_nee"
    if not (np.isfinite(cap[i, j]) and cap[i, j] > 0):
        return "no_cap_shares_or_close"
    m = METRIC[t]
    if m == "pe":
        if not np.isfinite(ttm_ni[i, j]):
            return "no_ttm_ni_usd"
        if ttm_ni[i, j] <= 0:
            return "ttm_ni_nonpositive"
    elif m == "ev_sales":
        if not np.isfinite(net_debt[i, j]):
            return "no_net_debt_usd"
        if cap[i, j] + net_debt[i, j] <= 0:
            return "ev_nonpositive"
        if not np.isfinite(ttm_rev[i, j]):
            return "no_ttm_rev_usd"
        if ttm_rev[i, j] <= 0:
            return "ttm_rev_nonpositive"
    elif m == "ev_ebitda":
        if not np.isfinite(net_debt[i, j]):
            return "no_net_debt_usd"
        if cap[i, j] + net_debt[i, j] <= 0:
            return "ev_nonpositive"
        if not np.isfinite(ttm_ebitda[i, j]):
            return "no_ttm_ebitda_usd"
        if ttm_ebitda[i, j] <= 0:
            return "ttm_ebitda_nonpositive"
    return "other"


non_etf = [j for j, t in enumerate(universe) if GROUP_OF[t] != "etf"]
cov_total = len(resets) * len(non_etf)
cov_finite = sum(1 for i in resets for j in non_etf if np.isfinite(mult[i, j]))
cov_excl_total = len(resets) * (len(non_etf) - 2)
cov_by_ticker, reason_counts = {}, {}
for j in non_etf:
    fin = sum(1 for i in resets if np.isfinite(mult[i, j]))
    reasons = {}
    for i in resets:
        if not np.isfinite(mult[i, j]):
            r = missing_reason(i, j)
            reasons[r] = reasons.get(r, 0) + 1
            reason_counts[r] = reason_counts.get(r, 0) + 1
    cov_by_ticker[universe[j]] = dict(group=GROUP_OF[universe[j]],
                                      metric=METRIC[universe[j]],
                                      finite=fin, resets=len(resets),
                                      pct=fin / len(resets), missing_reasons=reasons)

bars = {
    "bar1_return": cand["port_total"] > ctrl["port_total"],
    "bar2_drawdown": cand["maxdd"] >= ctrl["maxdd"] - 0.02,
    "bar3_spread_t_both_halves": (tstat(spread[:half]) or -1) > 0
                                 and (tstat(spread[half:]) or -1) > 0,
    "bar4_churn_attributed": len(unattributed) == 0,
    "bar5_coverage": cov_finite / cov_total >= 0.90,
}
out = {
    "test": 127,
    "window_resets": [str(cal[resets[0]].date()), str(cal[resets[-1]].date())],
    "n_names": N, "n_non_etf": len(non_etf), "n_resets": len(resets),
    "halves": [half, len(resets) - half],
    "reset_cells": len(cells),
    "control": {k: v for k, v in ctrl.items() if k not in ("periods", "picks")},
    "candidate": {k: v for k, v in cand.items() if k not in ("periods", "picks")},
    "paired_spread": {
        "mean_all": float(spread.mean()), "t_all": tstat(spread),
        "half1_mean": float(spread[:half].mean()), "half1_t": tstat(spread[:half]),
        "half1_n": half,
        "half2_mean": float(spread[half:].mean()), "half2_t": tstat(spread[half:]),
        "half2_n": len(resets) - half,
        "periods_control": ctrl["periods"], "periods_candidate": cand["periods"],
        "reset_dates": [str(cal[i].date()) for i in resets],
    },
    "churn": {
        "grade_diff_cells": len(grade_diff),
        "a_status_diff_cells": len(a_status_diff),
        "aplus_status_diff_cells": len(aplus_diff),
        "unattributed_cells": len(unattributed),
        "by_ticker_counts": {t: len(v) for t, v in sorted(churn_by_ticker.items())},
        "by_ticker_detail": churn_by_ticker,
    },
    "coverage": {
        "finite": cov_finite, "total_non_etf_name_resets": cov_total,
        "pct": cov_finite / cov_total,
        "pct_excl_jpm_nee": cov_finite / cov_excl_total,
        "jpm_nee": "neutral both arms; counted missing in headline pct",
        "missing_reason_counts": reason_counts,
        "by_ticker": cov_by_ticker,
    },
    "bars": bars,
    "pass_all": all(bars.values()),
    "groups": GROUPS, "metric": METRIC,
}
with open(os.path.join(HERE, "summary.json"), "w") as fh:
    json.dump(out, fh, indent=1)

def pct(x):
    return f"{x:+.2%}" if x is not None else "n/a"

lines = [
    "# Test #127 results — per-ticker valuation metric",
    "",
    f"Window: {len(resets)} resets {cal[resets[0]].date()}..{cal[resets[-1]].date()} "
    f"(halves {half}/{len(resets) - half}), {N} names ({len(non_etf)} non-ETF), "
    f"{len(cells)} reset cells. Sleeve: EW A/A+, 7.5bp/side, fwd 20 sessions.",
    f"Control = old live C5-V3 from snapshot code (log TTM P/S vs sides+size, "
    f"value weight 3). Candidate = registered trailing per-ticker metric, "
    f"0.80/1.25x group-median stance, JPM/NEE+ETFs neutral.",
    "",
    f"- Control: total {pct(ctrl['port_total'])}, maxDD {ctrl['maxdd']:.2%}, "
    f"period mean {pct(ctrl['period_mean'])}, halves {pct(ctrl['half1_mean'])}/{pct(ctrl['half2_mean'])}, "
    f"grades {ctrl['grade_counts']}, A+ excess n={ctrl['aplus_excess']['n']} "
    f"{pct(ctrl['aplus_excess']['mean'])}, A/A+ excess n={ctrl['aa_excess']['n']} {pct(ctrl['aa_excess']['mean'])}.",
    f"- Candidate: total {pct(cand['port_total'])}, maxDD {cand['maxdd']:.2%}, "
    f"period mean {pct(cand['period_mean'])}, halves {pct(cand['half1_mean'])}/{pct(cand['half2_mean'])}, "
    f"grades {cand['grade_counts']}, A+ excess n={cand['aplus_excess']['n']} "
    f"{pct(cand['aplus_excess']['mean'])}, A/A+ excess n={cand['aa_excess']['n']} {pct(cand['aa_excess']['mean'])}.",
    f"- Dumb baseline (universe EW): total {pct(ctrl['bench_total'])}.",
    f"- Paired spread candidate-control: mean {pct(float(spread.mean()))}/period, "
    f"t={tstat(spread):.3f} (n={len(spread)}); half1 mean {pct(float(spread[:half].mean()))} "
    f"t={tstat(spread[:half]):.3f} (n={half}); half2 mean {pct(float(spread[half:].mean()))} "
    f"t={tstat(spread[half:]):.3f} (n={len(resets) - half}).",
    f"- Churn: {len(grade_diff)} grade-diff cells of {len(cells)}, "
    f"{len(a_status_diff)} A-status flips, {len(aplus_diff)} A+-status flips, "
    f"{len(unattributed)} unattributed (counterfactual reproduces control exactly).",
    f"- Coverage: {cov_finite}/{cov_total} = {cov_finite / cov_total:.2%} finite "
    f"({cov_finite / cov_excl_total:.2%} excl. JPM/NEE). Missing reasons: {reason_counts}.",
    "",
    "## Bars",
    f"1. Return candidate > control: {'PASS' if bars['bar1_return'] else 'FAIL'} "
    f"({pct(cand['port_total'])} vs {pct(ctrl['port_total'])}).",
    f"2. MaxDD no worse by >2pp: {'PASS' if bars['bar2_drawdown'] else 'FAIL'} "
    f"({cand['maxdd']:.2%} vs {ctrl['maxdd']:.2%}, diff {cand['maxdd'] - ctrl['maxdd']:+.2%}).",
    f"3. Spread t > 0 both halves: {'PASS' if bars['bar3_spread_t_both_halves'] else 'FAIL'} "
    f"(t1={tstat(spread[:half]):.3f}, t2={tstat(spread[half:]):.3f}).",
    f"4. Churn attributable to value only: {'PASS' if bars['bar4_churn_attributed'] else 'FAIL'} "
    f"({len(unattributed)} unattributed of {len(grade_diff)}).",
    f"5. Coverage >= 90%: {'PASS' if bars['bar5_coverage'] else 'FAIL'} "
    f"({cov_finite / cov_total:.2%} headline, {cov_finite / cov_excl_total:.2%} excl. JPM/NEE).",
    "",
    f"VERDICT: {'PASS all bars' if out['pass_all'] else 'FAIL'} "
    f"(formulation as registered; adoption is Ani's decision).",
    "",
    "Per-ticker coverage and churn detail: summary.json.",
]
with open(os.path.join(HERE, "RESULTS.md"), "w") as fh:
    fh.write("\n".join(lines) + "\n")
print("\n".join(lines))
