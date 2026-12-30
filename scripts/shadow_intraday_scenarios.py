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

Test #139 (Ani approved shadow-only Dec 21, 2026): broader opening-
rejection variant (W15, all primary gates except volume) logged as
scenario test139_opening_rejection_no_volume, prompt_origin=system,
no pings. Forward sample starts 2026-12-22; Dec 21 is replay-only
(prompting/backtest day, never counted forward). Objective is
risk-adjusted (Ani Dec 21: best return includes minimizing losses):
evaluation weighs mean/win with worst decile, MAE, false-positive
cost and opportunity cost vs holding. Nothing live.

Test #140 (Ani approved testing Dec 22, 2026): multi-timeframe
conflict gate on trim triggers logged silently as scenario
test140_mtf_conflict_gate, prompt_origin=system, no pings, nothing
live. Decision bar 15:00 ET: price below prior-day low and below
VWAP; conflict (v2 zone) = within 0.5 daily ATR of prior completed
weekly (8wk) or monthly (6mo) support-zone top; v1 floor flag also
logged. v1 missed Dec 22 IREN (1.04 ATR above floor, inside base). Forward from 2026-12-23;
Dec 22 IREN is the prompting case, never counted forward. Outcomes
score gate-vs-current trim pp at close/+1/+5. Bars: forward >=30
triggers or 60 trading days (later) before any live decision.

