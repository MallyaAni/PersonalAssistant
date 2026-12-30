#!/usr/bin/env python3
"""Test #131 slices. Pre-registered in slices-registration.md before running.
In-sample slices = hypotheses for forward shadow only. No live change."""
import json, urllib.request, datetime, statistics, collections, os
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
for ms in BASKETS.values():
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
    return dict(n=len(xs), mean=round(statistics.mean(xs)*100, 3),
        median=round(statistics.median(xs)*100, 3),
        win=round(sum(1 for x in xs if x > 0)/len(xs)*100, 1))

g = json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
GRADES = {r["ticker"]: r["grade"] for r in g["daily_grades"]}
data = {}
for t in list(GRADES) + (["QQQ"] if "QQQ" not in GRADES else []):
    intra, daily = fetch(t, "5m", "60d"), fetch(t, "1d", "1y")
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
    ema = {}
    for span in (9, 21):
        e = None; k = 2/(span+1)
        for d in ddates:
            c = dclose[d]["c"]; e = c if e is None else c*k+e*(1-k); ema.setdefault(d, {})[span] = e
    data[t] = dict(days=days, dclose=dclose, ddates=ddates, ema=ema)
    print(t, len(days), flush=True)

def prior(t, day): return [d for d in data[t]["ddates"] if d < day]
def fwd(t, day, price):
    fut = [d for d in data[t]["ddates"] if d > day]; out = {}
    for name, k in (("plus1", 1), ("plus5", 5)):
        if len(fut) >= k: out[name] = data[t]["dclose"][fut[k-1]]["c"]/price-1
    return out
def at(t, day, minutes):
    cand = [b for b in data.get(t, {}).get("days", {}).get(day, [])
            if b["dt"].hour*60+b["dt"].minute <= minutes]
    return cand[-1] if cand else None
def basket_vals(t, day, minutes):
    exts, rets = [], []
    for p in PEERS.get(t, ["QQQ"]):
        b = at(p, day, minutes); pr = prior(p, day)
        if b and pr:
            exts.append(b["ext"]); rets.append(b["c"]/data[p]["dclose"][pr[-1]]["c"]-1)
    return (statistics.mean(exts) if exts else None,
            statistics.mean(rets) if rets else None)

events = collections.defaultdict(list)
def add(scen, t, day, bar, kind, ctx):
    pr = prior(t, day); pc = data[t]["dclose"][pr[-1]]["c"]
    mins = bar["dt"].hour*60+bar["dt"].minute
    bext, bret = basket_vals(t, day, mins)
    qb = at("QQQ", day, mins); qpr = prior("QQQ", day)
    qret = qb["c"]/data["QQQ"]["dclose"][qpr[-1]]["c"]-1 if qb and qpr else None
    dayret = bar["c"]/pc-1
    pace = bar["cumvol"]/(ctx["avgvol"]*max(mins-570, 15)/390) if ctx["avgvol"] else 0
    f = fwd(t, day, bar["c"]); vals = {}
    for hz, r in f.items():
        vals[hz] = r-0.001 if kind == "buy" else (-0.125*r if kind == "trim" else r)
    # QQQ matched forward from same clock time
    qf = fwd("QQQ", day, qb["c"]) if qb else {}
    events[scen].append(dict(ticker=t, day=str(day), time=bar["dt"].strftime("%H:%M"),
        kind=kind, fwd=vals, qqq_fwd=qf, feat=dict(
        mins=mins, ext=bar["ext"], pace=pace, bext=bext, bret=bret,
        rs_basket=(dayret-bret if bret is not None else None),
        rs_qqq=(dayret-qret if qret is not None else None), qret=qret,
        grade=GRADES.get(t), above21=pc > data[t]["ema"][pr[-1]][21],
        dist_ceil=bar["c"]/ctx["hi20"]-1, dist_supp=bar["c"]/ctx["lo20"]-1,
        catalyst=(pace > 1.5 and abs(dayret) > 0.02),
        ret5=pc/data[t]["dclose"][pr[-6]]["c"]-1 if len(pr) >= 6 else None,
        gap=ctx["gap"], flush=ctx.get("flush"), dayret=dayret)))

