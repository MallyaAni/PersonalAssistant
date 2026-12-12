#!/usr/bin/env python3
"""FINAL ENGINE backtest — implementation of the pre-registration in
experiment-register.md, section "FINAL ENGINE — PRE-REGISTRATION
(FINAL, 2026-11-12)". Variants E1 (#33 regime rules) vs E2 (#62 GB
regime model @ 0.5), every other rule shared byte-for-byte.

*** PHASE 1 (AUDIT) MODE — DEFAULT ***
Running this file with no arguments executes the MANDATORY CONTROLS
ONLY (C1, C2, C3 + benchmark sanity) and writes
final-engine-controls-2026-11-12.json. The E1/E2 engine simulation is
implemented below but is NOT executed: it requires BOTH the
--run-engine flag AND the FINAL_ENGINE_GO=1 environment variable,
which are only to be set on the parent agent's explicit go after the
Phase-1 audit (files/final-engine-audit-2026-11-12.md) is accepted.
No E1/E2 figure produced before that go counts for anything.

RULE -> CODE MAP (registration rules 1-10 + controls + bars):
  Rule 1 (regime at the open; master switch; risk-off = 100% QQQ,
    sleeve closed at that open): regime_e1() [verbatim #33 rule via
    build_signal], regime_e2() [#62 probs via kronos/stack69.py
    reconstruct_regime_probs, >= 0.5, pre-2023-01-01 fallback to E1];
    the open-step of simulate().
  Rule 2 (gate + 20-session window from each A/A+ streak start;
    downgrade does not close it; one open window per name; lapse at
    session 20): gate_streaks() [verbatim #61/#57] + build_windows().
  Rule 3 (price entry at the close; ALL standing conditions):
    entry_conditions() — trendline leg + volume leg from TL_SIG
    [verbatim #61], confluence >= 2 and weekly-not-downtrend and the
    QQQ gate per decisive-rotation-test-2026-11-07.py (the standing
    Buy definition), guard via rule 8.
  Rule 4 (max 5 x 20%; #59 OOF score ranks, unblended, NO threshold;
    one position per name; no re-entry within the same streak):
    the close-step of simulate(); scores joined exactly as #61.
  Rule 5 (uncommitted capital in QQQ): target-weight construction in
    simulate() (residual weight is always QQQ).
  Rule 6 (standing price exits only; grade drops never exit; no 15%
    trim): price_exit_hit() [pivot_exit verbatim #61 + entry-line
    failure, as #57/#61]; NO grade-based exit exists in this file.
  Rule 7 (#63 reporting overlay + trailing-vol earnings flag):
    overlay63() reads files/ml-programme/daily-risk-series.csv;
    earnings_flag() uses data/earnings_dates.json + trailing
    20-session realised vol. Logging only — no veto, no sizing.
  Rule 8 (catalyst guard, amended scope): guard_blocked() over
    h3-paper-trading/catalyst_calendar.json FOMC + elections ONLY
    (earnings/CPI/jobs/PPI never block), window [5 trading days
    before, day of, 1 after] on the panel session grid.
  Rule 9 (#66 exit-score overlay, information only): score66()
    replicates test-66's walk-forward logistic (selected model class,
    FEATURES14, per-fold correlation pruning at |rho| > 0.9, folds
    F2023/F2024/F2025) trained on ml-programme/test-66-dataset.csv;
    sessions with score < 0.40 counted as shadow exits. Never a
    trigger.
  Rule 10 (costs 7.5 bps x sum|delta weights|): COST_BPS applied in
    simulate() at every session whose applied weights change
    (#58 segment-accounting placement: between the overnight and
    intraday segments of the session where new weights first apply).
  Controls: run_controls() — C1 run_plain [verbatim #58] on both
    windows; C2 run_weights costed [verbatim #58]; C3 #59 fold AUCs
    recomputed from ml-likelihood-desk/ml_likelihood_dataset.csv.
  Verdict bars + variant selection: evaluate() (run mode only).

INTERPRETATION FLAGS (surfaced by the Phase-1 audit; defaults below
are the audit's recommended readings — the go-decision may flip them,
each is a single named switch):
  F1 QQQ_GATE_MODE = "standing": rule 3's "QQQ above pivot/200-day".
     The standing Buy definition (decisive-rotation) gates QQQ on the
     prior-day floor pivot only; the 200-day leg appears only in that
     file's STRICT variant (for name and QQQ alike). "literal" mode
     adds QQQ close > QQQ SMA200.
  F2 EXIT_VOLUME: rule 6's phrase "with volume confirmation" has NO
     counterpart in the standing exit machinery (#57/#61 pivot_exit
     carries no volume leg, and #60's comparisons used it as-is).
     Implemented as the machinery stands (no volume leg); adding one
     would be an untested rule change, not an implementation.
  F3 REENTRY: "no re-entry in the same name within the same grade
     streak" implemented as ONE ENTRY PER WINDOW (the #61 coupling
     unit); a later streak's fresh window may re-enter.
  F4 VOL_AVG: "volume > 20-day average" uses the prior 20 sessions
     EXCLUDING the current bar (the #57/#61 TL_SIG convention), in
     both the standalone leg and the confluence leg. (Decisive-
     rotation's rolling mean includes the current bar; second-order.)
  F5 E2 SERIES ALIGNMENT: #62 probabilities are applied per session
     date exactly as in #62's own wf_signal (features are prior-close
     only, so the date-d probability is the open-of-d regime call).

DATA: Desk panel repo-grade-ingestion/incoming/repo_panel_panel.json
(recalculated replay, NOT as-published — carried caveat); prices
data/prices (raw bars: trendlines/confluence/weekly) and close_adj
from h3-paper-trading/grade_actions_daily.json (episode prices);
segment returns from data/hybrid_ohlc (QQQ/SPY/basket, #58 cache
convention AdjOpen = Open * Adj Close / Close) and
final-engine-audit/engine_ohlc (the other 24 registered names,
fetched in Phase 1 with parity checks — see ohlc_fetch_log.json).
Universe: the 32-name overlap of #55/#57-#61, exactly as registered.
"""
import bisect
import csv
import json
import os
import sys
from datetime import date as _date

import numpy as np
import pandas as pd

FILES = os.path.dirname(os.path.abspath(__file__))
AUDIT_DIR = os.path.join(FILES, "final-engine-audit")
WIN_START, WIN_END = "2022-10-03", "2026-11-04"     # engine window
FULL_END = "2026-11-06"                            # #33 published window
BASKET = ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "COHR"]
COST_BPS = 0.00075
MAX_POS = 5
SLOT_W = 0.20
WINDOW_LEN = 20
QQQ_GATE_MODE = "standing"          # flag F1
GATE_PERIODS = {
    "G1": ("2022-10-03", "2023-12-29"),
    "G2": ("2024-01-02", "2025-10-24"),
    "G3": ("2025-10-27", "2026-11-04"),
}
PUBLISHED33 = {"total": 10.178, "sharpe": 1.43, "maxDD": -0.362}
PUBLISHED33_WIN = {"total": 10.789, "sharpe": 1.46, "maxDD": -0.362}  # #58 in-run

