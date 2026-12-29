#!/usr/bin/env python3
"""Plain-language analyst reasons for the dashboard strip.

Audit finding B1 (2026-12-09): the analyst strip showed vote codes
("Fund +1, Tech -1, Val 0x3") with no reasoning, and Ani called it
"extremely bad... just some score that is jargon to me". The fix is one
plain-language reason sentence per analyst, composed here from the same
workspace data the grades are computed from — never vote codes, never
a conviction number as the headline:

  fund  Last reported quarter's figures, from the DeepSeek-scored tone
        layer's latest release record (revenue / net income as filed);
        falls back to the EDGAR fundamentals file's latest quarter for
        names whose latest release carries no figures; index funds get
        an honest no-data sentence (they have no company financials).
  value EV / Forward Sales vs the peer-group mean, from the rich-flag
        log's latest date (the same values the dashboard serves, written
        nightly from the dashboard payload — test #76). The peer average
        is the SIMPLE MEAN of the group's members, matching the board's
        "Avg = simple mean" label. Index funds get an honest no-data
        sentence (no EV applies); a company with no log row falls back
        to its rank among peers.
  rot   1-month return (close vs the last close on or before 30 calendar
        days ago) vs the peer-group median 1-month return — the basket
        is the name's rich-flag peer group (neoclouds, memory, semis,
        ...). Index funds read vs SPY instead.
  sent  The DeepSeek tone reader's own summary of the latest earnings
        release, dated by reaction date; no release on file gets an
        honest no-data sentence.

Coherence (S5): a grade/conviction divergence — A/A+ with negative
conviction, or B/C/D with conviction >= 1.5 — gets an explicit
explanation sentence appended to the value reason, naming both the
vote basis of the letter and the rank basis of the conviction, so a
trader never reads the pairing as broken. The pre-delivery check
recognises that explanation (it looks for both "vote" and "rank" in
the ticker's reasons) and only flags unexplained divergences.

Emission only: this module computes reason text; it never changes a
grade, a stance, a zone, or any rule. It is called by
h3-paper-trading/build_grades_snapshot.py so the reasons survive every
snapshot rebuild (hand-editing grades.json would be overwritten by the
next 07:39/16:10 run).
"""
import csv
import json
import os
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pandas as pd

FILES = os.path.dirname(os.path.abspath(__file__))
RICH_FLAG_LOG = os.path.join(FILES, "valuation-forward", "rich-flag-log.csv")
FUNDAMENTALS_DIR = os.path.join(FILES, "data", "fundamentals")

# Index funds in the grading universe: no company financials, no EV,
# no tone file. They get honest no-data sentences, never invented figures.
ETF_NO_DATA = {"QQQ", "SCHD", "XLE", "DRAM"}


def _x1(v):
    """One decimal, round-half-up (so 3.25x reads 3.3x, as served)."""
    return str(Decimal(str(float(v))).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP))


def _pct0(v):
    """Whole percent, round-half-up, from a fraction (0.128 -> 13)."""
    return int(Decimal(str(float(v) * 100)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP))


def _money(v_m):
    """A $ value given in millions, whole: 228.0 -> '228M',
    11031.0 -> '11.0B'."""
    v = Decimal(str(abs(float(v_m))))
    if v >= 1000:
        return str((v / 1000).quantize(Decimal("0.1"),
                                       rounding=ROUND_HALF_UP)) + "B"
    return str(int(v.quantize(Decimal("1"),
                              rounding=ROUND_HALF_UP))) + "M"


def _fund_reason(ticker, recs, fundamentals):
    rev_m = ni_m = None
    latest = recs[-1] if recs else None
    if latest is not None:
        # Tone records carry revenue / net income in $M.
        rev_m = latest.revenue_usd_m
        ni_m = latest.net_income_usd_m
    if rev_m is None and ni_m is None and ticker in fundamentals:
        # Latest quarter with figures, from the EDGAR fundamentals file
        # (values in $, convert to $M).
        q = fundamentals[ticker].get("quarterly") or {}
        tr = q.get("Total Revenue", {}) or {}
        ni_d = q.get("Net Income", {}) or {}
        for d in sorted(set(tr) | set(ni_d), reverse=True):
            if tr.get(d) is not None or ni_d.get(d) is not None:
                if tr.get(d) is not None:
                    rev_m = float(tr[d]) / 1e6
                if ni_d.get(d) is not None:
                    ni_m = float(ni_d[d]) / 1e6
                break
    if rev_m is None and ni_m is None:
        if ticker in ETF_NO_DATA:
            return ("A fund, not a single company — there are no "
                    "earnings or financials behind it.")
        return ("No reported revenue or profit figures on file — the "
                "fundamental read comes from its rank among peers.")
    bits = []
    if rev_m is not None:
        bits.append(f"${_money(rev_m)} revenue")
    if ni_m is not None:
        if ni_m == 0:
            bits.append("break-even net income")
        else:
            bits.append(f"a ${_money(ni_m)} net "
                        f"{'loss' if ni_m < 0 else 'profit'}")
    return "Last reported quarter: " + ", ".join(bits) + "."


