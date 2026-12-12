#!/usr/bin/env python3
"""
Forward-fundamentals value test — register row #31. Paper only. No trades placed.
Does NOT change the paper trade (flat H3 keeps running on no-sentiment grades).

PRE-REGISTERED SPEC (fixed before running; see the .md header — nothing
below was changed after seeing results):
- QUESTION (Ani, 2026-11-08): IREN never grades A in our no-sentiment
  replication (B x3, C x49) while the repo graded it A/A+ in Jan 2026, and
  CRWV's three 2026 Buy signals all lost money (-37.3%, -20.0%, -30.7%).
  Get better signals for these names by evaluating price vs forward
  guidance/growth, forward PE, and relative value to peers — the fundamental
  part of the system.
- STEP 1 SOURCING (done first, in the .md): analyst forward PE and uniform
  company guidance are NOT sourceable point-in-time from any free source
  (yfinance info is as-of-today only, verified live; IREN guides ARR targets
  in its release, CRWV gives guidance on the earnings call, not in the
  filing). The repo itself says so in market/valuation.py: "Forward
  multiples would need analyst consensus estimates, which are not free here;
  the trailing multiple and the growth rate together are the honest
  substitute for 'cheap for what it grows'." Scoped to what IS sourceable:
  the repo's own v2-style growth-adjusted value — EV/Sales, P/S-to-growth,
  trailing P/E, each vs peer-group median — all PIT from cached EDGAR facts
  + prices.
- SIGNAL (forward-value analyst, REPLACING the value analyst at weight 1):
  inputs PIT from cached EDGAR facts + prices. EV = CAP + DEBT - CASH
  (DEBT = PIT latest-filed long-term + short-term debt, missing -> 0 per the
  repo; CASH = PIT latest-filed cash, missing -> 0). g = TTM revenue YoY
  rate, clipped [-0.9, 5.0] per the repo. Legs (each -relative_to_group(log
  multiple, peer groups), min 3 peers): (1) cheap_ev_sales = log(EV/TTM_REV);
  (2) cheap_for_growth = log P/S - log1p(clip(g)) — the repo's
  price_sales_growth, exactly; (3) cheap_earnings = log(CAP/TTM_NI) where
  TTM_NI > 0 (trailing P/E, the honest substitute for forward PE). Score =
  rank_blend of available legs (mean of percentile ranks of finite legs;
  NaN if none finite). Stances/conviction: the SAME opinion() machinery as
  every other analyst (top 30% bull / bottom 30% bear, persist 3, conviction
  sharpness 2) — pre-registered, no new conviction mapping (the #30 lesson).
- PEER GROUPS (fixed in advance): neocloud IREN,CRWV,NBIS,APLD,CIFR,WULF,
  CORZ; semis NVDA,AMD,AVGO,MU,WDC,STX,SNDK,TSM,ASML,LRCX,AMAT,KLAC;
  software/AI MSFT,GOOGL,META,AAPL,ORCL,PLTR,SNPS,CDNS,ARM,ANET,CLS,CRDO,
  COHR; energy XOM,CVX,COP,EOG,SLB,XLE; defensives JNJ,UNH,LLY,PG,KO,WMT,
  COST,HD,SCHD; industrials/financials/utilities JPM,GE,CAT,NEE,LIN,ETN; no
  group QQQ,SPY,VIXY (no forward-value score). Eligibility: a name gets a
  score iff it has a peer group AND >= 1 leg finite (pre-registered
  deviation from the repo's side-only eligibility; coverage reported).
- VARIANTS: F0 = flat H3 no-sentiment control (must reproduce +270.3%,
  Sharpe 1.60, maxDD -21.1%, H2 trade list exactly). F1 = forward-value H3
  (same 80/20, same resets, same costs), H2 equal weights (fundamental 1,
  technical 1, forward-value 1, rotation 0.5), veto on. Sentiment stays
  ABSENT — this test is about the value analyst only.
- VALIDATION BAR, in order: (1) IREN CHECK — does F1 grade IREN A at any
  reset (esp. Jan 2026)? Full IREN grade sequence F0 vs F1. (2) CRWV CHECK —
  does the CRWV per-name signal sequence improve under F1? Same per-trade
  math as #29. (3) GATE — standard decision gate (beat BOTH SPY and QQQ
  overall AND >= 2 of 3 sub-periods, maxDD no worse than SPY by > 5pp,
  Sharpe >= SPY; pass on test AND overall) AND without-top-trade
  sensitivity AND beat flat H3 on overall return (or improve maxDD by >=
  2pp without losing return). Only then a candidate. (4) ROBUSTNESS (only
  if F1 passes): stance fractions 0.25 / 0.35 — does the verdict survive?
- METHOD: window 2022-10-03-2026-11-06, 56-name universe (54 tradeable),
  $10k, 7.5 bps/side, 20-session resets anchored 2022-10-03, 80% SPY / 20%
  sleeve. CORRECTED evaluation (norm_curve from #29 — do NOT use the old
  evaluate()); report both corrected and as-published figures.
- SCOPE: backtest only. Do NOT touch the dashboard, paper trade,
  grades.json, grade_markers.json, or grade_actions_history.json.
"""
import sys, json, csv, bisect
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
COST = 0.00075
START_CAP = 10000.0