# ================= #33 chassis (VERBATIM from #58) ======================
CACHE33 = os.path.join(FILES, "data", "hybrid_ohlc")

def _fetch33(sym):
    df = pd.read_csv(os.path.join(CACHE33, f"{sym}.csv"),
                     index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    df["AdjOpen"] = df["Open"] * df["Adj Close"] / df["Close"]
    return df

def stats_from_returns(dates, rets):
    rets = np.asarray(rets, dtype=float)
    eq = np.cumprod(1.0 + rets)
    total = float(eq[-1] - 1.0) if len(eq) else 0.0
    sharpe = float(np.mean(rets) / np.std(rets, ddof=1) * np.sqrt(252)) \
        if len(rets) > 2 and np.std(rets, ddof=1) > 0 else 0.0
    curve = np.concatenate([[1.0], eq])
    dd = curve / np.maximum.accumulate(curve) - 1.0
    return {"total": total, "sharpe": sharpe, "maxDD": float(dd.min()),
            "n": int(len(rets))}

def period_stats(ret_series):
    out = {"overall": stats_from_returns(ret_series.index, ret_series.values)}
    for g, (a, b) in GATE_PERIODS.items():
        rr = ret_series.loc[a:b]
        out[g] = stats_from_returns(rr.index, rr.values)
    return out

class Chassis33:
    """#58's data + signal + runners, code verbatim, state in an object."""
    def __init__(self):
        self.qqq = _fetch33("QQQ")
        self.spy = _fetch33("SPY")
        self.basket = {s: _fetch33(s) for s in BASKET}
        vix_raw = pd.read_csv(os.path.join(FILES, "data", "vix_close.csv"),
                              index_col=0, parse_dates=True)
        vix_raw.index = pd.to_datetime(vix_raw.index).tz_localize(None)
        self.vix_full = vix_raw["VIX_close"]
        self.q_adj = self.qqq["Adj Close"]
        self.q_ema21 = self.q_adj.ewm(span=21, adjust=False,
                                      min_periods=21).mean()

        def leg_day_returns(df):
            ao, ac = df["AdjOpen"], df["Adj Close"]
            return ao / ac.shift(1) - 1.0, ac / ao - 1.0

        q_over, q_intra = leg_day_returns(self.qqq)
        b_over_parts, b_intra_parts = [], []
        for s, df in self.basket.items():
            o, i = leg_day_returns(df)
            b_over_parts.append(o.rename(s)); b_intra_parts.append(i.rename(s))
        B_OVER = pd.concat(b_over_parts, axis=1)
        B_INTRA = pd.concat(b_intra_parts, axis=1)
        n_over = B_OVER.notna().sum(axis=1); n_intra = B_INTRA.notna().sum(axis=1)
        self.b_over = B_OVER.mean(axis=1).where(n_over >= 3, q_over)
        self.b_intra = B_INTRA.mean(axis=1).where(n_intra >= 3, q_intra)
        self.OVER = {"QQQ": q_over}; self.INTRA = {"QQQ": q_intra}
        for s in BASKET:
            self.OVER[s] = B_OVER[s]; self.INTRA[s] = B_INTRA[s]
        self.ASSETS58 = ["QQQ"] + BASKET

    def make_cal(self, end):
        return self.qqq.loc[WIN_START:end].index

    def build_signal(self, cal):
        qqq, q_adj, q_ema21, vix_full = self.qqq, self.q_adj, self.q_ema21, self.vix_full
        sig = {}
        qdates = qqq.index
        pos = {d: i for i, d in enumerate(qdates)}
        for d in cal:
            i = pos[d]
            if i < 2:
                sig[d] = False; continue
            d1, d2 = qdates[i - 1], qdates[i - 2]
            gap = qqq["AdjOpen"].loc[d] / q_adj.loc[d1] - 1.0
            v1 = vix_full.loc[:d1].iloc[-1]
            v2 = vix_full.loc[:d2].iloc[-1]
            dvix = v1 / v2 - 1.0
            sig[d] = bool(gap >= 0.0 and v1 < 25.0 and dvix <= 0.10
                          and q_adj.loc[d1] > q_ema21.loc[d1])
        return pd.Series(sig).reindex(cal)

    def run_plain(self, signal, cal):
        rows = []
        prev_leg, equity = "INDEX", 1.0
        for d in cal[1:]:
            leg = "VOL" if signal.loc[d] else "INDEX"
            over = self.b_over.loc[d] if prev_leg == "VOL" else self.OVER["QQQ"].loc[d]
            intra = self.b_intra.loc[d] if leg == "VOL" else self.INTRA["QQQ"].loc[d]
            r = (1.0 + over) * (1.0 + intra) - 1.0
            equity *= (1.0 + r)
            rows.append({"date": d, "leg": leg, "ret": r, "equity": equity})
            prev_leg = leg
        return pd.DataFrame(rows).set_index("date")

    # weights engine (verbatim #58; ASSETS = QQQ + basket)
    def _target_weights(self, riskon, qualifiers):
        w = {a: 0.0 for a in self.ASSETS58}
        if riskon and qualifiers:
            for s in qualifiers:
                w[s] = 1.0 / len(qualifiers)
        else:
            w["QQQ"] = 1.0
        return w

    def _applied_weights(self, target, d):
        valid = {a: target[a] for a in self.ASSETS58
                 if target[a] > 0 and pd.notna(self.INTRA[a].loc[d])}
        tot = sum(valid.values())
        if tot <= 0:
            return {a: (1.0 if a == "QQQ" else 0.0) for a in self.ASSETS58}
        return {a: valid.get(a, 0.0) / tot for a in self.ASSETS58}

    def _segment_return(self, weights, seg, d):
        num, den = 0.0, 0.0
        for a in self.ASSETS58:
            if weights[a] > 0 and pd.notna(seg[a].loc[d]):
                num += weights[a] * seg[a].loc[d]; den += weights[a]
        if den <= 0:
            return float(self.OVER["QQQ"].loc[d] if seg is self.OVER
                         else self.INTRA["QQQ"].loc[d])
        return num / den

    def run_weights(self, signal, cal, qual_by_day, costed):
        rows = []
        eq = 1.0
        prev_applied = {a: (1.0 if a == "QQQ" else 0.0) for a in self.ASSETS58}
        for d in cal[1:]:
            riskon = bool(signal.loc[d])
            qual = qual_by_day[d]
            tgt = self._target_weights(riskon, BASKET if qual is None else qual)
            app = self._applied_weights(tgt, d)
            over = self._segment_return(prev_applied, self.OVER, d)
            intra = self._segment_return(app, self.INTRA, d)
            delta = sum(abs(app[a] - prev_applied[a]) for a in self.ASSETS58)
            cost = COST_BPS * delta if costed else 0.0
            r = (1.0 + over) * (1.0 - cost) * (1.0 + intra) - 1.0
            eq *= (1.0 + r)
            rows.append({"date": d, "riskon": riskon, "sum_abs_delta": delta,
                         "cost": cost, "ret": r, "equity": eq})
            prev_applied = app
        return pd.DataFrame(rows).set_index("date")

    def bench_on(self, cal):
        out = {}
        for name, df in [("SPY", self.spy), ("QQQ", self.qqq)]:
            r = df["Adj Close"].loc[cal].pct_change().iloc[1:]
            out[name] = period_stats(r)
        return out

# ================= panel / gate / scores (VERBATIM from #61/#57) ========
import importlib.util

def _load_mod(name, fname):
    spec = importlib.util.spec_from_file_location(name, os.path.join(FILES, fname))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

bz2 = _load_mod("bz2", "build_zones_v2.py")
PANEL_SRC = os.path.join(FILES, "repo-grade-ingestion", "incoming",
                         "repo_panel_panel.json")
ACTIONS_SRC = os.path.join(FILES, "h3-paper-trading", "grade_actions_daily.json")
SCORES_SRC = os.path.join(FILES, "ml-likelihood-desk", "ml_likelihood_dataset.csv")

_d = json.load(open(ACTIONS_SRC))
SESSIONS = _d["sessions"]
SIDX = {s: i for i, s in enumerate(SESSIONS)}
ACTIONS = _d["actions"]
PXADJ = {(t, r["date"]): r.get("close_adj") for t, rows in ACTIONS.items()
         for r in rows}
LOCAL_NAMES = sorted(ACTIONS)

_panel = json.load(open(PANEL_SRC))
PANEL_SESSIONS = _panel["sessions"]
PANEL_GRADES = _panel["grades"]
DESK, VOTES = {}, {}
for t, bydate in PANEL_GRADES.items():
    for dt, cell in bydate.items():
        DESK[(t, dt)] = cell["grade"]
        VOTES[(t, dt)] = cell.get("votes")
assert len(_panel["names"]) == 94
assert PANEL_SESSIONS[0] == "2015-01-02" and PANEL_SESSIONS[-1] == "2026-11-04"

PRICE_FILES = {f[:-4] for f in os.listdir(os.path.join(FILES, "data", "prices"))
               if f.endswith(".csv")}
UNIVERSE = sorted(set(LOCAL_NAMES) & set(PANEL_GRADES) & PRICE_FILES)
assert len(UNIVERSE) == 32, UNIVERSE
WIN_SESSIONS = [s for s in PANEL_SESSIONS if WIN_START <= s <= WIN_END]
WIDX = {s: i for i, s in enumerate(WIN_SESSIONS)}

def gate_streaks(t):
    sess = [s for s in PANEL_SESSIONS if WIN_START <= s <= WIN_END]
    out, cur = [], None
    for s in sess:
        g = DESK.get((t, s))
        open_now = g in ("A+", "A")
        if open_now and cur is None:
            cur = {"ticker": t, "start": s, "end": s, "sessions": 1}
        elif open_now:
            cur["end"] = s; cur["sessions"] += 1
        elif cur is not None:
            out.append(cur); cur = None
    if cur is not None:
        out.append(cur)
    return out

STREAKS = []
for t in UNIVERSE:
    STREAKS.extend(gate_streaks(t))
assert len(STREAKS) == 172, f"streak count {len(STREAKS)} != 172"

SCORES = {}
with open(SCORES_SRC) as f:
    for r in csv.DictReader(f):
        prob = r["rf_prob"]
        SCORES[(r["ticker"], r["setup_date"])] = {
            "rf_prob": float(prob) if prob not in ("", "nan", "NaN") else None,
            "fold": r["fold"], "streak_end": r["streak_end"],
            "streak_sessions": int(r["streak_sessions"]),
            "exclusion": r["exclusion"]}
for st in STREAKS:
    sc = SCORES.get((st["ticker"], st["start"]))
    assert sc is not None and sc["streak_end"] == st["end"] \
        and sc["streak_sessions"] == st["sessions"], "score join FAILED"
    st["rankable"] = sc["rf_prob"] is not None
    st["score"] = sc["rf_prob"]
    st["fold"] = sc["fold"]

# ================= trendlines (VERBATIM from #61/#57/#54) ===============
PIVOT_WINDOW = 5; MAJOR_GAP = 20; TRAIL_BARS = 252

def _atr14(highs, lows, closes):
    if len(closes) < 15:
        return None
    trs = []
    for i in range(1, len(closes)):
        h, l, pc = highs[i], lows[i], closes[i - 1]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs[-14:]) / 14.0

