#!/usr/bin/env python3
"""
Grading-system test — Ani's GitHub repo grading rule against our rotation gate.
Paper only. No trades placed.

THE SYSTEM (from https://github.com/MallyaAni/PersonalAssistant,
backend/agents/trading/desk/grading.py + analyst files, cloned at /tmp/pa-repo):
- Grade A+/A/B/C from weighted analyst votes: fundamental 1.0, technical 1.0,
  sentiment 1.0, value 3.0, rotation 0.5. A+ = bullish release (sentiment
  bullish) and votes >= 2; A = votes >= 2, or release-bullish with votes >= 1,
  or fundamental+technical both bullish with votes >= 1.5; B = votes >= 0.5;
  else C. Any bearish core analyst caps the grade at B (veto). Entry only at
  A/A+, flat sizing (A+ = A = full position, B = 0, C = not a candidate),
  reset every 20 sessions, rotate out of anything below A. Park SPY when flat.

APPROACH USED: approach 2 (replication). The repo's own desk code could not
be run directly: its analysts read the repo's own point-in-time data layers
(EDGAR feature store, DeepSeek release-tone layer, side/basket definitions)
which are not in this workspace and are not shippable inputs. Each analyst's
stance rule was therefore replicated from its source file (cited below) using
yfinance price data (data/prices/) and SEC EDGAR company facts (data/edgar/),
point-in-time only. What was replicated vs approximated vs missing is listed
per analyst in the report and in REPLICATION below.

SENTIMENT IS MISSING. The sentiment analyst reads a DeepSeek reader's tone
scores of earnings press releases (guidance, demand, guidance change,
pricing) — a data layer we cannot source point-in-time. Per the task, the
grade runs WITHOUT sentiment, weights rescaled per the repo's own
analyst_weights logic, and the variant is labelled "no-sentiment". Consequence:
A+ is unreachable (it requires a bullish release), and the A rule's
release-bullish branch cannot fire. The grade is effectively A/B/C here.
That is a real limitation of this test, stated not hidden: the repo's own
numbers include the sentiment analyst, this test does not.

SIDES (for value peers and rotation): the repo's book splits AI vs software.
Our 55-ticker universe has no side file, so sides are defined here, fixed in
advance, from the watchlist tiers:
- AI side (builders / chips / memory / neocloud): IREN, CRWV, NBIS, APLD,
  CIFR, WULF, CORZ, NVDA, AMD, AVGO, MU, WDC, STX, SNDK, TSM, ASML, LRCX,
  AMAT, KLAC, ARM, PLTR, ORCL (22 names)
- SOFTWARE side: MSFT, GOOGL, META, AAPL, SNPS, CDNS, ANET, CLS, ETN, CRDO,
  COHR (11 names)
- NO SIDE (ETFs, defensives, energy, industrials, banks, etc.): everything
  else — they get no value score and no rotation vote, exactly as the repo
  treats names with no side (eligible=False).

VARIANTS (all $10k, 7.5 bps/side, window 2022-10-03-2026-11-06, 53 tradeable
names = all 55 except SPY (park) and VIXY, single position, tie-break by the
repo's summed conviction, reset every 20 sessions, park SPY):
  H1: Grade system as installed (value 3, veto on) — no-sentiment
  H2: Same, equal weights (value 1) — control
  H3: Best of H1/H2 on the tune period only, as an 80% SPY / 20% sleeve blend
WALK-FORWARD: tune 2022-10-03-2024-12-31, test 2025-01-02-2026-11-06 unseen.
A variant passes only if it passes the gate on the test period AND overall.
Gate: beat BOTH SPY and QQQ total return overall AND in >=2 of 3 sub-periods,
maxDD no worse than SPY by >5pp, Sharpe >= SPY.
"""
import sys, json, os
sys.path.insert(0, "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files")
import pandas as pd, numpy as np
import build_edgar_gate as beg

DATA = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/prices"
EDGAR = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/data/edgar"
OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST = 0.00075
START_CAP = 10000.0
TICKERS = ["IREN","QQQ","WULF","CIFR","CORZ","APLD","NBIS","CRWV","MSFT","AAPL","ANET","SNPS","CDNS","GOOGL","META","TSM","ETN","COHR","AMD","AVGO","NVDA","MU","STX","WDC","SNDK","LRCX","ASML","PLTR","ORCL","AMAT","KLAC","CRDO","CLS","VIXY","SPY","KO","PG","JNJ","NEE","HD","WMT","GE","COST","LIN","LLY","SCHD","JPM","UNH","SLB","COP","EOG","CVX","XOM","CAT","XLE","ARM"]
UNIVERSE = [t for t in TICKERS if t not in ("SPY", "VIXY")]
AI_SIDE = ["IREN","CRWV","NBIS","APLD","CIFR","WULF","CORZ","NVDA","AMD","AVGO","MU","WDC","STX","SNDK","TSM","ASML","LRCX","AMAT","KLAC","ARM","PLTR","ORCL"]
SW_SIDE = ["MSFT","GOOGL","META","AAPL","SNPS","CDNS","ANET","CLS","ETN","CRDO","COHR"]
SIDES = {t: "ai" for t in AI_SIDE} | {t: "software" for t in SW_SIDE}

REPLICATION = {
 "fundamental": "REPLICATED from desk/fundamental.py + market/edgar.py: score = mean of cross-sectional percentile ranks of log revenue YoY, log revenue QoQ, revenue acceleration (YoY less prior quarter YoY), quarterly gross margin; >=2 legs required, else no score. Quarterly revenue / gross profit from cached SEC EDGAR company facts, point-in-time by filed date, Q4 = FY minus three 10-Qs, same parsing/validation rules as build_edgar_gate.py (earliest-filed periodic filing wins, derived GP only where it validates, UNH/CIFR/SLB derived-GP exclusion).",
 "technical": "REPLICATED from desk/technical.py + market/levels.py + market/baselines.py: score = rank_blend(weekly_trend, daily_trend, residual momentum 120 skip 21, fade) where fade = -band_position (STRETCH_LEG='band' as installed); when the AI basket's 60-session return is positive, fade is replaced by range_position_60. Weekly trend = close above rising weekly 21 EMA (-1/0/1); daily trend = 21 EMA above 50 and rising. Residual momentum uses trailing 120-session beta vs SPY, clipped 0-3, 1 where unknown.",
 "value": "REPLICATED from desk/value.py (opine, v1) + market/valuation.py: score = size-neutral cheapness of log price/sales vs side peers (relative to side median, blended with the same comparison against similar-size names via rank_blend, falling back to the peer view where the size view is empty). TTM revenue from EDGAR quarters; shares outstanding from EDGAR (CommonStockSharesOutstanding instant, fallback weighted-average basic shares); market cap = shares x close. Eligible only for names with a side.",
 "sentiment": "MISSING — desk/sentiment.py reads a DeepSeek reader's tone scores of earnings press releases, a data layer that cannot be sourced point-in-time here. Grade runs WITHOUT sentiment; weights rescaled per grading.analyst_weights; A+ unreachable. Variant labelled no-sentiment.",
 "rotation": "REPLICATED from desk/regime.py: rotation score = 60-session trailing sum of the AI basket's residual log returns minus the software basket's, times +1 (AI) / -1 (software); signed=False (installed behaviour: percentile ranks of the two-valued score). Rotation is blanked (NaN) on sessions where AI participation (median log dollar-volume trend, 20d vs 250d) sits below its trailing-500-session median, exactly as _judge sets selection confidence < 1.",
}

# ---------------- prices ----------------
def load(t):
    df = pd.read_csv(f"{DATA}/{t}.csv", index_col=0, parse_dates=True)
    return df[~df.index.duplicated(keep="last")].sort_index()

prices, adj, vols, highs, lows = {}, {}, {}, {}, {}
for t in TICKERS:
    df = load(t)
    prices[t] = df["Close"]; adj[t] = df["Adj Close"] if "Adj Close" in df else df["Close"]
    vols[t] = df["Volume"]; highs[t] = df["High"]; lows[t] = df["Low"]
cal = prices["SPY"].index
T = len(cal)
N = len(UNIVERSE)
uix = {t: j for j, t in enumerate(UNIVERSE)}
print(f"calendar {cal[0].date()}..{cal[-1].date()} sessions={T} universe={N}", flush=True)
assert abs(float(prices["SPY"].loc["2025-10-27"]) - 685.24) < 0.05
assert abs(float(prices["SPY"].loc["2026-11-06"]) - 735.29) < 0.05

def panel(series_dict):
    return np.column_stack([series_dict[t].reindex(cal).values.astype(float) for t in UNIVERSE])
CLOSE = panel(prices); ADJ = panel(adj); VOL = panel(vols)
HIGH = panel(highs); LOW = panel(lows)
SPY_ADJ = adj["SPY"].reindex(cal).values.astype(float)
SPY_CLOSE = prices["SPY"].reindex(cal).values.astype(float)
# adjusted high/low (same factor as levels.py)
with np.errstate(all="ignore"):
    factor = np.where(CLOSE > 0, ADJ / CLOSE, np.nan)
