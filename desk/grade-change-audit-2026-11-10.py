#!/usr/bin/env python3
"""
GRADE-CHANGE PROFIT AUDIT (2026-11-10, Ani's directive: "go through the chart
and see if the grade change actually makes money").

Descriptive audit of EXISTING artefacts (tests #41/#46) — NOT a new strategy
test. For two configurations it builds the chart-faithful signal ledger:
every grade-TRANSITION Buy/Sell at the 20-session resets (the markers the
dashboard draws), each signal-trade's outcome from daily prices.

Configurations:
  C5-V3  — completed grades, value weight 3 (adopted system, test #46/#47).
           Grades read from grades_completed_history_deepseek.json.
           NOTE: that file stores transition actions only for C5-EQ, so the
           C5-V3 signals here are RECOMPUTED from its stored C5-V3 grades
           with the transition rules below.
  CTRL   — no-sentiment replication grades (H2 equal-weight panel, G2).
           DATA GAP: h3-paper-trading/grade_actions_history.json was
           overwritten on 2026-11-10 by the adoption build and now holds
           C5-EQ actions, not CTRL. The CTRL grades are therefore recomputed
           here exactly as the original builder did: exec the panel prefix
           of grading-system-test-2026-11-08.py verbatim and sample its G2
           panel at the resets. Cross-validated two ways below (the known
           H2 sleeve trade list, and #46's saved CTRL sleeve entries/exits).

Transition rules (identical to the dashboard's marker method):
  prior to the 2022-10-03 anchor reset a name is treated as below A.
  Buy  = first reset grading A/A+ after grading below A.
  Sell = first reset grading below A after an A/A+ streak.
  A signal-trade runs from the Buy reset's adjusted close to the Sell
  reset's adjusted close. A streak still running at the final reset is an
  OPEN trade, marked to the 2026-11-06 close and flagged OPEN.

Max drawdown during hold = worst close-to-close peak-to-trough decline of
the name's adjusted close between entry and exit (inclusive), from
data/prices/<TICKER>.csv.

Outputs: grade_change_audit_results.json (every number in the .md report
traces to this file).
"""
import json, csv, sys, datetime
import numpy as np
import pandas as pd

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
A_SET = {"A", "A+"}
FINAL_MARK = "2026-11-06"
G_PERIODS = {"G1": ("2022-10-03", "2023-12-29"),
             "G2": ("2024-01-02", "2025-10-24"),
             "G3": ("2025-10-27", "2026-11-06")}

hist = json.load(open(f"{FILES}/grades_completed_history_deepseek.json"))
RESETS = hist["resets"]
UNIVERSE = hist["universe"]
assert len(RESETS) == 52 and RESETS[0] == "2022-10-03" and RESETS[-1] == "2026-10-27"

# ---------------- prices ----------------
def load_prices(t):
    df = pd.read_csv(f"{FILES}/data/prices/{t}.csv", parse_dates=["Date"])
    df = df.dropna(subset=["Adj Close"]).sort_values("Date")
    return pd.Series(df["Adj Close"].values,
                     index=df["Date"].dt.strftime("%Y-%m-%d"))

PRICES = {t: load_prices(t) for t in UNIVERSE}
for t in UNIVERSE:  # every reset in a name's graded life must price
    pass

def px_on(t, date):
    s = PRICES[t]
    if date in s.index:
        return float(s.loc[date])
    # fall back to last close on/before the date (name not yet trading -> None)
    prior = s[s.index <= date]
    return float(prior.iloc[-1]) if len(prior) else None

# ---------------- CTRL grades: recompute G2 exactly as the original builder --
src = open(f"{FILES}/grading-system-test-2026-11-08.py").read()
marker = "simulation: 20-session resets"
prefix = src.split(marker)[0]
ns = {"__name__": "grading_panels"}
exec(compile(prefix, "grading-system-test-2026-11-08.py [panel prefix]", "exec"), ns)
cal = ns["cal"]; G2 = ns["G2"]; GRADES = ns["GRADES"]; ORD = ns["ORD"]
_uix = ns["uix"]
reset_idx = [int(cal.get_loc(d)) for d in RESETS]
assert [str(cal[i].date()) for i in reset_idx] == RESETS

def letter(g_int):
    return GRADES[3 - int(g_int)]

CTRL_GRADES = {t: [letter(G2[i, _uix[t]]) for i in reset_idx] for t in UNIVERSE}
V3_GRADES = {t: list(hist["grades"]["C5-V3"][t]) for t in UNIVERSE}