def _swing_points(highs, lows):
    hp, lp = [], []
    n = len(highs)
    for i in range(PIVOT_WINDOW, n - PIVOT_WINDOW):
        h, l = highs[i], lows[i]
        if all(h >= highs[j] for j in range(i - PIVOT_WINDOW, i + PIVOT_WINDOW + 1)):
            hp.append((i, h))
        if all(l <= lows[j] for j in range(i - PIVOT_WINDOW, i + PIVOT_WINDOW + 1)):
            lp.append((i, l))
    return hp, lp

def _major(points):
    kept = []
    for idx, price in reversed(points):
        if not kept or kept[-1][0] - idx >= MAJOR_GAP:
            kept.append((idx, price))
    return list(reversed(kept))

def load_bars(t, cap=None):
    df = pd.read_csv(os.path.join(FILES, "data", "prices", f"{t}.csv"))
    dates = [_date.fromisoformat(x) for x in df["Date"]]
    keep = [i for i, d in enumerate(dates) if cap is None or d.isoformat() <= cap]
    return {"dates": [dates[i] for i in keep],
            "H": df["High"].to_numpy(float)[keep], "L": df["Low"].to_numpy(float)[keep],
            "C": df["Close"].to_numpy(float)[keep], "V": df["Volume"].to_numpy(float)[keep]}

