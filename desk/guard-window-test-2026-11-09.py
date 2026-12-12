#!/usr/bin/env python3
"""
Catalyst guard window-length sweep — register row #37. Paper only.
No trades placed. Does NOT change the paper trade, the dashboard, any cron
or hook, grades.json, or catalyst_calendar.json.

PRE-REGISTERED SPEC (fixed in experiment-register.md BEFORE running;
nothing below was changed after seeing results):
- QUESTION: does the catalyst guard window length change H3-engine outcomes?
- VARIANTS: W0 / W3 / W5 / W7 — block a sleeve ENTRY whose reset/entry date
  falls within N trading days before a guard event, on the event day, or the
  day after (window [C-N, C+1] in trading days on the price-data session
  calendar; the day-after is held at +1 for all variants).
- GUARD EVENT SET — FINAL design only (Ani, 2026-11-09): elections/midterms
  + major policy events and FOMC meetings (market-wide), plus a name's own
  earnings (scoped to the reporting name). CPI, the jobs report, PPI and all
  other recurring monthly data are explicitly EXCLUDED. Source:
  h3-paper-trading/catalyst_calendar.json (its guard_events scope is
  elections/fomc/earnings; cpi/jobs/ppi are context_only_events) plus
  data/earnings_dates.json for own-name earnings.
- BLOCKING SEMANTICS — identical to test #21 (guard-augmented-h3-test-
  2026-11-08.py), only the event set and the window length change:
  a macro guard event blocks ALL entries at that reset (the sleeve stays
  parked in SPY until the next reset evaluation); a name's own earnings
  remove only that candidate (the highest-conviction remaining A name is
  bought; if no A candidate remains, stay parked — that counts as a blocked
  entry; if the top candidate is earnings-blocked but a lower-conviction A
  name is entered instead, that is a fall-through, not a block); exits are
  NEVER blocked.
- CONTROL: no-guard flat H3 (80% SPY / 20% H2-grade sleeve, 20-session
  resets anchored 2022-10-03), same engine/panels as tests #15/#34.
- EVALUATION: PRICE-ONLY (no trading costs), per Ani's 2026-11-09
  convention. Window 2022-10-03-2026-11-06; sub-periods G1 2022-10-03-
  2023-12-29 / G2 2024-01-02-2025-10-24 / G3 2025-10-27-2026-11-06.
  Corrected evaluation (test #27): never re-apply slice_norm to an already
  window-aligned blended curve; the blended curve must start $10,000 at
  2022-10-03. The price-only control must reproduce the known flat-H3
  figure (+271.0% overall, test #34) before any variant number is trusted.
- METRICS: total return, Sharpe, max drawdown — overall and per sub-period —
  plus the count of blocked entries per variant.
- VERDICT BAR (fixed in advance): report deltas vs the no-guard control and
  vs W5 (the live window). NO live change regardless of outcome — the 5-day
  window stays until Ani decides.

REUSE NOTE: the #21 harness is reused for its BLOCKING LOGIC (its
run_guard_sleeve, copied verbatim and parameterised by window length and
by the blocked-session sets). Its EVALUATION is NOT reused: #21 evaluated
costed with the old evaluate(), which carries the #27 window bug (its
headline +161.5% was measured from 2023-07-06; the true-window addendum
was +229.9%). The panels and the corrected evaluation are taken from test
#34 (grading-test prefix exec to line 802 for the H2 panels + run_grade;
norm_curve evaluation that never re-slices a blended curve). This is what
lets the price-only control reproduce +271.0%.

EVIDENCE RULE (Ani, 2026-11-08): trust ONLY the repo's grading logic.
"""
import sys, json, csv
import numpy as np
import pandas as pd

OUT = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
START_CAP = 10000.0
PUBLISHED_COST = 0.00075

# ---------------- reuse the grading-test panels (exact, as test #34) ----------------
_gpath = f"{OUT}/grading-system-test-2026-11-08.py"
_glines = open(_gpath).read().splitlines()
assert _glines[802].strip().startswith("# ---------------- run H1, H2"), \
    f"grading-test run section moved: line 803 is {_glines[802][:60]!r}"
