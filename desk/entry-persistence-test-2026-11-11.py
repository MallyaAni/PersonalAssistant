#!/usr/bin/env python3
"""Test #53 — entry-persistence filter on the DISPLAYED daily-grade signals.

Follow-up to test #52 (chart-signal-backtest-2026-11-11.py). ONE change vs
#52: entry timing. Baseline enters at the close of the first session of an
A/A+ streak; PERSIST-k enters at the close of the k-th consecutive A/A+
session, only if the streak survives to k (shorter streaks are skipped
and counted). Exit unchanged: first close below A. Prices: the close_adj
series embedded in h3-paper-trading/grade_actions_daily.json. PRICE-ONLY.
Window: the full span of the actions file (2022-10-03 -> 2026-11-10).

Machinery: the actions stream is transformed per variant (the Buy moved
to the streak's k-th session) and the episodes are built by the
head-to-head runner's audit_name / aggregate
(repo-grade-ingestion/head_to_head_audit.py), which self-checks exactly
against #52. The BASELINE variant here must reproduce #52's published
results exactly — hard stop (assert) if it does not.

Pre-registered bar (experiment-register.md, #53): a variant PASSES only if
ALL hold: (i) median closed-episode return > 0; (ii) mean closed-episode
return >= baseline mean; (iii) win rate >= 55%; (iv) >= 100 closed
episodes. Smallest passing k is the verdict's pick; none passing closes
the line.

Read-only on all live artefacts. Outputs:
  entry_persistence_trades.csv, entry_persistence_results.json
"""
import json, csv, statistics, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, "repo-grade-ingestion"))
import head_to_head_audit as h2h  # noqa: E402  (audit_name / aggregate)

SRC = os.path.join(BASE, "h3-paper-trading", "grade_actions_daily.json")
R52 = os.path.join(BASE, "chart_signal_backtest_results.json")
LOSERS8 = ["CRWV", "NEE", "ANET", "UNH", "ASML", "SNPS", "NBIS", "KO"]
KS = [2, 3, 5]

doc = json.load(open(SRC))
sessions = doc["sessions"]
sidx = {s: i for i, s in enumerate(sessions)}
actions = doc["actions"]
r52 = json.load(open(R52))


def streaks(rows):
    """Yield (buy_idx, sell_idx_or_None, streak_len) per A/A+ streak.
    A streak starts at a 'Buy' row; its A sessions run until the 'Sell'
    row (exclusive) or the end of the rows (open streak)."""
    out = []
    i, n = 0, len(rows)
    while i < n:
        if rows[i]["action"] == "Buy":
            j = i + 1
            while j < n and rows[j]["action"] != "Sell":
                j += 1
            out.append((i, j if j < n else None, j - i))
            i = j
        else:
            i += 1
    return out


def transform(rows, k):
    """Return (new_rows, skipped) for PERSIST-k. skipped is a list of
    dicts describing each streak that ended (or sits open) before
    session k and was therefore never entered."""
    rows = [dict(r) for r in rows]
    skipped = []
    for buy_i, sell_i, slen in streaks(rows):
        if slen >= k:
            if k > 1:
                rows[buy_i]["action"] = "Hold"          # neutralised start
                rows[buy_i + k - 1]["action"] = "Buy"    # delayed entry
        else:
            rows[buy_i]["action"] = "Wait"              # never entered
            if sell_i is not None:
                rows[sell_i]["action"] = "Wait"         # no position, no exit
            skipped.append({
                "streak_start": rows[buy_i]["date"],
                "streak_sessions": slen,
                "streak_end": (rows[sell_i]["date"] if sell_i is not None
                               else rows[-1]["date"]),
                "status": "closed" if sell_i is not None else "open",
                "baseline_entry_price": rows[buy_i]["close_adj"],
                "exit_price": (rows[sell_i]["close_adj"] if sell_i is not None
                               else rows[-1]["close_adj"]),
            })
    return rows, skipped


