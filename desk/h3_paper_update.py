#!/usr/bin/env python3
"""
H3 forward paper-trading updater.

Paper only. NEVER places orders, never touches any brokerage or account.
Reads prices (yfinance) and filings (SEC EDGAR), marks a hypothetical
$10,000 portfolio to market, rebalances the 80% SPY / 20% H2-grade-sleeve
split daily, and on reset days (every 20 trading sessions from Mon Nov 9,
2026) re-grades all names with the grading test's replicated analyst rules
and applies the entry/exit rule.

Definition: DEFINITION.md in this folder. Source of the grading rules:
../grading-system-test-2026-11-08.py (replication of
https://github.com/MallyaAni/PersonalAssistant backend/agents/trading/desk/).
The panel/grading code below is copied from that script, adapted only to
(a) take a cutoff date and (b) read prices/EDGAR from this folder's caches.

Failure rule: if yfinance or SEC EDGAR is unavailable, log the failure and
exit without writing a ledger row for that day. No price or filing is ever
fabricated. Missed days are re-processed in order on the next run.

Usage:
  python3 h3_paper_update.py            # normal daily run
  python3 h3_paper_update.py --grade-asof YYYY-MM-DD
                                        # build panels through that date and
                                        # print the current holding's grade
                                        # + top A names; writes nothing.
"""
import sys, os, json, csv, time, urllib.request, bisect
from datetime import timedelta
import numpy as np
import pandas as pd

BASE = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading"
FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
SHARED_PRICES = f"{FILES}/data/prices"
EDGAR_DIR = f"{BASE}/data/edgar"
FWD_PRICES = f"{BASE}/data/prices_fwd"
LEDGER = f"{BASE}/ledger.csv"
LOG = f"{BASE}/log.md"
STATUS = f"{BASE}/status.json"
sys.path.insert(0, FILES)
import build_edgar_gate as beg
# share_basis lives beside this file in both trees (repo desk/ and,
# after sync, files/h3-paper-trading/).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import share_basis as sb

CAP_PRICE_DIR = f"{BASE}/data/cap_prices"
# Foreign ADR exception: TSM's EDGAR counts are ordinary shares while
# the price series is the ADS (1 ADS = 5 ordinary), so shares x close
# overstates cap 5x. The ratio is in neither the EDGAR facts nor the
# Yahoo split response, so TSM value stays no-data (as before this
# repair) rather than hand-typing an ADR factor. ASML/ARM/NBIS list
# 1:1 in New York and validate against Yahoo quoted cap; they are
# not exceptions.
SHARE_BASIS_EXCEPTIONS = {
    "TSM": "EDGAR counts are ordinary shares, price is the ADS "
           "(5 ordinary per ADS); value stance is no data",
}
_SHARE_INFO_MEMO = {}

START = pd.Timestamp("2026-11-09")          # session 0
# Reset anchor: the backtest grid (2022-10-03), chosen 2026-11-08 by Buddy's
# judgement. The paper trade continues the backtest portfolio, so resets
# continue its cadence: last backtest reset Oct 27, 2026, next Nov 24, 2026.
# Re-anchoring at the Nov 9 start would have changed the system under test
# and delayed the first out-of-sample event (the MU exit) by two weeks.
RESET_ANCHOR = pd.Timestamp("2022-10-03")
JUDGE_DATE = pd.Timestamp("2027-05-03")     # first trading day of May 2027
NOTIONAL = 10000.0
COST = 0.00075                               # 7.5 bps/side, as in the backtests
RESET_EVERY = 20
UA = {"User-Agent": "Buddy Research contact animallya96@gmail.com"}

TICKERS = ["IREN", "QQQ", "WULF", "CIFR", "CORZ", "APLD", "NBIS", "CRWV", "MSFT", "AAPL", "ANET", "SNPS", "CDNS", "GOOGL", "META", "TSM", "ETN", "COHR", "AMD", "AVGO", "NVDA", "MU", "STX", "WDC", "SNDK", "LRCX", "ASML", "PLTR", "ORCL", "AMAT", "KLAC", "CRDO", "CLS", "VIXY", "SPY", "KO", "PG", "JNJ", "NEE", "HD", "WMT", "GE", "COST", "LIN", "LLY", "SCHD", "JPM", "UNH", "SLB", "COP", "EOG", "CVX", "XOM", "CAT", "XLE", "ARM", "AMZN", "NFLX", "DRAM"]
UNIVERSE = [t for t in TICKERS if t not in ("SPY", "VIXY")]
AI_SIDE = ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "NVDA", "AMD", "AVGO", "MU", "WDC", "STX", "SNDK", "TSM", "ASML", "LRCX", "AMAT", "KLAC", "ARM", "PLTR", "ORCL"]
SW_SIDE = ["MSFT", "GOOGL", "META", "AAPL", "SNPS", "CDNS", "ANET", "CLS", "ETN", "CRDO", "COHR"]
SIDES = {t: "ai" for t in AI_SIDE} | {t: "software" for t in SW_SIDE}

# Per-ticker valuation metric + peer group (Ani adopted live 2026-12-15;
# audit valuation-metric-audit-2026-12-15.md). Metric family by economics:
# neocloud EV/TTM sales, energy EV/TTM EBITDA, profitable others trailing
# P/E (cap/TTM net income; forward consensus has no point-in-time archive,
# so trailing equivalent is the honest live+historical basis), JPM/NEE
# singleton groups (no in-universe peers -> neutral, flagged), ETFs none.
VALUE_GROUPS = {
    "neocloud": ["IREN", "WULF", "CIFR", "CORZ", "APLD", "NBIS", "CRWV"],
    "memory": ["MU", "STX", "WDC", "SNDK"],
    "semis": ["TSM", "COHR", "AMD", "AVGO", "NVDA", "LRCX", "ASML", "AMAT", "KLAC", "CRDO", "ARM"],
    "eda": ["SNPS", "CDNS"],
    "bigtech": ["MSFT", "AAPL", "GOOGL", "META", "AMZN", "NFLX"],
    "software": ["PLTR", "ORCL"],
    "networking": ["ANET"], "ems": ["CLS"], "electrical": ["ETN"],
    "staples": ["KO", "PG"], "retail": ["HD", "WMT", "COST"],
    "pharma": ["JNJ", "LLY"], "payer": ["UNH"],
    "industrials": ["GE", "LIN", "CAT"],
    "energy": ["SLB", "COP", "EOG", "CVX", "XOM"],
    "bank": ["JPM"], "utility": ["NEE"],
}
# Singleton economics groups get anchored to a wider honest peer set for a
# median only where audit says so (EDA/software 2-name already; ANET/CLS/ETN
# split but each singleton -> anchor aihw trio; UNH payer vs pharma).
VALUE_ANCHOR = {"networking": ["ANET", "CLS", "ETN"], "ems": ["ANET", "CLS", "ETN"],
                "electrical": ["ANET", "CLS", "ETN"], "payer": ["UNH", "JNJ", "LLY"]}
VALUE_METRIC = {}
for _g, _ts in VALUE_GROUPS.items():
    for _t in _ts:
        VALUE_METRIC[_t] = "ev_sales" if _g == "neocloud" else ("ev_ebitda" if _g == "energy" else "pe")
VALUE_GROUP_OF = {t: g for g, ts in VALUE_GROUPS.items() for t in ts}
ORD = {"C": 0, "B": 1, "A": 2, "A+": 3}
GRADES = ("A+", "A", "B", "C")