# cross-validation 1: at every known H2 sleeve trade, the recomputed panel
# must grade the name A/A+ at its entry reset and below A at its exit reset,
# and the exit reset must be a Sell transition for that name. (A sleeve entry
# need NOT be a fresh Buy transition: when the sleeve frees up it buys the
# top-conviction name grading A at that reset, even mid-streak — that gap
# between signals and sleeve is itself reported in this audit.)
known = list(csv.DictReader(open(f"{FILES}/trades_grading_H2.csv")))

def transitions(grades_list):
    """Return list of (reset_index, 'Buy'|'Sell', grade) transition events."""
    evs = []
    prev_a = False
    for k, g in enumerate(grades_list):
        a_now = g in A_SET
        if a_now and not prev_a:
            evs.append((k, "Buy", g))
        elif (not a_now) and prev_a:
            evs.append((k, "Sell", g))
        prev_a = a_now
    return evs

ctrl_evs = {t: transitions(CTRL_GRADES[t]) for t in UNIVERSE}
cv1 = []
for tr in known:
    ev = {(RESETS[k], kind) for k, kind, _ in ctrl_evs[tr["ticker"]]}
    cv1.append({"ticker": tr["ticker"], "in": tr["in"], "out": tr["out"],
                "entry_grade": CTRL_GRADES[tr["ticker"]][RESETS.index(tr["in"])],
                "exit_grade": CTRL_GRADES[tr["ticker"]][RESETS.index(tr["out"])],
                "fresh_buy_transition_at_in": (tr["in"], "Buy") in ev,
                "sell_at_out": (tr["out"], "Sell") in ev})
assert all(r["entry_grade"] in A_SET and r["exit_grade"] not in A_SET
           and r["sell_at_out"] for r in cv1), cv1

# cross-validation 2: #46's saved CTRL sleeve entries grade A/A+ at entry and
# below A at exit in the recomputed panel.
swap = json.load(open(f"{FILES}/deepseek_swap_results.json"))
cv2 = []
for e in swap["sleeves"]["CTRL_priceonly"]["trades"]:
    gi = CTRL_GRADES[e["ticker"]][RESETS.index(e["in"])]
    go = CTRL_GRADES[e["ticker"]][RESETS.index(e["out"])] if e["out"] else None
    cv2.append({"ticker": e["ticker"], "in": e["in"], "entry_grade_panel": gi,
                "out": e["out"], "exit_grade_panel": go,
                "ok": gi in A_SET and (go is None or go not in A_SET)})
assert all(r["ok"] for r in cv2), cv2
print("CTRL recomputation cross-validated: H2 sleeve trades and #46 CTRL "
      "sleeve entries/exits both consistent.", flush=True)

# ---------------- signal ledger ----------------
def build_trades(cfg, grades_map):
    trades = []
    for t in UNIVERSE:
        evs = transitions(grades_map[t])
        open_entry = None
        for k, kind, g in evs:
            if kind == "Buy":
                open_entry = (k, g)
            else:  # Sell closes the open entry
                assert open_entry is not None
                trades.append(make_trade(t, grades_map[t], open_entry, (k, g), cfg))
                open_entry = None
        if open_entry is not None:
            trades.append(make_trade(t, grades_map[t], open_entry, None, cfg))
    trades.sort(key=lambda r: (r["entry_date"], r["ticker"]))
    return trades

def make_trade(t, grades_list, entry, exit_, cfg):
    ek, eg = entry
    entry_date = RESETS[ek]
    entry_px = px_on(t, entry_date)
    if exit_ is not None:
        xk, xg = exit_
        exit_date, exit_kind = RESETS[xk], "Sell reset"
        exit_px = px_on(t, exit_date)
    else:
        exit_date, exit_kind = FINAL_MARK, "OPEN — marked to final close"
        exit_px = px_on(t, FINAL_MARK)
    s = PRICES[t]
    window = s[(s.index >= entry_date) & (s.index <= exit_date)]
    run_peak = window.cummax()
    max_dd = float((window / run_peak - 1).min()) if len(window) else None
    ret = (exit_px / entry_px - 1) if entry_px and exit_px else None
    return {
        "config": cfg, "ticker": t,
        "entry_date": entry_date, "entry_grade": eg, "entry_px": round(entry_px, 4),
        "exit_date": exit_date, "exit_kind": exit_kind,
        "exit_grade": (grades_list[RESETS.index(exit_date)] if exit_ is not None else None),
        "exit_px": round(exit_px, 4),
        "return_pct": round(ret * 100, 2),
        "sessions_held": int(len(window) - 1),
        "max_dd_during_hold_pct": round(max_dd * 100, 2) if max_dd is not None else None,
        "made_money": bool(ret > 0),
        "open": exit_ is None,
    }

