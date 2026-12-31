#!/usr/bin/env python3
"""Market dial (Tests #162 and #163): how much QQQ the rule would own. OFF until Ani says yes.

Reads QQQ's closes and says what the pot holds and whether the next close brings a trade. Percent only: no amounts,
no orders, nothing sent, no page changed.

  python3 desk/dial_today.py                      asks Yahoo for QQQ, prints one sentence
  python3 desk/dial_today.py --closes FILE.csv    columns day,close (dividends and splits put back)
  python3 desk/dial_today.py --json OUT.json      the same facts for both pages, from one place
  python3 desk/dial_today.py --preview            what it would say, marked as a preview while the dial is off

It is switched on by a private file that never enters the repository (hidden_files/market-dial.json in the goal folder):
  {"mode": "on", "form": "tested" | "no borrowing", "yes_date": "YYYY-MM-DD", "tqqq_ok": true | false}
No file, or anything missing in it: off. "tested" also needs tqqq_ok, because leveraged products are excluded by a
standing rule of Ani's (Dec 6, 2026) that only Ani can lift.

The rule, unchanged from test-162/market_dial.py: 1.5 of QQQ more than 1% above its 200-day average, 0.5 more than 1%
below, no change in between. Decided at a close, done at the next one. A buy waits while the catalyst guard is armed,
a sale never waits. Why and with what weak points: desk/dial-proposal-2026-12-31.md
"""
import argparse
import csv
import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard_events  # noqa: E402

DAYS, BAND = 200, 0.01                       # the rule of #162, locked
DRIFT = 8                                    # points a fund may stray from its share before the mix is put right
STOP = 25                                    # percent behind simply holding QQQ since the first purchase
COST, BORROW, BILLS = 0.0010, 0.015, 0.04    # as in #162; bills only for the comparison with QQQ, given in the private file if it moves
MIX = {"tested": {1: {"QQQ": 75, "TQQQ": 25, "bills": 0}, 0: {"QQQ": 50, "TQQQ": 0, "bills": 50}},
       "no borrowing": {1: {"QQQ": 100, "TQQQ": 0, "bills": 0}, 0: {"QQQ": 50, "TQQQ": 0, "bills": 50}}}
SETTINGS = Path(os.environ.get("MARKET_DIAL_SETTINGS", Path.home() / "workspace" / "goals" / "daily-end-of-day-stock-analysis" / "hidden_files" / "market-dial.json"))


def decisions(closes):
    """1 above the average, 0 below it, as before inside the band. None until there are 200 closes."""
    out, now, total = [], None, 0.0
    for i, c in enumerate(closes):
        total += c - (closes[i - DAYS] if i >= DAYS else 0.0)
        if i >= DAYS - 1:
            mean = total / DAYS
            now = 1 if c > mean * (1 + BAND) else 0 if c < mean * (1 - BAND) else int(c > mean) if now is None else now
        out.append(now)
    return out


def settings(path=None):
    """The private file, or why the dial is off."""
    path = Path(path or SETTINGS)
    try:
        s = json.loads(path.read_text())
        date.fromisoformat(s["yes_date"])
        if s["mode"] != "on" or s["form"] not in MIX:
            return None, "no yes on file"
        if s["form"] == "tested" and s.get("tqqq_ok") is not True:
            return None, "the tested form needs Ani's exception for TQQQ"
        return s, None
    except (OSError, ValueError, KeyError, TypeError):
        return None, "no yes on file"


def fault(days, closes, today):
    """Why no instruction may be given today, or None."""
    if len(closes) != len(days) or len(closes) < DAYS + 1:
        return "fewer than 201 closes"
    d = [date.fromisoformat(x) for x in days[-(DAYS + 60):]]
    if any((b - a).days <= 0 or (b - a).days > 5 for a, b in zip(d, d[1:])):
        return "days are missing or out of order"
    near = closes[-(DAYS + 60):]
    if any(not c > 0 for c in near) or any(abs(b / a - 1) > 0.25 for a, b in zip(near, near[1:])):
        return "a close looks wrong"
    last = today
    while not guard_events.is_nyse_session(last):
        last -= timedelta(days=1)
    if d[-1] != last:
        return f"the last close is from {d[-1].isoformat()}, not from {last.isoformat()}"
    return None


def walk(days, closes, yes_date, form, armed, bills=BILLS):
    """What the pot owns after each close since the yes, and how it stands against holding QQQ from its first purchase."""
    state, own, pot, hold, low, trades = decisions(closes), None, 1.0, 1.0, 0.0, []
    amount = {k: (v["QQQ"] + 3 * v["TQQQ"]) / 100 for k, v in MIX[form].items()}
    for i in range(1, len(days)):
        if own is not None:
            r, b = closes[i] / closes[i - 1] - 1, bills / 252
            pot *= 1 + b + amount[own] * (r - b) - max(amount[own] - 1, 0) * BORROW / 252
            hold *= 1 + r
        want = state[i - 1]                                                   # decided at the close before
        if days[i] >= yes_date and want is not None and want != own and (own == 1 or not armed(days[i])):
            pot *= 1 - COST * abs(amount[want] - (amount[own] if own is not None else 0.0))
            trades.append((days[i], want))
            own = want
        low = max(low, 1 - pot / hold)
    return {"own": own, "want": state[-1], "behind": 1 - pot / hold, "worst": low, "trades": trades}