def run_variant(k):
    """k=None -> baseline (original stream). Returns dict with trades,
    per_name, aggregate, skipped (per ticker)."""
    trades, per_name, skipped_by = [], {}, {}
    for t in sorted(actions):
        rows = actions[t]
        px = {r["date"]: r["close_adj"] for r in rows
              if r.get("close_adj") is not None}
        if k is None:
            vrows, skipped = rows, []
        else:
            vrows, skipped = transform(rows, k)
        eps, stats = h2h.audit_name(t, vrows, sidx, px)
        for e in eps:
            e["variant"] = "BASELINE" if k is None else f"PERSIST-{k}"
            # streak (baseline) entry for reference
            e["streak_start"] = e["buy_date"] if k is None else None
        trades.extend(eps)
        if stats is not None:
            closed = [e for e in eps if e["status"] == "closed"]
            stats["sum_closed_pct"] = (sum(e["return_pct"] for e in closed)
                                       if closed else None)
            per_name[t] = stats
        if skipped:
            skipped_by[t] = skipped
    agg = h2h.aggregate(trades, per_name)
    closed_all = [e for e in trades if e["status"] == "closed"]
    agg["sum_closed_pct"] = sum(e["return_pct"] for e in closed_all)
    agg["skipped_streaks"] = sum(len(v) for v in skipped_by.values())
    agg["skipped_closed"] = sum(1 for v in skipped_by.values()
                                for s in v if s["status"] == "closed")
    agg["skipped_open"] = sum(1 for v in skipped_by.values()
                              for s in v if s["status"] == "open")
    return {"trades": trades, "per_name": per_name, "aggregate": agg,
            "skipped": skipped_by}


variants = {}
variants["BASELINE"] = run_variant(None)
for k in KS:
    variants[f"PERSIST-{k}"] = run_variant(k)

# ---- hard stop: BASELINE must reproduce #52 exactly ----
b = variants["BASELINE"]
a52, b52 = r52["aggregate"], b["aggregate"]
for key in ("episodes_total", "closed", "open", "wins"):
    assert b52[key] == a52[key], (key, b52[key], a52[key])
for key in ("win_rate_pct", "mean_return_pct", "median_return_pct"):
    assert abs(b52[key] - a52[key]) < 1e-9, (key, b52[key], a52[key])
assert (b["per_name"]["CRWV"]["compounded_closed_pct"]
        == r52["per_name"]["CRWV"]["compounded_closed_pct"])
assert (b["per_name"]["ORCL"]["compounded_closed_pct"]
        == r52["per_name"]["ORCL"]["compounded_closed_pct"])
assert ([(e["buy_date"], e["sell_date"], e["return_pct"])
         for e in b["trades"] if e["ticker"] == "ORCL"]
        == [(e["buy_date"], e["sell_date"], e["return_pct"])
            for e in r52["orcl_episodes"]])
print("BASELINE reproduces #52 exactly: 273 Buys / 269 closed / 4 open; "
      f"win {b52['win_rate_pct']:.1f}%, mean {b52['mean_return_pct']:+.2f}%, "
      f"median {b52['median_return_pct']:+.2f}%")

# ---- streak-start reference for variant trades (for the CSV) ----
streak_start_of = {}
for t, rows in actions.items():
    for buy_i, sell_i, slen in streaks(rows):
        streak_start_of[(t, rows[buy_i]["date"])] = rows[buy_i]["date"]
for name, v in variants.items():
    if name == "BASELINE":
        continue
    for e in v["trades"]:
        # the streak this episode belongs to starts at the latest Buy
        # (baseline) on or before the entry date
        cands = [d for (tt, d) in streak_start_of
                 if tt == e["ticker"] and d <= e["buy_date"]]
        e["streak_start"] = max(cands) if cands else None

# ---- pre-registered bar ----
base_mean = b52["mean_return_pct"]
bar = {}
for name, v in variants.items():
    if name == "BASELINE":
        continue
    a = v["aggregate"]
    legs = {
        "median_gt_0": a["median_return_pct"] > 0,
        "mean_ge_baseline": a["mean_return_pct"] >= base_mean,
        "win_rate_ge_55": a["win_rate_pct"] >= 55.0,
        "closed_ge_100": a["closed"] >= 100,
    }
    bar[name] = {**legs, "PASS": all(legs.values())}
