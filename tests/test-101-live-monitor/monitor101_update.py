#!/usr/bin/env python3
"""Test #101 LIVE MONITOR — NEW (adopted) grade vs OLD (control) grade.

LOGGING ONLY. This script never changes any live file: it reads the live
grade snapshot (grades.json), the shared price caches and the challenger
VIX cache, rebuilds the grade panels through the same code path as the
#101 backtest, and writes ONLY inside this folder (ledger.csv, status.json,
signal101_log.csv, monitor101_state.md, log.md). It never touches
completed_grades.py, grades.json, the dashboard, any cron, or any live
signal, alert, or trading rule.

Background: test #101's verdict was DO NOT ADOPT (paired spread not
significant, t=0.61). On 2026-12-10 Ani overruled the verdict and adopted
the #101 repair LIVE. This monitor is the forward check on that decision:
it runs the adopted repair (NEW) and the pre-adoption rule (OLD) as two
paper arms on identical mechanics and logs the paired spread daily, so a
live failure can be caught and reverted on evidence instead of on a hunch.

Arms (identical sim mechanics — the #101 backtest's simulate(), per
session, so the paired spread measures the GRADE RULE ONLY):
  NEW — the adopted repair: top-10 eligible names by candidate
        (technical-removed) conviction at the signal close, conviction > 0;
        Builders (IREN, CRWV, NBIS, APLD, CIFR, WULF, CORZ, COHR) excluded;
        45 eligible names on the live 56-name universe (43 on the
        backtest's 54-name panel; AMZN/NFLX are eligible — they pass the
        group gate, which is defined by group, not by a frozen name list).
  OLD — the pre-adoption live rule (control): soft veto, all five analysts,
        A/A+ pool + top-20 conviction guard. Frozen in
        files/test-101-grade-repair/candidate_grades.py current_grades().
Sim (both arms): equal-weight rotation, max 20%/name, remainder QQQ,
rebalance only on pool-membership or brake-state change at the NEXT
adjusted open; live brake (QQQ raw close below its 200-day SMA or VIX
close >= 30 at the signal close -> park in QQQ); costs 10 bps one-way
(the backtest's primary); $10,000 notional each arm; inception at the
Dec 9, 2026 close; first session Dec 10, 2026. No close-reset (the
backtest's simulate holds shares across sessions).

Fidelity gates (a mismatch is a data flag, never silently reconciled):
  1. ADOPTION CHECK: the recomputed NEW (candidate) letters for the
     snapshot's latest close must match grades.json daily_grades exactly
     (0 letter mismatches, max |conviction| diff <= 0.001) AND the snapshot
     must be final for that close (generated_at after 16:00 ET on the
     close date). Until it passes, adoption_live stays false and NO session
     is processed — the monitor waits for the adoption to be reflected in
     the live snapshot. (A midday snapshot built from a partial bar must
     never confirm adoption or process a session: grades.json was
     generated 09:34 ET on 2026-12-10 from a partial bar — see DEFINITION.)
  2. STORED-vs-FRESH PENDING POOLS: the pending target (set at the end of
     the previous run) is re-derived from the fresh rebuild; on a mismatch
     the STORED pools are used (point-in-time discipline) and the break is
     logged prominently. (Tone-layer restatements are the known cause.)
  3. CONTROL GATES: completed_from_panels stance_check and ctrl_match must
     both pass, else the run aborts with no writes.

Completeness (per session d): the snapshot must be final for d
(generated_at after 16:00 ET on d); the VIX cache must hold the signal
close; QQQ/SPY bars for d must exist with finite open and close. A held
name with no close bar on d is carried at its prior close and flagged.
A target name with no finite close on d is excluded from the target
(the backtest's rule). Open fallback: if a traded name's adjusted open
is missing/non-finite or >20% away from its prior adjusted close, that
session executes at the close and is flagged (the backtest's open
fallback, via its alignment report, has no forward equivalent).

Signal log (signal101_log.csv): for each signal date once 20 sessions
have matured, the per-date 20d forward market-adj spreads — NEW
conviction-quartile spread (eligible universe) and OLD A/A+ minus C
bucket spread, plus each pool's 20d forward mean return (legs d/e/f of
the #101 bar, forward). First matured signal date: Dec 9, 2026 -> Jan 8,
2027 (20 sessions). Rows are frozen at maturity.

Revert condition (frozen — see DEFINITION.md for the full terms):
  first read 30 sessions (Mon 2027-01-25, status only);
  revert-eligible at >= 60 sessions (Tue 2027-03-09) iff the cumulative
  total-return gap (NEW - OLD) <= -10pp OR the paired daily spread
  Newey-West t (lag 10) <= -2. A trigger is flagged in status.json and
  the nightly log; the revert itself is Ani's decision and is never
  executed by this script.

Usage (from the goal workspace):
  python3 files/test-101-live-monitor/monitor101_update.py [--dry-run]
--dry-run verifies the grade path, fidelity checks and pending pools
without writing anything.
"""
import argparse
import csv
import json
import math
import os
import sys
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = os.path.dirname(HERE)
BASE = f"{FILES}/h3-paper-trading"
sys.path.insert(0, FILES)
sys.path.insert(0, BASE)
sys.path.insert(0, f"{FILES}/test-100-grade-fix")

import completed_grades as cg  # noqa: E402
import h3_paper_update as h  # noqa: E402
import importlib.util as _ilu

_spec = _ilu.spec_from_file_location(
    "cand101_grades", f"{FILES}/test-101-grade-repair/candidate_grades.py")
cand = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(cand)

LEDGER = os.path.join(HERE, "ledger.csv")
STATUS = os.path.join(HERE, "status.json")
SIGNAL_LOG = os.path.join(HERE, "signal101_log.csv")
STATE_MD = os.path.join(HERE, "monitor101_state.md")
LOG = os.path.join(HERE, "log.md")
SNAPSHOT = f"{BASE}/grades.json"
VIX_PATH = f"{FILES}/challenger-paper-trading/data/vix.csv"