# ---------------- reuse #29's machinery exactly ----------------
# Exec sentiment-augmented-grades-test-2026-11-08.py up to (not including)
# its T0 control section (line 427). This rebuilds the grading-test panels
# and defines the corrected evaluation, grade_panel, run_grade,
# signal_outcomes, position_sequence, top_pick_at_resets, H2_W — identically
# to tests #29/#30. Nothing is re-derived here.
_s29path = f"{OUT}/sentiment-augmented-grades-test-2026-11-08.py"
_s29lines = open(_s29path).read().splitlines()
assert _s29lines[426].strip().startswith("# ================= T0 control"), \
    f"#29 T0 section moved: line 427 is {_s29lines[426][:60]!r}"
S29 = {"__name__": "sentiment_test_29_prefix"}
exec("\n".join(_s29lines[:426]), S29)
F_ST, F_CV = S29["F_ST"], S29["F_CV"]
T_ST, T_CV = S29["T_ST"], S29["T_CV"]
V_ST, V_CV = S29["V_ST"], S29["V_CV"]
R_ST, R_CV = S29["R_ST"], S29["R_CV"]
UNIVERSE = S29["UNIVERSE"]; TICKERS = S29["TICKERS"]
cal = S29["cal"]; T = S29["T"]; N = S29["N"]; uix = S29["uix"]
ADJ = S29["ADJ"]; SPY_ADJ = S29["SPY_ADJ"]
start_idx = S29["start_idx"]; cal_w = S29["cal_w"]; RESETS = S29["RESETS"]
RESET_LIST = sorted(RESETS)
ORD = S29["ORD"]; GRADES = S29["GRADES"]
grade_panel = S29["grade_panel"]; run_grade = S29["run_grade"]
attach_entry_grades = S29["attach_entry_grades"]; calibrate = S29["calibrate"]
grade_distribution = S29["grade_distribution"]
build_sentiment = S29["build_sentiment"]; grade_panel_sent = S29["grade_panel_sent"]
signal_outcomes = S29["signal_outcomes"]; position_sequence = S29["position_sequence"]
top_pick_at_resets = S29["top_pick_at_resets"]
_eval = S29["_eval"]; _sensitivity = S29["_sensitivity"]
slice_norm = S29["slice_norm"]; sub_stats = S29["sub_stats"]
H2_W = S29["H2_W"]
G = S29["G"]  # the grading-test namespace: raw panels + machinery
print("#29 machinery reused (exec prefix to line 426)", flush=True)

# Raw panels / machinery from the grading prefix.
CAP = G["CAP"]; TTM_REV = G["TTM_REV"]; QUARTERS = G["QUARTERS"]
SH_OUT = G["SH_OUT"]; PS = G["PS"]; CLOSE = G["CLOSE"]
percentile_rank = G["percentile_rank"]; rank_blend = G["rank_blend"]
relative_to_group = G["relative_to_group"]; opinion = G["opinion"]
stances_from_ranks = G["stances_from_ranks"]; persist = G["persist"]
conviction_from_ranks = G["conviction_from_ranks"]; latest_idx = G["latest_idx"]
beg = G["beg"]; EDGAR = G["EDGAR"]

# ---------------- peer groups (pre-registered) ----------------
PEER_GROUPS = {
    "neocloud": ["IREN", "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ"],
    "semis": ["NVDA", "AMD", "AVGO", "MU", "WDC", "STX", "SNDK", "TSM", "ASML", "LRCX", "AMAT", "KLAC"],
    "software": ["MSFT", "GOOGL", "META", "AAPL", "ORCL", "PLTR", "SNPS", "CDNS", "ARM", "ANET", "CLS", "CRDO", "COHR"],
    "energy": ["XOM", "CVX", "COP", "EOG", "SLB", "XLE"],
    "defensives": ["JNJ", "UNH", "LLY", "PG", "KO", "WMT", "COST", "HD", "SCHD"],
    "industrials": ["JPM", "GE", "CAT", "NEE", "LIN", "ETN"],
}
GROUP_IDS = np.full(N, -1, dtype=int)
_group_names = sorted(PEER_GROUPS.keys())
for _gi, _gname in enumerate(_group_names):
    for _t in PEER_GROUPS[_gname]:
        if _t in uix:
            GROUP_IDS[uix[_t]] = _gi
