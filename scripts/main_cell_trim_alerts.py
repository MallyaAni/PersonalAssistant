#!/usr/bin/env python3
"""Main-cell stretch alert — INFO-ONLY since Dec 29, 2026 lead decision.

Adopted by Ani Dec 19, 2026 as a partial-trim alert. Clock-fixed
Test #136 rerun (ZoneInfo, Dec 29): pooled +5 trim+rebuy -0.159pp
(was +0.015pp), BULL regime -0.458pp — edge gone. MAIN_CELL_TRIM_
ENABLED=False: detection and forward logging continue for retest,
but the alert carries NO trim instruction. Re-enable only on a
pre-registered retest that beats holding after costs.

Rule (Test #135 main cell, exact adopted gates): held names only;
prior close below daily 21 EMA; intraday uptrend (price > session
VWAP, > open, > intraday EMA9 on 1m bars, VWAP slope > 0 over prior
30m); basket peers' mean day return > 0 (QQQ proxy if no basket);
1-minute extension >= +3% above regular-session VWAP (hlc3,
cumulative from 09:30); VIX contango on prior close (VIX < VIX3M);
support distance >= 1 ATR in Test #135 units
((price / prior-20 close low - 1) / ATR14%). Partial trim 10-15%,
rebuy-on-compression trigger stated in the alert (extension back to
<= +0.5% while price holds >= trigger - 0.25 ATR). Max 2 pings per
name per day; re-arms only after compression to <= +0.5%.
Plain 2-line alert. Prompt origin (system) + feature block appended
to ~/hooks/state/main-cell-trim-alerts.jsonl on every fire.
Alerts only; never trades. --replay TICKER DATE, --self-test, --dry-run.
"""
import argparse, json, math, os, statistics, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vwap_stretch_dedupe as dedupe
import trend_change
from datetime import datetime, time as dtime, timedelta, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
HOME = os.path.expanduser("~")
GOAL = f"{HOME}/workspace/goals/daily-end-of-day-stock-analysis"
STATE = f"{HOME}/hooks/state/main-cell-trim-alerts.json"
LOG = f"{HOME}/hooks/state/main-cell-trim-alerts.jsonl"
BASKETS = {"builders": "IREN CRWV NBIS APLD CIFR WULF CORZ".split(),
           "memory": "MU SNDK WDC STX DRAM".split(),
           "chips": "NVDA AMD AVGO ARM TSM ASML LRCX AMAT KLAC".split(),
           "hyperscalers": "MSFT AAPL GOOGL META AMZN".split()}
PEERS = {}
for _ms in BASKETS.values():
    for _m in _ms:
        PEERS[_m] = [x for x in _ms if x != _m]
