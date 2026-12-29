#!/usr/bin/env python3
"""Short-put strike-distance alerts (held-position coverage).

Holdings-driven: every poll re-reads current-holdings.json and covers
every position_details entry with kind=short_put and contracts > 0.
No ticker, strike, or zone level is hardcoded here. For each position
the watched levels are derived at poll time from (a) the strike in the
holdings file (multiples of it) and (b) support-zone lows from
zones_trendlines.json via ~/hooks/scripts/zone-levels.py, keeping only
supports between the strike and 40% above it. A multiple within 1% of
a support level is dropped (market structure wins over arithmetic).

Cross-only, mirroring dram_level_alerts: first poll of a session seeds
prior sides from the prior completed close so a gap through a level at
the open still pings; a mid-session zones rebuild re-seeds at the
current price so a rebuild never fires as a cross; 30-minute
per-level cooldown with a >=1%-beyond bypass; alias dedupe. The shell
restricts polling to the regular session. Alerts only; never trades
and changes no live rule or grade.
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

ET = ZoneInfo("America/New_York")
HOME = os.path.expanduser("~")
GOAL = f"{HOME}/workspace/goals/daily-end-of-day-stock-analysis"
HOLDINGS = f"{GOAL}/hidden_files/current-holdings.json"
ZONES = f"{GOAL}/files/zones_trendlines.json"
ZONE_LEVELS = f"{HOME}/hooks/scripts/zone-levels.py"
DEFAULT_STATE = f"{HOME}/hooks/state/short-put-strike-alerts.json"
COOLDOWN_SECS = 1800
MAX_PRINT_AGE_SECS = 180
STRIKE_MULTIPLES = (1.25, 1.15, 1.10, 1.05, 1.00)
SUPPORT_MAX_MULT = 1.40
NEAR_DUP_PCT = 1.0


def short_put_positions(holdings):
    out = {}
    for key, pd in (holdings.get("position_details") or {}).items():
        if not isinstance(pd, dict):
            continue
        if pd.get("kind") != "short_put":
            continue
        contracts, strike = pd.get("contracts") or 0, pd.get("strike") or 0
        if contracts > 0 and strike > 0:
            # A put on a name also held as shares is keyed
            # "<TICKER>_PUT" in the holdings file (e.g. IREN_PUT next
            # to IREN shares); zones/price lookups downstream need
            # the underlying ticker, so normalize the key to it.
            # Underscore keys are never skipped outright — that
            # silently dropped exactly those positions.
            ticker = key[:-4] if key.endswith("_PUT") else key
            out[ticker] = {"contracts": contracts, "strike": float(strike),
                           "expiry": pd.get("expiry")}
    return out


def build_levels(strike, zone_levels):
    levels = []
    for lv in zone_levels or []:
        value = float(lv["value"])
        if (lv.get("side") == "support"
                and str(lv.get("name", "")).startswith("sup_lo")
                and strike < value <= strike * SUPPORT_MAX_MULT):
            levels.append({"name": lv["name"], "value": value,
                           "kind": "support",
                           "label": "support",
                           "zone_lo": lv.get("zone_lo"),
                           "zone_hi": lv.get("zone_hi"),
                           "touches": lv.get("touches")})
    supports = [lv["value"] for lv in levels]
    for mult in STRIKE_MULTIPLES:
        value = round(strike * mult, 2)
        if any(abs(value - s) * 100 < NEAR_DUP_PCT * s for s in supports):
            continue
        pct = int(round((mult - 1) * 100))
        label = "the strike" if pct == 0 else f"{pct}% above strike"
        levels.append({"name": f"strike_x{mult:.2f}_{value:.2f}",
                       "value": value, "kind": "strike_multiple",
                       "label": label, "zone_lo": None, "zone_hi": None,
                       "touches": None})
    levels.sort(key=lambda lv: lv["value"], reverse=True)
    return levels


def side(price, level):
    return 1 if price >= level else 0


def evaluate(ticker, price, levels, fingerprint, prior_close, zones_as_of,
             today, now_epoch, state, position, first_poll_window=False):
    """Return (payload_or_None, new_state, info). Pure; no I/O."""
    new_state = dict(state)
    sides = dict(state.get("sides") or {})
    cooldown = {k: v for k, v in (state.get("alert_cooldown") or {}).items()
                if isinstance(v, dict)
                and now_epoch - int(v.get("epoch", 0)) < 86400}
    first_session_poll = state.get("last_session_date") != today
    fingerprint_changed = state.get("zone_fingerprint") not in (None, fingerprint)
    # A changed strike (position rolled) re-seeds like a zones rebuild.
    strike_changed = state.get("strike") not in (None, position["strike"])
    gap_seed = (first_session_poll and prior_close and prior_close > 0
                and zones_as_of and zones_as_of < today
                and (bool(sides) or first_poll_window))

    crossed = []
    for lv in levels:
        name, value = lv["name"], float(lv["value"])
        now_side = side(price, value)
        if (name in sides and not strike_changed
                and not (fingerprint_changed and not first_session_poll)):
            prev_side = sides[name]
        elif gap_seed and not strike_changed:
            prev_side = side(float(prior_close), value)
        else:
            prev_side = now_side
        if prev_side != now_side:
            crossed.append({**lv, "direction": "up" if now_side else "down"})
        sides[name] = now_side

    kept, suppressed, seen = [], 0, set()
    for c in crossed:
        lvl = float(c["value"])
        key = str(round(lvl, 2))
        if (key, c["direction"]) in seen:
            suppressed += 1
            continue
        seen.add((key, c["direction"]))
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
        "sides": sides, "zone_fingerprint": fingerprint,
        "strike": position["strike"], "alert_cooldown": cooldown,
        "last_session_date": today, "last_price": price,
        "last_poll_epoch": now_epoch,
    })
    info = {"crossed_raw": len(crossed), "suppressed": suppressed,
            "gap_seed": bool(gap_seed),
            "fingerprint_changed": bool(fingerprint_changed),
            "levels": [lv["value"] for lv in levels]}
    if not kept:
        return None, new_state, info

    strike = position["strike"]
    dist_pct = (price / strike - 1) * 100
    values = sorted(float(lv["value"]) for lv in levels)
    above = next((v for v in values if v > price), None)
    below = next((v for v in reversed(values) if v < price), None)
    lead = min(kept, key=lambda c: abs(price - float(c["value"])))
    extra = f" (+{len(kept) - 1} more level)" if len(kept) > 1 else ""
    pos = f"short {position['contracts']} puts, strike ${strike:.2f}"
    if lead["direction"] == "down":
        line1 = (f"Watch — {ticker} ${price:.2f}, crossed below "
                 f"{lead['label']} ${float(lead['value']):.2f} ({pos}){extra}.")
        nxt = (f"Next level below ${below:.2f}." if below
               else "No watched level below.")
    else:
        line1 = (f"Watch — {ticker} ${price:.2f}, reclaimed "
                 f"{lead['label']} ${float(lead['value']):.2f} ({pos}){extra}.")
        nxt = (f"Next level above ${above:.2f}." if above
               else "No watched level above.")
    if price <= strike:
        lean = "At/below strike — closes decide, execution is yours."
    else:
        lean = f"{dist_pct:.1f}% above strike; closes decide."
    line2 = f"Lean: {lean} {nxt}"
    payload = {
        "ticker": ticker, "price": price, "position": position,
        "distance_to_strike_pct": round(dist_pct, 2),
        "session": "regular", "crossed": kept,
        "nearest_above": above, "nearest_below": below,
        "zones_as_of": zones_as_of, "lines": [line1, line2],
    }
    return payload, new_state, info


def fetch_price(ticker, now_epoch):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           f"{ticker}?range=1d&interval=1m&includePrePost=false")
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
    ap.add_argument("--price", action="append", default=[],
                    help="replay only, TICKER=VALUE")
    ap.add_argument("--now-epoch", type=int, help="replay only")
    ap.add_argument("--today", help="replay only, YYYY-MM-DD ET")
    args = ap.parse_args()
    replay_prices = {}
    for item in args.price:
        t, _, v = item.partition("=")
        replay_prices[t.strip().upper()] = float(v)

    now_epoch = args.now_epoch or int(time.time())
    now_et = datetime.fromtimestamp(now_epoch, ET)
    today = args.today or now_et.date().isoformat()
    minutes = now_et.hour * 60 + now_et.minute

    try:
        with open(HOLDINGS) as f:
            positions = short_put_positions(json.load(f))
    except Exception as e:
        print(json.dumps({"alerts": [], "reason": f"holdings unreadable: {e}"}))
        return 0
    if not positions:
        print(json.dumps({"alerts": [], "reason": "no short-put positions"}))
        return 0

    try:
        with open(args.state) as f:
            state = json.load(f)
        if not isinstance(state, dict):
            state = {}
    except Exception:
        state = {}
    ticker_states = dict(state.get("tickers") or {})

    alerts, checked = [], []
    for ticker, position in sorted(positions.items()):
        try:
            out = subprocess.run(["python3", ZONE_LEVELS, ticker],
                                 capture_output=True, text=True, timeout=30)
            zones = json.loads(out.stdout)
            if "levels" not in zones:
                raise ValueError(zones.get("error", "no levels"))
            with open(ZONES) as f:
                zt = json.load(f)["tickers"][ticker]
            prior_close, zones_as_of = zt.get("last_close"), zt.get("as_of")
        except Exception as e:
            checked.append({"ticker": ticker, "reason": f"zones unavailable: {e}"})
            continue
        if ticker in replay_prices:
            price, print_ts = replay_prices[ticker], now_epoch
        else:
            try:
                price, print_ts = fetch_price(ticker, now_epoch)
            except Exception as e:
                checked.append({"ticker": ticker,
                                "reason": f"price fetch failed: {e}"})
                continue
            if price is None:
                checked.append({"ticker": ticker,
                                "reason": "no fresh regular print",
                                "print_ts": print_ts})
                continue
        levels = build_levels(position["strike"], zones["levels"])
        payload, new_tstate, info = evaluate(
            ticker, price, levels, zones.get("fingerprint"), prior_close,
            zones_as_of, today, now_epoch, ticker_states.get(ticker) or {},
            position, first_poll_window=570 <= minutes < 585)
        ticker_states[ticker] = new_tstate
        checked.append({"ticker": ticker, "price": price, **info})
        if payload:
            alerts.append(payload)

    # Drop state for positions no longer held.
    ticker_states = {t: s for t, s in ticker_states.items() if t in positions}
    if not args.dry_run:
        os.makedirs(os.path.dirname(args.state), exist_ok=True)
        tmp = f"{args.state}.tmp"
        with open(tmp, "w") as f:
            json.dump({"tickers": ticker_states}, f)
        os.replace(tmp, args.state)
    print(json.dumps({"alerts": alerts, "checked": checked}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
