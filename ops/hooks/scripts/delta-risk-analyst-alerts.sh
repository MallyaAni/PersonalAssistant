#!/usr/bin/env bash
set -euo pipefail
source "$HATCH_HOOK_RUNTIME"

# Delta risk analyst — LIVE standing rule (adopted 2026-12-13, Ani
# direction on voice call: "go live with it"). CONVERT recommendation
# is part of the live decision system alongside trim/rotation.
# Execution remains Ani's; Buddy never trades.
#
# Basis: Test #109 (conversion on strength) + Ani's selector
# design: NO fixed template. At a trigger, the selector
# (stock-system/delta-analyst/selector.py) evaluates the full
# term structure — weekly 7d/14d, 30d, 45d, 90d, 180d, 1yr, 2yr,
# 3yr x strikes -10..-40% x sleeve 30/50% — on the #109 Monte
# Carlo conditioned on current state (distance to support, room
# to resistance, vol regime, grade, catalyst proximity), scoring
# drawdown improvement vs rally opportunity cost, premium at mid,
# assignment/gamma risk. Alert carries best + runner-up; full
# ranked table is logged. Short-dated wins when it should
# (extreme IV, catalyst days away, spike into resistance).
# Sleeve sized by Test #111 alignment score: >=0.20 -> 50%, else 30%.
# State published to delta-analyst-state.json for dashboard + desk.
#
# Trigger (the tested #107/#109 strength state), per held name:
#   price >= 10% above operative support zone top
#   AND ret5 >= +5% (price vs close 5 sessions ago)
# Operative support = support_zones + inside_zone from
# zones_trendlines.json, judged at the zones file's last close
# (same definition as risk_transfer.operative_support), derived
# fresh at every poll — no level is hardcoded here.
#
# Holdings-driven: ticker set read from current-holdings.json on
# every poll (positions only). Excluded with reasons: IRE
# (leveraged, follows IREN levels, exit-only), ASTS (short puts,
# no shares to convert), AVAV (residual 1 share), QQQ (dad's
# account, 100% cash). A new share holding with zones is picked
# up automatically.
#
# Premium: Ani confirmed fills at mid, no haircut. No real chain
# quote is available from existing sources (Yahoo options
# endpoint returns 401; cached chains cap at 65 DTE), so premium
# is Black-Scholes modeled at mid, labeled "modeled", IV proxied
# from 60d realized vol x VRP + maturity-flattened skew.
#
# Fires once per trigger episode per ticker: state tracks
# in_episode; the episode resets only when the trigger clears.
# Every evaluation is logged quietly (JSONL) for outcome scoring.
#
# Session/fetch discipline mirrors risk-transfer-destination-
# alerts: Mon-Fri 04:00-20:00 ET, NYSE calendar gate, every poll
# 09:30-10:00, every 15 min after 10:00 regular, every 5 min
# extended. Yahoo public chart API, no credentials.
#
# Test seams (never set in production): DRA_FORCE_SESSION=1 skips
# hours/holiday gate and throttles; DRA_HOLDINGS_PATH /
# DRA_ZONES_PATH / DRA_LOG_PATH point at copies;
# DRA_PRICE_OVERRIDE is JSON {"TICKER": {"price": p, "ret5": r}}
# (ret5 optional) replacing the Yahoo fetch.

GOAL_DIR="$HOME/workspace/goals/daily-end-of-day-stock-analysis"
DRA_HOLDINGS_PATH="${DRA_HOLDINGS_PATH:-$GOAL_DIR/hidden_files/current-holdings.json}"
DRA_ZONES_PATH="${DRA_ZONES_PATH:-$GOAL_DIR/files/zones_trendlines.json}"
DRA_LOG_PATH="${DRA_LOG_PATH:-$GOAL_DIR/hidden_files/delta-risk-analyst-log.jsonl}"