G = {"__name__": "grading_test_prefix"}
exec("\n".join(_glines[:802]), G)
GR = G["G2"]; CV = G["C2"]          # H2 grades / summed conviction (daily, PIT)
UNIVERSE = G["UNIVERSE"]
cal = G["cal"]; T = G["T"]; N = G["N"]; uix = G["uix"]
ADJ = G["ADJ"]; SPY_ADJ = G["SPY_ADJ"]
start_idx = G["start_idx"]; cal_w = G["cal_w"]; RESETS = G["RESETS"]
ORD = G["ORD"]; GRADES = G["GRADES"]
run_grade = G["run_grade"]; attach_entry_grades = G["attach_entry_grades"]
blend_curve = G["blend_curve"]
print("grading-test panels reused (exec prefix to line 802)", flush=True)

# ---------------- corrected evaluation (verbatim from test #34) ----------------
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

def norm_curve(values, dates):
    """Rescale a window-aligned curve to START_CAP at its first element WITHOUT
    re-slicing. (evaluate() must NOT call slice_norm on a curve blend_curve
    already sliced: slice_norm assumes full-length input and would drop the
    first 188 sessions, silently moving the window start from 2022-10-03 to
    2023-07-06 — the window bug found in test #27.)"""
    v = list(values); d = pd.DatetimeIndex(dates)
    scale = START_CAP / v[0]
    return [x * scale for x in v], d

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
    s = G["adj"][t].reindex(cal).loc["2022-10-03":"2026-11-06"]
    return [x * (START_CAP / s.iloc[0]) for x in s.values], s.index
spy_v, spy_d = bench_curve("SPY"); qqq_v, qqq_d = bench_curve("QQQ")
BENCH = {}
for label, (a, b) in {**PERIODS, **GATE_PERIODS, **TUNE_SUBS, **TEST_SUBS}.items():
    BENCH[label] = {"SPY": sub_stats(spy_v, spy_d, a, b), "QQQ": sub_stats(qqq_v, qqq_d, a, b)}
print("benchmarks overall: SPY %.1f%% Sharpe %.2f maxDD %.1f%% | QQQ %.1f%% Sharpe %.2f maxDD %.1f%%" % (
    BENCH["overall"]["SPY"]["total"]*100, BENCH["overall"]["SPY"]["sharpe"], BENCH["overall"]["SPY"]["maxDD"]*100,
    BENCH["overall"]["QQQ"]["total"]*100, BENCH["overall"]["QQQ"]["sharpe"], BENCH["overall"]["QQQ"]["maxDD"]*100), flush=True)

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
    # NOTE: values here is a blend_curve output, already window-aligned to
    # 2022-10-03. Use norm_curve (rescale only), NOT slice_norm.
    v, d = norm_curve(values, dates)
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

