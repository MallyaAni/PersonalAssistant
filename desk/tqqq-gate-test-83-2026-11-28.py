#!/usr/bin/env python3
"""
Test #83 — TQQQ vs QQQ under the #72 regime gate (+ trend-filtered arms).
Registered 2026-11-28 in experiment-register.md BEFORE the run, with two
pre-results amendments the same day (secondary analyses; Arms F and G).
Design fixed at registration; no tuning, no alternative gates/windows.

Gate (challenger-paper-trading/DEFINITION.md, verbatim): RISK-ON for
session t iff (1) QQQ AdjOpen gap_t >= 0.00%, (2) VIX prior close < 25.0
and 1-day change at prior close <= +10%, (3) QQQ prior close above its
21 EMA (adjusted close, ewm span=21, adjust=False — the chassis
convention in hybrid-regime-test-2026-11-09.py).

Execution (as registered): gate(t) is computed at session t's open; a
change executes at session t's close, so the position earning session
t's close-to-close return is gate(t-1). Costs: 7.5 bps x |delta w|
(the #72 backtest convention, COST_BPS = 0.00075) on every executed
switch. Cash earns 0%. Baselines are uncosted (single purchase, the
workspace convention for continuously-held benchmarks).

Arms: A gated TQQQ | B gated QQQ | C B&H QQQ | D B&H TQQQ | E B&H SPY |
F gate AND SMA200-trending TQQQ | G gate AND ER20>=0.30 TQQQ.
Trend states are assigned from the close of the session preceding the
return day (the close at which the position executes) — the identical
state series used by the descriptive trend-state split.
Window: TQQQ inception (Feb 2010) through 2026-11-27, fixed by data
availability. Equity starts at 1.0 at the close of TQQQ's first
session; daily returns run from its second session. Sub-periods =
equal thirds of the return days.
"""
import json
import numpy as np
import pandas as pd
import yfinance as yf

FETCH_START = "2009-06-01"     # warm-up only (EMA21 / prior closes)
FETCH_END = "2026-11-29"       # include the 2026-11-27 close
LAST_CLOSE = "2026-11-27"
COST_BPS = 0.00075             # 7.5 bps x |delta w|, #72 convention


def fetch(sym):
    h = yf.Ticker(sym).history(start=FETCH_START, end=FETCH_END,
                               auto_adjust=True)
    h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
    return h


def stats_from_returns(rets):
    """Chassis convention (hybrid-regime-test-2026-11-09.py) + CAGR."""
    rets = np.asarray(rets, dtype=float)
    eq = np.cumprod(1.0 + rets)
    total = float(eq[-1] - 1.0) if len(eq) else 0.0
    sd = np.std(rets, ddof=1) if len(rets) > 2 else 0.0
    sharpe = float(np.mean(rets) / sd * np.sqrt(252)) if sd > 0 else 0.0
    curve = np.concatenate([[1.0], eq])
    dd = curve / np.maximum.accumulate(curve) - 1.0
    cagr = float((1.0 + total) ** (252.0 / len(rets)) - 1.0) if len(rets) else 0.0
    return {"total": total, "cagr": cagr, "sharpe": sharpe,
            "maxDD": float(dd.min()), "n": int(len(rets))}


# ---------------------------------------------------------------- data --
qqq = fetch("QQQ")
tqqq = fetch("TQQQ")
spy = fetch("SPY")
vix = fetch("^VIX")

q_close = qqq["Close"]
q_open = qqq["Open"]
q_ema21 = q_close.ewm(span=21, adjust=False, min_periods=21).mean()
q_sma200 = q_close.rolling(200).mean()
chg = q_close.diff().abs()
er20 = (q_close - q_close.shift(20)).abs() / chg.rolling(20).sum()
# VIX: last observation on or before each QQQ session (DEFINITION.md).
vix_c = vix["Close"].reindex(qqq.index, method="ffill")

qdates = qqq.index
pos = {d: i for i, d in enumerate(qdates)}

# ---------------------------------------------------------------- gate --
# gate[i] = risk-on prescribed at the open of QQQ session i.
gate = pd.Series(False, index=qdates)
for i in range(2, len(qdates)):
    if pd.isna(q_ema21.iloc[i - 1]) or pd.isna(vix_c.iloc[i - 1]) \
            or pd.isna(vix_c.iloc[i - 2]):
        continue
    gap = q_open.iloc[i] / q_close.iloc[i - 1] - 1.0
    v1 = vix_c.iloc[i - 1]
    dvix = v1 / vix_c.iloc[i - 2] - 1.0
    gate.iloc[i] = bool(gap >= 0.0 and v1 < 25.0 and dvix <= 0.10
                        and q_close.iloc[i - 1] > q_ema21.iloc[i - 1])

# -------------------------------------------------------------- window --
win_sessions = tqqq.index[tqqq.index <= pd.Timestamp(LAST_CLOSE)]
assert set(win_sessions) <= set(qdates), "TQQQ session missing from QQQ cal"
# Return days: window sessions from the 2nd onward (1st has no prior close).
ret_days = win_sessions[1:]
n = len(ret_days)