def trendline_state(bars, t_idx):
    w1 = t_idx - 1
    if w1 + 1 < 35:
        return {"state": "insufficient_bars"}
    w0 = max(0, w1 - TRAIL_BARS + 1)
    Hh = bars["H"][w0:w1 + 1]; Ll = bars["L"][w0:w1 + 1]; Cc = bars["C"][w0:w1 + 1]
    dts = bars["dates"][w0:w1 + 1]
    atr = _atr14(Hh, Ll, Cc)
    if atr is None:
        return {"state": "no_atr"}
    highs, _ = _swing_points(Hh, Ll)
    mh = _major(highs)
    if len(mh) < 2 or not mh[-1][1] < mh[-2][1]:
        return {"state": "no_desc_tl"}
    (i1, p1), (i2, p2) = mh[-2], mh[-1]
    days = (dts[i2] - dts[i1]).days or 1
    slope = (p2 - p1) / days
    anchors = {"a1_date": dts[i1].isoformat(), "a1_price": float(p1),
               "a2_date": dts[i2].isoformat(), "a2_price": float(p2),
               "slope": float(slope)}
    for k in range(i2 + 1, len(Cc)):
        if Cc[k] > p2 + slope * (dts[k] - dts[i2]).days:
            return {"state": "tl_broken", **anchors}
    return {"state": "active", **anchors}

def line_value(st, d):
    return st["a2_price"] + st["slope"] * (d - _date.fromisoformat(st["a2_date"])).days

def pivot_exit(prevH, prevL, prevC, close):
    P = (prevH + prevL + prevC) / 3.0
    S1 = 2 * P - prevH; S2 = P - (prevH - prevL)
    sups = [s for s in (S1, S2) if s < prevC]
    return bool(sups) and close < max(sups)

BARS = {t: load_bars(t, cap=WIN_END) for t in UNIVERSE}
BAR_IDX = {t: {d.isoformat(): i for i, d in enumerate(BARS[t]["dates"])}
           for t in UNIVERSE}
TL_STATE, TL_SIG = {}, {}
for t in UNIVERSE:
    bars = BARS[t]
    C, V = bars["C"], bars["V"]
    for idx in range(len(bars["dates"])):
        st = trendline_state(bars, idx)
        TL_STATE[(t, idx)] = st
        sig = False
        if st["state"] == "active" and C[idx] > line_value(st, bars["dates"][idx]):
            if idx >= 20 and V[idx] > float(np.mean(V[idx - 20:idx])):
                sig = True
        TL_SIG[(t, idx)] = sig

# ============ rule 3 condition layer (standing Buy definition) ==========
# Confluence + weekly + QQQ gate semantics: decisive-rotation-test-
# 2026-11-07.py (balanced_buy). Volume leg per flag F4.
def _ema(vals, span):
    return pd.Series(vals).ewm(span=span, adjust=False).mean().to_numpy()

COND = {}   # t -> dict of per-bar arrays aligned to BARS[t]
for t in UNIVERSE:
    b = BARS[t]
    C, H, L, V = b["C"], b["H"], b["L"], b["V"]
    n = len(C)
    e9, e21 = _ema(C, 9), _ema(C, 21)
    cond = np.zeros(n, dtype=int)
    wk_ok = np.ones(n, dtype=bool)
    dates_pd = pd.to_datetime([d.isoformat() for d in b["dates"]])
    cs = pd.Series(C, index=dates_pd); hs = pd.Series(H, index=dates_pd)
    ls = pd.Series(L, index=dates_pd)
    wk_h = hs.resample("W-FRI").max(); wk_l = ls.resample("W-FRI").min()
    lh = (wk_h < wk_h.shift(1)) & (wk_h.shift(1) < wk_h.shift(2))
    ll = (wk_l < wk_l.shift(1)) & (wk_l.shift(1) < wk_l.shift(2))
    down_wk = (lh & ll).reindex(cs.index, method="ffill").fillna(False)
    wk_ok = (~down_wk).to_numpy()
    for idx in range(n):
        if idx >= 1:
            piv = (H[idx - 1] + L[idx - 1] + C[idx - 1]) / 3.0
            cond[idx] = int(C[idx] > piv) + int(C[idx] > e21[idx]) \
                + int(idx >= 20 and V[idx] > float(np.mean(V[idx - 20:idx]))) \
                + int(e9[idx] > e21[idx])
    COND[t] = {"conf": cond, "weekly_ok": wk_ok}

_qb = load_bars("QQQ", cap=WIN_END)
_qC, _qH, _qL = _qb["C"], _qb["H"], _qb["L"]
_qdates = [d.isoformat() for d in _qb["dates"]]
_q_sma200 = pd.Series(_qC).rolling(200).mean().to_numpy()
QQQ_GATE = {}
for idx in range(len(_qC)):
    if idx < 1:
        QQQ_GATE[_qdates[idx]] = False; continue
    piv = (_qH[idx - 1] + _qL[idx - 1] + _qC[idx - 1]) / 3.0
    ok = bool(_qC[idx] > piv)
    if QQQ_GATE_MODE == "literal":
        ok = ok and bool(_qC[idx] > _q_sma200[idx])
    QQQ_GATE[_qdates[idx]] = ok

def entry_conditions(t, idx):
    """Rule 3 price legs (guard handled separately): trendline break
    (TL_SIG carries trendline + volume legs), confluence >= 2, weekly
    not in downtrend, QQQ gate. Returns (ok, detail)."""
    diso = BARS[t]["dates"][idx].isoformat()
    tl = TL_SIG[(t, idx)]
    conf = int(COND[t]["conf"][idx])
    wk = bool(COND[t]["weekly_ok"][idx])
    qg = QQQ_GATE.get(diso, False)
    ok = bool(tl and conf >= 2 and wk and qg)
    return ok, {"tl_vol": bool(tl), "conf": conf, "weekly_ok": wk, "qqq_gate": qg}

# ================= rule 8: catalyst guard (amended scope) ===============
_cal_file = json.load(open(os.path.join(FILES, "h3-paper-trading",
                                        "catalyst_calendar.json")))
GUARD_EVENTS = sorted(set(_cal_file["fomc"]) | set(_cal_file["elections"]))
# NOTE: the calendar file's own "guard_events"/"note" fields still
# describe the pre-amendment scope (incl. earnings). Registration
# rule 8 governs: FOMC + elections + major policy only; the file
# carries no separate major-policy dates, and earnings never block.
def guard_blocked(diso):
    if diso not in WIDX:
        return False
    i = WIDX[diso]
    for e in GUARD_EVENTS:
        if e in WIDX and -5 <= i - WIDX[e] <= 1:
            return True
    return False

# ================= rule 2: windows ======================================
def build_windows():
    """One window per streak: opens at the streak's first session,
    covers WINDOW_LEN panel sessions (start = session 1). One open
    window per name at a time — a streak starting while a window is
    open for that name does not stack a second (its start is still a
    streak for the funnel; the window count reports both)."""
    windows = []
    open_until = {}
    for st in sorted(STREAKS, key=lambda s: (s["ticker"], s["start"])):
        t, s0 = st["ticker"], st["start"]
        i0 = WIDX[s0]
        if open_until.get(t, -1) >= i0:
            st["window"] = None
            continue
        i1 = min(i0 + WINDOW_LEN - 1, len(WIN_SESSIONS) - 1)
        w = {"ticker": t, "streak_start": s0, "streak_end": st["end"],
             "score": st["score"], "rankable": st["rankable"],
             "fold": st["fold"], "open_i": i0, "close_i": i1,
             "open_date": WIN_SESSIONS[i0], "close_date": WIN_SESSIONS[i1],
             "used": False, "confirmed": False, "guard_blocked_first": False}
        st["window"] = w
        windows.append(w)
        open_until[t] = i1
    return windows

