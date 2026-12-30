#!/usr/bin/env python3
"""Test #131 intraday reversal/rotation scenarios A-R. See registration.
Shadow/backtest only; no live rule change. Yahoo 5m 60d + daily 1y.
Current grades = lookahead proxy, labeled in output."""
import json, urllib.request, datetime, statistics, collections, os, sys
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")  # DST-correct; fixed UTC-5 dropped pre-Nov sessions (Claude Dec 29)
GOAL = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
BASKETS = {
 "builders": "IREN CRWV NBIS APLD CIFR WULF CORZ".split(),
 "memory": "MU SNDK WDC STX DRAM".split(),
 "chips": "NVDA AMD AVGO ARM TSM ASML LRCX AMAT KLAC".split(),
 "hyperscalers": "MSFT AAPL GOOGL META AMZN".split(),
}
PEERS = {}
for name, ms in BASKETS.items():
    for m in ms: PEERS[m] = [x for x in ms if x != m]

def fetch(t, interval, rng):
    u = f"https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval={interval}&range={rng}&includePrePost=false"
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    r = json.load(urllib.request.urlopen(req, timeout=20))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]; bars = []
    for ts, o, h, l, c, v in zip(r["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"]):
        if None in (o, h, l, c) or not v: continue
        bars.append(dict(dt=datetime.datetime.fromtimestamp(ts, ET), o=o, h=h, l=l, c=c, v=v))
    return bars

def stats(xs):
    if not xs: return dict(n=0)
    s = sorted(xs); k = max(0, int(0.1 * len(s)) - 1)
    return dict(n=len(xs), mean=round(statistics.mean(xs)*100, 3),
                median=round(statistics.median(xs)*100, 3),
                win=round(sum(1 for x in xs if x > 0)/len(xs)*100, 1),
                worst_decile=round(s[k]*100, 3))

g = json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
GRADES = {r["ticker"]: r["grade"] for r in g["daily_grades"]}
TICKERS = list(GRADES)
data = {}; failures = []
for t in TICKERS:
    try:
        intra, daily = fetch(t, "5m", "60d"), fetch(t, "1d", "1y")
    except Exception as e:
        failures.append(f"{t}: {e}"); continue
    days = collections.defaultdict(list)
    for b in intra:
        if datetime.time(9, 30) <= b["dt"].time() < datetime.time(16, 0):
            days[b["dt"].date()].append(b)
    days = {d: bs for d, bs in days.items() if bs[-1]["dt"].time() >= datetime.time(15, 55)}
    for bs in days.values():
        cum = vol = 0
        for b in bs:
            cum += (b["h"]+b["l"]+b["c"])/3*b["v"]; vol += b["v"]
            b["vwap"] = cum/vol; b["ext"] = b["c"]/b["vwap"]-1; b["cumvol"] = vol
    dclose = {b["dt"].date(): b for b in daily}; ddates = sorted(dclose)
    ema9 = {}; e = None
    for d in ddates:
        c = dclose[d]["c"]; e = c if e is None else c*0.2+e*0.8; ema9[d] = e
    data[t] = dict(days=days, dclose=dclose, ddates=ddates, ema9=ema9)
    print(t, GRADES[t], len(days), "sessions", flush=True)

def prior(t, day):
    return [d for d in data[t]["ddates"] if d < day]

def fwd(t, day, price):
    fut = [d for d in data[t]["ddates"] if d > day]; out = {}
    for name, k in (("plus1", 1), ("plus5", 5)):
        if len(fut) >= k: out[name] = data[t]["dclose"][fut[k-1]]["c"]/price-1
    return out

def basket_ext(t, day, minutes):
    vals = []
    for p in PEERS.get(t, ["QQQ"]):
        bs = data.get(p, {}).get("days", {}).get(day, [])
        cand = [b for b in bs if b["dt"].hour*60+b["dt"].minute <= minutes]
        if cand: vals.append(cand[-1]["ext"])
    return statistics.mean(vals) if vals else None

def basket_dayret(t, day, minutes):
    vals = []
    for p in PEERS.get(t, ["QQQ"]):
        pr = prior(p, day); bs = data.get(p, {}).get("days", {}).get(day, [])
        cand = [b for b in bs if b["dt"].hour*60+b["dt"].minute <= minutes]
        if pr and cand: vals.append(cand[-1]["c"]/data[p]["dclose"][pr[-1]]["c"]-1)
    return statistics.mean(vals) if vals else None

events = collections.defaultdict(list)
def add(scen, t, day, bar, kind):
    # kind: buy (net cost), trim (benefit=-hold), hold
    f = fwd(t, day, bar["c"]); vals = {}
    for hz, r in f.items():
        vals[hz] = r-0.001 if kind == "buy" else (-0.125*r if kind == "trim" else r)
    events[scen].append(dict(ticker=t, day=str(day), time=bar["dt"].strftime("%H:%M"),
        price=round(bar["c"], 2), ext_pct=round(bar["ext"]*100, 2),
        grade_proxy=GRADES[t], kind=kind, fwd=vals, hold_fwd=f))