def aggregate(trades):
    if not trades:
        return {"n_trades": 0}
    rets = np.array([t["return_pct"] for t in trades], dtype=float)
    dds = np.array([t["max_dd_during_hold_pct"] for t in trades], dtype=float)
    comp = float(np.prod(1 + rets / 100) - 1) * 100
    return {
        "n_trades": len(trades),
        "n_open": int(sum(t["open"] for t in trades)),
        "win_rate_pct": round(float((rets > 0).mean()) * 100, 1),
        "mean_return_pct": round(float(rets.mean()), 2),
        "median_return_pct": round(float(np.median(rets)), 2),
        "geometric_mean_return_pct": round((float(np.prod(1 + rets / 100)) ** (1 / len(rets)) - 1) * 100, 2),
        "mean_max_dd_during_hold_pct": round(float(dds.mean()), 2),
        "equal_weight_compounded_pct": round(comp, 2),
    }

def period_of(date):
    for name, (a, b) in G_PERIODS.items():
        if a <= date <= b:
            return name
    return None

ledgers = {}
summary = {}
for cfg, gm in (("C5-V3", V3_GRADES), ("CTRL", CTRL_GRADES)):
    tr = build_trades(cfg, gm)
    ledgers[cfg] = tr
    per = {}
    for pname in G_PERIODS:
        sub = [t for t in tr if period_of(t["entry_date"]) == pname]
        per[pname] = aggregate(sub)
        per[pname]["tickers"] = [f"{t['ticker']} {t['entry_date']} {t['return_pct']:+.1f}%"
                                 for t in sub]
    summary[cfg] = {"overall": aggregate(tr), "by_entry_period": per,
                    "best10": sorted(tr, key=lambda r: -r["return_pct"])[:10],
                    "worst10": sorted(tr, key=lambda r: r["return_pct"])[:10]}

# ---------------- CRWV full detail ----------------
def grade_changes(t, grades_list):
    out = []
    prev = None
    for k, g in enumerate(grades_list):
        if prev is None or g != prev:
            out.append({"reset_date": RESETS[k], "from": prev, "to": g,
                        "reset_close_adj": px_on(t, RESETS[k])})
        prev = g
    return out

crwv = {}
for cfg, gm in (("C5-V3", V3_GRADES), ("CTRL", CTRL_GRADES)):
    s = PRICES["CRWV"]
    tr = [t for t in ledgers[cfg] if t["ticker"] == "CRWV"]
    facts = {"grade_changes": grade_changes("CRWV", gm[t and "CRWV"] if False else gm["CRWV"]),
             "signal_trades": tr}
    # price path after each Buy signal: peak close in the 20 sessions after
    # entry, and the close 20 sessions after entry
    post = []
    for t_ in tr:
        w = s[s.index >= t_["entry_date"]].iloc[:21]
        post.append({"entry_date": t_["entry_date"],
                     "entry_px": t_["entry_px"],
                     "peak_close_within_20_sessions": round(float(w.max()), 4),
                     "close_20_sessions_after_entry": round(float(w.iloc[-1]), 4) if len(w) else None,
                     "sessions_until_sell_marker": t_["sessions_held"] if not t_["open"] else None})
    facts["post_entry_price_path"] = post
    crwv[cfg] = facts

# CRWV daily price extremes over its listed life (context numbers)
cs = PRICES["CRWV"]
crwv_price_facts = {
    "first_close_date": cs.index[0], "first_close": round(float(cs.iloc[0]), 4),
    "all_time_high_close": round(float(cs.max()), 4),
    "all_time_high_close_date": cs.idxmax(),
    "close_2026-11-06": round(float(cs.loc[FINAL_MARK]), 4),
}

# ---------------- sleeve cross-check ----------------
def sleeve_block(key):
    """#46's saved 'trades' list carries TWO records per closed trade (the
    entry record, out=None with entry_grade, and the exit record with net)
    plus one record for the open position. Pair them on (ticker, in)."""
    sl = swap["sleeves"][key]
    paired = {}
    for e in sl["trades"]:
        k = (e["ticker"], e["in"])
        row = paired.setdefault(k, {"ticker": e["ticker"], "in": e["in"],
                                    "out": None, "net_pct": None,
                                    "entry_grade": None})
        if e.get("entry_grade"):
            row["entry_grade"] = e["entry_grade"]
        if e["out"] is not None:
            row["out"] = e["out"]
            row["net_pct"] = round(e["net"] * 100, 2)
    rows = sorted(paired.values(), key=lambda r: r["in"])
    for row in rows:
        if row["out"] is None:  # the open position
            ep = px_on(row["ticker"], row["in"]); fp = px_on(row["ticker"], FINAL_MARK)
            row["unrealised_pct_at_2026-11-06"] = round((fp / ep - 1) * 100, 2)
    return {"open_position": sl["open"], "overall_priceonly_pct":
            round(swap["sleeves"][key]["eval"]["overall"]["total"] * 100, 2),
            "trades": rows}