assert set(t for v in PEER_GROUPS.values() for t in v) | {"QQQ", "SPY", "VIXY"} == set(TICKERS), \
    "peer groups + ungrouped != full ticker list"
print("peer groups:", {g: len(v) for g, v in PEER_GROUPS.items()},
      "| ungrouped (no FV score): QQQ, SPY, VIXY", flush=True)
GROUPS_T = np.broadcast_to(GROUP_IDS[None, :], (T, N))

# ---------------- PIT balance-sheet panels (debt, cash) ----------------
def _concept_points(t, tax, concept):
    """Sorted [(filed Timestamp, value)] for periodic forms, or []."""
    try:
        raw = json.load(open(f"{EDGAR}/{t}.json"))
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
    for d, v in pts:  # dedupe by filed date, keep last
        if out and out[-1][0] == d:
            out[-1] = (d, v)
        else:
            out.append((d, v))
    return out

LT_CANDS = ["LongTermDebtAndCapitalLeaseObligations", "LongTermDebt", "LongTermDebtNoncurrent"]
ST_CANDS = ["ShortTermBorrowings", "DebtCurrent", "OtherShortTermBorrowings"]

def _first_series(t, cands_us, cands_ifrs):
    for tax, cands in (("us-gaap", cands_us), ("ifrs-full", cands_ifrs)):
        for c in cands:
            pts = _concept_points(t, tax, c)
            if pts:
                return pts, f"{tax}:{c}"
    return [], None

def _build_bs_panel(kind):
    """kind: 'debt' (LT+ST) or 'cash'. Returns (T,N) PIT-forward-filled panel
    and a per-ticker diagnostic dict."""
    panel = np.full((T, N), np.nan)
    diag = {}
    for j, t in enumerate(UNIVERSE):
        if kind == "debt":
            lt, lt_src = _first_series(t, LT_CANDS, ["Borrowings", "LongTermBorrowings"])
            st, st_src = _first_series(t, ST_CANDS, ["ShortTermBorrowings"])
            if not lt and not st:
                diag[t] = {"lt": None, "st": None, "n_lt": 0, "n_st": 0}
                continue
            lt_d = [d for d, _ in lt]; lt_v = [v for _, v in lt]
            st_d = [d for d, _ in st]; st_v = [v for _, v in st]
            diag[t] = {"lt": lt_src, "st": st_src, "n_lt": len(lt),
                       "n_st": len(st),
                       "lt_first": str(lt[0][0].date()) if lt else None,
                       "lt_last": str(lt[-1][0].date()) if lt else None}
            for i, dt in enumerate(cal):
                v = 0.0; ok = False
                if lt:
                    k = latest_idx(lt_d, dt)
                    if k >= 0:
                        v += lt_v[k]; ok = True
                if st:
                    k = latest_idx(st_d, dt)
                    if k >= 0:
                        v += st_v[k]; ok = True
                if ok:
                    panel[i, j] = v
        else:  # cash
            pts, src = _first_series(t, ["CashAndCashEquivalentsAtCarryingValue"],
                                     ["CashAndCashEquivalents"])
            if not pts:
                diag[t] = {"src": None, "n": 0}
                continue
            dts = [d for d, _ in pts]; vals = [v for _, v in pts]
            diag[t] = {"src": src, "n": len(pts),
                       "first": str(pts[0][0].date()), "last": str(pts[-1][0].date())}
            for i, dt in enumerate(cal):
                k = latest_idx(dts, dt)
                if k >= 0:
                    panel[i, j] = vals[k]
    return panel, diag

DEBT, DEBT_DIAG = _build_bs_panel("debt")
CASH, CASH_DIAG = _build_bs_panel("cash")
print(f"debt panel: finite share {float(np.isfinite(DEBT).mean()):.3f} | "
      f"no debt series: {[t for t in UNIVERSE if DEBT_DIAG[t].get('n_lt', 0) == 0 and DEBT_DIAG[t].get('n_st', 0) == 0]}", flush=True)