for t in GRADES:
    if t not in data: continue
    for day, bs in sorted(data[t]["days"].items()):
        pr = prior(t, day)
        if len(pr) < 21: continue
        pc = data[t]["dclose"][pr[-1]]["c"]; ema9 = data[t]["ema"][pr[-1]][9]
        ctx = dict(hi20=max(data[t]["dclose"][d]["c"] for d in pr[-20:]),
                   lo20=min(data[t]["dclose"][d]["c"] for d in pr[-20:]),
                   avgvol=statistics.mean(data[t]["dclose"][d]["v"] for d in pr[-20:]),
                   gap=bs[0]["o"]/pc-1, flush=min(b["ext"] for b in bs))
        hi_prev = data[t]["dclose"][pr[-1]]["h"]; lo_prev = data[t]["dclose"][pr[-1]]["l"]
        def pace(b):
            return b["cumvol"]/(ctx["avgvol"]*max(b["dt"].hour*60+b["dt"].minute-570, 15)/390)
        # B variants
        for scen, grades, flush_thr, need9, need_basket in [
            ("B1_strict", ("A", "A+"), -0.02, True, True),
            ("B2_flush15", ("A", "A+"), -0.015, True, True),
            ("B3_vwap_only", ("A", "A+"), -0.02, False, True),
            ("B4_any_grade", None, -0.02, True, True),
            ("B5_no_basket", ("A", "A+"), -0.02, True, False)]:
            if grades and GRADES[t] not in grades: continue
            si = next((i for i, b in enumerate(bs) if b["ext"] <= flush_thr), None)
            if si is None: continue
            ri = next((i for i in range(si+1, len(bs)) if bs[i]["c"] > bs[i]["vwap"]), None)
            if ri is None: continue
            ei = next((i for i in range(ri, len(bs)) if bs[i]["c"] > ema9), None) if need9 else ri
            if ei is None: continue
            lows = [b["l"] for b in bs[si:ri+1]]
            if not (len(lows) > 2 and min(lows[1:]) > lows[0]): continue
            bext, _ = basket_vals(t, day, bs[ei]["dt"].hour*60+bs[ei]["dt"].minute)
            if need_basket and not (bext is not None and bext >= 0): continue
            add(scen, t, day, bs[ei], "buy", ctx)
        # C
        if GRADES[t] == "B":
            ret20 = pc/data[t]["dclose"][pr[-21]]["c"]-1; peer_rets = []
            for p in PEERS.get(t, []):
                pp = prior(p, day)
                if len(pp) >= 21: peer_rets.append(data[p]["dclose"][pp[-1]]["c"]/data[p]["dclose"][pp[-21]]["c"]-1)
            if peer_rets and ret20 < statistics.mean(peer_rets):
                i = next((i for i, b in enumerate(bs) if b["c"] > hi_prev and b["ext"] > 0
                          and pace(b) > 1.2 and (basket_vals(t, day, b["dt"].hour*60+b["dt"].minute)[1] or -1) > 0), None)
                if i is not None: add("C_catchup", t, day, bs[i], "buy", ctx)
        # E
        if ctx["gap"] >= 0.01:
            i = next((i for i, b in enumerate(bs[:6]) if b["c"] < ema9 and b["c"] < bs[0]["o"]), None)
            if i is not None: add("E_gapup_fade", t, day, bs[i], "trim", ctx)
        # F
        if ctx["gap"] <= -0.01:
            i = next((i for i, b in enumerate(bs) if i > 0 and b["c"] > bs[0]["o"] and b["c"] > b["vwap"]), None)
            if i is not None: add("F_gapdown_reclaim", t, day, bs[i], "buy", ctx)
        # I
        b = at(t, day, 660)
        if b:
            _, bret = basket_vals(t, day, 660)
            if bret is not None:
                mine = b["c"]/pc-1
                if mine-bret >= 0.02: add("I_strength", t, day, b, "hold", ctx)
                if mine-bret <= -0.02: add("I_weakness", t, day, b, "trim", ctx)
        # N-low
        for i, b in enumerate(bs):
            if i < 6: continue
            if b["v"] >= 3*statistics.mean(x["v"] for x in bs[:i]) and b["l"] <= min(x["l"] for x in bs[:i]):
                ri = next((j for j in range(i+1, len(bs)) if bs[j]["c"] > bs[j]["vwap"]), None)
                if ri is not None: add("N_climax_low", t, day, bs[ri], "buy", ctx)
                break
        # O
        if min(b["l"] for b in bs) < lo_prev:
            add("O_reclaimed" if bs[-1]["c"] > lo_prev else "O_not_reclaimed",
                t, day, bs[-1], "hold" if bs[-1]["c"] > lo_prev else "trim", ctx)
        # R
        b10, b12 = at(t, day, 600), at(t, day, 720)
        if b10 and b12 and 0 <= b12["ext"] <= 0.01 and b12["vwap"] > b10["vwap"] and b12["c"] > pc:
            add("R_quiet_drift", t, day, b12, "buy", ctx)

def bucket(v, cuts, labels):
    if v is None: return None
    for c, lab in zip(cuts, labels):
        if v < c: return lab
    return labels[-1]