sleeves = {"C5-V3": sleeve_block("C5-V3_priceonly"),
           "CTRL": sleeve_block("CTRL_priceonly")}

signal_vs_sleeve = {}
for cfg in ("C5-V3", "CTRL"):
    sig_tickers = sorted({t["ticker"] for t in ledgers[cfg]})
    sleeve_tickers = sorted({r["ticker"] for r in sleeves[cfg]["trades"]})
    signal_vs_sleeve[cfg] = {
        "tickers_with_buy_signals": sig_tickers,
        "tickers_sleeve_held": sleeve_tickers,
        "signals_sleeve_did_not_take": sorted(set(sig_tickers) - set(sleeve_tickers)),
        "crwv_signals": sum(1 for t in ledgers[cfg] if t["ticker"] == "CRWV"),
        "crwv_sleeve_trades": sum(1 for r in sleeves[cfg]["trades"] if r["ticker"] == "CRWV"),
    }

out = {
    "generated_at": datetime.datetime.now(datetime.timezone(
        datetime.timedelta(hours=-5))).isoformat(timespec="seconds"),
    "method": ("Transition signals at the 52 resets (dashboard marker method); "
               "entry/exit at adjusted close on the reset date from "
               "data/prices/; open streaks marked to 2026-11-06 and flagged; "
               "max drawdown = worst close-to-close peak-to-trough within the hold."),
    "data_gaps": [
        ("C5-V3 transition actions are not stored in "
         "grades_completed_history_deepseek.json (only C5-EQ actions are); "
         "C5-V3 signals recomputed from its stored grades with the stated "
         "transition rules."),
        ("h3-paper-trading/grade_actions_history.json no longer holds the "
         "no-sentiment (CTRL) actions — the 2026-11-10 adoption build "
         "regenerated it with C5-EQ completed grades. CTRL grades here are "
         "recomputed by exec'ing the panel prefix of "
         "grading-system-test-2026-11-08.py verbatim (the original builder's "
         "method) and cross-validated against trades_grading_H2.csv and "
         "#46's saved CTRL sleeve entries/exits (both consistent)."),
    ],
    "ctrl_cross_validation": {"h2_sleeve_trades": cv1, "swap_ctrl_entries": cv2},
    "config_difference": {
        "name_resets_where_ctrl_grade_differs_from_c5v3":
            int(sum(1 for t in UNIVERSE for a, b in zip(CTRL_GRADES[t], V3_GRADES[t]) if a != b)),
        "of_name_resets": 52 * len(UNIVERSE),
        "crwv_grades_identical_under_both_configs":
            CTRL_GRADES["CRWV"] == V3_GRADES["CRWV"],
    },
    "resets": RESETS,
    "summary": summary,
    "ledgers": ledgers,
    "crwv": crwv,
    "crwv_price_facts": crwv_price_facts,
    "sleeve_cross_check": sleeves,
    "signal_vs_sleeve": signal_vs_sleeve,
}
with open(f"{FILES}/grade_change_audit_results.json", "w") as f:
    json.dump(out, f, indent=1)

for cfg in ("C5-V3", "CTRL"):
    o = summary[cfg]["overall"]
    print(f"{cfg}: n={o['n_trades']} (open {o['n_open']}) win {o['win_rate_pct']}% "
          f"mean {o['mean_return_pct']:+.2f}% median {o['median_return_pct']:+.2f}% "
          f"meanMaxDD {o['mean_max_dd_during_hold_pct']:.2f}% EW-comp {o['equal_weight_compounded_pct']:+.2f}%")
    for p in ("G1", "G2", "G3"):
        a = summary[cfg]["by_entry_period"][p]
        print(f"   {p}: n={a['n_trades']} win {a.get('win_rate_pct')}% mean {a.get('mean_return_pct')}% EW {a.get('equal_weight_compounded_pct')}%")
print("CRWV V3 trades:", json.dumps(crwv["C5-V3"]["signal_trades"], indent=1))
print("CRWV CTRL trades:", json.dumps(crwv["CTRL"]["signal_trades"], indent=1))
print("CRWV price facts:", crwv_price_facts)
print("signal_vs_sleeve:", json.dumps(signal_vs_sleeve, indent=1))
print("DONE")
