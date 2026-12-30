#!/usr/bin/env python3
"""Build support/resistance zones + trendlines for the full Desk gate
pool (the 94-name repo grades panel), plus QQQ and CLS. Universe extended
2026-11-12 under the final-engine pre-run audit (item A) from the original
23 tickers (IREN, QQQ + the 21 watchlist-alert names); the construction is
unchanged. Ani's holdings are charted nightly and referenced by the
notes' zone-based logic; the watchlist hook keeps its own 21-ticker
list, so non-watchlist names never fire Alert 2.

Ani's doctrine (2026-11-09): EMAs are lagging — they act as dynamic
support/resistance in the direction of the trend, NOT as entry points.
Entry points come from support/resistance ZONES and TRENDLINES. This file
feeds hooks/scripts/watchlist-opportunity-alerts.sh (Alert 2): the hook fires
when a ticker ENTERS a zone or CROSSES a trendline, never on an EMA reclaim.

Method (deterministic, from Yahoo daily bars):
- Swing points: fractal pivots, 5 bars each side, on daily highs (resistance
  candidates) and daily lows (support candidates). Daily zones are built
  from the FULL available daily history for every ticker (Ani's decision
  2026-11-23; before that the daily zones used a ~1 year window, which the
  2026-11-18 audit found wanting — see the weekly/monthly note below).
- Zones: swing extremes clustered into bands — extremes within 0.5 x ATR(14)
  of a cluster seed join that cluster. A zone is [lo, hi] of its members.
  Keeps the nearest 3 support zones below the last close and
  the nearest 3 resistance zones above it (plus any zone the last close sits
  inside, flagged as inside_zone).
- Touch counting (FIXED 2026-12-07 — the 2026-12-07 touch audit found the
  old count, "number of fractal swing pivots in the cluster", badly
  understated how often price actually visited a level: a band price
  grinds through in a trending move forms NO 5-bar fractal pivot, and a
  dip on a recovery slope — IREN's 2026-11-30 low of 13.53, five sessions
  after the 11.34 bottom — is never a pivot either; the live file carried
  IREN's 13.56 shelf as "1 touch, last 2022-03-07" when price had traded
  there in 7 distinct episodes, most recently 2026-12-04): touches are now
  EPISODES counted from the bars themselves — a run of bars whose low
  (support) or high (resistance) enters the zone band widened by
  0.25 x ATR(14) on each side, runs separated by >= 10 consecutive
  sessions entirely outside the widened band counting as new episodes;
  last_touch = the last in-band bar of the most recent episode. Recounts
  for every timeframe use the full daily bars (a weekly/monthly zone is a
  price band; daily bars are the finest record of visits to it). A
  single-extreme cluster no longer emits a zero-width point zone: it is
  widened to the extreme +/- 0.25 x ATR(14) — half the cluster width, the
  scale at which the construction itself treats prices as the same level.
  See files/zone-touch-audit-2026-12-07.md.
- Weekly / monthly zones (added 2026-11-19): the SAME construction run on
  weekly and monthly bars resampled from the ticker's FULL available daily
  history (Yahoo period1=0&period2=now — range=max silently returns weekly
  bars and is NOT used) — 5-bar fractal swing pivots on the resampled
  bars, extremes clustered within 0.5 x ATR(14) of that timeframe. Stored
  additively as zones_weekly / zones_monthly ({support, resistance, inside}
  lists in the same {lo, hi, touches, last_touch} shape); the daily fields
  above are unchanged. The 2026-11-18 level audit found the 1y daily window
  produces NO IREN support zones in a fast fall, while longer windows do —
  these fields give the longer-timeframe zones a stated home.
- Pivots: classic floor pivots (P, S1, R1, S2, R2) from the last completed
  day and the last completed week. (Fixed 2026-11-19: pivots_week previously
  aggregated the CURRENT partial week and, via floor_pivots using only the
  last bar, came out as an exact copy of pivots_day. It now aggregates the
  last COMPLETED week's bars — high = week high, low = week low, close =
  that week's last close.)
- Trendlines: descending resistance through the last two MAJOR swing highs
  (major = separated by >= 20 sessions, second lower than first); ascending
  support through the last two major swing lows (second higher than first).
  Stored as two anchor (date, price) points + value as of the last bar, so
  the hook can extrapolate today's value by calendar days.
- Trendline status (added 2026-11-09, Ani: the drawn lines "dont look the
  best" — and they feed decisions, so this is correctness, not cosmetics):
  a line is BROKEN once any DAILY CLOSE after its second anchor has crossed
  it (close above a descending line; close below an ascending line); the
  first such date is stored as break_date, otherwise status = active.
  Also stored: touches = sessions after the second anchor (up to any break)
  where the high (descending) / low (ascending) came within 0.25 x ATR(14)
  of the line without a closing break — how often the line was tested and
  respected. Informational only. Consumers (hook triggers, notes' Buy
  conditions, ensemble leg) use ACTIVE lines only.
- Context only (never a trigger): 21 EMA (daily), and weekly direction
  (last weekly close vs weekly 21 EMA + 4-week slope).

- Targets (added 2026-12-06): each entry carries a "targets" list —
  Ani's recorded sell targets for that name (RECORDED_TARGETS in this
  builder; IREN [21.00], his first sell target set 2026-11-17). Empty
  when Ani has recorded none. Never derived from market data.

- VIX context entry (added 2026-12-06, Ani: "Add VIX zones as
  context"): the universe also carries a "VIX" entry (fetched from
  ^VIX), built with the SAME zone construction as every stock, so
  files/vix_context.py can frame the volatility backdrop (nearest
  zones, touch quality, distance) for the decision reads. CONTEXT
  ONLY — Ani's standing doctrine: VIX is a context/timing layer,
  never a standalone trigger, and EMAs are never decision levels.
  The VIX entry is not a stock: it is not graded, not in the
  risk-transfer RS universe, not a dashboard ticker, and no per-stock
  consumer may treat it as one. It changes no trigger, no gate and
  no brake mechanic (the risk-transfer brake still trips on a VIX
  close >= 30 and releases below 30, exactly as before).

Output: files/zones_trendlines.json, written atomically. Exit non-zero and
write nothing if more than half the universe fails to fetch.
Refreshed daily by the grades-snapshot-refresh am/pm crons (step 3).
"""

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = os.path.dirname(HERE)  # .../files/
# Output path override (2026-12-07) so a fixed builder can be rebuilt into
# a CANDIDATE file for review without touching the live zones file:
#   ZONES_TRENDLINES_OUT=.../zones_trendlines_candidate.json python build_zones_trendlines.py
OUT = os.environ.get("ZONES_TRENDLINES_OUT",
                     os.path.join(FILES, "zones_trendlines.json"))