# Set by build_panels on every call: the analyst score/stance panels for
# the dashboard risk display (see the note at the end of build_panels).
# Read-only for the snapshot builder; the paper trade never reads it.
LAST_ANALYST_PANELS = None


def log_line(text):
    with open(LOG, "a") as f:
        f.write(text.rstrip("\n") + "\n")


# ---------------- state ----------------
def read_state():
    rows = list(csv.DictReader(open(LEDGER)))
    last = rows[-1]
    status = {}
    if os.path.exists(STATUS):
        try:
            status = json.load(open(STATUS))
        except Exception:
            status = {}
    return {
        "rows": rows,
        "last": last,
        "date": pd.Timestamp(last["date"]),
        "spy_shares": float(last["spy_shares"]),
        "park_shares": float(last["park_shares"]),
        "sleeve_ticker": last["sleeve_ticker"] or None,
        "sleeve_entry_date": last["sleeve_entry_date"] or None,
        "sleeve_entry_px": float(last["sleeve_entry_px"]) if last["sleeve_entry_px"] else None,
        "sleeve_shares": float(last["sleeve_shares"]),
        "sleeve_cost_basis": float(last["sleeve_cost_basis"]) if last["sleeve_cost_basis"] else 0.0,
        "peak": float(last["peak_value"]),
        "sessions": int(last["sessions_since_start"]),
        "last_month_noted": status.get("last_month_noted", "2026-11"),
    }


def write_status(d):
    json.dump(d, open(STATUS, "w"), indent=1, default=str)


# ---------------- prices ----------------
def load_history(t):
    """Shared cache (through Nov 6, 2026) + forward cache (after Nov 6)."""
    frames = []
    p = f"{SHARED_PRICES}/{t}.csv"
    if os.path.exists(p):
        frames.append(pd.read_csv(p, index_col=0, parse_dates=True))
    p2 = f"{FWD_PRICES}/{t}.csv"
    if os.path.exists(p2):
        frames.append(pd.read_csv(p2, index_col=0, parse_dates=True))
    if not frames:
        return None
    df = pd.concat(frames)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df


def fetch_new_bars():
    """Download daily bars for all tickers from 2026-11-06 to today and merge
    them into the forward cache. Returns (latest_spy_date, notes).
    Never fabricates: on failure returns (None, [error])."""
    import yfinance as yf
    notes = []
    end = (pd.Timestamp.today() + timedelta(days=1)).strftime("%Y-%m-%d")
    try:
        data = yf.download(TICKERS, start="2026-11-06", end=end,
                           auto_adjust=False, progress=False, group_by="ticker")
    except Exception as e:
        return None, [f"yfinance download failed: {e}"]
    latest = None
    os.makedirs(FWD_PRICES, exist_ok=True)
    for t in TICKERS:
        try:
            sub = data[t] if isinstance(data.columns, pd.MultiIndex) else data
        except Exception:
            notes.append(f"{t}: no data in download")
            continue
        sub = sub.dropna(subset=["Close"])
        if sub.empty:
            notes.append(f"{t}: no bars returned")
            continue
        sub = sub[["Open", "High", "Low", "Close", "Adj Close", "Volume"]]
        p2 = f"{FWD_PRICES}/{t}.csv"
        if os.path.exists(p2):
            old = pd.read_csv(p2, index_col=0, parse_dates=True)
            sub = pd.concat([old, sub])
            sub = sub[~sub.index.duplicated(keep="last")].sort_index()
        sub.to_csv(p2)
        if t == "SPY":
            latest = sub.index.max()
    if latest is None:
        notes.append("SPY: no bars returned; cannot determine trading calendar")
    return latest, notes


# ---------------- EDGAR refresh (reset days only) ----------------
def refresh_edgar():
    """Re-fetch SEC EDGAR company facts for the universe into this folder's
    cache. Existing files are replaced only on a successful, valid download.
    Returns (n_refreshed, n_failed, notes)."""
    notes = []
    refreshed, failed = 0, 0
    try:
        req = urllib.request.Request("https://www.sec.gov/files/company_tickers.json", headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            tickers = json.load(r)
        json.dump(tickers, open(f"{BASE}/data/company_tickers.json", "w"))
    except Exception as e:
        return 0, 0, [f"company_tickers.json fetch failed: {e} (EDGAR refresh skipped)"]
    cik = {v["ticker"]: v["cik_str"] for v in tickers.values()}
    for t in TICKERS:
        c = cik.get(t)
        if c is None:
            failed += 1
            notes.append(f"{t}: NO CIK")
            continue
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(c):010d}.json"
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
            j = json.loads(raw)
            if not j.get("facts"):
                raise ValueError("no facts in response")
            open(f"{EDGAR_DIR}/{t}.json", "wb").write(raw)
            refreshed += 1
        except Exception as e:
            failed += 1
            notes.append(f"{t}: refresh failed ({e}); kept cached file")
        time.sleep(0.2)  # SEC fair access: max 10 req/s
    return refreshed, failed, notes


# ---------------- EDGAR quarterly series (copied from grading test) ----------------
EXCLUDE_DERIVED = {"UNH", "CIFR", "SLB"}


def build_quarters(t):
    """Quarterly {end, rev, ni, gp, filed} dicts, PIT by filed date.
    Same parsing as build_edgar_gate.build_timeline (quarterly 10-Q + FY-derived Q4)."""
    try:
        raw = json.load(open(f"{EDGAR_DIR}/{t}.json"))
    except Exception:
        return [], "no EDGAR file"
    facts = raw.get("facts", {})
    taxonomy = None
    rev_series = None
    for tax, rev_cands in (("us-gaap", beg.REV_CANDS), ("ifrs-full", beg.REV_CANDS_IFRS)):
        if tax not in facts:
            continue
        cand = []
        for c in rev_cands:
            s, cur = beg.concept_series(facts, tax, c)
            cand.append((c, s, cur))
        scored = sorted(((len(beg.split_series(s)[0]), c, s, cur) for c, s, cur in cand), reverse=True)
        ni_s = beg.merge_series([beg.concept_series(facts, tax, c)[0] for c in (["NetIncomeLoss", "ProfitLoss"] if tax == "us-gaap" else ["ProfitLoss"])])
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
    ni_cands = ["NetIncomeLoss", "ProfitLoss"] if taxonomy == "us-gaap" else ["ProfitLoss"]
    ni_s = beg.merge_series([beg.concept_series(facts, taxonomy, c)[0] for c in ni_cands])
    gp_s, _ = beg.concept_series(facts, taxonomy, "GrossProfit")
    cost_cands = beg.COST_CANDS if taxonomy == "us-gaap" else beg.COST_CANDS_IFRS
    scored_cost = sorted(((len(beg.split_series(beg.concept_series(facts, taxonomy, c)[0])[0]), c, beg.concept_series(facts, taxonomy, c)[0]) for c in cost_cands), key=lambda x: -x[0])
    cost_s = beg.merge_series([s for _, _, s in scored_cost])
    if t in EXCLUDE_DERIVED and len(beg.split_series(gp_s)[0]) == 0 and len(beg.split_series(gp_s)[1]) == 0:
        return [], "derived GP excluded (does not match filer)"
    gp_q, gp_fy = beg.split_series(gp_s)
    rev_q, rev_fy = beg.split_series(rev_series)
    ni_q, ni_fy = beg.split_series(ni_s)
    cost_q, cost_fy = beg.split_series(cost_s)
    rev_by = {d["end"]: d for d in rev_q}
    ni_by = {d["end"]: d for d in ni_q}
    gp_by = {d["end"]: d for d in gp_q}
    cost_by = {d["end"]: d for d in cost_q}
    allow_derived = True
    if (len(gp_q) > 0 or len(gp_fy) > 0):
        diffs = []
        for end in sorted(set(rev_by) & set(gp_by) & set(cost_by)):
            if gp_by[end]["val"]:
                diffs.append(abs((rev_by[end]["val"] - cost_by[end]["val"]) - gp_by[end]["val"]) / abs(gp_by[end]["val"]))
        if len(diffs) >= 10 and diffs and sum(1 for d in diffs if d <= 0.005) / len(diffs) < 0.5:
            allow_derived = False
    quarters = []
    for end in sorted(set(rev_by) | set(ni_by)):
        if end not in rev_by or end not in ni_by:
            continue
        gp = gp_by[end]["val"] if end in gp_by else (rev_by[end]["val"] - cost_by[end]["val"] if (allow_derived and end in cost_by) else None)
        quarters.append({"end": end, "rev": rev_by[end]["val"], "ni": ni_by[end]["val"], "gp": gp, "filed": rev_by[end]["filed"]})
    rev_fy_by = {d["end"]: d for d in rev_fy}
    ni_fy_by = {d["end"]: d for d in ni_fy}
    gp_fy_by = {d["end"]: d for d in gp_fy}
    cost_fy_by = {d["end"]: d for d in cost_fy}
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