SLICES = {
 "time": lambda f: bucket(f["mins"], [630, 840], ["<10:30", "10:30-14", ">=14"]),
 "ext": lambda f: bucket(f["ext"], [0, .01, .02], ["<0", "0-1%", "1-2%", ">=2%"]),
 "pace": lambda f: bucket(f["pace"], [1, 1.5], ["<1", "1-1.5", ">1.5"]),
 "basket_ext": lambda f: bucket(f["bext"], [0, .005], ["<0", "0-.5%", ">.5%"]),
 "basket_ret_sign": lambda f: bucket(f["bret"], [0], ["neg", "pos"]),
 "rs_basket": lambda f: bucket(f["rs_basket"], [-.01, .01], ["<-1%", "-1..1%", ">1%"]),
 "rs_qqq": lambda f: bucket(f["rs_qqq"], [-.01, .01], ["<-1%", "-1..1%", ">1%"]),
 "grade": lambda f: f["grade"],
 "above21": lambda f: "above" if f["above21"] else "below",
 "dist_ceil": lambda f: bucket(f["dist_ceil"], [-.05, -.02], [">5%below", "2-5%below", "within2%"]),
 "dist_supp": lambda f: bucket(f["dist_supp"], [.05, .15], ["within5%", "5-15%", ">15%"]),
 "catalyst_proxy": lambda f: "yes" if f["catalyst"] else "no",
 "ret5": lambda f: bucket(f["ret5"], [-.05, 0, .05], ["<-5%", "-5..0", "0..5%", ">5%"]),
 "gap": lambda f: bucket(f["gap"], [-.02, 0, .02], ["<-2%", "-2..0", "0..2%", ">2%"]),
 "flush": lambda f: bucket(f["flush"], [-.03, -.02], ["<-3%", "-3..-2%", ">-2%"]),
 "qqq_day": lambda f: bucket(f["qret"], [-.005, .005], ["<-0.5%", "flat", ">0.5%"]),
 "combo_a_basket+above21": lambda f: "yes" if (f["bext"] or -1) > 0 and f["above21"] else "no",
 "combo_b_pace+basket": lambda f: "yes" if f["pace"] > 1.5 and (f["bext"] or -1) > 0 else "no",
 "combo_c_catalyst+basket": lambda f: "yes" if f["catalyst"] and (f["bext"] or -1) > 0 else "no",
 "combo_d_rs+pace": lambda f: "yes" if (f["rs_basket"] or -1) > .01 and f["pace"] > 1.2 else "no",
 "combo_e_late+basket": lambda f: "yes" if f["mins"] >= 840 and (f["bext"] or -1) > 0 else "no",
 "combo_f_above21+ext01": lambda f: "yes" if f["above21"] and 0 <= f["ext"] <= .01 else "no",
}

out = dict(generated=str(datetime.datetime.now(ET)), scenarios={})
for scen, evs in sorted(events.items()):
    base = {hz: stats([e["fwd"][hz] for e in evs if hz in e["fwd"]]) for hz in ("plus1", "plus5")}
    qbase = {hz: stats([e["qqq_fwd"][hz] for e in evs if hz in e["qqq_fwd"]]) for hz in ("plus1", "plus5")}
    print(f"\n{scen} n={len(evs)} base {base} qqq {qbase}")
    slices = {}
    for sname, fn in SLICES.items():
        groups = collections.defaultdict(list)
        for e in evs:
            lab = fn(e["feat"])
            if lab is not None: groups[lab].append(e)
        slices[sname] = {}
        for lab, ges in sorted(groups.items(), key=lambda kv: str(kv[0])):
            s1 = stats([e["fwd"]["plus1"] for e in ges if "plus1" in e["fwd"]])
            s5 = stats([e["fwd"]["plus5"] for e in ges if "plus5" in e["fwd"]])
            q1 = stats([e["qqq_fwd"]["plus1"] for e in ges if "plus1" in e["qqq_fwd"]])
            slices[sname][str(lab)] = dict(plus1=s1, plus5=s5, qqq_plus1=q1)
            if s1.get("n", 0) >= 15:
                print(f"  {sname}={lab}: +1 {s1} +5 {s5} qqq+1mean {q1.get('mean')}")
    out["scenarios"][scen] = dict(n=len(evs), base=base, qqq=qbase, slices=slices,
        events=[dict(ticker=e["ticker"], day=e["day"], time=e["time"]) for e in evs[:20]])
json.dump(out, open(os.path.join(os.path.dirname(__file__), "slices-results.json"), "w"), indent=1)
print("\nwritten slices-results.json")
