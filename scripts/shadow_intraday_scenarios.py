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

ML feature logging (Ani approved Dec 19, 2026): each new record also
carries ml_features schema_version=2 — intraday vol-normalized extension,
time of day, VWAP slope, volume pace, support/ceiling distance in ATR,
basket extension/dispersion/sign-agreement/return-correlation, trend
states, grade, beta vs QQQ, bar-range spread proxy, prompt origin, and
null outcome fields. Top-level fields unchanged: old JSONL records stay
readable, missing data is null, never invented.
"""
import argparse, collections, datetime, json, math, os, statistics, urllib.request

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
    def ema_of(n):
        e = None; k = 2/(n+1)
        for b in prior: e = b["c"] if e is None else b["c"]*k+e*(1-k)
        return e
    trs = []
    for i in range(1, len(prior)):
        b, pc = prior[i], prior[i-1]["c"]
        trs.append(max(b["h"]-b["l"], abs(b["h"]-pc), abs(b["l"]-pc)))
    # prior sessions' open->time moves, for time-of-day expected move
    by_day = collections.defaultdict(list)
    for b in intra:
        if b["dt"].date() < today and datetime.time(9,30) <= b["dt"].time() < datetime.time(16,0):
            by_day[b["dt"].date()].append(b)
    ctx = dict(prev_close=prior[-1]["c"], prev_high=prior[-1]["h"],
               prev_low=prior[-1]["l"], ema9=ema_of(9), ema21=ema_of(21),
               hi20=max(b["c"] for b in prior[-20:]),
               lo20=min(b["c"] for b in prior[-20:]),
               atr14=statistics.mean(trs[-14:]) if trs else None,
               avgvol=statistics.mean(b["v"] for b in prior[-20:]),
               ret5=prior[-1]["c"]/prior[-6]["c"]-1 if len(prior) >= 6 else None,
               ret20=prior[-1]["c"]/prior[-21]["c"]-1 if len(prior) >= 21 else None,
               daily_closes=[(str(b["dt"].date()), b["c"]) for b in prior[-90:]],
               prior_sessions=[sorted(v, key=lambda x: x["dt"]) for _, v in sorted(by_day.items())])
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

def _r(x, n=4):
    return round(x, n) if isinstance(x, (int, float)) and math.isfinite(x) else None

def beta_vs(ctx, qqq_closes, n=60):
    """Daily beta vs QQQ from aligned closes; None if insufficient."""
    if not qqq_closes: return None
    q = dict(qqq_closes); pairs = [(c, q[d]) for d, c in ctx.get("daily_closes", []) if d in q]
    if len(pairs) < 25: return None
    pairs = pairs[-(n+1):]
    rs = [pairs[i][0]/pairs[i-1][0]-1 for i in range(1, len(pairs))]
    qs = [pairs[i][1]/pairs[i-1][1]-1 for i in range(1, len(pairs))]
    if len(qs) < 20 or statistics.pvariance(qs) == 0: return None
    mq, mr = statistics.mean(qs), statistics.mean(rs)
    cov = statistics.mean([(a-mr)*(b-mq) for a, b in zip(rs, qs)])
    return cov/statistics.pvariance(qs)

def ml_features(t, grade, bar, bs, ctx, peers_data, zones, qqq_closes, who):
    """Feature block for future ML (Ani approved Dec 19, 2026). Logging only.
    Every field nullable: missing data is null, never invented. Spread is a
    bar-range proxy (no quote feed). Correlation proxy = peer sign agreement
    + dispersion, plus aligned-return correlation when peer bars exist."""
    idx = bs.index(bar) if bar in bs else len(bs)-1
    mins = bar["dt"].hour*60+bar["dt"].minute-570
    # intraday vol: expected open->now move from prior sessions, else realized
    moves = []
    for sess in ctx.get("prior_sessions", []):
        upto = [b for b in sess if b["dt"].hour*60+b["dt"].minute-570 <= mins]
        if upto and sess[0]["o"]: moves.append(upto[-1]["c"]/sess[0]["o"]-1)
    exp_move = statistics.pstdev(moves) if len(moves) >= 2 else None
    rets = [math.log(bs[i]["c"]/bs[i-1]["c"]) for i in range(1, idx+1) if bs[i-1]["c"] > 0]
    realized = statistics.pstdev(rets)*math.sqrt(max(len(rets), 1)) if len(rets) >= 3 else None
    vol_ref = exp_move or realized
    atr = (zones or {}).get("atr14") or ctx.get("atr14")
    sup = [z["hi"] for z in (zones or {}).get("support_zones", []) if z["hi"] <= bar["c"]]
    res = [z["lo"] for z in (zones or {}).get("resistance_zones", []) if z["lo"] >= bar["c"]]
    support = max(sup) if sup else ctx.get("lo20")
    ceiling = min(res) if res else ctx.get("hi20")
    def dist(level):
        return _r((bar["c"]-level)/atr) if level and atr else None
    vwap_30 = bs[max(0, idx-6)]["vwap"]
    peer_ext = [d[0][-1]["ext"] for d in peers_data if d[0]]
    peer_ret = [d[0][-1]["c"]/d[1]["prev_close"]-1 for d in peers_data if d[0]]
    # aligned 5m return correlation vs peer mean
    corr = None
    if peers_data and idx >= 6:
        mine = {b["dt"]: b["c"] for b in bs[:idx+1]}
        series = []
        for pbs, _ in peers_data:
            series.append({b["dt"]: b["c"] for b in pbs})
        ts = sorted(mine)
        mr, pr = [], []
        for i in range(1, len(ts)):
            vals = [s[ts[i]]/s[ts[i-1]]-1 for s in series if ts[i] in s and ts[i-1] in s]
            if vals:
                mr.append(mine[ts[i]]/mine[ts[i-1]]-1); pr.append(statistics.mean(vals))
        if len(mr) >= 6 and statistics.pvariance(mr) > 0 and statistics.pvariance(pr) > 0:
            mm, mp = statistics.mean(mr), statistics.mean(pr)
            corr = statistics.mean([(a-mm)*(b-mp) for a, b in zip(mr, pr)])/(
                statistics.pstdev(mr)*statistics.pstdev(pr))
    weekly = ((zones or {}).get("weekly") or {})
    return dict(
        schema_version=2, who_prompted=who, grade=grade,
        time_et=bar["dt"].strftime("%H:%M"), minutes_from_open=mins,
        ext_pct=_r(bar["ext"]*100), ext_atr=_r(bar["ext"]*bar["c"]/atr) if atr else None,
        ext_vol_units=_r(bar["ext"]/vol_ref) if vol_ref else None,
        expected_move_pct=_r(exp_move*100) if exp_move else None,
        realized_vol_pct=_r(realized*100) if realized else None,
        vwap_slope_pct_per_hr=_r((bar["vwap"]/vwap_30-1)*200) if vwap_30 else None,
        volume_pace=_r(bar["cumvol"]/(ctx["avgvol"]*max(mins,15)/390)) if ctx.get("avgvol") else None,
        bar_volume_ratio=_r(bar["v"]/statistics.mean([b["v"] for b in bs[:idx+1]])) if idx >= 0 else None,
        atr14=_r(atr), dist_support_atr=dist(support), dist_ceiling_atr=-dist(ceiling) if dist(ceiling) is not None else None,
        support_level=_r(support, 2), ceiling_level=_r(ceiling, 2),
        basket_ext_pct=_r(statistics.mean(peer_ext)*100) if peer_ext else None,
        basket_ret_pct=_r(statistics.mean(peer_ret)*100) if peer_ret else None,
        basket_ext_dispersion_pct=_r(statistics.pstdev(peer_ext)*100) if len(peer_ext) > 1 else None,
        basket_sign_agreement=_r(statistics.mean([1 if (e >= 0) == (bar["ext"] >= 0) else 0 for e in peer_ext])) if peer_ext else None,
        basket_return_corr=_r(corr),
        rel_strength_vs_basket_pct=_r((bar["c"]/ctx["prev_close"]-1-statistics.mean(peer_ret))*100) if peer_ret else None,
        above_ema9=bar["c"] > ctx["ema9"] if ctx.get("ema9") else None,
        above_ema21=bar["c"] > ctx["ema21"] if ctx.get("ema21") else None,
        ema9_above_ema21=ctx["ema9"] > ctx["ema21"] if ctx.get("ema9") and ctx.get("ema21") else None,
        weekly_direction=weekly.get("direction"), ret5_pct=_r(ctx["ret5"]*100) if ctx.get("ret5") is not None else None,
        ret20_pct=_r(ctx["ret20"]*100) if ctx.get("ret20") is not None else None,
        gap_pct=_r((bs[0]["o"]/ctx["prev_close"]-1)*100) if bs else None,
        beta_qqq_60d=_r(beta_vs(ctx, qqq_closes)),
        spread_proxy_pct=_r((bar["h"]-bar["l"])/bar["c"]*100),
        outcome_fields=dict(plus1=None, plus5=None, qqq_plus1=None, qqq_plus5=None,
                            max_run_atr_5d=None, max_fade_atr_5d=None))


def scan(log_path, who="system"):
    g = json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
    try: zones_all = json.load(open(f"{GOAL}/zones_trendlines.json")).get("tickers", {})
    except Exception: zones_all = {}
    grades = {r["ticker"]: r["grade"] for r in g["daily_grades"]}
    today = str(datetime.datetime.now(ET).date())
    seen = {(r["day"], r["ticker"], r["scenario"]) for r in load_log(log_path)}
    sessions = {}
    for t in list(grades) + (["QQQ"] if "QQQ" not in grades else []):
        try: sessions[t] = session(t)
        except Exception as e: print(t, "fetch failed", e)
    new = []
    qqq_closes = sessions.get("QQQ", (None, {}))[1].get("daily_closes")
    for t, (bs, ctx) in sessions.items():
        if t not in grades: continue
        peers = [p for p in PEERS.get(t, ["QQQ"]) if p in sessions and sessions[p][0]]
        bext = statistics.mean(sessions[p][0][-1]["ext"] for p in peers) if peers else None
        bret = statistics.mean(sessions[p][0][-1]["c"]/sessions[p][1]["prev_close"]-1
                               for p in peers) if peers else None
        bret20 = [sessions[p][1]["ret20"] for p in peers if sessions[p][1]["ret20"] is not None]
        for scen, bar in detect(t, grades[t], bs, ctx, bext, bret):
            if scen == "C" and not (bret20 and ctx["ret20"] < statistics.mean(bret20)):
                continue
            if (today, t, scen) in seen: continue
            peers_data = [sessions[p] for p in peers]
            rec = dict(day=today, scenario=scen, ticker=t, grade=grades[t],
                trigger_time=bar["dt"].strftime("%H:%M"), price=round(bar["c"], 2),
                vwap=round(bar["vwap"], 2), ext_pct=round(bar["ext"]*100, 2),
                ema9=round(ctx["ema9"], 2), basket_ext_pct=round(bext*100, 2) if bext is not None else None,
                who_prompted=who, action=None, size=None, outcome=None,
                ml_features=ml_features(t, grades[t], bar, bs, ctx, peers_data,
                                        zones_all.get(t), qqq_closes, who),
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
    ctx = dict(prev_close=101, prev_high=102, prev_low=99, ema9=100, ema21=98,
               hi20=103, lo20=95, atr14=4.0, avgvol=100000, ret5=0.01, ret20=0.0,
               daily_closes=[(f"2026-11-{d:02d}", 100+d*0.1) for d in range(1, 29)],
               prior_sessions=[])
    got = [s for s, _ in detect("SNDK", "A+", bs, ctx, 0.01, 0.01)]
    assert "B" in got, got
    f = ml_features("SNDK", "A+", bs[-1], bs, ctx, [(bs, ctx)],
                    dict(atr14=4.0, support_zones=[dict(lo=95, hi=96)],
                         resistance_zones=[dict(lo=105, hi=106)],
                         weekly=dict(direction="up")),
                    ctx["daily_closes"], "system")
    for k in ("ext_vol_units", "minutes_from_open", "vwap_slope_pct_per_hr",
              "volume_pace", "dist_support_atr", "dist_ceiling_atr",
              "basket_ext_pct", "basket_return_corr", "above_ema21",
              "grade", "beta_qqq_60d", "spread_proxy_pct", "who_prompted",
              "outcome_fields"):
        assert k in f, k
    assert f["schema_version"] == 2 and f["dist_support_atr"] == 1.5
    json.dumps(f)  # JSONL-safe
    print("self-test PASS", got, "features", len(f))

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
        rec = dict(day=str(datetime.datetime.now(ET).date()), scenario=scen,
            ticker=t, note=a.note, who_prompted=a.who, action=None, size=None,
            outcome=None, ml_features=None,
            logged_at=datetime.datetime.now(ET).isoformat())
        try:
            bs, ctx = session(t)
            if bs:
                try: z = json.load(open(f"{GOAL}/zones_trendlines.json")).get("tickers", {}).get(t)
                except Exception: z = None
                rec.update(price=round(bs[-1]["c"], 2), vwap=round(bs[-1]["vwap"], 2),
                           ext_pct=round(bs[-1]["ext"]*100, 2),
                           ml_features=ml_features(t, None, bs[-1], bs, ctx, [], z, None, a.who))
        except Exception as e:
            rec["feature_error"] = str(e)
        append(a.log, rec)
        print("logged", scen, t)
    elif a.score: score(a.log)
    else: scan(a.log, a.who)