def build_share_info(t, upto=None, window_start=None):
    """Split-adjusted share series + cap closes for one ticker.

    Returns a dict: points [(filed Timestamp, adjusted shares)],
    closes {date: close} and splits from the same Yahoo response,
    no_data_reason (stop rule / ADR exception / fetch failure) or
    None, and the share_basis ShareSeries for audit. Adjusted shares
    are on the cap closes' scale; CAP must use those closes, not the
    spliced technical CLOSE panel (whose pre-split segment keeps the
    old scale across a split after its cache vintage).
    """
    upto_date = upto.date() if hasattr(upto, "date") else upto
    window_date = (window_start.date()
                   if hasattr(window_start, "date") else window_start)
    memo_key = (t, upto_date, window_date)
    if memo_key in _SHARE_INFO_MEMO:
        return _SHARE_INFO_MEMO[memo_key]
    info = {"points": None, "closes": {}, "splits": [],
            "no_data_reason": None, "series": None, "stale": False,
            "provenance": None}
    if t in SHARE_BASIS_EXCEPTIONS:
        info["no_data_reason"] = SHARE_BASIS_EXCEPTIONS[t]
        _SHARE_INFO_MEMO[memo_key] = info
        return info
    try:
        raw = json.load(open(f"{EDGAR_DIR}/{t}.json"))
    except Exception:
        info["no_data_reason"] = "no EDGAR file"
        _SHARE_INFO_MEMO[memo_key] = info
        return info
    facts = raw.get("facts", {})
    if not sb.select_share_points(facts, beg.PERIODIC_FORMS):
        info["no_data_reason"] = "no share-count facts"
        _SHARE_INFO_MEMO[memo_key] = info
        return info
    try:
        cap_prices = sb.load_or_fetch_cap_prices(
            t, CAP_PRICE_DIR, upto=upto_date)
    except Exception as e:
        # Never fall back to raw counts x split-adjusted closes:
        # that is the bug being repaired. No data instead.
        info["no_data_reason"] = f"cap closes/splits unavailable: {e}"
        _SHARE_INFO_MEMO[memo_key] = info
        return info
    series = sb.point_in_time_shares(
        facts, cap_prices.splits, beg.PERIODIC_FORMS,
        window_start=window_date)
    info["series"] = series
    info["closes"] = cap_prices.closes
    info["splits"] = cap_prices.splits
    info["stale"] = cap_prices.stale
    if series.steps and series.no_data_reason is not None:
        # Ani 2026-12-29: a >=1.8x step that validates against
        # Yahoo quoted cap is real issuance, not missing data
        # (IREN/WULF/CORZ/CRWV). Quote fetch failure fails closed.
        try:
            quote = sb.fetch_yahoo_quote(t)
            latest_close = cap_prices.closes[cap_prices.last_close_date]
            sb.validate_step_series(
                series, quote["market_cap"], latest_close,
                quoted_shares=quote["shares_outstanding"],
                quoted_price=quote["price"],
                as_of=cap_prices.last_close_date)
        except Exception as e:
            series.no_data_reason += (
                f"; Yahoo quote validation unavailable: {e}")
    info["provenance"] = series.provenance
    info["no_data_reason"] = series.no_data_reason
    if series.no_data_reason is None:
        info["points"] = [(pd.Timestamp(p.filed), p.adjusted)
                          for p in series.points]
    _SHARE_INFO_MEMO[memo_key] = info
    return info


def build_shares(t, upto=None, window_start=None):
    """Split-adjusted point-in-time shares: [(filed, adjusted)] by
    filed date, or None when the name is value no-data (stop rule,
    ADR exception, no facts, or cap closes/splits unavailable).
    Callers computing cap must use build_share_info's closes."""
    return build_share_info(t, upto=upto,
                            window_start=window_start)["points"]


def build_shares_legacy(t):
    """Pre-repair share series, verbatim: raw as-filed counts,
    CommonStockSharesOutstanding else weighted-average, pts.sort()
    max-value selection. Used ONLY by build_panels'
    value_basis="frozen_legacy" so the frozen-history revision count
    keeps comparing against the basis the adopted history was built
    on. Never use for live grades."""
    try:
        raw = json.load(open(f"{EDGAR_DIR}/{t}.json"))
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


# ---------------- shared opinion machinery (desk/opinions.py, exact) ----------------
def average_rank(values):
    order = np.argsort(values, kind="mergesort")
    sv = values[order]
    ranks = np.empty(len(values), dtype=float)
    i = 0
    while i < len(values):
        j = i
        while j + 1 < len(values) and sv[j + 1] == sv[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0
        i = j + 1
    return ranks


def percentile_rank(scores):
    out = np.full_like(scores, np.nan, dtype=float)
    for t in range(scores.shape[0]):
        row = scores[t]
        known = np.isfinite(row)
        n = int(known.sum())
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
    held = raw.copy()
    run = np.ones(raw.shape[1], dtype=int)
    for t in range(1, raw.shape[0]):
        run = np.where(raw[t] == raw[t - 1], run + 1, 1)
        held[t] = np.where(run >= sessions, raw[t], held[t - 1])
    return held


def conviction_from_ranks(ranks, sharpness=2.0):
    centred = np.clip((ranks - 0.5) * 2.0, -1.0, 1.0)
    with np.errstate(all="ignore"):
        return np.sign(centred) * np.abs(centred) ** (1.0 / sharpness)


def opinion(scores):
    ranks = percentile_rank(scores)
    return persist(stances_from_ranks(ranks)), conviction_from_ranks(ranks)


def trailing_sum(x, length, skip=0):
    known = np.isfinite(x)
    filled = np.where(known, x, 0.0)
    cum = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(filled, axis=0)])
    cnt = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(known, axis=0)])
    out = np.full_like(x, np.nan, dtype=float)
    for t in range(length + skip - 1, x.shape[0]):
        end = t - skip + 1
        start = end - length
        complete = (cnt[end] - cnt[start]) == length
        out[t] = np.where(complete, cum[end] - cum[start], np.nan)
    return out


