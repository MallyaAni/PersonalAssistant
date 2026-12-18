#!/usr/bin/env python3
"""Shadow trigger logging for Test #131 scenarios A-R (Ani approved Dec 18, 2026).

SHADOW ONLY: appends trigger records to a JSONL log. Sends no alerts,
changes no live grades/rules/alerts, places no trades. A trigger is logged
once per ticker-day-scenario. K/L/M/P/Q cannot be detected from price bars
alone; log them with --manual SCENARIO TICKER --note "..." when context
(news, index flow, macro print, short interest, earnings) is observed.
Every record carries who_prompted (system|ani|manual) so the >=80%
system-first bar can be scored. Outcomes (+1/+5 sessions vs hold/QQQ)
are filled by --score after those sessions complete.
"""
import argparse, collections, datetime, json, os, statistics, urllib.request

ET = datetime.timezone(datetime.timedelta(hours=-5))
GOAL = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
DEFAULT_LOG = "/home/hatch/hooks/state/shadow-intraday-scenarios.jsonl"
BASKETS = {
 "builders": "IREN CRWV NBIS APLD CIFR WULF CORZ".split(),
 "memory": "MU SNDK WDC STX DRAM".split(),
 "chips": "NVDA AMD AVGO ARM TSM ASML LRCX AMAT KLAC".split(),
 "hyperscalers": "MSFT AAPL GOOGL META AMZN".split(),
}
PEERS = {}
for ms in BASKETS.values():
    for m in ms: PEERS[m] = [x for x in ms if x != m]
MANUAL_ONLY = {"K": "news/catalyst", "L": "index/forced flow/expiry/MOC",
               "M": "macro spike reversal", "P": "short squeeze",
               "Q": "extended + earnings within 5d"}

def fetch(t, interval, rng):
    u = f"https://query2.finance.yahoo.com/v8/finance/chart/{t}?interval={interval}&range={rng}&includePrePost=false"
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    r = json.load(urllib.request.urlopen(req, timeout=20))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]; bars = []
    for ts, o, h, l, c, v in zip(r["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"]):
        if None in (o, h, l, c) or not v: continue
        bars.append(dict(dt=datetime.datetime.fromtimestamp(ts, ET), o=o, h=h, l=l, c=c, v=v))
    return bars

def load_log(path):
    if not os.path.exists(path): return []
    return [json.loads(x) for x in open(path) if x.strip()]

def append(path, rec):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a") as f: f.write(json.dumps(rec) + "\n")

def session(t):
    """Today's regular-session 5m bars with VWAP/ext, plus daily context."""
    intra, daily = fetch(t, "5m", "5d"), fetch(t, "1d", "1y")
    today = datetime.datetime.now(ET).date()
    bs = [b for b in intra if b["dt"].date() == today
          and datetime.time(9, 30) <= b["dt"].time() < datetime.time(16, 0)]
    cum = vol = 0
    for b in bs:
        cum += (b["h"]+b["l"]+b["c"])/3*b["v"]; vol += b["v"]
        b["vwap"] = cum/vol; b["ext"] = b["c"]/b["vwap"]-1; b["cumvol"] = vol
    prior = [b for b in daily if b["dt"].date() < today]
    ema = None
    for b in prior: ema = b["c"] if ema is None else b["c"]*0.2+ema*0.8
    ctx = dict(prev_close=prior[-1]["c"], prev_high=prior[-1]["h"],
               prev_low=prior[-1]["l"], ema9=ema,
               hi20=max(b["c"] for b in prior[-20:]),
               avgvol=statistics.mean(b["v"] for b in prior[-20:]),
               ret20=prior[-1]["c"]/prior[-21]["c"]-1 if len(prior) >= 21 else None)
    return bs, ctx