for t in data:
    for day, bs in sorted(data[t]["days"].items()):
        pr = prior(t, day)
        if len(pr) < 21: continue
        pc = data[t]["dclose"][pr[-1]]["c"]; ema = data[t]["ema9"][pr[-1]]
        hi20 = max(data[t]["dclose"][d]["c"] for d in pr[-20:])
        lo_prev = data[t]["dclose"][pr[-1]]["l"]; hi_prev = data[t]["dclose"][pr[-1]]["h"]
        avgvol = statistics.mean(data[t]["dclose"][d]["v"] for d in pr[-20:])
        def pace(b):
            mins = b["dt"].hour*60+b["dt"].minute-570
            return b["cumvol"]/(avgvol*max(mins, 15)/390) if avgvol else 0
        # A extended trim
        i = next((i for i, b in enumerate(bs) if b["ext"] >= 0.03 and b["c"] >= 0.98*hi20), None)
        if i is not None: add("A_extended_trim", t, day, bs[i], "trim")
        # B flush+reclaim A/A+
        if GRADES[t] in ("A", "A+"):
            si = next((i for i, b in enumerate(bs) if b["ext"] <= -0.02), None)
            if si is not None:
                ri = next((i for i in range(si+1, len(bs)) if bs[i]["c"] > bs[i]["vwap"]), None)
                if ri is not None:
                    ei = next((i for i in range(ri, len(bs)) if bs[i]["c"] > ema), None)
                    lows = [b["l"] for b in bs[si:ri+1]]
                    higher = len(lows) > 2 and min(lows[1:]) > lows[0] if lows else False
                    be = basket_ext(t, day, bs[ei]["dt"].hour*60+bs[ei]["dt"].minute) if ei else None
                    if ei is not None and higher and be is not None and be >= 0:
                        add("B_flush_reclaim", t, day, bs[ei], "buy")
        # C catch-up breakout B
        if GRADES[t] == "B":
            ret20 = pc/data[t]["dclose"][pr[-21]]["c"]-1
            peer_rets = []
            for p in PEERS.get(t, []):
                pp = prior(p, day)
                if len(pp) >= 21: peer_rets.append(data[p]["dclose"][pp[-1]]["c"]/data[p]["dclose"][pp[-21]]["c"]-1)
            if peer_rets and ret20 < statistics.mean(peer_rets):
                i = next((i for i, b in enumerate(bs) if b["c"] > hi_prev and b["ext"] > 0
                          and pace(b) > 1.2 and (basket_dayret(t, day, b["dt"].hour*60+b["dt"].minute) or -1) > 0), None)
                if i is not None: add("C_catchup_breakout", t, day, bs[i], "buy")
        # E gap-up fade proxy
        if bs[0]["o"]/pc-1 >= 0.01:
            i = next((i for i, b in enumerate(bs[:6]) if b["c"] < ema and b["c"] < bs[0]["o"]), None)
            if i is not None: add("E_gapup_fade_proxy", t, day, bs[i], "trim")
        # F gap-down reclaim
        if bs[0]["o"]/pc-1 <= -0.01:
            i = next((i for i, b in enumerate(bs) if i > 0 and b["c"] > bs[0]["o"] and b["c"] > b["vwap"]), None)
            if i is not None: add("F_gapdown_reclaim", t, day, bs[i], "buy")
        # G bull trap
        bi = next((i for i, b in enumerate(bs) if b["h"] > hi20), None)
        if bi is not None:
            i = next((i for i in range(bi+1, len(bs)) if bs[i]["c"] < hi20), None)
            if i is not None: add("G_bull_trap", t, day, bs[i], "trim")
        # H repeated ceiling rejection
        touches = [i for i, b in enumerate(bs) if b["h"] >= 0.995*hi20 and b["c"] < hi20]
        if len(touches) >= 2 and touches[1] > touches[0]+2 and pace(bs[touches[1]]) > 1.2:
            add("H_ceiling_rejection2", t, day, bs[touches[1]], "trim")
        # I basket divergence 11:00
        cand = [b for b in bs if b["dt"].hour*60+b["dt"].minute <= 660]
        if cand:
            b = cand[-1]; mine = b["c"]/pc-1; theirs = basket_dayret(t, day, 660)
            if theirs is not None and mine-theirs >= 0.02: add("I_divergence_strength", t, day, b, "hold")
            if theirs is not None and mine-theirs <= -0.02: add("I_divergence_weakness", t, day, b, "trim")
        # N volume climax
        for i, b in enumerate(bs):
            if i < 6: continue
            meanv = statistics.mean(x["v"] for x in bs[:i])
            if b["v"] >= 3*meanv and b["l"] <= min(x["l"] for x in bs[:i]):
                ri = next((j for j in range(i+1, len(bs)) if bs[j]["c"] > bs[j]["vwap"]), None)
                if ri is not None: add("N_climax_low_reclaim", t, day, bs[ri], "buy")
                break
        for i, b in enumerate(bs):
            if i < 6: continue
            meanv = statistics.mean(x["v"] for x in bs[:i])
            if b["v"] >= 3*meanv and b["h"] >= max(x["h"] for x in bs[:i]):
                fi = next((j for j in range(i+1, len(bs)) if bs[j]["c"] < bs[j]["vwap"]), None)
                if fi is not None: add("N_climax_high_fade", t, day, bs[fi], "trim")
                break
        # O support loss
        if min(b["l"] for b in bs) < lo_prev:
            if bs[-1]["c"] > lo_prev: add("O_support_loss_reclaimed", t, day, bs[-1], "hold")
            else: add("O_support_loss_not_reclaimed", t, day, bs[-1], "trim")
        # R quiet drift noon
        c10 = [b for b in bs if b["dt"].hour*60+b["dt"].minute <= 600]
        c12 = [b for b in bs if b["dt"].hour*60+b["dt"].minute <= 720]
        if c10 and c12:
            b = c12[-1]
            if 0 <= b["ext"] <= 0.01 and b["vwap"] > c10[-1]["vwap"] and b["c"] > pc:
                add("R_quiet_drift", t, day, b, "buy")

