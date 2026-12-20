#!/usr/bin/env python3
"""DRAM level-cross alerts (held position coverage).

Levels are derived at poll time by ~/hooks/scripts/zone-levels.py from
zones_trendlines.json. No zone level is hardcoded here. The hook shell
restricts polling to the regular session; this module evaluates one
fresh regular-session print against the current support/resistance zone
edges, with the same alias dedupe and 30-minute per-level-value cooldown
as the IREN/SNDK level hooks.

First poll of a session seeds prior sides from the prior completed close
(zones file last_close when its as_of predates today), so a gap through a
level at the open still pings. A zones rebuild mid-session re-seeds sides
at the current price instead, so a rebuild never fires as a cross.
Alerts only; never trades and changes no live rule or grade.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

TICKER = "DRAM"
ET = ZoneInfo("America/New_York")
HOME = os.path.expanduser("~")
HOLDINGS = (f"{HOME}/workspace/goals/daily-end-of-day-stock-analysis"
            "/hidden_files/current-holdings.json")
ZONES = (f"{HOME}/workspace/goals/daily-end-of-day-stock-analysis"
         "/files/zones_trendlines.json")
ZONE_LEVELS = f"{HOME}/hooks/scripts/zone-levels.py"
DEFAULT_STATE = f"{HOME}/hooks/state/dram-level-alerts.json"
COOLDOWN_SECS = 1800
MAX_PRINT_AGE_SECS = 180


def held_shares(holdings):
    pd = (holdings.get("position_details") or {}).get(TICKER) or {}
    if pd.get("kind") == "shares" and (pd.get("shares") or 0) > 0:
        return pd["shares"]
    return 0


def side(price, level):
    return 1 if price >= level else 0


def evaluate(price, zones, prior_close, zones_as_of, today, now_epoch,
             state, shares, first_poll_window=False):
    """Return (payload_or_None, new_state, info). Pure; no I/O."""
    levels = zones["levels"]
    fingerprint = zones["fingerprint"]
    new_state = dict(state)
    sides = dict(state.get("sides") or {})
    cooldown = {k: v for k, v in (state.get("alert_cooldown") or {}).items()
                if isinstance(v, dict)
                and now_epoch - int(v.get("epoch", 0)) < 86400}
    first_session_poll = state.get("last_session_date") != today
    fingerprint_changed = state.get("zone_fingerprint") not in (None, fingerprint)
    gap_seed = (first_session_poll and prior_close and prior_close > 0
                and zones_as_of and zones_as_of < today
                and (bool(sides) or first_poll_window))

    crossed = []
    for lv in levels:
        name, value = lv["name"], float(lv["value"])
        now_side = side(price, value)
        if name in sides and not (fingerprint_changed and not first_session_poll):
            prev_side = sides[name]
        elif gap_seed:
            prev_side = side(float(prior_close), value)
        else:
            prev_side = now_side
        if prev_side != now_side:
            crossed.append({
                "level": name, "price": value,
                "direction": "up" if now_side else "down",
                "side": lv["side"], "zone_lo": lv["zone_lo"],
                "zone_hi": lv["zone_hi"], "touches": lv.get("touches"),
                "last_touch": lv.get("last_touch"),
            })
        sides[name] = now_side

    kept, suppressed, seen = [], 0, set()
    for c in crossed:
        lvl = float(c["price"])
        key = str(round(lvl, 2))
        sig = (key, c["direction"])
        if sig in seen:
            suppressed += 1
            continue
        seen.add(sig)
        last = cooldown.get(key)
        if last and now_epoch - int(last.get("epoch", 0)) < COOLDOWN_SECS:
            beyond = (price - lvl) if c["direction"] == "up" else (lvl - price)
            if beyond * 100 < lvl:  # less than 1% beyond the level
                suppressed += 1
                continue
        kept.append(c)
        cooldown[key] = {"epoch": now_epoch, "direction": c["direction"],
                         "price": price}

    new_state.update({
        "sides": sides,
        "zone_fingerprint": fingerprint,
        "alert_cooldown": cooldown,
        "last_session_date": today,
        "last_price": price,
        "last_poll_epoch": now_epoch,
    })
    info = {"crossed_raw": len(crossed), "suppressed": suppressed,
            "gap_seed": bool(gap_seed),
            "fingerprint_changed": bool(fingerprint_changed)}
    if not kept:
        return None, new_state, info

    values = sorted(float(lv["value"]) for lv in levels)
    above = next((v for v in values if v > price), None)
    below = next((v for v in reversed(values) if v < price), None)
    # Lead with the cross closest to price; mention any others by count.
    lead = min(kept, key=lambda c: abs(price - float(c["price"])))
    verb = "above" if lead["direction"] == "up" else "below"
    zone = (f"${lead['zone_lo']:.2f}–${lead['zone_hi']:.2f}"
            if lead["zone_lo"] != lead["zone_hi"]
            else f"${lead['zone_lo']:.2f}")
    extra = f" (+{len(kept) - 1} more level)" if len(kept) > 1 else ""
    line1 = (f"Watch — {TICKER} ${price:.2f}, crossed {verb} "
             f"{lead['side']} ${float(lead['price']):.2f} (zone {zone}){extra}.")
    if lead["direction"] == "down":
        nxt = f"Next support ${below:.2f}." if below else "No lower zone on file."
    else:
        nxt = (f"Next resistance ${above:.2f}." if above
               else "No higher zone on file.")
    line2 = f"Lean: wait for close, hold. {nxt}"
    payload = {
        "ticker": TICKER, "price": price, "shares": shares,
        "session": "regular", "crossed": kept,
        "nearest_above": above, "nearest_below": below,
        "zones_as_of": zones_as_of, "lines": [line1, line2],
    }
    return payload, new_state, info


def fetch_price(now_epoch):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           f"{TICKER}?range=1d&interval=1m&includePrePost=false")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        d = json.load(resp)
    res = d["chart"]["result"][0]
    closes = res["indicators"]["quote"][0]["close"]
    stamps = res.get("timestamp") or []
    for i in range(len(closes) - 1, -1, -1):
        if closes[i] is not None and i < len(stamps):
            ts = int(stamps[i])
            if now_epoch - ts > MAX_PRINT_AGE_SECS:
                return None, ts
            return round(float(closes[i]), 2), ts
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default=DEFAULT_STATE)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--price", type=float, help="replay only")
    ap.add_argument("--now-epoch", type=int, help="replay only")
    ap.add_argument("--today", help="replay only, YYYY-MM-DD ET")
    args = ap.parse_args()

    now_epoch = args.now_epoch or int(time.time())
    now_et = datetime.fromtimestamp(now_epoch, ET)
    today = args.today or now_et.date().isoformat()

    try:
        with open(HOLDINGS) as f:
            shares = held_shares(json.load(f))
    except Exception:
        shares = 0
    if not shares:
        print(json.dumps({"alerts": [], "reason": f"{TICKER} not held"}))
        return 0

    out = subprocess.run(["python3", ZONE_LEVELS, TICKER],
                         capture_output=True, text=True, timeout=30)
    try:
        zones = json.loads(out.stdout)
        if "levels" not in zones:
            raise ValueError(zones.get("error", "no levels"))
        with open(ZONES) as f:
            zt = json.load(f)["tickers"][TICKER]
        prior_close, zones_as_of = zt.get("last_close"), zt.get("as_of")
    except Exception as e:
        print(json.dumps({"alerts": [], "reason": f"zones unavailable: {e}"}))
        return 0

    if args.price is not None:
        price, print_ts = args.price, now_epoch
    else:
        try:
            price, print_ts = fetch_price(now_epoch)
        except Exception as e:
            print(json.dumps({"alerts": [], "reason": f"price fetch failed: {e}"}))
            return 0
        if price is None:
            print(json.dumps({"alerts": [], "reason": "no fresh regular print",
                              "print_ts": print_ts}))
            return 0

    try:
        with open(args.state) as f:
            state = json.load(f)
        if not isinstance(state, dict):
            state = {}
    except Exception:
        state = {}

    minutes = now_et.hour * 60 + now_et.minute
    payload, new_state, info = evaluate(
        price, zones, prior_close, zones_as_of, today, now_epoch, state,
        shares, first_poll_window=570 <= minutes < 585)
    if not args.dry_run:
        os.makedirs(os.path.dirname(args.state), exist_ok=True)
        tmp = f"{args.state}.tmp"
        with open(tmp, "w") as f:
            json.dump(new_state, f)
        os.replace(tmp, args.state)
    print(json.dumps({"alerts": [payload] if payload else [],
                      "price": price, "print_ts": print_ts, **info}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
