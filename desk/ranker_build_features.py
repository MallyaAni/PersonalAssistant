#!/usr/bin/env python3
"""
Test #42 — feature builder. Builds the point-in-time feature panels for the
learning-to-rank test EXACTLY as pre-registered in experiment-register.md
(#42 section). Outputs two tidy CSVs (raw, untransformed feature values;
rank transformation happens inside the modelling script, per prediction
date, so the transformation is auditable):

  ranker_features_primary.csv  — 20-session reset grid (anchor 2022-10-03)
  ranker_features_weekly.csv   — every-5-session grid, same anchor

Panels come from the validated harnesses, reused not rewritten:
  * grading-system-test-2026-11-08.py panel prefix (exec'd verbatim, the
    same way test #41 did) — prices, EDGAR quarters/shares, the four
    replication analysts' continuous scores, stances, convictions.
  * test #41's tone layer (tone_layer/<T>.json, FROZEN release_tone/3
    scores) + repo sentiment analyst (vendored repo_port) + repo grading
    for the completed system (C5-EQ primary; votes/conviction/grades).
  * the #25 risk models (ridge vol / ridge MDD / logistic P(MDD<-15%) on
    the diagnostic's 23 features) REFIT walk-forward at every prediction
    date (expanding window; training pairs only from grid dates whose
    20-session label window has fully ended by the prediction date).
  * zones/trendlines per build_zones_trendlines / test #38 method,
    point-in-time per prediction date, distances in ATR units.
  * Group 4 balance-sheet / flow panels from EDGAR facts, PIT by filed
    date (debt/cash per test #31's _concept_points approach; quarterly
    flows via build_edgar_gate parsing with FY-derived Q4).
  * Group 7 price/EDGAR parts here; short interest + Form 4 aggregates are
    merged from the group7_harvest outputs when present.

Paper only. Nothing live is touched.
"""
import json, os, sys, re, datetime
import numpy as np
import pandas as pd

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, FILES + "/repo_port")
sys.path.insert(0, FILES)
import build_edgar_gate as beg

# ---------------- 1. base panels (grading prefix, verbatim exec) -----------
src = open(f"{FILES}/grading-system-test-2026-11-08.py").read()
marker = "simulation: 20-session resets"
assert marker in src
prefix = src.split(marker)[0]
ns = {"__name__": "grading_panels"}
exec(compile(prefix, "grading-system-test-2026-11-08.py [panel prefix]", "exec"), ns)

cal = ns["cal"]; T = ns["T"]; N = ns["N"]; UNIVERSE = ns["UNIVERSE"]; uix = ns["uix"]
CLOSE = ns["CLOSE"]; ADJ = ns["ADJ"]; VOL = ns["VOL"]; HIGH = ns["HIGH"]; LOW = ns["LOW"]
HIGH_A = ns["HIGH_A"]; LOW_A = ns["LOW_A"]; LOGRET = ns["LOGRET"]
SPY_ADJ = ns["SPY_ADJ"]; BETA = ns["BETA"]
ORD = ns["ORD"]; GRADES = ns["GRADES"]
FUND_SCORE = ns["FUND_SCORE"]; TECH_SCORE = ns["TECH_SCORE"]
VALUE_SCORE = ns["VALUE_SCORE"]; ROT_SCORE = ns["ROT_SCORE"]
F_ST, F_CV = ns["F_ST"], ns["F_CV"]; T_ST, T_CV = ns["T_ST"], ns["T_CV"]
V_ST, V_CV = ns["V_ST"], ns["V_CV"]; R_ST, R_CV = ns["R_ST"], ns["R_CV"]
FUND_LEGS = ns["FUND_LEGS"]; TTM_REV = ns["TTM_REV"]; SH_OUT = ns["SH_OUT"]
CAP = ns["CAP"]; PS_LOG = ns["PS"]; QUARTERS = ns["QUARTERS"]; SHARES = ns["SHARES"]
E21 = ns["E21"]; E50 = ns["E50"]
percentile_rank = ns["percentile_rank"]; opinion = ns["opinion"]
analyst_weights = ns["analyst_weights"]; latest_idx = ns["latest_idx"]
ema_arr = ns["ema_arr"]
adj_series = ns["adj"]; prices_series = ns["prices"]

start_idx = int(cal.get_loc("2022-10-03"))
RESETS = sorted(range(start_idx, T, 20))
WEEKLY = sorted(range(start_idx, T, 5))
print(f"panels: T={T} N={N} resets={len(RESETS)} weekly={len(WEEKLY)}", flush=True)

# ATR14 (Wilder EWM span 14 on unadjusted H/L/C — copied verbatim from
# sizing-rules-test-2026-11-08.py, the #25 risk layer's definition)
def _atr14_col(j):
    h = pd.Series(HIGH[:, j], index=cal); l = pd.Series(LOW[:, j], index=cal)
    c = pd.Series(CLOSE[:, j], index=cal); prev = c.shift(1)
    tr = pd.concat([(h - l).abs(), (h - prev).abs(), (l - prev).abs()], axis=1).max(axis=1)
    return tr.ewm(span=14, adjust=False).mean().values
ATR14 = np.column_stack([_atr14_col(j) for j in range(N)])

def realised_vol_ann(j, i, n=20):
    """Copied verbatim from sizing-rules-test-2026-11-08.py."""
    if i < n:
        return None
    r = pd.Series(CLOSE[i - n + 1:i + 1, j]).pct_change().dropna()
    if len(r) < n - 1:
        return None
    v = float(r.std(ddof=1) * np.sqrt(252))
    return v if v > 0 else None

# ---------------- 2. tone layer + sentiment + completed grades -------------
from backend.market import language
from backend.market.panel import Panel as PanelShim

records_by_ticker = {}
for t in UNIVERSE:
    recs = []
    try:
        doc = json.load(open(f"{FILES}/tone_layer/{t}.json"))
        raw = doc["records"]
    except FileNotFoundError:
        raw = []
    for r in raw:
        recs.append(language.ToneRecord(
            accession=r["accession"],
            reaction_date=datetime.date.fromisoformat(r["reaction_date"]),
            guidance=float(r["guidance"]), demand=float(r["demand"]),
            pricing=float(r["pricing"]), capex=float(r["capex"]),
            supply_constrained=float(r["supply_constrained"]),
            summary=r.get("summary", ""), model="Muse (Buddy subagent reader)",
            prompt_version="release_tone/3", truncated=bool(r.get("truncated", False)),
            quarter_end=(datetime.date.fromisoformat(r["quarter_end"]) if r.get("quarter_end") else None),
            revenue_usd_m=r.get("revenue_usd_m"), eps_usd=r.get("eps_usd"),
            net_income_usd_m=r.get("net_income_usd_m"),
            gross_margin_pct=r.get("gross_margin_pct")))
    records_by_ticker[t] = tuple(sorted(recs, key=lambda r: r.reaction_date))

# completeness gate (same as #41's re-run fix): scored == with-text harvest
_gate_violations = []
for t in UNIVERSE:
    _rel_path = f"{FILES}/tone_layer/{t}_releases.json"
    if not os.path.exists(_rel_path):
        continue
    _rel_doc = json.load(open(_rel_path))
    _expected = {r["accession"] for r in _rel_doc["releases"] if r.get("text")}
    _actual = {r.accession for r in records_by_ticker[t]}
    if _expected != _actual:
        _gate_violations.append(f"{t}: expected {len(_expected)}, found {len(_actual)}")
if _gate_violations:
    raise SystemExit("TONE-LAYER COMPLETENESS GATE FAILED: " + "; ".join(_gate_violations))
print("tone-layer completeness gate: PASS", flush=True)