METRIC_LABEL = {"ev_sales": "EV/TTM sales", "ev_ebitda": "EV/TTM EBITDA", "pe": "trailing P/E"}


def _value_multiples(universe, latest, load_history, window_start=None):
    """Current per-ticker multiple + peer median, same basis as grade
    value analyst (Ani adopted 2026-12-15). Missing -> (None, None).

    Cap is split-adjusted shares x the close from the same Yahoo
    response as the splits (share_basis, spec 2.1) -- never raw
    as-filed shares x the spliced price cache. A name the stop rule
    marks no-data gets no multiple here either, so the reason text
    cannot contradict the grade's value stance."""
    import sys
    sys.path.insert(0, os.path.join(FILES, "h3-paper-trading"))
    import h3_paper_update as h
    mult = {}
    for t in universe:
        metric = h.VALUE_METRIC.get(t)
        if not metric:
            continue
        info = h.build_share_info(t, upto=latest,
                                  window_start=window_start)
        sh = info["points"]
        if not sh:
            continue
        close = info["closes"].get(pd.Timestamp(latest).date())
        if close is None:
            continue
        shares = [v for d, v in sh if d <= latest]
        if not shares:
            continue
        cap = shares[-1] * close
        qs, _ = h.build_quarters(t)
        ttm_rev = ttm_ni = None
        if len(qs) >= 4:
            filed = [q["filed"] for q in qs]
            k = max([i for i, d in enumerate(filed) if d <= latest], default=-1)
            if k >= 3:
                ttm_rev = sum(q["rev"] for q in qs[k-3:k+1])
                nis = [q["ni"] for q in qs[k-3:k+1]]
                ttm_ni = sum(nis) if all(v is not None for v in nis) else None
        nd_series = h.build_net_debt(t)
        nd = [v for d, v in nd_series if d <= latest]
        ev = cap + nd[-1] if nd else None
        val = None
        if metric == "ev_sales" and ev and ttm_rev and ttm_rev > 0 and ev > 0:
            val = ev / ttm_rev
        elif metric == "ev_ebitda" and ev and ev > 0:
            eb = [v for d, v in h.build_ttm_ebitda(t) if d <= latest]
            if eb and eb[-1] > 0:
                val = ev / eb[-1]
        elif metric == "pe" and ttm_ni and ttm_ni > 0:
            val = cap / ttm_ni
        if val and val > 0:
            mult[t] = val
    out = {}
    for t in universe:
        g = h.VALUE_GROUP_OF.get(t)
        if t not in mult or not g:
            out[t] = (mult.get(t), None)
            continue
        anchor = h.VALUE_ANCHOR.get(g, h.VALUE_GROUPS[g])
        peers = [mult[m] for m in anchor if m != t and m in mult]
        out[t] = (mult[t], float(np.median(peers)) if peers else None)
    return out


def _value_reason(ticker, multiple, peer_median):
    if ticker in ETF_NO_DATA:
        return "A fund, not a company — no valuation multiple applies."
    if ticker in ("JPM", "NEE"):
        return ("No in-universe peers for its sector — value analyst "
                "stays neutral rather than inventing a comparison.")
    import sys
    sys.path.insert(0, os.path.join(FILES, "h3-paper-trading"))
    import h3_paper_update as h
    label = METRIC_LABEL.get(h.VALUE_METRIC.get(ticker, ""), "valuation multiple")
    if multiple is None or peer_median is None:
        return (f"No honest {label} on file (missing or non-USD "
                f"fundamentals) — value analyst stays neutral.")
    ratio = multiple / peer_median
    if ratio < 0.7:
        word = "far cheaper than its peers"
    elif ratio < 0.9:
        word = "cheaper than its peers"
    elif ratio <= 1.1:
        word = "about in line with its peers"
    elif ratio <= 1.5:
        word = "pricier than its peers"
    else:
        word = "far pricier than its peers"
    return (f"{_x1(multiple)}× {label} vs a {_x1(peer_median)}× peer "
            f"median — {word}.")


def _ret_30d(series):
    """Close vs the last close on or before 30 calendar days ago."""
    if series is None or len(series) == 0:
        return None
    target = series.index[-1] - pd.Timedelta(days=30)
    past = series[series.index <= target]
    if len(past) == 0:
        return None
    return float(series.iloc[-1] / past.iloc[-1] - 1)


