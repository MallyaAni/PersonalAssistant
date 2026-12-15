#!/usr/bin/env python3
"""
Build grades.json for the Stock Dashboard. Since test #47 (adopted
2026-11-10) the grades are the COMPLETED grades — C5-V3: the 4-analyst
desk (fundamental, sentiment, value, rotation; the technical analyst
was removed 2026-12-10 by Ani's adoption of test #101; the value
analyst carries weight 3 — the repo's installed ANALYST_WEIGHTS and
test #46's best completed variant (+306.0%, gate PASS) — with rotation
at 0.5; veto over fundamental/sentiment/value), with the
sentiment analyst reading EDGAR earnings releases via DeepSeek
(tests #41/#46). (The snapshot ran on the C5-EQ equal-weights basis
for the first hours of the adoption; the basis fix of 2026-11-10 moved
it to C5-V3 so one configuration — the repo's own, best-tested one —
runs everywhere, matching the C5-V3 forward paper track.) Each refresh first runs the DeepSeek tone pickup
(files/tone_pickup.py): new releases are detected and scored, the tone
layer extended, and the snapshot grades computed from the live panels
plus that layer via files/completed_grades.py (the #46 machinery). If
the endpoint is unreachable or scoring fails, the snapshot still builds
from the last completed tone layer and carries tone_stale=true plus
tone_updated_at — no-sentiment grades are NEVER substituted and labelled
completed. The control check is hard: the completed computation's
no-sentiment CTRL variant must reproduce build_panels' own grades
exactly, and the recomputed analyst stances must match the stored ones,
or nothing is written.

The `paper` block is unchanged: it reports the H3 BENCHMARK track from
its ledger/status (its engine is the frozen no-sentiment replication —
the H3 track was NOT rewired by the #47 adoption). Per-name actions in
the grades view are keyed to that paper portfolio's holding, as before.

What the dashboard LEADS with is ACTION + SIZE, not the grade letter:
for each name the action as of the last reset (Buy / Hold / Sell / Wait)
and the size, with the grade letter and conviction underneath as the
reason for the action. The grade's job is selection and entry/exit at
resets — what to buy, what to sell — nothing about how much.

The per-name action comes from THE GRADE ITSELF, not from whether the
paper-trade sleeve has a free slot (Ani, 2026-11-08): A + not held =
Buy, A + held = Hold, below A + held = Sell, below A + not held = Wait.
A Buy signal stands even when the paper sleeve is occupied — the paper
trade holds one position at a time and takes only the highest-conviction
A name when flat, so a Buy name may not be in the paper portfolio. The
grades view is the per-name signal; the paper-trade tracker is what the
system actually holds. The two are labelled so they never look like a
contradiction. `paper_took_position` on each name says whether the paper
trade took that signal.

Size is shown in SHARES or % OF THE ACCOUNT, never dollars — e.g.
"Buy MU — 20% of account" or "Hold MU — 2.9 shares (20% of account)".
The paper-trade tracker shows the SPY leg as 80% of account and the
sleeve as 20%, with share counts, not dollar values. The same rule
applies anywhere a size appears: shares or % of account, never dollars.

Grade determination ONLY. No sizing logic is taken from the repo and none
is computed here. Sizing shown is the paper trade's own sizing: the 80/20
SPY/sleeve blend, flat (the sleeve holds one position at 20% of the
paper portfolio; the grade does not scale it). No size is shown as decided
for real holdings (IREN/QQQ) — action+size display applies to the paper
trade, where sizes are defined. Any proposed trim size for real holdings
is labelled proposed, never approved.

Each A-name Buy ALSO carries the size it would take IF taken alone as
the sleeve's single position — the "size if taken": 20% of the account,
and paper-notional shares at the reset close (the paper trade's $10,000
notional; shares are for scale only, never a real-account size). Buys are
ALTERNATIVES, not additive — five Buys at 20% each do not mean 100% of
the account; the sleeve holds one position at 20%. The grades view reads
AS IF the strategy is currently being followed, so Ani can use her own
judgement on real money: a Buy signal is a signal to consider, with its
size, even while the paper trade holds something else.

Guard honesty: the catalyst guard is a separate layer. A Buy shown while
the guard is active carries its guard state next to it — the guard never
hides a signal, but a Buy with the guard active is a signal to watch,
not a buy-now. Guard state is computed here from the macro catalyst
calendar (catalyst_calendar.json: Elections ONLY — guard scope
Ani 2026-11-09, amended 2026-11-11, FOMC leg removed 2026-12-02 per
test #89: CPI, jobs, PPI, FOMC, all other recurring
monthly data AND each name's own earnings are NOT guard events and are
surfaced as context only — the earnings guard was dropped by Ani on
2026-11-11 after test #51), and QQQ vs its 200-day: entry blocked in
[C-5, C+1] trading days around a guard catalyst (an election or major
policy event); QQQ below its 200-day downgrades strong setups
but does not itself block an entry. The paper trade's own rules are
untouched — it still holds one position, enters only at resets, and is
judged May 3, 2027.

Output: grades.json in this folder. The dashboard reads it; it never
computes grades itself. Contents:
  - per-name action + size (shares / % of account) + grade + conviction
    as of the last reset (actionable: entries/exits happen ONLY at resets,
    every 20 sessions on the 2022-10-03 anchor grid)
  - live grades as of the latest close (INFORMATIONAL ONLY — a mid-cycle
    grade change is not a trade until a reset)
  - the ranked A-list (by summed conviction) at the last reset
  - the paper portfolio state (from ledger.csv / status.json), led by its
    current action state, size in shares and % of account, and next
    action date
  - next reset date (projected from the last reset + 20 trading days;
    the paper-trade script determines the actual reset day)

Failure rule: on any data failure, write nothing and exit non-zero; the
previous grades.json stays in place. No grade or action is ever invented.

Usage:
  python3 build_grades_snapshot.py
"""
import sys
import os
import json
import csv
import tempfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h3_paper_update as h

FILES_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, FILES_DIR)
import completed_grades as cg

BASE = h.BASE
OUT = f"{BASE}/grades.json"
LEDGER = h.LEDGER
STATUS = h.STATUS
RESET_EVERY = h.RESET_EVERY