NOTIONAL = 10000.0
COST_BPS = 0.0010            # 10 bps one-way (backtest primary)
MAX_W = 0.20
INCEPTION = "2026-12-09"    # cash at this close
FIRST_SESSION = "2026-12-10"
ETF_POOL_EXCLUDE = {"QQQ", "SCHD", "XLE"}
LETTER = {0: "C", 1: "B", 2: "A", 3: "A+"}
NW_LAG = 10
BOOT_REPS = 2000
BOOT_BLOCK = 10
BOOT_SEED = 42

READ_SESSIONS_STATUS = 30    # first read, status only
REVERT_MIN_SESSIONS = 60     # first revert-eligible read
REVERT_GAP_PP = -10.0        # cumulative total-return gap (NEW - OLD) <= -10pp
REVERT_T = -2.0              # paired spread NW t (lag 10) <= -2
WATCH_GAP_PP = -5.0          # early warning only, never a verdict
WATCH_DD_PP = 5.0            # NEW MaxDD worse than OLD by >= 5pp -> watch

LEDGER_COLS = ["date", "session", "brake", "signal_date", "new_pool",
               "old_pool", "new_value", "old_value", "new_day_return",
               "old_day_return", "paired_spread", "new_cum_return",
               "old_cum_return", "spread_cum_pp", "new_drawdown",
               "old_drawdown", "new_cost_today", "old_cost_today",
               "qqq_cum_return", "spy_cum_return", "new_action",
               "old_action", "notes"]
SIGNAL_COLS = ["signal_date", "brake", "new_pool_size", "old_pool_size",
               "new_quartile_spread_20d", "old_bucket_spread_20d",
               "new_pool_fwd20d", "old_pool_fwd20d", "n_new_top",
               "n_new_bot", "n_old_top", "n_old_bot", "notes"]

DRY_RUN = False


def log(msg):
    print(msg, flush=True)
    if DRY_RUN:
        return
    with open(LOG, "a") as f:
        f.write(msg + "\n")


def load_status():
    if os.path.exists(STATUS):
        with open(STATUS) as f:
            return json.load(f)
    return None


def save_status(st):
    if DRY_RUN:
        return
    with open(STATUS, "w") as f:
        json.dump(st, f, indent=1, default=str)


def append_ledger(row):
    if DRY_RUN:
        return
    df = pd.DataFrame([row], columns=LEDGER_COLS)
    if os.path.exists(LEDGER):
        df.to_csv(LEDGER, mode="a", header=False, index=False)
    else:
        df.to_csv(LEDGER, index=False)


def append_signal(row):
    if DRY_RUN:
        return
    df = pd.DataFrame([row], columns=SIGNAL_COLS)
    if os.path.exists(SIGNAL_LOG):
        df.to_csv(SIGNAL_LOG, mode="a", header=False, index=False)
    else:
        df.to_csv(SIGNAL_LOG, index=False)


# ------------------------------------------------------------- statistics --
def nw_se(x, lag):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    mu = x.mean()
    xc = x - mu
    g0 = float(np.dot(xc, xc) / n)
    var = g0
    for j in range(1, lag + 1):
        gj = float(np.dot(xc[j:], xc[:-j]) / n)
        var += 2.0 * (1.0 - j / (lag + 1.0)) * gj
    return math.sqrt(max(var, 0.0) / n), mu


def nw_t(x, lag):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 10:
        return float("nan"), float("nan"), len(x)
    m = float(x.mean())
    se, _ = nw_se(x, lag)
    return m, (m / se if se > 0 else float("nan")), len(x)


def block_bootstrap_ci(x, reps=BOOT_REPS, block=BOOT_BLOCK, seed=BOOT_SEED):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 10:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    nblocks = int(math.ceil(n / block))
    padded = np.concatenate([x, np.full(nblocks * block - n, np.nan)])
    blocks = padded.reshape(nblocks, block)
    means = np.empty(reps)
    for r in range(reps):
        idx = rng.integers(0, nblocks, size=nblocks)
        sample = blocks[idx].ravel()[:n]
        means[r] = np.nanmean(sample)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


# ------------------------------------------------------------------- data --
def read_snapshot():
    with open(SNAPSHOT) as f:
        snap = json.load(f)
    gen = pd.Timestamp(snap["generated_at"])
    latest_close = pd.Timestamp(snap["latest_close"])
    daily = {e["ticker"]: e for e in snap["daily_grades"]}
    return snap, gen, latest_close, daily


def snapshot_final_for(gen, d):
    """True iff the snapshot was generated after the 16:00 ET close on d.
    A midday snapshot built from a partial bar never qualifies."""
    deadline = pd.Timestamp(d).tz_localize("America/New_York") + pd.Timedelta(hours=16)
    return gen >= deadline


def adj_open_close(t, d):
    """(adjusted open, adjusted close) for ticker t on session d, from the
    shared + forward caches (read-only). None when the bar is missing."""
    df = h.load_history(t)
    if df is None or d not in df.index:
        return None, None
    row = df.loc[d]
    if pd.isna(row["Close"]) or pd.isna(row["Adj Close"]):
        return None, None
    adj_c = float(row["Adj Close"])
    if "Open" not in df.columns or pd.isna(row["Open"]):
        return None, adj_c
    adj_o = float(row["Open"]) * adj_c / float(row["Close"])
    return adj_o, adj_c


def read_vix():
    v = pd.read_csv(VIX_PATH, index_col=0, parse_dates=True)
    v.index = pd.to_datetime(v.index).tz_localize(None)
    return v["VIX_close"]


def brake_for(signal_date, qqq_close, qqq_sma200, vix):
    """The #101 sim brake at the signal close: QQQ raw close below its
    200-day SMA (raw closes) or VIX close >= 30 -> park in QQQ."""
    s = pd.Timestamp(signal_date)
    if s not in qqq_close.index or s not in vix.index:
        return None
    sma = qqq_sma200.loc[s]
    if pd.isna(sma):
        return True
    return bool(qqq_close.loc[s] < sma or vix.loc[s] >= 30.0)


