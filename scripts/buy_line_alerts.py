#!/usr/bin/env python3
"""A/A+ buy-line cross alerts (Ani approved 2026-12-16).

Two pings per ticker per day at most:
1. Heads-up the minute an A/A+ name crosses its buy line intraday on
   volume pace >1.2x its own usual pace.
2. Fifteen minutes later, once: confirmed if price is still above the
   line and most minutes since the cross closed above it, with plain
   reversal checks (price vs today's average price, QQQ vs its average
   price today, room to the next price-ceiling zone); if price fell
   back below the line (or most minutes did), a not-holding / wait
   ping instead, with no buy lean.

Buy line = higher of (descending trendline value today, top of first
price-ceiling zone above prior close within 15%) — clearing both is
the breakout confirmation (CLS Dec 16: ceiling top $218.80).
Plain language only in alert lines: no VWAP/regime/trigger/resistance
wording. State: ~/hooks/state/buy-line-alerts.json via hook wrapper
passing --state; per day per ticker it remembers first-cross
time/price/line and whether the second ping already went out.
--replay TICKER DATE --buy-line X replays a past session's minute
bars and prints both pings. --self-test runs synthetic checks.
Earnings-within-7-days note only; other events are not checked here.
"""
import argparse, json, os, sys, urllib.request
from datetime import date, datetime
from zoneinfo import ZoneInfo

GOAL = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
# Real ET zone, not a fixed -05:00: a fixed winter offset reads every
# bar an hour late once DST starts (Mar 14, 2027), shifting the
# session window and cross/confirm minutes.
ET = ZoneInfo("America/New_York")
CONFIRM_AFTER_MIN = 15
# Regular-session close (minutes after midnight ET) from the shared
# market-calendar gate via the hook wrapper; 960 normal, 780 on
# early-close days. Holiday silence is the wrapper's gate.
CLOSE_MIN = int(os.environ.get("MC_CLOSE_MIN") or 960)
# Best Buys BUY OFF (Dec 29, 2026): Test #143 FAIL; #54/#128 A/A+
# breakout win 32% vs B/C 52%. Live buy-line pings are a BUY lean,
# so live() is silent while off. --self-test/--replay stay for
# research. Mirror compose/desk BEST_BUYS_ENABLED.
BEST_BUYS_ENABLED = False


def fetch(ticker, interval, rng):
    u = f"https://query2.finance.yahoo.com/v8/finance/chart/{ticker}?interval={interval}&range={rng}&includePrePost=false"
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=15))["chart"]["result"][0]


def bars_of(result, day=None, upto_minutes=None):
    """Minute bars as dicts with ET date/minutes, close, high, low, volume."""
    q = result["indicators"]["quote"][0]
    out = []
    for i, ts in enumerate(result["timestamp"]):
        d = datetime.fromtimestamp(ts, ET)
        if day is not None and str(d.date()) != day:
            continue
        mins = d.hour * 60 + d.minute
        if upto_minutes is not None and mins > upto_minutes:
            continue
        c = q["close"][i]
        if c is None:
            continue
        out.append({"date": str(d.date()), "minutes": mins,
                    "time": d.strftime("%H:%M"), "close": c,
                    "high": q["high"][i] or c, "low": q["low"][i] or c,
                    "volume": q["volume"][i] or 0})
    return out


def avg_price_today(bars):
    """Volume-weighted average price of the bars given (today so far)."""
    vol = sum(b["volume"] for b in bars)
    if not vol:
        return None
    return sum((b["high"] + b["low"] + b["close"]) / 3 * b["volume"]
               for b in bars) / vol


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


def next_ceiling(z, price):
    """First price-ceiling zone whose top is above price, or None."""
    for zone in sorted(z.get("resistance_zones") or [], key=lambda x: x["lo"]):
        if zone["hi"] > price:
            return zone
    return None


def volume_pace(cum_vol, avg_daily, minutes_elapsed):
    expected = avg_daily * max(minutes_elapsed, 15) / 390  # open auction smoothing
    return cum_vol / expected if expected else 0


def evaluate(ticker, grade, line, price, pace, catalyst=None):
    """First ping: immediate cross heads-up."""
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
    l2 += " Checking again in 15 minutes whether it holds."
    return {"kind": "cross", "ticker": ticker, "grade": grade,
            "price": round(price, 2), "buy_line": line,
            "volume_pace": round(pace, 2), "late": late, "lines": [l1, l2]}