panel = PanelShim(dates=np.asarray(cal.values), tickers=list(UNIVERSE))
TONE = language.tone_features(panel, records_by_ticker)  # (T, N, 11) float32
FN = language.FEATURE_NAMES
has_tone = TONE[:, :, FN.index("has_tone")] > 0
TONE_FIELDS = {n: TONE[:, :, FN.index(n)].astype(float)
               for n in ("tone_guidance", "tone_demand", "tone_pricing",
                         "tone_guidance_change")}
from backend.market import baselines as market_baselines
SCORED = ("tone_guidance", "tone_demand", "tone_guidance_change", "tone_pricing")
legs = [np.where(has_tone, TONE[:, :, FN.index(n)].astype(float), np.nan) for n in SCORED]
SENT_SCORE = market_baselines.rank_blend(*legs)
S_ST, S_CV = opinion(SENT_SCORE)

def grade_stances_gen(stances, convs, weights, veto, veto_names):
    """Repo grade_stances generalised (copied from test #41's script)."""
    w = analyst_weights(weights, tuple(stances))
    votes = np.zeros((T, N))
    for name, st in stances.items():
        votes = votes + w[name] * st
    grades = np.zeros((T, N), dtype=int)
    s = stances.get("sentiment")
    release_bullish = (s == 1) if s is not None else np.zeros((T, N), dtype=bool)
    both_bullish = (stances["fundamental"] == 1) & (stances["technical"] == 1)
    grades[votes >= 0.5] = ORD["B"]
    a_grade = (votes >= 2) | (release_bullish & (votes >= 1)) | (both_bullish & (votes >= 1.5))
    grades[a_grade] = ORD["A"]
    grades[release_bullish & (votes >= 2)] = ORD["A+"]
    summed = np.zeros((T, N))
    for name, cv in convs.items():
        summed = summed + w.get(name, 1.0) * np.nan_to_num(cv)
    if veto:
        vetoed = np.zeros((T, N), dtype=bool)
        for name in veto_names:
            vetoed = vetoed | (stances[name] == -1)
        grades[vetoed & (grades > ORD["B"])] = ORD["B"]
    return grades, votes, summed, w

ST5 = {"fundamental": F_ST, "technical": T_ST, "value": V_ST, "rotation": R_ST, "sentiment": S_ST}
CV5 = {"fundamental": F_CV, "technical": T_CV, "value": V_CV, "rotation": R_CV, "sentiment": S_CV}
G_C5EQ, V_C5EQ, C_C5EQ, W_C5EQ = grade_stances_gen(
    ST5, CV5, None, veto=True,
    veto_names=("fundamental", "technical", "sentiment", "value"))
G_CTRL = ns["G2"]; C_CTRL = ns["C2"]; V_CTRL = ns["V2"]
# control: completed-system machinery with sentiment absent must equal G2
ST4 = {"fundamental": F_ST, "technical": T_ST, "value": V_ST, "rotation": R_ST}
CV4 = {"fundamental": F_CV, "technical": T_CV, "value": V_CV, "rotation": R_CV}
G_chk, _, C_chk, _ = grade_stances_gen(ST4, CV4, {"fundamental": 1.0, "technical": 1.0,
    "value": 1.0, "rotation": 0.5}, veto=True, veto_names=("fundamental", "technical", "value"))
assert np.array_equal(G_chk, G_CTRL) and np.allclose(C_chk, C_CTRL, atol=1e-9), "control mismatch"
print("completed grades built; control panel reproduces G2 exactly", flush=True)

# grade streak (sessions at current C5-EQ grade, counting back from t)
GRADE_STREAK = np.zeros((T, N), dtype=float)
for j in range(N):
    run = 1
    for i in range(T):
        if i > 0 and G_C5EQ[i, j] == G_C5EQ[i - 1, j]:
            run += 1
        else:
            run = 1
        GRADE_STREAK[i, j] = run

# earnings-event sessions per name (tone events = the desk's earnings layer)
EVENT_IDX = {}
for t in UNIVERSE:
    evs = []
    for r in records_by_ticker[t]:
        pos = cal.searchsorted(pd.Timestamp(r.reaction_date))
        if pos < T:
            evs.append(int(pos))
    EVENT_IDX[t] = sorted(set(evs))

# tone freshness: sessions since the in-force record's aligned start
TONE_FRESH = np.full((T, N), np.nan)
for j, t in enumerate(UNIVERSE):
    evs = EVENT_IDX[t]
    if not evs:
        continue
    ev_arr = np.array(evs)
    pos = np.searchsorted(ev_arr, np.arange(T), side="right") - 1
    ok = (pos >= 0) & has_tone[:, j]
    last = np.where(ok, ev_arr[np.clip(pos, 0, None)], -1)
    TONE_FRESH[ok, j] = np.arange(T)[ok] - last[ok]

# ---------------- 3. risk layer: 23 features + walk-forward refits ---------
def sma(mat, n):
    return pd.DataFrame(mat).rolling(n, min_periods=n).mean().values

EMA9_A = ema_arr(ADJ, 9); EMA21_A = ema_arr(ADJ, 21)
EMA50_A = ema_arr(ADJ, 50); EMA200_A = ema_arr(ADJ, 200)
SMA200_A = sma(ADJ, 200)
SPY_SMA200 = pd.Series(SPY_ADJ).rolling(200, min_periods=200).mean().values
QQQ_ADJ = adj_series["QQQ"].reindex(cal).values.astype(float)
QQQ_SMA200 = pd.Series(QQQ_ADJ).rolling(200, min_periods=200).mean().values

def _dist(mat):
    with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
        return np.where(np.isfinite(mat) & (mat != 0), (ADJ - mat) / mat, np.nan)

def _trail_ret(k):
    with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
        out = np.full_like(ADJ, np.nan)
        out[k:] = ADJ[k:] / ADJ[:-k] - 1
        return out

VOL20_PANEL = np.full((T, N), np.nan)
for j in range(N):
    for i in range(T):
        v = realised_vol_ann(j, i)
        if v is not None:
            VOL20_PANEL[i, j] = v
ATR_FRAC = np.where(np.isfinite(ATR14) & (ADJ > 0), ATR14 / ADJ, np.nan)
SPY_AB = np.where(np.isfinite(SPY_SMA200) & (SPY_ADJ > SPY_SMA200), 1.0, 0.0)
QQQ_AB = np.where(np.isfinite(QQQ_SMA200) & (QQQ_ADJ > QQQ_SMA200), 1.0, 0.0)

RISK_FEATURES = {
    "conviction": C_CTRL, "grade_ord": G_CTRL.astype(float),
    "fund_stance": F_ST.astype(float), "tech_stance": T_ST.astype(float),
    "value_stance": V_ST.astype(float), "rot_stance": R_ST.astype(float),
    "fund_score": FUND_SCORE, "tech_score": TECH_SCORE,
    "value_score": VALUE_SCORE, "rot_score": ROT_SCORE,
    "ret_5d": _trail_ret(5), "ret_10d": _trail_ret(10),
    "ret_20d": _trail_ret(20), "ret_60d": _trail_ret(60),
    "vol20_ann": VOL20_PANEL,
    "dist_ema9": _dist(EMA9_A), "dist_ema21": _dist(EMA21_A),
    "dist_ema50": _dist(EMA50_A), "dist_ema200": _dist(EMA200_A),
    "dist_200d_sma": _dist(SMA200_A), "atr_frac": ATR_FRAC,
    "spy_above_200": np.broadcast_to(SPY_AB[:, None], (T, N)).astype(float),
    "qqq_above_200": np.broadcast_to(QQQ_AB[:, None], (T, N)).astype(float),
}
RISK_FEAT_NAMES = list(RISK_FEATURES.keys())
RISK_X = np.stack([RISK_FEATURES[k] for k in RISK_FEAT_NAMES], axis=2)  # (T,N,23)