print(f"cash panel: finite share {float(np.isfinite(CASH).mean()):.3f} | "
      f"no cash series: {[t for t in UNIVERSE if CASH_DIAG[t].get('n', 0) == 0]}", flush=True)
for _t in ("IREN", "CRWV"):
    print(f"  {_t} debt: {DEBT_DIAG[_t]} | cash: {CASH_DIAG[_t]}", flush=True)

# ---------------- TTM net income + TTM revenue YoY growth rate ----------------
TTM_NI = np.full((T, N), np.nan)
GROWTH = np.full((T, N), np.nan)  # TTM revenue YoY rate (not log)
for j, t in enumerate(UNIVERSE):
    qs = QUARTERS[t]
    if not qs:
        continue
    filed = [q["filed"] for q in qs]
    revs = np.array([q["rev"] for q in qs], dtype=float)
    nis = np.array([q["ni"] if q["ni"] is not None else np.nan for q in qs], dtype=float)
    for i, dt in enumerate(cal):
        k = latest_idx(filed, dt)
        if k < 0:
            continue
        if k >= 3 and np.all(np.isfinite(nis[k-3:k+1])):
            TTM_NI[i, j] = float(np.sum(nis[k-3:k+1]))
        if k >= 7:
            ttm_now = float(np.sum(revs[k-3:k+1]))
            ttm_ago = float(np.sum(revs[k-7:k-3]))
            if ttm_now > 0 and ttm_ago > 0:
                GROWTH[i, j] = ttm_now / ttm_ago - 1.0
print(f"TTM_NI finite share {float(np.isfinite(TTM_NI).mean()):.3f} | "
      f"growth finite share {float(np.isfinite(GROWTH).mean()):.3f}", flush=True)

# ---------------- forward-value legs + score + opinion ----------------
# EV = market cap + debt - cash (missing debt/cash -> 0, the repo's rule).
with np.errstate(all="ignore"):
    EV = CAP + np.nan_to_num(DEBT, nan=0.0) - np.nan_to_num(CASH, nan=0.0)
    EV_SALES = np.log(np.where((EV > 0) & (TTM_REV > 0),
                               EV / np.where(TTM_REV > 0, TTM_REV, np.nan), np.nan))
    G_CLIP = np.clip(GROWTH, -0.9, 5.0)
    PSG = PS - np.log1p(np.where(np.isfinite(GROWTH), G_CLIP, np.nan))
    PE = np.log(np.where(TTM_NI > 0, CAP / np.where(TTM_NI > 0, TTM_NI, np.nan), np.nan))

def cheapness_leg(multiple):
    """-relative_to_group(log multiple, peer groups); NaN where <3 peers."""
    return -relative_to_group(multiple, GROUPS_T)

LEG_EV = cheapness_leg(EV_SALES)
LEG_PSG = cheapness_leg(PSG)
LEG_PE = cheapness_leg(PE)
for _name, _leg in (("EV/Sales", LEG_EV), ("P/S-to-growth", LEG_PSG), ("P/E", LEG_PE)):
    print(f"leg {_name}: finite share {float(np.isfinite(_leg).mean()):.3f}", flush=True)

def rank_blend_available(*mats):
    """Mean of percentile ranks across legs with finite values; NaN if none.
    (The grading script's rank_blend propagates NaN; here a name with one
    finite leg still gets a score from that leg.)"""
    ranked = [percentile_rank(m) for m in mats]
    stacked = np.stack(ranked, axis=0)
    known = np.isfinite(stacked).sum(axis=0)
    with np.errstate(all="ignore"):
        out = np.where(known >= 1, np.nanmean(stacked, axis=0), np.nan)
    return out

FV_SCORE = rank_blend_available(LEG_EV, LEG_PSG, LEG_PE)
FV_SCORE = np.where(GROUP_IDS[None, :] >= 0, FV_SCORE, np.nan)
print(f"forward-value score: finite share {float(np.isfinite(FV_SCORE).mean()):.3f} "
      f"(current value analyst: 0.458)", flush=True)

def opinion_frac(scores, fraction):
    """Same opinion() machinery with a chosen stance fraction (for robustness)."""
    ranks = percentile_rank(scores)
    st = persist(stances_from_ranks(ranks, fraction=fraction))
    return st, conviction_from_ranks(ranks)

FV_ST, FV_CV = opinion(FV_SCORE)  # fraction 0.30, as every other analyst
print("forward-value stance shares (bull/neut/bear): "
      f"{float((FV_ST == 1).mean()):.3f} / {float((FV_ST == 0).mean()):.3f} / "
      f"{float((FV_ST == -1).mean()):.3f}", flush=True)

