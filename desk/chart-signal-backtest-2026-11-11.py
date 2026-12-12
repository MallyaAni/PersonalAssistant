#!/usr/bin/env python3
"""Test #52 — backtest of the DISPLAYED daily-grade chart signals.

Signals are taken EXACTLY as the dashboard charts render them, from
h3-paper-trading/grade_actions_daily.json (per-name daily completed C5-V3
grades; action from grade transition vs prior session):
  Buy  = first session of an A/A+ streak  -> enter at that session's close
  Sell = first session the grade falls below A -> exit at that session's close
Episodes still open at the last session are marked at the latest close and
reported separately as OPEN.

Prices: the close_adj series embedded in the actions file itself (the
grading harness's adjusted closes — the same series the charts plot).
PRICE-ONLY, no trading costs (Ani's standing evaluation convention).
Window: full span of the actions file.

Read-only on all live artefacts. Outputs:
  chart_signal_backtest_trades.csv, chart_signal_backtest_results.json
"""
import json, csv, statistics, os

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "h3-paper-trading", "grade_actions_daily.json")

d = json.load(open(SRC))
sessions = d["sessions"]
sidx = {s: i for i, s in enumerate(sessions)}
actions = d["actions"]
file_counts = d["counts"]

trades = []          # one row per episode
per_name = {}

for t in sorted(actions):
    rows = actions[t]
    # price series from the file itself (sessions with a close_adj)
    px = {r["date"]: r["close_adj"] for r in rows if r.get("close_adj") is not None}
    dates_sorted = [r["date"] for r in rows if r.get("close_adj") is not None]
    first_px_date, last_px_date = dates_sorted[0], dates_sorted[-1]

    eps = []
    open_ep = None
    for r in rows:
        a = r["action"]
        if a == "Buy":
            assert open_ep is None, f"{t}: Buy while open at {r['date']}"
            assert r.get("close_adj") is not None, f"{t}: Buy without price {r['date']}"
            open_ep = {"ticker": t, "buy_date": r["date"], "buy_price": r["close_adj"],
                       "buy_grade": r["grade"]}
        elif a == "Sell":
            assert open_ep is not None, f"{t}: Sell while flat at {r['date']}"
            assert r.get("close_adj") is not None, f"{t}: Sell without price {r['date']}"
            ep = dict(open_ep)
            ep.update({"status": "closed", "sell_date": r["date"],
                       "sell_price": r["close_adj"], "sell_grade": r["grade"]})
            eps.append(ep)
            open_ep = None
    if open_ep is not None:
        ep = dict(open_ep)
        ep.update({"status": "open", "sell_date": last_px_date,
                   "sell_price": px[last_px_date], "sell_grade": rows[-1]["grade"]})
        eps.append(ep)

    for ep in eps:
        b, s = ep["buy_date"], ep["sell_date"]
        seg = [px[dt] for dt in dates_sorted if b <= dt <= s]
        ep["return_pct"] = (ep["sell_price"] / ep["buy_price"] - 1) * 100
        ep["sessions_held"] = sidx[s] - sidx[b]
        ep["peak_return_pct"] = (max(seg) / ep["buy_price"] - 1) * 100
        ep["trough_return_pct"] = (min(seg) / ep["buy_price"] - 1) * 100
        ep["giveback_pp"] = ep["peak_return_pct"] - ep["return_pct"]
        trades.append(ep)

    closed = [e for e in eps if e["status"] == "closed"]
    opn = [e for e in eps if e["status"] == "open"]
    def comp(es):
        v = 1.0
        for e in es:
            v *= 1 + e["return_pct"] / 100
        return (v - 1) * 100
    in_mkt = sum(sidx[e["sell_date"]] - sidx[e["buy_date"]] for e in eps)
    exposure = 100 * in_mkt / max(1, (sidx[last_px_date] - sidx[first_px_date]))
    bh_full = (px[last_px_date] / px[first_px_date] - 1) * 100
    bh_from_first_buy = None
    if eps:
        bh_from_first_buy = (px[last_px_date] / eps[0]["buy_price"] - 1) * 100
    per_name[t] = {
        "episodes": len(eps), "closed": len(closed), "open": len(opn),
        "wins": sum(1 for e in closed if e["return_pct"] > 0),
        "win_rate_pct": (100 * sum(1 for e in closed if e["return_pct"] > 0) / len(closed)) if closed else None,
        "mean_return_pct": statistics.mean([e["return_pct"] for e in closed]) if closed else None,
        "median_return_pct": statistics.median([e["return_pct"] for e in closed]) if closed else None,
        "compounded_closed_pct": comp(closed) if closed else None,
        "compounded_incl_open_pct": comp(eps) if eps else None,
        "buy_hold_full_span_pct": bh_full,
        "exposure_pct": exposure,
        "buy_hold_from_first_buy_pct": bh_from_first_buy,
        "span": [first_px_date, last_px_date],
    }