passing = [k for k in KS if bar[f"PERSIST-{k}"]["PASS"]]
verdict_pick = f"PERSIST-{min(passing)}" if passing else None

# ---- descriptive decomposition: losers-8 vs rest (sum of closed returns)
def closed_sum_by(v, names):
    return sum(v["per_name"][t]["sum_closed_pct"] or 0.0
               for t in names if t in v["per_name"])
all_names = sorted({t for v in variants.values() for t in v["per_name"]})
rest = [t for t in all_names if t not in LOSERS8]
decomp = {}
for name, v in variants.items():
    if name == "BASELINE":
        continue
    d_tot = v["aggregate"]["sum_closed_pct"] - b["aggregate"]["sum_closed_pct"]
    d_los = closed_sum_by(v, LOSERS8) - closed_sum_by(b, LOSERS8)
    d_crwv = ((v["per_name"]["CRWV"]["sum_closed_pct"] or 0.0)
              - (b["per_name"]["CRWV"]["sum_closed_pct"] or 0.0))
    decomp[name] = {
        "delta_sum_total_pp": d_tot,
        "delta_sum_losers8_pp": d_los,
        "delta_sum_crwv_pp": d_crwv,
        "delta_sum_rest_pp": d_tot - d_los,
        "losers8_share_of_delta_pct": (100 * d_los / d_tot) if d_tot else None,
    }

out = {
    "source": SRC, "window": [sessions[0], sessions[-1]],
    "bar": {"baseline_mean_pct": base_mean, "results": bar,
            "smallest_passing": verdict_pick},
    "variants": {name: {"aggregate": v["aggregate"],
                        "per_name": v["per_name"],
                        "skipped": v["skipped"]}
                 for name, v in variants.items()},
    "decomposition": decomp,
    "focus_episodes": {
        t: {name: [e for e in v["trades"] if e["ticker"] == t]
            for name, v in variants.items()}
        for t in ("CRWV", "ORCL")},
    "focus_skipped": {
        t: {name: v["skipped"].get(t, [])
            for name, v in variants.items() if name != "BASELINE"}
        for t in ("CRWV", "ORCL")},
}
json.dump(out, open(os.path.join(BASE, "entry_persistence_results.json"), "w"),
          indent=1, default=str)

with open(os.path.join(BASE, "entry_persistence_trades.csv"), "w",
          newline="") as f:
    w = csv.writer(f)
    w.writerow(["variant", "ticker", "streak_start", "entry_date",
                "entry_grade", "entry_price", "exit_date", "exit_grade",
                "exit_price", "status", "return_pct", "sessions_held",
                "peak_return_pct", "trough_return_pct"])
    for name, v in variants.items():
        for e in sorted(v["trades"], key=lambda x: (x["ticker"],
                                                    x["buy_date"])):
            w.writerow([name, e["ticker"], e.get("streak_start"),
                        e["buy_date"], e["buy_grade"], round(e["buy_price"], 4),
                        e["sell_date"], e["sell_grade"],
                        round(e["sell_price"], 4), e["status"],
                        round(e["return_pct"], 2), e["sessions_held"],
                        round(e["peak_return_pct"], 2),
                        round(e["trough_return_pct"], 2)])

for name, v in variants.items():
    a = v["aggregate"]
    print(f"{name}: closed {a['closed']} (open {a['open']}), "
          f"skipped {a['skipped_streaks']} streaks "
          f"({a['skipped_closed']} closed / {a['skipped_open']} open), "
          f"win {a['win_rate_pct']:.1f}%, mean {a['mean_return_pct']:+.2f}%, "
          f"median {a['median_return_pct']:+.2f}%, "
          f"sum {a['sum_closed_pct']:+.1f}pp")
print("BAR:", json.dumps(bar, indent=1))
print("Smallest passing:", verdict_pick)
print("DECOMP:", json.dumps(decomp, indent=1))