# ---------------- grade panel with forward-value replacing value ----------------
def grade_panel_fv(weights, v_st, v_cv, veto=True):
    """Mirror of grade_panel (grading.py grade_stances, exact) with the
    forward-value stances/conviction in the value analyst's place. No
    sentiment analyst (as in the replication); release_bullish all False."""
    names = ("fundamental", "technical", "value", "rotation")
    stances = {"fundamental": F_ST, "technical": T_ST, "value": v_st, "rotation": R_ST}
    convs = {"fundamental": F_CV, "technical": T_CV, "value": v_cv, "rotation": R_CV}
    w = G["analyst_weights"](weights, names)
    votes = np.zeros((T, N))
    for n in names:
        votes = votes + w[n] * stances[n]
    grades = np.zeros((T, N), dtype=int)
    release_bullish = np.zeros((T, N), dtype=bool)
    both_bullish = (F_ST == 1) & (T_ST == 1)
    grades[votes >= 0.5] = ORD["B"]
    a_grade = (votes >= 2) | (release_bullish & (votes >= 1)) | (both_bullish & (votes >= 1.5))
    grades[a_grade] = ORD["A"]
    grades[release_bullish & (votes >= 2)] = ORD["A+"]
    summed = np.zeros((T, N))
    for n in names:
        summed = summed + w.get(n, 1.0) * np.nan_to_num(convs[n])
    vetoed = (F_ST == -1) | (T_ST == -1) | (v_st == -1)
    if veto:
        grades[vetoed & (grades > ORD["B"])] = ORD["B"]
    return grades, votes, summed, w


# ================= F0 control: reproduce flat H3 exactly =================
print("\n=== F0 control: flat H3 (no sentiment) ===", flush=True)
G2, V2, C2, W2 = grade_panel(H2_W)
sleeve_F0 = attach_entry_grades(run_grade(G2, C2))
rec_F0, bv_F0, bd_F0 = _eval("F0", "Flat H3 control (80% SPY / 20% H2 sleeve, no sentiment)", sleeve_F0)
_buggy_v, _buggy_d = slice_norm(bv_F0, bd_F0)
_buggy = sub_stats(_buggy_v, _buggy_d, "2022-10-03", "2026-11-06")
assert abs(_buggy["total"] - 1.8585) < 0.01, f"F0 buggy-window total != published H3: {_buggy['total']:.4f}"
assert abs(rec_F0["overall"]["total"] - 2.703) < 0.01, f"F0 corrected overall != +270.3%: {rec_F0['overall']['total']:.4f}"
assert abs(rec_F0["overall"]["sharpe"] - 1.60) < 0.05, f"F0 Sharpe != 1.60: {rec_F0['overall']['sharpe']:.3f}"
assert abs(rec_F0["overall"]["maxDD"] - (-0.211)) < 0.01, f"F0 maxDD != -21.1%: {rec_F0['overall']['maxDD']:.4f}"
assert abs(rec_F0["test"]["total"] - 0.7326) < 0.01, f"F0 test != +73.3%: {rec_F0['test']['total']:.4f}"
h2_log = list(csv.DictReader(open(f"{OUT}/trades_grading_H2.csv")))
h2_closed = [(r["ticker"], r["in"], r["out"]) for r in h2_log if r["out"]]
f0_closed = [(tr["ticker"], tr["in"], tr["out"]) for tr in sleeve_F0["trades"]]
assert h2_closed == f0_closed, f"F0 trade list != H2 log: {f0_closed} vs {h2_closed}"
assert sleeve_F0["open"] == "MU", f"F0 open position != MU: {sleeve_F0['open']}"
print(f"F0 REPRODUCED: overall {rec_F0['overall']['total']*100:.1f}% Sharpe {rec_F0['overall']['sharpe']:.2f} "
      f"maxDD {rec_F0['overall']['maxDD']*100:.1f}% gates {rec_F0['gates_beaten']}/3 test {rec_F0['test']['total']*100:.1f}% "
      f"PASS={rec_F0['PASS']} open={sleeve_F0['open']}", flush=True)