# NYSE trading calendar, shared by the next-reset projection and the
# catalyst-guard evaluation (both need trading-day arithmetic).
from pandas.tseries.holiday import (
    AbstractHolidayCalendar, Holiday, Easter,
    USMartinLutherKingJr, USPresidentsDay, USMemorialDay,
    USLaborDay, USThanksgivingDay, nearest_workday,
)
from pandas.tseries.offsets import CustomBusinessDay, Day


class NYSECalendar(AbstractHolidayCalendar):
    rules = [
        Holiday("New Year's Day", month=1, day=1, observance=nearest_workday),
        USMartinLutherKingJr,
        USPresidentsDay,
        Holiday("Good Friday", month=1, day=1, offset=[Easter(), Day(-2)]),
        USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, observance=nearest_workday),
        Holiday("Independence Day", month=7, day=4, observance=nearest_workday),
        USLaborDay,
        USThanksgivingDay,
        Holiday("Christmas", month=12, day=25, observance=nearest_workday),
    ]


NYSE_BD = CustomBusinessDay(calendar=NYSECalendar())


def next_reset_date(last_reset):
    """Project the next reset date: last reset + 20 trading days, using the
    NYSE holiday calendar (Veterans Day is a trading day; Thanksgiving and
    Christmas are not). The paper-trade script determines the actual reset
    day from the live trading calendar; this is the display estimate."""
    d = pd.Timestamp(last_reset)
    for _ in range(RESET_EVERY):
        d = d + NYSE_BD
    return d.strftime("%Y-%m-%d")