def _universe():
    """Gate pool = the Desk panel's names, plus QQQ (index context) and
    CLS (carried from the original universe). Falls back to the original
    23-ticker list if the panel file is unreadable."""
    panel_path = os.path.join(FILES, "repo-grade-ingestion", "incoming",
                              "repo_panel_panel.json")
    # Zones-only coverage extras (added 2026-11-27 by the daily
    # system-improvement run): held names that are NOT in the graded
    # panel — ASTS (underlying of Ani's short Jan-2029 $20 puts),
    # IRE (the 2x IREN ETF Ani holds 45,600 sh of) and AVAV (1 sh held
    # in Individual — added 2026-11-29 by the daily system-improvement
    # run after AVAV was found missing from current-holdings.json and
    # every holdings-driven coverage list built from it). Zones
    # coverage only; this does NOT add them to the graded universe or
    # any forward test.
    held_coverage = {"ASTS", "IRE", "AVAV", "DRAM"}
    # Zones-only watchlist extras (added 2026-11-28 by the daily
    # system-improvement run, per the backlog decision on Ani's HPQ
    # question): HPQ jumped +11.5% on its Nov 25, 2026 earnings print
    # while entirely uncovered. Zones coverage only — HPQ is NOT added
    # to the graded universe (fixed forward-test universe) and is not a
    # builders/chips/memory name, so it can never enter the #72 baskets.
    # SMH joined the board 2026-12-17 (Ani: "same for smh") with
    # look-through grading in the snapshot builder; zones coverage
    # here, graded entry appended by files/lookthrough_grades.py.
    # VOO/SCHG/QUAL/MOAT/DGRO/AVUV joined later that day (Ani: "add
    # any other quality long term etfs"), same zones-only coverage.
    watchlist_coverage = {"HPQ", "SMH", "VOO", "SCHG", "QUAL",
                          "MOAT", "DGRO", "AVUV"}
    # Zones-only dashboard coverage extras (added 2026-12-06): the 22
    # tickers Ani's stock dashboard serves that are NOT in the graded
    # panel (defensive / value / energy / ETF names — SPY, VIXY, SCHD,
    # XLE and large-cap staples). Their dashboard charts were falling
    # back to locally computed zones, which Ani's accuracy standard
    # does not accept as verified; they now get the SAME file-built
    # construction as every other name. Zones coverage only — this
    # does NOT add them to the graded universe or any forward test.
    dashboard_coverage = {"VIXY", "SPY", "SCHD", "PG", "LLY", "NEE",
                          "GE", "COST", "XLE", "HD", "LIN", "CAT",
                          "XOM", "COP", "EOG", "UNH", "WMT", "KO",
                          "CVX", "JNJ", "SLB", "JPM"}
    # Context-only coverage (added 2026-12-06, Ani: "Add VIX zones as
    # context"): the VIX entry exists so files/vix_context.py can frame
    # the volatility backdrop for the decision reads. It is NOT a stock
    # — never graded, never in the risk-transfer RS universe, never a
    # dashboard ticker, and no per-stock consumer may treat it as one.
    # Fetched from ^VIX via FETCH_SYMBOLS below.
    context_coverage = {"VIX"}
    # Graded-universe joins after the panel file's 2026-11-11 snapshot:
    # AMZN/NFLX joined the live graded universe 2026-12-04, but the
    # panel names list predates them (AMZN happened to be in it, NFLX
    # was not), so NFLX had grades with no zones/levels at all
    # (audit 2026-12-16). Zones coverage only, same as above.
    graded_join_coverage = {"AMZN", "NFLX"}
    try:
        with open(panel_path) as f:
            names = json.load(f)["names"]
        return sorted(set(names) | {"QQQ", "CLS"} | held_coverage
                      | watchlist_coverage | dashboard_coverage
                      | context_coverage | graded_join_coverage)
    except Exception:  # noqa: BLE001 - fall back to the original universe
        return ["IREN", "QQQ",
                "CRWV", "NBIS", "APLD", "CIFR", "WULF", "CORZ", "NVDA",
                "MSFT", "MU", "WDC", "STX", "SNDK", "AMD", "AVGO", "PLTR",
                "AAPL", "ETN", "CRDO", "COHR", "ANET", "CLS", "VIX"]