# --- Session gate (Mon-Fri 04:00-20:00 ET, NYSE calendar) ---
ET_HOUR_MIN="$(TZ=America/New_York date +%u-%H%M)"
DOW="${ET_HOUR_MIN%%-*}"
HM="${ET_HOUR_MIN##*-}"
NOW_MIN=$((10#${HM:0:2} * 60 + 10#${HM:2:2}))
source "$HOME/hooks/scripts/market-calendar.sh"
market_calendar_gate
SESSION="regular"
if [[ "${DRA_FORCE_SESSION:-0}" != "1" ]]; then
  if [[ "$DOW" -gt 5 ]] || [[ $NOW_MIN -lt 240 ]] || [[ $NOW_MIN -ge 1200 ]]; then
    silent "outside market hours" "{\"dow\":$DOW,\"time\":\"$HM\"}"
  fi
  if [[ "$MC_STATUS" = "holiday" ]]; then
    silent "market holiday" "{\"date\":\"$MC_DATE\"}"
  fi
  [[ $NOW_MIN -lt 570 ]] && SESSION="pre"
  [[ $NOW_MIN -ge $MC_CLOSE_MIN ]] && SESSION="post"
fi

STATE="$(hook_state_get)"

# --- Fetch throttle (mirrors risk-transfer hook; skipped in tests) ---
if [[ "${DRA_FORCE_SESSION:-0}" != "1" ]]; then
  if [[ "$SESSION" = "regular" ]]; then
    MIN="${HM:2:2}"
    if [[ "$HM" -ge 1000 ]] && [[ $((10#$MIN % 15)) -ne 0 ]]; then
      silent "throttled to 15 min after open" "{\"time\":\"$HM\"}"
    fi
  else
    LAST_FETCH="$(echo "$STATE" | jq -r '.last_fetch_min // empty')"
    if [[ -n "$LAST_FETCH" ]] && [[ $((NOW_MIN - LAST_FETCH)) -ge 0 ]] && [[ $((NOW_MIN - LAST_FETCH)) -lt 5 ]]; then
      silent "throttled extended-hours fetch" "{\"time\":\"$HM\",\"session\":\"$SESSION\"}"
    fi
    hook_state_set "$(echo "$STATE" | jq -c --argjson m "$NOW_MIN" '.last_fetch_min=$m')"
    STATE="$(hook_state_get)"
  fi
fi

# --- Evaluation ---
RESULT="$(DRA_HOLDINGS_PATH="$DRA_HOLDINGS_PATH" DRA_ZONES_PATH="$DRA_ZONES_PATH" \
  DRA_LOG_PATH="$DRA_LOG_PATH" DRA_PRICE_OVERRIDE="${DRA_PRICE_OVERRIDE:-}" \
  SESSION="$SESSION" python3 - "$STATE" <<'PY'
import datetime, json, math, os, re, subprocess, sys, urllib.request
from zoneinfo import ZoneInfo

state = json.loads(sys.argv[1] or "{}")
session = os.environ.get("SESSION", "regular")
overrides = {}
if os.environ.get("DRA_PRICE_OVERRIDE"):
    try:
        overrides = json.loads(os.environ["DRA_PRICE_OVERRIDE"])
    except Exception:
        overrides = {}

EXCLUDE = {"IRE", "ASTS", "AVAV", "QQQ"}  # reasons in script header
ET = ZoneInfo("America/New_York")
now_et = datetime.datetime.now(ET)

def fetch_series(ticker):
    """(live price, completed daily closes oldest->newest) or (None, [])."""
    hdr = {"User-Agent": "Mozilla/5.0"}
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
           f"?range=6mo&interval=1d&includePrePost=true")
    try:
        req = urllib.request.Request(url, headers=hdr)
        with urllib.request.urlopen(req, timeout=10) as r:
            d = json.load(r)
        res = d["chart"]["result"][0]
        ts = res.get("timestamp") or []
        closes = res["indicators"]["quote"][0]["close"]
        pairs = [(datetime.datetime.fromtimestamp(t, ET).date(), float(c))
                 for t, c in zip(ts, closes) if c is not None]
        if not pairs:
            return None, []
        price = res["meta"].get("regularMarketPrice")
        price = float(price) if price is not None else pairs[-1][1]
        today = now_et.date()
        completed = [c for dt, c in pairs if dt < today]
        return round(price, 2), completed
    except Exception:
        return None, []

def operative_support(entry, anchor):
    zones = list(entry.get("support_zones", []))
    zones += list(entry.get("inside_zone", []))
    if not zones:
        return None
    for z in zones:
        if float(z["lo"]) <= anchor <= float(z["hi"]):
            return z
    below = [z for z in zones if float(z["hi"]) < anchor]
    if below:
        return max(below, key=lambda z: float(z["hi"]))
    return min(zones, key=lambda z: float(z["lo"]))

def bs_put(spot, strike, years, vol, r=0.04):
    if spot <= 0 or strike <= 0 or years <= 0 or vol <= 0:
        return None
    d1 = (math.log(spot / strike) + (r + 0.5 * vol * vol) * years) / (vol * math.sqrt(years))
    d2 = d1 - vol * math.sqrt(years)
    cdf = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
    return strike * math.exp(-r * years) * cdf(-d2) - spot * cdf(-d1)

def realized_vol(closes, n=60):
    rets = [math.log(closes[i] / closes[i - 1])
            for i in range(max(1, len(closes) - n), len(closes))
            if closes[i - 1] > 0]
    if len(rets) < 20:
        return None
    m = sum(rets) / len(rets)
    var = sum((x - m) ** 2 for x in rets) / (len(rets) - 1)
    return math.sqrt(var * 252)

out = {"new_state": state, "fires": [], "evals": []}
try:
    with open(os.environ["DRA_HOLDINGS_PATH"]) as f:
        holdings = json.load(f)
    with open(os.environ["DRA_ZONES_PATH"]) as f:
        zones_doc = json.load(f)
except Exception as e:
    out["error"] = f"inputs unavailable: {e}"
    print(json.dumps(out)); sys.exit(0)

tickers = []
for t, desc in (holdings.get("tickers") or {}).items():
    if t in EXCLUDE:
        continue
    if not re.search(r"[\d,]+\s*sh\b", desc or ""):
        continue  # no share position recorded -> nothing to convert
    tickers.append(t)

tracked = dict(state.get("tracked") or {})
fires, evals = [], []
for t in sorted(tickers):
    entry = (zones_doc.get("tickers") or {}).get(t)
    if entry is None or entry.get("last_close") is None:
        evals.append({"ticker": t, "skip": "no zones"})
        continue
    zone = operative_support(entry, float(entry["last_close"]))
    if zone is None:
        evals.append({"ticker": t, "skip": "no support zone"})
        continue
    sup_top = float(zone["hi"])
    if t in overrides:
        ov = overrides[t]
        price = float(ov["price"]) if isinstance(ov, dict) else float(ov)
        ret5 = float(ov["ret5"]) if isinstance(ov, dict) and "ret5" in ov else None
        _, closes = fetch_series(t)  # RV60 still from real closes
    else:
        price, closes = fetch_series(t)
        ret5 = None
        if price is not None and len(closes) >= 5 and closes[-5] > 0:
            ret5 = price / closes[-5] - 1
    if price is None:
        evals.append({"ticker": t, "skip": "price fetch failed"})
        continue
    dist = price / sup_top - 1
    # EMA extension (Test #110: state visibility, NOT a trigger gate;
    # session-level timing arms did not beat firing at trigger)
    def ema_ext(closes, price, n):
        if not closes or len(closes) < n:
            return None
        k = 2 / (n + 1); e = closes[0]
        for c in closes[1:]:
            e = c * k + e * (1 - k)
        e_live = price * k + e * (1 - k)
        return price / e_live - 1
    ext9 = ema_ext(closes, price, 9)
    ext21 = ema_ext(closes, price, 21)
    # Combined-state score (Test #111 bar1 PASS: monotone terciles,
    # spread +3.52pp vs best single +1.21pp, rho -0.47 hold DD;
    # gating/differentiation FAIL, so visibility/urgency only,
    # trigger unchanged). Live components are proxies where the
    # historical test had richer data, labeled in the log:
    # VWAP = price vs 5-session close mean (daily proxy; real
    # intraday VWAP stretch is tracked by the VWAP alert system),
    # vol = RV60 level (iv_pct unavailable live), ATR = mean
    # absolute daily move 14d.
    def ema_val(closes, price, n):
        if not closes or len(closes) < n: return None
        k = 2 / (n + 1); e = closes[0]
        for c in closes[1:]: e = c * k + e * (1 - k)
        return price * k + e * (1 - k)
    def clip1(x): return max(-1.0, min(1.0, x))
    combined_score, combined_comp = None, None
    try:
        e9v, e21v, e50v = (ema_val(closes, price, n) for n in (9, 21, 50))
        stack = int(price > e9v) + int(e9v > e21v) + int(e21v > e50v)
        atr_frac = (sum(abs(closes[i]/closes[i-1]-1) for i in range(len(closes)-14, len(closes))) / 14) if len(closes) > 20 else None
        res_lo = [float(z["lo"]) for z in entry.get("resistance_zones", []) if float(z["lo"]) > price]
        room_ev = (min(res_lo)/price - 1) if res_lo else None
        rv = realized_vol(closes) if closes else None
        if atr_frac and room_ev is not None and rv:
            combined_comp = {
                "c_vwap_proxy": round(clip1(((price/(sum(closes[-5:])/5)-1)/atr_frac)/1.5),3),
                "c_ext": round(clip1((ext9/atr_frac)/2.0),3) if ext9 is not None else 0,
                "c_trend": round(clip1((stack-1.5)/1.5),3),
                "c_res": round(clip1((0.10-room_ev)/0.10),3),
                "c_vol_proxy": round(clip1((rv-0.50)/0.50),3),
                "stack": stack, "room_pct": round(room_ev*100,2)}
            combined_score = round(sum(v for k,v in combined_comp.items()
                                       if k.startswith("c_"))/5, 3)
    except Exception:
        combined_score, combined_comp = None, None
    trigger = dist >= 0.10 and ret5 is not None and ret5 >= 0.05
    prev = tracked.get(t) or {}
    in_episode = bool(prev.get("in_episode"))
    fire = trigger and not in_episode
    ev = {"ts": now_et.isoformat(timespec="seconds"), "ticker": t,
          "price": price, "support_top": sup_top,
          "dist_pct": round(dist * 100, 2),
          "ret5_pct": round(ret5 * 100, 2) if ret5 is not None else None,
          "ext9_pct": round(ext9 * 100, 2) if ext9 is not None else None,
          "ext21_pct": round(ext21 * 100, 2) if ext21 is not None else None,
          "combined_score": combined_score, "combined_comp": combined_comp,
          "trigger": trigger, "fire": fire, "session": session,
          "zones_as_of": entry.get("as_of")}
    evals.append(ev)
    if fire:
        vol = realized_vol(closes) if closes else None
        res_zones = [float(z["lo"]) for z in entry.get("resistance_zones", [])
                     if float(z["lo"]) > price]
        room = (min(res_zones) / price - 1) if res_zones else None
        grade, grade_as_of, catalyst_days = None, None, None
        try:
            with open(os.path.join(os.path.dirname(os.environ["DRA_ZONES_PATH"]),
                                   "grades_eq.json")) as f:
                g = json.load(f)
            grade_as_of = g.get("generated_at")
            for x in g.get("live_grades_informational", []):
                if x.get("ticker") == t:
                    grade = x.get("grade")
        except Exception:
            pass
        try:
            with open(os.path.join(os.path.dirname(os.environ["DRA_ZONES_PATH"]),
                                   "data", "earnings_dates.json")) as f:
                ed = json.load(f)
            future = [d for d in (ed.get(t) or {}).get("dates", [])
                      if d >= now_et.date().isoformat()]
            if future:
                catalyst_days = (datetime.date.fromisoformat(future[0])
                                 - now_et.date()).days
        except Exception:
            pass
        sel_state = dict(spot=price, dist_to_support=round(dist, 4),
                         room_to_resistance=round(room, 4) if room is not None else None,
                         rv60=round(vol, 4) if vol else None,
                         grade=grade, catalyst_days=catalyst_days,
                         ext9=round(ext9, 4) if ext9 is not None else None,
                         ext21=round(ext21, 4) if ext21 is not None else None,
                         combined_score=combined_score)
        recommendation = None
        try:
            sleeve = 0.50 if (combined_score or 0) >= 0.20 else 0.30
            proc = subprocess.run(
                [sys.executable,
                 os.path.expanduser("~/workspace/stock-system/delta-analyst/selector.py"),
                 "--state", json.dumps(sel_state),
                 "--sleeve", str(sleeve),
                 "--paths", os.environ.get("DRA_SELECTOR_PATHS", "2000")],
                capture_output=True, text=True, timeout=100)
            sel = json.loads(proc.stdout)
            recommendation = dict(best=sel["best"], runner_up=sel["runner_up"],
                                  drift_mix=sel["drift_mix"])
            table_path = os.environ["DRA_LOG_PATH"].replace(
                "delta-risk-analyst-log.jsonl",
                "delta-risk-analyst-tables.jsonl")
            with open(table_path, "a") as f:
                f.write(json.dumps(dict(ts=ev["ts"], ticker=t,
                                        state=sel_state,
                                        grade_as_of=grade_as_of,
                                        ranked=sel["ranked"])) + "\n")
        except Exception as e:
            recommendation = dict(error=f"selector failed: {e}")
        # --- Guards (audit 2026-12-13, delta-analyst/audit-2026-12-13.md):
        # warnings only, no rule change. Assignment/margin/tax/session/
        # liquidity checks the selector does not model.
        guards = []
        try:
            best = (recommendation or {}).get("best") or {}
            m_sh = re.search(r"([\d,]+)\s*sh\b", (holdings.get("tickers") or {}).get(t) or "")
            shares = int(m_sh.group(1).replace(",", "")) if m_sh else None
            if best and shares:
                contracts = max(1, round(best["sleeve"] * shares / 100))
                strike = price * (1 + best["strike_dist"])
                prem_sh = price * best["premium_mid_pct_spot"] / 100
                obligation = strike * 100 * contracts
                regt = max(0.20 * price - max(price - strike, 0) + prem_sh,
                           0.10 * strike + prem_sh, 1.0) * 100 * contracts
                guards.append(
                    f"assignment obligation ~${obligation:,.0f} "
                    f"({contracts} contracts x ${strike:,.2f} strike); "
                    f"cash-secured need ~${obligation - prem_sh*100*contracts:,.0f} "
                    f"after premium; Reg T margin est ~${regt:,.0f} at entry, "
                    f"grows in a selloff (house req may exceed Reg T). "
                    f"Stack check: add existing short-put obligations "
                    f"(e.g. ASTS) before sizing; keep sale proceeds as "
                    f"collateral or margin call risk returns.")
                if best["expiry_days"] >= 180:
                    guards.append(
                        "LEAPS/far-dated: verify listed expiry+strike exist "
                        "and spread/OI before trading; modeled mid is not a "
                        "quote. Early assignment if deep ITM and extrinsic "
                        "< interest on strike.")
                if catalyst_days is not None and catalyst_days <= min(45, best["expiry_days"]):
                    guards.append(
                        f"earnings/catalyst in ~{catalyst_days}d inside the "
                        f"option life: IV crush after the print is not in "
                        f"the selector IV path; premium may be event-inflated.")
            if session != "regular":
                guards.append(
                    f"fired in {session} session: options do not trade "
                    f"outside 09:30-16:00 ET; re-verify price/structure "
                    f"at the open before acting.")
            guards.append(
                "tax/account: conversion sells shares in taxable; if at a "
                "loss, selling the put / rebuying shares / assignment "
                "within 30 days may wash the loss (deferred into basis). "
                "Sleeve % is of total shares incl. HSA/IRA lots that may "
                "not permit short puts; size contracts off the taxable "
                "lot actually sold.")
        except Exception as e:
            guards.append(f"guard computation failed: {e}")
        fires.append({
            "guards": guards,
            "ticker": t, "price": price, "support_top": sup_top,
            "dist_pct": round(dist * 100, 1),
            "ret5_pct": round(ret5 * 100, 1),
            "ext9_pct": round(ext9 * 100, 1) if ext9 is not None else None,
            "ext21_pct": round(ext21 * 100, 1) if ext21 is not None else None,
            "combined_score": combined_score,
            "state": sel_state, "grade_as_of": grade_as_of,
            "recommendation": recommendation,
            "premium_basis": "modeled mid (BS, IV=RV60xVRP+skew); "
                             "no real chain quote source (Yahoo 401); "
                             "Ani fills at mid, no haircut",
            "session": session,
        })
    tracked[t] = {"in_episode": trigger,
                  "last_price": price,
                  "last_eval": ev["ts"]}

# Quiet evaluation log (outcome scoring; never alerted).
try:
    with open(os.environ["DRA_LOG_PATH"], "a") as f:
        for ev in evals:
            f.write(json.dumps(ev) + "\n")
except Exception:
    pass

# Publish live analyst state for dashboard + DeepMatter desk (parity:
# both read this one file). Recommendation persists while in episode.
try:
    state_path = os.path.join(os.path.dirname(os.environ["DRA_LOG_PATH"]),
                              "delta-analyst-state.json")
    prev_tickers = {}
    try:
        with open(state_path) as f:
            prev_tickers = json.load(f).get("tickers") or {}
    except Exception:
        pass
    fires_by = {f["ticker"]: f for f in fires}
    tickers_out = {}
    for ev in evals:
        if "price" not in ev:
            continue
        t = ev["ticker"]
        entry = dict(ev)
        if t in fires_by:
            entry["recommendation"] = fires_by[t].get("recommendation")
        elif ev.get("trigger") and (prev_tickers.get(t) or {}).get("recommendation"):
            entry["recommendation"] = prev_tickers[t]["recommendation"]
        else:
            entry["recommendation"] = None
        tickers_out[t] = entry
    with open(state_path, "w") as f:
        json.dump({"updated_at": now_et.isoformat(timespec="seconds"),
                   "live_rule": "delta-risk-analyst adopted 2026-12-13",
                   "tickers": tickers_out}, f)
except Exception:
    pass

new_state = dict(state)
new_state["tracked"] = tracked
out.update({"new_state": new_state, "fires": fires, "evals": evals})
print(json.dumps(out))
PY
)"

NEW_STATE="$(echo "$RESULT" | jq -c '.new_state')"
hook_state_set "$NEW_STATE"

NFIRES="$(echo "$RESULT" | jq '.fires | length')"
if [[ "$NFIRES" = "0" ]]; then
  silent "no strength trigger" "$(echo "$RESULT" | jq -c '{evals: .evals}')"
fi

FIRST="$(echo "$RESULT" | jq -c '.fires[0]')"
REASON="CONVERT — $(echo "$FIRST" | jq -r '.ticker') \$$(echo "$FIRST" | jq -r '.price'), +$(echo "$FIRST" | jq -r '.dist_pct')% above support, +$(echo "$FIRST" | jq -r '.ext9_pct')% vs 9EMA, combined score $(echo "$FIRST" | jq -r '.combined_score')"
PAYLOAD="$(echo "$RESULT" | jq -c '{fires: .fires, evals: .evals}')"
wake "$REASON" "$PAYLOAD"