# held[t] = position earning ret_days[t]'s return = gate(t-1) in register
# terms (gate prescribed at the open of the session preceding the return
# day, executed at that session's close).
held = np.array([bool(gate.iloc[pos[d] - 1]) for d in ret_days])

# Trend states from the close of the session preceding each return day.
prev_idx = np.array([pos[d] - 1 for d in ret_days])
sma_prev = q_sma200.iloc[prev_idx].values
close_prev = q_close.iloc[prev_idx].values
er_prev = er20.iloc[prev_idx].values
state_sma = np.where(pd.isna(sma_prev), "unclassified",
                     np.where(close_prev > sma_prev, "TRENDING", "CHOP/RISK"))
state_er = np.where(er_prev >= 0.30, "ER-TRENDING", "ER-CHOP")

heldF = held & (state_sma == "TRENDING")   # SMA-undefined days excluded
heldG = held & (state_er == "ER-TRENDING")

asset_ret = {
    "TQQQ": tqqq["Close"].pct_change().reindex(ret_days).values,
    "QQQ": q_close.pct_change().reindex(ret_days).values,
    "SPY": spy["Close"].pct_change().reindex(ret_days).values,
}
for k, v in asset_ret.items():
    assert not np.isnan(v).any(), f"NaN returns in {k}"


def switches_of(h):
    sw = np.zeros(len(h), dtype=bool)
    sw[:-1] = h[1:] != h[:-1]
    return sw


def gated_returns(asset, h):
    sw = switches_of(h)
    gross = np.where(h, asset_ret[asset], 0.0)
    net = (1.0 + gross) * np.where(sw, 1.0 - COST_BPS, 1.0) - 1.0
    return net, sw


netA, swA = gated_returns("TQQQ", held)
netB, swB = gated_returns("QQQ", held)
netF, swF = gated_returns("TQQQ", heldF)
netG, swG = gated_returns("TQQQ", heldG)

arms = {"A_gated_TQQQ": netA, "B_gated_QQQ": netB,
        "C_bh_QQQ": asset_ret["QQQ"], "D_bh_TQQQ": asset_ret["TQQQ"],
        "E_bh_SPY": asset_ret["SPY"],
        "F_gate_trendSMA_TQQQ": netF, "G_gate_trendER_TQQQ": netG}
held_map = {"A_gated_TQQQ": (held, swA), "B_gated_QQQ": (held, swB),
            "F_gate_trendSMA_TQQQ": (heldF, swF),
            "G_gate_trendER_TQQQ": (heldG, swG)}

# ------------------------------------------------------------ reporting --
b1, b2 = n // 3, 2 * (n // 3)
slices = {"full": slice(0, n), "P1": slice(0, b1),
          "P2": slice(b1, b2), "P3": slice(b2, n)}
period_dates = {k: (str(ret_days[s.start].date()),
                    str(ret_days[s.stop - 1].date()))
                for k, s in slices.items() if k != "full"}

results = {"window": {"first_session": str(win_sessions[0].date()),
                      "last_session": str(win_sessions[-1].date()),
                      "n_sessions": int(len(win_sessions)),
                      "n_return_days": n,
                      "period_dates": period_dates},
           "gate": {"pct_days_invested_full": float(held.mean()),
                    "n_switches_executed": int(swA.sum())},
           "arms": {}}
for name, r in arms.items():
    results["arms"][name] = {}
    for per, s in slices.items():
        st = stats_from_returns(r[s])
        if name in held_map:
            h, sw = held_map[name]
            st["pct_invested"] = float(h[s].mean())
            st["switches"] = int(sw[s].sum())
        results["arms"][name][per] = st

# ------------------------------------------------------ primary verdict --
A = results["arms"]["A_gated_TQQQ"]
B = results["arms"]["B_gated_QQQ"]
leg1_wins = sum(A[p]["total"] > B[p]["total"] for p in ("P1", "P2", "P3"))
leg2_ok = all(A[p]["maxDD"] >= B[p]["maxDD"] - 0.10 for p in ("P1", "P2", "P3"))
verdict = "SUPPORTED" if (leg1_wins >= 2 and leg2_ok) else "FAILED"
results["verdict"] = {"leg1_A_beats_B_subperiods": int(leg1_wins),
                      "leg1_needed": 2, "leg2_dd_ok_everywhere": bool(leg2_ok),
                      "verdict": verdict}

# ============================ SECONDARY ANALYSES =========================
# Ani's 2026-11-28 amendments, registered before this run. DESCRIPTIVE
# ONLY for the primary verdict; F/G carry their own PROMISING bar.

