#!/usr/bin/env python3
"""Test #91 — volatility tranche backtest (close-based zone-to-zone).

Implements files/test-91-volatility-tranche-registration.md EXACTLY as
registered 2026-12-08, before results were computed. Point-in-time zones:
for each session t the production zone build (h3-paper-trading/
build_zones_trendlines.py, episode method fixed 2026-12-07) is run on
bars[0..t-1] only — no bar from session t or later ever enters a zone,
an ATR, or a signal available at session t.

Arms: STRATEGY (zone-to-zone tranche), HOLD (never trade), DUMB
(zone-free +/-10% close-to-close rule). Costs 7.5 bps/side. Fills at the
next session's open after the signal close.
"""
import csv
import json
import statistics
import sys

sys.path.insert(0, "h3-paper-trading")
import build_zones_trendlines as bz  # production zone construction, reused

COST = 0.00075            # 7.5 bps per side (house standard, #33)
ENDOWMENT = 15000.0       # tranche capital: 15% of a $100k notional position
WARMUP = 60               # sessions before the first signal (production min)

# ---------------------------------------------------------------- data
bars = []
with open("data/hybrid_ohlc/IREN.csv") as f:
    for r in csv.DictReader(f):
        bars.append({"date": r["Date"][:10], "open": float(r["Open"]),
                     "high": float(r["High"]), "low": float(r["Low"]),
                     "close": float(r["Close"]),
                     "volume": float(r["Volume"])})
N = len(bars)
dates = [b["date"] for b in bars]
opens = [b["open"] for b in bars]
closes = [b["close"] for b in bars]

# ------------------------------------------------- point-in-time zones
# zones_in_force[t] = production daily build on bars through t-1 only,
# with last_close = close of t-1 — the production call, truncated.
zones_in_force = {}
atr_pit = {}
for t in range(WARMUP, N):
    sub = bars[:t]
    a = bz.atr14(sub)
    atr_pit[t] = a
    zones_in_force[t] = bz.build_zones(sub, sub[-1]["close"], sub, a)

# ------------------------------------------------------------- helpers
def run_arm(kind):
    """Simulate one arm. kind in {'strategy', 'dumb'}.
    Returns (equity list indexed by session, trades list, episodes list).
    HOLD is handled outside (no trades)."""
    shares0 = ENDOWMENT / closes[WARMUP - 1]
    shares = shares0
    cash = None               # None while IN
    state = "IN"
    equity = [None] * N
    equity[WARMUP - 1] = ENDOWMENT
    trades = []               # every fill
    episodes = []             # completed round trips + final open episode
    pending = None            # ('SELL'|'BUY', signal_session)
    ep = None                 # open episode record while OUT
    for t in range(WARMUP, N):
        # (1) execute pending fill at this session's open
        if pending is not None and pending[1] == t - 1:
            side = pending[0]
            px = opens[t]
            if side == "SELL":
                cash = shares * px * (1 - COST)
                trades.append({"arm": kind, "side": "SELL",
                               "signal_date": dates[t - 1],
                               "fill_date": dates[t], "fill_price": px,
                               "shares": shares})
                ep = {"sell_signal_date": dates[t - 1],
                      "sell_date": dates[t], "sell_price": px,
                      "shares_sold": shares,
                      "runaway": False,
                      "threshold": pending[2]}
                shares = 0.0
                state = "OUT"
            else:  # BUY
                shares = cash / (px * (1 + COST))
                trades.append({"arm": kind, "side": "BUY",
                               "signal_date": dates[t - 1],
                               "fill_date": dates[t], "fill_price": px,
                               "shares": shares})
                ep["rebuy_signal_date"] = dates[t - 1]
                ep["rebuy_date"] = dates[t]
                ep["rebuy_price"] = px
                ep["shares_back"] = shares
                ep["rt_return"] = shares / ep["shares_sold"] - 1.0
                ep["opp_cost_pct"] = (
                    max(0.0, px - ep["sell_price"]) * ep["shares_sold"]
                    / ENDOWMENT * 100.0) if ep["runaway"] else 0.0
                episodes.append(ep)
                ep = None
                cash = None
                state = "IN"
            pending = None
        # (2) mark equity at this close
        equity[t] = shares * closes[t] if state == "IN" else cash
        # (3) runaway check on this close while OUT (strategy arm only
        #     carries a threshold; dumb episodes have threshold None)
        if state == "OUT" and ep is not None and ep["threshold"] is not None:
            if closes[t] > ep["threshold"]:
                ep["runaway"] = True
        # (4) signal at this close -> fill at next open (needs a next open)
        if t + 1 > N - 1:
            continue
        if kind == "strategy":
            z = zones_in_force[t]
            if state == "IN":
                if z["resistance"]:
                    rz = z["resistance"][0]
                    if rz["lo"] <= closes[t] <= rz["hi"]:
                        thr = rz["hi"] + 0.5 * atr_pit[t]
                        pending = ("SELL", t, thr)
            else:  # OUT
                s_fill = ep["sell_price"]
                cands = [zz for zz in z["support"] if zz["hi"] < s_fill]
                if cands:
                    sz = cands[0]
                    if sz["lo"] <= closes[t] <= sz["hi"]:
                        pending = ("BUY", t, None)
        else:  # dumb
            r = closes[t] / closes[t - 1] - 1.0
            if state == "IN" and r >= 0.10:
                pending = ("SELL", t, None)
            elif state == "OUT" and r <= -0.10:
                pending = ("BUY", t, None)
    # final open episode, marked honestly at the final close
    open_ep = None
    if state == "OUT" and ep is not None:
        implied_shares = cash / (closes[-1] * (1 + COST))
        ep["open_at_end"] = True
        ep["implied_rt_return_marked"] = implied_shares / ep["shares_sold"] - 1.0
        ep["opp_cost_pct"] = (
            max(0.0, closes[-1] - ep["sell_price"]) * ep["shares_sold"]
            / ENDOWMENT * 100.0) if ep["runaway"] else 0.0
        open_ep = ep
    return equity, trades, episodes, open_ep, shares0