# Yahoo fetch symbols for entries whose zones-file key is not itself a
# Yahoo symbol. "VIX" is keyed plainly in zones_trendlines.json (so
# consumers read one obvious name) but fetched as the ^VIX index.
FETCH_SYMBOLS = {"VIX": "^VIX"}


TICKERS = _universe()

# Ani's recorded per-ticker sell targets (added 2026-12-06), emitted as
# the "targets" field of each ticker's entry (empty list when none is
# recorded). IREN $21.00 is Ani's first sell target (set 2026-11-17).
# Record a target here ONLY when Ani states one — never derive one
# from zones, pivots or analyst data.
RECORDED_TARGETS = {"IREN": [21.00]}

PIVOT_WINDOW = 5          # bars each side for a fractal swing point
CLUSTER_ATR_FRAC = 0.5    # cluster width as a fraction of ATR(14)
MAJOR_GAP = 20            # min sessions between "major" swing points
KEEP_ZONES = 3            # nearest zones kept per side
EPISODE_SEP = 10          # sessions outside the band that separate touch episodes
EPISODE_TOL_FRAC = 0.25   # touch-recount band widening / point-zone half-width, x ATR(14)


def _fetch_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.load(resp)
    res = data["chart"]["result"][0]
    ts = res["timestamp"]
    q = res["indicators"]["quote"][0]
    bars = []
    for i in range(len(ts)):
        if q["close"][i] is None:
            continue
        bars.append({
            "date": datetime.fromtimestamp(ts[i], tz=timezone.utc).date().isoformat(),
            "open": q["open"][i], "high": q["high"][i],
            "low": q["low"][i], "close": q["close"][i],
            "volume": q["volume"][i] or 0,
        })
    return bars


def _yahoo_symbol(ticker):
    """Yahoo chart symbol for a zones-file key (see FETCH_SYMBOLS),
    URL-quoted (^VIX -> %5EVIX; plain tickers pass through unchanged)."""
    return urllib.parse.quote(FETCH_SYMBOLS.get(ticker, ticker), safe="")