def report(days, closes, today, s=None, why=None, armed=None, preview=False):
    """All facts for the pages, percent only."""
    armed = armed or (lambda d: guard_events.guard_status(d)["armed"])
    if s is None and not preview:
        return {"on": False, "text": f"Market dial: off, {why or 'no yes on file'}."}
    bad = fault(days, closes, today)
    if bad:
        return {"on": s is not None, "fault": bad, "text": f"Market dial: no instruction today, {bad}."}
    s = s or {"form": "tested", "yes_date": today.isoformat()}
    mean = sum(closes[-DAYS:]) / DAYS
    w = walk(days, closes, s["yes_date"], s["form"], armed, s.get("bills", BILLS))
    out = {"on": not preview, "as_of": days[-1], "form": s["form"], "above": bool(w["want"]), "distance_pct": round(100 * (closes[-1] / mean - 1), 1),
           "buy_line": round(mean * (1 + BAND), 2), "sell_line": round(mean * (1 - BAND), 2), "holds": MIX[s["form"]][w["own"]] if w["own"] is not None else None,
           "wants": MIX[s["form"]][w["want"]], "behind_holding_pct": round(100 * w["behind"], 1), "stopped": 100 * w["worst"] >= STOP, "preview": preview}
    side = f"QQQ closed {abs(out['distance_pct']):.1f}% {'above' if out['distance_pct'] >= 0 else 'below'} its 200-day average"
    words = lambda m: ", ".join(f"{v}% {k}" for k, v in m.items() if v)      # noqa: E731
    head = "Market dial (preview, not live)" if preview else "Market dial"
    if out["stopped"]:
        out["text"] = f"{head}: stopped. The pot fell {STOP}% behind holding QQQ. Nothing more is traded, Ani decides."
        return out
    line = f"a close {'below ' + format(out['sell_line'], '.2f') if w['want'] else 'above ' + format(out['buy_line'], '.2f')}, moving a little each day"
    if w["want"] == w["own"]:
        act = f"Holds {words(out['holds'])}. Next change: {line}."
    elif w["own"] == 1:
        act = f"At the next close: down to {words(out['wants'])}."
    else:
        nxt = date.fromisoformat(days[-1]) + timedelta(days=1)
        while not guard_events.is_nyse_session(nxt):
            nxt += timedelta(days=1)
        wait = next((d for d in (nxt + timedelta(days=k) for k in range(60)) if guard_events.is_nyse_session(d) and not armed(d.isoformat())), None)
        out["buy_day"] = wait and wait.isoformat()
        act = f"Buy at the close of {wait:%B} {wait.day}: {words(out['wants'])}." if wait else f"The guard is on without an end date, so the buy waits: {words(out['wants'])}."
        act += " The guard is on until then." if wait and wait != nxt else ""
    out["text"] = f"{head}: {'one and a half' if w['want'] and s['form'] == 'tested' else 'full' if w['want'] else 'half'}. {side}. {act}"
    return out


def put_right(shares, form, above):
    """True when a fund strayed more than 8 points from its share. shares: percent of the pot now, by fund."""
    return any(abs(shares.get(k, 0) - v) > DRIFT for k, v in MIX[form][int(above)].items())


def yahoo():
    url = "https://query1.finance.yahoo.com/v8/finance/chart/QQQ?range=2y&interval=1d&events=div%2Csplits"
    r = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())["chart"]["result"][0]
    shift = r["meta"].get("gmtoffset", -18000)
    rows = [(datetime.fromtimestamp(t + shift, timezone.utc).date().isoformat(), c) for t, c in zip(r["timestamp"], r["indicators"]["adjclose"][0]["adjclose"]) if c]
    return [d for d, _ in rows], [float(c) for _, c in rows]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--closes")
    p.add_argument("--settings")
    p.add_argument("--json")
    p.add_argument("--today", help="YYYY-MM-DD, the session whose close is in; default: today")
    p.add_argument("--preview", action="store_true")
    a = p.parse_args()
    s, why = settings(a.settings)
    if s is None and not a.preview:
        out = report([], [], date.today(), None, why)
    else:
        if a.closes:
            rows = list(csv.DictReader(open(a.closes)))
            days, closes = [r["day"] for r in rows], [float(r["close"]) for r in rows]
        else:
            days, closes = yahoo()
        out = report(days, closes, date.fromisoformat(a.today) if a.today else date.today(), s, why, preview=a.preview and s is None)
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))
    print(out["text"])


if __name__ == "__main__":
    main()