# ================= F1: forward-value H3 =================
print("\n=== F1: forward-value H3 (value analyst replaced) ===", flush=True)
G1f, V1f, C1f, W1f = grade_panel_fv(H2_W, FV_ST, FV_CV)
print("F1 scaled weights:", {k: round(v, 3) for k, v in W1f.items()}, flush=True)
sleeve_F1 = attach_entry_grades(run_grade(G1f, C1f))
rec_F1, bv_F1, bd_F1 = _eval("F1", "Forward-value H3 (80% SPY / 20% sleeve)", sleeve_F1)
_buggy1_v, _buggy1_d = slice_norm(bv_F1, bd_F1)
_buggy1 = sub_stats(_buggy1_v, _buggy1_d, "2022-10-03", "2026-11-06")
print(f"F1: overall {rec_F1['overall']['total']*100:.1f}% Sharpe {rec_F1['overall']['sharpe']:.2f} "
      f"maxDD {rec_F1['overall']['maxDD']*100:.1f}% gates {rec_F1['gates_beaten']}/3 test {rec_F1['test']['total']*100:.1f}% "
      f"PASS={rec_F1['PASS']} open={sleeve_F1['open']} (as-published window: {_buggy1['total']*100:.1f}%)", flush=True)
print("F1 closed trades:", [(tr["ticker"], tr["in"], tr["out"], f"{tr['net']:+.1%}")
      for tr in sleeve_F1["trades"]], flush=True)
print("F0 closed trades:", [(tr["ticker"], tr["in"], tr["out"], f"{tr['net']:+.1%}")
      for tr in sleeve_F0["trades"]], flush=True)

# ---- grade distribution + calibration ----
dist_F1 = grade_distribution(G1f)
dist_F0 = grade_distribution(G2)
cal_F1 = calibrate(G1f, C1f)
cal_F0 = calibrate(G2, C2)
print("grade distribution F1 (share of name-sessions):",
      {g: round(float(np.mean([dist_F1[y][g] for y in dist_F1])), 3) for g in ("A+", "A", "B", "C")}, flush=True)
print("calibration F1 (20d forward excess vs SPY by grade):",
      {g: (None if v["mean_excess_20d"] is None else round(v["mean_excess_20d"], 4),
           v["n"]) for g, v in cal_F1.items()}, flush=True)
print("calibration F0:", {g: (None if v["mean_excess_20d"] is None else round(v["mean_excess_20d"], 4),
           v["n"]) for g, v in cal_F0.items()}, flush=True)

# ---- pick comparison F1 vs F0 ----
picks_F0 = top_pick_at_resets(G2, C2)
picks_F1 = top_pick_at_resets(G1f, C1f)
diff_resets = [d for d in picks_F0 if picks_F0[d] != picks_F1[d]]
print(f"top pick differs F1 vs F0 at {len(diff_resets)} of {len(picks_F0)} resets: "
      f"{[(str(d), picks_F0[d], picks_F1[d]) for d in diff_resets[:12]]}", flush=True)

# ================= IREN CHECK =================
print("\n=== IREN CHECK ===", flush=True)
j_iren = uix["IREN"]
iren_seq = []
for i in RESET_LIST:
    d = str(cal[i].date())
    iren_seq.append({"date": d,
                     "grade_F0": GRADES[3 - int(G2[i, j_iren])],
                     "grade_F1": GRADES[3 - int(G1f[i, j_iren])],
                     "votes_F0": round(float(V2[i, j_iren]), 2),
                     "votes_F1": round(float(V1f[i, j_iren]), 2),
                     "F": int(F_ST[i, j_iren]), "T": int(T_ST[i, j_iren]),
                     "V0": int(V_ST[i, j_iren]), "FV": int(FV_ST[i, j_iren]),
                     "R": int(R_ST[i, j_iren])})
for row in iren_seq:
    print(f"  IREN {row['date']}: F0 {row['grade_F0']} -> F1 {row['grade_F1']} "
          f"(votes F0 {row['votes_F0']} F1 {row['votes_F1']}) "
          f"F={row['F']} T={row['T']} V0={row['V0']} FV={row['FV']} R={row['R']}", flush=True)
iren_a_F1 = [r["date"] for r in iren_seq if r["grade_F1"] in ("A", "A+")]
iren_a_F0 = [r["date"] for r in iren_seq if r["grade_F0"] in ("A", "A+")]
print(f"IREN A/A+ resets: F0 {len(iren_a_F0)} {iren_a_F0} | F1 {len(iren_a_F1)} {iren_a_F1}", flush=True)
iren_jan26 = [r for r in iren_seq if r["date"] == "2026-01-09"][0]
print(f"IREN Jan 9, 2026: F0 {iren_jan26['grade_F0']} F1 {iren_jan26['grade_F1']} "
      f"votes F1 {iren_jan26['votes_F1']} FV stance {iren_jan26['FV']}", flush=True)