def forward_risk_labels(i, j):
    """Copied from risk-model-test-2026-11-08.py."""
    lr = LOGRET[i + 1:i + 21, j]
    lr = lr[np.isfinite(lr)]
    fv = float(np.std(lr, ddof=1) * np.sqrt(252)) if len(lr) >= 19 else np.nan
    px = ADJ[i:i + 21, j]
    runmax = np.maximum.accumulate(px)
    mdd = float(np.min(px / runmax - 1)) if np.all(np.isfinite(px)) else np.nan
    return fv, mdd

from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.preprocessing import StandardScaler

def risk_refits(grid_dates, predict_dates):
    """Walk-forward refits of the #25 risk models. For each prediction
    date d: training pairs = (g, j) for grid dates g with g + 20 <= d and
    finite forward labels; features median-imputed + scaled on the
    training pairs only (the #25 protocol); ridge vol (clip [0.05, 2.0]
    per #25), ridge MDD, logistic P(MDD < -0.15). Returns dict of (P, N)
    arrays aligned to predict_dates: pred_vol, pred_mdd, p_mdd15, n_train."""
    out = {"pred_vol": np.full((len(predict_dates), N), np.nan),
           "pred_mdd": np.full((len(predict_dates), N), np.nan),
           "p_mdd15": np.full((len(predict_dates), N), np.nan),
           "n_train": np.zeros(len(predict_dates), dtype=int)}
    # precompute labels on the union grid
    lab = {}
    for g in grid_dates:
        if g + 20 > T - 1:
            continue
        fv = np.full(N, np.nan); md = np.full(N, np.nan)
        for j in range(N):
            fv[j], md[j] = forward_risk_labels(g, j)
        lab[g] = (fv, md)
    for pi, d in enumerate(predict_dates):
        pairs = [g for g in grid_dates if g in lab and g + 20 <= d]
        if not pairs:
            continue
        Xtr_list, yv, ym = [], [], []
        for g in pairs:
            fv, md = lab[g]
            ok = np.isfinite(fv) & np.isfinite(md)
            if ok.sum() == 0:
                continue
            Xtr_list.append(RISK_X[g][ok])
            yv.append(fv[ok]); ym.append(md[ok])
        if not Xtr_list:
            continue
        Xtr = np.vstack(Xtr_list); yv = np.concatenate(yv); ym = np.concatenate(ym)
        out["n_train"][pi] = len(yv)
        if len(yv) < 30:
            continue
        med = np.nanmedian(Xtr, axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        Xtr_i = np.where(np.isfinite(Xtr), Xtr, med)
        sc = StandardScaler().fit(Xtr_i)
        Xtr_s = sc.transform(Xtr_i)
        Xd = RISK_X[d]
        Xd_i = np.where(np.isfinite(Xd), Xd, med)
        Xd_s = sc.transform(Xd_i)
        m_vol = Ridge(alpha=1.0).fit(Xtr_s, yv)
        m_mdd = Ridge(alpha=1.0).fit(Xtr_s, ym)
        out["pred_vol"][pi] = np.clip(m_vol.predict(Xd_s), 0.05, 2.00)
        out["pred_mdd"][pi] = m_mdd.predict(Xd_s)
        ybin = (ym < -0.15).astype(int)
        if 0 < ybin.sum() < len(ybin):
            m_log = LogisticRegression(C=1.0, max_iter=1000).fit(Xtr_s, ybin)
            out["p_mdd15"][pi] = m_log.predict_proba(Xd_s)[:, 1]
    return out

# extended grids for refit training pairs (same anchors, extended back)
RESET_EXT = sorted(set(range(start_idx % 20, T, 20)) | set(RESETS))
WEEKLY_EXT = sorted(set(range(start_idx % 5, T, 5)) | set(WEEKLY))
print("refits: primary grid...", flush=True)
RISK_PRIMARY = risk_refits(RESET_EXT, RESETS)
print("refits: weekly grid...", flush=True)
RISK_WEEKLY = risk_refits(WEEKLY_EXT, WEEKLY)
print(f"refit train sizes: primary first/last "
      f"{RISK_PRIMARY['n_train'][0]}/{RISK_PRIMARY['n_train'][-1]}, "
      f"weekly {RISK_WEEKLY['n_train'][0]}/{RISK_WEEKLY['n_train'][-1]}", flush=True)

# trailing realized vols (Group 2, own standard definitions on LOGRET)
def _realized_vol(k):
    s = pd.DataFrame(LOGRET)
    return (s.rolling(k, min_periods=k).std(ddof=1) * np.sqrt(252)).values
RV20 = _realized_vol(20); RV60 = _realized_vol(60); RV252 = _realized_vol(252)
VOV = pd.DataFrame(RV20).rolling(60, min_periods=60).std(ddof=1).values

# ---------------- 4. price-structure panels (Group 3) -----------------------
with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
    MOM21 = _trail_ret(21); MOM63 = _trail_ret(63); MOM252 = _trail_ret(252)
    MOM12_1 = np.full_like(ADJ, np.nan)
    MOM12_1[252:] = ADJ[231:-21] / ADJ[:-252] - 1
_rs_qqq = np.full(T, np.nan); _rs_qqq[20:] = QQQ_ADJ[20:] / QQQ_ADJ[:-20] - 1
_rs_spy = np.full(T, np.nan); _rs_spy[20:] = SPY_ADJ[20:] / SPY_ADJ[:-20] - 1
with np.errstate(all="ignore", invalid="ignore"):
    RS_QQQ_20 = _trail_ret(20) - _rs_qqq[:, None]
    RS_SPY_20 = _trail_ret(20) - _rs_spy[:, None]
    HIGH252 = pd.DataFrame(HIGH_A).rolling(252, min_periods=60).max().values
    DIST_52WH = np.where(np.isfinite(HIGH252) & (HIGH252 > 0), CLOSE / HIGH252 - 1, np.nan)
    DIST_ABOVE_200 = np.where(np.isfinite(SMA200_A) & (SMA200_A > 0), ADJ / SMA200_A - 1, np.nan)
    SMA50_A = sma(ADJ, 50)
    ALIGN_50_200 = np.where(np.isfinite(SMA200_A) & (SMA200_A > 0),
                            (SMA50_A - SMA200_A) / SMA200_A, np.nan)

def _slope(x, n=5):
    out = np.full_like(x, np.nan, dtype=float)
    with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
        out[n:] = (x[n:] - x[:-n]) / np.abs(x[:-n])
    return out
EMA_SLOPE_21 = _slope(E21); EMA_SLOPE_50 = _slope(E50)

# higher-high + higher-low day count over trailing 60 sessions
_hh = np.zeros((T, N)); _hl = np.zeros((T, N))
with np.errstate(all="ignore", invalid="ignore"):
    _hh[1:] = (HIGH_A[1:] > HIGH_A[:-1]) & np.isfinite(HIGH_A[1:]) & np.isfinite(HIGH_A[:-1])
    _hl[1:] = (LOW_A[1:] > LOW_A[:-1]) & np.isfinite(LOW_A[1:]) & np.isfinite(LOW_A[:-1])
HHHL60 = pd.DataFrame(_hh + _hl).rolling(60, min_periods=60).sum().values

with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
    DIST_EMA21_ATR = np.where(np.isfinite(ATR14) & (ATR14 > 0), (CLOSE - E21) / ATR14, np.nan)
BANDP = ns["BAND"]  # band_position = Bollinger %B (harness panel)

def _rsi(close_mat, n=14):
    d = np.full_like(close_mat, np.nan)
    d[1:] = close_mat[1:] - close_mat[:-1]
    up = pd.DataFrame(np.where(d > 0, d, 0.0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean().values
    dn = pd.DataFrame(np.where(d < 0, -d, 0.0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean().values
    with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
        rs = np.where(dn > 0, up / dn, np.nan)
        rsi = 100 - 100 / (1 + rs)
    return np.where((dn == 0) & (up > 0), 100.0, rsi)
RSI14 = _rsi(ADJ)

# ---------------- 5. zones/trendlines, point-in-time (Group 3 levels) ------
PIVOT_WINDOW = 5; CLUSTER_ATR_FRAC = 0.5; MAJOR_GAP = 20; TRAIL_BARS = 252
_raw = {}
def _load_raw(t):
    if t in _raw:
        return _raw[t]
    try:
        df = pd.read_csv(f"{FILES}/data/prices/{t}.csv")
    except FileNotFoundError:
        _raw[t] = None; return None
    dates = [datetime.date.fromisoformat(x) for x in df["Date"]]
    _raw[t] = (dates, df["High"].to_numpy(float), df["Low"].to_numpy(float),
               df["Close"].to_numpy(float))
    return _raw[t]

def _atr14_win(highs, lows, closes):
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

def _cluster(points, width):
    clusters = []
    for idx, price in points:
        placed = False
        for c in clusters:
            if abs(price - c["seed"]) <= width:
                c["lo"] = min(c["lo"], price); c["hi"] = max(c["hi"], price)
                placed = True; break
        if not placed:
            clusters.append({"seed": price, "lo": price, "hi": price})
    return clusters

def _major(points):
    kept = []
    for idx, price in reversed(points):
        if not kept or kept[-1][0] - idx >= MAJOR_GAP:
            kept.append((idx, price))
    return list(reversed(kept))

def zt_distances(ticker, date_iso):
    """(dist_desc_tl_atr, dist_support_atr, dist_resistance_atr) at a date,
    point-in-time, builder method (test #38). Descending trendline counts
    only while ACTIVE: a daily close above the line after its second
    anchor breaks it (the live system's active/broken convention)."""
    raw = _load_raw(ticker)
    if raw is None:
        return (np.nan, np.nan, np.nan)
    dates, H, L, C = raw
    rd = datetime.date.fromisoformat(date_iso)
    tbar = -1
    for i, d in enumerate(dates):
        if d <= rd:
            tbar = i
        else:
            break
    if tbar < 0 or tbar + 1 < 35:
        return (np.nan, np.nan, np.nan)
    w0 = max(0, tbar - TRAIL_BARS + 1)
    Hh, Ll, Cc = H[w0:tbar + 1], L[w0:tbar + 1], C[w0:tbar + 1]
    dts = dates[w0:tbar + 1]
    atr = _atr14_win(Hh, Ll, Cc)
    if atr is None or atr <= 0:
        return (np.nan, np.nan, np.nan)
    close = Cc[-1]
    highs, lows = _swing_points(Hh, Ll)
    # descending trendline through last two major swing highs
    dist_tl = np.nan
    mh = _major(highs)
    if len(mh) >= 2 and mh[-1][1] < mh[-2][1]:
        (i1, p1), (i2, p2) = mh[-2], mh[-1]
        days = (dts[i2] - dts[i1]).days or 1
        slope = (p2 - p1) / days
        broken = False
        for k in range(i2 + 1, len(Cc)):
            lv = p2 + slope * (dts[k] - dts[i2]).days
            if Cc[k] > lv:
                broken = True; break
        if not broken:
            tl_val = p2 + slope * (rd - dts[i2]).days
            dist_tl = (tl_val - close) / atr
    # zones
    sup = _cluster(lows, CLUSTER_ATR_FRAC * atr)
    res = _cluster(highs, CLUSTER_ATR_FRAC * atr)
    dist_sup = np.nan; dist_res = np.nan
    for z in sup:
        if z["lo"] <= close <= z["hi"]:
            dist_sup = 0.0; break
    if np.isnan(dist_sup):
        below = [z for z in sup if z["hi"] < close]
        if below:
            nearest = max(below, key=lambda z: z["hi"])
            dist_sup = (close - nearest["hi"]) / atr
    for z in res:
        if z["lo"] <= close <= z["hi"]:
            dist_res = 0.0; break
    if np.isnan(dist_res):
        above = [z for z in res if z["lo"] > close]
        if above:
            nearest = min(above, key=lambda z: z["lo"])
            dist_res = (nearest["lo"] - close) / atr
    return (dist_tl, dist_sup, dist_res)

ZT_CACHE = {}
def zt_for(date_idx_list):
    """Returns dict of (len(dates), N) arrays for the three distances."""
    m = len(date_idx_list)
    out = {k: np.full((m, N), np.nan) for k in ("tl", "sup", "res")}
    for pi, i in enumerate(date_idx_list):
        d_iso = str(cal[i].date())
        for j, t in enumerate(UNIVERSE):
            key = (t, d_iso)
            if key not in ZT_CACHE:
                ZT_CACHE[key] = zt_distances(t, d_iso)
            out["tl"][pi, j], out["sup"][pi, j], out["res"][pi, j] = ZT_CACHE[key]
    return out
print("zones/trendlines: primary grid...", flush=True)
ZT_P = zt_for(RESETS)
print("zones/trendlines: weekly grid...", flush=True)
ZT_W = zt_for(WEEKLY)

# ---------------- 6. Group 4: EDGAR fundamentals + valuation ----------------
EDGAR_DIR = f"{FILES}/data/edgar"

def _concept_points(t, tax, concept):
    """Copied from test #31: sorted [(filed, value)] for periodic forms."""
    try:
        raw = json.load(open(f"{EDGAR_DIR}/{t}.json"))
    except Exception:
        return []
    node = raw.get("facts", {}).get(tax, {}).get(concept, {})
    pts = []
    for unit, entries in node.get("units", {}).items():
        for e in entries:
            if e.get("form") in beg.PERIODIC_FORMS:
                try:
                    pts.append((pd.Timestamp(e["filed"]), float(e["val"])))
                except Exception:
                    pass
    pts.sort()
    out = []
    for d, v in pts:
        if out and out[-1][0] == d:
            out[-1] = (d, v)
        else:
            out.append((d, v))
    return out

def _first_series(t, cands_us, cands_ifrs):
    for tax, cands in (("us-gaap", cands_us), ("ifrs-full", cands_ifrs)):
        for c in cands:
            pts = _concept_points(t, tax, c)
            if pts:
                return pts
    return []

def _pit_panel_from_points(all_pts):
    """all_pts: list per ticker of [(filed, value)] -> (T, N) forward-filled
    by filed date."""
    panel = np.full((T, N), np.nan)
    for j in range(N):
        pts = all_pts[j]
        if not pts:
            continue
        dts = [d for d, _ in pts]; vals = [v for _, v in pts]
        for i, dt in enumerate(cal):
            k = latest_idx(dts, dt)
            if k >= 0:
                panel[i, j] = vals[k]
    return panel

LT_CANDS = ["LongTermDebtAndCapitalLeaseObligations", "LongTermDebt", "LongTermDebtNoncurrent"]
ST_CANDS = ["ShortTermBorrowings", "DebtCurrent", "OtherShortTermBorrowings"]
_debt_pts = []
for t in UNIVERSE:
    lt = _first_series(t, LT_CANDS, ["Borrowings", "LongTermBorrowings"])
    st = _first_series(t, ST_CANDS, ["ShortTermBorrowings"])
    _debt_pts.append((lt, st))
DEBT = np.full((T, N), np.nan)
for j in range(N):
    lt, st = _debt_pts[j]
    for i, dt in enumerate(cal):
        v = 0.0; ok = False
        for pts in (lt, st):
            if pts:
                dts = [d for d, _ in pts]; vals = [v2 for _, v2 in pts]
                k = latest_idx(dts, dt)
                if k >= 0:
                    v += vals[k]; ok = True
        if ok:
            DEBT[i, j] = v
CASH = _pit_panel_from_points([
    _first_series(t, ["CashAndCashEquivalentsAtCarryingValue"], ["CashAndCashEquivalents"])
    for t in UNIVERSE])
RPO = _pit_panel_from_points([
    _first_series(t, ["RevenueRemainingPerformanceObligation"], []) for t in UNIVERSE])
print(f"debt finite {np.isfinite(DEBT).mean():.3f} | cash {np.isfinite(CASH).mean():.3f} | "
      f"rpo {np.isfinite(RPO).mean():.3f}", flush=True)

def _quarterly_flows(t, cands_us, cands_ifrs):
    """Quarterly flow series {end, val, filed} with FY-derived Q4, mirroring
    build_quarters' construction (merge candidate concepts, earliest wins)."""
    series = None
    for tax, cands in (("us-gaap", cands_us), ("ifrs-full", cands_ifrs)):
        try:
            raw = json.load(open(f"{EDGAR_DIR}/{t}.json"))
        except Exception:
            return []
        facts = raw.get("facts", {})
        parts = [beg.concept_series(facts, tax, c)[0] for c in cands]
        merged = beg.merge_series(parts)
        if merged:
            series = merged
            break
    if not series:
        return []
    qs, fys = beg.split_series(series)
    q_by_end = {d["end"]: d for d in qs}
    out = list(qs)
    for fy in fys:
        end = fy["end"]
        if end in q_by_end:
            continue
        prior = sorted([d for d in qs if d["end"] < end and d["end"] > end - pd.Timedelta(days=400)],
                       key=lambda d: d["end"])[-3:]
        if len(prior) == 3:
            out.append({"end": end, "val": fy["val"] - sum(p["val"] for p in prior),
                        "filed": fy["filed"], "form": fy["form"]})
    out.sort(key=lambda d: d["end"])
    return out

def _ttm_panel(quarters_by_ticker):
    """(T, N): sum of the last 4 quarters known (by filed date) at each
    session; NaN unless 4 consecutive quarters are on file."""
    panel = np.full((T, N), np.nan)
    for j in range(N):
        qs = quarters_by_ticker[j]
        if len(qs) < 4:
            continue
        filed = [q["filed"] for q in qs]
        vals = np.array([q["val"] for q in qs], dtype=float)
        for i, dt in enumerate(cal):
            k = latest_idx(filed, dt)
            if k >= 3 and np.all(np.isfinite(vals[k - 3:k + 1])):
                panel[i, j] = float(np.sum(vals[k - 3:k + 1]))
    return panel

CAPEX_Q = [_quarterly_flows(t, ["PaymentsToAcquirePropertyPlantAndEquipment",
                                "PaymentsToAcquireProductiveAssets",
                                "PaymentsToAcquireOtherPropertyPlantAndEquipment"],
                            ["PurchaseOfPropertyPlantAndEquipment",
                             "PaymentsToAcquirePropertyPlantAndEquipment"]) for t in UNIVERSE]
OI_Q = [_quarterly_flows(t, ["OperatingIncomeLoss"],
                         ["OperatingIncomeLoss", "ProfitLossFromOperatingActivities"]) for t in UNIVERSE]
DA_Q = [_quarterly_flows(t, ["DepreciationDepletionAndAmortization",
                             "DepreciationAmortizationAndAccretion", "Depreciation"],
                         ["DepreciationAndAmortisation", "DepreciationAmortisationAndAccretion",
                          "DepreciationDepletionAndAmortization"]) for t in UNIVERSE]
CAPEX_TTM = _ttm_panel(CAPEX_Q)
# EBITDA TTM: OI + D&A joined on quarter end (filed = later of the two)
EB_Q = []
for j in range(N):
    oi = {q["end"]: q for q in OI_Q[j]}; da = {q["end"]: q for q in DA_Q[j]}
    joined = []
    for end in sorted(set(oi) & set(da)):
        joined.append({"end": end, "val": oi[end]["val"] + da[end]["val"],
                       "filed": max(oi[end]["filed"], da[end]["filed"]), "form": "joined"})
    EB_Q.append(joined)
EBITDA_TTM = _ttm_panel(EB_Q)
# TTM net income (for trailing P/E), from QUARTERS (test #31 construction)
TTM_NI = np.full((T, N), np.nan)
for j, t in enumerate(UNIVERSE):
    qs = QUARTERS[t]
    if not qs:
        continue
    filed = [q["filed"] for q in qs]
    nis = np.array([q["ni"] if q["ni"] is not None else np.nan for q in qs], dtype=float)
    for i, dt in enumerate(cal):
        k = latest_idx(filed, dt)
        if k >= 3 and np.all(np.isfinite(nis[k - 3:k + 1])):
            TTM_NI[i, j] = float(np.sum(nis[k - 3:k + 1]))
print(f"capex_ttm finite {np.isfinite(CAPEX_TTM).mean():.3f} | ebitda_ttm "
      f"{np.isfinite(EBITDA_TTM).mean():.3f} | ttm_ni {np.isfinite(TTM_NI).mean():.3f}", flush=True)

# gross-margin change over 4 quarters (from QUARTERS, PIT)
GM_CHG = np.full((T, N), np.nan)
for j, t in enumerate(UNIVERSE):
    qs = QUARTERS[t]
    if len(qs) < 5:
        continue
    filed = [q["filed"] for q in qs]
    gms = np.array([(q["gp"] / q["rev"]) if (q["gp"] is not None and q["rev"]) else np.nan
                    for q in qs], dtype=float)
    for i, dt in enumerate(cal):
        k = latest_idx(filed, dt)
        if k >= 4 and np.isfinite(gms[k]) and np.isfinite(gms[k - 4]):
            GM_CHG[i, j] = gms[k] - gms[k - 4]
# share-count change YoY (dilution), by filed date from SHARES points
SHARE_CHG = np.full((T, N), np.nan)
for j, t in enumerate(UNIVERSE):
    sh = SHARES[t]
    if not sh:
        continue
    dts = [d for d, _ in sh]; vals = [v for _, v in sh]
    for i, dt in enumerate(cal):
        k = latest_idx(dts, dt)
        if k < 0:
            continue
        target = dt - pd.Timedelta(days=365)
        k2 = latest_idx(dts, target)
        if k2 >= 0 and vals[k2] > 0:
            SHARE_CHG[i, j] = vals[k] / vals[k2] - 1.0
# RPO growth (latest vs the value in force ~4 quarters earlier, by end lag:
# panel value now vs panel value 252 sessions ago — RPO panel is filed-date
# PIT, so both readings were public at their dates)
with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
    RPO_GROWTH = np.full((T, N), np.nan)
    RPO_GROWTH[252:] = np.where((RPO[:-252] > 0) & np.isfinite(RPO[252:]),
                                RPO[252:] / np.where(RPO[:-252] > 0, RPO[:-252], np.nan) - 1, np.nan)
    NETDEBT = DEBT - CASH
    ND_RATIO = np.where(TTM_REV > 0, NETDEBT / np.where(TTM_REV > 0, TTM_REV, np.nan), np.nan)
    NETDEBT_CHG = np.full((T, N), np.nan)
    NETDEBT_CHG[252:] = ND_RATIO[252:] - ND_RATIO[:-252]
    CAPEX_INT = np.where(TTM_REV > 0, CAPEX_TTM / np.where(TTM_REV > 0, TTM_REV, np.nan), np.nan)

# valuation multiples (raw ratios; EV per test #31: missing debt/cash -> 0)
with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
    EV = CAP + np.nan_to_num(DEBT, nan=0.0) - np.nan_to_num(CASH, nan=0.0)
    M_PS = np.where(TTM_REV > 0, CAP / np.where(TTM_REV > 0, TTM_REV, np.nan), np.nan)
    M_EVS = np.where((TTM_REV > 0) & (EV > 0), EV / np.where(TTM_REV > 0, TTM_REV, np.nan), np.nan)
    M_EBITDA = np.where((EBITDA_TTM > 0) & (EV > 0),
                        EV / np.where(EBITDA_TTM > 0, EBITDA_TTM, np.nan), np.nan)
    M_PE = np.where(TTM_NI > 0, CAP / np.where(TTM_NI > 0, TTM_NI, np.nan), np.nan)

# EV/ARR for neoclouds: last ARR figure stated in each scored release text
NEOCLOUD = ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"]
ARR_PATTERNS = [
    re.compile(r"ARR[^$]{0,60}\$\s*([\d,]+(?:\.\d+)?)\s*(billion|million|B\b|M\b)", re.I),
    re.compile(r"\$\s*([\d,]+(?:\.\d+)?)\s*(billion|million)\s+(?:of\s+)?(?:annual(?:ized|ised)?\s+)?(?:recurring revenue|run-rate revenue|ARR)", re.I),
    re.compile(r"annual(?:ized|ised)? recurring revenue[^$]{0,40}\$\s*([\d,]+(?:\.\d+)?)\s*(billion|million)", re.I),
]
def _extract_arr(text):
    best = None
    for pat in ARR_PATTERNS:
        for m in pat.finditer(text or ""):
            try:
                v = float(m.group(1).replace(",", ""))
            except Exception:
                continue
            unit = m.group(2).lower()
            v_usd = v * (1e9 if unit.startswith("b") else 1e6)
            if 1e7 < v_usd < 1e12:
                best = v_usd  # last stated figure in the release wins
    return best
ARR_PANEL = np.full((T, N), np.nan)
arr_coverage = {}
for t in NEOCLOUD:
    j = uix[t]
    try:
        doc = json.load(open(f"{FILES}/tone_layer/{t}_releases.json"))
        rels = doc["releases"]
    except Exception:
        rels = []
    pts = []
    for r in rels:
        if not r.get("text"):
            continue
        v = _extract_arr(r["text"])
        if v:
            pts.append((pd.Timestamp(r["reaction_date"]), v))
    pts.sort()
    arr_coverage[t] = len(pts)
    if pts:
        dts = [d for d, _ in pts]; vals = [v for _, v in pts]
        for i, dt in enumerate(cal):
            k = latest_idx(dts, dt)
            if k >= 0:
                ARR_PANEL[i, j] = vals[k]
with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
    M_EVARR = np.where((ARR_PANEL > 0) & (EV > 0), EV / np.where(ARR_PANEL > 0, ARR_PANEL, np.nan), np.nan)
print(f"EV/ARR: extracted ARR points per name {arr_coverage} | multiple finite "
      f"{np.isfinite(M_EVARR).mean():.3f}", flush=True)

PEER_GROUPS = {
    "neocloud": ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"],
    "semis": ["NVDA", "AMD", "AVGO", "MU", "WDC", "STX", "SNDK", "TSM", "ASML", "LRCX", "AMAT", "KLAC"],
    "software": ["MSFT", "GOOGL", "META", "AAPL", "ORCL", "PLTR", "SNPS", "CDNS", "ARM", "ANET", "CLS", "CRDO", "COHR"],
    "energy": ["XOM", "CVX", "COP", "EOG", "SLB", "XLE"],
    "defensives": ["JNJ", "UNH", "LLY", "PG", "KO", "WMT", "COST", "HD", "SCHD"],
    "industrials": ["JPM", "GE", "CAT", "NEE", "LIN", "ETN"],
}
SUBSECTOR = {}
for g, members in PEER_GROUPS.items():
    for t in members:
        SUBSECTOR[t] = g

def _mult_features(mult, dates_idx):
    """For a multiple panel: (within-subsector percentile rank, 60-session
    log change, log distance from own trailing-2y median) at given dates."""
    m = len(dates_idx)
    rank = np.full((m, N), np.nan); chg = np.full((m, N), np.nan); dev = np.full((m, N), np.nan)
    logm = np.where(mult > 0, np.log(np.where(mult > 0, mult, np.nan)), np.nan)
    for pi, i in enumerate(dates_idx):
        for g, members in PEER_GROUPS.items():
            idxs = [uix[t] for t in members if t in uix]
            vals = mult[i, idxs]
            ok = np.isfinite(vals)
            if ok.sum() >= 3:
                r = percentile_rank(vals[ok][None, :])[0]
                for pos, j in enumerate(np.array(idxs)[ok]):
                    rank[pi, j] = r[pos]
        if i >= 60:
            with np.errstate(all="ignore", invalid="ignore"):
                chg[pi] = logm[i] - logm[i - 60]
        lo = max(0, i - 503)
        window = logm[lo:i + 1]
        with np.errstate(all="ignore", invalid="ignore"):
            med = np.nanmedian(np.where(np.isfinite(window), window, np.nan), axis=0) \
                if np.isfinite(window).sum() >= 60 else np.full(N, np.nan)
            cnt = np.isfinite(window).sum(axis=0)
            med = np.where(cnt >= 60, med, np.nan)
            dev[pi] = logm[i] - med
    return rank, chg, dev

# ---------------- 7. regime (Group 5), events, liquidity, labels -----------
vix = pd.read_csv(f"{FILES}/data/vix_close.csv")
vix = vix.assign(date=pd.to_datetime(vix["Date"])).set_index("date")["VIX_close"]
VIX_LVL = vix.reindex(cal).ffill().values.astype(float)
VIX_CHG5 = np.full(T, np.nan); VIX_CHG5[5:] = VIX_LVL[5:] - VIX_LVL[:-5]
try:
    dgs = pd.read_csv("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10")
    dgs.columns = ["DATE", "DGS10"]
    dgs["DATE"] = pd.to_datetime(dgs["DATE"])
    dgs.to_csv(f"{FILES}/data/dgs10.csv", index=False)
except Exception as e:
    print(f"DGS10 fetch failed ({e}); using cache", flush=True)
    dgs = pd.read_csv(f"{FILES}/data/dgs10.csv", parse_dates=["DATE"])
DGS = dgs.set_index("DATE")["DGS10"]
TENY = DGS.reindex(cal).ffill().values.astype(float)
TENY_CHG5 = np.full(T, np.nan); TENY_CHG5[5:] = TENY[5:] - TENY[:-5]
with np.errstate(all="ignore", invalid="ignore"):
    QQQ_DIST200 = np.where(np.isfinite(QQQ_SMA200) & (QQQ_SMA200 > 0),
                           QQQ_ADJ / QQQ_SMA200 - 1, np.nan)
BREADTH = np.nanmean((CLOSE > E50).astype(float), axis=1)
REGIME = {"qqq_dist_200d": QQQ_DIST200, "vix_level": VIX_LVL, "vix_change_5d": VIX_CHG5,
          "breadth_above_ema50": BREADTH, "teny_change_5d": TENY_CHG5}

# earnings-event features (from the tone layer's event sessions)
EARN_SINCE = np.full((T, N), np.nan); EARN_GAP = np.full((T, N), np.nan)
EARN_DRIFT = np.full((T, N), np.nan); EARN_TO_NEXT = np.full((T, N), np.nan)
for j, t in enumerate(UNIVERSE):
    evs = EVENT_IDX[t]
    if not evs:
        continue
    ev_arr = np.array(evs)
    for i in range(T):
        k = int(np.searchsorted(ev_arr, i, side="right")) - 1
        if k < 0:
            continue
        e = ev_arr[k]
        EARN_SINCE[i, j] = i - e
        if e >= 1 and np.isfinite(ADJ[e, j]) and np.isfinite(ADJ[e - 1, j]) and ADJ[e - 1, j] > 0:
            EARN_GAP[i, j] = ADJ[e, j] / ADJ[e - 1, j] - 1
        if np.isfinite(ADJ[e, j]) and np.isfinite(ADJ[i, j]) and ADJ[e, j] > 0:
            EARN_DRIFT[i, j] = ADJ[i, j] / ADJ[e, j] - 1
        if k >= 1:
            gaps = np.diff(ev_arr[:k + 1])
            med_gap = float(np.median(gaps))
            EARN_TO_NEXT[i, j] = max(0.0, e + med_gap - i)

# has_current_filing: a periodic filing (QUARTERS filed dates) within 140d
HAS_FILING = np.zeros((T, N))
for j, t in enumerate(UNIVERSE):
    qs = QUARTERS[t]
    if not qs:
        continue
    filed = sorted(q["filed"] for q in qs)
    for i, dt in enumerate(cal):
        k = latest_idx(filed, dt)
        if k >= 0 and (dt - filed[k]).days <= 140:
            HAS_FILING[i, j] = 1.0

# liquidity (Group 7): 20d average dollar volume + trend
DVOL = VOL * CLOSE
ADV20 = pd.DataFrame(DVOL).rolling(20, min_periods=20).mean().values
ADV60 = pd.DataFrame(DVOL).rolling(60, min_periods=60).mean().values
with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
    DVOL_TREND = np.where((ADV20 > 0) & (ADV60 > 0), np.log(ADV20 / ADV60), np.nan)

# sub-sector relative strength + basket breadth (Group 7)
def _group_rs(k):
    ret = _trail_ret(k)
    out = np.full((T, N), np.nan)
    for g, members in PEER_GROUPS.items():
        idxs = [uix[t] for t in members if t in uix]
        basket = np.nanmean(ret[:, idxs], axis=1)
        for j in idxs:
            out[:, j] = ret[:, j] - basket
    return out
SUBRS20 = _group_rs(20); SUBRS63 = _group_rs(63)
BASKET_BREADTH = np.full((T, N), np.nan)
for g, members in PEER_GROUPS.items():
    idxs = [uix[t] for t in members if t in uix]
    b = np.nanmean((CLOSE[:, idxs] > E50[:, idxs]).astype(float), axis=1)
    for j in idxs:
        BASKET_BREADTH[:, j] = b

# labels (exactly as test #38 / registration)
def fwd_excess(i, h):
    with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
        if i + h > T - 1:
            return np.full(N, np.nan)
        r = ADJ[i + h] / ADJ[i] - 1
        rs = SPY_ADJ[i + h] / SPY_ADJ[i] - 1
        return r - rs

# Group 7 harvest merge (short interest + Form 4), if the harvest landed
G7 = {"primary": {}, "weekly": {}}
_si_path = f"{FILES}/group7_short_interest.csv"
_f4_path = f"{FILES}/group7_form4_txns.csv"
if os.path.exists(_si_path):
    si = pd.read_csv(_si_path, parse_dates=["settlement_date", "publication_date"])
    def si_features(grid):
        m = len(grid)
        out = {k: np.full((m, N), np.nan) for k in
               ("si_change", "si_days_to_cover", "si_level")}
        for j, t in enumerate(UNIVERSE):
            sub = si[si["ticker"] == t].sort_values("publication_date")
            if sub.empty:
                continue
            pub = list(sub["publication_date"]); sh = list(sub["short_shares"])
            dtc = list(sub["days_to_cover"]) if "days_to_cover" in sub else [np.nan] * len(sub)
            for pi, i in enumerate(grid):
                k = latest_idx(pub, cal[i])
                if k < 0:
                    continue
                out["si_level"][pi, j] = sh[k]
                out["si_days_to_cover"][pi, j] = dtc[k]
                if k >= 1 and sh[k - 1] > 0:
                    out["si_change"][pi, j] = sh[k] / sh[k - 1] - 1
        return out
    for arm, grid in (("primary", RESETS), ("weekly", WEEKLY)):
        G7[arm].update(si_features(grid))
    print("Group 7 short interest merged", flush=True)
else:
    print("Group 7 short-interest file absent — SI features omitted", flush=True)
if os.path.exists(_f4_path):
    f4 = pd.read_csv(_f4_path, parse_dates=["filed_date", "transaction_date"])
    F4_COVERED = sorted(f4["ticker"].unique())
    def f4_features(grid):
        m = len(grid)
        out = {k: np.full((m, N), np.nan) for k in
               ("ins_net_value", "ins_txn_count", "ins_buyers", "ins_cluster")}
        for j, t in enumerate(UNIVERSE):
            if t not in F4_COVERED:
                continue  # not harvested -> NaN, never fabricated zeros
            sub = f4[f4["ticker"] == t]
            for pi, i in enumerate(grid):
                lo = cal[i] - pd.Timedelta(days=90)
                w = sub[(sub["filed_date"] > lo) & (sub["filed_date"] <= cal[i])]
                if w.empty:
                    out["ins_net_value"][pi, j] = 0.0; out["ins_txn_count"][pi, j] = 0.0
                    out["ins_buyers"][pi, j] = 0.0; out["ins_cluster"][pi, j] = 0.0
                    continue
                buys = w[w["code"] == "P"]; sells = w[w["code"] == "S"]
                out["ins_net_value"][pi, j] = float(buys["value"].sum() - sells["value"].sum())
                out["ins_txn_count"][pi, j] = float(len(w))
                nb = int(buys["insider"].nunique()) if len(buys) else 0
                out["ins_buyers"][pi, j] = float(nb)
                out["ins_cluster"][pi, j] = 1.0 if nb >= 3 else 0.0
        return out
    for arm, grid in (("primary", RESETS), ("weekly", WEEKLY)):
        G7[arm].update(f4_features(grid))
    print(f"Group 7 Form 4 merged (covered tickers: {F4_COVERED})", flush=True)
else:
    print("Group 7 Form 4 file absent — insider features omitted", flush=True)

# ---------------- 8. assembly ----------------------------------------------
SCORE_DISAGREE = np.full((T, N), np.nan)
_stack = np.stack([FUND_SCORE, TECH_SCORE, VALUE_SCORE, ROT_SCORE, SENT_SCORE], axis=2)
_fin = np.isfinite(_stack)
with np.errstate(all="ignore", invalid="ignore"):
    _mx = np.where(_fin, _stack, -np.inf).max(axis=2)
    _mn = np.where(_fin, _stack, np.inf).min(axis=2)
    SCORE_DISAGREE = np.where(_fin.sum(axis=2) >= 2, _mx - _mn, np.nan)

MULTS = {"evs": M_EVS, "ps": M_PS, "evebitda": M_EBITDA, "pe": M_PE, "evarr": M_EVARR}

def assemble(grid, risk, zt, arm):
    m = len(grid)
    mult_feats = {name: _mult_features(panel, grid) for name, panel in MULTS.items()}
    rows = []
    for pi, i in enumerate(grid):
        for j, t in enumerate(UNIVERSE):
            f = {}
            # Group 1 — desk outputs
            f["fund_score"] = FUND_SCORE[i, j]; f["tech_score"] = TECH_SCORE[i, j]
            f["value_score"] = VALUE_SCORE[i, j]; f["rot_score"] = ROT_SCORE[i, j]
            f["sent_score"] = SENT_SCORE[i, j]
            f["c5eq_conviction"] = C_C5EQ[i, j]
            f["vote_margin"] = V_C5EQ[i, j] - 2.0
            f["analyst_disagreement"] = SCORE_DISAGREE[i, j]
            f["grade_streak"] = GRADE_STREAK[i, j]
            f["tone_guidance"] = TONE_FIELDS["tone_guidance"][i, j]
            f["tone_demand"] = TONE_FIELDS["tone_demand"][i, j]
            f["tone_guidance_change"] = TONE_FIELDS["tone_guidance_change"][i, j]
            f["tone_pricing"] = TONE_FIELDS["tone_pricing"][i, j]
            f["tone_freshness"] = TONE_FRESH[i, j]
            # Group 2 — risk (walk-forward refits + realized vols)
            pv = risk["pred_vol"][pi, j]
            f["risk_pred_vol"] = pv
            f["risk_p_mdd15"] = risk["p_mdd15"][pi, j]
            f["risk_pred_vol_change"] = pv - RV20[i, j] if np.isfinite(pv) and np.isfinite(RV20[i, j]) else np.nan
            f["realized_vol_20"] = RV20[i, j]; f["realized_vol_60"] = RV60[i, j]
            f["realized_vol_252"] = RV252[i, j]; f["vol_of_vol"] = VOV[i, j]
            # Group 3 — price structure
            f["mom_21"] = MOM21[i, j]; f["mom_63"] = MOM63[i, j]; f["mom_252"] = MOM252[i, j]
            f["mom_12_1"] = MOM12_1[i, j]
            f["rs_vs_qqq_20"] = RS_QQQ_20[i, j]; f["rs_vs_spy_20"] = RS_SPY_20[i, j]
            f["dist_trendline_atr"] = zt["tl"][pi, j]
            f["dist_support_atr"] = zt["sup"][pi, j]
            f["dist_resistance_atr"] = zt["res"][pi, j]
            sr, rr = zt["sup"][pi, j], zt["res"][pi, j]
            f["room_ratio"] = (rr / sr) if (np.isfinite(sr) and np.isfinite(rr) and sr > 0) else np.nan
            f["dist_52w_high"] = DIST_52WH[i, j]
            f["dist_above_200d"] = DIST_ABOVE_200[i, j]
            f["align_50_200"] = ALIGN_50_200[i, j]
            f["ema_slope_21"] = EMA_SLOPE_21[i, j]; f["ema_slope_50"] = EMA_SLOPE_50[i, j]
            f["hh_hl_count_60"] = HHHL60[i, j]
            f["dist_ema21_atr"] = DIST_EMA21_ATR[i, j]
            f["bollinger_pctb"] = BANDP[i, j]
            f["rsi_14"] = RSI14[i, j]
            # Group 4 — fundamentals + valuation
            f["rev_yoy"] = FUND_LEGS["yoy"][i, j]; f["rev_qoq"] = FUND_LEGS["qoq"][i, j]
            f["rev_accel"] = FUND_LEGS["accel"][i, j]; f["gross_margin"] = FUND_LEGS["gm"][i, j]
            f["gm_change_4q"] = GM_CHG[i, j]
            f["netdebt_change"] = NETDEBT_CHG[i, j]
            f["share_change_yoy"] = SHARE_CHG[i, j]
            f["capex_intensity"] = CAPEX_INT[i, j]
            f["rpo_growth"] = RPO_GROWTH[i, j]
            for name in MULTS:
                rk, ch, dv = mult_feats[name]
                f[f"mult_{name}_rank"] = rk[pi, j]
                f[f"mult_{name}_chg60"] = ch[pi, j]
                f[f"mult_{name}_dev_med"] = dv[pi, j]
            f["sessions_since_earnings"] = EARN_SINCE[i, j]
            f["sessions_to_next_earnings_est"] = EARN_TO_NEXT[i, j]
            # Group 5 — regime (per-date, not rank-transformed downstream)
            for k2, panel_r in REGIME.items():
                f[f"regime_{k2}"] = panel_r[i]
            # Group 6 — missingness
            f["has_tone_flag"] = 1.0 if has_tone[i, j] else 0.0
            f["has_current_filing"] = HAS_FILING[i, j]
            # Group 7 — positioning / events
            f["earn_gap_last"] = EARN_GAP[i, j]
            f["earn_drift_since"] = EARN_DRIFT[i, j]
            f["subsector_rs_20"] = SUBRS20[i, j]; f["subsector_rs_63"] = SUBRS63[i, j]
            f["basket_breadth"] = BASKET_BREADTH[i, j]
            f["liquidity_adv20"] = ADV20[i, j]
            f["dollar_vol_trend"] = DVOL_TREND[i, j]
            for k2, arr in G7[arm].items():
                f[k2] = arr[pi, j]
            # labels
            lab20 = fwd_excess(i, 20)[j]
            lab5 = fwd_excess(i, 5)[j]
            row = {"date": str(cal[i].date()), "idx": i, "ticker": t,
                   "grade": GRADES[int(G_C5EQ[i, j])], "grade_ord": int(G_C5EQ[i, j]),
                   "votes": float(V_C5EQ[i, j]), "conviction": float(C_CTRL[i, j]),
                   "c5eq_conviction": float(C_C5EQ[i, j]),
                   "is_A": bool(G_C5EQ[i, j] >= ORD["A"]),
                   "subsector": SUBSECTOR.get(t, "ungrouped"),
                   "adv20": float(ADV20[i, j]) if np.isfinite(ADV20[i, j]) else np.nan,
                   "qqq_above_200": bool(QQQ_AB[i] > 0), "vix_level": float(VIX_LVL[i]),
                   "label_raw20": lab20,
                   "label_volscaled20": (lab20 / pv) if (np.isfinite(lab20) and np.isfinite(pv) and pv > 0) else np.nan,
                   "label_raw5": lab5,
                   "label_volscaled5": (lab5 / pv) if (np.isfinite(lab5) and np.isfinite(pv) and pv > 0) else np.nan,
                   "risk_n_train": int(risk["n_train"][pi])}
            row.update(f)
            rows.append(row)
    return pd.DataFrame(rows)

print("assembling primary features...", flush=True)
df_p = assemble(RESETS, RISK_PRIMARY, ZT_P, "primary")
df_p.to_csv(f"{FILES}/ranker_features_primary.csv", index=False)
print(f"primary: {df_p.shape}", flush=True)
print("assembling weekly features...", flush=True)
df_w = assemble(WEEKLY, RISK_WEEKLY, ZT_W, "weekly")
df_w.to_csv(f"{FILES}/ranker_features_weekly.csv", index=False)
print(f"weekly: {df_w.shape}", flush=True)

FEATS = [c for c in df_p.columns if c not in {
    "date", "idx", "ticker", "grade", "grade_ord", "votes", "conviction",
    "c5eq_conviction", "is_A", "subsector", "adv20", "qqq_above_200",
    "vix_level", "label_raw20", "label_volscaled20", "label_raw5",
    "label_volscaled5", "risk_n_train"}]
print(f"feature count: {len(FEATS)}")
cov = df_p[FEATS].notna().mean().sort_values()
print("lowest-coverage features (primary):")
print(cov.head(15).to_string())
json.dump({"features": FEATS,
           "primary_rows": int(len(df_p)), "weekly_rows": int(len(df_w)),
           "arr_coverage": arr_coverage},
          open(f"{FILES}/ranker_feature_meta.json", "w"), indent=1)
print("DONE", flush=True)
