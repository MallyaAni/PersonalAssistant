#!/usr/bin/env python3
"""Test #80 — Touch hold-through conditioned on TREND x VWAP extension (BACKTEST).

Registered 2026-11-15 in experiment-register.md BEFORE this run, at Ani's
explicit direction ("you can get the data from all sessions too. You don't
have to wait"). See the #80 entry for the fixed definitions and verdict
bars — nothing here may be tuned after seeing outcomes.

Events are #78's saved 512 touches (canonical set, byte-for-byte #77/#78/#79
definitions). The new variables, both POINT-IN-TIME (nothing after the
touch enters either):
  (a) PRIMARY daily trend known before the session: prior close vs the
      prior session's daily 21 EMA (SMA-21 seed, k=2/22 — #78's series)
      and that EMA vs its value 5 daily sessions earlier.
      UP: close > EMA and EMA rising; DOWN: close < EMA and EMA falling;
      else FLAT.
  (b) SECONDARY (descriptive) intraday trend at the touch: cumulative
      session VWAP at the touch bar vs 4 bars earlier (first bar's VWAP
      for touches inside the first hour; first-bar touches flat by
      construction): >= +0.05% RISING, <= -0.05% FALLING, else FLAT.
      Both VWAPs come from the SAME fresh 15m pull, so the comparison is
      internally consistent even where Yahoo's vintage shifts levels.
Extension arm is exactly #79's, read off #78's recorded vwap_side:
  up touch EXTENDED iff level > VWAP (side=above); down touch EXTENDED iff
  level < VWAP (side=below); everything else UN-EXTENDED.

Outputs (same directory):
  intraday-trend-vwap-test-80-2026-11-15-events.csv   (512 rows + trend/arm fields)
  intraday-trend-vwap-test-80-2026-11-15-results.json (cells + verdict)
  intraday-trend-vwap-test-80-2026-11-15-verify.txt   (label sanity dump)
Study only — reads nothing from, and writes nothing to, any live track.
"""
import csv
import json
import os
import time
import urllib.request
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
HERE = os.path.dirname(os.path.abspath(__file__))
TAG = "intraday-trend-vwap-test-80-2026-11-15"
SRC78 = os.path.join(HERE, "intraday-vwap-test-78-2026-11-15-events.csv")
SYMBOLS = ["QQQ", "SPY", "IREN", "CRWV", "NBIS", "APLD",
           "CIFR", "WULF", "CORZ", "NVDA", "AMD", "MU"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
BASELINE_77 = 0.551

SESSION_OPEN = dtime(9, 30)
SESSION_LAST_BAR = dtime(15, 45)
MIN_BARS_FULL_SESSION = 20


def fetch_chart(symbol, interval, rng):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
           f"?interval={interval}&range={rng}")
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            result = payload["chart"]["result"][0]
            ts = result["timestamp"]
            q = result["indicators"]["quote"][0]
            bars = []
            for i, t in enumerate(ts):
                o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
                if None in (o, h, l, c):
                    continue
                bars.append({"ts": t, "open": o, "high": h, "low": l, "close": c,
                             "volume": q["volume"][i] if q.get("volume") else None})
            return bars
        except Exception as e:
            last_err = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"fetch failed for {symbol} {interval}/{rng}: {last_err}")


def build_sessions(bars15):
    """Group 15m bars into completed regular sessions (ET). Identical to #77/#78."""
    by_date = {}
    for b in bars15:
        dt = datetime.fromtimestamp(b["ts"], ET)
        if not (SESSION_OPEN <= dt.time() < dtime(16, 0)):
            continue
        b = dict(b, dt=dt)
        by_date.setdefault(dt.date(), []).append(b)
    sessions = {}
    for d, bs in sorted(by_date.items()):
        bs.sort(key=lambda x: x["ts"])
        if len(bs) >= MIN_BARS_FULL_SESSION and bs[-1]["dt"].time() == SESSION_LAST_BAR:
            sessions[d] = bs
    return sessions


def daily_series(bars1d):
    """Ordered daily rows + EMA21 map, EXACTLY #78's construction
    (SMA-21 seed, k = 2/22, over daily closes in date order)."""
    rows = []
    for b in bars1d:
        d = datetime.fromtimestamp(b["ts"], ET).date()
        rows.append((d, b["high"], b["low"], b["close"]))
    rows.sort()
    closes = [c for _, _, _, c in rows]
    ema = {}
    k = 2.0 / 22.0
    if len(closes) >= 21:
        e = sum(closes[:21]) / 21.0
        ema[rows[20][0]] = e
        for i in range(21, len(closes)):
            e = closes[i] * k + e * (1 - k)
            ema[rows[i][0]] = e
    return rows, ema