iren_check = len(iren_a_F1) > 0
print(f"IREN CHECK (F1 grades IREN A at any reset): {'PASS' if iren_check else 'FAIL'}", flush=True)

# ================= CRWV CHECK =================
print("\n=== CRWV CHECK ===", flush=True)
crwv_F0 = signal_outcomes("CRWV", G2)
crwv_F1 = signal_outcomes("CRWV", G1f)
print("  CRWV Buy signals F0:")
for s in crwv_F0:
    print(f"    {s['buy']} ${s['buy_px']:.2f} ({s['grade']}) -> {s['exit']} ${s['exit_px']:.2f} net {s['net']:+.1%} [{s['status']}]", flush=True)
print("  CRWV Buy signals F1:")
for s in crwv_F1:
    print(f"    {s['buy']} ${s['buy_px']:.2f} ({s['grade']}) -> {s['exit']} ${s['exit_px']:.2f} net {s['net']:+.1%} [{s['status']}]", flush=True)
crwv_pos_F0 = position_sequence("CRWV", G2)
crwv_pos_F1 = position_sequence("CRWV", G1f)
print(f"  CRWV per-name position trades F0: {crwv_pos_F0['trades']} open={crwv_pos_F0['open']}", flush=True)
print(f"  CRWV per-name position trades F1: {crwv_pos_F1['trades']} open={crwv_pos_F1['open']}", flush=True)
crwv_seq = []
j_crwv = uix["CRWV"]
for i in RESET_LIST:
    crwv_seq.append({"date": str(cal[i].date()),
                     "grade_F0": GRADES[3 - int(G2[i, j_crwv])],
                     "grade_F1": GRADES[3 - int(G1f[i, j_crwv])],
                     "votes_F0": round(float(V2[i, j_crwv]), 2),
                     "votes_F1": round(float(V1f[i, j_crwv]), 2),
                     "FV": int(FV_ST[i, j_crwv]), "V0": int(V_ST[i, j_crwv])})

# ================= WITHOUT-TOP-TRADE SENSITIVITY =================
print("\n=== SENSITIVITY ===", flush=True)
top_F1, rec_F1_noTop = _sensitivity("F1", sleeve_F1, rec_F1)
top_F0, rec_F0_noTop = _sensitivity("F0", sleeve_F0, rec_F0)
print(f"F1 largest trade: {top_F1['ticker']} {top_F1['in']} net {top_F1['ret']:+.1%} | "
      f"without it: overall {rec_F1_noTop['overall']['total']*100:.1f}% PASS={rec_F1_noTop['PASS']}", flush=True)
print(f"F0 largest trade: {top_F0['ticker']} {top_F0['in']} net {top_F0['ret']:+.1%} | "
      f"without it: overall {rec_F0_noTop['overall']['total']*100:.1f}% PASS={rec_F0_noTop['PASS']}", flush=True)

# ================= VERDICT + ROBUSTNESS =================
def _beats_flat(rec):
    return rec["overall"]["total"] > rec_F0["overall"]["total"] or \
        (rec["overall"]["maxDD"] >= rec_F0["overall"]["maxDD"] + 0.02 and
         rec["overall"]["total"] >= rec_F0["overall"]["total"])

f1_passes_gate = bool(rec_F1["PASS"])
f1_survives_sens = bool(rec_F1_noTop["PASS"])
f1_improves = _beats_flat(rec_F1)
print(f"\nF1 gate PASS={f1_passes_gate} | sensitivity PASS={f1_survives_sens} | "
      f"beats flat H3 / improves maxDD={f1_improves}", flush=True)
robust = {}
if f1_passes_gate and f1_survives_sens and f1_improves:
    print("=== ROBUSTNESS (stance fractions 0.25 / 0.35) ===", flush=True)
    for frac in (0.25, 0.35):
        fv_st_r, fv_cv_r = opinion_frac(FV_SCORE, frac)
        gr, vr, cr, wr = grade_panel_fv(H2_W, fv_st_r, fv_cv_r)
        sl = attach_entry_grades(run_grade(gr, cr))
        rec_r, _, _ = _eval(f"F1_f{frac}", f"Forward-value H3, stance fraction {frac}", sl)
        _, rec_r_noTop = _sensitivity(f"F1_f{frac}", sl, rec_r)
        robust[str(frac)] = {"overall": rec_r["overall"]["total"], "sharpe": rec_r["overall"]["sharpe"],
                             "maxDD": rec_r["overall"]["maxDD"], "gates": rec_r["gates_beaten"],
                             "test": rec_r["test"]["total"], "PASS": bool(rec_r["PASS"]),
                             "noTop_total": rec_r_noTop["overall"]["total"],
                             "noTop_PASS": bool(rec_r_noTop["PASS"])}
        print(f"  fraction {frac}: overall {rec_r['overall']['total']*100:.1f}% Sharpe {rec_r['overall']['sharpe']:.2f} "
              f"maxDD {rec_r['overall']['maxDD']*100:.1f}% PASS={rec_r['PASS']} "
              f"noTop {rec_r_noTop['overall']['total']*100:.1f}% PASS={rec_r_noTop['PASS']}", flush=True)