def confirmation(ticker, grade, line, price, closes_since_cross,
                 own_avg=None, qqq_price=None, qqq_avg=None,
                 ceiling=None, catalyst=None):
    """Second ping, ~15 min after the cross. Confirmed only if price is
    still above the line and most minutes since the cross closed above
    it. Any check whose data is missing is omitted, never invented."""
    above = sum(1 for c in closes_since_cross if c >= line)
    total = len(closes_since_cross)
    held = price >= line and total > 0 and above * 2 > total
    checks, negatives = [], 0
    if own_avg:
        side = "above" if price >= own_avg else "below"
        negatives += price < own_avg
        checks.append(f"{side} today's average price ${own_avg:.2f}")
    if qqq_price and qqq_avg:
        side = "above" if qqq_price >= qqq_avg else "below"
        negatives += qqq_price < qqq_avg
        checks.append(f"QQQ {side} its average price today")
    room_pct = None
    if ceiling:
        room_pct = max((ceiling["lo"] / price - 1) * 100, 0.0)
        if room_pct < 2:
            negatives += 1
            checks.append(f"little room — next price ceiling ${ceiling['lo']:.2f} is only {room_pct:.1f}% above")
        else:
            checks.append(f"next price ceiling ${ceiling['lo']:.2f}, about {room_pct:.0f}% above")
    ext = (price / line - 1) * 100
    if held:
        l1 = (f"Holding — {ticker} ${price:.2f} still over ${line:.2f} "
              f"15 minutes after crossing ({above} of {total} minutes above).")
        if checks:
            l1 += " " + "; ".join(c[0].upper() + c[1:] for c in checks) + "."
        if ext > 5:
            l2 = f"Lean: confirmed but late, {ext:.0f}% past the line — chasing here; wait for a pullback to ${line:.2f}."
        elif negatives:
            l2 = "Lean: holding, but a check above is against it — smaller size or wait for a pullback."
        else:
            l2 = f"Lean: confirmed — the other half if it holds ${line:.2f} into the close."
    else:
        l1 = (f"Breakout not holding — {ticker} ${price:.2f} vs ${line:.2f} buy line "
              f"15 minutes after crossing ({above} of {total} minutes above).")
        if checks:
            l1 += " " + "; ".join(c[0].upper() + c[1:] for c in checks) + "."
        l2 = "Lean: wait — do not chase a cross that fell back; a fresh cross on volume is the next heads-up."
    if catalyst:
        l2 += f" Event {catalyst}: good print runs, bad print reverses — size for both."
    return {"kind": "confirmed" if held else "not_holding",
            "ticker": ticker, "grade": grade, "price": round(price, 2),
            "buy_line": line, "minutes_above": above, "minutes_total": total,
            "avg_price_today": round(own_avg, 2) if own_avg else None,
            "qqq_price": round(qqq_price, 2) if qqq_price else None,
            "qqq_avg_price_today": round(qqq_avg, 2) if qqq_avg else None,
            "next_ceiling_lo": ceiling["lo"] if ceiling else None,
            "room_pct": round(room_pct, 1) if room_pct is not None else None,
            "lines": [l1, l2]}


def maybe_confirm(entry, now_minutes, **kw):
    """Fire the second ping once, at/after 15 min past the cross.
    Mutates entry['confirm_sent']; returns the ping or None."""
    if entry.get("confirm_sent"):
        return None
    if now_minutes - entry["cross_minutes"] < CONFIRM_AFTER_MIN:
        return None
    entry["confirm_sent"] = True
    return confirmation(entry["ticker"], entry["grade"], entry["buy_line"], **kw)


def catalyst_from_data(data, ticker, today):
    """Earnings-within-7-days note from parsed earnings_verified.json.

    Actual file shape: {TICKER: [{"date": "YYYY-MM-DD", ...}, ...]}
    plus a "_note" string — the old reader expected a list of
    {"ticker", "eventDate"} rows (or {"earnings": [...]}) and so
    matched nothing, silently disabling the warning. The legacy
    row shape is still accepted."""
    rows = []
    if isinstance(data, dict) and isinstance(data.get(ticker), list):
        rows = [(ticker, r.get("date") or r.get("eventDate"))
                for r in data[ticker] if isinstance(r, dict)]
    else:
        raw = data if isinstance(data, list) else (
            data.get("earnings", []) if isinstance(data, dict) else [])
        rows = [(r.get("ticker"), r.get("eventDate") or r.get("date"))
                for r in raw if isinstance(r, dict)]
    upcoming = []
    for t, ds in rows:
        if t == ticker and ds:
            d = date.fromisoformat(str(ds)[:10])
            if 0 <= (d - today).days <= 7:
                upcoming.append(d)
    if upcoming:
        return f"{ticker} earnings {min(upcoming).isoformat()}"
    return None