EXCLUDE = {"IRE"}  # leveraged, follows IREN, exit-only; no separate levels
# Regular-session close (minutes after midnight ET) from the shared
# market-calendar gate via the hook wrapper; 960 normal, 780 on
# early-close days (e.g. Thu Dec 24, 2026). Never fire on after-hours
# prints past the real close.
CLOSE_MIN = int(os.environ.get("MC_CLOSE_MIN") or 960)
CLOSE_T = dtime(CLOSE_MIN // 60, CLOSE_MIN % 60)
# Lead decision Dec 29, 2026 (Ani delegated): #136 clock-fixed rerun
# pooled +5 edge gone (-0.159pp), BULL -0.458pp. Info-only until a
# pre-registered retest passes; detection/logging unchanged.
MAIN_CELL_TRIM_ENABLED = False


def fetch(ticker, interval, rng):
    u = (f"https://query2.finance.yahoo.com/v8/finance/chart/{ticker}"
         f"?interval={interval}&range={rng}&includePrePost=false")
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    r = json.load(urllib.request.urlopen(req, timeout=20))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    bars = []
    for ts, o, h, l, c, v in zip(r["timestamp"], q["open"], q["high"],
                                 q["low"], q["close"], q["volume"]):
        if None in (o, h, l, c):
            continue
        bars.append(dict(dt=datetime.fromtimestamp(ts, ET), o=o, h=h, l=l,
                         c=c, v=v or 0))
    return bars


def held_names():
    """Material held equity names from holdings file, read fresh."""
    try:
        h = json.load(open(f"{GOAL}/hidden_files/current-holdings.json"))
    except Exception:
        return {}
    out = {}
    for t, d in (h.get("position_details") or {}).items():
        if t == "_note" or t in EXCLUDE or not isinstance(d, dict):
            continue
        if d.get("kind") == "shares" and (d.get("shares") or 0) > 1:
            out[t] = d["shares"]
    return out


def daily_ctx(ticker, day):
    bars = fetch(ticker, "1d", "1y")
    prior = [b for b in bars if b["dt"].date() < day]
    if len(prior) < 25:
        return None
    def ema(n):
        e = None; k = 2 / (n + 1)
        for b in prior:
            e = b["c"] if e is None else b["c"] * k + e * (1 - k)
        return e
    pc = prior[-1]["c"]
    trs = []
    for i in range(max(1, len(prior) - 14), len(prior)):
        b, p = prior[i], prior[i - 1]["c"]
        trs.append(max(b["h"] - b["l"], abs(b["h"] - p), abs(b["l"] - p)))
    atr = statistics.mean(trs)
    return dict(prev_close=pc, ema9=ema(9), ema21=ema(21), atr=atr,
                atr_pct=atr / pc,
                lo20=min(b["c"] for b in prior[-20:]),
                hi20=max(b["c"] for b in prior[-20:]),
                avgvol=statistics.mean(b["v"] for b in prior[-20:]))


def contango(day):
    """Prior-close VIX < VIX3M (Test #135 definition). None if unknown."""
    vals = {}
    for sym, code in (("vix", "%5EVIX"), ("vix3m", "%5EVIX3M")):
        bars = [b for b in fetch(code, "1d", "3mo") if b["dt"].date() < day]
        vals[sym] = bars[-1]["c"] if bars else None
    if vals["vix"] is None or vals["vix3m"] is None:
        return None, vals
    return vals["vix"] < vals["vix3m"], vals


def session_bars(ticker, day):
    rng = "1d" if day == datetime.now(ET).date() else "7d"
    bars = [b for b in fetch(ticker, "1m", rng)
            if b["dt"].date() == day and dtime(9, 30) <= b["dt"].time() < CLOSE_T]
    bars.sort(key=lambda b: b["dt"])
    cum = vol = 0.0; ema = None; k = 2 / 10
    for b in bars:
        cum += (b["h"] + b["l"] + b["c"]) / 3 * b["v"]; vol += b["v"]
        b["vwap"] = cum / vol if vol else b["c"]
        b["ext"] = b["c"] / b["vwap"] - 1
        ema = b["c"] if ema is None else b["c"] * k + ema * (1 - k)
        b["ema9i"] = ema; b["cumvol"] = vol
    return bars


def basket_ret(ticker, day, upto, cache):
    peers = PEERS.get(ticker) or (["QQQ"] if ticker != "QQQ" else [])
    vals = []
    for p in peers:
        if p not in cache:
            try:
                cache[p] = (session_bars(p, day), daily_ctx(p, day))
            except Exception:
                cache[p] = ([], None)
        bs, ctx = cache[p]
        cand = [b for b in bs if b["dt"] <= upto]
        if cand and ctx:
            vals.append(cand[-1]["c"] / ctx["prev_close"] - 1)
    return statistics.mean(vals) if vals else None


def gates(ctx, bar, bars, idx, bret, cont):
    """Pure gate check; returns (ok, features). Test #135 definitions."""
    if ctx is None or cont is not True or bret is None:
        return False, {}
    j = max(0, idx - 30)
    intra_up = (bar["c"] > bar["vwap"] and bar["c"] > bars[0]["o"]
                and bar["c"] > bar["ema9i"] and bar["vwap"] > bars[j]["vwap"])
    dist_sup = (bar["c"] / ctx["lo20"] - 1) / ctx["atr_pct"] if ctx["atr_pct"] else 0
    f = dict(ext_pct=round(bar["ext"] * 100, 2),
             ext_atr=round(bar["ext"] / ctx["atr_pct"], 3) if ctx["atr_pct"] else None,
             dist_support_atr=round(dist_sup, 2),
             basket_ret_pct=round(bret * 100, 2),
             daily_down=ctx["prev_close"] < ctx["ema21"],
             intra_up=bool(intra_up),
             vwap_slope_pct=round((bar["vwap"] / bars[j]["vwap"] - 1) * 100, 3),
             minutes_from_open=bar["dt"].hour * 60 + bar["dt"].minute - 570)
    ok = (f["daily_down"] and intra_up and bret > 0
          and bar["ext"] >= 0.03 and dist_sup >= 1.0)
    return ok, f


def alert_lines(ticker, bar, ctx):
    if not MAIN_CELL_TRIM_ENABLED:
        l1 = (f"Stretch info — {ticker} ${bar['c']:.2f}, "
              f"+{bar['ext']*100:.1f}% above today's average price ${bar['vwap']:.2f}.")
        l2 = ("Lean: hold, no trim — this rule is unproven after the "
              "clock-fixed retest; logging only.")
        return [l1, l2]
    floor = bar["c"] - 0.25 * ctx["atr"]
    l1 = (f"Trim 10-15% — {ticker} ${bar['c']:.2f}, "
          f"+{bar['ext']*100:.1f}% above today's average price ${bar['vwap']:.2f}.")
    l2 = (f"Lean: partial only, keep core. Rebuy the slice if the gap shrinks "
          f"to +0.5% while price holds above ${floor:.2f}.")
    return [l1, l2]


def evaluate(ticker, shares, day, cont, vix_vals, cache):
    ctx = daily_ctx(ticker, day)
    bars = session_bars(ticker, day)
    fires, armed = [], True
    for i, b in enumerate(bars):
        if not armed and b["ext"] <= 0.005:
            armed = True
        if not armed or len(fires) >= 2:
            continue
        if b["ext"] < 0.03:
            continue
        bret = basket_ret(ticker, day, b["dt"], cache)
        ok, f = gates(ctx, b, bars, i, bret, cont)
        if ok:
            # Ani Dec 28, 2026: 15m 9/21 EMA curving up together = potential
            # trend change, an adding opportunity — never a trim window.
            try:
                tc = trend_change.check(ticker, upto=b["dt"])
            except Exception:
                tc = None
            if tc:
                armed = False
                continue
            mins = b["dt"].hour * 60 + b["dt"].minute - 570
            pace = b["cumvol"] / (ctx["avgvol"] * max(mins, 15) / 390) if ctx["avgvol"] else None
            fires.append(dict(
                kind="main_cell_trim" if MAIN_CELL_TRIM_ENABLED else "main_cell_info",
                info_only=not MAIN_CELL_TRIM_ENABLED,
                ticker=ticker, shares=shares,
                episode=dedupe.episode_index([x["ext"] for x in bars], i),
                date=str(day), time_et=b["dt"].strftime("%H:%M"),
                price=round(b["c"], 2), vwap=round(b["vwap"], 2),
                trim_pct="10-15" if MAIN_CELL_TRIM_ENABLED else None,
                who_prompted="system",
                lines=alert_lines(ticker, b, ctx),
                features=dict(**f, contango=cont, vix=vix_vals,
                              volume_pace=round(pace, 2) if pace else None,
                              atr_pct=round(ctx["atr_pct"] * 100, 2),
                              prev_close=round(ctx["prev_close"], 2),
                              ema21=round(ctx["ema21"], 2),
                              rebuy_ext_max_pct=0.5,
                              rebuy_floor=round(b["c"] - 0.25 * ctx["atr"], 2),
                              outcome_close=None, outcome_plus5=None)))
            armed = False
    return fires


def self_test():
    ctx = dict(prev_close=13.19, ema9=13.5, ema21=14.62, atr=1.45,
               atr_pct=1.45 / 13.19, lo20=11.07, hi20=16.0, avgvol=1e7)
    bars = [dict(dt=datetime(2026, 12, 18, 9, 30, tzinfo=ET), o=13.0, h=13.1,
                 l=12.9, c=13.0, v=1, vwap=13.0, ext=0.0, ema9i=13.0, cumvol=1),
            dict(dt=datetime(2026, 12, 18, 9, 48, tzinfo=ET), o=13.6, h=13.7,
                 l=13.6, c=13.66, v=1, vwap=13.25, ext=13.66 / 13.25 - 1,
                 ema9i=13.4, cumvol=2)]
    ok, f = gates(ctx, bars[1], bars, 1, 0.02, True)
    assert ok, f
    assert not gates(ctx, bars[1], bars, 1, 0.02, False)[0], "backwardation must block"
    assert not gates(ctx, bars[1], bars, 1, -0.01, True)[0], "basket down must block"
    ctx_up = dict(ctx, prev_close=15.0)
    assert not gates(ctx_up, bars[1], bars, 1, 0.02, True)[0], "daily up must block"
    lines = alert_lines("IREN", bars[1], ctx)
    assert MAIN_CELL_TRIM_ENABLED is False  # Dec 29 lead decision, #136 rerun
    assert len(lines) == 2 and lines[0].startswith("Stretch info")
    assert "no trim" in lines[1] and "Trim" not in lines[0]
    print("self-test PASS")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default=STATE)
    ap.add_argument("--log", default=LOG)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--replay", nargs=2, metavar=("TICKER", "DATE"))
    a = ap.parse_args()
    if a.self_test:
        self_test(); return
    now = datetime.now(ET)
    if a.replay:
        ticker, day = a.replay[0], datetime.fromisoformat(a.replay[1]).date()
        cont, vals = contango(day)
        print(json.dumps(evaluate(ticker, held_names().get(ticker), day,
                                  cont, vals, {}), indent=1))
        return
    day = now.date()
    if now.weekday() >= 5 or not (dtime(9, 30) <= now.time() < CLOSE_T):
        print("[]"); return
    try:
        state = json.load(open(a.state))
    except Exception:
        state = {}
    if state.get("date") != str(day):
        state = {"date": str(day), "sent": {}}
    cont, vals = contango(day)
    if cont is not True:
        print("[]"); return  # backwardation or unknown: do not trim this cell
    cache, out = {}, []
    for ticker, shares in held_names().items():
        try:
            fires = evaluate(ticker, shares, day, cont, vals, cache)
        except Exception as exc:
            print(f"{ticker}: {exc}", file=sys.stderr); continue
        sent = state["sent"].setdefault(ticker, [])
        for f in fires:
            key = f["time_et"]
            if key in sent or len(sent) >= 2:
                continue
            if not a.dry_run and not dedupe.claim(
                    ticker, str(day), f["episode"], "main_cell", key):
                # Legacy IREN VWAP hook already pinged this stretch
                # episode; one ping per episode (Ani Dec 19 dedupe).
                sent.append(key)
                continue
            out.append(f)
            if not a.dry_run:
                sent.append(key)
                os.makedirs(os.path.dirname(a.log), exist_ok=True)
                with open(a.log, "a") as fh:
                    fh.write(json.dumps(f) + "\n")
    if not a.dry_run:
        os.makedirs(os.path.dirname(a.state), exist_ok=True)
        json.dump(state, open(a.state, "w"))
    print(json.dumps(out))


if __name__ == "__main__":
    main()