HIGH_A = HIGH * factor; LOW_A = LOW * factor
LOGRET = np.full_like(ADJ, np.nan)
LOGRET[1:] = np.log(ADJ[1:] / ADJ[:-1])
SPY_LOGRET = np.full(T, np.nan)
SPY_LOGRET[1:] = np.log(SPY_ADJ[1:] / SPY_ADJ[:-1])

def ema_arr(x, n):
    return pd.DataFrame(x).ewm(span=n, adjust=False).mean().values

# ---------------- EDGAR quarterly series ----------------
EXCLUDE_DERIVED = {"UNH", "CIFR", "SLB"}
def build_quarters(t):
    """Return list of {end, rev, ni, gp, filed} quarterly dicts, PIT by filed date.
    Same parsing as build_edgar_gate.build_timeline (quarterly 10-Q + FY-derived Q4)."""
    try:
        raw = json.load(open(f"{EDGAR}/{t}.json"))
    except Exception:
        return [], "no EDGAR file"
    facts = raw.get("facts", {})
    taxonomy = None; rev_series = None
    for tax, rev_cands in (("us-gaap", beg.REV_CANDS), ("ifrs-full", beg.REV_CANDS_IFRS)):
        if tax not in facts:
            continue
        cand = []
        for c in rev_cands:
            s, cur = beg.concept_series(facts, tax, c)
            cand.append((c, s, cur))
        scored = sorted(((len(beg.split_series(s)[0]), c, s, cur) for c, s, cur in cand), reverse=True)
        ni_s = beg.merge_series([beg.concept_series(facts, tax, c)[0] for c in (["NetIncomeLoss","ProfitLoss"] if tax=="us-gaap" else ["ProfitLoss"])])
        ni_q, ni_fy = beg.split_series(ni_s)
        if scored and scored[0][0] > 0 and (len(ni_q) > 0 or len(ni_fy) > 0):
            taxonomy = tax
            rev_series = beg.merge_series([s for _, _, s, _ in sorted(scored, key=lambda x: -x[0])])
            break
        _, ni_fy2 = beg.split_series(ni_s)
        if ni_fy2:
            for c, s, cur in cand:
                _, fy = beg.split_series(s)
                if fy:
                    taxonomy = tax
                    rev_series = beg.merge_series([s for _, _, s, _ in scored])
                    break
        if taxonomy:
            break
    if taxonomy is None:
        return [], "no usable revenue+net-income facts"
    ni_cands = ["NetIncomeLoss","ProfitLoss"] if taxonomy=="us-gaap" else ["ProfitLoss"]
    ni_s = beg.merge_series([beg.concept_series(facts, taxonomy, c)[0] for c in ni_cands])
    gp_s, _ = beg.concept_series(facts, taxonomy, "GrossProfit")
    cost_cands = beg.COST_CANDS if taxonomy=="us-gaap" else beg.COST_CANDS_IFRS
    scored_cost = sorted(((len(beg.split_series(beg.concept_series(facts, taxonomy, c)[0])[0]), c, beg.concept_series(facts, taxonomy, c)[0]) for c in cost_cands), key=lambda x: -x[0])
    cost_s = beg.merge_series([s for _, _, s in scored_cost])
    if t in EXCLUDE_DERIVED and len(beg.split_series(gp_s)[0]) == 0 and len(beg.split_series(gp_s)[1]) == 0:
        return [], "derived GP excluded (does not match filer)"
    gp_q, gp_fy = beg.split_series(gp_s)
    rev_q, rev_fy = beg.split_series(rev_series)
    ni_q, ni_fy = beg.split_series(ni_s)
    cost_q, cost_fy = beg.split_series(cost_s)
    rev_by = {d["end"]: d for d in rev_q}; ni_by = {d["end"]: d for d in ni_q}
    gp_by = {d["end"]: d for d in gp_q}; cost_by = {d["end"]: d for d in cost_q}
    allow_derived = True
    if (len(gp_q) > 0 or len(gp_fy) > 0):
        diffs = []
        for end in sorted(set(rev_by) & set(gp_by) & set(cost_by)):
            if gp_by[end]["val"]:
                diffs.append(abs((rev_by[end]["val"] - cost_by[end]["val"]) - gp_by[end]["val"]) / abs(gp_by[end]["val"]))
        if len(diffs) >= 10 and diffs and sum(1 for d in diffs if d <= 0.005)/len(diffs) < 0.5:
            allow_derived = False
    quarters = []
    for end in sorted(set(rev_by) | set(ni_by)):
        if end not in rev_by or end not in ni_by:
            continue
        gp = gp_by[end]["val"] if end in gp_by else (rev_by[end]["val"] - cost_by[end]["val"] if (allow_derived and end in cost_by) else None)
        quarters.append({"end": end, "rev": rev_by[end]["val"], "ni": ni_by[end]["val"], "gp": gp, "filed": rev_by[end]["filed"]})
    rev_fy_by = {d["end"]: d for d in rev_fy}; ni_fy_by = {d["end"]: d for d in ni_fy}
    gp_fy_by = {d["end"]: d for d in gp_fy}; cost_fy_by = {d["end"]: d for d in cost_fy}
    fys = []
    for end in sorted(set(rev_fy_by) & set(ni_fy_by)):
        gp = gp_fy_by[end]["val"] if end in gp_fy_by else (rev_fy_by[end]["val"] - cost_fy_by[end]["val"] if (allow_derived and end in cost_fy_by) else None)
        fys.append({"end": end, "rev": rev_fy_by[end]["val"], "ni": ni_fy_by[end]["val"], "gp": gp, "filed": rev_fy_by[end]["filed"]})
    qends = {d["end"] for d in quarters}
    for fy in fys:
        end = fy["end"]
        prior = sorted([d for d in quarters if d["end"] < end and d["end"] > end - pd.Timedelta(days=400)], key=lambda d: d["end"])[-3:]
        if len(prior) == 3 and end not in qends:
            gp4 = fy["gp"] - sum(p["gp"] for p in prior) if (fy["gp"] is not None and all(p["gp"] is not None for p in prior)) else None
            quarters.append({"end": end, "rev": fy["rev"] - sum(p["rev"] for p in prior),
                             "ni": fy["ni"] - sum(p["ni"] for p in prior), "gp": gp4, "filed": fy["filed"]})
    quarters.sort(key=lambda d: d["end"])
    return quarters, "ok"

def build_shares(t):
    """Point-in-time shares outstanding: (dates, values) forward-filled by filed date.
    Instant CommonStockSharesOutstanding first; fallback weighted-average basic shares."""
    try:
        raw = json.load(open(f"{EDGAR}/{t}.json"))
    except Exception:
        return None
    facts = raw.get("facts", {})
    pts = []
    for tax in ("us-gaap", "ifrs-full"):
        node = facts.get(tax, {}).get("CommonStockSharesOutstanding", {})
        for unit, entries in node.get("units", {}).items():
            for e in entries:
                if e.get("form") in beg.PERIODIC_FORMS:
                    try:
                        pts.append((pd.Timestamp(e["filed"]), float(e["val"])))
                    except Exception:
                        pass
        if pts:
            break
    if not pts:
        for tax in ("us-gaap", "ifrs-full"):
            node = facts.get(tax, {}).get("WeightedAverageNumberOfSharesOutstandingBasic", {})
            for unit, entries in node.get("units", {}).items():
                for e in entries:
                    if e.get("form") in beg.PERIODIC_FORMS and e.get("start"):
                        try:
                            pts.append((pd.Timestamp(e["filed"]), float(e["val"])))
                        except Exception:
                            pass
            if pts:
                break
    if not pts:
        return None
    pts.sort()
    return pts

QUARTERS, SHARES, EDGAR_NOTE = {}, {}, {}
for t in UNIVERSE:
    q, note = build_quarters(t)
    QUARTERS[t] = q; EDGAR_NOTE[t] = note
    SHARES[t] = build_shares(t)
print("EDGAR quarters:", {t: len(QUARTERS[t]) for t in UNIVERSE if QUARTERS[t]}, flush=True)
print("no quarters:", [t for t in UNIVERSE if not QUARTERS[t]], flush=True)
print("no shares:", [t for t in UNIVERSE if SHARES[t] is None], flush=True)

# Per-session fundamental legs + TTM revenue + shares, PIT by filed date.
def latest_idx(filed_dates, session_date):
    import bisect
    i = bisect.bisect_right(filed_dates, session_date) - 1
    return i