ML feature logging (Ani approved Dec 19, 2026): each new record also
carries ml_features schema_version=2 — intraday vol-normalized extension,
time of day, VWAP slope, volume pace, support/ceiling distance in ATR,
basket extension/dispersion/sign-agreement/return-correlation, trend
states, grade, beta vs QQQ, bar-range spread proxy, prompt origin, and
null outcome fields. Top-level fields unchanged: old JSONL records stay
readable, missing data is null, never invented.
"""
import argparse, collections, datetime, json, math, os, statistics, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York")  # DST-correct; fixed UTC-5 dropped pre-Nov sessions (Claude Dec 29)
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
    u = f"https://query2.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t, safe='')}?interval={interval}&range={rng}&includePrePost=false"
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    r = json.load(urllib.request.urlopen(req, timeout=20))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]; bars = []
    for ts, o, h, l, c, v in zip(r["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"]):
        if None in (o, h, l, c): continue
        # v or 1: index series (^VIX/^VIX3M) report zero volume; weight
        # is unused for daily closes and negligible for a zero-vol bar.
        bars.append(dict(dt=datetime.datetime.fromtimestamp(ts, ET), o=o, h=h, l=l, c=c, v=v or 1))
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


# --- Test #139 broader opening-rejection shadow logging (shadow only) ---
TEST139_SCENARIO = "test139_opening_rejection_no_volume"
TEST139_FORWARD_START = datetime.date(2026, 12, 22)
TEST139_STATE = "/home/hatch/hooks/state/test139-shadow-state.json"
TEST139_SLEEVE = 0.15
TEST139_COST = 0.0005  # per leg, as registered
_NYSE_HOLIDAYS = {datetime.date.fromisoformat(d) for d in
    "2026-01-01 2026-01-19 2026-02-16 2026-04-03 2026-05-25 2026-06-19 "
    "2026-07-03 2026-09-07 2026-11-26 2026-12-25 2027-01-01 2027-01-18 "
    "2027-02-15 2027-03-26 2027-05-31 2027-06-18 2027-07-05 2027-09-06 "
    "2027-11-25 2027-12-24".split()}
_NYSE_EARLY = {datetime.date.fromisoformat(d) for d in
    "2026-07-02 2026-11-27 2026-12-24 2027-11-26 2027-12-23".split()}

def market_status(day):
    """Mirror ~/hooks/scripts/market-calendar.sh (extend table before 2028)."""
    if day.weekday() >= 5 or day in _NYSE_HOLIDAYS: return "holiday"
    return "early_close" if day in _NYSE_EARLY else "normal"

def close_min(day):
    return 780 if market_status(day) == "early_close" else 960

def _group_days(bars, day_close_min=960):
    days = collections.defaultdict(list)
    for b in bars:
        mins = b["dt"].hour*60 + b["dt"].minute
        if 570 <= mins < day_close_min: days[b["dt"].date()].append(b)
    out = {}
    for d, bs in days.items():
        bs = sorted(bs, key=lambda x: x["dt"]); cum = vol = 0
        for b in bs:
            cum += (b["h"]+b["l"]+b["c"])/3*b["v"]; vol += b["v"]
            b["vwap"] = cum/vol; b["ext"] = b["c"]/b["vwap"]-1; b["cumvol"] = vol
        out[d] = bs
    return out

def _prior_ctx(daily, day, days5):
    prior = [b for b in daily if b["dt"].date() < day]
    if len(prior) < 25: return None
    def ema_of(n):
        e = None; k = 2/(n+1)
        for b in prior: e = b["c"] if e is None else b["c"]*k+e*(1-k)
        return e
    trs = [max(prior[i]["h"]-prior[i]["l"], abs(prior[i]["h"]-prior[i-1]["c"]),
               abs(prior[i]["l"]-prior[i-1]["c"])) for i in range(1, len(prior))]
    return dict(prev_close=prior[-1]["c"], prev_high=prior[-1]["h"],
        prev_low=prior[-1]["l"], ema9=ema_of(9), ema21=ema_of(21),
        hi20=max(b["c"] for b in prior[-20:]), lo20=min(b["c"] for b in prior[-20:]),
        atr14=statistics.mean(trs[-14:]), avgvol=statistics.mean(b["v"] for b in prior[-20:]),
        ret5=prior[-1]["c"]/prior[-6]["c"]-1, ret20=prior[-1]["c"]/prior[-21]["c"]-1,
        daily_closes=[(str(b["dt"].date()), b["c"]) for b in prior[-90:]],
        prior_sessions=[days5[d] for d in sorted(days5) if d < day][-20:])

def test139_event(t, day, bs, ctx, basket_ret, contango, vol_ratio):
    """Exact Test #139 predeclared no-volume variant (W15 = first 3x5m bars).
    Returns feature dict if all gates pass, else None. Point-in-time:
    prior-close daily context + completed opening window only."""
    if not bs or len(bs) < 4 or ctx is None: return None
    pc, atr = ctx["prev_close"], ctx["atr14"]/ctx["prev_close"]
    if not atr: return None
    w, wo = bs[:3], bs[0]["o"]
    wh, wc = max(b["h"] for b in w), w[-1]["c"]
    f = dict(open=round(wo, 2), win_high=round(wh, 2), win_close=round(wc, 2),
        win_vwap=round(w[-1]["vwap"], 2), exec_price=round(bs[3]["o"], 2),
        prior_close=round(pc, 2), ema21=round(ctx["ema21"], 2),
        atr_pct=round(atr*100, 2), gap_atr=round((wo/pc-1)/atr, 3),
        rejection_atr=round(((wh-wc)/pc)/atr, 3),
        close_below_open=wc < wo, close_below_vwap=wc < w[-1]["vwap"],
        vol_ratio=round(vol_ratio, 2) if vol_ratio is not None else None,
        basket_ret_pct=round(basket_ret*100, 2) if basket_ret is not None else None,
        daily_down=pc < ctx["ema21"], contango=contango,
        support_dist_atr=round((wc/ctx["lo20"]-1)/atr, 2),
        touched_ema21=wh >= ctx["ema21"]-0.10*atr*pc,
        touched_ceiling=wh >= ctx["hi20"]-0.10*atr*pc)
    f["primary_strict_match"] = bool(vol_ratio is not None and vol_ratio >= 1.5)
    ok = ((f["gap_atr"] >= 0.20 or f["touched_ema21"] or f["touched_ceiling"])
        and f["rejection_atr"] >= 0.25 and f["close_below_open"]
        and f["close_below_vwap"]
        and basket_ret is not None and basket_ret <= 0
        and f["daily_down"] and contango is True
        and f["support_dist_atr"] >= 0.5)
    return f if ok else None

def _test139_load(t, day):
    intra, daily = fetch(t, "5m", "60d"), fetch(t, "1d", "1y")
    days5 = _group_days(intra, close_min(day))
    return t, days5, _prior_ctx(daily, day, days5)

def scan_test139(log_path, day=None, who="system", replay=False,
                 state_path=TEST139_STATE, max_attempts=4):
    """Log broader-variant triggers for `day` (default today ET), deduped
    one per ticker/day. Forward mode: only from TEST139_FORWARD_START,
    once the opening window is complete, max_attempts scans/day (state
    file) so fetch failures retry briefly without all-day refetching.
    Replay mode bypasses forward-start/state for verification on a
    caller-supplied (temp) log. Shadow only: appends JSONL, no pings."""
    day = day or datetime.datetime.now(ET).date()
    if market_status(day) == "holiday": return []
    if not replay:
        if day < TEST139_FORWARD_START: return []
        now = datetime.datetime.now(ET)
        if day == now.date() and now.hour*60+now.minute < 585: return []
        state = {}
        if state_path and os.path.exists(state_path):
            try: state = json.load(open(state_path))
            except Exception: state = {}
        if state.get("completed_day") == str(day): return []
        if state.get("attempt_day") == str(day) and state.get("attempts", 0) >= max_attempts:
            return []
    g = json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
    grades = {r["ticker"]: r["grade"] for r in g["daily_grades"]}
    try:
        earnings = json.load(open(f"{GOAL}/data/earnings_dates.json"))
    except Exception: earnings = {}
    universe = sorted(set(grades) | set(earnings) | {"QQQ"})
    try: zones_all = json.load(open(f"{GOAL}/zones_trendlines.json")).get("tickers", {})
    except Exception: zones_all = {}
    data, failures = {}, []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in [ex.submit(_test139_load, t, day) for t in universe]:
            try:
                t, days5, ctx = fut.result(); data[t] = (days5, ctx)
            except Exception as e: failures.append(str(e)[:120])
    contango = None
    try:
        vix = {b["dt"].date(): b["c"] for b in fetch("^VIX", "1d", "1y")}
        vix3 = {b["dt"].date(): b["c"] for b in fetch("^VIX3M", "1d", "1y")}
        pr = [d for d in sorted(vix) if d < day]
        if pr and vix.get(pr[-1]) and vix3.get(pr[-1]):
            contango = vix[pr[-1]] < vix3[pr[-1]]
    except Exception as e: failures.append(f"vix {e}"[:120])
    def win_ret(t):
        days5, ctx = data.get(t, ({}, None)); bs = days5.get(day, [])
        return bs[2]["c"]/ctx["prev_close"]-1 if ctx and len(bs) >= 3 else None
    seen = {(r["day"], r["ticker"], r["scenario"]) for r in load_log(log_path)}
    qqq_closes = data.get("QQQ", ({}, {}))[1].get("daily_closes") if data.get("QQQ", (None, None))[1] else None
    new = []
    for t in universe:
        if t == "QQQ" or t not in data: continue
        days5, ctx = data[t]; bs = days5.get(day, [])
        peers = PEERS.get(t, ["QQQ"])
        prets = [win_ret(p) for p in peers]; prets = [x for x in prets if x is not None]
        basket_ret = statistics.mean(prets) if prets else None
        hist = [sum(b["v"] for b in days5[d][:3]) for d in sorted(days5)
                if d < day and len(days5[d]) > 3][-20:]
        vol_ratio = (sum(b["v"] for b in bs[:3])/statistics.median(hist)
                     if len(bs) >= 3 and len(hist) >= 10 and statistics.median(hist) > 0 else None)
        f = test139_event(t, day, bs, ctx, basket_ret, contango, vol_ratio)
        if not f or (str(day), t, TEST139_SCENARIO) in seen: continue
        peers_data = [(data[p][0].get(day, [])[:3], data[p][1]) for p in peers
                      if p in data and data[p][1] and len(data[p][0].get(day, [])) >= 3]
        bar = bs[2]
        rec = dict(day=str(day), scenario=TEST139_SCENARIO, ticker=t,
            grade=grades.get(t), trigger_time="09:45", window="09:30-09:45",
            price=f["exec_price"], exec_price=f["exec_price"],
            win_close=f["win_close"], vwap=f["win_vwap"],
            ext_pct=round(bar["ext"]*100, 2), ema9=round(ctx["ema9"], 2),
            basket_ext_pct=None, who_prompted=who, prompt_origin=who,
            action=None, size=TEST139_SLEEVE, outcome=None,
            test139=dict(f, variant="no_volume_gate", shadow=True,
                sleeve=TEST139_SLEEVE, cost_per_leg=TEST139_COST,
                risk_outcome=dict(trim_cash_pp_close=None, trim_cash_pp_plus1=None,
                    trim_cash_pp_plus5=None, hold_ret_pct_close=None,
                    hold_ret_pct_plus1=None, hold_ret_pct_plus5=None,
                    opportunity_cost_pp_close=None, opportunity_cost_pp_plus5=None,
                    mae_pct=None, fade_pct=None, false_positive=None)),
            ml_features=ml_features(t, grades.get(t), bar, bs[:3], ctx,
                                    peers_data, zones_all.get(t), qqq_closes, who),
            logged_at=datetime.datetime.now(ET).isoformat())
        append(log_path, rec); new.append(rec)
    if not replay and state_path:
        attempts = state.get("attempts", 0) + 1 if state.get("attempt_day") == str(day) else 1
        done = not failures or attempts >= max_attempts
        os.makedirs(os.path.dirname(state_path), exist_ok=True)
        json.dump(dict(attempt_day=str(day), attempts=attempts,
                       completed_day=str(day) if done else state.get("completed_day"),
                       failures=failures[:5], logged=len(new),
                       updated_at=datetime.datetime.now(ET).isoformat()),
                  open(state_path, "w"), indent=1)
    if failures: print(f"test139 fetch failures {len(failures)}: {failures[:3]}")
    return new

def test139_report(log_path):
    """Risk-adjusted forward summary: mean/win WITH downside (p10/worst,
    MAE, false-positive and opportunity cost) vs holding. No verdict
    language below the registered bars."""
    recs = [r for r in load_log(log_path) if r.get("scenario") == TEST139_SCENARIO
            and r["day"] >= str(TEST139_FORWARD_START)]
    def pct(xs, q):
        if not xs: return None
        s = sorted(xs); return round(s[min(len(s)-1, int(q*len(s)))], 3)
    def agg(key):
        xs = [r["test139"]["risk_outcome"][key] for r in recs
              if r.get("test139", {}).get("risk_outcome", {}).get(key) is not None]
        if not xs: return dict(n=0)
        return dict(n=len(xs), mean_pp=round(statistics.mean(xs), 3),
            median_pp=round(statistics.median(xs), 3),
            win_pct=round(sum(x > 0 for x in xs)/len(xs)*100, 1),
            p10_pp=pct(xs, .10), worst_pp=round(min(xs), 3))
    mae = [r["test139"]["risk_outcome"]["mae_pct"] for r in recs
           if r.get("test139", {}).get("risk_outcome", {}).get("mae_pct") is not None]
    fp = [r for r in recs if r.get("test139", {}).get("risk_outcome", {}).get("false_positive")]
    out = dict(n_triggers=len(recs), n_days=len(set(r["day"] for r in recs)),
        close=agg("trim_cash_pp_close"), plus1=agg("trim_cash_pp_plus1"),
        plus5=agg("trim_cash_pp_plus5"),
        mae_median_pct=pct(mae, .5), mae_p90_pct=pct(mae, .9),
        false_positive_rate_pct=round(len(fp)/len(recs)*100, 1) if recs else None,
        opportunity_cost_close=agg("opportunity_cost_pp_close"),
        bars="forward >=30 triggers or 60 trading days (later), mean>0 after "
             "costs, win>=55%, worst decile no worse than holding, "
             "system-first>=80%, downside/MAE/false-positive/opportunity "
             "cost weighed; then Ani adoption. Not live.")
    print(json.dumps(out, indent=1)); return out


TEST140_SCENARIO = "test140_mtf_conflict_gate"
TEST140_FORWARD_START = datetime.date(2026, 12, 23)
TEST140_STATE = "/home/hatch/hooks/state/test140-shadow-state.json"

def _tf_supports(daily, day):
    """Weekly (prior 4 completed weeks) / monthly (prior 3 completed
    months) support lows + EMA21/50 curve, point-in-time."""
    def agg(keyfn):
        groups = collections.OrderedDict()
        for b in daily:
            d = b["dt"].date()
            if d >= day: continue
            groups.setdefault(keyfn(d), []).append(b)
        out = []
        for k, items in groups.items():
            out.append(dict(key=k, low=min(b["l"] for b in items),
                            close=items[-1]["c"]))
        return out
    wk = agg(lambda d: d.isocalendar()[:2])
    mo = agg(lambda d: (d.year, d.month))
    if wk and wk[-1]["key"] == day.isocalendar()[:2]: wk = wk[:-1]
    if mo and mo[-1]["key"] == (day.year, day.month): mo = mo[:-1]
    def curve(tf):
        if len(tf) < 50: return None
        def ema(n):
            e = None; k = 2/(n+1)
            for x in tf: e = x["close"] if e is None else x["close"]*k+e*(1-k)
            return e
        return ema(21) > ema(50)
    return (min(x["low"] for x in wk[-4:]) if len(wk) >= 4 else None,
            min(x["low"] for x in mo[-3:]) if len(mo) >= 3 else None,
            curve(wk), curve(mo), wk, mo)

def test140_event(t, day, bs, ctx, daily, basket_ret, contango):
    """15:00 decision: below prior-day low + below VWAP. Returns
    feature dict (conflict flag included) or None. Shadow only."""
    dec = [b for b in bs if b["dt"].hour*60+b["dt"].minute <= 895]
    if len(dec) < 60 or ctx is None: return None
    bar = dec[-1]; price, vwap = bar["c"], bar["vwap"]
    if not (price < ctx["prev_low"] and price < vwap): return None
    atr = ctx["atr14"]/ctx["prev_close"]
    if not atr: return None
    wsup, msup, wcurve, mcurve, wk, mo = _tf_supports(daily, day)
    def prox(sup): return round((price/sup-1)/atr, 3) if sup else None
    wp, mp = prox(wsup), prox(msup)
    conflict_v1 = any(p is not None and -0.5 <= p <= 0.5 for p in (wp, mp))
    def zone(tf, n):
        if len(tf) < n: return (None, None)
        lows = [x["low"] for x in tf[-n:]]; lo = min(lows)
        hi = max([l for l in lows if (l/lo-1)/atr <= 1.0] or [lo])
        return (lo, hi)
    wz, mz = zone(wk, 8), zone(mo, 6)
    conflict = False; sup_used = None; zone_hi = None
    for lo, hi in (wz, mz):
        if hi and -0.5 <= (price/hi-1)/atr <= 0.5:
            conflict = True; sup_used = lo; zone_hi = hi; break
    def trend(n):
        seg = dec[-n:] if len(dec) >= n else dec
        return seg[-1]["c"] > seg[0]["o"]
    return dict(price=round(price, 2), vwap=round(vwap, 2),
        vwap_ext_atr=round((price/vwap-1)/atr, 3),
        prev_low=round(ctx["prev_low"], 2), prev_close=round(ctx["prev_close"], 2),
        atr_pct=round(atr*100, 2), weekly_support=round(wsup, 2) if wsup else None,
        monthly_support=round(msup, 2) if msup else None,
        weekly_prox_atr=wp, monthly_prox_atr=mp,
        weekly_curve_up=wcurve, monthly_curve_up=mcurve,
        daily_down=ctx["prev_close"] < ctx["ema21"],
        trend15m=trend(3), trend1h=trend(12), trend4h=trend(48),
        basket_ret_pct=round(basket_ret*100, 2) if basket_ret is not None else None,
        contango=contango, conflict=conflict, conflict_v1_floor=conflict_v1,
        weekly_zone=[round(x, 2) if x else None for x in wz],
        monthly_zone=[round(x, 2) if x else None for x in mz],
        support_used=round(sup_used, 2) if sup_used else None,
        decision="hold_trim_bounce" if conflict else "trim_now",
        alert_wording=("Hold — {t} ${p:.2f} broke daily support, inside "
            "weekly/monthly base ${s:.2f}-${h:.2f}.\nLean: trim ~15% on "
            "bounce or on close below ${s:.2f}.").format(
            t=t, p=price, s=sup_used, h=zone_hi) if conflict and sup_used else None)

def _test140_load(t, day):
    intra, daily = fetch(t, "5m", "60d"), fetch(t, "1d", "2y")
    days5 = _group_days(intra, close_min(day))
    return t, days5, _prior_ctx(daily, day, days5), daily

def scan_test140(log_path, day=None, who="system", replay=False,
                 state_path=TEST140_STATE, max_attempts=4):
    """Silent shadow log of 15:00 trim triggers + MTF conflict flag.
    One per ticker/day, deduped, state-capped attempts, no pings."""
    day = day or datetime.datetime.now(ET).date()
    if market_status(day) == "holiday": return []
    if not replay:
        if day < TEST140_FORWARD_START: return []
        now = datetime.datetime.now(ET)
        if day == now.date() and now.hour*60+now.minute < 900: return []
        state = {}
        if state_path and os.path.exists(state_path):
            try: state = json.load(open(state_path))
            except Exception: state = {}
        if state.get("completed_day") == str(day): return []
        if state.get("attempt_day") == str(day) and state.get("attempts", 0) >= max_attempts:
            return []
    g = json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
    grades = {r["ticker"]: r["grade"] for r in g["daily_grades"]}
    try: earnings = json.load(open(f"{GOAL}/data/earnings_dates.json"))
    except Exception: earnings = {}
    universe = sorted(set(grades) | set(earnings) | {"QQQ"})
    data, failures = {}, []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in [ex.submit(_test140_load, t, day) for t in universe]:
            try:
                t, days5, ctx, daily = fut.result(); data[t] = (days5, ctx, daily)
            except Exception as e: failures.append(str(e)[:120])
    contango = None
    try:
        vix = {b["dt"].date(): b["c"] for b in fetch("^VIX", "1d", "1y")}
        vix3 = {b["dt"].date(): b["c"] for b in fetch("^VIX3M", "1d", "1y")}
        pr = [d for d in sorted(vix) if d < day]
        if pr and vix.get(pr[-1]) and vix3.get(pr[-1]):
            contango = vix[pr[-1]] < vix3[pr[-1]]
    except Exception as e: failures.append(f"vix {e}"[:120])
    def ret15(t):
        days5, ctx, _ = data.get(t, ({}, None, None)); bs = days5.get(day, [])
        dec = [b for b in bs if b["dt"].hour*60+b["dt"].minute <= 895]
        return dec[-1]["c"]/ctx["prev_close"]-1 if ctx and dec else None
    seen = {(r["day"], r["ticker"], r["scenario"]) for r in load_log(log_path)}
    new = []
    for t in universe:
        if t == "QQQ" or t not in data: continue
        days5, ctx, daily = data[t]; bs = days5.get(day, [])
        peers = PEERS.get(t, ["QQQ"])
        prets = [ret15(p) for p in peers]; prets = [x for x in prets if x is not None]
        basket_ret = statistics.mean(prets) if prets else None
        f = test140_event(t, day, bs, ctx, daily, basket_ret, contango)
        if not f or (str(day), t, TEST140_SCENARIO) in seen: continue
        rec = dict(day=str(day), scenario=TEST140_SCENARIO, ticker=t,
            grade=grades.get(t), trigger_time="15:00", price=f["price"],
            vwap=f["vwap"], who_prompted=who, prompt_origin=who,
            action=None, size=0.15, outcome=None,
            test140=dict(f, shadow=True, sleeve=0.15, cost_per_leg=0.0005,
                risk_outcome=dict(gate_minus_current_pp_close=None,
                    gate_minus_current_pp_plus1=None,
                    gate_minus_current_pp_plus5=None, gate_mode=None,
                    current_pp_plus5=None, gate_pp_plus5=None)),
            logged_at=datetime.datetime.now(ET).isoformat())
        append(log_path, rec); new.append(rec)
    if not replay and state_path:
        attempts = state.get("attempts", 0) + 1 if state.get("attempt_day") == str(day) else 1
        done = not failures or attempts >= max_attempts
        os.makedirs(os.path.dirname(state_path), exist_ok=True)
        json.dump(dict(attempt_day=str(day), attempts=attempts,
                       completed_day=str(day) if done else state.get("completed_day"),
                       failures=failures[:5], logged=len(new),
                       updated_at=datetime.datetime.now(ET).isoformat()),
                  open(state_path, "w"), indent=1)
    if failures: print(f"test140 fetch failures {len(failures)}: {failures[:3]}")
    return new

def _score_test140(r, now):
    """Gate vs current-trim pp at close/+1/+5 once mature. Shadow."""
    day = datetime.date.fromisoformat(r["day"]); f = r["test140"]
    ro = r["test140"]["risk_outcome"]
    if ro.get("gate_minus_current_pp_plus5") is not None: return False
    def completed(d):
        return d < now.date() or (d == now.date()
                                  and now.hour*60+now.minute >= close_min(d))
    if not completed(day): return False
    try:
        daily = fetch(r["ticker"], "1d", "1y")
        intra = fetch(r["ticker"], "5m", "60d")
    except Exception:
        return False
    bars = {b["dt"].date(): b for b in daily}
    fut = [d for d in sorted(bars) if d > day and completed(d)]
    if len(fut) < 5 or day not in bars: return False
    price, atr = f["price"], f["atr_pct"]/100
    exec_bars = [b for b in _group_days(intra, close_min(day)).get(day, [])
                 if b["dt"].hour*60+b["dt"].minute > 895]
    exec_price = exec_bars[0]["o"] if exec_bars else price
    targets = {"close": bars[day]["c"], "plus1": bars[fut[0]]["c"],
               "plus5": bars[fut[4]]["c"]}
    # gate trim: bounce/break within 5 sessions, else never
    trim_price, trim_day, mode = exec_price, day, "immediate"
    if f["conflict"]:
        trim_price, mode = None, "never"
        for b in exec_bars:
            if b["c"] >= price*(1+0.5*atr):
                trim_price, mode = b["c"], "bounce"; break
        if trim_price is None:
            for fd in fut[:5]:
                fb = bars[fd]; nxt = [d for d in sorted(bars) if d > fd]
                if fb["c"] >= price*(1+0.5*atr) and nxt:
                    trim_price, trim_day, mode = bars[nxt[0]]["o"], nxt[0], "bounce"; break
                if f.get("support_used") and fb["c"] < f["support_used"] and nxt:
                    trim_price, trim_day, mode = bars[nxt[0]]["o"], nxt[0], "break"; break
    for name, tgt in targets.items():
        hday = day if name == "close" else fut[0] if name == "plus1" else fut[4]
        cur = (0.15*(1-tgt/exec_price)-0.15*0.0005)*100
        gate = 0.0 if (trim_price is None or trim_day > hday) else \
            (0.15*(1-tgt/trim_price)-0.15*0.0005)*100
        ro[f"gate_minus_current_pp_{name}"] = round(gate-cur, 4)
        if name == "plus5":
            ro["current_pp_plus5"] = round(cur, 4); ro["gate_pp_plus5"] = round(gate, 4)
    ro["gate_mode"] = mode
    r["outcome"] = dict(ro)
    return True

def test140_report(log_path):
    recs = [r for r in load_log(log_path) if r.get("scenario") == TEST140_SCENARIO
            and r["day"] >= str(TEST140_FORWARD_START)]
    conf = [r for r in recs if r["test140"].get("conflict")]
    def agg(rs, key):
        xs = [r["test140"]["risk_outcome"][key] for r in rs
              if r["test140"]["risk_outcome"].get(key) is not None]
        if not xs: return dict(n=0)
        sx = sorted(xs)
        return dict(n=len(xs), mean_pp=round(statistics.mean(xs), 3),
            win_pct=round(sum(x > 0 for x in xs)/len(xs)*100, 1),
            p10_pp=round(sx[min(len(sx)-1, int(.10*len(sx)))], 3),
            worst_pp=round(min(xs), 3))
    out = dict(n_triggers=len(recs), n_conflict=len(conf),
        n_days=len(set(r["day"] for r in recs)),
        conflict_plus5=agg(conf, "gate_minus_current_pp_plus5"),
        all_plus5=agg(recs, "gate_minus_current_pp_plus5"),
        bars="forward >=30 triggers or 60 trading days (later), mean>0 "
             "vs current after costs, win>=55%, worst decile no worse, "
             "system-first>=80%; then Ani adoption. Not live.")
    print(json.dumps(out, indent=1)); return out


def scan(log_path, who="system"):
    if market_status(datetime.datetime.now(ET).date()) == "holiday":
        print("[]"); return []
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
    try: new += scan_test139(log_path, who=who)
    except Exception as e: print(f"test139 scan failed: {e}")
    try: new += scan_test140(log_path, who=who)
    except Exception as e: print(f"test140 scan failed: {e}")
    print(json.dumps(new, indent=1)); return new

def _score_test139(r, closes, qcloses, now):
    """Fill risk-adjusted outcomes incrementally as horizons mature.
    Trim-cash pp vs hold for the 15% sleeve, costs included; opportunity
    cost = benefit forgone when trim loses to holding; MAE/fade and
    false-positive (VWAP reclaim + close above exec) from intraday bars."""
    day = datetime.date.fromisoformat(r["day"]); ex = r["exec_price"]
    ro = r["test139"]["risk_outcome"]; changed = False
    def completed(d):
        return d < now.date() or (d == now.date()
                                  and now.hour*60+now.minute >= close_min(d))
    cl = closes(r["ticker"]); fut = [d for d in sorted(cl) if d > day and completed(d)]
    targets = {}
    if day in cl and completed(day): targets["close"] = cl[day]
    if len(fut) >= 1: targets["plus1"] = cl[fut[0]]
    if len(fut) >= 5: targets["plus5"] = cl[fut[4]]
    for name, tgt in targets.items():
        if ro.get(f"trim_cash_pp_{name}") is None:
            pp = (TEST139_SLEEVE*(1-tgt/ex)-TEST139_SLEEVE*TEST139_COST)*100
            ro[f"trim_cash_pp_{name}"] = round(pp, 4)
            ro[f"hold_ret_pct_{name}"] = round((tgt/ex-1)*100, 3)
            if name in ("close", "plus5"):
                ro[f"opportunity_cost_pp_{name}"] = round(max(0.0, -pp), 4)
            changed = True
    if ro.get("mae_pct") is None and completed(day):
        try:
            bs = _group_days(fetch(r["ticker"], "5m", "60d"), close_min(day)).get(day, [])
            after = bs[3:]
            if after:
                ro["mae_pct"] = round((max(b["h"] for b in after)/ex-1)*100, 2)
                ro["fade_pct"] = round((min(b["l"] for b in after)/ex-1)*100, 2)
                ro["false_positive"] = bool(any(b["c"] > b["vwap"] for b in after)
                                            and bs[-1]["c"] > ex)
                changed = True
        except Exception: pass
    if r.get("ml_features"):
        of = r["ml_features"]["outcome_fields"]
        of["plus1"] = ro.get("trim_cash_pp_plus1"); of["plus5"] = ro.get("trim_cash_pp_plus5")
        q = qcloses(); qfut = [d for d in sorted(q) if d > day and completed(d)]
        if day in q and len(qfut) >= 5:
            of["qqq_plus1"] = round(q[qfut[0]]/q[day]-1, 4)
            of["qqq_plus5"] = round(q[qfut[4]]/q[day]-1, 4)
    if ro.get("trim_cash_pp_plus5") is not None and not r.get("outcome"):
        r["outcome"] = dict(ro); changed = True
    return changed


def score(log_path):
    """Fill +1/+5 session outcomes vs hold/QQQ for unscored records."""
    recs = load_log(log_path); changed = 0
    cache = {}
    def closes(t):
        if t not in cache:
            cache[t] = {b["dt"].date(): b["c"] for b in fetch(t, "1d", "1y")}
        return cache[t]
    now = datetime.datetime.now(ET)
    for r in recs:
        if r.get("scenario") == TEST140_SCENARIO:
            if _score_test140(r, now): changed += 1
            continue
        if r.get("scenario") == TEST139_SCENARIO:
            if _score_test139(r, closes, lambda: closes("QQQ"), now): changed += 1
            continue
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
    # Test #139: broader variant fires without volume; primary separated
    tbase = datetime.datetime(2026, 12, 22, 9, 30, tzinfo=ET)
    tbs = []
    for i, (o, h, l, c) in enumerate([(102, 103, 101, 102.5), (102.5, 102.6, 100.5, 101),
                                      (101, 101.2, 99.8, 100), (99.9, 100.2, 99.5, 100)]):
        tbs.append(dict(dt=tbase+datetime.timedelta(minutes=5*i), o=o, h=h, l=l, c=c, v=1000))
    cum = vol = 0
    for b in tbs:
        cum += (b["h"]+b["l"]+b["c"])/3*b["v"]; vol += b["v"]
        b["vwap"] = cum/vol; b["ext"] = b["c"]/b["vwap"]-1; b["cumvol"] = vol
    tctx = dict(prev_close=101, ema21=102.5, hi20=104, lo20=90, atr14=4.04)
    ev = test139_event("IREN", tbase.date(), tbs, tctx, -0.01, True, 1.41)
    assert ev and ev["primary_strict_match"] is False, ev
    ev2 = test139_event("IREN", tbase.date(), tbs, tctx, -0.01, True, 1.6)
    assert ev2 and ev2["primary_strict_match"] is True
    assert test139_event("IREN", tbase.date(), tbs, tctx, 0.01, True, 1.41) is None
    assert test139_event("IREN", tbase.date(), tbs, tctx, -0.01, False, 1.41) is None
    # Test #140: conflict gate fires at weekly support, not far above it
    dbase = datetime.date(2026, 12, 22)
    daily140 = []
    for i in range(400):
        d = dbase - datetime.timedelta(days=400-i)
        daily140.append(dict(dt=datetime.datetime(d.year, d.month, d.day, tzinfo=ET),
                             o=100, h=101, l=95, c=100, v=1000))
    bs140 = []
    for i in range(66):
        c = 100 - i*0.05
        bs140.append(dict(dt=datetime.datetime(2026, 12, 22, 9, 30, tzinfo=ET)
                          + datetime.timedelta(minutes=5*i),
                          o=c, h=c+0.2, l=c-0.2, c=c, v=1000, vwap=c+0.5))
    ctx140 = dict(prev_close=100, prev_low=98, ema21=102, atr14=4.0)
    ev140 = test140_event("IREN", dbase, bs140, ctx140, daily140, -0.01, True)
    assert ev140 and ev140["conflict"] is True, ev140
    assert ev140["decision"] == "hold_trim_bounce" and "Hold" in ev140["alert_wording"]
    daily_far = [dict(b, l=80) for b in daily140]
    ev140b = test140_event("IREN", dbase, bs140, ctx140, daily_far, -0.01, True)
    assert ev140b and ev140b["conflict"] is False and ev140b["decision"] == "trim_now"
    assert market_status(datetime.date(2026, 12, 25)) == "holiday"
    assert market_status(datetime.date(2026, 12, 24)) == "early_close"
    assert close_min(datetime.date(2026, 12, 24)) == 780
    print("self-test PASS", got, "features", len(f), "test139+140 ok")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default=DEFAULT_LOG)
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--manual", nargs=2, metavar=("SCENARIO", "TICKER"))
    ap.add_argument("--replay-test139", metavar="YYYY-MM-DD",
                    help="replay broader variant for a past date into --log (use a temp log)")
    ap.add_argument("--test139-report", action="store_true")
    ap.add_argument("--replay-test140", metavar="YYYY-MM-DD",
                    help="replay MTF conflict gate for a past date into --log (temp log)")
    ap.add_argument("--test140-report", action="store_true")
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
    elif a.replay_test139:
        recs = scan_test139(a.log, day=datetime.date.fromisoformat(a.replay_test139),
                            who=a.who, replay=True)
        print(json.dumps(recs, indent=1))
    elif a.test139_report: test139_report(a.log)
    elif a.replay_test140:
        recs = scan_test140(a.log, day=datetime.date.fromisoformat(a.replay_test140),
                            who=a.who, replay=True)
        print(json.dumps(recs, indent=1))
    elif a.test140_report: test140_report(a.log)
    elif a.score: score(a.log)
    else: scan(a.log, a.who)