# ------------------------------------------------------------ grade build --
def rebuild_grades(latest):
    """The #101 backtest's grade path, on the live universe, read-only.
    Returns (cal2, g_cur, c_cur, g_cand, c_cand, uni, uix, pool_names,
    valid_mask, cur_pool_mat, cand_pool_mat). Raises on a control failure."""
    cal2, grades_ns, _conv_ns, uix2 = h.build_panels(latest)
    records, _cov = cg.load_tone_records(list(h.UNIVERSE))
    comp = cg.completed_from_panels(cal2, list(h.UNIVERSE),
                                    h.LAST_ANALYST_PANELS, records,
                                    ctrl_grades=grades_ns)
    if not comp["stance_check"] or comp["ctrl_match"] is not True:
        raise RuntimeError(
            f"completed-grades control check failed "
            f"(stance_check={comp['stance_check']}, "
            f"ctrl_match={comp['ctrl_match']})")
    fp = h.LAST_ANALYST_PANELS
    st5 = {"fundamental": fp["fund_stance"], "technical": fp["tech_stance"],
           "value": fp["value_stance"], "rotation": fp["rot_stance"],
           "sentiment": comp["s_st"]}
    cv5 = {"fundamental": h.conviction_from_ranks(h.percentile_rank(fp["fund_score"])),
           "technical": h.conviction_from_ranks(h.percentile_rank(fp["tech_score"])),
           "value": h.conviction_from_ranks(h.percentile_rank(fp["value_score"])),
           "rotation": h.conviction_from_ranks(h.percentile_rank(fp["rot_score"])),
           "sentiment": comp["s_cv"]}
    g_cur, _v, c_cur, _w = cand.current_grades(st5, cv5)
    g_cand, _v, c_cand, _w = cand.candidate_grades(st5, cv5)
    uni = list(h.UNIVERSE)
    uix = {t: j for j, t in enumerate(uni)}
    pool_names = [t for t in uni if t not in ETF_POOL_EXCLUDE]
    pool_j = [uix[t] for t in pool_names]
    valid = cand.eligible_mask(pool_names)
    cur_pool_mat = cand.letter_pool_matrix(g_cur[:, pool_j], c_cur[:, pool_j])
    cand_pool_mat = cand.candidate_pool_matrix(c_cand[:, pool_j], pool_names, valid)
    return {"cal2": cal2, "g_cur": g_cur, "c_cur": c_cur,
            "g_cand": g_cand, "c_cand": c_cand, "uni": uni, "uix": uix,
            "pool_names": pool_names, "valid": valid,
            "cur_pool_mat": cur_pool_mat, "cand_pool_mat": cand_pool_mat,
            "s_st": comp["s_st"]}


def pools_at(gr, signal_date):
    """(NEW pool, OLD pool) sets for a signal date, from the rebuild."""
    cal_dates = [d.date() for d in gr["cal2"]]
    i = cal_dates.index(pd.Timestamp(signal_date).date())
    pn = gr["pool_names"]
    new_pool = {t for t, m in zip(pn, gr["cand_pool_mat"][i]) if m}
    old_pool = {t for t, m in zip(pn, gr["cur_pool_mat"][i]) if m}
    return new_pool, old_pool, i


# --------------------------------------------------------------- sessions --
def exec_prices_for(names, d, prev_close):
    """Adjusted open prices for execution, with the close fallback.
    Returns (prices dict, use_close flag, notes list)."""
    prices, notes = {}, []
    use_close = False
    for t in names:
        ao, ac = adj_open_close(t, d)
        if ao is None or not np.isfinite(ao):
            use_close = True
            notes.append(f"{t}: no open bar; executing at close")
            prices[t] = ac
        elif prev_close.get(t) is not None and np.isfinite(prev_close[t]) \
                and abs(ao / prev_close[t] - 1.0) > 0.20:
            use_close = True
            notes.append(f"{t}: open {ao:.2f} >20% from prior close "
                         f"{prev_close[t]:.2f}; executing at close")
            prices[t] = ac
        else:
            prices[t] = ao
    return prices, use_close, notes


def process_arm(arm_state, target, d, prev_date):
    """One session step for one arm — the #101 backtest simulate() loop
    body, verbatim mechanics. target = set of stock tickers (empty =
    park in QQQ). Returns (day_return, cost, action, notes, new_holdings,
    new_total, new_cur_set)."""
    holdings = {t: float(sh) for t, sh in arm_state["holdings"].items()}
    V_in = float(arm_state["total_value"])
    cur_set = set(arm_state["cur_set"])
    notes = []

    # closes on d for every name we may touch; a held name with no bar is
    # carried at its prior close and flagged (challenger convention).
    close_px, prev_close = {}, {}
    for t in set(holdings) | target | {"QQQ"}:
        ao, ac = adj_open_close(t, d)
        _, pc = adj_open_close(t, prev_date)
        prev_close[t] = pc
        if ac is None or not np.isfinite(ac):
            if t in holdings:
                if pc is not None and np.isfinite(pc):
                    close_px[t] = pc
                    notes.append(f"{t}: no close bar {d.date()}; carried at "
                                 f"prior close {pc:.2f}")
                else:
                    close_px[t] = 0.0
                    notes.append(f"{t}: no close bar {d.date()} and no "
                                 f"prior close; valued at 0.0")
            else:
                continue
        else:
            close_px[t] = ac
    # a target name with no finite close on d is excluded (backtest rule)
    target = {t for t in target if t in close_px}

    def value_at(px_map):
        return sum(sh * px_map[t] for t, sh in holdings.items()
                   if t in px_map)

    if target == cur_set:
        v_next = value_at(close_px)
        action = "HOLD"
        new_holdings = holdings
        cost = 0.0
    else:
        action = "REBALANCE"
        exec_names = set(target) | cur_set | {"QQQ"}
        exec_px, use_close, enotes = exec_prices_for(
            [t for t in exec_names if t in close_px], d, prev_close)
        notes += enotes
        # execution price per name: open (or close on fallback); a held
        # name missing from exec_px (no bar at all) is valued at its
        # carried close for the rebalance.
        def px_exec(t):
            if t in exec_px and exec_px[t] is not None and np.isfinite(exec_px[t]):
                return exec_px[t]
            return close_px[t]
        cur_val = {t: sh * px_exec(t) for t, sh in holdings.items()}
        V_exec = sum(cur_val.values())
        n_t = len(target)
        w = {}
        if n_t == 0:
            w = {"QQQ": 1.0}
        else:
            each = min(MAX_W, 1.0 / n_t)
            for t in target:
                w[t] = each
            w["QQQ"] = max(0.0, 1.0 - each * n_t)
        cost = 0.0
        for _ in range(5):
            tgt_val = {t: w[t] * (V_exec - cost) for t in w}
            delta = {t: tgt_val.get(t, 0.0) - cur_val.get(t, 0.0)
                     for t in set(tgt_val) | set(cur_val)}
            new_cost = COST_BPS * sum(abs(v) for v in delta.values())
            if abs(new_cost - cost) < 1e-12:
                cost = new_cost
                break
            cost = new_cost
        tgt_val = {t: w[t] * (V_exec - cost) for t in w}
        new_holdings = {}
        for t, dv in tgt_val.items():
            if dv <= 0:
                continue
            new_holdings[t] = dv / px_exec(t)
        if use_close:
            notes.append("executed at CLOSE (open fallback)")
        v_next = sum(sh * close_px[t] for t, sh in new_holdings.items()
                     if t in close_px)
    day_ret = v_next / V_in - 1.0 if V_in > 0 else 0.0
    return {"day_return": float(day_ret), "cost": float(cost),
            "action": action, "notes": notes, "holdings": new_holdings,
            "total": float(v_next), "cur_set": set(target)}