FUND_LEGS = {k: np.full((T, N), np.nan) for k in ("yoy", "qoq", "accel", "gm")}
TTM_REV = np.full((T, N), np.nan)
SH_OUT = np.full((T, N), np.nan)
for j, t in enumerate(UNIVERSE):
    qs = QUARTERS[t]
    if not qs:
        continue
    filed = [q["filed"] for q in qs]
    revs = np.array([q["rev"] for q in qs], dtype=float)
    gps = np.array([q["gp"] if q["gp"] is not None else np.nan for q in qs], dtype=float)
    for i, dt in enumerate(cal):
        k = latest_idx(filed, dt)
        if k < 0:
            continue
        if k >= 5:
            with np.errstate(all="ignore"):
                if revs[k] > 0 and revs[k-4] > 0:
                    FUND_LEGS["yoy"][i, j] = np.log(revs[k] / revs[k-4])
                if revs[k] > 0 and revs[k-1] > 0:
                    FUND_LEGS["qoq"][i, j] = np.log(revs[k] / revs[k-1])
                yoy = FUND_LEGS["yoy"][i, j]
                if np.isfinite(yoy) and revs[k-1] > 0 and revs[k-5] > 0:
                    FUND_LEGS["accel"][i, j] = yoy - np.log(revs[k-1] / revs[k-5])
        if revs[k] > 0 and np.isfinite(gps[k]):
            FUND_LEGS["gm"][i, j] = gps[k] / revs[k]
        if k >= 3:
            TTM_REV[i, j] = float(np.sum(revs[k-3:k+1]))
    sh = SHARES[t]
    if sh:
        sdates = [d for d, _ in sh]; svals = [v for _, v in sh]
        for i, dt in enumerate(cal):
            k = latest_idx(sdates, dt)
            if k >= 0:
                SH_OUT[i, j] = svals[k]
print("fundamental legs built", flush=True)

# ---------------- shared opinion machinery (desk/opinions.py, exact) ----------------
def average_rank(values):
    order = np.argsort(values, kind="mergesort")
    sv = values[order]
    ranks = np.empty(len(values), dtype=float)
    i = 0
    while i < len(values):
        j = i
        while j + 1 < len(values) and sv[j+1] == sv[i]:
            j += 1
        ranks[order[i:j+1]] = (i + j) / 2.0
        i = j + 1
    return ranks

def percentile_rank(scores):
    out = np.full_like(scores, np.nan, dtype=float)
    for t in range(scores.shape[0]):
        row = scores[t]; known = np.isfinite(row); n = int(known.sum())
        if n < 2:
            continue
        out[t, known] = average_rank(row[known]) / (n - 1)
    return out

def rank_blend(*mats):
    ranked = [percentile_rank(m) for m in mats]
    return np.mean(np.stack(ranked, axis=0), axis=0)

def stances_from_ranks(ranks, fraction=0.3):
    out = np.zeros(ranks.shape, dtype=int)
    known = np.isfinite(ranks)
    out[known & (ranks >= 1.0 - fraction)] = 1
    out[known & (ranks <= fraction)] = -1
    return out

def persist(raw, sessions=3):
    if sessions <= 1 or raw.shape[0] == 0:
        return raw
    held = raw.copy(); run = np.ones(raw.shape[1], dtype=int)
    for t in range(1, raw.shape[0]):
        run = np.where(raw[t] == raw[t-1], run + 1, 1)
        held[t] = np.where(run >= sessions, raw[t], held[t-1])
    return held

def conviction_from_ranks(ranks, sharpness=2.0):
    centred = np.clip((ranks - 0.5) * 2.0, -1.0, 1.0)
    with np.errstate(all="ignore"):
        return np.sign(centred) * np.abs(centred) ** (1.0 / sharpness)

def opinion(scores):
    """Return (stances, conviction) for one analyst's (T, N) score panel."""
    ranks = percentile_rank(scores)
    return persist(stances_from_ranks(ranks)), conviction_from_ranks(ranks)

def trailing_sum(x, length, skip=0):
    known = np.isfinite(x); filled = np.where(known, x, 0.0)
    cum = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(filled, axis=0)])
    cnt = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(known, axis=0)])
    out = np.full_like(x, np.nan, dtype=float)
    for t in range(length + skip - 1, x.shape[0]):
        end = t - skip + 1; start = end - length
        complete = (cnt[end] - cnt[start]) == length
        out[t] = np.where(complete, cum[end] - cum[start], np.nan)
    return out

# ---------------- fundamental analyst ----------------
def fund_score():
    legs = [FUND_LEGS[k] for k in ("yoy", "qoq", "accel", "gm")]
    ranked = np.stack([percentile_rank(leg) for leg in legs], axis=0)
    known = np.isfinite(ranked).sum(axis=0)
    with np.errstate(all="ignore"):
        scores = np.where(known >= 2, np.nanmean(ranked, axis=0), np.nan)
    return scores
FUND_SCORE = fund_score()
print("fundamental score: finite share", float(np.isfinite(FUND_SCORE).mean()), flush=True)

# ---------------- technical analyst ----------------
def weekly_ema_series(close_col, n=21):
    s = pd.Series(close_col, index=cal)
    wk = s.resample("W-FRI").last()
    return wk.ewm(span=n, adjust=False).mean().reindex(cal, method="ffill").values

def slope(x, n=5):
    out = np.full_like(x, np.nan, dtype=float)
    with np.errstate(all="ignore"):
        out[n:] = (x[n:] - x[:-n]) / np.abs(x[:-n])
    return out

E21 = ema_arr(CLOSE, 21); E50 = ema_arr(CLOSE, 50)
W21 = np.column_stack([weekly_ema_series(CLOSE[:, j]) for j in range(N)])
W21_SLOPE = slope(W21); E21_SLOPE = slope(E21)
with np.errstate(all="ignore"):
    WEEKLY_TREND = np.where((CLOSE > W21) & (W21_SLOPE > 0), 1.0, np.where((CLOSE < W21) & (W21_SLOPE < 0), -1.0, 0.0))
    WEEKLY_TREND = np.where(np.isfinite(W21_SLOPE), WEEKLY_TREND, np.nan)
    DAILY_TREND = np.where((E21 > E50) & (E21_SLOPE > 0), 1.0, np.where((E21 < E50) & (E21_SLOPE < 0), -1.0, 0.0))
    DAILY_TREND = np.where(np.isfinite(E50), DAILY_TREND, np.nan)

def rolling_beta(logret, mkt, lookback=120):
    # trailing beta vs SPY, window ending at t, min_periods=lookback; 1 where unknown; clip 0..3
    own = pd.DataFrame(logret); m = pd.Series(mkt)
    cov = own.rolling(lookback, min_periods=lookback).cov(m)
    var = m.rolling(lookback, min_periods=lookback).var()
    beta = cov.div(var, axis=0).values
    beta = np.where(np.isfinite(beta), beta, 1.0)
    return np.clip(beta, 0.0, 3.0)

BETA = rolling_beta(LOGRET, SPY_LOGRET)
RESID = LOGRET - BETA * SPY_LOGRET[:, None]
def residual_momentum(length=120, skip=21):
    out = np.full_like(RESID, np.nan, dtype=float)
    for t in range(length + skip, T):
        window = RESID[t - length - skip + 1: t - skip + 1]
        spread = window.std(axis=0)
        with np.errstate(all="ignore"):
            out[t] = np.where(spread > 0, window.sum(axis=0) / spread, np.nan)
    return out
MOM = residual_momentum()

def band_position(close, window=20, deviations=2.0):
    out = np.full(close.shape, np.nan, dtype=float)
    for t in range(window - 1, close.shape[0]):
        piece = close[t - window + 1: t + 1]
        with np.errstate(all="ignore"):
            middle = np.nanmean(piece, axis=0); spread = np.nanstd(piece, axis=0)
        width = 2.0 * deviations * spread
        with np.errstate(all="ignore", divide="ignore"):
            pos = (close[t] - (middle - deviations * spread)) / width
        out[t] = np.where(np.isfinite(width) & (width > 0), pos, np.nan)
    return out
BAND = band_position(CLOSE)

def rolling_extreme(x, n, largest=True):
    out = np.full_like(x, np.nan, dtype=float)
    for t in range(n - 1, x.shape[0]):
        piece = x[t - n + 1: t + 1]
        with np.errstate(all="ignore"):
            out[t] = np.nanmax(piece, axis=0) if largest else np.nanmin(piece, axis=0)
    return out
HIGH60 = rolling_extreme(HIGH_A, 60, True); LOW60 = rolling_extreme(LOW_A, 60, False)
with np.errstate(all="ignore"):
    RANGE60 = (CLOSE - LOW60) / (HIGH60 - LOW60)

def fill_most_stretched(measure, close):
    with np.errstate(all="ignore"):
        worst = np.max(np.where(np.isfinite(measure), measure, -np.inf), axis=1)
    worst = np.where(np.isfinite(worst), worst, 0.0)
    return np.where(np.isfinite(measure) | ~np.isfinite(close), measure, worst[:, None])
FADE = -fill_most_stretched(BAND, ADJ)

AI_IDX = [uix[t] for t in AI_SIDE]; SW_IDX = [uix[t] for t in SW_SIDE]
def basket_logret(idx):
    return np.nanmean(LOGRET[:, idx], axis=1)
AI_DAILY = basket_logret(AI_IDX)
AI_TREND60 = trailing_sum(AI_DAILY[:, None], 60)[:, 0]
up = np.isfinite(AI_TREND60) & (AI_TREND60 > 0)
TECH_FALLING = rank_blend(WEEKLY_TREND, DAILY_TREND, MOM, FADE)
TECH_RISING = rank_blend(WEEKLY_TREND, DAILY_TREND, MOM, RANGE60)
TECH_SCORE = np.where(up[:, None], TECH_RISING, TECH_FALLING)
print("technical score: finite share", float(np.isfinite(TECH_SCORE).mean()),
      "| AI-trend up share", float(np.nanmean(up)), flush=True)