def catalyst_for(ticker, today):
    try:
        data = json.load(open(f"{GOAL}/data/earnings_verified.json"))
        return catalyst_from_data(data, ticker, today)
    except Exception:
        return None


def load_state(state_path, today):
    try:
        state = json.load(open(state_path))
    except Exception:
        state = {}
    day = state.get(str(today), {})
    if isinstance(day, list):  # old format: tickers only, no cross time kept
        day = {t: {"ticker": t, "confirm_sent": True, "legacy": True}
               for t in day}
    state[str(today)] = day
    return state, day


def save_state(state_path, state):
    os.makedirs(os.path.dirname(state_path) or ".", exist_ok=True)
    json.dump(state, open(state_path, "w"))


def live(state_path):
    now = datetime.now(ET)
    today = now.date()
    now_min = now.hour * 60 + now.minute
    # New crosses only in market hours; a pending 15-min check from a
    # late-day cross may still fire on closing bars until close+20m
    # (16:20 normal, 13:20 on early-close days).
    if today.weekday() >= 5 or not (9 * 60 + 30 <= now_min < CLOSE_MIN + 20):
        return []
    grades = {r["ticker"]: r["grade"] for r in
              json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))["daily_grades"]}
    zones = json.load(open(f"{GOAL}/zones_trendlines.json"))["tickers"]
    state, day = load_state(state_path, today)
    out, qqq = [], None  # qqq: (price, avg) fetched lazily once

    def qqq_check():
        nonlocal qqq
        if qqq is None:
            try:
                qb = bars_of(fetch("QQQ", "1m", "1d"), str(today))
                qqq = (qb[-1]["close"], avg_price_today(qb)) if qb else (None, None)
            except Exception as e:
                print(f"QQQ: {e}", file=sys.stderr)
                qqq = (None, None)
        return qqq

    for t, g in grades.items():
        if g not in ("A", "A+") or t not in zones:
            continue
        entry = day.get(t)
        if entry and entry.get("confirm_sent"):
            continue
        try:
            intra_bars = bars_of(fetch(t, "1m", "1d"), str(today))
            if not intra_bars:
                continue
            price = intra_bars[-1]["close"]
            if now_min >= CLOSE_MIN and not entry:
                continue  # no new crosses after the close
            if entry:  # second ping due?
                if now_min - entry["cross_minutes"] < CONFIRM_AFTER_MIN:
                    continue
                since = [b["close"] for b in intra_bars
                         if b["minutes"] >= entry["cross_minutes"]]
                qp, qa = qqq_check()
                hit = maybe_confirm(
                    entry, now_min, price=price, closes_since_cross=since,
                    own_avg=avg_price_today(intra_bars), qqq_price=qp,
                    qqq_avg=qa, ceiling=next_ceiling(zones[t], price),
                    catalyst=catalyst_for(t, today))
                if hit:
                    hit["time_et"] = now.strftime("%H:%M")
                    out.append(hit)
                continue
            daily = fetch(t, "1d", "3mo")["indicators"]["quote"][0]
            closes = [c for c in daily["close"] if c]
            vols = [v for v in daily["volume"] if v]
            prev_close, avg_vol = closes[-2], sum(vols[-21:-1]) / 20
            line = buy_line(zones[t], today, prev_close)
            if line is None:
                continue
            cum = sum(b["volume"] for b in intra_bars)
            mins = now_min - (9 * 60 + 30)
            hit = evaluate(t, g, line, price,
                           volume_pace(cum, avg_vol, mins),
                           catalyst_for(t, today))
            if hit:
                hit["time_et"] = now.strftime("%H:%M")
                out.append(hit)
                day[t] = {"ticker": t, "grade": g, "buy_line": line,
                          "cross_minutes": now_min,
                          "cross_time_et": now.strftime("%H:%M"),
                          "cross_price": round(price, 2),
                          "confirm_sent": False}
        except Exception as e:
            print(f"{t}: {e}", file=sys.stderr)
    save_state(state_path, state)
    return out