def initial_status(qqq_close_ref, spy_close_ref):
    qqq_sh = NOTIONAL / qqq_close_ref
    def _arm():
        return {"holdings": {"QQQ": qqq_sh}, "total_value": NOTIONAL,
                "peak_value": NOTIONAL, "drawdown": 0.0, "cost_total": 0.0,
                "cur_set": []}
    return {
        "inception_date": INCEPTION,
        "first_session": FIRST_SESSION,
        "notional": NOTIONAL,
        "cost_bps": COST_BPS,
        "last_processed_date": None,
        "sessions_since_start": 0,
        "arms": {"NEW": _arm(), "OLD": _arm()},
        "pending": None,
        "adoption_live": False,
        "adoption_checked_at": None,
        "adoption_first_live_date": None,
        "revert": {"status": "none", "reason": "", "triggered_date": None},
        "watch": {"status": "none", "reason": ""},
        "data_status": "initialised",
        "consecutive_data_failures": 0,
        "ref_close_2026-12-09": {"QQQ": qqq_close_ref, "SPY": spy_close_ref},
        "notes": [],
    }


# ------------------------------------------------------------------ reads --
def paired_stats():
    """Running paired-spread statistics from the ledger (same functions as
    the #101 backtest: Newey-West t lag 10, block bootstrap CI)."""
    if not os.path.exists(LEDGER):
        return None
    led = pd.read_csv(LEDGER)
    led = led[led["session"] > 0]
    if len(led) == 0:
        return None
    spread = led["paired_spread"].astype(float).values
    new_tot = float(led.iloc[-1]["new_cum_return"])
    old_tot = float(led.iloc[-1]["old_cum_return"])
    m, t, n = nw_t(spread, NW_LAG)
    lo, hi = block_bootstrap_ci(spread)
    new_rets = led["new_day_return"].astype(float).values
    old_rets = led["old_day_return"].astype(float).values
    def _sh(r):
        r = r[np.isfinite(r)]
        return float(r.mean() / r.std(ddof=1) * math.sqrt(252)) \
            if len(r) > 2 and r.std(ddof=1) > 0 else float("nan")
    return {"n_sessions": int(len(led)),
            "new_total": new_tot, "old_total": old_tot,
            "gap_pp": float((new_tot - old_tot) * 100.0),
            "spread_mean_daily": float(m) if np.isfinite(m) else None,
            "spread_nw_t": float(t) if np.isfinite(t) else None,
            "spread_boot_ci_95": [lo, hi],
            "new_sharpe": _sh(new_rets), "old_sharpe": _sh(old_rets),
            "new_maxdd": float(led["new_drawdown"].astype(float).min()),
            "old_maxdd": float(led["old_drawdown"].astype(float).min())}


def evaluate_revert(st, stats):
    """Frozen revert rule. Returns (revert_status, revert_reason,
    watch_status, watch_reason). No verdict before 60 sessions."""
    if stats is None:
        return "none", "", "none", ""
    n = stats["n_sessions"]
    gap = stats["gap_pp"]
    t = stats["spread_nw_t"]
    watch, wreason = "none", ""
    if n >= 10 and (gap <= WATCH_GAP_PP or
                    stats["new_maxdd"] <= stats["old_maxdd"] - WATCH_DD_PP / 100.0):
        watch = "WATCH"
        wreason = (f"at {n} sessions: gap {gap:+.2f}pp and/or NEW MaxDD "
                   f"{stats['new_maxdd']:.2%} vs OLD "
                   f"{stats['old_maxdd']:.2%} (watch threshold gap "
                   f"{WATCH_GAP_PP:+.0f}pp / DD {WATCH_DD_PP:.0f}pp) — "
                   f"early warning only, no verdict before "
                   f"{REVERT_MIN_SESSIONS} sessions")
    if n < REVERT_MIN_SESSIONS:
        return "none", "", watch, wreason
    if gap <= REVERT_GAP_PP:
        return ("TRIGGERED",
                f"at {n} sessions: cumulative total-return gap "
                f"(NEW - OLD) {gap:+.2f}pp <= {REVERT_GAP_PP:+.0f}pp",
                watch, wreason)
    if t is not None and t <= REVERT_T:
        return ("TRIGGERED",
                f"at {n} sessions: paired daily spread NW t (lag 10) "
                f"{t:+.2f} <= {REVERT_T:+.1f}",
                watch, wreason)
    return "none", "", watch, wreason