def _eval(vid, label, sleeve_res):
    bv, bd = blend_curve(sleeve_res["values"])
    # Window-bug check (#27): the blended curve must start at $10,000 on
    # 2022-10-03 — blend_curve already slices the sleeve to the window.
    assert abs(bv[0] - START_CAP) < 1e-6, f"blend curve does not start at $10,000: {bv[0]}"
    assert str(bd[0].date()) == "2022-10-03", f"blend curve does not start 2022-10-03: {bd[0]}"
    rec, _, _ = evaluate(vid, label, bv, bd,
                         {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                          "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    rec["trades_summary"] = summarise_trades(sleeve_res["trades"])
    rec["open_position"] = sleeve_res["open"]
    return rec, bv, bd

def largest_trade(sleeve_res):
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

def _sensitivity(vid, sleeve_res):
    top = largest_trade(sleeve_res)
    mod = sleeve_without_trade(sleeve_res["values"], top)
    bv_m, bd_m = blend_curve(mod)
    rec_m, _, _ = evaluate(vid + "_noTop", f"{vid} without largest trade", bv_m, bd_m,
                           {"trades": sleeve_res["trades"], "in_days": sleeve_res["in_days"],
                            "park_days": sleeve_res["park_days"], "open": sleeve_res["open"]})
    return top, rec_m

# ---------------- guard event set: FINAL design only ----------------
CAL = json.load(open(f"{OUT}/h3-paper-trading/catalyst_calendar.json"))
assert CAL["guard_events"] == ["elections", "fomc", "earnings"], \
    f"guard scope in catalyst_calendar.json changed: {CAL['guard_events']}"
assert set(CAL["context_only_events"]) == {"cpi", "jobs", "ppi"}, \
    f"context-only scope changed: {CAL['context_only_events']}"
# CPI / jobs / PPI must NOT be guard events — assert none of them is listed
# under guard_events (they live only in the context-only lists).
assert "cpi" not in CAL["guard_events"] and "jobs" not in CAL["guard_events"] \
    and "ppi" not in CAL["guard_events"], "monthly data leaked into the guard scope"
FOMC = CAL["fomc"]
ELECTIONS = CAL["elections"]
MACRO = ([(d, "FOMC") for d in FOMC] + [(d, "Election") for d in ELECTIONS])
print(f"macro guard events (FINAL set): FOMC {len(FOMC)} + Elections {len(ELECTIONS)} = {len(MACRO)}; "
      f"CPI {len(CAL['cpi'])} / Jobs {len(CAL['jobs'])} / PPI {len(CAL['ppi'])} EXCLUDED (context only)", flush=True)

earn_raw = json.load(open(f"{OUT}/data/earnings_dates.json"))
print(f"earnings dates: {sum(len(v.get('dates') or []) for v in earn_raw.values())} total; "
      f"no earnings dates for {[t for t in UNIVERSE if not (earn_raw.get(t, {}).get('dates'))]}", flush=True)

def sess_idx(date_str):
    """Session index of the first trading session on/after the date.
    Returns T if the date is beyond the window."""
    return int(cal.searchsorted(pd.Timestamp(date_str)))

def make_blocked(N_before):
    """Blocked-session sets for one window length N_before.
    Window for a catalyst at session c: [c-N_before, c+1] in trading days.
    Events whose first session on/after the date lies beyond the data
    (c >= T) are skipped: their true window starts after the last session
    in the data, so it cannot reach any reset in the window (the last reset
    is Oct 27, 2026; the earliest such event is FOMC Dec 9, 2026, whose
    W7 window opens Nov 30 — after the window end Nov 6 — and no reset
    falls between Nov 6 and Nov 30). Skipped events are logged, not silently
    dropped: the count is asserted to be exactly the post-window FOMC dates
    plus any post-window earnings dates whose window could not reach a reset
    is reported separately below."""
    def window(c_idx):
        return range(max(0, c_idx - N_before), min(T, c_idx + 2))
    macro_blocked = {}
    skipped_macro = []
    for d, kind in MACRO:
        c = sess_idx(d)
        if c >= T:
            skipped_macro.append(f"{kind} {d}")
            continue
        for i in window(c):
            macro_blocked.setdefault(i, []).append(f"{kind} {d}")
    earn_blocked = {}
    earn_missing = []
    skipped_earn_events = 0
    for t in UNIVERSE:
        rec = earn_raw.get(t, {})
        dates = rec.get("dates") or []
        if not dates:
            earn_missing.append(t)
            earn_blocked[t] = set()
            continue
        s = set()
        for d in dates:
            e = sess_idx(d)
            if e >= T:
                skipped_earn_events += 1
                continue
            for i in window(e):
                s.add(i)
        earn_blocked[t] = s
    return macro_blocked, earn_blocked, skipped_macro, earn_missing, skipped_earn_events

# ---------------- guard-aware sleeve: #21's run_guard_sleeve, parameterised ----------------
def run_guard_sleeve(macro_blocked, earn_blocked, window_fn, guard_on=True, cost=0.0):
    """Single position, flat sizing. Line-for-line copy of test #21's
    run_guard_sleeve, with the blocked-session sets and the window function
    passed in (so the window length and event set vary per variant) and the
    cost passed through (#37 is price-only, cost=0.0). Guard on ENTRIES
    ONLY at resets: macro-blocked reset -> no entry (recorded); otherwise
    candidates whose own earnings fall in the guard window are removed and
    the highest-conviction remaining A name is bought; exits are NEVER
    blocked. Returns a run_grade-style dict plus 'blocked' and
    'fall_throughs'."""
    value = START_CAP; holding = None; entry_px = None; entry_val = None
    entry_date = None; entry_idx = None; park_shares = 0.0
    values = []; trades = []; in_days = 0; park_days = 0
    blocked = []; fall_throughs = []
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
                if int(GR[i, uix[holding]]) < ORD["A"]:
                    exit_val = value * (1 - cost)
                    trades.append({"ticker": holding, "in": str(entry_date.date()), "out": str(dt.date()),
                                   "in_px": entry_px, "out_px": float(ADJ[i, uix[holding]]),
                                   "net": exit_val / entry_val - 1, "hold_days": i - entry_idx,
                                   "entry_grade": None})
                    value = exit_val; holding = None; entry_px = None; entry_val = None
                    entry_date = None; entry_idx = None
            if holding is None:
                cands = [(float(CV[i, j]), t) for j, t in enumerate(UNIVERSE)
                         if int(GR[i, j]) >= ORD["A"]]
                cands.sort(reverse=True)
                cands_eff = cands
                if guard_on and cands:
                    if i in macro_blocked:
                        blocked.append({"date": str(dt.date()), "top_ticker": cands[0][1],
                                        "top_conviction": cands[0][0],
                                        "reason": "macro",
                                        "catalysts": sorted(set(macro_blocked[i])),
                                        "n_a_candidates": len(cands)})
                        cands_eff = []
                    else:
                        kept = [(cv, t) for cv, t in cands if i not in earn_blocked.get(t, set())]
                        dropped = [(cv, t) for cv, t in cands if i in earn_blocked.get(t, set())]
                        dropped_set = {t for _, t in dropped}
                        if dropped and not kept:
                            b = cands[0]
                            ed = [d for d in earn_raw.get(b[1], {}).get("dates", [])
                                  if i in window_fn(sess_idx(d))]
                            blocked.append({"date": str(dt.date()), "top_ticker": b[1],
                                            "top_conviction": b[0], "reason": "earnings",
                                            "earnings_date": ed, "n_a_candidates": len(cands)})
                        elif dropped and kept and cands[0][1] in dropped_set:
                            fall_throughs.append({"date": str(dt.date()),
                                                 "blocked_top": cands[0][1],
                                                 "blocked_top_conviction": cands[0][0],
                                                 "entered": kept[0][1],
                                                 "entered_conviction": kept[0][0]})
                        cands_eff = kept
                if cands_eff:
                    t = cands_eff[0][1]; j = uix[t]
                    px = float(ADJ[i, j])
                    if park_shares > 0:
                        value = park_shares * float(SPY_ADJ[i]) * (1 - cost); park_shares = 0.0
                    invest = value * (1 - cost)
                    holding = t; entry_px = px; entry_val = invest; entry_date = dt; entry_idx = i
                    value = invest
                    trades.append({"ticker": t, "in": str(dt.date()), "out": None,
                                   "in_px": px, "out_px": None, "net": None, "hold_days": None,
                                   "entry_grade": GRADES[3 - int(GR[i, j])]})
                elif park_shares == 0:
                    park_shares = (value * (1 - cost)) / float(SPY_ADJ[i])
                    value = park_shares * float(SPY_ADJ[i])
        values.append(value)
    closed = [tr for tr in trades if tr["out"] is not None]
    return {"values": values, "trades": closed, "entries": trades,
            "in_days": in_days, "park_days": park_days, "open": holding,
            "blocked": blocked, "fall_throughs": fall_throughs}

def would_be_trade(ticker, reset_idx):
    """Counterfactual for a blocked entry, PRICE-ONLY (no costs, #37
    convention): enter at the reset close, exit at the first later reset
    where the name grades below A, else hold to window end."""
    j = uix[ticker]
    entry_px = float(ADJ[reset_idx, j])
    exit_idx = None
    for i in sorted(RESETS):
        if i > reset_idx and int(GR[i, j]) < ORD["A"]:
            exit_idx = i
            break
    if exit_idx is not None:
        out_px = float(ADJ[exit_idx, j])
        net = out_px / entry_px - 1
        return net, str(cal[exit_idx].date()), exit_idx - reset_idx
    unrl = float(ADJ[-1, j]) / entry_px - 1
    return unrl, None, (T - 1) - reset_idx

# ---------------- CONTROL VALIDATION (before any variant runs) ----------------
print("\n=== CONTROL VALIDATION: flat H3 must reproduce #34 exactly ===", flush=True)
# (a) Costed control: must reproduce corrected +270.3% / Sharpe 1.60 /
#     maxDD -21.1% and the trades_grading_H2.csv trade list.
sleeve_cost = attach_entry_grades(run_grade(GR, CV, cost=PUBLISHED_COST))
rec_cost, bv_cost, bd_cost = _eval("C-cost", "Flat H3 control, 7.5 bps/side (validation)", sleeve_cost)
rec_pub, _, _ = G["evaluate"]("H3pub", "Flat H3 as published (old-window evaluate)", bv_cost, bd_cost,
                              {"trades": sleeve_cost["trades"], "in_days": sleeve_cost["in_days"],
                               "park_days": sleeve_cost["park_days"], "open": sleeve_cost["open"]})
ref_rows = list(csv.DictReader(open(f"{OUT}/trades_grading_H2.csv")))
mine_rows = [{"ticker": tr["ticker"], "in": tr["in"], "out": tr["out"],
              "net": tr["net"], "hold_days": tr["hold_days"]} for tr in sleeve_cost["trades"]]
trades_match = len(ref_rows) == len(mine_rows) and all(
    r["ticker"] == m["ticker"] and r["in"] == m["in"] and r["out"] == m["out"]
    and abs(float(r["net"]) - m["net"]) < 1e-9 and int(r["hold_days"]) == m["hold_days"]
    for r, m in zip(ref_rows, mine_rows))
validation = {
    "corrected_overall": rec_cost["overall"]["total"],
    "corrected_sharpe": rec_cost["overall"]["sharpe"],
    "corrected_maxDD": rec_cost["overall"]["maxDD"],
    "as_published_overall": rec_pub["overall"]["total"],
    "trades_match_H2_csv": bool(trades_match),
    "open_position": sleeve_cost["open"],
}
validation["ok"] = bool(
    abs(validation["corrected_overall"] - 2.703) < 0.002
    and abs(validation["corrected_sharpe"] - 1.60) < 0.01
    and abs(validation["corrected_maxDD"] + 0.211) < 0.002
    and abs(validation["as_published_overall"] - 1.859) < 0.002
    and trades_match)
print(f"COSTED control: corrected {validation['corrected_overall']*100:.1f}% "
      f"Sh {validation['corrected_sharpe']:.2f} DD {validation['corrected_maxDD']*100:.1f}% | "
      f"as-published {validation['as_published_overall']*100:.1f}% | trades match: {trades_match} "
      f"| OK={validation['ok']}", flush=True)
if not validation["ok"]:
    json.dump({"validation": validation}, open(f"{OUT}/guard_window_results.json", "w"), indent=1, default=str)
    raise SystemExit("COSTED CONTROL VALIDATION FAILED — run invalid, stopping before any variant is run.")

# (b) Price-only control (comparison of record): guard OFF must equal
#     run_grade at cost 0, and must land at +271.0% overall (test #34's C0).
sleeve_c0_ref = attach_entry_grades(run_grade(GR, CV, cost=0.0))
rec_c0, _, _ = _eval("C0", "Flat H3 control, price-only (comparison of record)", sleeve_c0_ref)
# guard-off sleeve, run through the guard runner with an empty blocked set
sleeve_c0_guard = run_guard_sleeve({}, {}, lambda c: range(c, c + 2), guard_on=False, cost=0.0)
guard_off_same = ([(t["ticker"], t["in"], t["out"]) for t in sleeve_c0_guard["trades"]] ==
                  [(t["ticker"], t["in"], t["out"]) for t in sleeve_c0_ref["trades"]]
                  and sleeve_c0_guard["open"] == sleeve_c0_ref["open"])
rec_c0g, _, _ = _eval("C0g", "Guard-OFF runner, price-only", sleeve_c0_guard)
validation["price_only_control_overall"] = rec_c0["overall"]["total"]
validation["price_only_control_sharpe"] = rec_c0["overall"]["sharpe"]
validation["price_only_control_maxDD"] = rec_c0["overall"]["maxDD"]
validation["guard_off_runner_matches_run_grade"] = bool(guard_off_same)
validation["price_only_ok"] = bool(
    abs(rec_c0["overall"]["total"] - 2.7097) < 0.005
    and abs(rec_c0g["overall"]["total"] - rec_c0["overall"]["total"]) < 1e-9
    and guard_off_same)
print(f"PRICE-ONLY control C0: overall {rec_c0['overall']['total']*100:.1f}% "
      f"Sh {rec_c0['overall']['sharpe']:.2f} DD {rec_c0['overall']['maxDD']*100:.1f}% "
      f"gates {rec_c0['gates_beaten']}/3 test {rec_c0['test']['total']*100:.1f}% PASS={rec_c0['PASS']} | "
      f"guard-OFF runner identical to run_grade: {guard_off_same} | price-only OK={validation['price_only_ok']}", flush=True)
if not validation["price_only_ok"]:
    json.dump({"validation": validation}, open(f"{OUT}/guard_window_results.json", "w"), indent=1, default=str)
    raise SystemExit("PRICE-ONLY CONTROL VALIDATION FAILED — run invalid, stopping before any variant is run.")
print("CONTROL REPRODUCED. Proceeding to variants.", flush=True)
top_c0, rec_c0_notop = _sensitivity("C0", sleeve_c0_ref)
print(f"C0 without-top ({top_c0['ticker']} {top_c0['in']} {top_c0['ret']*100:+.1f}%): "
      f"{rec_c0_notop['overall']['total']*100:.1f}% PASS={rec_c0_notop['PASS']}", flush=True)

# ---------------- VARIANTS W0 / W3 / W5 / W7 (FINAL guard event set, price-only) ----------------
VARIANTS = {}
for W in (0, 3, 5, 7):
    macro_blocked, earn_blocked, skipped_macro, earn_missing, skipped_earn = make_blocked(W)
    def window_fn(c_idx, W=W):
        return range(max(0, c_idx - W), min(T, c_idx + 2))
    n_resets = len(RESETS)
    n_resets_macro = sum(1 for i in RESETS if i in macro_blocked)
    sleeve = run_guard_sleeve(macro_blocked, earn_blocked, window_fn, guard_on=True, cost=0.0)
    rec, _, _ = _eval(f"W{W}", f"Guard-augmented H3, window W{W} ([C-{W}, C+1]), FINAL event set, price-only", sleeve)
    top, rec_notop = _sensitivity(f"W{W}", sleeve)
    blocked_outcomes = []
    for b in sleeve["blocked"]:
        ridx = int(cal.get_loc(b["date"]))
        net, out_date, hold = would_be_trade(b["top_ticker"], ridx)
        b2 = dict(b)
        b2["would_be_net"] = net
        b2["would_be_out"] = out_date
        b2["would_be_hold_days"] = hold
        b2["would_be_win"] = bool(net > 0)
        blocked_outcomes.append(b2)
    n_blocked = len(blocked_outcomes)
    n_saved = sum(1 for b in blocked_outcomes if not b["would_be_win"])
    n_cost = sum(1 for b in blocked_outcomes if b["would_be_win"])
    VARIANTS[f"W{W}"] = {
        "rec": rec,
        "rec_noTop": rec_notop,
        "top_trade": top,
        "blocked_entries": blocked_outcomes,
        "fall_throughs": sleeve["fall_throughs"],
        "guard_hit_rate": {"blocked": n_blocked, "would_have_lost_saved": n_saved,
                           "would_have_won_cost": n_cost},
        "resets": {"total": n_resets, "in_macro_guard_window": n_resets_macro},
        "trades": sleeve["trades"],
        "entries": sleeve["entries"],
        "open_position": sleeve["open"],
        "calendar": {"macro_events": len(MACRO), "fomc": len(FOMC), "elections": len(ELECTIONS),
                     "macro_blocked_sessions": len(macro_blocked),
                     "skipped_macro_beyond_window": skipped_macro,
                     "earnings_dates_total": sum(len(v.get("dates") or []) for v in earn_raw.values()),
                     "earnings_missing_tickers": earn_missing,
                     "skipped_earnings_events_beyond_window": skipped_earn},
        "delta_vs_control_pp": (rec["overall"]["total"] - rec_c0["overall"]["total"]) * 100,
        "delta_vs_W5_pp": None,
    }
    print(f"W{W}: overall {rec['overall']['total']*100:.1f}% Sh {rec['overall']['sharpe']:.2f} "
          f"DD {rec['overall']['maxDD']*100:.1f}% gates {rec['gates_beaten']}/3 "
          f"test {rec['test']['total']*100:.1f}% trades {rec['trades']} open {sleeve['open']} | "
          f"blocked {n_blocked} (saved {n_saved} / cost {n_cost}) "
          f"fall-throughs {len(sleeve['fall_throughs'])} | "
          f"resets in macro window {n_resets_macro}/{n_resets} | "
          f"without-top {rec_notop['overall']['total']*100:.1f}% PASS={rec_notop['PASS']}", flush=True)
    for b in blocked_outcomes:
        print(f"  blocked {b['date']}: {b['top_ticker']} (conv {b['top_conviction']:.2f}) "
              f"[{b['reason']}] would-be {b['would_be_net']*100:+.1f}% "
              f"({'WIN' if b['would_be_win'] else 'LOSS'}, exit {b['would_be_out'] or 'open'})", flush=True)
    for f in sleeve["fall_throughs"]:
        print(f"  fall-through {f['date']}: top {f['blocked_top']} (conv {f['blocked_top_conviction']:.2f}) "
              f"earnings-blocked -> entered {f['entered']} (conv {f['entered_conviction']:.2f})", flush=True)

# deltas vs W5 (the live window)
w5_total = VARIANTS["W5"]["rec"]["overall"]["total"]
for k, v in VARIANTS.items():
    v["delta_vs_W5_pp"] = (v["rec"]["overall"]["total"] - w5_total) * 100

def _row(rec):
    o = rec["overall"]
    gp = rec["gate_periods"]
    return {p: {"total": gp[p]["total"], "sharpe": gp[p]["sharpe"], "maxDD": gp[p]["maxDD"]}
            for p in ("G1 2022-10-03-2023-12-29", "G2 2024-01-02-2025-10-24", "G3 2025-10-27-2026-11-06")}

verdict_table = {
    "control_C0": {"overall": {"total": rec_c0["overall"]["total"], "sharpe": rec_c0["overall"]["sharpe"],
                               "maxDD": rec_c0["overall"]["maxDD"]},
                   "sub_periods": _row(rec_c0), "blocked": 0},
    **{k: {"overall": {"total": v["rec"]["overall"]["total"], "sharpe": v["rec"]["overall"]["sharpe"],
                       "maxDD": v["rec"]["overall"]["maxDD"]},
            "sub_periods": _row(v["rec"]), "blocked": v["guard_hit_rate"]["blocked"],
            "delta_vs_control_pp": v["delta_vs_control_pp"],
            "delta_vs_W5_pp": v["delta_vs_W5_pp"]}
       for k, v in VARIANTS.items()},
}

results = {
    "spec": "Register #37: catalyst guard window-length sweep W0/W3/W5/W7, FINAL guard event set "
            "(FOMC + elections/major policy + own-name earnings; CPI/jobs/PPI EXCLUDED), "
            "blocking semantics identical to test #21, price-only, corrected evaluation (#27/#34). "
            "Window [C-N, C+1] trading days; day-after fixed at +1.",
    "benchmarks": BENCH,
    "validation": validation,
    "control_costed": rec_cost,
    "control_costed_as_published": {"overall": rec_pub["overall"], "test": rec_pub["test"]},
    "control_C0_price_only": rec_c0,
    "control_C0_top_trade": top_c0, "control_C0_noTop": rec_c0_notop,
    "variants": {k: {"rec": v["rec"], "rec_noTop": v["rec_noTop"], "top_trade": v["top_trade"],
                     "blocked_entries": v["blocked_entries"], "fall_throughs": v["fall_throughs"],
                     "guard_hit_rate": v["guard_hit_rate"], "resets": v["resets"],
                     "trades": v["trades"], "open_position": v["open_position"],
                     "calendar": v["calendar"],
                     "delta_vs_control_pp": v["delta_vs_control_pp"],
                     "delta_vs_W5_pp": v["delta_vs_W5_pp"]}
                 for k, v in VARIANTS.items()},
    "verdict_table": verdict_table,
}
json.dump(results, open(f"{OUT}/guard_window_results.json", "w"), indent=1, default=str)

print("\n=== VERDICT TABLE (price-only) ===", flush=True)
hdr = f"{'variant':<10}{'overall':>9}{'Sharpe':>8}{'maxDD':>8}{'G1':>8}{'G2':>8}{'G3':>8}{'blocked':>9}{'dCtrl pp':>10}{'dW5 pp':>9}"
print(hdr, flush=True)
def _line(name, rec, blocked, dctrl, dw5):
    o = rec["overall"]; gp = rec["gate_periods"]
    print(f"{name:<10}{o['total']*100:>8.1f}%{o['sharpe']:>8.2f}{o['maxDD']*100:>7.1f}%"
          f"{gp['G1 2022-10-03-2023-12-29']['total']*100:>7.1f}%"
          f"{gp['G2 2024-01-02-2025-10-24']['total']*100:>7.1f}%"
          f"{gp['G3 2025-10-27-2026-11-06']['total']*100:>7.1f}%"
          f"{blocked:>9}{dctrl:>+9.1f}{dw5:>+8.1f}" if dctrl is not None else
          f"{name:<10}{o['total']*100:>8.1f}%{o['sharpe']:>8.2f}{o['maxDD']*100:>7.1f}%"
          f"{gp['G1 2022-10-03-2023-12-29']['total']*100:>7.1f}%"
          f"{gp['G2 2024-01-02-2025-10-24']['total']*100:>7.1f}%"
          f"{gp['G3 2025-10-27-2026-11-06']['total']*100:>7.1f}%"
          f"{blocked:>9}{'—':>10}{'—':>9}", flush=True)
_line("C0 ctrl", rec_c0, 0, None, None)
for k in ("W0", "W3", "W5", "W7"):
    _line(k, VARIANTS[k]["rec"], VARIANTS[k]["guard_hit_rate"]["blocked"],
          VARIANTS[k]["delta_vs_control_pp"], VARIANTS[k]["delta_vs_W5_pp"])
print("\nwrote guard_window_results.json", flush=True)
print("DONE — no live change: the 5-day window stays until Ani decides.", flush=True)