def ema_arr(x, n):
    return pd.DataFrame(x).ewm(span=n, adjust=False).mean().values


# ---------------- panel build + grading (copied from grading test) ----------------

def _ttm_quarter_series(t, tag_cands):
    """Quarterly TTM sums PIT by filed date for a flow concept; USD only."""
    try:
        raw = json.load(open(f"{EDGAR_DIR}/{t}.json"))
    except Exception:
        return []
    facts = raw.get("facts", {})
    for tax in ("us-gaap", "ifrs-full"):
        if tax not in facts:
            continue
        series_list, currencies = [], []
        for c in tag_cands.get(tax, []):
            ser, cur = beg.concept_series(facts, tax, c)
            if ser:
                series_list.append(ser); currencies.append(cur)
        if not series_list or any(c != "USD" for c in currencies):
            continue
        merged = beg.merge_series(series_list)
        q, fy = beg.split_series(merged)
        by_end = {d["end"]: d for d in q}
        for f in fy:
            prior = sorted([d for d in q if d["end"] < f["end"] and d["end"] > f["end"] - pd.Timedelta(days=400)], key=lambda d: d["end"])[-3:]
            if len(prior) == 3 and f["end"] not in by_end:
                by_end[f["end"]] = {"end": f["end"], "val": f["val"] - sum(x["val"] for x in prior), "filed": f["filed"]}
        qs = sorted(by_end.values(), key=lambda d: d["end"])
        out = []
        for k in range(3, len(qs)):
            out.append((qs[k]["filed"], float(sum(x["val"] for x in qs[k-3:k+1]))))
        if out:
            return sorted(out)
    return []


def build_ttm_ebitda(t):
    """TTM EBITDA = TTM operating income + TTM D&A, USD, PIT by filed date.
    Each leg TTM'd separately; combined only where both known by a date."""
    op = _ttm_quarter_series(t, {"us-gaap": ["OperatingIncomeLoss"],
                                 "ifrs-full": ["ProfitLossFromOperatingActivities"]})
    da = _ttm_quarter_series(t, {"us-gaap": ["DepreciationDepletionAndAmortization",
                                             "DepreciationAndAmortization", "Depreciation"],
                                 "ifrs-full": ["DepreciationExpense", "AdjustmentsForDepreciationExpense"]})
    if op and da:
        out = []
        for filed, v in op:
            prior = [x for x in da if x[0] <= filed]
            if prior:
                out.append((filed, v + prior[-1][1]))
        if out:
            return out
    # Fallback (energy filers with no OperatingIncomeLoss tag):
    # EBITDA = net income + tax + interest + D&A, each TTM, PIT.
    ni = _ttm_quarter_series(t, {"us-gaap": ["NetIncomeLoss"], "ifrs-full": ["ProfitLoss"]})
    tax = _ttm_quarter_series(t, {"us-gaap": ["IncomeTaxExpenseBenefit"]})
    intr = _ttm_quarter_series(t, {"us-gaap": ["InterestExpense", "InterestAndDebtExpense"]})
    if not (ni and tax and da):
        return []
    out = []
    for filed, v in ni:
        legs = []
        for series in (tax, da):
            prior = [x for x in series if x[0] <= filed]
            if not prior:
                legs = None; break
            legs.append(prior[-1][1])
        if legs is None:
            continue
        prior_i = [x for x in intr if x[0] <= filed]
        out.append((filed, v + sum(legs) + (prior_i[-1][1] if prior_i else 0.0)))
    return out