def write_state_md(st, stats):
    if DRY_RUN:
        return
    n = stats["n_sessions"] if stats else 0
    lines = ["# Test #101 live monitor — NEW (adopted) grade vs OLD (control)",
             "",
             "Logging only. The adopted #101 repair (NEW) vs the pre-adoption",
             "live rule (OLD), identical sim mechanics, $10,000 notional each,",
             "inception Dec 9, 2026 close, first session Dec 10, 2026.",
             "",
             f"Sessions logged: **{n}**",
             f"Adoption live in snapshot: **{st['adoption_live']}**"
             + (f" (first live: {st['adoption_first_live_date']})"
                if st.get("adoption_first_live_date") else ""),
             f"Revert status: **{st['revert']['status']}**"
             + (f" — {st['revert']['reason']}" if st['revert']['reason'] else ""),
             f"Watch status: **{st['watch']['status']}**"
             + (f" — {st['watch']['reason']}" if st['watch']['reason'] else ""),
             ""]
    if stats:
        lo, hi = stats["spread_boot_ci_95"]
        lines += [
            "## Running paired spread (NEW - OLD)",
            "",
            f"- Cumulative total return: NEW **{stats['new_total']:+.2%}** vs "
            f"OLD **{stats['old_total']:+.2%}** — gap "
            f"**{stats['gap_pp']:+.2f}pp**",
            f"- Paired daily spread: mean "
            f"{stats['spread_mean_daily'] * 100:+.4f}%/day"
            if stats["spread_mean_daily"] is not None else
            "- Paired daily spread: mean n/a (n < 10)",
            f"- NW t (lag 10): "
            f"{stats['spread_nw_t']:+.2f}" if stats["spread_nw_t"] is not None
            else "- NW t (lag 10): n/a (n < 10)",
            f"- Bootstrap 95% CI (daily spread): "
            f"[{lo:+.4%}, {hi:+.4%}]" if np.isfinite(lo) else
            "- Bootstrap 95% CI (daily spread): n/a (n < 10)",
            f"- Sharpe: NEW {stats['new_sharpe']:.2f} vs OLD "
            f"{stats['old_sharpe']:.2f}",
            f"- Max drawdown: NEW {stats['new_maxdd']:.2%} vs OLD "
            f"{stats['old_maxdd']:.2%}",
            "",
        ]
    lines += [
        "## Read schedule (frozen)",
        "",
        "- First read: 30 sessions, Mon 2027-01-25 — STATUS ONLY, no verdict.",
        "- Revert-eligible read: 60 sessions, Tue 2027-03-09.",
        "- Full read: 120 sessions, Thu 2027-06-03.",
        "",
        "## Revert condition (frozen)",
        "",
        f"At >= {REVERT_MIN_SESSIONS} sessions, REVERT RECOMMENDED iff "
        f"either: (a) cumulative total-return gap (NEW - OLD) <= "
        f"{REVERT_GAP_PP:+.0f}pp, or (b) paired daily spread NW t (lag 10) "
        f"<= {REVERT_T:+.1f}. A trigger is a recommendation only — the "
        "revert itself is Ani's decision; this monitor never changes live "
        "grade logic. Before 60 sessions there is no verdict: a gap "
        f"<= {WATCH_GAP_PP:+.0f}pp or a NEW MaxDD >= {WATCH_DD_PP:.0f}pp "
        "worse than OLD only raises WATCH.",
        "",
        "## Power caveat (honest)",
        "",
        "At the backtest's observed paired spread (+0.0139%/day, NW SE "
        "0.0227%/day, n=1,050), a t of 2 needs ~11,000 sessions. The "
        "revert bar is therefore deliberately a LARGE-failure bar: it fires "
        "only on a clear live breakdown, not on noise. A small negative "
        "drift over 60 sessions is a warning that extends the read, not a "
        "revert. The signal legs (20d conviction-quartile spread, pool "
        "quality) are logged in signal101_log.csv for the read; they are "
        "not part of the revert trigger.",
        "",
        f"Last run: {pd.Timestamp.now(tz='America/New_York').isoformat()}",
        f"Last processed date: {st.get('last_processed_date')}",
        f"Data status: {st.get('data_status')}",
    ]
    with open(STATE_MD, "w") as f:
        f.write("\n".join(lines) + "\n")


# ------------------------------------------------------------ signal fill --
def fill_signal_rows(gr, cal2):
    """Fill matured 20d signal rows (one per signal date, once 20 sessions
    have passed). Same definitions as the #101 backtest's leg (d)/(e)/(f)
    computations, single-date. Returns the number of rows appended."""
    if not os.path.exists(LEDGER):
        return 0
    led = pd.read_csv(LEDGER)
    done = set()
    if os.path.exists(SIGNAL_LOG):
        done = set(pd.read_csv(SIGNAL_LOG)["signal_date"].astype(str))
    cal = list(cal2)
    pos = {d.date(): i for i, d in enumerate(cal)}
    # forward closes: adjusted closes per pool name + QQQ, on the panel cal
    pn = gr["pool_names"]
    adjC = {}
    for t in pn + ["QQQ"]:
        df = h.load_history(t)
        adjC[t] = df["Adj Close"].reindex(cal).values.astype(float)
    qqq_f = adjC["QQQ"]
    appended = 0
    for _, row in led[led["session"] > 0].iterrows():
        sig = str(row["signal_date"])
        if sig in done:
            continue
        sdate = pd.Timestamp(sig).date()
        if sdate not in pos:
            continue
        i = pos[sdate]
        if i + 20 >= len(cal):
            continue  # not matured yet
        # 20d forward market-adj returns per pool name
        fwd = {}
        for t in pn:
            a0, a1 = adjC[t][i], adjC[t][i + 20]
            q0, q1 = qqq_f[i], qqq_f[i + 20]
            if np.isfinite(a0) and np.isfinite(a1) and a0 > 0 \
                    and np.isfinite(q0) and np.isfinite(q1) and q0 > 0:
                fwd[t] = (a1 / a0 - 1.0) - (q1 / q0 - 1.0)
        # NEW: conviction-quartile spread over eligible names
        c_cand = gr["c_cand"][i]
        elig = [t for t, m in zip(pn, gr["valid"]) if m]
        cc = np.array([c_cand[gr["uix"][t]] for t in elig])
        ff = np.array([fwd.get(t, np.nan) for t in elig])
        ok = np.isfinite(cc) & np.isfinite(ff)
        new_q = ""
        n_top = n_bot = 0
        if ok.sum() >= 10:
            q75, q25 = np.nanpercentile(cc[ok], [75, 25])
            top = ff[ok][cc[ok] >= q75]
            bot = ff[ok][cc[ok] <= q25]
            if len(top) >= 3 and len(bot) >= 3:
                new_q = round(float(top.mean() - bot.mean()), 6)
                n_top, n_bot = len(top), len(bot)
        # OLD: A/A+ minus C bucket spread (full pool names)
        g_cur = gr["g_cur"][i]
        top_o = [fwd[t] for t in pn
                 if g_cur[gr["uix"][t]] >= 2 and t in fwd]
        bot_o = [fwd[t] for t in pn
                 if g_cur[gr["uix"][t]] == 0 and t in fwd]
        old_b = ""
        if len(top_o) >= 3 and len(bot_o) >= 3:
            old_b = round(float(np.mean(top_o) - np.mean(bot_o)), 6)
        # pool 20d forward means (leg f)
        def _pool_list(v):
            if pd.isna(v) or str(v).strip() == "":
                return []
            return [t for t in str(v).split(";") if t]
        new_pool = _pool_list(row["new_pool"])
        old_pool = _pool_list(row["old_pool"])
        new_pf = round(float(np.mean([fwd[t] for t in new_pool if t in fwd])), 6) \
            if any(t in fwd for t in new_pool) else ""
        old_pf = round(float(np.mean([fwd[t] for t in old_pool if t in fwd])), 6) \
            if any(t in fwd for t in old_pool) else ""
        notes = ""
        if new_q == "" or old_b == "":
            notes = "insufficient names for one spread cell"
        brake_val = str(row["brake"]).strip().lower() == "true"
        append_signal({
            "signal_date": sig, "brake": brake_val,
            "new_pool_size": len(new_pool), "old_pool_size": len(old_pool),
            "new_quartile_spread_20d": new_q, "old_bucket_spread_20d": old_b,
            "new_pool_fwd20d": new_pf, "old_pool_fwd20d": old_pf,
            "n_new_top": n_top, "n_new_bot": n_bot,
            "n_old_top": len(top_o), "n_old_bot": len(bot_o),
            "notes": notes})
        appended += 1
    return appended