def detect(t, grade, bs, ctx, basket_ext, basket_ret):
    """Return list of (scenario, bar) triggers present in today's bars so far.
    Mirrors test-131/run.py definitions."""
    out = []
    if not bs: return out
    pc, ema, hi20 = ctx["prev_close"], ctx["ema9"], ctx["hi20"]
    def pace(b):
        mins = b["dt"].hour*60+b["dt"].minute-570
        return b["cumvol"]/(ctx["avgvol"]*max(mins, 15)/390) if ctx["avgvol"] else 0
    i = next((i for i, b in enumerate(bs) if b["ext"] >= 0.03 and b["c"] >= 0.98*hi20), None)
    if i is not None: out.append(("A", bs[i]))
    if grade in ("A", "A+"):
        si = next((i for i, b in enumerate(bs) if b["ext"] <= -0.02), None)
        if si is not None:
            ri = next((i for i in range(si+1, len(bs)) if bs[i]["c"] > bs[i]["vwap"]), None)
            if ri is not None:
                ei = next((i for i in range(ri, len(bs)) if bs[i]["c"] > ema), None)
                lows = [b["l"] for b in bs[si:ri+1]]
                higher = len(lows) > 2 and min(lows[1:]) > lows[0]
                if ei is not None and higher and (basket_ext or -1) >= 0:
                    out.append(("B", bs[ei]))
    if grade == "B" and ctx["ret20"] is not None:
        i = next((i for i, b in enumerate(bs) if b["c"] > ctx["prev_high"]
                  and b["ext"] > 0 and pace(b) > 1.2 and (basket_ret or -1) > 0), None)
        if i is not None: out.append(("C", bs[i]))  # lag check in caller via basket_ret20
    if bs[0]["o"]/pc-1 >= 0.01:
        i = next((i for i, b in enumerate(bs[:6]) if b["c"] < ema and b["c"] < bs[0]["o"]), None)
        if i is not None: out.append(("E", bs[i]))
    if bs[0]["o"]/pc-1 <= -0.01:
        i = next((i for i, b in enumerate(bs) if i > 0 and b["c"] > bs[0]["o"] and b["c"] > b["vwap"]), None)
        if i is not None: out.append(("F", bs[i]))
    bi = next((i for i, b in enumerate(bs) if b["h"] > hi20), None)
    if bi is not None:
        i = next((i for i in range(bi+1, len(bs)) if bs[i]["c"] < hi20), None)
        if i is not None: out.append(("G", bs[i]))
    touches = [i for i, b in enumerate(bs) if b["h"] >= 0.995*hi20 and b["c"] < hi20]
    if len(touches) >= 2 and touches[1] > touches[0]+2 and pace(bs[touches[1]]) > 1.2:
        out.append(("H", bs[touches[1]]))
    cand = [b for b in bs if b["dt"].hour*60+b["dt"].minute <= 660]
    if cand and basket_ret is not None:
        mine = cand[-1]["c"]/pc-1
        if mine-basket_ret >= 0.02: out.append(("I_strength", cand[-1]))
        if mine-basket_ret <= -0.02: out.append(("I_weakness", cand[-1]))
    for i, b in enumerate(bs):
        if i < 6: continue
        if b["v"] >= 3*statistics.mean(x["v"] for x in bs[:i]) and b["l"] <= min(x["l"] for x in bs[:i]):
            ri = next((j for j in range(i+1, len(bs)) if bs[j]["c"] > bs[j]["vwap"]), None)
            if ri is not None: out.append(("N_climax_low", bs[ri]))
            break
    for i, b in enumerate(bs):
        if i < 6: continue
        if b["v"] >= 3*statistics.mean(x["v"] for x in bs[:i]) and b["h"] >= max(x["h"] for x in bs[:i]):
            fi = next((j for j in range(i+1, len(bs)) if bs[j]["c"] < bs[j]["vwap"]), None)
            if fi is not None: out.append(("N_climax_high", bs[fi]))
            break
    if bs[-1]["dt"].time() >= datetime.time(15, 55) and min(b["l"] for b in bs) < ctx["prev_low"]:
        out.append(("O_reclaimed" if bs[-1]["c"] > ctx["prev_low"] else "O_not_reclaimed", bs[-1]))
    c10 = [b for b in bs if b["dt"].hour*60+b["dt"].minute <= 600]
    c12 = [b for b in bs if b["dt"].hour*60+b["dt"].minute <= 720]
    if c10 and c12 and bs[-1]["dt"].hour*60+bs[-1]["dt"].minute >= 720:
        b = c12[-1]
        if 0 <= b["ext"] <= 0.01 and b["vwap"] > c10[-1]["vwap"] and b["c"] > pc:
            out.append(("R", b))
    return out