def _rot_reason(ticker, adj, group_label, group_adj, spy_adj):
    r = _ret_30d(adj)
    if r is None:
        return "No price history on file — no rotation read."
    direction = "Down" if r < 0 else "Up"
    own = f"{direction} {_pct0(abs(r))}% over the past month"
    rets = []
    if group_adj:
        for s in group_adj:
            v = _ret_30d(s)
            if v is not None:
                rets.append(v)
    if rets:
        med = float(np.median(rets))
        if abs(r - med) < 0.005:
            return (f"{own} vs {med * 100:+.0f}% for the {group_label} "
                    f"— about in line with its basket.")
        lead = "leading" if r > med else "lagging"
        return (f"{own} vs {med * 100:+.0f}% for the {group_label} "
                f"— {lead} its basket.")
    sp = _ret_30d(spy_adj)
    if sp is None:
        return f"{own} — no basket comparison on file."
    if abs(r - sp) < 0.005:
        return (f"{own} vs {sp * 100:+.0f}% for SPY — about in line "
                f"with the market.")
    lead = "leading" if r > sp else "lagging"
    return (f"{own} vs {sp * 100:+.0f}% for SPY — {lead} the market.")


def _sent_reason(ticker, recs):
    if not recs:
        return ("No earnings release on file — the sentiment analyst "
                "has no read.")
    r = recs[-1]
    d = r.reaction_date.strftime("%b %-d")
    s = (r.summary or "").strip()
    if not s:
        return f"{d} release: no summary recorded."
    return f"{d} release: {s}"


def build_reasons(cal, universe, records, load_history, grade_conv=None):
    """One plain-language reason per analyst for every ticker.

    cal: trading calendar (DatelikeIndex) through the latest close.
    universe: ticker list. records: {ticker: tuple(ToneRecord)} from
    completed_grades.load_tone_records. load_history: h.load_history.
    grade_conv: {ticker: (grade_letter, conviction)} for the coherence
    explanation on divergent names. Returns {ticker: {fund, value,
    rot, sent}} — four analysts; the technical analyst was removed
    Dec 10, 2026 by Ani's adoption of test #101 and gets no reason
    row, not a faked one.
    """
    latest = pd.Timestamp(cal[-1])
    grade_conv = grade_conv or {}

    # --- value data: rich-flag log, latest date only -------------------
    log_rows = {}   # ticker -> row dict
    group_members = {}  # peer_group -> {ticker: ev_fwd_sales}
    log_date = None
    if os.path.exists(RICH_FLAG_LOG):
        with open(RICH_FLAG_LOG, newline="") as f:
            rows = list(csv.DictReader(f))
        if rows:
            log_date = max(r["date"] for r in rows)
            for r in rows:
                if r["date"] != log_date:
                    continue
                log_rows[r["ticker"]] = r
                group_members.setdefault(r["peer_group"], {})[r["ticker"]] = \
                    float(r["ev_fwd_sales"])
    group_mean = {g: sum(v.values()) / len(v)
                  for g, v in group_members.items() if v}
    ticker_group = {t: g for g, ms in group_members.items() for t in ms}

    # --- fundamentals files --------------------------------------------
    fundamentals = {}
    for t in universe:
        p = os.path.join(FUNDAMENTALS_DIR, f"{t}.json")
        if os.path.exists(p):
            try:
                fundamentals[t] = json.load(open(p))
            except Exception:
                pass

    # --- price histories (cached per ticker) ---------------------------
    histories = {}

    def _adj(t):
        if t not in histories:
            df = load_history(t)
            if df is None:
                histories[t] = None
            else:
                df = df[df.index <= latest]
                s = (df["Adj Close"] if "Adj Close" in df
                     else df["Close"])
                histories[t] = s.ffill().dropna()
        return histories[t]

    spy_adj = _adj("SPY")
    value_mult = _value_multiples(universe, latest, load_history,
                                  window_start=pd.Timestamp(cal[0]))
    out = {}
    for t in universe:
        recs = records.get(t) or ()
        adj = _adj(t)
        grp = ticker_group.get(t)
        log_row = log_rows.get(t)
        gm = group_mean.get(grp) if grp else None
        if grp:
            g_adj = [_adj(m) for m in group_members[grp]]
            g_adj = [s for s in g_adj if s is not None]
        else:
            g_adj = []
        label = f"{grp.title()} basket" if grp else None
        reasons = {
            "fund": _fund_reason(t, recs, fundamentals),
            "value": _value_reason(t, *value_mult.get(t, (None, None))),
            "rot": _rot_reason(t, adj, label, g_adj, spy_adj),
            "sent": _sent_reason(t, recs),
        }
        # Coherence (S5): explain a grade/conviction divergence in the
        # reasons, naming both bases, so the pairing never reads broken.
        gc = grade_conv.get(t)
        if gc is not None:
            grade, conv = gc
            divergent = ((grade in ("A", "A+") and conv < 0)
                         or (grade in ("B", "C", "D") and conv >= 1.5))
            if divergent:
                kind = "negative" if conv < 0 else "high"
                article = "an" if grade.startswith("A") else "a"
                reasons["value"] += (
                    f" Note: the {grade} grade comes from the analysts' "
                    f"votes, while the {conv:+.2f} conviction is a separate "
                    f"rank-based score — the two measure different things, "
                    f"so {article} {grade} grade with a {kind} conviction "
                    f"is not a contradiction.")
        out[t] = reasons
    return out, log_date