# ---------------- value analyst ----------------
CAP = SH_OUT * CLOSE
with np.errstate(all="ignore"):
    PS = np.log(np.where(TTM_REV > 0, CAP / np.where(TTM_REV > 0, TTM_REV, np.nan), np.nan))
ELIGIBLE = np.array([t in SIDES for t in UNIVERSE])
GROUP_IDS = np.array([0 if SIDES.get(t) == "ai" else (1 if SIDES.get(t) == "software" else -1) for t in UNIVERSE])
def relative_to_group(values, groups, min_peers=3):
    out = np.full(values.shape, np.nan, dtype=float)
    for t in range(values.shape[0]):
        row, ids = values[t], groups[t]
        for label in np.unique(ids[ids >= 0]):
            members = (ids == label) & np.isfinite(row)
            if members.sum() >= min_peers:
                out[t, members] = row[members] - np.median(row[members])
    return out
def size_groups(cap, eligible, buckets=3, min_peers=3):
    ids = np.full(cap.shape, -1, dtype=int)
    for t in range(cap.shape[0]):
        known = np.flatnonzero(np.isfinite(cap[t]) & eligible)
        if len(known) < buckets * min_peers:
            continue
        order = known[np.argsort(cap[t, known])]
        for i, column in enumerate(order):
            ids[t, column] = min(buckets - 1, i * buckets // len(order))
    return ids
def cheapness(multiple, peer_groups, cap, eligible):
    against_peers = -relative_to_group(multiple, peer_groups)
    against_size = -relative_to_group(multiple, size_groups(cap, eligible))
    blended = rank_blend(against_peers, against_size)
    return np.where(np.isfinite(blended), blended, against_peers)
GROUPS_T = np.broadcast_to(GROUP_IDS[None, :], (T, N))
VALUE_SCORE = cheapness(PS, GROUPS_T, CAP, ELIGIBLE)
VALUE_SCORE = np.where(ELIGIBLE[None, :], VALUE_SCORE, np.nan)
print("value score: finite share", float(np.isfinite(VALUE_SCORE).mean()), flush=True)

# ---------------- rotation analyst ----------------
with np.errstate(all="ignore"):
    DOLLAR = np.log(np.where(VOL > 0, VOL, np.nan) * CLOSE)
def trailing_mean(x, n):
    out = np.full_like(x, np.nan, dtype=float)
    for t in range(n - 1, x.shape[0]):
        out[t] = np.nanmean(x[t - n + 1: t + 1], axis=0)
    return out
PART = trailing_mean(DOLLAR, 20) - trailing_mean(DOLLAR, 250)
AI_PART = np.nanmedian(np.where(np.isin(np.arange(N), AI_IDX)[None, :], PART, np.nan), axis=1)
def trailing_percentile(x, history=500, min_past=20):
    out = np.full(len(x), np.nan)
    for t in range(len(x)):
        past = x[max(0, t - history): t]
        past = past[np.isfinite(past)]
        if len(past) < min_past or not np.isfinite(x[t]):
            continue
        out[t] = float((past < x[t]).mean())
    return out
PART_PCT = trailing_percentile(AI_PART)
CONF = np.where(np.isfinite(PART_PCT) & (PART_PCT >= 0.5), 1.0, 0.5)
SW_DAILY = basket_logret(SW_IDX)
SPREAD = trailing_sum((AI_DAILY - SPY_LOGRET)[:, None], 60)[:, 0] - trailing_sum((SW_DAILY - SPY_LOGRET)[:, None], 60)[:, 0]
SIDE_SIGN = np.array([1.0 if SIDES.get(t) == "ai" else (-1.0 if SIDES.get(t) == "software" else np.nan) for t in UNIVERSE])
ROT_SCORE = SPREAD[:, None] * SIDE_SIGN[None, :]
ROT_SCORE = np.where((CONF < 1.0)[:, None], np.nan, ROT_SCORE)
print("rotation: gated (confidence<1) share", float(np.mean(CONF < 1.0)),
      "| spread finite share", float(np.isfinite(SPREAD).mean()), flush=True)

# ---------------- opinions -> stances + conviction ----------------
F_ST, F_CV = opinion(FUND_SCORE)
T_ST, T_CV = opinion(TECH_SCORE)
V_ST, V_CV = opinion(VALUE_SCORE)
R_ST, R_CV = opinion(ROT_SCORE)
print("stance shares (bullish/neutral/bearish):")
for name, st in (("fundamental", F_ST), ("technical", T_ST), ("value", V_ST), ("rotation", R_ST)):
    print(f"  {name}: bull {float((st==1).mean()):.3f} neut {float((st==0).mean()):.3f} bear {float((st==-1).mean()):.3f}", flush=True)

# ---------------- grading (desk/grading.py grade_stances, exact) ----------------
ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
GRADES = ("A+", "A", "B", "C")
def analyst_weights(weights, names):
    equal = {n: 0.5 if n == "rotation" else 1.0 for n in names}
    if not weights:
        return equal
    raw = {n: float(weights.get(n, equal[n])) for n in names}
    scale = sum(equal.values()) / max(sum(raw.values()), 1e-12)
    return {n: w * scale for n, w in raw.items()}

def grade_panel(weights, veto=True):
    names = ("fundamental", "technical", "value", "rotation")
    stances = {"fundamental": F_ST, "technical": T_ST, "value": V_ST, "rotation": R_ST}
    convs = {"fundamental": F_CV, "technical": T_CV, "value": V_CV, "rotation": R_CV}
    w = analyst_weights(weights, names)
    votes = np.zeros((T, N))
    for n in names:
        votes = votes + w[n] * stances[n]
    grades = np.zeros((T, N), dtype=int)
    release_bullish = np.zeros((T, N), dtype=bool)  # no sentiment analyst
    both_bullish = (F_ST == 1) & (T_ST == 1)
    grades[votes >= 0.5] = ORD["B"]
    a_grade = (votes >= 2) | (release_bullish & (votes >= 1)) | (both_bullish & (votes >= 1.5))
    grades[a_grade] = ORD["A"]
    grades[release_bullish & (votes >= 2)] = ORD["A+"]
    summed = np.zeros((T, N))
    for n in names:
        summed = summed + w.get(n, 1.0) * np.nan_to_num(convs[n])
    vetoed = (F_ST == -1) | (T_ST == -1) | (V_ST == -1)
    if veto:
        grades[vetoed & (grades > ORD["B"])] = ORD["B"]
    return grades, votes, summed, w

H1_W = {"fundamental": 1.0, "technical": 1.0, "value": 3.0, "rotation": 0.5}
H2_W = {"fundamental": 1.0, "technical": 1.0, "value": 1.0, "rotation": 0.5}
G1, V1, C1, W1 = grade_panel(H1_W)
G2, V2, C2, W2 = grade_panel(H2_W)
print("H1 scaled weights:", {k: round(v, 3) for k, v in W1.items()}, flush=True)
print("H2 scaled weights:", {k: round(v, 3) for k, v in W2.items()}, flush=True)

# ---------------- simulation: 20-session resets, entry A/A+ only, park SPY ----------------
start_idx = int(cal.get_loc("2022-10-03"))
cal_w = cal[start_idx:]
RESETS = set(range(start_idx, T, 20))

def run_grade(grades, conviction, cost=COST):
    """Single position. Decisions ONLY at reset sessions (every 20 from window
    start): if holding and grade < A -> sell; if flat and any A/A+ -> buy the
    highest-conviction A/A+ name. Between resets, hold (the installed rule
    holds through B). Park SPY when flat. Entry/exit at the reset close."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0
    for i, dt in enumerate(cal):
        if holding is not None:
            j = uix[holding]
            prev = float(ADJ[i-1, j]) if i > 0 else float(ADJ[i, j])
            cur = float(ADJ[i, j])
            value = value * (cur / prev)
            if i >= start_idx:
                in_days += 1
        elif park_shares > 0:
            value = park_shares * float(SPY_ADJ[i])
            if i >= start_idx:
                park_days += 1
        if i in RESETS:
            if holding is not None:
                if int(grades[i, uix[holding]]) < ORD["A"]:
                    exit_val = value * (1 - cost)
                    trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                                   "in_px": entry_px, "out_px": float(ADJ[i, uix[holding]]),
                                   "net": exit_val / entry_val - 1, "hold_days": i - entry_idx,
                                   "entry_grade": None})
                    value = exit_val; holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None
            if holding is None:
                cands = [(float(conviction[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(grades[i, j]) >= ORD["A"]]
                if cands:
                    cands.sort(reverse=True)
                    t = cands[0][1]; j = uix[t]
                    px = float(ADJ[i, j])
                    if park_shares > 0:
                        value = park_shares * float(SPY_ADJ[i]) * (1 - cost); park_shares = 0.0
                    invest = value * (1 - cost)
                    holding = t; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
                    value = invest
                    trades.append({"ticker": t, "in": str(dt.date()), "out": None,
                                   "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                   "entry_grade": GRADES[3 - int(grades[i, j])]})
                elif park_shares == 0:
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
        values.append(value)
    # mark entry rows that later closed: fill entry_grade on closed trades
    closed = [tr for tr in trades if tr["out"] is not None]
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days, "open": holding}

# fix entry_grade on closed trades (look up the matching entry row)
def attach_entry_grades(res):
    by_key = {}
    for e in res["entries"]:
        by_key[(e["ticker"], e["in"])] = e.get("entry_grade")
    for tr in res["trades"]:
        tr["entry_grade"] = by_key.get((tr["ticker"], tr["in"]))
    return res

# ---------------- evaluation (same gate as prior tests) ----------------
def stats(values, dates):
    v = np.array(values, dtype=float); d = pd.DatetimeIndex(dates)
    total = v[-1] / v[0] - 1
    rets = np.diff(v) / v[:-1]
    sharpe = float(np.mean(rets) / np.std(rets) * np.sqrt(252)) if np.std(rets) > 0 else 0.0
    peak = np.maximum.accumulate(v); dd = v / peak - 1; mdd = float(dd.min())
    yrs = (d[-1] - d[0]).days / 365.25
    ann = (1 + total) ** (1 / yrs) - 1 if yrs > 0 else 0
    calmar = float(ann / abs(mdd)) if mdd != 0 else 0.0
    return {"total": float(total), "final": float(v[-1]), "ann": float(ann),
            "sharpe": float(sharpe), "maxDD": float(mdd), "calmar": float(calmar)}

def slice_norm(values, dates):
    v = list(values[start_idx:]); d = list(dates[start_idx:])
    scale = START_CAP / v[0]
    return [x * scale for x in v], pd.DatetimeIndex(d)

def sub_stats(values, dates, a, b):
    s = pd.Series(values, index=pd.DatetimeIndex(dates)).loc[a:b]
    if len(s) < 2:
        return None
    return stats(list(s.values), s.index)

def daily_rets(values):
    v = np.array(values, dtype=float)
    return np.concatenate([[0.0], np.diff(v) / v[:-1]])

def beats_both(total, spy_total, qqq_total):
    return total > spy_total and total > qqq_total
def dd_ok(maxdd, spy_maxdd):
    return maxdd >= spy_maxdd - 0.05
def sharpe_ok(sharpe, spy_sharpe):
    return sharpe >= spy_sharpe

PERIODS = {"overall": ("2022-10-03", "2026-11-06"), "tune": ("2022-10-03", "2024-12-31"), "test": ("2025-01-02", "2026-11-06")}
GATE_PERIODS = {"G1 2022-10-03-2023-12-29": ("2022-10-03", "2023-12-29"),
                "G2 2024-01-02-2025-10-24": ("2024-01-02", "2025-10-24"),
                "G3 2025-10-27-2026-11-06": ("2025-10-27", "2026-11-06")}
TUNE_SUBS = {"G1 2022-10-03-2023-12-29": ("2022-10-03", "2023-12-29"),
             "2024 2024-01-02-2024-12-31": ("2024-01-02", "2024-12-31")}
TEST_SUBS = {"2025 Jan-Oct 2025-01-02-2025-10-24": ("2025-01-02", "2025-10-24"),
             "G3 2025-10-27-2026-11-06": ("2025-10-27", "2026-11-06")}

def bench_curve(t):
    s = adj[t].reindex(cal).loc["2022-10-03":"2026-11-06"]
    return [x * (START_CAP / s.iloc[0]) for x in s.values], s.index
spy_v, spy_d = bench_curve("SPY"); qqq_v, qqq_d = bench_curve("QQQ")
BENCH = {}
for label, (a, b) in {**PERIODS, **GATE_PERIODS, **TUNE_SUBS, **TEST_SUBS}.items():
    BENCH[label] = {"SPY": sub_stats(spy_v, spy_d, a, b), "QQQ": sub_stats(qqq_v, qqq_d, a, b)}
print("benchmarks overall: SPY %.1f%% Sharpe %.2f maxDD %.1f%% | QQQ %.1f%% Sharpe %.2f maxDD %.1f%%" % (
    BENCH["overall"]["SPY"]["total"]*100, BENCH["overall"]["SPY"]["sharpe"], BENCH["overall"]["SPY"]["maxDD"]*100,
    BENCH["overall"]["QQQ"]["total"]*100, BENCH["overall"]["QQQ"]["sharpe"], BENCH["overall"]["QQQ"]["maxDD"]*100), flush=True)
print("benchmarks test: SPY %.1f%% Sharpe %.2f maxDD %.1f%% | QQQ %.1f%% Sharpe %.2f maxDD %.1f%%" % (
    BENCH["test"]["SPY"]["total"]*100, BENCH["test"]["SPY"]["sharpe"], BENCH["test"]["SPY"]["maxDD"]*100,
    BENCH["test"]["QQQ"]["total"]*100, BENCH["test"]["QQQ"]["sharpe"], BENCH["test"]["QQQ"]["maxDD"]*100), flush=True)

def summarise_trades(trades):
    if not trades:
        return {"trades": 0, "win_rate": None, "avg_win": None, "avg_loss": None,
                "avg_hold_days": None, "median_hold_days": None, "top_3_wins": [], "top_3_losses": []}
    wins = [t for t in trades if t.get("net") is not None and t["net"] > 0]
    losses = [t for t in trades if t.get("net") is not None and t["net"] <= 0]
    holds = [t["hold_days"] for t in trades if t.get("hold_days") is not None]
    return {"trades": len(trades),
            "win_rate": len(wins)/len(trades) if trades else None,
            "avg_win": float(np.mean([t["net"] for t in wins])) if wins else None,
            "avg_loss": float(np.mean([t["net"] for t in losses])) if losses else None,
            "avg_hold_days": float(np.mean(holds)) if holds else None,
            "median_hold_days": float(np.median(holds)) if holds else None,
            "top_3_wins": sorted(wins, key=lambda t: t["net"], reverse=True)[:3],
            "top_3_losses": sorted(losses, key=lambda t: t["net"])[:3]}

def evaluate(vid, label, values, dates, base, kind="full"):
    v, d = slice_norm(values, dates)
    rec = {"id": vid, "label": label, "kind": kind}
    for pname, (a, b) in PERIODS.items():
        rec[pname] = sub_stats(v, d, a, b)
    rec["gate_periods"] = {}
    for gname, (a, b) in GATE_PERIODS.items():
        s = sub_stats(v, d, a, b)
        rec["gate_periods"][gname] = s
        rec["gate_periods"][gname + "__beats_both"] = beats_both(s["total"], BENCH[gname]["SPY"]["total"], BENCH[gname]["QQQ"]["total"]) if s else False
    rec["gates_beaten"] = sum(1 for g in GATE_PERIODS if rec["gate_periods"][g + "__beats_both"])
    rec["tune_subs"] = {}
    for sname, (a, b) in TUNE_SUBS.items():
        s = sub_stats(v, d, a, b)
        rec["tune_subs"][sname] = s
        rec["tune_subs"][sname + "__beats_both"] = beats_both(s["total"], BENCH[sname]["SPY"]["total"], BENCH[sname]["QQQ"]["total"]) if s else False
    rec["test_subs"] = {}
    for sname, (a, b) in TEST_SUBS.items():
        s = sub_stats(v, d, a, b)
        rec["test_subs"][sname] = s
        rec["test_subs"][sname + "__beats_both"] = beats_both(s["total"], BENCH[sname]["SPY"]["total"], BENCH[sname]["QQQ"]["total"]) if s else False
    o, tu, te = rec["overall"], rec["tune"], rec["test"]
    bs, bq = BENCH["overall"]["SPY"], BENCH["overall"]["QQQ"]
    rec["overall_gate"] = {
        "beats_both_overall": beats_both(o["total"], bs["total"], bq["total"]),
        "gates_beaten": rec["gates_beaten"], "consistency_ok": rec["gates_beaten"] >= 2,
        "drawdown_ok": dd_ok(o["maxDD"], bs["maxDD"]), "sharpe_ok": sharpe_ok(o["sharpe"], bs["sharpe"])}
    rec["overall_gate"]["PASS"] = (rec["overall_gate"]["beats_both_overall"] and rec["overall_gate"]["consistency_ok"]
                                   and rec["overall_gate"]["drawdown_ok"] and rec["overall_gate"]["sharpe_ok"])
    ts, tq = BENCH["test"]["SPY"], BENCH["test"]["QQQ"]
    test_beats_subs = sum(1 for s in TEST_SUBS if rec["test_subs"][s + "__beats_both"])
    rec["test_gate"] = {
        "beats_both_test": beats_both(te["total"], ts["total"], tq["total"]),
        "test_subs_beaten": test_beats_subs, "consistency_ok": test_beats_subs == 2,
        "drawdown_ok": dd_ok(te["maxDD"], ts["maxDD"]), "sharpe_ok": sharpe_ok(te["sharpe"], ts["sharpe"])}
    rec["test_gate"]["PASS"] = (rec["test_gate"]["beats_both_test"] and rec["test_gate"]["consistency_ok"]
                                and rec["test_gate"]["drawdown_ok"] and rec["test_gate"]["sharpe_ok"])
    tus, tuq = BENCH["tune"]["SPY"], BENCH["tune"]["QQQ"]
    rec["tune_legs"] = {"beats_both": beats_both(tu["total"], tus["total"], tuq["total"]),
                        "drawdown_ok": dd_ok(tu["maxDD"], tus["maxDD"]),
                        "sharpe_ok": sharpe_ok(tu["sharpe"], tus["sharpe"])}
    rec["tune_legs_passed"] = sum(1 for x in rec["tune_legs"].values() if x)
    rec["PASS"] = bool(rec["overall_gate"]["PASS"] and rec["test_gate"]["PASS"])
    trades = base.get("trades", [])
    rec.update(summarise_trades(trades))
    tot_days = len(cal_w)
    rec["pct_time_invested"] = base.get("in_days", 0) / tot_days if tot_days else None
    rec["park_days"] = base.get("park_days")
    rec["open_position"] = base.get("open")
    rec["maxDD_dollars_523k"] = 523000 * abs(o["maxDD"])
    rec["final_523k"] = 523000 * (1 + o["total"])
    return rec, v, d

def blend_curve(sleeve_values):
    vs, _ = slice_norm(sleeve_values, cal)
    sr = daily_rets(vs); spy_r = daily_rets(spy_v)
    port = [START_CAP]
    for k in range(1, len(spy_v)):
        port.append(port[-1] * (1 + 0.80 * spy_r[k] + 0.20 * sr[k]))
    return port, spy_d

# ---------------- calibration: what each grade earned ----------------
def calibrate(grades, conviction):
    """At each reset date, for each name with grade g, the 20-session forward
    return (adj) minus SPY's forward return. Grouped by grade."""
    rows = {g: [] for g in range(4)}
    for i in sorted(RESETS):
        if i + 20 >= T:
            continue
        for j in range(N):
            g = int(grades[i, j])
            r = ADJ[i+20, j] / ADJ[i, j] - 1
            rs = SPY_ADJ[i+20] / SPY_ADJ[i] - 1
            if np.isfinite(r) and np.isfinite(rs):
                rows[g].append(r - rs)
    out = {}
    for g, vals in rows.items():
        vals = np.array(vals)
        out[GRADES[3-g]] = {"n": int(len(vals)),
                            "mean_excess_20d": float(np.mean(vals)) if len(vals) else None,
                            "median_excess_20d": float(np.median(vals)) if len(vals) else None,
                            "win_rate": float((vals > 0).mean()) if len(vals) else None}
    return out

def grade_distribution(grades):
    """Share of name-sessions at each grade, per calendar year over the window."""
    out = {}
    yrs = pd.DatetimeIndex(cal[start_idx:]).year
    g = grades[start_idx:]
    for y in sorted(set(yrs)):
        sel = g[yrs == y]
        out[str(y)] = {GRADES[3-k]: float((sel == k).mean()) for k in range(4)}
        out[str(y)]["n_name_sessions"] = int(sel.size)
    return out

def entries_by_grade(res):
    from collections import Counter
    return dict(Counter(e.get("entry_grade") for e in res["entries"] if e.get("entry_grade")))


# =====================================================================
# H3 ROBUSTNESS CHECK (pre-registered grid)
# Reuses the grading-test machinery above verbatim: same analyst panels,
# same no-sentiment limitation (A+ never fires), same 56-name universe,
# same prices / EDGAR facts, window 2022-10-03–2026-11-06, $10k,
# 7.5 bps/side. Only the parameters in the grid below vary.
# H3 = 80% SPY / 20% H2 sleeve (equal weights, value 1, veto on, entry
# A/A+ only, reset every 20 sessions, park SPY when flat).
# H3 as run: overall +185.9%, 2/3 gates, maxDD -21.1%, Sharpe 1.57,
# test +73.3%.
# VERDICT RULE (fixed in advance): H3 is a paper-trade candidate ONLY if
#   (1) >= half of the nearby-parameter variants (A+B+C, excluding the H3
#       reproduction itself) still pass the overall gate, AND
#   (2) H3 passes the gate on >= 1 of the two alternate splits (D), AND
#   (3) the grade ranking in (E) still holds on the test period alone
#       (A beats B and C on mean 20-session excess return vs SPY).
# Otherwise the pass is judged fragile / lucky; default stays 100% SPY/QQQ.
# No re-tuning to rescue it.
# =====================================================================

def run_grade_k(grades, conviction, reset_set, cost=COST):
    """run_grade with an explicit reset set (reset cadence parameter)."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0
    for i, dt in enumerate(cal):
        if holding is not None:
            j = uix[holding]
            prev = float(ADJ[i-1, j]) if i > 0 else float(ADJ[i, j])
            cur = float(ADJ[i, j])
            value = value * (cur / prev)
            if i >= start_idx:
                in_days += 1
        elif park_shares > 0:
            value = park_shares * float(SPY_ADJ[i])
            if i >= start_idx:
                park_days += 1
        if i in reset_set:
            if holding is not None:
                if int(grades[i, uix[holding]]) < ORD["A"]:
                    exit_val = value * (1 - cost)
                    trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                                   "in_px": entry_px, "out_px": float(ADJ[i, uix[holding]]),
                                   "net": exit_val / entry_val - 1, "hold_days": i - entry_idx,
                                   "entry_grade": None})
                    value = exit_val; holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None
            if holding is None:
                cands = [(float(conviction[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(grades[i, j]) >= ORD["A"]]
                if cands:
                    cands.sort(reverse=True)
                    t = cands[0][1]; j = uix[t]
                    px = float(ADJ[i, j])
                    if park_shares > 0:
                        value = park_shares * float(SPY_ADJ[i]) * (1 - cost); park_shares = 0.0
                    invest = value * (1 - cost)
                    holding = t; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
                    value = invest
                    trades.append({"ticker": t, "in": str(dt.date()), "out": None,
                                   "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                   "entry_grade": GRADES[3 - int(grades[i, j])]})
                elif park_shares == 0:
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
        values.append(value)
    closed = [tr for tr in trades if tr["out"] is not None]
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days, "open": holding}

def blend_w(sleeve_values, w_sleeve):
    """Daily-rebalanced blend: (1-w) SPY + w sleeve."""
    vs, _ = slice_norm(sleeve_values, cal)
    sr = daily_rets(vs); spy_r = daily_rets(spy_v)
    port = [START_CAP]
    for k in range(1, len(spy_v)):
        port.append(port[-1] * (1 + (1 - w_sleeve) * spy_r[k] + w_sleeve * sr[k]))
    return port, spy_d

def bench(a, b):
    return {"SPY": sub_stats(spy_v, spy_d, a, b), "QQQ": sub_stats(qqq_v, qqq_d, a, b)}

def eval_variant(vid, label, values, dates, base, test_a, test_b, test_subs):
    """Overall gate (fixed window) + test gate on an arbitrary test window."""
    v, d = slice_norm(values, dates)
    rec = {"id": vid, "label": label}
    o = sub_stats(v, d, "2022-10-03", "2026-11-06")
    rec["overall"] = o
    gb = 0
    rec["gate_periods"] = {}
    for gname, (a, b) in GATE_PERIODS.items():
        s = sub_stats(v, d, a, b)
        rec["gate_periods"][gname] = s
        ok = beats_both(s["total"], BENCH[gname]["SPY"]["total"], BENCH[gname]["QQQ"]["total"]) if s else False
        rec["gate_periods"][gname + "__beats_both"] = ok
        gb += 1 if ok else 0
    rec["gates_beaten"] = gb
    bs, bq = BENCH["overall"]["SPY"], BENCH["overall"]["QQQ"]
    rec["overall_gate"] = {
        "beats_both_overall": beats_both(o["total"], bs["total"], bq["total"]),
        "consistency_ok": gb >= 2,
        "drawdown_ok": dd_ok(o["maxDD"], bs["maxDD"]),
        "sharpe_ok": sharpe_ok(o["sharpe"], bs["sharpe"]),
        "dd_margin_pp": (o["maxDD"] - (bs["maxDD"] - 0.05)) * 100,
    }
    rec["overall_gate"]["PASS"] = (rec["overall_gate"]["beats_both_overall"]
                                   and rec["overall_gate"]["consistency_ok"]
                                   and rec["overall_gate"]["drawdown_ok"]
                                   and rec["overall_gate"]["sharpe_ok"])
    tb = bench(test_a, test_b)
    te = sub_stats(v, d, test_a, test_b)
    rec["test"] = te
    rec["test_bench"] = tb
    tsb = 0
    rec["test_subs"] = {}
    for sname, (a, b) in test_subs.items():
        s = sub_stats(v, d, a, b)
        sb = bench(a, b)
        rec["test_subs"][sname] = s
        ok = beats_both(s["total"], sb["SPY"]["total"], sb["QQQ"]["total"]) if s else False
        rec["test_subs"][sname + "__beats_both"] = ok
        tsb += 1 if ok else 0
    rec["test_subs_beaten"] = tsb
    rec["test_gate"] = {
        "beats_both_test": beats_both(te["total"], tb["SPY"]["total"], tb["QQQ"]["total"]),
        "consistency_ok": tsb == len(test_subs),
        "drawdown_ok": dd_ok(te["maxDD"], tb["SPY"]["maxDD"]),
        "sharpe_ok": sharpe_ok(te["sharpe"], tb["SPY"]["sharpe"]),
        "dd_margin_pp": (te["maxDD"] - (tb["SPY"]["maxDD"] - 0.05)) * 100,
    }
    rec["test_gate"]["PASS"] = (rec["test_gate"]["beats_both_test"]
                                and rec["test_gate"]["consistency_ok"]
                                and rec["test_gate"]["drawdown_ok"]
                                and rec["test_gate"]["sharpe_ok"])
    rec["PASS"] = bool(rec["overall_gate"]["PASS"] and rec["test_gate"]["PASS"])
    rec.update(summarise_trades(base.get("trades", [])))
    tot_days = len(cal[start_idx:])
    rec["pct_time_invested"] = base.get("in_days", 0) / tot_days if tot_days else None
    rec["open_position"] = base.get("open")
    rec["maxDD_dollars_523k"] = 523000 * abs(o["maxDD"])
    rec["final_523k"] = 523000 * (1 + o["total"])
    return rec

def largest_trade(sleeve_res):
    """The single largest contributing trade: closed trades by net return,
    open trade by unrealised return at window end. Returns dict with
    ticker, in, out (None if open), return."""
    best = None
    for tr in sleeve_res["trades"]:
        if tr.get("net") is not None and (best is None or tr["net"] > best["ret"]):
            best = {"ticker": tr["ticker"], "in": tr["in"], "out": tr["out"], "ret": tr["net"]}
    if sleeve_res.get("open"):
        t = sleeve_res["open"]; j = uix[t]
        entry = [e for e in sleeve_res["entries"] if e["ticker"] == t and e["out"] is None]
        if entry:
            e = entry[-1]
            unrl = float(ADJ[-1, j]) / e["in_px"] - 1
            if best is None or unrl > best["ret"]:
                best = {"ticker": t, "in": e["in"], "out": None, "ret": unrl}
    return best

def sleeve_without_trade(sleeve_values, trade):
    """Sleeve equity curve with one trade's holding window replaced by
    parking in SPY: daily returns inside [entry, exit] become SPY's daily
    returns; everything else (all other trades, costs, timing) unchanged."""
    v = np.array(sleeve_values, dtype=float)
    r = np.concatenate([[0.0], np.diff(v) / v[:-1]])
    spy_r = np.concatenate([[0.0], np.diff(SPY_ADJ) / SPY_ADJ[:-1]])
    i0 = int(cal.get_loc(trade["in"]))
    i1 = int(cal.get_loc(trade["out"])) if trade["out"] else T - 1
    r2 = r.copy()
    r2[i0 + 1:i1 + 1] = spy_r[i0 + 1:i1 + 1]
    out = [float(v[0])]
    for k in range(1, len(v)):
        out.append(out[-1] * (1 + r2[k]))
    return out

ORIG_TEST_SUBS = {"2025 Jan-Oct 2025-01-02-2025-10-24": ("2025-01-02", "2025-10-24"),
                  "G3 2025-10-27-2026-11-06": ("2025-10-27", "2026-11-06")}
print("benchmarks overall: SPY %.1f%% Sharpe %.2f maxDD %.1f%% | QQQ %.1f%% Sharpe %.2f maxDD %.1f%%" % (
    BENCH["overall"]["SPY"]["total"]*100, BENCH["overall"]["SPY"]["sharpe"], BENCH["overall"]["SPY"]["maxDD"]*100,
    BENCH["overall"]["QQQ"]["total"]*100, BENCH["overall"]["QQQ"]["sharpe"], BENCH["overall"]["QQQ"]["maxDD"]*100), flush=True)
print("benchmarks test (orig): SPY %.1f%% Sharpe %.2f maxDD %.1f%% | QQQ %.1f%% Sharpe %.2f maxDD %.1f%%" % (
    BENCH["test"]["SPY"]["total"]*100, BENCH["test"]["SPY"]["sharpe"], BENCH["test"]["SPY"]["maxDD"]*100,
    BENCH["test"]["QQQ"]["total"]*100, BENCH["test"]["QQQ"]["sharpe"], BENCH["test"]["QQQ"]["maxDD"]*100), flush=True)

# ---------------- reproduction of H3 ----------------
RESET20 = set(range(start_idx, T, 20))
sleeve_H2 = attach_entry_grades(run_grade_k(G2, C2, RESET20))
bv, bd = blend_w(sleeve_H2["values"], 0.20)
rec_H3 = eval_variant("H3", "80% SPY / 20% H2 sleeve (reproduction)", bv, bd,
                      {"trades": sleeve_H2["trades"], "in_days": sleeve_H2["in_days"],
                       "park_days": sleeve_H2["park_days"], "open": sleeve_H2["open"]},
                      "2025-01-02", "2026-11-06", ORIG_TEST_SUBS)
print("\nH3 reproduction: overall %.1f%% Sharpe %.2f maxDD %.1f%% gates %d/3 test %.1f%% PASS=%s" % (
    rec_H3["overall"]["total"]*100, rec_H3["overall"]["sharpe"], rec_H3["overall"]["maxDD"]*100,
    rec_H3["gates_beaten"], rec_H3["test"]["total"]*100, rec_H3["PASS"]), flush=True)
assert abs(rec_H3["overall"]["total"] - 1.859) < 0.01, "H3 reproduction mismatch on total"
assert abs(rec_H3["overall"]["maxDD"] - (-0.211)) < 0.01, "H3 reproduction mismatch on maxDD"
assert abs(rec_H3["overall"]["sharpe"] - 1.57) < 0.05, "H3 reproduction mismatch on Sharpe"
print("H3 reproduction matches the grading test (+185.9%, maxDD -21.1%, Sharpe 1.57).", flush=True)

results = {"H3": rec_H3}
sleeves = {"H2_reset20": sleeve_H2}

def run_blend_variant(vid, label, grades, conv, reset_every, w_sleeve, test_a="2025-01-02", test_b="2026-11-06", test_subs=ORIG_TEST_SUBS):
    resets = set(range(start_idx, T, reset_every))
    sleeve = attach_entry_grades(run_grade_k(grades, conv, resets))
    bv, bd = blend_w(sleeve["values"], w_sleeve)
    rec = eval_variant(vid, label, bv, bd,
                       {"trades": sleeve["trades"], "in_days": sleeve["in_days"],
                        "park_days": sleeve["park_days"], "open": sleeve["open"]},
                       test_a, test_b, test_subs)
    rec["sleeve_trades"] = sleeve["trades"]
    rec["sleeve_open"] = sleeve["open"]
    rec["sleeve_entries"] = sleeve["entries"]
    rec["sleeve_values"] = sleeve["values"]
    rec["reset_every"] = reset_every
    rec["w_sleeve"] = w_sleeve
    print("%s: overall %.1f%% Sharpe %.2f maxDD %.1f%% (margin %+.2fpp) gates %d/3 "
          "test %.1f%% trades %d PASS=%s overall_gate=%s" % (
        vid, rec["overall"]["total"]*100, rec["overall"]["sharpe"], rec["overall"]["maxDD"]*100,
        rec["overall_gate"]["dd_margin_pp"], rec["gates_beaten"], rec["test"]["total"]*100,
        rec["trades"], rec["PASS"], rec["overall_gate"]["PASS"]), flush=True)
    return rec, sleeve

# ---------------- A. reset cadence ----------------
print("\n=== A. reset cadence (H2 sleeve, 80/20 blend) ===", flush=True)
for k in (10, 40, 60):
    rec, sleeve = run_blend_variant(f"A{k}", f"reset {k} sessions, 80/20 H2 sleeve", G2, C2, k, 0.20)
    results[f"A{k}"] = rec
    sleeves[f"H2_reset{k}"] = sleeve

# ---------------- B. blend weight ----------------
print("\n=== B. blend weight (H2 sleeve, reset 20) ===", flush=True)
for w in (0.10, 0.30, 0.40):
    rec, sleeve = run_blend_variant(f"B{int(w*100)}", f"{int((1-w)*100)}/{int(w*100)} blend, H2 sleeve reset 20", G2, C2, 20, w)
    results[f"B{int(w*100)}"] = rec

# ---------------- C. value weight ----------------
print("\n=== C. value weight (sleeve, reset 20, 80/20 blend) ===", flush=True)
for vw in (2, 3):
    Gv, Vv, Cv, Wv = grade_panel({"fundamental": 1.0, "technical": 1.0, "value": float(vw), "rotation": 0.5})
    print("value weight %d: scaled weights %s" % (vw, {k: round(v, 3) for k, v in Wv.items()}), flush=True)
    rec, sleeve = run_blend_variant(f"C{vw}", f"value weight {vw} sleeve, reset 20, 80/20 blend", Gv, Cv, 20, 0.20)
    results[f"C{vw}"] = rec
    sleeves[f"value{vw}_reset20"] = sleeve

# ---------------- D. alternate walk-forward splits (H3 parameters exactly) ----------------
print("\n=== D. alternate splits (H3 exactly: H2 sleeve reset 20, 80/20) ===", flush=True)
D1_SUBS = {"2024-01-02-2025-06-30": ("2024-01-02", "2025-06-30"),
           "2025-07-01-2026-11-06": ("2025-07-01", "2026-11-06")}
D2_SUBS = {"2025-07-01-2025-12-31": ("2025-07-01", "2025-12-31"),
           "2026-01-02-2026-11-06": ("2026-01-02", "2026-11-06")}
for vid, ta, tb, subs in (("D1", "2024-01-02", "2026-11-06", D1_SUBS),
                          ("D2", "2025-07-01", "2026-11-06", D2_SUBS)):
    bv, bd = blend_w(sleeve_H2["values"], 0.20)
    rec = eval_variant(vid, f"H3 on alternate split, test {ta}..{tb}", bv, bd,
                       {"trades": sleeve_H2["trades"], "in_days": sleeve_H2["in_days"],
                        "park_days": sleeve_H2["park_days"], "open": sleeve_H2["open"]},
                       ta, tb, subs)
    results[vid] = rec
    print("%s: test %.1f%% (bench SPY %.1f%% QQQ %.1f%%) test Sharpe %.2f (SPY %.2f) "
          "test maxDD %.1f%% (SPY %.1f%%) subs %d/2 test_gate=%s" % (
        vid, rec["test"]["total"]*100, rec["test_bench"]["SPY"]["total"]*100,
        rec["test_bench"]["QQQ"]["total"]*100, rec["test"]["sharpe"],
        rec["test_bench"]["SPY"]["sharpe"], rec["test"]["maxDD"]*100,
        rec["test_bench"]["SPY"]["maxDD"]*100, rec["test_subs_beaten"],
        rec["test_gate"]["PASS"]), flush=True)

# ---------------- E. grade ranking on the test period alone ----------------
print("\n=== E. grade ranking, test period only (2025-01-02-2026-11-06, H2 weights) ===", flush=True)
def calibrate_period(grades, start_date, end_date):
    rows = {g: [] for g in range(4)}
    lo = int(cal.get_loc(start_date)); hi = int(cal.get_loc(end_date))
    for i in sorted(RESET20):
        if i < lo or i > hi or i + 20 >= T:
            continue
        for j in range(N):
            g = int(grades[i, j])
            r = ADJ[i+20, j] / ADJ[i, j] - 1
            rs = SPY_ADJ[i+20] / SPY_ADJ[i] - 1
            if np.isfinite(r) and np.isfinite(rs):
                rows[g].append(r - rs)
    out = {}
    for g, vals in rows.items():
        vals = np.array(vals)
        out[GRADES[3-g]] = {"n": int(len(vals)),
                            "mean_excess_20d": float(np.mean(vals)) if len(vals) else None,
                            "median_excess_20d": float(np.median(vals)) if len(vals) else None,
                            "win_rate": float((vals > 0).mean()) if len(vals) else None}
    return out
cal_test = calibrate_period(G2, "2025-01-02", "2026-11-06")
for g in ("A", "B", "C", "A+"):
    print(f"  {g}: n={cal_test[g]['n']} mean {cal_test[g]['mean_excess_20d'] if cal_test[g]['mean_excess_20d'] is None else round(cal_test[g]['mean_excess_20d']*100,2)}% "
          f"median {cal_test[g]['median_excess_20d'] if cal_test[g]['median_excess_20d'] is None else round(cal_test[g]['median_excess_20d']*100,2)}% "
          f"win {cal_test[g]['win_rate'] if cal_test[g]['win_rate'] is None else round(cal_test[g]['win_rate']*100,1)}%", flush=True)
rank_holds = (cal_test["A"]["mean_excess_20d"] is not None
              and cal_test["A"]["mean_excess_20d"] > cal_test["B"]["mean_excess_20d"]
              and cal_test["A"]["mean_excess_20d"] > cal_test["C"]["mean_excess_20d"])
print("grade ranking holds on test period alone (A > B and A > C on mean excess):", rank_holds, flush=True)

# ---------------- F. single-trade sensitivity ----------------
print("\n=== F. single-trade sensitivity (largest trade replaced by SPY parking) ===", flush=True)
def counterfactual(vid, sleeve, w_sleeve=0.20):
    tr = largest_trade(sleeve)
    mod = sleeve_without_trade(sleeve["values"], tr)
    bv, bd = blend_w(mod, w_sleeve)
    rec = eval_variant(vid + "_noTop", f"{vid} without largest trade {tr['ticker']} {tr['in']}..{tr['out'] or 'open'} ({tr['ret']*100:.1f}%)",
                       bv, bd, {"trades": sleeve["trades"], "in_days": sleeve["in_days"],
                                "park_days": sleeve["park_days"], "open": sleeve["open"]},
                       "2025-01-02", "2026-11-06", ORIG_TEST_SUBS)
    print("%s: largest trade %s %s..%s %+.1f%% -> overall %.1f%% (was %.1f%%) test %.1f%% "
          "PASS=%s (was %s)" % (vid, tr["ticker"], tr["in"], tr["out"] or "open", tr["ret"]*100,
                                rec["overall"]["total"]*100,
                                results[vid]["overall"]["total"]*100,
                                rec["test"]["total"]*100, rec["PASS"], results[vid]["PASS"]), flush=True)
    return tr, rec

f_results = {}
tr_H3, rec_H3_notop = counterfactual("H3", sleeve_H2)
f_results["H3"] = {"largest_trade": tr_H3, "without": rec_H3_notop}
passing = [k for k, v in results.items()
           if k != "H3" and k[0] in ("A", "B", "C") and v["overall_gate"]["PASS"]]
for k in passing:
    sleeve = sleeves.get(f"H2_reset{results[k]['reset_every']}") if k.startswith("A") else \
             (sleeve_H2 if k.startswith("B") else sleeves.get(f"value{k[1]}_reset20"))
    if sleeve is None:
        print(f"  {k}: sleeve not retained, skipping counterfactual", flush=True)
        continue
    w = results[k]["w_sleeve"]
    tr, rec = counterfactual(k, sleeve, w)
    f_results[k] = {"largest_trade": tr, "without": rec}

# ---------------- verdict ----------------
nearby = ["A10", "A40", "A60", "B10", "B30", "B40", "C2", "C3"]
nearby_pass = sum(1 for k in nearby if results[k]["overall_gate"]["PASS"])
splits_pass = sum(1 for k in ("D1", "D2") if results[k]["test_gate"]["PASS"])
verdict = {
    "nearby_total": len(nearby),
    "nearby_pass_overall_gate": nearby_pass,
    "nearby_needed": len(nearby) // 2,
    "leg1_nearby": nearby_pass >= len(nearby) // 2,
    "splits_pass": splits_pass,
    "leg2_splits": splits_pass >= 1,
    "grade_ranking_holds_test_only": bool(rank_holds),
    "leg3_ranking": bool(rank_holds),
}
verdict["CANDIDATE"] = bool(verdict["leg1_nearby"] and verdict["leg2_splits"] and verdict["leg3_ranking"])
print("\n=== VERDICT ===", flush=True)
print("nearby variants passing overall gate: %d of %d (need >= %d): %s" % (
    nearby_pass, len(nearby), len(nearby)//2, verdict["leg1_nearby"]), flush=True)
print("alternate splits where H3 passes test gate: %d of 2 (need >= 1): %s" % (
    splits_pass, verdict["leg2_splits"]), flush=True)
print("grade ranking holds on test period alone: %s" % verdict["leg3_ranking"], flush=True)
print("H3 CANDIDATE to paper-trade forward:", verdict["CANDIDATE"], flush=True)

out_results = {k: {kk: vv for kk, vv in v.items() if kk not in ("sleeve_values", "sleeve_trades", "sleeve_entries", "gate_periods", "tune_subs", "test_subs")} for k, v in results.items()}
json.dump({"variants": out_results, "verdict": verdict, "calibrate_test_only": cal_test,
           "single_trade": {k: {"largest_trade": f["largest_trade"],
                                "without_overall_total": f["without"]["overall"]["total"],
                                "without_test_total": f["without"]["test"]["total"],
                                "without_PASS": f["without"]["PASS"]} for k, f in f_results.items()}},
          open(f"{OUT}/h3_robustness_results.json", "w"), indent=1, default=str)
import csv
for vid, sleeve in sleeves.items():
    with open(f"{OUT}/trades_robust_{vid}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net", "hold_days", "entry_grade"])
        w.writeheader()
        for tr in sleeve["trades"]:
            w.writerow(tr)
print("\nALL:", {k: (v["overall_gate"]["PASS"], v["PASS"]) for k, v in results.items()}, flush=True)