# D/J rotation sequences: A then B/C same/next session
seq = []
dest = events["B_flush_reclaim"] + events["C_catchup_breakout"]
for a in events["A_extended_trim"]:
    for d in dest:
        same_basket = d["ticker"] in PEERS.get(a["ticker"], [])
        if a["day"] == d["day"] and d["time"] > a["time"] or \
           (d["day"] > a["day"] and (datetime.date.fromisoformat(d["day"])-datetime.date.fromisoformat(a["day"])).days <= 3):
            vals = {}
            for hz in ("plus1", "plus5"):
                if hz in d["fwd"] and hz in a["hold_fwd"]:
                    vals[hz] = 0.125*(d["fwd"][hz] - a["hold_fwd"][hz])
            if vals:
                seq.append(dict(scen="J_leader_to_lagger" if same_basket else "D_rotation",
                    src=a["ticker"], dst=d["ticker"], day=a["day"], dst_day=d["day"], fwd=vals))
            break
for s in seq: events[s["scen"]].append(s)

# Controls: same-clock-time all ticker-days; QQQ matched dates
def control(scen_evs):
    base = collections.defaultdict(list); qqq = collections.defaultdict(list)
    for ev in scen_evs:
        if "time" not in ev: continue
        hh, mm = map(int, ev["time"].split(":"))
        for t in data:
            for day, bs in data[t]["days"].items():
                cand = [b for b in bs if b["dt"].hour == hh and b["dt"].minute == mm]
                if cand:
                    for hz, r in fwd(t, day, cand[0]["c"]).items(): base[hz].append(r)
        if "QQQ" in data:
            day = datetime.date.fromisoformat(ev["day"])
            cand = [b for b in data["QQQ"]["days"].get(day, []) if b["dt"].hour == hh and b["dt"].minute == mm]
            if cand:
                for hz, r in fwd("QQQ", day, cand[0]["c"]).items(): qqq[hz].append(r)
    return {hz: stats(v) for hz, v in base.items()}, {hz: stats(v) for hz, v in qqq.items()}

results = dict(test=131, generated=str(datetime.datetime.now(ET)),
    data="Yahoo 5m 60d regular session + daily 1y; current grades lookahead proxy",
    universe=len(data), failures=failures,
    shadow_only=dict(K="no timestamped news feed", L="no MOC/index flow data",
        M="macro timestamps/surprises not archived, tiny sample",
        P="short interest not point-in-time", Q="earnings dates not point-in-time"),
    scenarios={})
for scen, evs in sorted(events.items()):
    agg = {hz: stats([e["fwd"][hz] for e in evs if hz in e["fwd"]]) for hz in ("plus1", "plus5")}
    base, qqq = control(evs)
    results["scenarios"][scen] = dict(n=len(evs), outcome=agg,
        control_same_time=base, qqq_matched=qqq,
        events=[{k: v for k, v in e.items() if k not in ("fwd", "hold_fwd")} for e in evs[:50]])
    print(scen, "n=", len(evs), json.dumps(agg), "ctrl1", base.get("plus1"), "qqq1", qqq.get("plus1"))

out = os.path.join(os.path.dirname(__file__), "results.json")
json.dump(results, open(out, "w"), indent=1)
print("written", out)