def hold_equity(shares0):
    eq = [None] * N
    eq[WARMUP - 1] = ENDOWMENT
    for t in range(WARMUP, N):
        eq[t] = shares0 * closes[t]
    return eq


shares0 = ENDOWMENT / closes[WARMUP - 1]
eq_hold = hold_equity(shares0)
eq_strat, tr_strat, ep_strat, open_strat, _ = run_arm("strategy")
eq_dumb, tr_dumb, ep_dumb, open_dumb, _ = run_arm("dumb")

# ------------------------------------------------------------ metrics
# sub-periods: tradable span 60..N-1 split 397/396/396
span = list(range(WARMUP, N))
third = len(span) // 3
bounds = [(span[0], span[third - 1]), (span[third], span[2 * third - 1]),
          (span[2 * third], span[-1])]
# -> (first_idx, last_idx); boundary close is first_idx-1


def period_return(eq, first, last):
    return eq[last] / eq[first - 1] - 1.0


def arm_stats(eq, episodes, open_ep):
    rts = [e["rt_return"] for e in episodes]
    return {
        "full_return_pct": (eq[N - 1] / ENDOWMENT - 1.0) * 100.0,
        "final_equity": eq[N - 1],
        "round_trips": len(rts),
        "win_rate_pct": (100.0 * sum(1 for r in rts if r > 0) / len(rts)
                         if rts else None),
        "median_rt_pct": (statistics.median(rts) * 100.0 if rts else None),
        "worst_rt_pct": (min(rts) * 100.0 if rts else None),
        "runaway_episodes": sum(1 for e in episodes if e["runaway"]),
        "runaway_opp_cost_pct": sum(e["opp_cost_pct"] for e in episodes),
        "open_episode": open_ep,
    }


summary = {"data": {"source": "data/hybrid_ohlc/IREN.csv",
                    "sessions": N, "span": [dates[0], dates[-1]],
                    "tradable": [dates[WARMUP], dates[-1]]},
           "subperiods": []}
for i, (first, last) in enumerate(bounds):
    row = {"period": i + 1, "from": dates[first], "to": dates[last],
           "sessions": last - first + 1}
    for name, eq in (("strategy", eq_strat), ("hold", eq_hold),
                     ("dumb", eq_dumb)):
        row[name + "_pct"] = period_return(eq, first, last) * 100.0
    row["incremental_pp"] = row["strategy_pct"] - row["hold_pct"]
    summary["subperiods"].append(row)

summary["strategy"] = arm_stats(eq_strat, ep_strat, open_strat)
summary["dumb"] = arm_stats(eq_dumb, ep_dumb, open_dumb)
summary["hold"] = {"full_return_pct": (eq_hold[N - 1] / ENDOWMENT - 1.0) * 100.0,
                   "final_equity": eq_hold[N - 1]}

s = summary["strategy"]
beats_hold = sum(1 for r in summary["subperiods"] if r["incremental_pp"] > 0)
summary["verdict_inputs"] = {
    "subperiods_beating_hold": beats_hold,
    "beats_dumb_full": summary["strategy"]["full_return_pct"]
                       > summary["dumb"]["full_return_pct"],
    "round_trips": s["round_trips"],
}
vi = summary["verdict_inputs"]
if vi["round_trips"] < 10:
    summary["verdict"] = "INSUFFICIENT SAMPLE"
elif beats_hold >= 2 and vi["beats_dumb_full"]:
    summary["verdict"] = "SUPPORTED"
else:
    summary["verdict"] = "FAILED"

# ------------------------------------------------------------ outputs
with open("test-91-volatility-tranche-trades.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["arm", "side", "signal_date", "fill_date", "fill_price",
                "shares"])
    for tr in tr_strat + tr_dumb:
        w.writerow([tr["arm"], tr["side"], tr["signal_date"],
                    tr["fill_date"], f"{tr['fill_price']:.4f}",
                    f"{tr['shares']:.4f}"])

with open("test-91-volatility-tranche-episodes.json", "w") as f:
    json.dump({"strategy": ep_strat, "dumb": ep_dumb,
               "strategy_open": open_strat, "dumb_open": open_dumb},
              f, indent=1, default=str)

print(json.dumps(summary, indent=1, default=str))