def fetch_bars(ticker, range_="1y"):
    return _fetch_url(f"https://query1.finance.yahoo.com/v8/finance/chart/"
                      f"{_yahoo_symbol(ticker)}?range={range_}&interval=1d")


def fetch_bars_long(ticker):
    """Full available DAILY history (listing to today). Uses the
    period1/period2 form on purpose: Yahoo's range=max silently returns
    WEEKLY bars (verified 2026-11-19 — IREN range=max gave 263 bars at
    7-day spacing, vs 1,254 true daily bars over 5y), which would corrupt
    a construction that expects daily bars."""
    now = int(datetime.now(timezone.utc).timestamp())
    return _fetch_url(f"https://query1.finance.yahoo.com/v8/finance/chart/"
                      f"{_yahoo_symbol(ticker)}?period1=0&period2={now}&interval=1d")


def atr14(bars):
    trs = []
    for i in range(1, len(bars)):
        h, l, pc = bars[i]["high"], bars[i]["low"], bars[i - 1]["close"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    if len(trs) < 14:
        return None
    return sum(trs[-14:]) / 14.0


def swing_points(bars):
    """Fractal swing highs/lows: list of (index, price, date) each side."""
    highs, lows = [], []
    n = len(bars)
    for i in range(PIVOT_WINDOW, n - PIVOT_WINDOW):
        h, l = bars[i]["high"], bars[i]["low"]
        if all(h >= bars[j]["high"] for j in range(i - PIVOT_WINDOW, i + PIVOT_WINDOW + 1)):
            highs.append((i, h, bars[i]["date"]))
        if all(l <= bars[j]["low"] for j in range(i - PIVOT_WINDOW, i + PIVOT_WINDOW + 1)):
            lows.append((i, l, bars[i]["date"]))
    return highs, lows


def cluster(points, width):
    """Group sorted point prices into clusters within `width` of the seed.
    Returns raw clusters ({lo, hi, members}); touch counting happens in
    finalize_zone() — since 2026-12-07 touches are episodes counted from
    the bars, NOT the number of member pivots (see module docstring)."""
    clusters = []
    for idx, price, date in points:
        placed = False
        for c in clusters:
            if abs(price - c["seed"]) <= width:
                c["members"].append((price, date))
                c["lo"] = min(c["lo"], price)
                c["hi"] = max(c["hi"], price)
                placed = True
                break
        if not placed:
            clusters.append({"seed": price, "members": [(price, date)],
                             "lo": price, "hi": price})
    return clusters


def episode_touches(bars, lo, hi, tol, field):
    """Episode-based touch count for a band: a run of bars whose `field`
    value ('low' for support, 'high' for resistance) enters [lo-tol,
    hi+tol]; runs separated by >= EPISODE_SEP consecutive sessions
    entirely outside the widened band count as new episodes. Returns
    (episode_count, date of the last in-band bar of the last episode)."""
    count, last, away = 0, None, EPISODE_SEP
    for b in bars:
        v = b[field]
        if lo - tol <= v <= hi + tol:
            if away >= EPISODE_SEP:
                count += 1
            away = 0
            last = b["date"]
        else:
            away += 1
    return count, last


def finalize_zone(c, atr, recount_bars, tol, field):
    """Turn a raw cluster into a stored zone: a single-extreme cluster
    gets an honest width (extreme +/- EPISODE_TOL_FRAC x ATR — half the
    cluster width) instead of a zero-width point, and touches/last_touch
    come from the episode recount over `recount_bars`."""
    lo, hi = c["lo"], c["hi"]
    if lo == hi:
        half = EPISODE_TOL_FRAC * atr
        lo, hi = lo - half, hi + half
    touches, last = episode_touches(recount_bars, lo, hi, tol, field)
    if last is None:  # recount bars never entered the band: keep provenance
        touches = len(c["members"])
        last = max(d for _, d in c["members"])
    # A ceiling's top never sits above the highest price ever traded
    # (Ani, 2026-12-30: PLTR drew $214.74 over a $212.94 all-time high).
    # The width above is drawing room, not a price anyone paid, so it is
    # cut back after the visits are counted: same zones, same counts, only
    # the top moves. Floors are NOT cut: a floor's low edge is the line
    # risk_transfer calls a break, so moving it would change a rule.
    if field == "high":
        hi = min(hi, max(b["high"] for b in recount_bars))
    return {"lo": round(lo, 2), "hi": round(hi, 2),
            "touches": touches, "last_touch": last}


def major_points(points):
    """Keep swing points separated by >= MAJOR_GAP sessions (greedy, newest)."""
    kept = []
    for idx, price, date in reversed(points):
        if not kept or kept[-1][0] - idx >= MAJOR_GAP:
            kept.append((idx, price, date))
    return list(reversed(kept))


def trendline(p1, p2):
    """Line through two (index, price, date) anchors; value at p2's date."""
    from datetime import date as _date
    d1 = _date.fromisoformat(p1[2])
    d2 = _date.fromisoformat(p2[2])
    days = (d2 - d1).days or 1
    slope = (p2[1] - p1[1]) / days
    return {"p1": [p1[2], round(p1[1], 2)], "p2": [p2[2], round(p2[1], 2)],
            "slope_per_day": round(slope, 4),
            "value_asof": round(p2[1], 2), "asof": p2[2]}


def trendline_status(bars, p2_idx, p2_date, p2_price, slope_per_day, kind, atr):
    """Active/broken status for a trendline, from daily closes AFTER the
    second anchor bar. Descending: broken by a close ABOVE the line.
    Ascending: broken by a close BELOW the line. Uses the same calendar-day
    extrapolation as trendline()/the hook, and the stored (rounded) slope,
    so the status matches the values consumers compute.
    Returns (status, break_date, touches): touches counts sessions (before
    any break) where the high (descending) / low (ascending) came within
    0.25 x ATR of the line without that session closing through it."""
    from datetime import date as _date
    d2 = _date.fromisoformat(p2_date)
    tol = 0.25 * atr
    touches = 0
    for b in bars[p2_idx + 1:]:
        d = _date.fromisoformat(b["date"])
        line = p2_price + slope_per_day * (d - d2).days
        if kind == "descending":
            if b["close"] > line:
                return "broken", b["date"], touches
            if abs(b["high"] - line) <= tol:
                touches += 1
        else:  # ascending
            if b["close"] < line:
                return "broken", b["date"], touches
            if abs(b["low"] - line) <= tol:
                touches += 1
    return "active", None, touches


def floor_pivots(bars):
    if not bars:
        return None
    b = bars[-1]
    p = (b["high"] + b["low"] + b["close"]) / 3.0
    return {"p": round(p, 2), "r1": round(2 * p - b["low"], 2),
            "s1": round(2 * p - b["high"], 2),
            "r2": round(p + (b["high"] - b["low"]), 2),
            "s2": round(p - (b["high"] - b["low"]), 2),
            "date": b["date"]}


def resample_bars(bars, period):
    """Aggregate daily bars into weekly ('W', ISO week) or monthly ('M',
    calendar month) bars. open = first, high = max, low = min, close = last,
    date = the period's last trading day (so zone last_touch dates read as
    the week/month the swing printed in)."""
    groups, order = {}, []
    for b in bars:
        dt = datetime.fromisoformat(b["date"])
        if period == "W":
            iso = dt.isocalendar()
            key = (iso[0], iso[1])
        else:
            key = (dt.year, dt.month)
        g = groups.get(key)
        if g is None:
            g = groups[key] = {"date": b["date"], "open": b["open"],
                               "high": b["high"], "low": b["low"],
                               "close": b["close"], "volume": 0}
            order.append(key)
        g["high"] = max(g["high"], b["high"])
        g["low"] = min(g["low"], b["low"])
        g["close"] = b["close"]
        g["date"] = b["date"]
        g["volume"] += b["volume"]
    return [groups[k] for k in order]


def build_zones(tf_bars, last_close, recount_bars=None, recount_atr=None):
    """The standard zone construction on one timeframe's bars: fractal
    swing pivots, extremes clustered within 0.5 x that timeframe's ATR(14),
    nearest KEEP_ZONES support zones below / resistance zones above the
    reference close, plus any zone the close sits inside. Touch counts are
    episode recounts over `recount_bars` (default: the timeframe's own
    bars) with the recount tolerance taken from `recount_atr` (default:
    the timeframe's ATR) — build_ticker passes the full daily bars for
    every timeframe, so a zone's touches mean the same thing everywhere:
    distinct visits by price to the band."""
    empty = {"support": [], "resistance": [], "inside": []}
    atr = atr14(tf_bars)
    if atr is None or len(tf_bars) < 2 * PIVOT_WINDOW + 1:
        return empty
    if recount_bars is None:
        recount_bars = tf_bars
    if recount_atr is None:
        recount_atr = atr
    tol = EPISODE_TOL_FRAC * recount_atr
    highs, lows = swing_points(tf_bars)
    width = CLUSTER_ATR_FRAC * atr
    sup_zones = [finalize_zone(c, atr, recount_bars, tol, "low")
                 for c in cluster(lows, width)]
    res_zones = [finalize_zone(c, atr, recount_bars, tol, "high")
                 for c in cluster(highs, width)]
    support = sorted([z for z in sup_zones if z["hi"] < last_close],
                     key=lambda z: z["hi"], reverse=True)[:KEEP_ZONES]
    resistance = sorted([z for z in res_zones if z["lo"] > last_close],
                        key=lambda z: z["lo"])[:KEEP_ZONES]
    inside = [z for z in sup_zones + res_zones
              if z["lo"] <= last_close <= z["hi"]]
    return {"support": support, "resistance": resistance, "inside": inside}


def last_completed_week_pivots(bars):
    """Classic floor pivots from the last COMPLETED week: the most recent
    ISO week strictly before the week containing the last bar, aggregated
    as one bar (high = week high, low = week low, close = week's last
    close, date = week's last trading day)."""
    weeks, order = {}, []
    for b in bars:
        key = datetime.fromisoformat(b["date"]).isocalendar()[:2]
        if key not in weeks:
            weeks[key] = []
            order.append(key)
        weeks[key].append(b)
    if len(order) < 2:
        return None
    wb = weeks[order[-2]]
    agg = {"high": max(b["high"] for b in wb),
           "low": min(b["low"] for b in wb),
           "close": wb[-1]["close"], "date": wb[-1]["date"]}
    return floor_pivots([agg])


def weekly_context(bars):
    """Weekly closes (ISO week, last close), weekly 21 EMA, 4-week slope."""
    weeks = {}
    for b in bars:
        y, w, _ = datetime.fromisoformat(b["date"]).isocalendar()
        weeks[(y, w)] = b["close"]
    closes = list(weeks.values())
    if len(closes) < 22:
        return {"direction": "unknown", "weekly_ema21": None, "slope_4w_pct": None}
    k = 2 / 22.0
    ema = closes[0]
    for v in closes[1:]:
        ema = v * k + ema * (1 - k)
    last = closes[-1]
    slope = (last - closes[-5]) / closes[-5] * 100 if len(closes) >= 5 else 0.0
    if last > ema and slope > 0:
        direction = "up"
    elif last < ema and slope < 0:
        direction = "down"
    else:
        direction = "mixed"
    return {"direction": direction, "weekly_ema21": round(ema, 2),
            "slope_4w_pct": round(slope, 2)}


def build_ticker(ticker):
    bars = fetch_bars(ticker)
    if len(bars) < 60:
        raise ValueError(f"only {len(bars)} bars")
    closes = [b["close"] for b in bars]
    last = closes[-1]
    atr = atr14(bars)
    if atr is None:
        raise ValueError("no ATR")
    k = 2 / 22.0
    ema21 = closes[0]
    for v in closes[1:]:
        ema21 = v * k + ema21 * (1 - k)

    highs, lows = swing_points(bars)

    # Full available daily history. Daily zones are built from it too
    # (Ani's decision 2026-11-23, applied to ALL tickers): the 1y window
    # produced NO IREN support zones in a fast fall while the full-history
    # construction carries them (the 2026-11-18 audit finding). ATR(14)
    # uses only the trailing 14 bars, so the longer window changes only
    # which swing extremes are available to cluster, not the band width.
    try:
        long_bars = fetch_bars_long(ticker)
    except Exception:  # noqa: BLE001 - fall back to the 1y bars
        long_bars = bars
    if len(long_bars) < len(bars):
        long_bars = bars
    # Touch recounts for ALL timeframes run over the full daily bars with
    # the daily ATR tolerance (2026-12-07 fix): a zone is a price band,
    # and the daily bars are the finest record of visits to it.
    daily_atr = atr14(long_bars) or atr
    daily_zones = build_zones(long_bars, last, long_bars, daily_atr)
    support = daily_zones["support"]
    resistance = daily_zones["resistance"]
    inside = daily_zones["inside"]

    # Weekly / monthly zones from the same full history, resampled.
    zones_weekly = build_zones(resample_bars(long_bars, "W"), last,
                               long_bars, daily_atr)
    zones_monthly = build_zones(resample_bars(long_bars, "M"), last,
                                long_bars, daily_atr)

    # Trendlines from major swing points, annotated active/broken
    mh = major_points(highs)
    ml = major_points(lows)
    descending = None
    if len(mh) >= 2 and mh[-1][1] < mh[-2][1]:
        descending = trendline(mh[-2], mh[-1])
        st, bd, tc = trendline_status(bars, mh[-1][0], mh[-1][2], mh[-1][1],
                                      descending["slope_per_day"],
                                      "descending", atr)
        descending["status"] = st
        descending["break_date"] = bd
        descending["touches"] = tc
    ascending = None
    if len(ml) >= 2 and ml[-1][1] > ml[-2][1]:
        ascending = trendline(ml[-2], ml[-1])
        st, bd, tc = trendline_status(bars, ml[-1][0], ml[-1][2], ml[-1][1],
                                      ascending["slope_per_day"],
                                      "ascending", atr)
        ascending["status"] = st
        ascending["break_date"] = bd
        ascending["touches"] = tc

    # Weekly pivots from the last COMPLETED week (aggregated week bar —
    # before 2026-11-19 this took the current partial week and, because
    # floor_pivots reads only the last bar, duplicated pivots_day exactly)
    weekly_piv = last_completed_week_pivots(bars)

    return {
        "as_of": bars[-1]["date"],
        "targets": list(RECORDED_TARGETS.get(ticker, [])),
        "last_close": round(last, 2),
        "atr14": round(atr, 2),
        "ema21": round(ema21, 2),
        "ema21_side": "above" if last > ema21 else "below",
        "support_zones": support,
        "resistance_zones": resistance,
        "inside_zone": inside,
        "zones_weekly": zones_weekly,
        "zones_monthly": zones_monthly,
        "pivots_day": floor_pivots([bars[-1]]),
        "pivots_week": weekly_piv,
        "trendlines": {"descending": descending, "ascending": ascending},
        "weekly": weekly_context(bars),
    }


def _support_side(entry):
    """Support-side zones of a zones entry: support + inside (the same
    set risk_transfer.support_zones judges breaks against)."""
    if not entry:
        return []
    return list(entry.get("support_zones", [])) + list(entry.get("inside_zone", []))


def attach_prior_support_zones(new_tickers, existing_doc, prior_snapshot_doc=None):
    """Emit prior_support_zones per ticker (2026-12-29 dashboard trim-gate
    fix): the PRIOR session's support-side zones, so the dashboard strip
    can judge today's close against zones that existed before it — zones
    rebuilt from the same close relabel broken support as resistance, so
    TRIM_ON_CONFIRMED_CLOSE could never fire (0/132 tickers carried the
    field). Rules, mirroring risk_transfer's prior-zones snapshot:
    - existing file from an earlier session: its support+inside zones
      become prior (snapshot before rebuild);
    - same-session rerun: keep the prior zones already on file — never
      overwrite prior with today's rebuilt zones;
    - same-session file with no prior field yet (first seed): seed from
      the risk-transfer prior snapshot when it predates today, else from
      the existing file's own support+inside (judged against the same
      close it was built from, it cannot fire — support hi < close and
      inside lo <= close — and becomes the true prior next session).
    Also stamps prior_zones_as_of for provenance. Mutates new_tickers."""
    existing = (existing_doc or {}).get("tickers", {})
    snapshot = (prior_snapshot_doc or {}).get("tickers", {})
    snapshot_as_of = str((prior_snapshot_doc or {}).get("as_of", ""))
    for ticker, entry in new_tickers.items():
        as_of = str(entry.get("as_of", ""))
        old = existing.get(ticker)
        prior, prior_as_of = [], None
        if old and str(old.get("as_of", "")) < as_of:
            prior, prior_as_of = _support_side(old), old.get("as_of")
        elif old and old.get("prior_support_zones"):
            prior = list(old["prior_support_zones"])
            prior_as_of = old.get("prior_zones_as_of")
        elif snapshot_as_of and snapshot_as_of < as_of and ticker in snapshot:
            prior, prior_as_of = _support_side(snapshot[ticker]), snapshot_as_of
        elif old:
            prior, prior_as_of = _support_side(old), old.get("as_of")
        entry["prior_support_zones"] = prior
        entry["prior_zones_as_of"] = prior_as_of
    return new_tickers


def _load_json_or_none(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:  # noqa: BLE001 - missing/corrupt prior file seeds empty
        return None


def main():
    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": ("Yahoo daily bars (full available history for the daily "
                   "zones — Ani's decision 2026-11-23; trendlines, pivots, "
                   "EMA and weekly context still read the trailing 1y), "
                   "fractal swing pivots (5-bar), "
                   "zones = swing extremes clustered within 0.5x ATR(14); "
                   "touches = EPISODE recounts over the full daily bars "
                   "(band widened 0.25x ATR(14); episodes separated by "
                   ">=10 sessions outside the band; last_touch = last "
                   "in-band bar of the latest episode) — fixed 2026-12-07, "
                   "previously the raw count of clustered swing pivots, "
                   "which understated visits (see "
                   "files/zone-touch-audit-2026-12-07.md); single-extreme "
                   "zones are widened to the extreme +/- 0.25x ATR(14) "
                   "instead of emitting a zero-width point; "
                   "zones_weekly / zones_monthly = the same construction on "
                   "weekly / monthly bars resampled from full available "
                   "daily history (period1/period2), clustered within 0.5x that "
                   "timeframe's ATR(14); pivots_week = classic floor pivots "
                   "from the last COMPLETED week (fixed 2026-11-19 — it "
                   "previously duplicated pivots_day); "
                   "trendlines through the last two major swing points "
                   "(>=20 sessions apart), each annotated status "
                   "active/broken (broken = a daily close after the second "
                   "anchor crossed the line; break_date = first such close) "
                   "and touches (tests within 0.25x ATR without a closing "
                   "break). Triggers and Buy conditions use ACTIVE "
                   "trendlines only. EMAs are context only — never triggers "
                   "(Ani's doctrine, 2026-11-09). targets = Ani's recorded "
                   "per-ticker sell targets (builder RECORDED_TARGETS; "
                   "empty list when none recorded — never derived from "
                   "market data). The 'VIX' entry (added 2026-12-06) is "
                   "the same construction on ^VIX and is CONTEXT ONLY — "
                   "not a stock, not graded, not in any trading universe."),
        "tickers": {},
    }
    failures = []
    for t in TICKERS:
        try:
            out["tickers"][t] = build_ticker(t)
            print(f"{t}: ok (close {out['tickers'][t]['last_close']}, "
                  f"{len(out['tickers'][t]['support_zones'])} sup / "
                  f"{len(out['tickers'][t]['resistance_zones'])} res zones; "
                  f"weekly {len(out['tickers'][t]['zones_weekly']['support'])} sup / "
                  f"{len(out['tickers'][t]['zones_weekly']['resistance'])} res; "
                  f"monthly {len(out['tickers'][t]['zones_monthly']['support'])} sup / "
                  f"{len(out['tickers'][t]['zones_monthly']['resistance'])} res)")
        except Exception as e:  # noqa: BLE001 - report and continue
            failures.append(t)
            print(f"{t}: FAILED ({e})", file=sys.stderr)
    if failures and len(failures) > len(TICKERS) // 2:
        print(f"too many failures: {failures}", file=sys.stderr)
        sys.exit(1)
    # Prior-session support zones (2026-12-29): snapshot the existing
    # file before overwriting it; seed from risk-transfer's prior
    # snapshot (hidden_files/, sibling of files/) when available.
    existing_doc = _load_json_or_none(OUT)
    prior_snapshot = _load_json_or_none(os.path.join(
        os.path.dirname(FILES), "hidden_files",
        "risk-transfer-prior-zones.json"))
    attach_prior_support_zones(out["tickers"], existing_doc, prior_snapshot)
    covered = sum(1 for e in out["tickers"].values()
                  if e.get("prior_support_zones"))
    print(f"prior_support_zones: {covered}/{len(out['tickers'])} tickers")
    tmp = OUT + ".tmp"
    with open(tmp, "w") as f:
        json.dump(out, f, indent=1)
    os.replace(tmp, OUT)
    print(f"wrote {OUT} ({len(out['tickers'])} tickers, "
          f"failures: {failures or 'none'})")


if __name__ == "__main__":
    main()
