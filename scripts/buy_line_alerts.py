#!/usr/bin/env python3
"""A/A+ buy-line cross alerts (Ani approved 2026-12-16).

Fires once per ticker per day when an A/A+ name crosses its buy line
intraday on volume pace >1.2x. Buy line = higher of (descending
trendline value today, top of first price-ceiling zone above prior
close within 15%) — clearing both is the breakout confirmation
(CLS Dec 16: trendline ~$206.53, ceiling top $218.80, named trigger).
Plain language only. State: ~/hooks/state/buy-line-alerts.json via
hook wrapper passing --state. --replay TICKER DATE --buy-line X
replays a past session minute bars and prints first fire.
"""
import argparse, json, sys, urllib.request
from datetime import date, datetime, timedelta, timezone

GOAL = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
ET = timezone(timedelta(hours=-5))

def fetch(ticker, interval, rng):
    u = f"https://query2.finance.yahoo.com/v8/finance/chart/{ticker}?interval={interval}&range={rng}&includePrePost=false"
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=15))["chart"]["result"][0]

def buy_line(z, today, prev_close):
    cands = []
    desc = (z.get("trendlines") or {}).get("descending")
    if desc and desc.get("status", "active") == "active":
        d2 = date.fromisoformat(desc["p2"][0])
        cands.append(desc["p2"][1] + desc["slope_per_day"] * (today - d2).days)
    for zone in z.get("resistance_zones") or []:
        if prev_close < zone["hi"] <= prev_close * 1.15:
            cands.append(zone["hi"]); break
    above = [c for c in cands if c > prev_close]
    return round(max(above), 2) if above else None

def volume_pace(cum_vol, avg_daily, minutes_elapsed):
    expected = avg_daily * max(minutes_elapsed, 15) / 390  # open auction smoothing
    return cum_vol / expected if expected else 0

def evaluate(ticker, grade, line, price, pace, catalyst=None):
    if grade not in ("A", "A+") or line is None or price < line or pace <= 1.2:
        return None
    ext = (price / line - 1) * 100
    late = ext > 5
    l1 = f"Buy line crossed — {ticker} ${price:.2f} over ${line:.2f}, volume {pace:.1f}x usual pace."
    if late:
        l2 = f"Lean: late, {ext:.0f}% past the line — chasing here; wait for a pullback to ${line:.2f}."
    else:
        l2 = f"Lean: early, {ext:.1f}% past the line — half now, half if it holds ${line:.2f} into the close."
    if catalyst:
        l2 += f" Event {catalyst}: good print runs, bad print reverses — size for both."
    return {"ticker": ticker, "grade": grade, "price": round(price, 2),
            "buy_line": line, "volume_pace": round(pace, 2), "late": late,
            "lines": [l1, l2]}

def catalyst_for(ticker, today):
    try:
        data = json.load(open(f"{GOAL}/data/earnings_verified.json"))
        rows = data if isinstance(data, list) else data.get("earnings", [])
        for r in rows:
            if r.get("ticker") == ticker:
                d = date.fromisoformat(r["eventDate"][:10])
                if 0 <= (d - today).days <= 7:
                    return f"{ticker} earnings {d.isoformat()}"
    except Exception:
        pass
    return None

def live(state_path):
    now = datetime.now(ET)
    today = now.date()
    if today.weekday() >= 5 or not (9 * 60 + 30 <= now.hour * 60 + now.minute < 16 * 60):
        return []
    grades = {r["ticker"]: r["grade"] for r in
              json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))["daily_grades"]}
    zones = json.load(open(f"{GOAL}/zones_trendlines.json"))["tickers"]
    try:
        state = json.load(open(state_path))
    except Exception:
        state = {}
    fired = state.get(str(today), [])
    out = []
    for t, g in grades.items():
        if g not in ("A", "A+") or t in fired or t not in zones:
            continue
        try:
            daily = fetch(t, "1d", "3mo")["indicators"]["quote"][0]
            closes = [c for c in daily["close"] if c]
            vols = [v for v in daily["volume"] if v]
            prev_close, avg_vol = closes[-2], sum(vols[-21:-1]) / 20
            line = buy_line(zones[t], today, prev_close)
            if line is None:
                continue
            intra = fetch(t, "1m", "1d")
            q = intra["indicators"]["quote"][0]
            price = [c for c in q["close"] if c][-1]
            cum = sum(v for v in q["volume"] if v)
            mins = (now.hour * 60 + now.minute) - (9 * 60 + 30)
            hit = evaluate(t, g, line, price, volume_pace(cum, avg_vol, mins),
                           catalyst_for(t, today))
            if hit:
                out.append(hit); fired.append(t)
        except Exception as e:
            print(f"{t}: {e}", file=sys.stderr)
    state[str(today)] = fired
    json.dump(state, open(state_path, "w"))
    return out

def replay(ticker, day, line):
    daily = fetch(ticker, "1d", "3mo")["indicators"]["quote"][0]
    vols = [v for v in daily["volume"] if v]
    avg_vol = sum(vols[-21:-1]) / 20
    r = fetch(ticker, "1m", "5d")
    q = r["indicators"]["quote"][0]
    cum = 0
    for ts, c, v in zip(r["timestamp"], q["close"], q["volume"]):
        d = datetime.fromtimestamp(ts, ET)
        if str(d.date()) != day or c is None:
            continue
        cum += v or 0
        mins = (d.hour * 60 + d.minute) - (9 * 60 + 30)
        hit = evaluate(ticker, "A+", line, c, volume_pace(cum, avg_vol, mins))
        if hit:
            hit["replay_time_et"] = d.strftime("%H:%M")
            return hit
    return None

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="/home/hatch/hooks/state/buy-line-alerts.json")
    ap.add_argument("--replay", nargs=2, metavar=("TICKER", "DATE"))
    ap.add_argument("--buy-line", type=float)
    a = ap.parse_args()
    result = replay(a.replay[0], a.replay[1], a.buy_line) if a.replay else live(a.state)
    print(json.dumps(result))