def episode_table(h, netX, netY=None):
    eps, t = [], 0
    while t < n:
        if not h[t]:
            t += 1
            continue
        a = t
        while t + 1 < n and h[t + 1]:
            t += 1
        b = t
        row = {"entry_date": str(ret_days[a].date()),
               "exit_date": (str(ret_days[b + 1].date()) if b + 1 < n
                             else "OPEN (window end)"),
               "days_held": int(b - a + 1),
               "ret_A": float(np.prod(1.0 + netX[a:b + 1]) - 1.0)}
        if netY is not None:
            row["ret_B"] = float(np.prod(1.0 + netY[a:b + 1]) - 1.0)
        eps.append(row)
        t += 1
    return eps


# ---- A. Per-episode reporting, Arms A and B (shared gate episodes) ----
episodes = episode_table(held, netA, netB)
ep_df = pd.DataFrame(episodes)
ep_df.to_csv("tqqq-gate-test-83-2026-11-28-episodes.csv", index=False)


def ep_summary(df, key):
    srt = df.sort_values(key, ascending=False)
    pick = lambda d: [{"entry_date": r.entry_date, "exit_date": r.exit_date,
                       "days_held": int(r.days_held),
                       "ret_A": float(r.ret_A), "ret_B": float(r.ret_B)}
                      for r in d.itertuples()]
    return {"win_rate": float((df[key] > 0).mean()),
            "best3": pick(srt.head(3)), "worst3": pick(srt.tail(3))}


results["episodes"] = {
    "count": int(len(ep_df)),
    "median_days_held": float(ep_df["days_held"].median()),
    "mean_days_held": float(ep_df["days_held"].mean()),
    "A": ep_summary(ep_df, "ret_A"),
    "B": ep_summary(ep_df, "ret_B"),
}

# Episode count / median hold for the filtered arms (their own episodes).
for nm, h, net in (("F_gate_trendSMA_TQQQ", heldF, netF),
                   ("G_gate_trendER_TQQQ", heldG, netG)):
    edf = pd.DataFrame(episode_table(h, net))
    results["arms"][nm]["episodes"] = {
        "count": int(len(edf)),
        "median_days_held": float(edf["days_held"].median()),
        "win_rate": float((edf["ret_A"] > 0).mean())}

# ---- B. Trend-state split (Arms A-D), descriptive ----------------------
def state_block(mask_by_state, arm_names):
    out = {}
    for st, mask in mask_by_state.items():
        out[st] = {"n_days": int(mask.sum())}
        for nm in arm_names:
            s = stats_from_returns(arms[nm][mask])
            out[st][nm] = {"total": s["total"], "maxDD": s["maxDD"]}
    return out


arm_abcd = ["A_gated_TQQQ", "B_gated_QQQ", "C_bh_QQQ", "D_bh_TQQQ"]
logA = np.log1p(netA)
classified = state_sma != "unclassified"
results["trend_states"] = {
    "sma200_lens": state_block(
        {"TRENDING": state_sma == "TRENDING",
         "CHOP/RISK": state_sma == "CHOP/RISK"}, arm_abcd),
    "sma200_unclassified_days": int((~classified).sum()),
    "er20_lens": state_block(
        {"ER-TRENDING": state_er == "ER-TRENDING",
         "ER-CHOP": state_er == "ER-CHOP"}, arm_abcd),
    "armA_loggain_share_trending_sma200": float(
        logA[state_sma == "TRENDING"].sum() / logA[classified].sum()),
    "armA_loggain_share_trending_er20": float(
        logA[state_er == "ER-TRENDING"].sum() / logA.sum()),
}

# ---- Classifier-quality read for F and G --------------------------------
def classifier_read(h_filtered):
    excluded = held & ~h_filtered
    kept = held & h_filtered
    comp = lambda mask: float(np.prod(1.0 + netA[mask]) - 1.0)
    return {"excluded_days": int(excluded.sum()),
            "armA_total_on_excluded_days": comp(excluded),
            "kept_days": int(kept.sum()),
            "armA_total_on_kept_days": comp(kept)}


results["classifier_read"] = {"F_vs_A": classifier_read(heldF),
                              "G_vs_A": classifier_read(heldG)}

# ---- PROMISING bar for the trend-filtered formulation -------------------
def promising(arm):
    X = results["arms"][arm]
    wins = sum(X[p]["total"] > A[p]["total"] for p in ("P1", "P2", "P3"))
    dd_ok = all(X[p]["maxDD"] >= A[p]["maxDD"] for p in ("P1", "P2", "P3"))
    return {"beats_A_subperiods": int(wins), "dd_no_worse_everywhere":
            bool(dd_ok), "promising": bool(wins >= 2 and dd_ok)}


results["promising_bar"] = {
    "F_gate_trendSMA_TQQQ": promising("F_gate_trendSMA_TQQQ"),
    "G_gate_trendER_TQQQ": promising("G_gate_trendER_TQQQ")}

print(json.dumps(results, indent=1))
with open("tqqq-gate-test-83-2026-11-28-results.json", "w") as f:
    json.dump(results, f, indent=1)