def cum_vwap_series(bs):
    """Cumulative VWAP after each bar. Identical to #78."""
    out = []
    pv = 0.0
    v = 0.0
    last = None
    for b in bs:
        vol = b["volume"]
        if vol:
            tp = (b["high"] + b["low"] + b["close"]) / 3.0
            pv += tp * vol
            v += vol
            last = pv / v
        out.append(last)
    return out


def trend_label(close, ema_now, ema_5back):
    if ema_now is None or ema_5back is None:
        return "FLAT"
    if close > ema_now and ema_now > ema_5back:
        return "UP"
    if close < ema_now and ema_now < ema_5back:
        return "DOWN"
    return "FLAT"


def rate(rows):
    return (sum(1 for r in rows if r["hold"]) / len(rows)) if rows else None


def stats(rows):
    return {"n": len(rows),
            "hold_rate": None if rate(rows) is None else round(rate(rows), 4)}


def main():
    # ---- canonical event set: #78's saved CSV ----
    with open(SRC78, newline="") as f:
        events = list(csv.DictReader(f))
    for e in events:
        e["hold"] = (e["hold_through"] == "True")
        e["level_value_f"] = float(e["level_value"])
        e["vwap_at_touch_f"] = (float(e["vwap_at_touch"])
                                if e["vwap_at_touch"] not in ("", "None") else None)

    # ---- per-symbol: daily trend + intraday VWAP reference ----
    sanity = []
    for sym in SYMBOLS:
        bars1d = fetch_chart(sym, "1d", "1y")
        rows, ema = daily_series(bars1d)
        dates = [d for d, _, _, _ in rows]
        close_of = {d: c for d, _, _, c in rows}

        bars15 = fetch_chart(sym, "15m", "60d")
        sessions = build_sessions(bars15)
        vwap_by_date = {d: cum_vwap_series(bs) for d, bs in sessions.items()}
        times_by_date = {d: [b["dt"].strftime("%H:%M") for b in bs]
                         for d, bs in sessions.items()}

        sym_events = [e for e in events if e["symbol"] == sym]
        for e in sym_events:
            d = datetime.strptime(e["date"], "%Y-%m-%d").date()
            prior = [x for x in dates if x < d]
            pd = prior[-1]
            pidx = dates.index(pd)
            ema_now = ema.get(pd)
            ema_5back = ema.get(dates[pidx - 5]) if pidx >= 5 else None
            e["prior_session"] = str(pd)
            e["prior_close"] = round(close_of[pd], 4)
            e["prior_ema21"] = None if ema_now is None else round(ema_now, 4)
            e["prior_ema21_5back"] = None if ema_5back is None else round(ema_5back, 4)
            e["trend_daily"] = trend_label(close_of[pd], ema_now, ema_5back)

            # extension arm — exactly #79, off #78's recorded vwap_side
            side = e["vwap_side"]
            if (e["direction"] == "up" and side == "above") or \
               (e["direction"] == "down" and side == "below"):
                e["arm"] = "extended"
            else:
                e["arm"] = "unextended"

            # trend class
            t, dr = e["trend_daily"], e["direction"]
            if t == "FLAT":
                e["trend_class"] = "flat"
            elif (t == "UP" and dr == "up") or (t == "DOWN" and dr == "down"):
                e["trend_class"] = "with"
            else:
                e["trend_class"] = "counter"

            # secondary intraday trend (descriptive): fresh-pull VWAP pair
            vw = vwap_by_date.get(d)
            times = times_by_date.get(d)
            e["vwap_ref_1h"] = None
            e["intraday_trend"] = "unknown"
            if vw is not None and times is not None and e["touch_time_et"] in times:
                idx = times.index(e["touch_time_et"])
                ref = max(0, idx - 4)
                v_now, v_ref = vw[idx], vw[ref]
                if v_now is not None and v_ref is not None:
                    e["vwap_ref_1h"] = round(v_ref, 4)
                    chg = (v_now - v_ref) / v_ref
                    e["intraday_trend"] = ("rising" if chg >= 0.0005 else
                                           "falling" if chg <= -0.0005 else "flat")

        # sanity dump: trend-label counts by month for this symbol
        by_month = {}
        seen_dates = {}
        for e in sym_events:
            seen_dates[e["date"]] = e["trend_daily"]
        for ds, lab in sorted(seen_dates.items()):
            by_month.setdefault(ds[:7], {}).setdefault(lab, 0)
            by_month[ds[:7]][lab] += 1
        sanity.append(f"{sym}: session trend labels by month {by_month}")

    # ---- reconciliation against #77 (pipeline check) ----
    total = len(events)
    overall = rate(events)

    # ---- comparisons ----
    with_all = [e for e in events if e["trend_class"] == "with"]
    counter_all = [e for e in events if e["trend_class"] == "counter"]
    flat_all = [e for e in events if e["trend_class"] == "flat"]
    claim = [e for e in events
             if e["trend_class"] == "counter" and e["arm"] == "extended"]
    counter_unext = [e for e in events
                     if e["trend_class"] == "counter" and e["arm"] == "unextended"]
    with_ext = [e for e in events
                if e["trend_class"] == "with" and e["arm"] == "extended"]
    with_unext = [e for e in events
                  if e["trend_class"] == "with" and e["arm"] == "unextended"]

    grid = {}
    for t in ("UP", "DOWN", "FLAT"):
        for dr in ("up", "down"):
            for arm in ("extended", "unextended"):
                rows = [e for e in events if e["trend_daily"] == t
                        and e["direction"] == dr and e["arm"] == arm]
                grid[f"{t}_{dr}_{arm}"] = stats(rows)

    intra = {}
    for lab in ("rising", "falling", "flat", "unknown"):
        rows = [e for e in events if e["intraday_trend"] == lab]
        intra[f"all_{lab}"] = stats(rows)
        rows_c = [e for e in claim if e["intraday_trend"] == lab]
        intra[f"claim_{lab}"] = stats(rows_c)

    # ---- verdict (registered bars) ----
    gap_i = None
    if rate(with_all) is not None and rate(claim) is not None:
        gap_i = round((rate(with_all) - rate(claim)) * 100, 2)
    leg_ii = (rate(claim) is not None and rate(counter_unext) is not None
              and rate(claim) < rate(counter_unext))
    if len(claim) < 40 or len(with_all) < 100:
        verdict = "INCONCLUSIVE"
        verdict_reason = (f"n floors unmet: claim cell n={len(claim)} (floor 40), "
                          f"with-trend n={len(with_all)} (floor 100)")
    elif gap_i is not None and gap_i >= 10.0 and leg_ii:
        verdict = "SUPPORTED"
        verdict_reason = (f"claim cell holds {gap_i}pp below with-trend "
                          f"(>= 10pp bar) and below counter-trend un-extended")
    else:
        verdict = "NOT SUPPORTED"
        verdict_reason = (f"gap vs with-trend = {gap_i}pp (bar >= 10pp); "
                          f"leg (ii) claim < counter-unextended: {leg_ii}")

    results = {
        "test": 80,
        "kind": "BACKTEST on the #77/#78 window (hypothesis partly formed from this era's tape)",
        "run_date": "2026-11-15",
        "follows": [77, 78, 79],
        "baseline_77_unconditional_hold_rate": BASELINE_77,
        "reconciliation": {"total_touches": total,
                           "overall_hold_rate": None if overall is None else round(overall, 4)},
        "claim_cell_counter_extended": stats(claim),
        "with_trend_all": stats(with_all),
        "counter_trend_unextended": stats(counter_unext),
        "counter_trend_all": stats(counter_all),
        "with_trend_extended": stats(with_ext),
        "with_trend_unextended": stats(with_unext),
        "flat_trend_all": stats(flat_all),
        "gap_claim_vs_with_pp": gap_i,
        "leg_ii_claim_below_counter_unextended": leg_ii,
        "grid_trend_x_direction_x_extension": grid,
        "intraday_trend_secondary_descriptive": intra,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
    }

    out_fields = ["symbol", "date", "level_type", "level_value", "direction",
                  "touch_time_et", "bucket", "session_close", "hold_through",
                  "vwap_at_touch", "touch_bar_close", "vwap_side", "dist_pct",
                  "dist_atr", "prior_session", "prior_close", "prior_ema21",
                  "prior_ema21_5back", "trend_daily", "trend_class", "arm",
                  "vwap_ref_1h", "intraday_trend"]
    with open(os.path.join(HERE, TAG + "-events.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(events)
    with open(os.path.join(HERE, TAG + "-results.json"), "w") as f:
        json.dump(results, f, indent=2, default=str)
    with open(os.path.join(HERE, TAG + "-verify.txt"), "w") as f:
        f.write("Trend-label sanity (sessions carrying >= 1 touch, by month):\n")
        f.write("\n".join(sanity))
        f.write("\n")

    print(json.dumps(results, indent=2, default=str))


if __name__ == "__main__":
    main()