WINDOWS = build_windows()
WIN_BY_NAME_DATE = {}
for w in WINDOWS:
    for i in range(w["open_i"], w["close_i"] + 1):
        WIN_BY_NAME_DATE[(w["ticker"], WIN_SESSIONS[i])] = w

# ================= segment returns for all engine assets ================
def _fetch_any(sym):
    p = os.path.join(CACHE33, f"{sym}.csv")
    if not os.path.exists(p):
        p = os.path.join(AUDIT_DIR, "engine_ohlc", f"{sym}.csv")
    df = pd.read_csv(p, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    df["AdjOpen"] = df["Open"] * df["Adj Close"] / df["Close"]
    return df

ENG_ASSETS = ["QQQ"] + UNIVERSE
ENG_OVER, ENG_INTRA, ENG_ADJOPEN, ENG_ADJCLOSE = {}, {}, {}, {}
for a in ENG_ASSETS:
    df = _fetch_any(a)
    ao, ac = df["AdjOpen"], df["Adj Close"]
    ENG_OVER[a] = ao / ac.shift(1) - 1.0
    ENG_INTRA[a] = ac / ao - 1.0
    ENG_ADJOPEN[a] = ao
    ENG_ADJCLOSE[a] = ac

# ================= rule 7 + 9 overlays (logging only) ===================
_RISK63 = {}
_r63 = pd.read_csv(os.path.join(FILES, "ml-programme", "daily-risk-series.csv"))
for r in _r63.itertuples(index=False):
    _RISK63[(r.ticker, r.date)] = (r.pred_fwd_vol, r.p_dd15)

def overlay63(t, diso):
    return _RISK63.get((t, diso), (None, None))

_EARN = json.load(open(os.path.join(FILES, "data", "earnings_dates.json")))

def earnings_flag(t, diso):
    """(flag, trailing20 realised vol %) — next earnings within the
    next 5 panel sessions (incl. today)."""
    if diso not in WIDX:
        return False, None
    i = WIDX[diso]
    nxt = [d for d in _EARN.get(t, []) if diso <= d]
    flag = bool(nxt and nxt[0] in WIDX and WIDX[nxt[0]] - i <= 5)
    idx = BAR_IDX[t].get(diso)
    vol = None
    if idx is not None and idx >= 21:
        c = BARS[t]["C"][idx - 20:idx + 1]
        vol = float(np.std(np.diff(np.log(c)), ddof=1) * 100.0)
    return flag, vol

# #66: FEATURES14 + fold logistic refits on test-66-dataset.csv,
# replicating test-66-exit-likelihood.py (prune |rho| > 0.9, logistic
# selected on the validation fold — pre-stated there).
FEATURES66 = ["grade_aplus", "votes", "tl_dist_pct", "dist_res_pct",
              "dist_sup_pct", "rr_ratio", "pos52", "trend_state",
              "ret5_pct", "ret20_pct", "vol20_pct", "vol_ratio",
              "days_held", "unreal_pnl_pct"]
_66_FOLDS = [("2022-12-31", "2023"), ("2023-12-31", "2024"),
             ("2024-12-31", "2025plus")]
_66_MODELS = {}

def _prune66(Xtr, feats):
    corr = Xtr[feats].corr().abs()
    dropped = []
    for i, fi in enumerate(feats):
        if fi in dropped:
            continue
        for fj in feats[i + 1:]:
            if fj in dropped:
                continue
            v = corr.loc[fi, fj]
            if pd.notna(v) and v > 0.9:
                dropped.append(fj)
    return [f for f in feats if f not in dropped]

def _fit66():
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    rows = pd.read_csv(os.path.join(FILES, "ml-programme",
                                    "test-66-dataset.csv"))
    lab = rows[rows["label"].notna()]
    for train_end, key in _66_FOLDS:
        tr = lab[lab["date"] <= train_end]
        Xtr = tr[FEATURES66].astype(float)
        kept = _prune66(Xtr, FEATURES66)
        med = Xtr[kept].median()
        Xi = Xtr[kept].fillna(med)
        sc = StandardScaler().fit(Xi)
        m = LogisticRegression(max_iter=1000)
        m.fit(sc.transform(Xi), tr["label"].astype(int))
        _66_MODELS[key] = (m, med, sc, kept)

def score66(t, diso, feats14):
    """feats14: dict with FEATURES66 values for the position-day
    (features computed exactly as #66's compute_day_features + the
    position's days_held / unreal_pnl_pct)."""
    if not _66_MODELS:
        _fit66()
    key = "2023" if diso <= "2023-12-31" else \
        "2024" if diso <= "2024-12-31" else "2025plus"
    if diso <= "2022-12-31":
        return None
    m, med, sc, kept = _66_MODELS[key]
    if any(f not in feats14 for f in kept):
        return None
    x = pd.DataFrame([{f: feats14.get(f, np.nan) for f in kept}],
                     dtype=float).fillna(med)
    return float(m.predict_proba(sc.transform(x))[:, 1][0])

# ================= E2 regime (#62 reconstruction via #69) ===============
def regime_probs62():
    """Walk-forward #62 GB probabilities by ISO date, reconstructed
    with #62's own fold machinery exactly as stack69.py did (which
    reproduced #62's published fold AUCs exactly)."""
    sys.path.insert(0, os.path.join(FILES, "kronos"))
    import stack69
    probs, verif = stack69.reconstruct_regime_probs()
    # the reconstruction must reproduce #62's published fold AUCs
    # (the registration's E2 input certification); if it does not,
    # the machinery is not the registered machinery — stop.
    if not verif.get("reproduces"):
        raise SystemExit(f"E2 input check failed: #62 reconstruction "
                         f"does not reproduce published fold AUCs: {verif}")
    print("E2 #62 reconstruction verified:", json.dumps(verif, default=str))
    out = {}
    for k, v in probs.to_dict().items():
        out[str(k)[:10]] = float(v)
    return out

# ================= #66 position-day features ============================
_ZHELP66 = {}

def day_features66(t, idx, pos, diso):
    """#66's compute_day_features (verbatim logic) + days_held /
    unreal_pnl_pct for the position. Returns dict or None."""
    b = BARS[t]
    if idx < 60:
        return None
    C, H, L, V = b["C"], b["H"], b["L"], b["V"]
    close = float(C[idx])
    out = {"grade_aplus": 1 if DESK.get((t, diso)) == "A+" else 0,
           "votes": VOTES.get((t, diso))}
    st = TL_STATE[(t, idx)]
    if "a2_price" in st:
        out["tl_dist_pct"] = (line_value(st, b["dates"][idx]) - close) / close * 100.0
    else:
        out["tl_dist_pct"] = np.nan
    if t not in _ZHELP66:
        bd = [{"date": d.isoformat(), "high": float(H[i]), "low": float(L[i]),
               "close": float(C[i]), "volume": float(V[i])}
              for i, d in enumerate(b["dates"])]
        hf, lf = bz2.pivot_flags(bd, 5)
        _ZHELP66[t] = (bd, hf, lf, bz2.weekly_pivot_records(bd),
                       bz2.atr_series(bd))
    bd, hf, lf, wrecs, atrs = _ZHELP66[t]
    zb = bz2.build_zones_v2(bd, idx, hf, lf, wrecs, atrs)
    if zb is None or not zb["resistance"] or not zb["support"]:
        return None
    res, sup = zb["resistance"][0], zb["support"][0]
    out["dist_res_pct"] = (res["lo"] - close) / close * 100.0
    out["dist_sup_pct"] = (close - sup["hi"]) / close * 100.0
    out["rr_ratio"] = out["dist_res_pct"] / out["dist_sup_pct"]
    w0 = max(0, idx - 251)
    hi52 = float(np.max(H[w0:idx + 1])); lo52 = float(np.min(L[w0:idx + 1]))
    out["pos52"] = (close - lo52) / (hi52 - lo52) if hi52 > lo52 else np.nan
    atr = _atr14(H[max(0, idx - 99):idx + 1], L[max(0, idx - 99):idx + 1],
                 C[max(0, idx - 99):idx + 1])
    range20 = float(np.max(H[idx - 19:idx + 1]) - np.min(L[idx - 19:idx + 1]))
    out["trend_state"] = range20 / atr if atr else np.nan
    out["ret5_pct"] = (close / float(C[idx - 5]) - 1) * 100.0
    out["ret20_pct"] = (close / float(C[idx - 20]) - 1) * 100.0
    logr = np.diff(np.log(C[idx - 20:idx + 1]))
    out["vol20_pct"] = float(np.std(logr, ddof=1)) * 100.0
    out["vol_ratio"] = float(V[idx]) / float(np.mean(V[idx - 20:idx])) \
        if np.mean(V[idx - 20:idx]) > 0 else np.nan
    out["days_held"] = WIDX[diso] - WIDX[pos["entry_date"]] \
        if diso in WIDX and pos["entry_date"] in WIDX else 0
    entry_raw = BARS[t]["C"][BAR_IDX[t][pos["entry_date"]]]
    out["unreal_pnl_pct"] = (close / float(entry_raw) - 1) * 100.0
    return out

# ================= the engine simulation ================================
def _seg(weights, seg, d, qqq_key="QQQ"):
    num, den = 0.0, 0.0
    for a in ENG_ASSETS:
        if weights.get(a, 0.0) > 0 and d in seg[a].index \
                and pd.notna(seg[a].loc[d]):
            num += weights[a] * seg[a].loc[d]; den += weights[a]
    if den <= 0:
        s = ENG_OVER if seg is ENG_OVER else ENG_INTRA
        return float(s[qqq_key].loc[d])
    return num / den

def _applied(target, d):
    valid = {a: target.get(a, 0.0) for a in ENG_ASSETS
             if target.get(a, 0.0) > 0 and d in ENG_INTRA[a].index
             and pd.notna(ENG_INTRA[a].loc[d])}
    tot = sum(valid.values())
    if tot <= 0:
        return {a: (1.0 if a == "QQQ" else 0.0) for a in ENG_ASSETS}
    return {a: valid.get(a, 0.0) / tot for a in ENG_ASSETS}

def simulate(variant, chassis, probs62=None):
    cal = chassis.make_cal(WIN_END)
    sig_e1 = chassis.build_signal(cal)
    dates = [d.strftime("%Y-%m-%d") for d in cal]
    positions = {}          # t -> position dict
    episodes = []
    overlay_log = []
    funnel = {"streaks": len(STREAKS), "windows_opened": len(WINDOWS),
              "windows_lapsed_unconfirmed": 0, "confirmations": 0,
              "guard_blocked_first_confirmations": 0,
              "guard_blocked_sessions": 0, "episodes_closed": 0,
              "regime_exits": 0, "price_exits": 0, "shadow_exit_days": 0,
              "e2_fallback_days": 0}
    applied_prev = {a: (1.0 if a == "QQQ" else 0.0) for a in ENG_ASSETS}
    pending = None
    eq, daily = 1.0, []
    max_conc, days_invested = 0, 0

    def close_episode(pos, exit_date, exit_price, reason):
        ep = dict(pos)
        ep.update({"exit_date": exit_date, "exit_price": exit_price,
                   "exit_reason": reason, "status": "closed",
                   "return_pct": (exit_price / pos["entry_price"] - 1) * 100})
        episodes.append(ep)
        funnel["episodes_closed"] += 1
        if reason == "regime":
            funnel["regime_exits"] += 1
        else:
            funnel["price_exits"] += 1

    for di in range(1, len(cal)):
        d_ts = cal[di]
        d = dates[di]
        over = _seg(applied_prev, ENG_OVER, d_ts)
        # --- open: regime (rule 1) ---
        if variant == "E1":
            riskon = bool(sig_e1.loc[d_ts])
        else:
            if d < "2023-01-01" or probs62 is None or d not in probs62:
                riskon = bool(sig_e1.loc[d_ts])
                if d >= "2023-01-01":
                    funnel["e2_fallback_days"] += 1
            else:
                riskon = bool(probs62[d] >= 0.5)
        base = pending if pending is not None else dict(applied_prev)
        if not riskon:
            if positions:
                for t, pos in list(positions.items()):
                    ao = ENG_ADJOPEN[t].loc[d_ts] \
                        if d_ts in ENG_ADJOPEN[t].index else np.nan
                    if pd.isna(ao):
                        ao = pos["entry_price"]
                    close_episode(pos, d, float(ao), "regime")
                positions = {}
            target = {a: (1.0 if a == "QQQ" else 0.0) for a in ENG_ASSETS}
        else:
            target = base
        applied = _applied(target, d_ts)
        delta = sum(abs(applied[a] - applied_prev[a]) for a in ENG_ASSETS)
        cost = COST_BPS * delta
        intra = _seg(applied, ENG_INTRA, d_ts)
        r = (1.0 + over) * (1.0 - cost) * (1.0 + intra) - 1.0
        eq *= (1.0 + r)
        # --- close: overlays for held positions (rules 7 + 9, log) ---
        for t, pos in positions.items():
            idx = BAR_IDX[t].get(d)
            if idx is None:
                continue
            v63, p63 = overlay63(t, d)
            ef, tv = earnings_flag(t, d)
            f66 = day_features66(t, idx, pos, d)
            s66 = score66(t, d, f66) if f66 is not None else None
            if s66 is not None and s66 < 0.40:
                funnel["shadow_exit_days"] += 1
            overlay_log.append({"date": d, "ticker": t, "variant": variant,
                                "pred_fwd_vol": v63, "p_dd15": p63,
                                "earnings_within_5": ef, "trail_vol_pct": tv,
                                "exit_score66": s66})
        # --- close: entries BEFORE exits (the #61 slot order) ---
        if riskon and d in WIDX:
            cands = []
            for t in UNIVERSE:
                w = WIN_BY_NAME_DATE.get((t, d))
                if w is None or w["used"] or not w["rankable"] \
                        or t in positions:
                    continue
                idx = BAR_IDX[t].get(d)
                if idx is None or PXADJ.get((t, d)) is None:
                    continue
                ok, _det = entry_conditions(t, idx)
                if not ok:
                    continue
                if guard_blocked(d):
                    funnel["guard_blocked_sessions"] += 1
                    if not w["confirmed"] and not w["guard_blocked_first"]:
                        w["guard_blocked_first"] = True
                        funnel["guard_blocked_first_confirmations"] += 1
                    continue
                if not w["confirmed"]:
                    w["confirmed"] = True
                    funnel["confirmations"] += 1
                cands.append((w, idx))
            cands.sort(key=lambda wi: (-wi[0]["score"], wi[0]["ticker"]))
            slots = MAX_POS - len(positions)
            for w, idx in cands:
                if slots <= 0:
                    break
                t = w["ticker"]
                st = TL_STATE[(t, idx)]
                line = {"a1_date": st["a1_date"], "a1_price": st["a1_price"],
                        "a2_date": st["a2_date"], "a2_price": st["a2_price"],
                        "slope": st["slope"]}
                positions[t] = {"ticker": t, "variant": variant,
                                "streak_start": w["streak_start"],
                                "score": w["score"], "fold": w["fold"],
                                "entry_date": d,
                                "entry_price": float(PXADJ[(t, d)]),
                                "entry_bar": idx, "line": line}
                w["used"] = True
                slots -= 1
                v63, p63 = overlay63(t, d)
                ef, tv = earnings_flag(t, d)
                overlay_log.append({"date": d, "ticker": t,
                                    "variant": variant, "event": "entry",
                                    "pred_fwd_vol": v63, "p_dd15": p63,
                                    "earnings_within_5": ef,
                                    "trail_vol_pct": tv})
        # --- close: price exits (rule 6) ---
        for t, pos in list(positions.items()):
            idx = BAR_IDX[t].get(d)
            if idx is None or idx <= pos["entry_bar"]:
                continue
            b = BARS[t]
            reason = None
            if pivot_exit(b["H"][idx - 1], b["L"][idx - 1], b["C"][idx - 1],
                          b["C"][idx]):
                reason = "pivot"
            if b["C"][idx] < line_value(pos["line"], b["dates"][idx]):
                reason = "both" if reason else "trendline"
            if reason is not None:
                px = PXADJ.get((t, d))
                if px is None:
                    continue
                close_episode(pos, d, float(px), reason)
                del positions[t]
        # --- pending target from the post-close position set ---
        pending = {a: 0.0 for a in ENG_ASSETS}
        for t in positions:
            pending[t] = SLOT_W
        pending["QQQ"] = 1.0 - SLOT_W * len(positions)
        max_conc = max(max_conc, len(positions))
        if positions:
            days_invested += 1
        daily.append({"date": d, "ret": r, "equity": eq, "riskon": riskon,
                      "n_open": len(positions), "cost": cost,
                      "sum_abs_delta": delta})
        applied_prev = applied
    # mark still-open positions at the last close_adj (as #61)
    last_d = dates[-1]
    for t, pos in list(positions.items()):
        px = PXADJ.get((t, last_d))
        if px is not None:
            ep = dict(pos)
            ep.update({"exit_date": last_d, "exit_price": float(px),
                       "exit_reason": "open_mark", "status": "open",
                       "return_pct": (float(px) / pos["entry_price"] - 1) * 100})
            episodes.append(ep)
    for w in WINDOWS:
        if not w["used"] and not w["confirmed"]:
            funnel["windows_lapsed_unconfirmed"] += 1
    rets = pd.Series([row["ret"] for row in daily],
                     index=pd.to_datetime([row["date"] for row in daily]))
    stats = period_stats(rets)
    closed = [e for e in episodes if e["status"] == "closed"]
    funnel.update({
        "episodes_total": len(episodes),
        "win_rate": float(np.mean([e["return_pct"] > 0 for e in closed]))
        if closed else None,
        "median_episode_pct": float(np.median([e["return_pct"] for e in closed]))
        if closed else None,
        "mean_episode_pct": float(np.mean([e["return_pct"] for e in closed]))
        if closed else None,
        "time_in_market_pct": 100.0 * days_invested / max(1, len(daily)),
        "max_concurrent": max_conc,
        "regime_exit_share": (funnel["regime_exits"] / funnel["episodes_closed"])
        if funnel["episodes_closed"] else None})
    return {"variant": variant, "stats": stats, "funnel": funnel,
            "episodes": episodes, "daily": daily, "overlay_log": overlay_log}

def evaluate(res, bench, c2_total):
    """Verdict bars 1-5 + variant selection (registration text)."""
    st = res["stats"]["overall"]
    bars = {}
    bars["1_headline"] = bool(st["total"] > bench["QQQ"]["overall"]["total"]
                              and st["total"] > bench["SPY"]["overall"]["total"])
    bars["2_beats_costed33"] = bool(st["total"] > c2_total)
    subs = sum(1 for g in GATE_PERIODS
               if res["stats"][g]["total"] > bench["SPY"][g]["total"]
               and res["stats"][g]["total"] > bench["QQQ"][g]["total"])
    bars["3_consistency"] = bool(subs >= 2)
    bars["4_sharpe_guardrail"] = bool(
        st["sharpe"] >= bench["SPY"]["overall"]["sharpe"])
    dd = st["maxDD"]
    if dd >= -0.40:
        bars["5_drawdown"] = True
    else:
        excess_ret = st["total"] - c2_total
        excess_dd = abs(dd) - 0.40
        bars["5_drawdown"] = bool(excess_dd > 0 and excess_ret >= 5.0 * excess_dd)
    bars["PASS"] = all(bars.values())
    return bars

# ================= controls (Phase 1 executes ONLY these) ===============
def run_controls():
    from sklearn.metrics import roc_auc_score
    out = {"mode": "PHASE-1 AUDIT — controls only; E1/E2 NOT run"}
    chassis = Chassis33()
    # C1a: published window
    cal_full = chassis.make_cal(FULL_END)
    plain_full = chassis.run_plain(chassis.build_signal(cal_full), cal_full)
    chk = stats_from_returns(plain_full.index, plain_full["ret"].values)
    c1a = {"got": chk, "published": PUBLISHED33,
           "reproduces": bool(abs(chk["total"] - PUBLISHED33["total"]) < 0.01
                              and abs(chk["sharpe"] - PUBLISHED33["sharpe"]) < 0.01
                              and abs(chk["maxDD"] - PUBLISHED33["maxDD"]) < 0.005)}
    out["C1_published_window"] = c1a
    # C1b: engine window vs #58's in-run values
    cal = chassis.make_cal(WIN_END)
    sig = chassis.build_signal(cal)
    plain_win = chassis.run_plain(sig, cal)
    chkw = stats_from_returns(plain_win.index, plain_win["ret"].values)
    c1b = {"got": chkw, "reference_58_inrun": PUBLISHED33_WIN,
           "reproduces": bool(abs(chkw["total"] - PUBLISHED33_WIN["total"]) < 0.015
                              and abs(chkw["sharpe"] - PUBLISHED33_WIN["sharpe"]) < 0.015
                              and abs(chkw["maxDD"] - PUBLISHED33_WIN["maxDD"]) < 0.005)}
    out["C1_engine_window"] = c1b
    # C2: costed #33 on the engine window (bar-2 comparator)
    qual = {d: None for d in cal}
    costed = chassis.run_weights(sig, cal, qual, costed=True)
    c2 = stats_from_returns(costed.index, costed["ret"].values)
    out["C2_costed33_engine_window"] = {"stats": c2,
                                        "total_cost_drag": float(costed["cost"].sum())}
    # benchmarks sanity vs #58 reference
    bench = chassis.bench_on(cal)
    out["benchmarks_engine_window"] = bench
    out["benchmarks_match_58_reference"] = bool(
        abs(bench["SPY"]["overall"]["total"] - 1.203) < 0.01
        and abs(bench["QQQ"]["overall"]["total"] - 1.590) < 0.01)
    # C3: #59 fold AUCs from the saved dataset
    rows = []
    with open(SCORES_SRC) as f:
        for r in csv.DictReader(f):
            if r["label"] not in ("", "nan") and r["rf_prob"] not in ("", "nan"):
                rows.append(r)
    pubs = {"test2023": 0.8571428571428572, "test2024": 0.7073863636363636,
            "test2025plus": 0.8034090909090909}
    c3 = {}
    for fold, pub in pubs.items():
        sub = [r for r in rows if r["fold"] == fold]
        auc = float(roc_auc_score([int(float(r["label"])) for r in sub],
                                  [float(r["rf_prob"]) for r in sub]))
        c3[fold] = {"n": len(sub), "auc": auc, "published": pub,
                    "match": abs(auc - pub) < 1e-9}
    out["C3_ml59_folds"] = c3
    out["C3_pass"] = all(v["match"] for v in c3.values())
    # overlay machinery data checks (audit extras, not registered controls)
    ext = json.load(open(os.path.join(AUDIT_DIR, "ml59_extension_results.json")))
    out["ml59_frozen_refit_certification"] = {
        "max_prob_diff_vs_saved": max(
            v["max_prob_diff_vs_saved"] for v in ext["folds"].values()),
        "certification": ext["certification"]}
    rows66 = pd.read_csv(os.path.join(FILES, "ml-programme",
                                      "test-66-dataset.csv"))
    lab66 = rows66[rows66["label"].notna() & rows66["wf_pred"].notna()]
    v66 = lab66[lab66["date"] > "2024-12-31"]
    out["ml66_saved_wf_verdict_auc"] = {
        "auc": float(roc_auc_score(v66["label"], v66["wf_pred"])),
        "published": 0.772, "n": int(len(v66))}
    out["risk63_rows_for_universe_in_window"] = int(
        ((_r63["ticker"].isin(UNIVERSE)) & (_r63["date"] >= WIN_START)
         & (_r63["date"] <= WIN_END)).sum())
    out["guard_events_in_window"] = [e for e in GUARD_EVENTS
                                     if WIN_START <= e <= WIN_END]
    out["ALL_CONTROLS_PASS"] = bool(c1a["reproduces"] and c1b["reproduces"]
                                    and out["C3_pass"]
                                    and out["benchmarks_match_58_reference"])
    with open(os.path.join(FILES, "final-engine-controls-2026-11-12.json"),
              "w") as f:
        json.dump(out, f, indent=1, default=str)
    print(json.dumps({k: out[k] for k in
                      ["C1_published_window", "C1_engine_window",
                       "C2_costed33_engine_window", "C3_ml59_folds",
                       "C3_pass", "benchmarks_match_58_reference",
                       "ALL_CONTROLS_PASS"]}, indent=1, default=str))
    return out

def main():
    if "--run-engine" in sys.argv:
        if os.environ.get("FINAL_ENGINE_GO") != "1":
            raise SystemExit(
                "E1/E2 are gated: the Phase-1 audit must be accepted and "
                "the parent agent's explicit go given first "
                "(FINAL_ENGINE_GO=1). Controls only in Phase 1.")
        controls = run_controls()
        if not controls["ALL_CONTROLS_PASS"]:
            raise SystemExit("K1: a control failed — STOP, no verdict.")
        chassis = Chassis33()
        cal = chassis.make_cal(WIN_END)
        bench = chassis.bench_on(cal)
        c2_total = controls["C2_costed33_engine_window"]["stats"]["total"]
        probs = regime_probs62()
        results = {"controls": controls}
        bars = {}
        for variant in ["E1", "E2"]:
            res = simulate(variant, chassis, probs)
            bars[variant] = evaluate(res, bench, c2_total)
            res["bars"] = bars[variant]
            results[variant] = res
        if bars["E1"]["PASS"] and bars["E2"]["PASS"]:
            t1 = results["E1"]["stats"]["overall"]["total"]
            t2 = results["E2"]["stats"]["overall"]["total"]
            results["selection"] = "E2" if t2 - t1 > 0.10 else "E1"
        elif bars["E1"]["PASS"]:
            results["selection"] = "E1"
        elif bars["E2"]["PASS"]:
            results["selection"] = "E2"
        else:
            results["selection"] = None
            results["verdict"] = "ENGINE FAILS (K2) — neither variant passes"
        with open(os.path.join(
                FILES, "final-engine-backtest-2026-11-12-results.json"),
                "w") as f:
            json.dump(results, f, indent=1, default=str)
        print("selection:", results["selection"])
        return
    run_controls()

if __name__ == "__main__":
    main()