def main():
    latest, notes = h.fetch_new_bars()
    if latest is None:
        # No fresh download: fall back to the last date in the local cache.
        cal0 = h.trading_calendar()
        latest = cal0.max()
        notes = notes + [f"yfinance fetch failed; using last cached close {latest.date()}"]
    latest = pd.Timestamp(latest)
    cal = h.trading_calendar()
    cal = cal[cal <= latest]
    if len(cal) == 0:
        print("no trading calendar through latest close; writing nothing")
        return 1

    # Last reset: latest calendar date whose anchor session is divisible by 20.
    anchor = np.array([h.anchor_session_index(cal, d) for d in cal])
    reset_mask = (anchor > 0) & (anchor % RESET_EVERY == 0)
    if not reset_mask.any():
        print("no reset date in calendar; writing nothing")
        return 1
    last_reset = cal[reset_mask][-1]
    next_reset = next_reset_date(last_reset)

    # ---- DeepSeek tone pickup (test #47) ----
    # Detect + score new EDGAR releases and extend the tone layer BEFORE
    # grading. run_pickup never raises; unless it reports "ok", the
    # snapshot is built from the last completed tone layer and flagged
    # tone_stale with the last successful tone-update timestamp.
    try:
        import tone_pickup
        pickup = tone_pickup.run_pickup()
    except Exception as e:
        pickup = {"status": "error", "new_scored": 0, "new_detected": 0,
                  "failures": [f"{type(e).__name__}: {e}"],
                  "tone_updated_at": None}
    tone_stale = pickup.get("status") != "ok"
    tone_updated_at = pickup.get("tone_updated_at")
    if tone_updated_at is None:
        try:
            import tone_pickup as _tp
            tone_updated_at = _tp._read_state().get("last_success_at")
        except Exception:
            tone_updated_at = None
    notes = notes + [
        f"tone pickup: {pickup.get('status')} "
        f"(detected {pickup.get('new_detected')}, "
        f"scored {pickup.get('new_scored')})"
        + (f"; failures: {pickup.get('failures')}" if tone_stale else "")]

    cal2, grades, conv, uix = h.build_panels(latest)
    row_reset = int(cal2.get_loc(pd.Timestamp(last_reset)))
    row_live = len(cal2) - 1
    assert cal2[row_live] == latest, f"panel calendar mismatch: {cal2[row_live]} != {latest}"

    # ---- Completed grades (test #47) ----
    # The risk display keeps using the ORIGINAL no-sentiment panels
    # (grades_ns / conv_ns); the grades view rebinding below must not
    # change its inputs (its features include the no-sentiment grade and
    # conviction, exactly as fitted).
    grades_ns, conv_ns = grades, conv
    records, _cov = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal2, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    if not comp["stance_check"] or comp["ctrl_match"] is not True:
        print("COMPLETED-GRADES CONTROL CHECK FAILED "
              f"(stance_check={comp['stance_check']}, "
              f"ctrl_match={comp['ctrl_match']}); writing nothing — the "
              "previous grades.json stays in place")
        return 1
    grades, conv = comp["C5-V3"][0], comp["C5-V3"][1]
    # ---- Per-analyst stances for the dashboard breakdown (2026-12-10) ----
    # Emission only: the five C5-V3 analyst stances at the live row, plus
    # whether the soft veto caps the grade. No grade logic changes.
    # Stances come from the same panels the grades were computed from
    # (h.LAST_ANALYST_PANELS for fund/tech/value/rot, comp["s_st"] for
    # sentiment). A missing stance is 0 (neutral), never omitted.
    ap = getattr(h, "LAST_ANALYST_PANELS", None)
    if not ap:
        print("ANALYST PANELS MISSING (LAST_ANALYST_PANELS not exposed); "
              "writing nothing — the previous grades.json stays in place")
        return 1
    votes_v3 = comp["C5-V3"][2]
    sent_st = comp["s_st"]

    def _stance_at(mat, row, j):
        try:
            v = float(mat[row, j])
        except (TypeError, ValueError, IndexError):
            return 0
        return int(v) if np.isfinite(v) else 0

    def _pre_veto_ord(votes_v, release_bullish):
        # Pre-veto grade ordinal, same thresholds as
        # completed_grades.grade_stances_gen (ORD: C=0, B=1, A=2, A+=3).
        # The both_bullish A-path was a technical-analyst contribution
        # and closed with its removal (adopted 2026-12-10, test #101).
        g = 0
        if votes_v >= 0.5:
            g = 1
        if (votes_v >= 2 or (release_bullish and votes_v >= 1)):
            g = 2
        if release_bullish and votes_v >= 2:
            g = 3
        return g
    try:
        appended = cg.extend_completed_history(cal2, list(h.UNIVERSE), comp)
        if appended:
            notes = notes + [f"completed history extended: {appended}"]
    except Exception as e:
        notes = notes + [f"completed history extension failed: {e}"]

    # Paper portfolio state from the ledger.
    rows = list(csv.DictReader(open(LEDGER)))
    last = rows[-1]
    status = {}
    if os.path.exists(STATUS):
        try:
            status = json.load(open(STATUS))
        except Exception:
            status = {}
    total_value = float(last["total_value"])
    sleeve_value = float(last["sleeve_value"])
    sleeve_ticker = last["sleeve_ticker"] or None
    sleeve_entry = last["sleeve_entry_date"] or None
    sleeve_entry_px = float(last["sleeve_entry_px"]) if last["sleeve_entry_px"] else None
    sleeve_px = float(last["sleeve_close"]) if last["sleeve_close"] else None
    unrealised = None
    if sleeve_px is not None and sleeve_entry_px:
        unrealised = round(sleeve_px / sleeve_entry_px - 1, 4)
    last_reset_row = None
    for r in rows:
        if r["date"] == pd.Timestamp(last_reset).strftime("%Y-%m-%d") and r["is_reset"] == "1":
            last_reset_row = r
            break

    # What the sleeve held at the last reset. The ledger's current holding
    # (entered on/before the reset, with no exit recorded since) is the
    # holding at the reset; a ledger row for the reset date itself, when
    # present, is the source of truth for the action taken there.
    held_at_reset = None
    if sleeve_ticker and sleeve_entry and pd.Timestamp(sleeve_entry) <= pd.Timestamp(last_reset):
        held_at_reset = sleeve_ticker
    if last_reset_row is not None:
        held_at_reset = last_reset_row["sleeve_ticker"] or None

    def letter(row, j):
        return h.GRADES[3 - int(grades[row, j])]

    def conviction(row, j):
        return round(float(conv[row, j]), 3)

    # Per-name action + size as of the last reset, grade as the reason.
    # Sizes are SHARES or % OF THE ACCOUNT, never dollars. The sleeve is
    # the paper trade's flat 20% allocation; the grade never scales a size.
    sleeve_shares = float(last["sleeve_shares"])
    sleeve_pct = round(sleeve_value / total_value * 100, 1) if total_value else None

    def close_at(ticker, date):
        """Close price of a ticker on a date, from the price history."""
        df = h.load_history(ticker)
        if df is None:
            return None
        try:
            return float(df.loc[pd.Timestamp(date), "Close"])
        except Exception:
            return None

    # ---- Risk display (Ani, 2026-11-08) ----
    # For each name, as of the LAST RESET (the same state labelling as the
    # grades view): (a) predicted 20-session forward volatility =
    # trailing 20-session annualised realised vol (volatility persists;
    # the risk test showed trailing ATR/vol matches or beats the
    # 23-feature ridge: forward-vol IC 0.888 for atr_frac, 0.856 for
    # vol20_ann), and (b) predicted probability of a drawdown worse than
    # 15% over the next 20 sessions = the risk test's exact tune-trained
    # logistic applied to the 23 point-in-time features (coefficients
    # persisted in risk_models_fitted.json, extracted from the test's own
    # fit; the builder never fits, trains, or tunes anything).
    # Both numbers are predicted/forward-looking estimates, not
    # guarantees. They sit UNDER action + size as supporting detail, like
    # the grade letter — they never change an action, a size, or any
    # rule, and they are not a reason to buy, sell, or trim on their own.
    # What the backtest refuted was automatic sizing/exiting on these
    # predictions; the predictions themselves are real information for
    # Ani's own judgement. On any failure here the grades snapshot is
    # still written (grades are the primary output); risk is best-effort
    # and the failure is recorded in the snapshot as risk_error.
    def _risk_by_ticker():
        try:
            with open(f"{BASE}/risk_models_fitted.json") as f:
                rm = json.load(f)
        except Exception as e:
            print(f"risk display unavailable (no fitted model file): {e}")
            return {}, f"no fitted risk model file: {e}"
        try:
            ap = getattr(h, "LAST_ANALYST_PANELS", None)
            if not ap:
                return {}, "analyst panels not exposed by build_panels"
            # Price panels on the same calendar as the grades, formulas
            # copied verbatim from the risk test (which copied them from
            # the label-predictability diagnostic).
            tickers = list(h.UNIVERSE) + ["SPY", "QQQ"]
            closes, adjs, highs, lows = {}, {}, {}, {}
            for t in tickers:
                df = h.load_history(t)
                if df is None:
                    return {}, f"no price history for {t}"
                df = df[df.index <= latest]
                closes[t] = df["Close"].reindex(cal2).values.astype(float)
                adjs[t] = (df["Adj Close"] if "Adj Close" in df
                           else df["Close"]).reindex(cal2).values.astype(float)
                highs[t] = df["High"].reindex(cal2).values.astype(float)
                lows[t] = df["Low"].reindex(cal2).values.astype(float)
            CLOSE = np.column_stack([closes[t] for t in h.UNIVERSE])
            ADJ = np.column_stack([adjs[t] for t in h.UNIVERSE])
            HIGH = np.column_stack([highs[t] for t in h.UNIVERSE])
            LOW = np.column_stack([lows[t] for t in h.UNIVERSE])
            SPY_ADJ = adjs["SPY"]
            QQQ_ADJ = adjs["QQQ"]

            def _ema(x, n):
                return pd.DataFrame(x).ewm(span=n, adjust=False).mean().values

            def _sma(x, n):
                return pd.DataFrame(x).rolling(n, min_periods=n).mean().values

            def _atr14(high, low, close):
                # Wilder true range, EWM span 14 (sizing-rules-test
                # _atr14_col), on unadjusted high/low/close.
                out = np.full(close.shape, np.nan)
                for j in range(close.shape[1]):
                    hh = pd.Series(high[:, j])
                    ll = pd.Series(low[:, j])
                    cc = pd.Series(close[:, j])
                    prev = cc.shift(1)
                    tr = pd.concat([(hh - ll).abs(), (hh - prev).abs(),
                                    (ll - prev).abs()], axis=1).max(axis=1)
                    out[:, j] = tr.ewm(span=14, adjust=False).mean().values
                return out

            def _trail_ret(k):
                out = np.full_like(ADJ, np.nan)
                out[k:] = ADJ[k:] / ADJ[:-k] - 1
                return out

            def _dist(mat):
                with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
                    return np.where(np.isfinite(mat) & (mat != 0),
                                    (ADJ - mat) / mat, np.nan)

            EMA9, EMA21 = _ema(ADJ, 9), _ema(ADJ, 21)
            EMA50, EMA200 = _ema(ADJ, 50), _ema(ADJ, 200)
            SMA200 = _sma(ADJ, 200)
            ATR14 = _atr14(HIGH, LOW, CLOSE)
            RET5, RET10 = _trail_ret(5), _trail_ret(10)
            RET20, RET60 = _trail_ret(20), _trail_ret(60)
            # Trailing 20-session realised vol (annualised): std of the
            # 19 daily close returns inside the trailing 20 closes,
            # ddof=1, x sqrt(252) — sizing-rules-test realised_vol_ann.
            VOL20 = (pd.DataFrame(CLOSE).pct_change()
                     .rolling(19, min_periods=19).std(ddof=1).values
                     * np.sqrt(252))
            with np.errstate(all="ignore", divide="ignore", invalid="ignore"):
                ATRF = np.where(np.isfinite(ATR14) & (ADJ > 0), ATR14 / ADJ, np.nan)
            SPY_SMA200 = _sma(SPY_ADJ[:, None], 200)[:, 0]
            QQQ_SMA200 = _sma(QQQ_ADJ[:, None], 200)[:, 0]
            SPY_AB = np.where(np.isfinite(SPY_SMA200) & (SPY_ADJ > SPY_SMA200), 1.0, 0.0)
            QQQ_AB = np.where(np.isfinite(QQQ_SMA200) & (QQQ_ADJ > QQQ_SMA200), 1.0, 0.0)
            D9, D21 = _dist(EMA9), _dist(EMA21)
            D50, D200, DSMA = _dist(EMA50), _dist(EMA200), _dist(SMA200)

            feat_names = rm["feature_names"]
            med = np.array(rm["tune_medians"], dtype=float)
            mean = np.array(rm["scaler_mean"], dtype=float)
            scale = np.array(rm["scaler_scale"], dtype=float)
            coef = np.array(rm["logistic"]["coef"], dtype=float)
            inter = float(rm["logistic"]["intercept"])
            as_of = pd.Timestamp(last_reset).strftime("%Y-%m-%d")
            out = {}
            for j, t in enumerate(h.UNIVERSE):
                feat = {
                    "conviction": float(conv_ns[row_reset, j]),
                    "grade_ord": float(grades_ns[row_reset, j]),
                    "fund_stance": float(ap["fund_stance"][row_reset, j]),
                    "tech_stance": float(ap["tech_stance"][row_reset, j]),
                    "value_stance": float(ap["value_stance"][row_reset, j]),
                    "rot_stance": float(ap["rot_stance"][row_reset, j]),
                    "fund_score": float(ap["fund_score"][row_reset, j]),
                    "tech_score": float(ap["tech_score"][row_reset, j]),
                    "value_score": float(ap["value_score"][row_reset, j]),
                    "rot_score": float(ap["rot_score"][row_reset, j]),
                    "ret_5d": float(RET5[row_reset, j]),
                    "ret_10d": float(RET10[row_reset, j]),
                    "ret_20d": float(RET20[row_reset, j]),
                    "ret_60d": float(RET60[row_reset, j]),
                    "vol20_ann": float(VOL20[row_reset, j]),
                    "dist_ema9": float(D9[row_reset, j]),
                    "dist_ema21": float(D21[row_reset, j]),
                    "dist_ema50": float(D50[row_reset, j]),
                    "dist_ema200": float(D200[row_reset, j]),
                    "dist_200d_sma": float(DSMA[row_reset, j]),
                    "atr_frac": float(ATRF[row_reset, j]),
                    "spy_above_200": float(SPY_AB[row_reset]),
                    "qqq_above_200": float(QQQ_AB[row_reset]),
                }
                x = np.array([feat[n] for n in feat_names], dtype=float)
                xi = np.where(np.isfinite(x), x, med)
                xs = (xi - mean) / scale
                z = float(xs @ coef + inter)
                p = 1.0 / (1.0 + np.exp(-z)) if z > -700 else 0.0
                vol = feat["vol20_ann"]
                atr = feat["atr_frac"]
                out[t] = {
                    "as_of": as_of,
                    "next_reset": next_reset,
                    "pred_fwd_vol_ann_pct": (round(vol * 100, 1)
                                             if np.isfinite(vol) else None),
                    "p_mdd_worse_15_pct": round(p * 100, 1),
                    "atr_frac": (round(atr, 4)
                                 if np.isfinite(atr) else None),
                }
            return out, None
        except Exception as e:
            print(f"risk display failed: {e}")
            return {}, str(e)

    risk_by_ticker, risk_error = _risk_by_ticker()
    if risk_by_ticker:
        print(f"risk computed for {len(risk_by_ticker)} names at last reset "
              f"{pd.Timestamp(last_reset).strftime('%Y-%m-%d')}")

    names = []
    a_list = []
    for j, t in enumerate(h.UNIVERSE):
        g = letter(row_reset, j)
        cv = conviction(row_reset, j)
        entry = {"ticker": t, "grade": g, "conviction": cv}
        if t == held_at_reset:
            # The paper trade's actual position: it holds this name, so
            # the action follows its grade — Hold while A, Sell below A.
            entry["paper_took_position"] = True
            if g in ("A", "A+"):
                entry["action"] = "Hold"
                entry["size_shares"] = round(sleeve_shares, 3)
                entry["size_pct_account"] = sleeve_pct
                entry["reason"] = (
                    f"Graded {g} at the last reset — held. {sleeve_shares:.1f} "
                    f"shares ({sleeve_pct}% of account). The rule holds "
                    f"through B and exits only below A."
                )
            else:
                entry["action"] = "Sell"
                entry["size_shares"] = round(sleeve_shares, 3)
                entry["size_pct_account"] = sleeve_pct
                entry["reason"] = (
                    f"Graded {g} at the last reset — below A, so the reset "
                    f"sold it ({sleeve_shares:.1f} shares, {sleeve_pct}% of "
                    f"account)."
                )
        elif g in ("A", "A+"):
            # GRADE-DRIVEN Buy signal (Ani, 2026-11-08): every A name not
            # held is a Buy, whether or not the paper sleeve has a free
            # slot. The paper trade holds one position at a time; a Buy
            # name the paper did not take is still a signal to consider.
            # Size is the standard sleeve size (flat 20% of account) at
            # the reset close — the size a new grade-A entry would take.
            px = close_at(t, last_reset)
            shares = round(0.20 * total_value / px, 3) if px else None
            entry["action"] = "Buy"
            entry["size_shares"] = shares
            entry["size_pct_account"] = 20.0
            entry["paper_took_position"] = False  # refined below
            if held_at_reset is None:
                entry["reason"] = (
                    f"Graded {g} at the last reset — Buy signal. Standard "
                    f"sleeve size 20% of account"
                    + (f" ({shares:.1f} shares at the reset close)."
                       if shares else ".")
                )
            else:
                entry["reason"] = (
                    f"Graded {g} at the last reset — Buy signal. Standard "
                    f"sleeve size 20% of account"
                    + (f" ({shares:.1f} shares at the reset close)" if shares else "")
                    + f". The paper sleeve is holding {held_at_reset}, so "
                      f"the paper trade did not take this position — the "
                      f"signal stands on its own."
                )
        else:
            entry["action"] = "Wait"
            entry["size_shares"] = None
            entry["size_pct_account"] = None
            entry["paper_took_position"] = False
            entry["reason"] = f"Graded {g} — below A, no action."
        names.append(entry)
    # When the sleeve is flat at the reset (per the H3 ledger), no name is
    # marked paper_took_position — the H3 engine's own pick, if any, lives
    # in the ledger/paper block; the grades view only ranks the Buys by
    # completed-grade conviction. (When the sleeve is occupied, the held
    # name already carries paper_took_position=True and every other A name
    # is a Buy the paper did not take.)
    if held_at_reset is None:
        buys = [e for e in names if e["action"] == "Buy"]
        if buys:
            top = max(buys, key=lambda e: e["conviction"])
            top["reason"] = (
                f"Graded {top['grade']} at the last reset — Buy signal; "
                f"highest-conviction A name under the completed grades."
            )
            for e in buys:
                if e is not top:
                    e["reason"] = (
                        f"Graded {e['grade']} at the last reset — Buy signal. "
                        f"Standard sleeve size 20% of account"
                        + (f" ({e['size_shares']:.1f} shares at the reset close)"
                           if e["size_shares"] else "")
                        + f". The grades view ranks {top['ticker']} first "
                          f"among the Buys — the signal stands on its own."
                    )
    # ---- Catalyst guard state as of the latest close ----
    # The guard (scope as amended by Ani 2026-11-11; FOMC leg removed
    # 2026-12-02 per test #89): no new buy in the 5
    # trading days before a guard catalyst, or on the day of / day after
    # it. The guard covers ONLY elections / major policy events
    # (market-wide). FOMC meetings were in the guard until 2026-12-02,
    # when Ani removed the leg after test #89. A name's own earnings were in the guard
    # until 2026-11-11, when Ani dropped the earnings guard after test
    # #51 (earnings-guard event study, 798 prints: day-after entries
    # +1.26% mean / +0.85% median at +5 sessions, n=782 — the day-after
    # block was wrongly blocking; the pre-print block was tail insurance,
    # not return-justified). Own earnings are now CONTEXT ONLY, like CPI,
    # the jobs report, PPI and all other recurring monthly data — listed
    # as events to watch, clearly marked non-guard, never blocking.
    # (History: the 2026-11-07 rule applied the window to CPI/jobs too,
    # and an intermediate 'day-of only' variant for monthly data was
    # proposed and rejected by Ani on 2026-11-09.) QQQ below its 200-day
    # is a separate downgrade (STRONG -> WEAK/Wait), not an entry block.
    # The guard never hides a Buy signal — it is shown next to it so Ani
    # can judge.
    def _load_json(path):
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:
            return None

    cal_list = _load_json(f"{BASE}/catalyst_calendar.json")
    macro = []
    monthly = []
    cal_ends = None
    if cal_list:
        # Market-wide GUARD events (scope, Ani 2026-11-09, amended
        # 2026-11-11, FOMC LEG REMOVED 2026-12-02 per test #89):
        # elections / major policy events only. FOMC meetings are
        # context only since 2026-12-02 (test #89, Warsh-regime event
        # study: all three window legs failed the frozen edge bar).
        # Guard state derives ONLY from these; own earnings and FOMC
        # are context (see the note lines).
        for kind in ("elections",):
            for d in cal_list.get(kind, []):
                macro.append((d, kind.upper()))
        # CONTEXT ONLY — recurring monthly data (CPI, jobs, PPI) and
        # FOMC meetings: never guard events; collected only to be
        # shown as events to watch.
        for kind in ("cpi", "jobs", "ppi", "fomc"):
            for d in cal_list.get(kind, []):
                monthly.append((d, kind.upper()))
        cal_ends = cal_list.get("coverage_ends")
    earn = _load_json(os.path.join(os.path.dirname(BASE), "data", "earnings_dates.json")) or {}

    # Extended session calendar: known sessions plus the next 40 NYSE
    # business days, so "clears" dates can be computed past the latest close.
    future = pd.date_range(start=pd.Timestamp(latest) + NYSE_BD, periods=40, freq=NYSE_BD)
    ext = cal.union(future).sort_values()
    latest_idx = int(ext.get_loc(pd.Timestamp(latest)))

    def _window(date_str):
        """Session-index range [c-5, c+1] for a catalyst date."""
        c = int(ext.searchsorted(pd.Timestamp(date_str)))
        return range(max(0, c - 5), min(len(ext), c + 2))

    def _first_clear(ranges):
        for i in range(latest_idx + 1, len(ext)):
            if not any(i in r for r in ranges):
                return ext[i].strftime("%Y-%m-%d")
        return None

    def _fmt(date_str):
        return pd.Timestamp(date_str).strftime("%a %b %-d, %Y")

    macro_ev = [(d, k, _window(d)) for d, k in macro]
    macro_active = [(d, k) for d, k, r in macro_ev if latest_idx in r]
    macro_clears = _first_clear([r for _, _, r in macro_ev])

    qqq_close = None
    qqq_sma200 = None
    qqq_below_200d = None
    try:
        qdf = h.load_history("QQQ")
        if qdf is not None:
            closes = qdf["Close"]
            closes = closes[closes.index <= pd.Timestamp(latest)]
            if len(closes) >= 200:
                qqq_close = float(closes.iloc[-1])
                qqq_sma200 = float(closes.tail(200).mean())
                qqq_below_200d = qqq_close < qqq_sma200
    except Exception:
        pass

    def _name_guard(ticker):
        """Own-earnings guard for one ticker — RETIRED 2026-11-11.

        Ani dropped the earnings guard after test #51, so own earnings
        never block a name. Always returns no hit; earnings are surfaced
        as context in the note lines below. Kept as a function so the
        per-entry guard shape is unchanged for consumers."""
        return [], None

    # Lines for the guard note — none of these is a market-wide guard
    # trigger:
    #  - Own earnings for EVERY universe name whose print window covers
    #    the latest session or opens at the next session: CONTEXT ONLY
    #    since the earnings guard was dropped (Ani 2026-11-11, test
    #    #51). The loop stays over the whole universe so no print is
    #    silently omitted from the radar; name_blocks is always empty
    #    now (no per-name blocks exist).
    #  - Recurring monthly data (CPI, jobs, PPI) inside the same window:
    #    context only, explicitly NOT guard events (final scope, Ani
    #    2026-11-09) — they never block an entry.
    own_earn_lines = []
    name_blocks = {}
    for t in h.UNIVERSE:
        info = earn.get(t) or {}
        dates = info.get("dates") or []
        if not dates:
            continue
        all_ranges = [r for _, _, r in macro_ev] + [_window(x) for x in dates]
        for d in dates:
            rng = _window(d)
            blocked_now = latest_idx in rng
            opens_next = (latest_idx + 1) in rng
            if not (blocked_now or opens_next):
                continue
            # Earnings are context only since Ani dropped the earnings
            # guard on 2026-11-11 (test #51) — listed so the print is on
            # the radar, never as a block; name_blocks stays empty.
            if t == "CRWV":
                line = (f"CRWV earnings {_fmt(d)} (after close) — "
                        f"context only, not a guard event")
            else:
                line = (f"{t} earnings {_fmt(d)} — context only, "
                        f"not a guard event")
            own_earn_lines.append((d, t, line))
    own_earn_lines.sort(key=lambda x: (x[0], x[1]))
    also_in_window = [line for _, _, line in own_earn_lines]
    for d, k in monthly:
        c = int(ext.searchsorted(pd.Timestamp(d)))
        if latest_idx in _window(d) or latest_idx <= c <= latest_idx + 5:
            also_in_window.append(
                f"{k} {_fmt(d)} — context only, not a guard event")

    guard_reasons = [f"{k} {_fmt(d)}" for d, k in macro_active]
    if qqq_below_200d:
        guard_reasons.append(
            f"QQQ below its 200-day ({qqq_sma200:.2f})")
    entry_blocked = bool(macro_active)
    guard_active = entry_blocked or bool(qqq_below_200d)
    if guard_active:
        bits = []
        if entry_blocked:
            bits.append("no new entries while the guard window is open: "
                        + ", ".join(f"{k} {_fmt(d)}" for d, k in macro_active))
            if macro_clears:
                bits.append(f"the window clears {_fmt(macro_clears)}")
        if also_in_window:
            bits.append("also in the window: " + "; ".join(also_in_window))
        if qqq_below_200d:
            bits.append("QQQ below its 200-day, which downgrades strong setups")
        guard_note = ("Guard active — " + "; ".join(bits) + ". Buy signals "
                      "stay visible so Ani can judge them — a Buy with the "
                      "guard active is a signal to watch, not a buy-now.")
    else:
        guard_note = ("Guard not active — no election guard "
                      "window is open"
                      + (" and QQQ above its 200-day." if qqq_below_200d is False
                         else ".")
                      + " Monthly data (CPI, jobs, PPI), FOMC meetings and own earnings "
                        "are not in the guard and never block entries "
                        "(earnings guard dropped by Ani 2026-11-11; FOMC leg removed 2026-12-02 per test #89)."
                      + ((" Also in the window: "
                          + "; ".join(also_in_window) + ".")
                         if also_in_window else "")
                      + " Buy signals show their size if taken.")
    guard_state = {
        "active": guard_active,
        "entry_blocked": entry_blocked,
        "reasons": guard_reasons,
        "clears": macro_clears if entry_blocked else None,
        "also_in_window": also_in_window,
        "name_blocks": name_blocks,
        "qqq_below_200d": qqq_below_200d,
        "qqq_close": round(qqq_close, 2) if qqq_close is not None else None,
        "qqq_200d": round(qqq_sma200, 2) if qqq_sma200 is not None else None,
        "calendar_ends": cal_ends,
        "note": guard_note,
    }

    def _guard_for(entry):
        """Guard state for one A-list entry: macro window plus its own
        earnings. Returns the dict the dashboard renders next to the Buy."""
        hit, clears = _name_guard(entry["ticker"])
        reasons = [f"{k} {_fmt(d)}" for d, k in macro_active]
        reasons += [f"own earnings {_fmt(d)}" for d in hit]
        blocked = entry_blocked or bool(hit)
        return {
            "entry_blocked": blocked,
            "reasons": reasons,
            "qqq_below_200d": qqq_below_200d,
            # A clears date only means something while this name is
            # actually blocked; otherwise there is no window to clear.
            "clears": (clears if hit else macro_clears) if blocked else None,
        }

    a_list = sorted(
        ({"ticker": e["ticker"], "grade": e["grade"], "conviction": e["conviction"],
          "action": e["action"],
          "paper_took_position": e.get("paper_took_position", False),
          # Size IF TAKEN alone as the sleeve's single position: the
          # sleeve's flat 20% allocation. For the held name this is its
          # actual size; for a Buy it is the size the signal would carry.
          # Shares are paper-notional (paper trade's $10,000 notional) at
          # the reset close, for scale only.
          "size_if_taken_pct_account": e["size_pct_account"],
          "size_if_taken_shares": e["size_shares"],
          "guard": _guard_for(e)}
         for e in names if e["grade"] in ("A", "A+")),
        key=lambda e: -e["conviction"],
    )

    # Attach the risk display (as of the last reset) to every name in the
    # grades view and to every A-list entry. Risk is supporting detail
    # under action + size — it changes nothing else. When the risk
    # computation failed, the value is None and the snapshot records the
    # error in risk_error.
    for e in names:
        e["risk"] = risk_by_ticker.get(e["ticker"])
    for e in a_list:
        e["risk"] = risk_by_ticker.get(e["ticker"])

    # Live grades as of the latest close — informational only.
    live_grades = [
        {"ticker": t, "grade": letter(row_live, j), "conviction": conviction(row_live, j)}
        for j, t in enumerate(h.UNIVERSE)
    ]

    # Daily grades as of the latest close (Ani's directive 2026-11-10:
    # live grading is DAILY, as in her repo desk; authorised build —
    # see files/daily-grading-build-2026-11-10.md). Per name: the grade
    # at the latest close, the prior session's grade, and the
    # transition action between them (same transition semantics as
    # completed_grades._transition_action). The reset-based fields
    # above stay — the resets remain the record and the paper tracks'
    # basis; the dashboard leads with this daily block.
    daily_grades = []
    for j, t in enumerate(h.UNIVERSE):
        now_g = letter(row_live, j)
        prev_g = letter(row_live - 1, j) if row_live >= 1 else None
        fund = _stance_at(ap["fund_stance"], row_live, j)
        value = _stance_at(ap["value_stance"], row_live, j)
        rot = _stance_at(ap["rot_stance"], row_live, j)
        sent = _stance_at(sent_st, row_live, j)
        vv = float(votes_v3[row_live, j])
        vv = vv if np.isfinite(vv) else 0.0
        pre = _pre_veto_ord(vv, sent == 1)
        capped = int(grades[row_live, j])
        veto_cap = {2: "A", 1: "B"}.get(capped) if capped < pre else None
        daily_grades.append({
            "ticker": t,
            "grade": now_g,
            "conviction": conviction(row_live, j),
            "prior_grade": prev_g,
            "action": cg._transition_action(
                prev_g in ("A", "A+"), now_g in ("A", "A+")),
            # Four analysts only: the technical analyst was removed
            # (adopted 2026-12-10, test #101). Its stance is not
            # emitted here — a removed analyst gets no row, not a 0.
            "stances": {"fund": fund, "value": value,
                        "rot": rot, "sent": sent},
            "veto_cap": veto_cap,
        })

    # ---- Analyst reasons (audit B1, 2026-12-09) ----
    # One plain-language reason sentence per analyst, emitted by the
    # builder so it survives every snapshot rebuild. Best-effort like
    # risk: if the reasons build fails, the snapshot is still written
    # and the failure is recorded (the pre-delivery guard flags the
    # missing reasons rather than passing silently).
    reasons_error = None
    try:
        import grade_reasons as gr
        grade_conv = {e["ticker"]: (e["grade"], e["conviction"])
                      for e in daily_grades}
        reasons_by_ticker, _reasons_date = gr.build_reasons(
            cal2, list(h.UNIVERSE), records, h.load_history, grade_conv)
        for e in daily_grades:
            e["reasons"] = reasons_by_ticker.get(e["ticker"], {})
    except Exception as e:  # keep the snapshot; the guard flags the gap
        reasons_error = f"analyst reasons failed: {e}"
        print(reasons_error)

    # ---- Rule-change crossings (audit B3, 2026-12-09) ----
    # A re-baseline that overwrites prior_grade erases a rule-change
    # crossing from the Today banner. Crossings are recorded in the
    # registry (files/h3-paper-trading/rule_change_crossings.json)
    # and carried into every snapshot; the registry is the record,
    # never the recomputed panels (which apply the current rule to
    # all of history by design).
    crossings = []
    try:
        with open(f"{BASE}/rule_change_crossings.json") as f:
            crossings = json.load(f).get("entries") or []
    except FileNotFoundError:
        crossings = []

    if held_at_reset:
        action_state = f"Holding {held_at_reset}"
        next_action = (
            f"Reset — re-grade all names; sell {held_at_reset} if below A, "
            f"else hold; buy the highest-conviction A name only if flat."
        )
    else:
        action_state = "Parked in SPY (sleeve flat)"
        next_action = (
            "Reset — re-grade all names; buy the highest-conviction A name "
            "at the sleeve's 20% allocation if any name grades A."
        )
    last_reset_action = None
    for r in reversed(rows):
        if r["is_reset"] == "1":
            last_reset_action = {
                "date": r["date"],
                "action": r["action"],
                "notes": r["notes"],
            }
            break

    snapshot = {
        "generated_at": pd.Timestamp.now(tz="America/New_York").isoformat(),
        "source": "Completed grades — C5-V3 (4 analysts: fundamental, "
                  "sentiment, value, rotation — the technical analyst "
                  "was removed 2026-12-10 by Ani's adoption of test "
                  "#101; value weight 3, SOFT veto over fundamental / "
                  "sentiment / value — one bearish analyst caps at A, "
                  "two or more cap at B); panels via "
                  "h3-paper-trading build_panels + DeepSeek tone layer "
                  "(tone_layer_deepseek/); paper block from the H3 "
                  "benchmark track ledger (frozen no-sentiment engine)",
        "grades_engine": "C5-V3 completed (DeepSeek tone, technical removed 2026-12-10)",
        "tone_stale": tone_stale,
        "tone_updated_at": tone_updated_at,
        "tone_status": pickup.get("status"),
        "latest_close": latest.strftime("%Y-%m-%d"),
        "last_reset": pd.Timestamp(last_reset).strftime("%Y-%m-%d"),
        "next_reset_projected": next_reset,
        "reset_anchor": "2022-10-03",
        "reset_every_sessions": RESET_EVERY,
        "display": (
            "Lead with ACTION + SIZE per name; the grade letter and "
            "conviction are the reason behind the action, not the headline. "
            "Actions are as of the last reset — grades drive action ONLY at "
            "resets. The per-name action comes from the GRADE itself: A + "
            "not held = Buy, A + held = Hold, below A + held = Sell, below "
            "A + not held = Wait. A Buy signal stands even when the paper "
            "sleeve is occupied. Sizes are in SHARES or % OF THE ACCOUNT, "
            "never dollars. Each Buy shows the size it would carry IF taken "
            "alone as the sleeve's single position (20% of account); the "
            "Buys are alternatives, not additive. No size is shown as "
            "decided for real holdings (IREN/QQQ); action+size applies to "
            "the paper trade, where sizes are defined. Predicted forward "
            "risk (vol and drawdown probability, as of the last reset) "
            "sits under action + size as supporting detail; it never "
            "changes an action or a size."
        ),
        "buy_sizes_note": (
            "Each Buy shows the size it would carry IF taken alone as the "
            "sleeve's single position: 20% of the account. These Buys are "
            "ALTERNATIVES, not additive — taking all of them would not mean "
            "100% of the account; the sleeve holds one position at 20%. "
            "Shares are paper-notional shares (the paper trade's $10,000 "
            "notional) at the reset close, shown for scale only — not shares "
            "of a real account and not a recommendation to buy. The paper "
            "trade itself holds only MU. Real-money decisions are Ani's own "
            "judgement."
        ),
        "guard_state": guard_state,
        "risk_note": (
            "Predicted 20-session forward risk, as of the last reset "
            f"({pd.Timestamp(last_reset).strftime('%Y-%m-%d')}; next reset "
            f"{next_reset}) — estimates, not guarantees. Forward vol is "
            "the trailing 20-session annualised realised vol (volatility "
            "persists; the risk test showed trailing ATR/vol matches or "
            "beats the 23-feature ridge, forward-vol IC 0.888). The "
            "drawdown probability is the risk test's exact tune-trained "
            "logistic P(drawdown worse than 15% over the next 20 "
            "sessions), AUC 0.786 out-of-sample. Risk sits under action + "
            "size as supporting detail, like the grade letter: it never "
            "changes an action, a size, or any rule, and it is not on its "
            "own a reason to buy, sell, or trim. What the backtest "
            "refuted was automatic sizing/exiting on these predictions — "
            "the predictions themselves are real information for Ani's "
            "own judgement."
        ),
        "risk_as_of": pd.Timestamp(last_reset).strftime("%Y-%m-%d"),
        "risk_next_reset": next_reset,
        "risk_error": risk_error,
        "signals_vs_paper": (
            "Two different things, labelled so they never look like a "
            "contradiction. The grades view is the PER-NAME SIGNAL from the "
            "grade: any name grading A shows Buy, even if the paper trade "
            "holds something else — a Buy here is a signal to consider. "
            "The paper-trade tracker is what the system ACTUALLY HOLDS: "
            "the paper sleeve holds one position at a time and takes only "
            "the highest-conviction A name when flat. `paper_took_position` "
            "on each name says whether the paper trade took that signal."
        ),
        "names_at_last_reset": names,
        "a_list_at_last_reset": a_list,
        "live_grades_informational": live_grades,
        "grades_as_of": latest.strftime("%Y-%m-%d"),
        "daily_grades": daily_grades,
        "rule_change_crossings": crossings,
        "reasons_error": reasons_error,
        "daily_grades_note": (
            "Daily completed grades (C5-V3, DeepSeek tone) as of the "
            "latest close — live grading is daily per Ani's directive "
            "(2026-11-10); the dashboard leads with these. Paper tracks "
            "remain reset-based; the reset fields above are the record. "
            "Each entry also carries the four analyst stances "
            "(stances: fund/value/rot/sent, -1/0/+1 — the technical "
            "analyst was removed Dec 10, 2026 by Ani's adoption of "
            "test #101) and veto_cap "
            "(the grade the soft veto capped at, A or B, or null) for "
            "the dashboard analyst breakdown, plus reasons (one "
            "plain-language sentence per analyst). rule_change_crossings "
            "preserves the pre-rule grade of any grade change caused by "
            "an adopted rule change (soft veto, Dec 9, 2026; technical "
            "analyst removed, Dec 10, 2026), so the "
            "Today banner can label it a rule change, not a market "
            "upgrade."
        ),
        "live_grades_note": (
            "Informational only. Grades drive action ONLY at resets (every 20 "
            "sessions). A mid-cycle grade change is not a buy or sell signal."
        ),
        "limitations": (
            "Completed grades (test #47, adopted 2026-11-10): the sentiment "
            "analyst reads EDGAR earnings releases via DeepSeek "
            "(deepseek-v4.1-flash-1017, local vLLM on Ani's Spark; "
            "release_tone/3 rubric verbatim; point-in-time by reaction "
            "date). A+ can fire. tone_expiry HARD is not applied (as in "
            "tests #41/#46). If the DeepSeek endpoint is unreachable at "
            "refresh time, the snapshot uses the last completed tone layer "
            "and flags tone_stale — no-sentiment grades are never "
            "substituted. Grade determination only — no sizing from the repo."
        ),
        "paper": {
            # Sizes in SHARES or % OF THE ACCOUNT, never dollars.
            "action_state": action_state,
            "next_action": next_action,
            "next_action_date": next_reset,
            "as_of": last["date"],
            "spy_leg": {
                "shares": round(float(last["spy_shares"]) + float(last["park_shares"]), 3),
                "pct_account": round(
                    (float(last["spy_shares"]) + float(last["park_shares"]))
                    * float(last["spy_close"]) / total_value * 100, 1
                ) if total_value else None,
            },
            "sleeve": {
                "ticker": sleeve_ticker,
                "shares": round(float(last["sleeve_shares"]), 3),
                "pct_account": sleeve_pct,
                "entry_date": sleeve_entry,
                "entry_px": sleeve_entry_px,
                "current_px": sleeve_px,
                "unrealised_pct": round(unrealised * 100, 1) if unrealised is not None else None,
            },
            "drawdown_pct": round(float(last["drawdown"]) * 100, 1),
            "last_reset_action": last_reset_action,
        },
        "fetch_notes": notes,
    }

    fd, tmp = tempfile.mkstemp(dir=BASE, prefix="grades.", suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(snapshot, f, indent=1)
    os.replace(tmp, OUT)
    print(f"wrote {OUT}")
    print(f"latest close {snapshot['latest_close']}, last reset {snapshot['last_reset']}, "
          f"next reset (projected) {next_reset}")
    print(f"paper: {action_state}, sleeve {sleeve_shares:.3f} shares ({sleeve_pct}% of account)")
    print(f"A-list at last reset: {[(g['ticker'], g['grade'], g['conviction'], g['action']) for g in a_list]}")
    mu = next((g for g in names if g["ticker"] == "MU"), None)
    print(f"MU at last reset: {mu}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