else:
    print("Robustness SKIPPED (F1 does not pass gate + sensitivity + improvement)", flush=True)

verdict = ("CANDIDATE" if (f1_passes_gate and f1_survives_sens and f1_improves and iren_check)
           else "NOT a candidate")
print(f"\nVERDICT: F1 is {verdict} "
      f"(gate={f1_passes_gate}, sensitivity={f1_survives_sens}, improves={f1_improves}, IREN check={iren_check})", flush=True)

# ================= OUTPUTS =================
results = {
    "test": 31, "name": "forward-fundamentals value test (F1 replaces value analyst, weight 1)",
    "F0": {"overall": rec_F0["overall"], "tune": rec_F0["tune"], "test": rec_F0["test"],
           "gates_beaten": rec_F0["gates_beaten"], "PASS": bool(rec_F0["PASS"]),
           "as_published_total": _buggy["total"], "open": sleeve_F0["open"],
           "trades": sleeve_F0["trades"]},
    "F1": {"overall": rec_F1["overall"], "tune": rec_F1["tune"], "test": rec_F1["test"],
           "gates_beaten": rec_F1["gates_beaten"], "PASS": bool(rec_F1["PASS"]),
           "as_published_total": _buggy1["total"], "open": sleeve_F1["open"],
           "trades": sleeve_F1["trades"]},
    "F1_noTop": {"overall": rec_F1_noTop["overall"], "PASS": bool(rec_F1_noTop["PASS"]),
                 "largest_trade": top_F1},
    "F0_noTop": {"overall": rec_F0_noTop["overall"], "PASS": bool(rec_F0_noTop["PASS"]),
                 "largest_trade": top_F0},
    "iren_check": {"PASS": bool(iren_check), "A_resets_F1": iren_a_F1, "A_resets_F0": iren_a_F0,
                   "sequence": iren_seq},
    "crwv": {"signals_F0": crwv_F0, "signals_F1": crwv_F1,
             "positions_F0": crwv_pos_F0, "positions_F1": crwv_pos_F1,
             "sequence": crwv_seq},
    "calibration": {"F1": cal_F1, "F0": cal_F0},
    "grade_distribution": {"F1": dist_F1, "F0": dist_F0},
    "coverage": {"fv_score_finite": float(np.isfinite(FV_SCORE).mean()),
                 "leg_ev_finite": float(np.isfinite(LEG_EV).mean()),
                 "leg_psg_finite": float(np.isfinite(LEG_PSG).mean()),
                 "leg_pe_finite": float(np.isfinite(LEG_PE).mean()),
                 "value_score_finite_T0": float(np.isfinite(G["VALUE_SCORE"]).mean()),
                 "fv_stance_shares": {"bull": float((FV_ST == 1).mean()),
                                      "neutral": float((FV_ST == 0).mean()),
                                      "bear": float((FV_ST == -1).mean())}},
    "pick_diffs_F1_vs_F0": len(diff_resets),
    "robustness": robust,
    "verdict": verdict,
    "gate": {"F1_passes": f1_passes_gate, "F1_sensitivity": f1_survives_sens,
             "F1_improves": f1_improves},
}
with open(f"{OUT}/forward_value_results.json", "w") as f:
    json.dump(results, f, indent=1, default=str)
for tag, sleeve in (("F0", sleeve_F0), ("F1", sleeve_F1)):
    with open(f"{OUT}/trades_forward_value_{tag}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "in", "out", "in_px", "out_px", "net", "hold_days", "entry_grade"])
        w.writeheader()
        for tr in sleeve["entries"]:
            w.writerow({k: tr.get(k) for k in w.fieldnames})
print("wrote forward_value_results.json + trades_forward_value_F0/F1.csv", flush=True)
print("DONE", flush=True)