def scan(log_path, who="system"):
    g = json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
    grades = {r["ticker"]: r["grade"] for r in g["daily_grades"]}
    today = str(datetime.datetime.now(ET).date())
    seen = {(r["day"], r["ticker"], r["scenario"]) for r in load_log(log_path)}
    sessions = {}
    for t in grades:
        try: sessions[t] = session(t)
        except Exception as e: print(t, "fetch failed", e)
    new = []
    for t, (bs, ctx) in sessions.items():
        peers = [p for p in PEERS.get(t, ["QQQ"]) if p in sessions and sessions[p][0]]
        bext = statistics.mean(sessions[p][0][-1]["ext"] for p in peers) if peers else None
        bret = statistics.mean(sessions[p][0][-1]["c"]/sessions[p][1]["prev_close"]-1
                               for p in peers) if peers else None
        bret20 = [sessions[p][1]["ret20"] for p in peers if sessions[p][1]["ret20"] is not None]
        for scen, bar in detect(t, grades[t], bs, ctx, bext, bret):
            if scen == "C" and not (bret20 and ctx["ret20"] < statistics.mean(bret20)):
                continue
            if (today, t, scen) in seen: continue
            rec = dict(day=today, scenario=scen, ticker=t, grade=grades[t],
                trigger_time=bar["dt"].strftime("%H:%M"), price=round(bar["c"], 2),
                vwap=round(bar["vwap"], 2), ext_pct=round(bar["ext"]*100, 2),
                ema9=round(ctx["ema9"], 2), basket_ext_pct=round(bext*100, 2) if bext is not None else None,
                who_prompted=who, action=None, size=None, outcome=None,
                logged_at=datetime.datetime.now(ET).isoformat())
            append(log_path, rec); new.append(rec)
    # D/J sequences from today's log: A then B/C later
    recs = load_log(log_path)
    for a in [r for r in recs if r["day"] == today and r["scenario"] == "A"]:
        for d in [r for r in recs if r["day"] == today and r["scenario"] in ("B", "C")
                  and r["trigger_time"] > a["trigger_time"]]:
            scen = "J" if d["ticker"] in PEERS.get(a["ticker"], []) else "D"
            if (today, a["ticker"]+"->"+d["ticker"], scen) in seen: continue
            rec = dict(day=today, scenario=scen, ticker=a["ticker"]+"->"+d["ticker"],
                trigger_time=d["trigger_time"], price=d["price"], who_prompted=who,
                action=None, size=None, outcome=None,
                logged_at=datetime.datetime.now(ET).isoformat())
            append(log_path, rec); new.append(rec); break
    print(json.dumps(new, indent=1)); return new

def score(log_path):
    """Fill +1/+5 session outcomes vs hold/QQQ for unscored records."""
    recs = load_log(log_path); changed = 0
    cache = {}
    def closes(t):
        if t not in cache:
            cache[t] = {b["dt"].date(): b["c"] for b in fetch(t, "1d", "1y")}
        return cache[t]
    for r in recs:
        if r.get("outcome") or "->" in r["ticker"]: continue
        day = datetime.date.fromisoformat(r["day"]); cl = closes(r["ticker"]); q = closes("QQQ")
        fut = [d for d in sorted(cl) if d > day]
        if len(fut) < 5: continue
        r["outcome"] = {f"plus{k}": round(cl[fut[k-1]]/r["price"]-1, 4) for k in (1, 5)}
        qfut = [d for d in sorted(q) if d > day]
        if len(qfut) >= 5 and day in q:
            r["outcome"].update({f"qqq_plus{k}": round(q[qfut[k-1]]/q[day]-1, 4) for k in (1, 5)})
        changed += 1
    if changed:
        with open(log_path, "w") as f:
            for r in recs: f.write(json.dumps(r) + "\n")
    print(f"scored {changed} records")

def self_test():
    base = datetime.datetime(2026, 12, 18, 9, 30, tzinfo=ET)
    bs = []
    for i, c in enumerate([100, 99, 97, 96, 97.5, 99, 101, 102]):
        bs.append(dict(dt=base+datetime.timedelta(minutes=5*i), o=c, h=c+0.5,
                       l=c-0.5, c=c, v=1000, cumvol=1000*(i+1)))
    cum = vol = 0
    for b in bs:
        cum += b["c"]*b["v"]; vol += b["v"]; b["vwap"] = cum/vol; b["ext"] = b["c"]/b["vwap"]-1
    ctx = dict(prev_close=101, prev_high=102, prev_low=99, ema9=100,
               hi20=103, avgvol=100000, ret20=0.0)
    got = [s for s, _ in detect("SNDK", "A+", bs, ctx, 0.01, 0.01)]
    assert "B" in got, got
    print("self-test PASS", got)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default=DEFAULT_LOG)
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--manual", nargs=2, metavar=("SCENARIO", "TICKER"))
    ap.add_argument("--note", default="")
    ap.add_argument("--who", default="system", choices=["system", "ani", "manual"])
    a = ap.parse_args()
    if a.self_test: self_test()
    elif a.manual:
        scen, t = a.manual
        assert scen in MANUAL_ONLY, f"manual only for {list(MANUAL_ONLY)}"
        append(a.log, dict(day=str(datetime.datetime.now(ET).date()), scenario=scen,
            ticker=t, note=a.note, who_prompted=a.who, action=None, size=None,
            outcome=None, logged_at=datetime.datetime.now(ET).isoformat()))
        print("logged", scen, t)
    elif a.score: score(a.log)
    else: scan(a.log, a.who)