# -------------------------------------------------------------------- main --
def _main_inner():
    global DRY_RUN
    st = load_status()
    snap, gen, latest_close, daily = read_snapshot()
    log(f"## monitor101 run {pd.Timestamp.now(tz='America/New_York').strftime('%Y-%m-%d %H:%M ET')}")
    log(f"- snapshot: latest_close {latest_close.date()}, generated_at "
        f"{gen.strftime('%Y-%m-%d %H:%M ET')}")

    # ---- grade rebuild (read-only) + control gates
    try:
        gr = rebuild_grades(latest_close)
    except Exception as e:  # noqa: BLE001
        log(f"- GRADE REBUILD FAILED: {e}; no writes this run.")
        if st is not None:
            st["data_status"] = f"grade_rebuild_failed: {e}"
            st["consecutive_data_failures"] = int(st["consecutive_data_failures"]) + 1
            save_status(st)
        return 1
    log(f"- grade rebuild ok ({len(gr['cal2'])} panel rows through "
        f"{latest_close.date()}); pool names {len(gr['pool_names'])}, "
        f"eligible {int(gr['valid'].sum())}")

    # ---- adoption fidelity check (NEW arm vs the live snapshot)
    cal_dates = [d.date() for d in gr["cal2"]]
    row_live = cal_dates.index(latest_close.date())
    mism = 0
    max_conv_diff = 0.0
    for j, t in enumerate(gr["uni"]):
        if LETTER[int(gr["g_cand"][row_live, j])] != daily[t]["grade"]:
            mism += 1
        max_conv_diff = max(max_conv_diff,
                            abs(float(gr["c_cand"][row_live, j]) - daily[t]["conviction"]))
    final = snapshot_final_for(gen, latest_close.date())
    adoption_ok = (mism == 0 and max_conv_diff <= 0.001 and final)
    log(f"- adoption fidelity: NEW vs grades.json @ {latest_close.date()}: "
        f"{mism} letter mismatches, max |conv| diff {max_conv_diff:.4f}, "
        f"snapshot final: {final} -> adoption_live={adoption_ok}")
    if st is None:
        # ---- initialise (first run): inception row, pending Dec 9 pools
        qqq_hist = h.load_history("QQQ")
        spy_hist = h.load_history("SPY")
        ref_d = pd.Timestamp(INCEPTION)
        st = initial_status(float(qqq_hist["Adj Close"].loc[ref_d]),
                            float(spy_hist["Adj Close"].loc[ref_d]))
        st["adoption_live"] = bool(adoption_ok)
        st["adoption_checked_at"] = pd.Timestamp.now(tz="America/New_York").isoformat()
        if adoption_ok:
            st["adoption_first_live_date"] = latest_close.strftime("%Y-%m-%d")
        # pending target from the Dec 9 signal close
        new_pool, old_pool, _i = pools_at(gr, INCEPTION)
        qqq_close = qqq_hist["Close"]
        qqq_sma200 = qqq_close.rolling(200).mean()
        vix = read_vix()
        br = brake_for(INCEPTION, qqq_close, qqq_sma200, vix)
        if br is None:
            st["pending"] = None
            log("- brake data missing for the Dec 9 signal close; pending "
                "target left unset (the session loop will re-derive it).")
        else:
            st["pending"] = {"signal_date": INCEPTION,
                             "new_pool": sorted(new_pool),
                             "old_pool": sorted(old_pool), "brake": bool(br)}
        save_status(st)
        append_ledger({
            "date": INCEPTION, "session": 0, "brake": "", "signal_date": "",
            "new_pool": "", "old_pool": "",
            "new_value": NOTIONAL, "old_value": NOTIONAL,
            "new_day_return": 0.0, "old_day_return": 0.0, "paired_spread": 0.0,
            "new_cum_return": 0.0, "old_cum_return": 0.0, "spread_cum_pp": 0.0,
            "new_drawdown": 0.0, "old_drawdown": 0.0,
            "new_cost_today": 0.0, "old_cost_today": 0.0,
            "qqq_cum_return": 0.0, "spy_cum_return": 0.0,
            "new_action": "INCEPTION", "old_action": "INCEPTION",
            "notes": "Test #101 live monitor initialised: $10,000 notional "
                     "per arm in QQQ at the Dec 9, 2026 close. NEW = adopted "
                     "#101 repair (top-10 eligible by candidate conviction, "
                     "Builders excluded); OLD = pre-adoption live rule "
                     "(soft veto, A/A+ pool + top-20 guard). First session "
                     "Dec 10, 2026.",
        })
        log(f"- INITIALISED: inception {INCEPTION}, pending signal pools "
            f"NEW {len(new_pool)} / OLD {len(old_pool)}, brake="
            f"{'ON' if br else ('OFF' if br is not None else 'UNKNOWN (data missing)')}."
            )
        log(f"- adoption_live={adoption_ok} "
            f"({'adoption reflected in snapshot' if adoption_ok else 'adoption NOT yet reflected in live snapshot — sessions will defer until it is'})")
        write_state_md(st, None)
        print("INITIALISED", flush=True)
        if not adoption_ok:
            return 0
        # fall through to process sessions below (adoption already live)
    else:
        st["adoption_live"] = bool(adoption_ok)
        st["adoption_checked_at"] = pd.Timestamp.now(tz="America/New_York").isoformat()
        if adoption_ok and not st.get("adoption_first_live_date"):
            st["adoption_first_live_date"] = latest_close.strftime("%Y-%m-%d")
        save_status(st)

    if not adoption_ok:
        log("- ADOPTION NOT LIVE in the snapshot yet: deferring session "
            "processing (no ledger rows written). The monitor waits for the "
            "live snapshot to reflect the adopted repair.")
        st["data_status"] = "waiting_for_adoption"
        save_status(st)
        write_state_md(st, paired_stats())
        return 0

    # ---- process unprocessed sessions in order
    cal = h.trading_calendar()
    last_done = (pd.Timestamp(st["last_processed_date"])
                 if st["last_processed_date"] else pd.Timestamp(INCEPTION))
    pending_dates = [d for d in cal
                     if d > last_done and d <= latest_close
                     and d > pd.Timestamp(INCEPTION)]
    # only sessions whose snapshot is final (generated after that close)
    pending_dates = [d for d in pending_dates
                     if snapshot_final_for(gen, d.date())]
    if not pending_dates:
        st["data_status"] = "ok_no_new_session"
        save_status(st)
        write_state_md(st, paired_stats())
        print("NO_NEW_SESSION", flush=True)
        return 0

    qqq_hist = h.load_history("QQQ")
    spy_hist = h.load_history("SPY")
    qqq_close = qqq_hist["Close"]
    qqq_sma200 = qqq_close.rolling(200).mean()
    vix = read_vix()
    ref = st["ref_close_2026-12-09"]
    processed = []
    for d in pending_dates:
        dstr = d.strftime("%Y-%m-%d")
        prev = cal[cal < d][-1]
        prev_str = prev.strftime("%Y-%m-%d")
        # completeness: QQQ/SPY bars + VIX for the signal date
        ao_q, ac_q = adj_open_close("QQQ", d)
        ao_s, ac_s = adj_open_close("SPY", d)
        if ac_q is None or ac_s is None:
            st["consecutive_data_failures"] = int(st["consecutive_data_failures"]) + 1
            st["data_status"] = f"deferred_{dstr}_bars_missing"
            save_status(st)
            log(f"- {dstr}: QQQ/SPY bars incomplete; session deferred.")
            return 0
        pend = st["pending"]
        if pend is None or pend["signal_date"] != prev_str:
            # Re-derive the pending target from the signal close (covers
            # the case where a run ended before setting it, e.g. brake
            # data was missing). If the data is still missing, defer.
            try:
                rn, ro, _i = pools_at(gr, prev_str)
                rb = brake_for(prev_str, qqq_close, qqq_sma200, vix)
            except Exception as e:  # noqa: BLE001
                log(f"- {dstr}: cannot re-derive pending target for "
                    f"signal {prev_str}: {e}; session deferred.")
                st["data_status"] = f"deferred_{dstr}_pending_rederive"
                save_status(st)
                return 0
            if rb is None:
                log(f"- {dstr}: VIX/QQQ data missing for signal "
                    f"{prev_str}; session deferred.")
                st["data_status"] = f"deferred_{dstr}_brake_data"
                save_status(st)
                return 0
            pend = {"signal_date": prev_str, "new_pool": sorted(rn),
                    "old_pool": sorted(ro), "brake": bool(rb)}
            st["pending"] = pend
            log(f"- {dstr}: pending target re-derived for signal "
                f"{prev_str} (was missing).")
        # fidelity: stored pending pools vs the fresh rebuild
        fresh_new, fresh_old, _i = pools_at(gr, prev_str)
        if set(pend["new_pool"]) != fresh_new or set(pend["old_pool"]) != fresh_old:
            log(f"- FIDELITY FLAG {prev_str}: stored pending pools differ "
                f"from the fresh rebuild (tone-layer restatement or rule "
                f"change?) — using the STORED pools (point-in-time "
                f"discipline). Stored NEW {sorted(pend['new_pool'])} vs "
                f"fresh {sorted(fresh_new)}; stored OLD "
                f"{sorted(pend['old_pool'])} vs fresh {sorted(fresh_old)}.")
            st.setdefault("notes", []).append(
                f"{dstr}: pending-pool fidelity break at signal {prev_str}")
        # brake for the signal date (stored value is authoritative; the
        # fresh value is a cross-check)
        br_fresh = brake_for(prev_str, qqq_close, qqq_sma200, vix)
        if br_fresh is None:
            log(f"- {dstr}: VIX/QQQ data missing for signal {prev_str}; "
                f"session deferred.")
            st["data_status"] = f"deferred_{dstr}_brake_data"
            save_status(st)
            return 0
        if bool(br_fresh) != bool(pend["brake"]):
            log(f"- FIDELITY FLAG {prev_str}: stored brake "
                f"{pend['brake']} vs fresh {br_fresh} — using the STORED "
                f"brake.")
            st.setdefault("notes", []).append(
                f"{dstr}: brake fidelity break at signal {prev_str}")
        brake = bool(pend["brake"])
        new_target = set(pend["new_pool"]) if not brake else set()
        old_target = set(pend["old_pool"]) if not brake else set()

        outs = {}
        for arm, tgt in (("NEW", new_target), ("OLD", old_target)):
            astate = st["arms"][arm]
            outs[arm] = process_arm(astate, set(tgt), d, prev)
            na = outs[arm]
            astate["holdings"] = {t: sh for t, sh in na["holdings"].items()}
            astate["total_value"] = na["total"]
            astate["peak_value"] = max(float(astate["peak_value"]), na["total"])
            astate["drawdown"] = na["total"] / float(astate["peak_value"]) - 1.0
            astate["cost_total"] = float(astate["cost_total"]) + na["cost"]
            astate["cur_set"] = sorted(na["cur_set"])
        st["sessions_since_start"] = int(st["sessions_since_start"]) + 1
        st["last_processed_date"] = dstr
        st["data_status"] = "ok"
        st["consecutive_data_failures"] = 0
        # pending target for the NEXT session, from this close
        nn, oo, _i = pools_at(gr, dstr)
        br_next = brake_for(dstr, qqq_close, qqq_sma200, vix)
        if br_next is None:
            log(f"- {dstr}: processed, but VIX/QQQ data missing for the "
                f"next signal date; pending target left unset (next run "
                f"will set it).")
            st["pending"] = None
        else:
            st["pending"] = {"signal_date": dstr, "new_pool": sorted(nn),
                             "old_pool": sorted(oo), "brake": bool(br_next)}
        spy_cum = float(spy_hist["Adj Close"].loc[d]) / ref["SPY"] - 1.0
        qqq_cum = float(qqq_hist["Adj Close"].loc[d]) / ref["QQQ"] - 1.0
        notes = []
        if brake:
            notes.append("brake ON at signal close — both arms parked in QQQ")
        for arm in ("NEW", "OLD"):
            notes += [f"{arm}: {n}" for n in outs[arm]["notes"]]
        append_ledger({
            "date": dstr, "session": st["sessions_since_start"],
            "brake": brake, "signal_date": prev_str,
            "new_pool": ";".join(sorted(new_target)) if not brake else ";".join(sorted(pend["new_pool"])),
            "old_pool": ";".join(sorted(old_target)) if not brake else ";".join(sorted(pend["old_pool"])),
            "new_value": round(outs["NEW"]["total"], 2),
            "old_value": round(outs["OLD"]["total"], 2),
            "new_day_return": round(outs["NEW"]["day_return"], 6),
            "old_day_return": round(outs["OLD"]["day_return"], 6),
            "paired_spread": round(outs["NEW"]["day_return"] - outs["OLD"]["day_return"], 6),
            "new_cum_return": round(outs["NEW"]["total"] / NOTIONAL - 1.0, 6),
            "old_cum_return": round(outs["OLD"]["total"] / NOTIONAL - 1.0, 6),
            "spread_cum_pp": round((outs["NEW"]["total"] - outs["OLD"]["total"]) / NOTIONAL * 100.0, 4),
            "new_drawdown": round(st["arms"]["NEW"]["drawdown"], 6),
            "old_drawdown": round(st["arms"]["OLD"]["drawdown"], 6),
            "new_cost_today": round(outs["NEW"]["cost"], 2),
            "old_cost_today": round(outs["OLD"]["cost"], 2),
            "qqq_cum_return": round(qqq_cum, 6),
            "spy_cum_return": round(spy_cum, 6),
            "new_action": outs["NEW"]["action"],
            "old_action": outs["OLD"]["action"],
            "notes": " ".join(notes),
        })
        log(f"## {dstr} — NEW {outs['NEW']['action']} "
            f"({outs['NEW']['day_return'] * 100:+.2f}%) / OLD "
            f"{outs['OLD']['action']} ({outs['OLD']['day_return'] * 100:+.2f}%) "
            f"| paired {outs['NEW']['day_return'] - outs['OLD']['day_return']:+.4%} "
            f"| NEW ${outs['NEW']['total']:,.2f} OLD ${outs['OLD']['total']:,.2f}"
            + (" | BRAKE ON" if brake else ""))
        processed.append(dstr)
        save_status(st)

    # ---- matured signal rows (20d forwards)
    try:
        n_sig = fill_signal_rows(gr, gr["cal2"])
        if n_sig:
            log(f"- signal log: {n_sig} matured 20d row(s) appended.")
    except Exception as e:  # noqa: BLE001
        log(f"- signal fill failed (non-fatal): {e}")

    # ---- reads + revert evaluation
    stats = paired_stats()
    rstat, rreason, wstat, wreason = evaluate_revert(st, stats)
    prev_revert = st["revert"]["status"]
    if rstat == "TRIGGERED" and prev_revert != "TRIGGERED":
        st["revert"] = {"status": "TRIGGERED", "reason": rreason,
                        "triggered_date": st["last_processed_date"]}
        log(f"- *** REVERT RECOMMENDED *** {rreason} (see DEFINITION.md; "
            f"the revert itself is Ani's decision — this monitor changes "
            f"nothing live)")
    elif rstat == "TRIGGERED":
        st["revert"]["reason"] = rreason
    st["watch"] = {"status": wstat, "reason": wreason}
    save_status(st)
    write_state_md(st, stats)
    if stats:
        log(f"- running: {stats['n_sessions']} sessions, gap "
            f"{stats['gap_pp']:+.2f}pp, paired NW t "
            f"{stats['spread_nw_t']:+.2f}" if stats["spread_nw_t"] is not None
            else f"- running: {stats['n_sessions']} sessions, gap "
            f"{stats['gap_pp']:+.2f}pp, paired NW t n/a (n < 10)")
    print(f"PROCESSED {processed}", flush=True)
    return 0


def main():
    global DRY_RUN
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="verify the grade path and fidelity checks; write nothing")
    args = ap.parse_args()
    DRY_RUN = args.dry_run
    if DRY_RUN:
        print("DRY RUN — no files will be written", flush=True)
    return _main_inner()


if __name__ == "__main__":
    sys.exit(main())