def build_net_debt(t):
    """PIT net debt (debt - cash) by filed date, USD only; [] if unavailable."""
    try:
        raw = json.load(open(f"{EDGAR_DIR}/{t}.json"))
    except Exception:
        return []
    facts = raw.get("facts", {})

    def instants(tags):
        pts = []
        for tax in ("us-gaap", "ifrs-full"):
            for tag in tags.get(tax, []):
                ser, cur = beg.concept_series(facts, tax, tag)
                if cur != "USD":
                    continue
                for (start, end), (val, filed, form) in ser.items():
                    if start is None:
                        pts.append((filed, end, val))
            if pts:
                break
        return sorted(pts)

    def latest_asof(pts, filed):
        prior = [x for x in pts if x[0] <= filed]
        return prior[-1][2] if prior else None

    debt_total = instants({"us-gaap": ["DebtLongtermAndShorttermCombinedAmount", "LongTermDebt",
                                       "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",
                                       "LongTermDebtAndCapitalLeaseObligations"],
                           "ifrs-full": ["Borrowings"]})
    debt_nc = instants({"us-gaap": ["LongTermDebtNoncurrent"]})
    debt_cur = instants({"us-gaap": ["DebtCurrent", "LongTermDebtCurrent", "ConvertibleDebtCurrent"]})
    cash = instants({"us-gaap": ["CashAndCashEquivalentsAtCarryingValue", "Cash",
                                 "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
                     "ifrs-full": ["CashAndCashEquivalents"]})
    if not cash or not (debt_total or debt_nc or debt_cur):
        return []
    dates = sorted({x[0] for x in debt_total + debt_nc + debt_cur + cash})
    out = []
    for filed in dates:
        c = latest_asof(cash, filed)
        nc, cur, tot = latest_asof(debt_nc, filed), latest_asof(debt_cur, filed), latest_asof(debt_total, filed)
        debt = (nc + (cur or 0.0)) if nc is not None else tot
        if debt is None or c is None:
            continue
        out.append((filed, float(debt - c)))
    return out

def build_panels(upto, value_basis="live"):
    # value_basis="frozen_legacy": pre-Dec-15 value analyst (log TTM P/S
    # vs AI/software sides + size buckets, shares filled only for names
    # with parsed EDGAR quarters) — used ONLY by build_daily_actions'
    # fidelity gate against the adopted history built on that basis.
    # Live grading always uses the per-ticker metric adopted Dec 15.
    """Build all analyst score panels through `upto` (a trading day) and
    return (cal, grades, conviction) for the H2 weights (equal, value 1,
    veto on, no sentiment). Scores at each date depend only on data up to
    that date, so truncating the calendar at `upto` reproduces the backtest's
    computation at that date exactly."""
    uix = {t: j for j, t in enumerate(UNIVERSE)}
    N = len(UNIVERSE)
    prices, adj, vols, highs, lows = {}, {}, {}, {}, {}
    for t in TICKERS:
        df = load_history(t)
        if df is None:
            raise RuntimeError(f"no price history for {t}")
        df = df[df.index <= upto]
        prices[t] = df["Close"]
        adj[t] = df["Adj Close"] if "Adj Close" in df else df["Close"]
        vols[t] = df["Volume"]
        highs[t] = df["High"]
        lows[t] = df["Low"]
    cal = prices["SPY"].index
    cal = cal[~cal.duplicated(keep="last")].sort_values()
    T = len(cal)

    def panel(series_dict):
        return np.column_stack([series_dict[t].reindex(cal).values.astype(float) for t in UNIVERSE])

    CLOSE = panel(prices)
    ADJ = panel(adj)
    VOL = panel(vols)
    HIGH = panel(highs)
    LOW = panel(lows)
    SPY_ADJ = adj["SPY"].reindex(cal).values.astype(float)
    with np.errstate(all="ignore"):
        factor = np.where(CLOSE > 0, ADJ / CLOSE, np.nan)
    HIGH_A = HIGH * factor
    LOW_A = LOW * factor
    LOGRET = np.full_like(ADJ, np.nan)
    LOGRET[1:] = np.log(ADJ[1:] / ADJ[:-1])
    SPY_LOGRET = np.full(T, np.nan)
    SPY_LOGRET[1:] = np.log(SPY_ADJ[1:] / SPY_ADJ[:-1])

    def latest_idx(filed_dates, session_date):
        return bisect.bisect_right(filed_dates, session_date) - 1

    # --- fundamental legs + TTM revenue + shares, PIT by filed date ---
    FUND_LEGS = {k: np.full((T, N), np.nan) for k in ("yoy", "qoq", "accel", "gm")}
    TTM_REV = np.full((T, N), np.nan)
    TTM_NI = np.full((T, N), np.nan)
    TTM_EBITDA = np.full((T, N), np.nan)
    NET_DEBT = np.full((T, N), np.nan)
    SH_OUT = np.full((T, N), np.nan)
    # Cap closes: same Yahoo response as the splits that adjusted
    # SH_OUT (share_basis). Frozen-legacy keeps CAP = SH_OUT * CLOSE
    # exactly as the adopted history was built.
    CAP_CLOSE = CLOSE.copy()
    VALUE_NO_DATA = {}
    share_infos = {}
    if value_basis != "frozen_legacy":
        # Prefetch closes+splits in parallel; per-name failures are
        # recorded as no-data inside build_share_info, never fatal.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=8) as pool:
            share_infos = dict(zip(UNIVERSE, pool.map(
                lambda t: build_share_info(t, upto=upto,
                                           window_start=cal[0]),
                UNIVERSE)))
    for j, t in enumerate(UNIVERSE):
        qs, _note = build_quarters(t)
        if qs:
            filed = [q["filed"] for q in qs]
            revs = np.array([q["rev"] for q in qs], dtype=float)
            gps = np.array([q["gp"] if q["gp"] is not None else np.nan for q in qs], dtype=float)
            for i, dt in enumerate(cal):
                k = latest_idx(filed, dt)
                if k < 0:
                    continue
                if k >= 5:
                    with np.errstate(all="ignore"):
                        if revs[k] > 0 and revs[k - 4] > 0:
                            FUND_LEGS["yoy"][i, j] = np.log(revs[k] / revs[k - 4])
                        if revs[k] > 0 and revs[k - 1] > 0:
                            FUND_LEGS["qoq"][i, j] = np.log(revs[k] / revs[k - 1])
                        yoy = FUND_LEGS["yoy"][i, j]
                        if np.isfinite(yoy) and revs[k - 1] > 0 and revs[k - 5] > 0:
                            FUND_LEGS["accel"][i, j] = yoy - np.log(revs[k - 1] / revs[k - 5])
                if revs[k] > 0 and np.isfinite(gps[k]):
                    FUND_LEGS["gm"][i, j] = gps[k] / revs[k]
                if k >= 3:
                    TTM_REV[i, j] = float(np.sum(revs[k - 3:k + 1]))
                    _nis = [qs[m]["ni"] for m in range(k - 3, k + 1)]
                    if all(v is not None for v in _nis):
                        TTM_NI[i, j] = float(np.sum(_nis))
        # FIX (authorised 2026-11-10, daily-grading build): fill shares ONLY
        # for tickers with parsed EDGAR quarters — restores the grading
        # test's `if not qs: continue` skip rule. Without it, CIFR/NBIS/ASML
        # gain finite market caps and shift the value analyst's size
        # buckets (41/2,808 reset-grade cells flipped vs the adopted
        # history). See files/daily-grading-build-2026-11-10.md.
        if value_basis == "frozen_legacy":
            sh = build_shares_legacy(t) if qs else None
        else:
            info = share_infos[t]
            sh = info["points"]
            if info["no_data_reason"]:
                # Stop rule / ADR / unavailable: SH_OUT stays NaN, so
                # CAP and the multiple are NaN, the value score is
                # NaN (stance 0, no data), and the name cannot enter
                # a peer median either.
                VALUE_NO_DATA[t] = info["no_data_reason"]
            elif info["closes"]:
                cap_series = pd.Series(
                    {pd.Timestamp(d): c
                     for d, c in info["closes"].items()})
                CAP_CLOSE[:, j] = cap_series.reindex(cal).values.astype(float)
        for _panel, _series in ((TTM_EBITDA, build_ttm_ebitda(t)), (NET_DEBT, build_net_debt(t))):
            if _series:
                _dates = [d for d, _ in _series]; _vals = [v for _, v in _series]
                for i, dt in enumerate(cal):
                    k = latest_idx(_dates, dt)
                    if k >= 0:
                        _panel[i, j] = _vals[k]
        if sh:
            sdates = [d for d, _ in sh]
            svals = [v for _, v in sh]
            for i, dt in enumerate(cal):
                k = latest_idx(sdates, dt)
                if k >= 0:
                    SH_OUT[i, j] = svals[k]

    legs = [FUND_LEGS[k] for k in ("yoy", "qoq", "accel", "gm")]
    ranked = np.stack([percentile_rank(leg) for leg in legs], axis=0)
    known = np.isfinite(ranked).sum(axis=0)
    with np.errstate(all="ignore"):
        FUND_SCORE = np.where(known >= 2, np.nanmean(ranked, axis=0), np.nan)

    # --- technical analyst ---
    def weekly_ema_series(close_col, n=21):
        s = pd.Series(close_col, index=cal)
        wk = s.resample("W-FRI").last()
        return wk.ewm(span=n, adjust=False).mean().reindex(cal, method="ffill").values

    def slope(x, n=5):
        out = np.full_like(x, np.nan, dtype=float)
        with np.errstate(all="ignore"):
            out[n:] = (x[n:] - x[:-n]) / np.abs(x[:-n])
        return out

    E21 = ema_arr(CLOSE, 21)
    E50 = ema_arr(CLOSE, 50)
    W21 = np.column_stack([weekly_ema_series(CLOSE[:, j]) for j in range(N)])
    W21_SLOPE = slope(W21)
    E21_SLOPE = slope(E21)
    with np.errstate(all="ignore"):
        WEEKLY_TREND = np.where((CLOSE > W21) & (W21_SLOPE > 0), 1.0, np.where((CLOSE < W21) & (W21_SLOPE < 0), -1.0, 0.0))
        WEEKLY_TREND = np.where(np.isfinite(W21_SLOPE), WEEKLY_TREND, np.nan)
        DAILY_TREND = np.where((E21 > E50) & (E21_SLOPE > 0), 1.0, np.where((E21 < E50) & (E21_SLOPE < 0), -1.0, 0.0))
        DAILY_TREND = np.where(np.isfinite(E50), DAILY_TREND, np.nan)

    def rolling_beta(logret, mkt, lookback=120):
        own = pd.DataFrame(logret)
        m = pd.Series(mkt)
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
                middle = np.nanmean(piece, axis=0)
                spread = np.nanstd(piece, axis=0)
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

    HIGH60 = rolling_extreme(HIGH_A, 60, True)
    LOW60 = rolling_extreme(LOW_A, 60, False)
    with np.errstate(all="ignore"):
        RANGE60 = (CLOSE - LOW60) / (HIGH60 - LOW60)

    def fill_most_stretched(measure, close):
        with np.errstate(all="ignore"):
            worst = np.max(np.where(np.isfinite(measure), measure, -np.inf), axis=1)
        worst = np.where(np.isfinite(worst), worst, 0.0)
        return np.where(np.isfinite(measure) | ~np.isfinite(close), measure, worst[:, None])

    FADE = -fill_most_stretched(BAND, ADJ)
    AI_IDX = [uix[t] for t in AI_SIDE]
    SW_IDX = [uix[t] for t in SW_SIDE]

    def basket_logret(idx):
        return np.nanmean(LOGRET[:, idx], axis=1)

    AI_DAILY = basket_logret(AI_IDX)
    AI_TREND60 = trailing_sum(AI_DAILY[:, None], 60)[:, 0]
    up = np.isfinite(AI_TREND60) & (AI_TREND60 > 0)
    TECH_SCORE = np.where(up[:, None],
                          rank_blend(WEEKLY_TREND, DAILY_TREND, MOM, RANGE60),
                          rank_blend(WEEKLY_TREND, DAILY_TREND, MOM, FADE))

    # --- value analyst: per-ticker metric vs peer-group median ---
    # Ani adopted live 2026-12-15. Score = -log(multiple / peer median);
    # opinion() rank thresholds unchanged (top/bottom 30% after persist).
    # Multiple by economics: neocloud EV/TTM sales, energy EV/TTM EBITDA,
    # others trailing P/E (cap/TTM NI, NI>0 only). Singleton bank/utility
    # and ETFs: no score (neutral, flagged in snapshot reasons). Missing
    # or non-USD fundamentals: no score, never invented.
    # Live: adjusted shares x closes from the same Yahoo response as
    # the splits (CAP_CLOSE). Frozen-legacy: CAP_CLOSE is CLOSE and
    # SH_OUT is the legacy raw series, reproducing the adopted basis.
    CAP = SH_OUT * CAP_CLOSE
    if value_basis == "frozen_legacy":
        with np.errstate(all="ignore"):
            PS = np.log(np.where(TTM_REV > 0, CAP / np.where(TTM_REV > 0, TTM_REV, np.nan), np.nan))
        ELIGIBLE = np.array([t in SIDES for t in UNIVERSE])
        GROUP_IDS = np.array([0 if SIDES.get(t) == "ai" else (1 if SIDES.get(t) == "software" else -1) for t in UNIVERSE])
        def relative_to_group(values, groups, min_peers=3):
            out = np.full(values.shape, np.nan, dtype=float)
            for t_ in range(values.shape[0]):
                row, ids = values[t_], groups[t_]
                for label in np.unique(ids[ids >= 0]):
                    members = (ids == label) & np.isfinite(row)
                    if members.sum() >= min_peers:
                        out[t_, members] = row[members] - np.median(row[members])
            return out
        def size_groups(cap, eligible, buckets=3, min_peers=3):
            ids = np.full(cap.shape, -1, dtype=int)
            for t_ in range(cap.shape[0]):
                known = np.flatnonzero(np.isfinite(cap[t_]) & eligible)
                if len(known) < buckets * min_peers:
                    continue
                order = known[np.argsort(cap[t_, known])]
                for i_, column in enumerate(order):
                    ids[t_, column] = min(buckets - 1, i_ * buckets // len(order))
            return ids
        def cheapness(multiple, peer_groups, cap, eligible):
            against_peers = -relative_to_group(multiple, peer_groups)
            against_size = -relative_to_group(multiple, size_groups(cap, eligible))
            blended = rank_blend(against_peers, against_size)
            return np.where(np.isfinite(blended), blended, against_peers)
        GROUPS_T = np.broadcast_to(GROUP_IDS[None, :], (T, N))
        VALUE_SCORE = cheapness(PS, GROUPS_T, CAP, ELIGIBLE)
        VALUE_SCORE = np.where(ELIGIBLE[None, :], VALUE_SCORE, np.nan)
    else:
        EV = CAP + NET_DEBT
        MULT = np.full((T, N), np.nan)
        for j, t in enumerate(UNIVERSE):
            metric = VALUE_METRIC.get(t)
            if metric == "ev_sales":
                with np.errstate(all="ignore"):
                    MULT[:, j] = np.where((TTM_REV[:, j] > 0) & (EV[:, j] > 0), EV[:, j] / np.where(TTM_REV[:, j] > 0, TTM_REV[:, j], np.nan), np.nan)
            elif metric == "ev_ebitda":
                with np.errstate(all="ignore"):
                    MULT[:, j] = np.where((TTM_EBITDA[:, j] > 0) & (EV[:, j] > 0), EV[:, j] / np.where(TTM_EBITDA[:, j] > 0, TTM_EBITDA[:, j], np.nan), np.nan)
            elif metric == "pe":
                with np.errstate(all="ignore"):
                    MULT[:, j] = np.where((TTM_NI[:, j] > 0) & (CAP[:, j] > 0), CAP[:, j] / np.where(TTM_NI[:, j] > 0, TTM_NI[:, j], np.nan), np.nan)
        VALUE_SCORE = np.full((T, N), np.nan)
        for g, members in VALUE_GROUPS.items():
            # UNIVERSE may be a frozen subset (fidelity gate drops names
            # without recorded history, e.g. AMZN/NFLX): intersect groups
            # and anchors with the active universe instead of KeyError.
            members = [t for t in members if t in uix]
            anchor = [t for t in VALUE_ANCHOR.get(g, members) if t in uix]
            if len(anchor) < 2 or not members:
                continue
            aidx = [uix[t] for t in anchor]
            for t in members:
                j = uix[t]
                peers = np.delete(MULT[:, aidx], aidx.index(j), axis=1) if j in aidx else MULT[:, aidx]
                with np.errstate(all="ignore"):
                    med = np.nanmedian(np.where(np.isfinite(peers), peers, np.nan), axis=1)
                    VALUE_SCORE[:, j] = np.where((MULT[:, j] > 0) & (med > 0), -np.log(MULT[:, j] / med), np.nan)

    # --- rotation analyst ---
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

    # --- opinions -> stances + conviction ---
    F_ST, F_CV = opinion(FUND_SCORE)
    T_ST, T_CV = opinion(TECH_SCORE)
    V_ST, V_CV = opinion(VALUE_SCORE)
    R_ST, R_CV = opinion(ROT_SCORE)

    # --- grading (desk/grading.py grade_stances, H2 weights, veto on, no sentiment) ---
    def analyst_weights(weights, names):
        equal = {n: 0.5 if n == "rotation" else 1.0 for n in names}
        if not weights:
            return equal
        raw = {n: float(weights.get(n, equal[n])) for n in names}
        scale = sum(equal.values()) / max(sum(raw.values()), 1e-12)
        return {n: w * scale for n, w in raw.items()}

    H2_W = {"fundamental": 1.0, "technical": 1.0, "value": 1.0, "rotation": 0.5}
    names = ("fundamental", "technical", "value", "rotation")
    stances = {"fundamental": F_ST, "technical": T_ST, "value": V_ST, "rotation": R_ST}
    convs = {"fundamental": F_CV, "technical": T_CV, "value": V_CV, "rotation": R_CV}
    w = analyst_weights(H2_W, names)
    votes = np.zeros((T, N))
    for n in names:
        votes = votes + w[n] * stances[n]
    grades = np.zeros((T, N), dtype=int)
    both_bullish = (F_ST == 1) & (T_ST == 1)
    grades[votes >= 0.5] = ORD["B"]
    a_grade = (votes >= 2) | (both_bullish & (votes >= 1.5))
    grades[a_grade] = ORD["A"]
    summed = np.zeros((T, N))
    for n in names:
        summed = summed + w.get(n, 1.0) * np.nan_to_num(convs[n])
    vetoed = (F_ST == -1) | (T_ST == -1) | (V_ST == -1)
    grades[vetoed & (grades > ORD["B"])] = ORD["B"]
    # Dashboard risk display (read-only exposure, no behaviour change):
    # the analyst score/stance panels, so the snapshot builder can apply
    # the risk test's exact tune-trained logistic to the same point-in-time
    # features without recomputing the panels. Nothing in the paper trade
    # reads this — grades, sizes and rules are untouched; run_daily and
    # grade_asof ignore it.
    global LAST_ANALYST_PANELS
    LAST_ANALYST_PANELS = {
        "fund_score": FUND_SCORE, "tech_score": TECH_SCORE,
        "value_score": VALUE_SCORE, "rot_score": ROT_SCORE,
        "fund_stance": F_ST, "tech_stance": T_ST,
        "value_stance": V_ST, "rot_stance": R_ST,
        # Split-cap repair audit surface: why a name's value stance
        # is no-data, and the cap panel behind the multiples.
        "value_no_data": VALUE_NO_DATA, "cap": CAP,
        "shares_adjusted": SH_OUT, "cap_close": CAP_CLOSE,
    }
    return cal, grades, summed, uix


# ---------------- daily run ----------------
def trading_calendar():
    df = load_history("SPY")
    cal = df.index[~df.index.duplicated(keep="last")].sort_values()
    return cal


def session_index(cal, d):
    """Trading days elapsed since START (Nov 9, 2026 = session 0)."""
    return int(((cal > START) & (cal <= d)).sum())


def anchor_session_index(cal, d):
    """Trading days elapsed since RESET_ANCHOR (2022-10-03, the backtest
    grid). Reset days are anchor sessions divisible by RESET_EVERY."""
    return int(((cal > RESET_ANCHOR) & (cal <= d)).sum())


def adj_close(t, d):
    df = load_history(t)
    return float(df.loc[d, "Adj Close"])


def evaluate_window():
    """Formal forward-window evaluation vs the same gate. Returns a text verdict."""
    rows = list(csv.DictReader(open(LEDGER)))
    rows = [r for r in rows if r["action"] != "INITIALISE" or True]
    vals = [float(r["total_value"]) for r in rows]
    dates = [pd.Timestamp(r["date"]) for r in rows]
    start_val = float(rows[0]["total_value"])
    total = vals[-1] / start_val - 1
    peak = max(vals)
    mdd = min(v / max(vals[:i + 1]) - 1 for i, v in enumerate(vals))
    rets = np.diff(np.array(vals)) / np.array(vals[:-1])
    sharpe = float(np.mean(rets) / np.std(rets) * np.sqrt(252)) if len(rets) > 1 and np.std(rets) > 0 else float("nan")
    spy = load_history("SPY")
    qqq = load_history("QQQ")
    d0, d1 = pd.Timestamp("2026-11-06"), dates[-1]
    spy_tot = float(spy.loc[d1, "Adj Close"] / spy.loc[d0, "Adj Close"] - 1)
    qqq_tot = float(qqq.loc[d1, "Adj Close"] / qqq.loc[d0, "Adj Close"] - 1)
    spy_rets = np.diff(spy.loc[d0:d1, "Adj Close"].values) / spy.loc[d0:d1, "Adj Close"].values[:-1]
    spy_sharpe = float(np.mean(spy_rets) / np.std(spy_rets) * np.sqrt(252)) if np.std(spy_rets) > 0 else float("nan")
    spy_dd = float((spy.loc[d0:d1, "Adj Close"] / spy.loc[d0:d1, "Adj Close"].cummax() - 1).min())
    beats = total > spy_tot and total > qqq_tot
    dd_ok = mdd >= spy_dd - 0.05
    sh_ok = sharpe >= spy_sharpe
    verdict = "PASS" if (beats and dd_ok and sh_ok) else "FAIL"
    return (f"H3 forward evaluation ({d0.date()} to {d1.date()}): {verdict}. "
            f"Portfolio {total * 100:+.1f}% vs SPY {spy_tot * 100:+.1f}% vs QQQ {qqq_tot * 100:+.1f}%. "
            f"Sharpe {sharpe:.2f} (SPY {spy_sharpe:.2f}). Max drawdown {mdd * 100:.1f}% (SPY {spy_dd * 100:.1f}%). "
            f"Gate legs: beats both={beats}, drawdown ok={dd_ok}, Sharpe ok={sh_ok}.")


def run_daily():
    latest, notes = fetch_new_bars()
    state = read_state()
    report_lines = []
    report_needed = False
    if latest is None:
        msg = "H3 paper update: no new data — " + "; ".join(notes)
        print(msg)
        log_line(f"\n## {pd.Timestamp.today().date()} — DATA FAILURE\n\n- {msg}\n- No ledger row written; will retry on the next run.")
        write_status({"last_processed_date": str(state["date"].date()), "total_value": None,
                      "report_needed": False, "report_text": "", "data_status": "failed",
                      "notes": notes})
        return 0
    cal = trading_calendar()
    new_days = [d for d in cal if state["date"] < d <= latest]
    if not new_days:
        print(f"H3 paper update: no new trading day (latest close {latest.date()}, ledger through {state['date'].date()}).")
        write_status({"last_processed_date": str(state["date"].date()),
                      "total_value": float(state["rows"][-1]["total_value"]),
                      "report_needed": False, "report_text": "", "data_status": "ok",
                      "notes": notes})
        return 0

    spy_shares = state["spy_shares"]
    park_shares = state["park_shares"]
    sleeve_ticker = state["sleeve_ticker"]
    sleeve_entry_date = state["sleeve_entry_date"]
    sleeve_entry_px = state["sleeve_entry_px"]
    sleeve_shares = state["sleeve_shares"]
    sleeve_cost = state["sleeve_cost_basis"]
    peak = state["peak"]
    last_month_noted = state["last_month_noted"]
    monthly_due = False
    judgement_text = None

    for d in new_days:
        sess = session_index(cal, d)
        anchor_sess = anchor_session_index(cal, d)
        is_reset = anchor_sess > 0 and anchor_sess % RESET_EVERY == 0
        spy_px = adj_close("SPY", d)
        sleeve_px = adj_close(sleeve_ticker, d) if sleeve_ticker else None
        total = (spy_shares + park_shares) * spy_px + (sleeve_shares * sleeve_px if sleeve_ticker else 0.0)
        action = "MARK"
        note = ""
        if is_reset:
            refreshed, failed, rnotes = refresh_edgar()
            note += f"EDGAR refresh: {refreshed} refreshed, {failed} failed. "
            if rnotes:
                note += " ".join(rnotes[:3]) + " "
            try:
                cal2, grades, conv, uix = build_panels(d)
                row = len(cal2) - 1
                assert cal2[row] == d, f"panel calendar mismatch: {cal2[row]} != {d}"
                a_names = [(float(conv[row, j]), t) for j, t in enumerate(UNIVERSE) if int(grades[row, j]) >= ORD["A"]]
                a_names.sort(reverse=True)
                if sleeve_ticker:
                    g = int(grades[row, uix[sleeve_ticker]])
                    letter = GRADES[3 - g]
                    if g < ORD["A"]:
                        proceeds = sleeve_shares * sleeve_px * (1 - COST)
                        total = (spy_shares + park_shares) * spy_px + proceeds
                        park_shares = park_shares + proceeds / spy_px
                        action = f"RESET SELL {sleeve_ticker} grade {letter} @ ${sleeve_px:.2f}"
                        report_lines.append(f"RESET {d.date()}: sold {sleeve_ticker} — grade fell to {letter} (below A) at ${sleeve_px:.2f}. "
                                            f"Position entered {sleeve_entry_date} @ ${sleeve_entry_px:.2f}.")
                        if sleeve_ticker == "MU":
                            report_lines[-1] += " This is the MU exit — the first real out-of-sample event for the system."
                        report_needed = True
                        sleeve_ticker = None
                        sleeve_entry_date = None
                        sleeve_entry_px = None
                        sleeve_shares = 0.0
                        sleeve_cost = 0.0
                        sleeve_px = None
                    else:
                        action = f"RESET HOLD {sleeve_ticker} grade {letter}"
                        note += f"Holding {sleeve_ticker} grades {letter} at reset; kept. "
                if sleeve_ticker is None:
                    if a_names:
                        cv, t = a_names[0]
                        j = uix[t]
                        px = adj_close(t, d)
                        park_value = park_shares * spy_px
                        invest = park_value * (1 - COST)
                        total = spy_shares * spy_px + invest
                        park_shares = 0.0
                        sleeve_ticker = t
                        sleeve_entry_date = str(d.date())
                        sleeve_entry_px = px
                        sleeve_shares = invest / px
                        sleeve_cost = invest
                        sleeve_px = px
                        action = f"RESET BUY {t} grade A @ ${px:.2f}"
                        report_lines.append(f"RESET {d.date()}: bought {t} — graded A (conviction {cv:.2f}) at ${px:.2f}, "
                                            f"sleeve ${invest:,.2f}.")
                        report_needed = True
                    else:
                        action = "RESET HOLD FLAT (no A names)"
                        note += "No name graded A at reset; sleeve stays parked in SPY. "
                        report_lines.append(f"RESET {d.date()}: no name graded A — sleeve stays parked in SPY.")
                        report_needed = True
            except Exception as e:
                note += f"GRADE FAILED ({e}); no reset trade made — position unchanged. "
                log_line(f"\n## {d.date()} — GRADE FAILURE\n\n- {e}\n- No reset trade was made; the position was left unchanged.")
        # daily rebalance to 80/20 (paper, no cost — the backtest blend convention)
        spy_shares = 0.80 * total / spy_px
        if sleeve_ticker:
            sleeve_shares = 0.20 * total / sleeve_px
            park_shares = 0.0
        else:
            park_shares = 0.20 * total / spy_px
            sleeve_shares = 0.0
        peak = max(peak, total)
        dd = total / peak - 1
        if d.strftime("%Y-%m") != last_month_noted and d > START:
            monthly_due = True
            last_month_noted = d.strftime("%Y-%m")
        with open(LEDGER, "a", newline="") as f:
            w = csv.writer(f)
            w.writerow([d.strftime("%Y-%m-%d"), f"{spy_px:.2f}", f"{spy_shares:.6f}",
                        f"{spy_shares * spy_px:.2f}", f"{park_shares:.6f}",
                        sleeve_ticker or "", sleeve_entry_date or "",
                        f"{sleeve_entry_px:.2f}" if sleeve_entry_px else "",
                        f"{sleeve_shares:.6f}",
                        f"{sleeve_px:.2f}" if sleeve_px else "",
                        f"{sleeve_shares * sleeve_px:.2f}" if sleeve_ticker else "0.00",
                        f"{sleeve_cost:.2f}" if sleeve_ticker else "0.00",
                        f"{total:.2f}", f"{peak:.2f}", f"{dd:.4f}", sess,
                        1 if is_reset else 0, action, note.strip()])
        print(f"{d.date()} session {sess} {'RESET' if is_reset else ''} {action} total ${total:,.2f} dd {dd * 100:.1f}%")

    if monthly_due:
        report_needed = True
        last_row = list(csv.DictReader(open(LEDGER)))[-1]
        report_lines.append(f"Monthly note ({new_days[-1].strftime('%Y-%m')}): portfolio "
                            f"${float(last_row['total_value']):,.2f}, drawdown "
                            f"{float(last_row['drawdown']) * 100:.1f}% from peak "
                            f"${float(last_row['peak_value']):,.2f}. Open sleeve position: "
                            f"{last_row['sleeve_ticker'] or 'none (parked in SPY)'}. "
                            f"Next reset anchor session "
                            f"{(anchor_sess // RESET_EVERY + 1) * RESET_EVERY} "
                            f"(backtest grid, anchored 2022-10-03).")
    if new_days[-1] >= JUDGE_DATE:
        judgement_text = evaluate_window()
        report_needed = True
        report_lines.append("FINAL EVALUATION — " + judgement_text)
        log_line(f"\n## {new_days[-1].date()} — FINAL EVALUATION\n\n- {judgement_text}\n- Paper trade ends. Disable cron `h3-paper-trading-update`.")
    else:
        log_line(f"\n## {new_days[-1].date()} — daily update\n\n- Processed {len(new_days)} trading day(s) through {new_days[-1].date()}."
                 + (f" Last action: {action}." if new_days else ""))

    next_reset_session = (anchor_sess // RESET_EVERY + 1) * RESET_EVERY
    status = {
        "last_processed_date": str(new_days[-1].date()),
        "total_value": float(list(csv.DictReader(open(LEDGER)))[-1]["total_value"]),
        "peak_value": peak,
        "drawdown": float(list(csv.DictReader(open(LEDGER)))[-1]["drawdown"]),
        "sessions_since_start": int(list(csv.DictReader(open(LEDGER)))[-1]["sessions_since_start"]),
        "reset_anchor": "2022-10-03",
        "next_reset_session": next_reset_session,
        "open_position": sleeve_ticker,
        "report_needed": report_needed,
        "report_text": "\n".join(report_lines),
        "monthly_due": monthly_due,
        "judgement_due": judgement_text is not None,
        "judgement_text": judgement_text,
        "last_month_noted": last_month_noted,
        "data_status": "ok",
        "notes": notes,
    }
    write_status(status)
    if report_needed:
        print("REPORT:\n" + "\n".join(report_lines))
    return 0


def grade_asof(date_str):
    """Self-test: build panels through the given date and print the current
    holding's grade and the top A names. Writes nothing."""
    d = pd.Timestamp(date_str)
    latest, notes = fetch_new_bars()
    print(f"latest close available: {latest.date() if latest else None}; notes: {notes}")
    cal, grades, conv, uix = build_panels(d)
    row = len(cal) - 1
    assert cal[row] == d, f"panel calendar mismatch: {cal[row]} != {d}"
    state = read_state()
    holding = state["sleeve_ticker"]
    if holding:
        g = int(grades[row, uix[holding]])
        print(f"{holding} grade at {d.date()}: {GRADES[3 - g]} (ordinal {g}), "
              f"conviction {float(conv[row, uix[holding]]):.3f}")
    a_names = sorted([(float(conv[row, j]), t) for j, t in enumerate(UNIVERSE)
                      if int(grades[row, j]) >= ORD["A"]], reverse=True)
    print(f"A names at {d.date()}: {len(a_names)}")
    for cv, t in a_names[:10]:
        print(f"  {t}: conviction {cv:.3f}, grade {GRADES[3 - int(grades[row, uix[t]])]}")
    counts = {g: int((grades[row] == ORD[g]).sum()) for g in ("A+", "A", "B", "C")}
    print("grade counts:", counts)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--grade-asof":
        grade_asof(sys.argv[2])
    else:
        sys.exit(run_daily())