# ---- reconciliation: audit trade list vs the actions file, both ways ----
n_buy = sum(v["episodes"] for v in per_name.values())
n_sell = sum(v["closed"] for v in per_name.values())
recon = {
    "file_buy_count": file_counts["Buy"], "audit_buy_count": n_buy,
    "file_sell_count": file_counts["Sell"], "audit_sell_count": n_sell,
    "file_open_implied": file_counts["Buy"] - file_counts["Sell"],
    "audit_open_count": sum(v["open"] for v in per_name.values()),
}
assert n_buy == file_counts["Buy"], recon
assert n_sell == file_counts["Sell"], recon
# per-marker check: every Buy/Sell row in the file is consumed exactly once
for t, rows in actions.items():
    fb = sum(1 for r in rows if r["action"] == "Buy")
    fs = sum(1 for r in rows if r["action"] == "Sell")
    assert fb == per_name[t]["episodes"] and fs == per_name[t]["closed"], (t, fb, fs)

closed_all = [e for e in trades if e["status"] == "closed"]
open_all = [e for e in trades if e["status"] == "open"]
agg = {
    "episodes_total": len(trades), "closed": len(closed_all), "open": len(open_all),
    "wins": sum(1 for e in closed_all if e["return_pct"] > 0),
    "win_rate_pct": 100 * sum(1 for e in closed_all if e["return_pct"] > 0) / len(closed_all),
    "mean_return_pct": statistics.mean([e["return_pct"] for e in closed_all]),
    "median_return_pct": statistics.median([e["return_pct"] for e in closed_all]),
    "mean_sessions_held": statistics.mean([e["sessions_held"] for e in closed_all]),
    "names_with_episodes": sum(1 for v in per_name.values() if v["episodes"] > 0),
    "names_profitable_closed": sum(1 for v in per_name.values()
                                   if v["compounded_closed_pct"] is not None and v["compounded_closed_pct"] > 0),
    "names_losing_closed": sorted([t for t, v in per_name.items()
                                   if v["compounded_closed_pct"] is not None and v["compounded_closed_pct"] < 0]),
    # diagnosis stats
    "episodes_ever_up5_closed_neg": sum(1 for e in closed_all
                                        if e["peak_return_pct"] >= 5 and e["return_pct"] < 0),
    "mean_giveback_pp": statistics.mean([e["giveback_pp"] for e in closed_all]),
    "mean_trough_pct": statistics.mean([e["trough_return_pct"] for e in closed_all]),
    "worst_episode_pct": min(e["return_pct"] for e in closed_all),
    "best_episode_pct": max(e["return_pct"] for e in closed_all),
    "episodes_never_profitable_closed_neg": sum(1 for e in closed_all
                                                if e["peak_return_pct"] < 1 and e["return_pct"] < 0),
    "names_beating_buy_hold": sorted([t for t, v in per_name.items()
                                      if v["compounded_closed_pct"] is not None
                                      and v["compounded_closed_pct"] > v["buy_hold_full_span_pct"]]),
    "names_trailing_buy_hold": sum(1 for v in per_name.values()
                                   if v["compounded_closed_pct"] is not None
                                   and v["compounded_closed_pct"] < v["buy_hold_full_span_pct"]),
    "mean_exposure_pct": statistics.mean([v["exposure_pct"] for v in per_name.values()
                                          if v["episodes"] > 0]),
    "top4_episode_returns_pct": sorted([e["return_pct"] for e in closed_all], reverse=True)[:4],
}

out = {"source": SRC, "window": [sessions[0], sessions[-1]],
       "file_counts": file_counts, "reconciliation": recon,
       "aggregate": agg, "per_name": per_name,
       "iren": {"buys": sum(1 for r in actions["IREN"] if r["action"] == "Buy"),
                "sells": sum(1 for r in actions["IREN"] if r["action"] == "Sell"),
                "holds": sum(1 for r in actions["IREN"] if r["action"] == "Hold"),
                "grades": {g: sum(1 for r in actions["IREN"] if r["grade"] == g)
                           for g in ("A+", "A", "B", "C")}},
       "orcl_episodes": [e for e in trades if e["ticker"] == "ORCL"]}
json.dump(out, open(os.path.join(BASE, "chart_signal_backtest_results.json"), "w"), indent=1)

with open(os.path.join(BASE, "chart_signal_backtest_trades.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["ticker", "buy_date", "buy_grade", "buy_price", "sell_date", "sell_grade",
                "sell_price", "status", "return_pct", "sessions_held",
                "peak_return_pct", "trough_return_pct"])
    for e in sorted(trades, key=lambda x: (x["ticker"], x["buy_date"])):
        w.writerow([e["ticker"], e["buy_date"], e["buy_grade"], round(e["buy_price"], 4),
                    e["sell_date"], e["sell_grade"], round(e["sell_price"], 4), e["status"],
                    round(e["return_pct"], 2), e["sessions_held"],
                    round(e["peak_return_pct"], 2), round(e["trough_return_pct"], 2)])

print(json.dumps(recon, indent=1))
print(json.dumps(agg, indent=1))
print("ORCL:", json.dumps(per_name["ORCL"], indent=1))
print("IREN:", json.dumps(out["iren"], indent=1))