def replay(ticker, day, line):
    daily = fetch(ticker, "1d", "3mo")["indicators"]["quote"][0]
    vols = [v for v in daily["volume"] if v]
    avg_vol = sum(vols[-21:-1]) / 20
    bars = bars_of(fetch(ticker, "1m", "5d"), day)
    try:
        zones = json.load(open(f"{GOAL}/zones_trendlines.json"))["tickers"]
        zone = zones.get(ticker, {})
    except Exception:
        zone = {}
    out, cum, entry = [], 0, None
    for i, b in enumerate(bars):
        cum += b["volume"]
        if entry is None:
            mins = b["minutes"] - (9 * 60 + 30)
            hit = evaluate(ticker, "A+", line, b["close"],
                           volume_pace(cum, avg_vol, mins))
            if hit:
                hit["replay_time_et"] = b["time"]
                out.append(hit)
                entry = {"ticker": ticker, "grade": "A+", "buy_line": line,
                         "cross_minutes": b["minutes"],
                         "cross_time_et": b["time"],
                         "cross_price": round(b["close"], 2),
                         "confirm_sent": False}
            continue
        if b["minutes"] - entry["cross_minutes"] >= CONFIRM_AFTER_MIN:
            since = [x["close"] for x in bars[:i + 1]
                     if x["minutes"] >= entry["cross_minutes"]]
            qp = qa = None
            try:
                qb = bars_of(fetch("QQQ", "1m", "5d"), day,
                             upto_minutes=b["minutes"])
                if qb:
                    qp, qa = qb[-1]["close"], avg_price_today(qb)
            except Exception as e:
                print(f"QQQ replay: {e}", file=sys.stderr)
            hit = maybe_confirm(
                entry, b["minutes"], price=b["close"],
                closes_since_cross=since,
                own_avg=avg_price_today(bars[:i + 1]), qqq_price=qp,
                qqq_avg=qa, ceiling=next_ceiling(zone, b["close"]))
            if hit:
                hit["replay_time_et"] = b["time"]
                hit["zones_as_of"] = zone.get("as_of")
                out.append(hit)
            break
    return out


def self_test():
    results = {}
    # Synthetic fail: cross, then back below the line by minute 15.
    entry = {"ticker": "TEST", "grade": "A", "buy_line": 100.0,
             "cross_minutes": 570, "cross_time_et": "09:30",
             "cross_price": 101.0, "confirm_sent": False}
    closes = [101.0, 100.5, 100.2] + [99.0] * 13  # 3 of 16 minutes above
    ping = maybe_confirm(entry, 585, price=99.0, closes_since_cross=closes,
                         own_avg=100.4, qqq_price=500.0, qqq_avg=501.0,
                         ceiling={"lo": 100.8, "hi": 102.0})
    assert ping and ping["kind"] == "not_holding", ping
    assert "wait" in ping["lines"][1] and "half" not in ping["lines"][1]
    results["synthetic_fail"] = ping["lines"]
    # Dedupe: no third ping, however often polled after.
    assert maybe_confirm(entry, 586, price=103.0,
                         closes_since_cross=[103.0] * 17) is None
    assert maybe_confirm(entry, 700, price=103.0,
                         closes_since_cross=[103.0] * 17) is None
    results["dedupe_no_third_ping"] = True
    # Too early: nothing before 15 minutes, and state not consumed.
    e2 = dict(entry, confirm_sent=False)
    assert maybe_confirm(e2, 584, price=102.0,
                         closes_since_cross=[102.0] * 15) is None
    assert e2["confirm_sent"] is False
    results["no_ping_before_15_min"] = True
    # Synthetic hold with all checks good.
    ping = maybe_confirm(e2, 585, price=102.0,
                         closes_since_cross=[101.0 + i * 0.05 for i in range(16)],
                         own_avg=101.2, qqq_price=505.0, qqq_avg=503.0,
                         ceiling={"lo": 108.0, "hi": 110.0})
    assert ping["kind"] == "confirmed" and ping["room_pct"] > 2, ping
    results["synthetic_confirmed"] = ping["lines"]
    # Missing check data is omitted, not invented.
    ping = confirmation("TEST", "A", 100.0, 102.0, [102.0] * 16)
    assert ping["avg_price_today"] is None and "average price" not in ping["lines"][0]
    results["missing_checks_omitted"] = True
    # Plain language: no jargon in any generated line.
    for lines in (results["synthetic_fail"], results["synthetic_confirmed"]):
        for word in ("VWAP", "regime", "trigger", "resistance"):
            assert word.lower() not in " ".join(lines).lower()
    results["plain_language"] = True
    return {"self_test": "pass", "results": results}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="/home/hatch/hooks/state/buy-line-alerts.json")
    ap.add_argument("--replay", nargs=2, metavar=("TICKER", "DATE"))
    ap.add_argument("--buy-line", type=float)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        result = self_test()
    elif a.replay:
        result = replay(a.replay[0], a.replay[1], a.buy_line)
    elif not BEST_BUYS_ENABLED:
        result = []
    else:
        result = live(a.state)
    print(json.dumps(result))
