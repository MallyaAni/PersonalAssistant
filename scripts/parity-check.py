#!/usr/bin/env python3
"""Parity checker (Ani rule Dec 12 2026): DeepMatter desk snapshot must 100%
match stock-system source files — same grades/closes/zones/holdings/
decisions/catalysts/timestamps as dashboard. Exit 1 on any mismatch;
publish/pre-delivery/git-sync must block on failure. Independently recomputes
expected values from sources; never edits rules to silence a finding."""
import json, os, sys, datetime
GOAL = os.path.expanduser("~/workspace/goals/daily-end-of-day-stock-analysis/files")
HOLD = os.path.expanduser("~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/current-holdings.json")
SNAP = os.path.expanduser("~/workspace/stock-system/site/snapshot.json")
fails = []
def chk(cond, msg):
    if not cond: fails.append(msg)
try:
    snap = json.load(open(SNAP))
except Exception as e:
    print(f"PARITY FAIL: snapshot unreadable {e}"); sys.exit(1)
g = json.load(open(f"{GOAL}/h3-paper-trading/grades.json"))
z = json.load(open(f"{GOAL}/zones_trendlines.json"))
h = json.load(open(HOLD))
chk(snap.get("grades_as_of") == g.get("latest_close"), f"grades_as_of {snap.get('grades_as_of')} != {g.get('latest_close')}")
chk(snap.get("grades_generated_at") == g.get("generated_at"), "grades_generated_at mismatch")
chk(snap.get("zones_generated_at") == z.get("generated_at"), "zones_generated_at mismatch")
chk(snap.get("holdings_updated_at") == h.get("updated_at"), "holdings_updated_at mismatch")
chk(snap.get("guard") == g.get("guard_state"), "guard mismatch")
# Completed-close expectation (2026-12-16 CLS parity failure): the
# zones file lags the market (as_of Dec 14 on the Dec 16 evening
# publish), so the expected close is the snapshot's last completed
# bar close when that bar is at least as current as the zones file —
# never the stale zones last_close. The zones close stands only when
# the zones run is newer than the bar series.
_completed = snap.get("completedCloses") or {}
def exp_close(tick):
    entry = z["tickers"].get(tick, {})
    cc = _completed.get(tick)
    if cc and cc.get("date", "") >= entry.get("as_of", ""):
        return cc.get("close")
    return entry.get("last_close")
rows = {r["ticker"]: r for r in snap.get("rows", [])}
chk(len(rows) == len(g["daily_grades"]), f"row count {len(rows)} != {len(g['daily_grades'])}")
for d in g["daily_grades"]:
    r = rows.get(d["ticker"]); t = z["tickers"].get(d["ticker"], {})
    if not r: fails.append(f"{d['ticker']} missing from desk"); continue
    for f in ("grade", "prior_grade", "grade_change_why", "conviction", "action", "stances", "veto_cap", "reasons"):
        chk(r.get(f) == d.get(f), f"{d['ticker']}.{f} desk={r.get(f)!r} source={d.get(f)!r}")
    chk(r.get("close") == exp_close(d["ticker"]), f"{d['ticker']}.close {r.get('close')} != completed close {exp_close(d['ticker'])}")
    chk(r.get("support_zones") == (t.get("support_zones") or []), f"{d['ticker']}.support_zones mismatch")
    chk(r.get("resistance_zones") == (t.get("resistance_zones") or []), f"{d['ticker']}.resistance_zones mismatch")
    chk(r.get("atr14") == t.get("atr14"), f"{d['ticker']}.atr14 mismatch")
exp_hold = {}
for tick, p in (h.get("position_details") or {}).items():
    if tick.startswith("_") or p.get("kind") == "none": continue
    exp_hold[tick] = p
desk_hold = {x["ticker"]: x for x in snap.get("holdings", [])}
chk(set(desk_hold) == set(exp_hold), f"holdings set {sorted(desk_hold)} != {sorted(exp_hold)}")
for tick, p in exp_hold.items():
    x = desk_hold.get(tick, {}); close = exp_close(tick)
    chk(x.get("close") == close, f"holding {tick}.close mismatch")
    if p.get("kind") == "shares":
        chk(x.get("shares") == p["shares"], f"holding {tick}.shares mismatch")
        chk(x.get("value") == (round(p["shares"] * close, 2) if close else None), f"holding {tick}.value mismatch")
    else:
        for f in ("kind", "contracts", "strike", "expiry"):
            chk(x.get(f) == p.get(f), f"holding {tick}.{f} mismatch")
# Position headers (2026-12-13 conflation fix): recompute shares/avg/%/
# value/%book per held ticker from holdings + zones close; costs mirror
# private holdings avg_cost (2026-12-29: purchase prices moved out of
# the public repo into current-holdings.json position_details).
COSTS = {t: p["avg_cost"] for t, p in (h.get("position_details") or {}).items()
         if isinstance(p, dict) and isinstance(p.get("avg_cost"), (int, float))}
ph = snap.get("positionHeaders") or {}
chk(set(ph) == set(exp_hold), f"positionHeaders set {sorted(ph)} != {sorted(exp_hold)}")
_book = sum(p["shares"] * exp_close(t) for t, p in exp_hold.items()
            if p.get("kind") == "shares" and exp_close(t))
for tick, p in exp_hold.items():
    x = ph.get(tick, {}); close = exp_close(tick)
    chk(x.get("shares") == p.get("shares"), f"header {tick}.shares {x.get('shares')} != {p.get('shares')}")
    chk(x.get("contracts") == p.get("contracts"), f"header {tick}.contracts mismatch")
    # Mirror position.ts avg_cost ?? null: a holding with no
    # recorded cost base (e.g. IREN_PUT, credit unconfirmed 2026-12-15)
    # must show avgCost null, never an invented number.
    if tick in COSTS:
        chk(abs((x.get("avgCost") or -1) - COSTS[tick]) < 1e-9, f"header {tick}.avgCost {x.get('avgCost')} != {COSTS[tick]}")
    else:
        chk(x.get("avgCost") is None, f"header {tick}.avgCost {x.get('avgCost')} != None (no recorded cost)")
    chk(x.get("close") == close, f"header {tick}.close mismatch")
    if close and COSTS.get(tick) and p.get("kind") == "shares":
        chk(abs((x.get("pctVsCost") if x.get("pctVsCost") is not None else 1e9) - (close/COSTS[tick]-1)*100) < 1e-6, f"header {tick}.pctVsCost mismatch")
    if p.get("kind") != "shares":
        chk(x.get("pctVsCost") is None, f"header {tick}.pctVsCost must be null for options (credit vs underlying)")
    if p.get("kind") == "shares" and close:
        chk(abs(x.get("value", -1) - p["shares"]*close) < 0.01, f"header {tick}.value mismatch")
        chk(abs(x.get("pctBook", -1) - p["shares"]*close/_book*100) < 1e-6, f"header {tick}.pctBook mismatch")
    chk(abs(x.get("bookValue", -1) - _book) < 0.01, f"header {tick}.bookValue mismatch")
today = datetime.date.today().isoformat(); exp_cats = []
ev = json.load(open(f"{GOAL}/data/earnings_verified.json"))
for tick, lst in ev.items():
    if tick.startswith("_"): continue
    for e in lst:
        if e.get("date", "") >= today:
            exp_cats.append({"ticker": tick, "date": e["date"], "timing": e.get("timing")})
exp_cats.sort(key=lambda c: (c["date"], c["ticker"]))
chk(snap.get("catalysts") == exp_cats, "catalysts mismatch")
exp_dec = [d["ticker"] for d in sorted(g["daily_grades"], key=lambda x: -x.get("conviction", 0))
           if d["ticker"] in exp_hold or d.get("action") not in (None, "Wait")]
chk(snap.get("decisions") == exp_dec, f"decisions {snap.get('decisions')} != {exp_dec}")
_WHY_UNAVAILABLE = "why unavailable — prior factor data wasn't stored"
exp_chg = [{"ticker": d["ticker"], "from": d["prior_grade"], "to": d["grade"],
            "why": d.get("grade_change_why") or _WHY_UNAVAILABLE}
           for d in sorted(g["daily_grades"], key=lambda x: -x.get("conviction", 0))
           if d.get("prior_grade") and d["prior_grade"] != d["grade"]]
chk(snap.get("grade_changes") == exp_chg, "grade_changes mismatch")
# DASHBOARD payload parity: desk renders the shared DashboardApp with
# a dashboard payload composed by the same shared code as the artifact.
# Independently verify its key fields against sources.
dash = snap.get("dashboard") or {}
chk(snap.get("schemaVersion") == 3, "snapshot schemaVersion != 3")
snaps = {x["ticker"]: x for x in dash.get("snapshots", [])}
# 65 graded names + SPY/VIXY macro context (AMZN/NFLX joined the
# watchlist universe 2026-12-15; DRAM held + SMH watchlist joined
# 2026-12-17 with look-through grading, then VOO/SCHG/QUAL/MOAT/
# DGRO/AVUV quality/long-term ETFs the same day, then GLW
# joined the grading universe later that day).
chk(len(snaps) == 67, f"dashboard snapshots {len(snaps)} != 67")
import zoneinfo
# Session at snapshot generation, not at check time: a post-close
# snapshot checked the next morning must still assert its completed
# closes (2026-12-16).
_gen_et = datetime.datetime.fromisoformat(snap["generated_at"].replace("Z", "+00:00")).astimezone(
    zoneinfo.ZoneInfo("America/New_York"))
_regular = _gen_et.weekday() < 5 and datetime.time(9, 30) <= _gen_et.time() < datetime.time(16, 0)
chk(len(_completed) == len(snaps),
    f"completedCloses {len(_completed)} != snapshots {len(snaps)}")
for tick, row in snaps.items():
    cc = _completed.get(tick) or {}
    chk(cc.get("close") is not None and cc["close"] > 0 and bool(cc.get("date")),
        f"{tick} completedCloses missing/invalid")
    _cov_last = (snap.get("barCoverage") or {}).get(tick, {}).get("last")
    if not _regular:
        chk(cc.get("date") == _cov_last,
            f"{tick} completed date {cc.get('date')} != last bar {_cov_last}")
    if not _regular and exp_close(tick) is not None:
        chk(row.get("price") is not None and abs(row["price"] - exp_close(tick)) < 0.011,
            f"dashboard {tick}.price {row.get('price')} != completed close {exp_close(tick)}")
    elif not _regular:
        chk(row.get("price") is not None and row["price"] > 0, f"dashboard {tick}.price missing")
    else:
        chk(row.get("price") is not None and row["price"] > 0, f"dashboard {tick}.price missing in session")
desk_doc = dash.get("desk") or {}
for d in g["daily_grades"]:
    chk((desk_doc.get("grades") or {}).get(d["ticker"]) == d["grade"],
        f"desk doc grade {d['ticker']} mismatch")
# Grade-change WHY parity (Ani approved 2026-12-22): every change the
# banner/detail shows carries a why, and a change matching the daily
# run's own prior->grade carries that run's exact why — the same text
# the alert sends. Older tracker-only changes may carry the
# unavailable wording, never an invented factor.
_src_chg = {(d["ticker"], d.get("prior_grade"), d["grade"]):
            (d.get("grade_change_why") or _WHY_UNAVAILABLE)
            for d in g["daily_grades"]
            if d.get("prior_grade") and d["prior_grade"] != d["grade"]}
for c in (dash.get("today") or {}).get("deskChanges") or []:
    chk(bool(c.get("why")), f"today deskChange {c.get('ticker')} missing why")
    _exp = _src_chg.get((c.get("ticker"), c.get("from"), c.get("to")))
    if _exp is not None:
        chk(c.get("why") == _exp,
            f"today deskChange {c['ticker']} why {c.get('why')!r} != source {_exp!r}")
for c in desk_doc.get("latestChanges") or []:
    chk(bool(c.get("why")), f"desk latestChange {c.get('ticker')} missing why")
    _exp = _src_chg.get((c.get("ticker"), c.get("from"), c.get("to")))
    if _exp is not None:
        chk(c.get("why") == _exp,
            f"desk latestChange {c['ticker']} why {c.get('why')!r} != source {_exp!r}")
for _tick, c in (desk_doc.get("lastChanges") or {}).items():
    if c.get("date") == g.get("latest_close"):
        _exp = _src_chg.get((_tick, c.get("from"), c.get("to")))
        if _exp is not None:
            chk(c.get("why") == _exp,
                f"desk lastChange {_tick} why {c.get('why')!r} != source {_exp!r}")
chk((dash.get("today") or {}).get("positionShares") ==
    (f"IREN {exp_hold['IREN']['shares']:,} shares" if "IREN" in exp_hold else None),
    "today positionShares mismatch")
rot = dash.get("rotation") or {}
rot_tickers = [seg.get("ticker") for seg in rot.get("segments", [])]
chk("IRE" not in rot_tickers and "AVAV" not in rot_tickers,
    f"rotation must exclude IRE/AVAV, got {rot_tickers}")
chk(abs(sum(seg.get("pct", 0) for seg in rot.get("segments", [])) - 100) < 0.1,
    "rotation pct does not sum to 100")
strips = dash.get("decisionStrips") or {}
for tick in exp_hold:
    if tick in snaps:
        chk(tick in strips, f"decision strip missing for held {tick}")
chk(not ({"IRE", "AVAV", "ASTS"} & set(strips)), f"decision strips must exclude IRE/AVAV/ASTS, got {sorted(strips)}")
timeline = dash.get("catalystTimeline") or []
chk(all(c.get("date", "") > today for c in timeline), "catalyst timeline has non-future entry")
chk([c["date"] for c in timeline] == sorted(c["date"] for c in timeline),
    "catalyst timeline not soonest-first")
chk(len(timeline) <= 8, "catalyst timeline over cap 8")
track = dash.get("strategyTrack") or {}
chk(bool(track.get("series")), "strategy track series missing")
# Shared-source / bundle freshness: one DashboardApp for artifact+desk,
# bundle built from current shared source, no duplicated desk rendering.
ROOT = os.path.expanduser("~/workspace/stock-system")
import hashlib
try:
    manifest = json.load(open(f"{ROOT}/site/bundle-manifest.json"))
    page = open(f"{ROOT}/site/index.html").read()
except Exception as e:
    manifest = {}; page = ""; fails.append(f"bundle manifest/index unreadable {e}")
h = hashlib.sha256()
import glob as _glob
_compose = sorted(os.path.relpath(x, ROOT) for x in _glob.glob(f"{ROOT}/dashboard/shared/compose/*.ts")
                  if not x.endswith(".test.ts"))
for rel in ("dashboard/shared/DashboardApp.tsx", "dashboard/shared/api.ts",
             "dashboard/shared/theme.css", *_compose,
             "dashboard/desk/src/main.tsx",
             "dashboard/desk/src/desk-api.ts", "dashboard/desk/index.html"):
    h.update(rel.replace("dashboard/", "", 1).encode() if False else
             (rel[len("dashboard/"):] if rel.startswith("dashboard/") else rel).encode())
    h.update(open(f"{ROOT}/{rel}", "rb").read())
chk(manifest.get("sharedSourceHash") == h.hexdigest(),
    "bundle stale: shared source changed since desk build")
for rel, needle in (("dashboard/client/src/App.tsx", "shared/DashboardApp"),
                    ("dashboard/desk/src/main.tsx", "shared/DashboardApp")):
    chk(needle in open(f"{ROOT}/{rel}").read(), f"{rel} does not render shared DashboardApp")
builder = open(f"{ROOT}/scripts/build-desk-site.py").read()
for bad in ("<html", "data-live", "live-banner", "innerHTML"):
    chk(bad not in builder, f"duplicated desk rendering in builder: {bad}")
bundle_js = ""
for rel in manifest.get("outputs", []):
    if rel.endswith(".js"):
        bundle_js += open(f"{ROOT}/site/{rel}").read()
for needle, what in (("/api/live?tickers=", "live endpoint"), ("/api/history", "history endpoint"),
                     ("/api/intraday", "intraday endpoint"), ("snapshot.json", "snapshot fetch"),
                     ("Grades", "grades section"), ("Rotation plan", "rotation section"),
                     ("Upcoming events", "upcoming events section")):
    chk(needle in bundle_js, f"bundle missing {what} ({needle})")
chk("assets/" in page, "index.html does not reference bundled assets")
# Plain language (Ani 2026-12-16): confusing labels must not render.
for _jargon in ("regime off", "needs close", "#72 regime", "catalyst guard on",
                "under trigger", "VWAP ext", "NDX removal", "at resistance",
                "dist ok", "pp to trigger"):
    chk(_jargon not in bundle_js, f"jargon label in bundle: {_jargon}")
for _plain in ("Market weak — rotation paused", "Wait — buy only if it closes above"):
    chk(_plain in bundle_js, f"plain label missing in bundle: {_plain}")
try:
    worker = open(f"{ROOT}/desk-live/worker.js").read()
    wrangler = open(f"{ROOT}/desk-live/wrangler.toml").read()
except Exception as e:
    worker = wrangler = ""; fails.append(f"desk-live worker unreadable {e}")
chk("CACHE_TTL_S = 15" in worker, "worker cache TTL != 15s")
chk("query1.finance.yahoo.com/v8/finance/chart/" in worker, "worker not Yahoo chart source")
for endpoint in ("/api/live", "/api/history", "/api/intraday", "/api/live-session"):
    chk(endpoint in worker, f"worker missing {endpoint}")
for bad in ("shares", "contracts", "current-holdings", "position"):
    chk(bad not in worker.lower().replace("no holdings/positions", ""),
        f"worker must be tickers-only, found {bad!r}")
chk("workers_dev = false" in wrangler, "workers.dev bypass not disabled")
chk("desk.deep-matter.com/api/*" in wrangler, "worker route missing")
chk("deep-matter.com/desk*" in wrangler, "apex /desk route missing")
chk('"deep-matter.com/"' in wrangler, "apex root route missing (#desk bootstrap)")
chk("/desk/auth-check" in worker, "worker missing #desk bootstrap")
chk("deep-matter.com/#desk" in worker, "worker missing canonical #desk redirect")
chk("SNAPSHOT_KV" in wrangler, "snapshot KV binding missing")

# --- Extended parity (Ani Dec 13): every snapshot field populated-or-
# honest-null with reason, all 67 tickers; main-page sections; detail
# composition via scripts/parity-detail.ts; marker bundle checks. ---
null_reasons = snap.get("nullReasons") or {}
filled = null_with_reason = 0
for tick, row in snaps.items():
    for field, value in row.items():
        empty = value is None or value == [] or value == ""
        if empty:
            reason = (null_reasons.get(tick) or {}).get(field)
            chk(bool(reason), f"{tick}.{field} null without honest reason")
            null_with_reason += 1
        else:
            filled += 1
    chk(row.get("name") not in (None, "", tick) or tick in ("VIXY",),
        f"{tick}.name not resolved from source: {row.get('name')}")
    chk(len(row.get("closes") or []) == 30, f"{tick}.closes len {len(row.get('closes') or [])} != 30")
    if row.get("price") is not None and row.get("prevClose"):
        chk(abs((row["price"] - row["prevClose"]) - (row.get("change") or 0)) < 0.011,
            f"{tick} change arithmetic")
        chk(abs(row["change"] / row["prevClose"] * 100 - (row.get("changePercent") or 0)) < 0.01,
            f"{tick} changePercent arithmetic")
    entry = z["tickers"].get(tick, {})
    if row.get("ema21") is not None and entry.get("ema21") is not None:
        chk(abs(row["ema21"] - entry["ema21"]) / entry["ema21"] < 0.02,
            f"{tick}.ema21 {row['ema21']} vs zones {entry['ema21']} >2% apart")
    if row.get("atr14") is not None and entry.get("atr14"):
        chk(abs(row["atr14"] - entry["atr14"]) / entry["atr14"] < 0.05,
            f"{tick}.atr14 {row['atr14']} vs zones {entry['atr14']} >5% apart")
    if row.get("evSalesForward") is not None:
        chk(bool(row.get("valuationAsOf")), f"{tick} evSalesForward without valuationAsOf")
# Rich-flag cross-check: fresh Yahoo EV/fwd vs Dec 11 rich-flag log.
import csv as _csv
_rf = {}
try:
    for _r in _csv.DictReader(open(f"{GOAL}/valuation-forward/rich-flag-log.csv")):
        if _r["ticker"] not in _rf or _r["date"] > _rf[_r["ticker"]]["date"]:
            _rf[_r["ticker"]] = _r
except Exception:
    pass
for tick, _r in _rf.items():
    row = snaps.get(tick)
    if row and row.get("evSalesForward"):
        chk(abs(row["evSalesForward"] / float(_r["ev_fwd_sales"]) - 1) < 0.15,
            f"{tick} evSalesForward {row['evSalesForward']} vs rich-flag {_r['ev_fwd_sales']} >15%")
# Main page sections.
settings = dash.get("settings") or []
chk([x["ticker"] for x in settings] == ["IREN", "QQQ", "VIX", "SNDK"],
    f"settings must be seeded rows only, got {[x['ticker'] for x in settings]}")
_smap = {x["ticker"]: x for x in settings}
chk(abs(_smap.get("IREN", {}).get("entryPrice", 0) - COSTS["IREN"]) < 1e-9, "IREN entryPrice != blended avg cost")
chk(_smap.get("SNDK", {}).get("entryPrice") == COSTS.get("SNDK"), "SNDK entryPrice != holdings avg_cost")
chk(_smap.get("QQQ", {}).get("shares") is None, "QQQ settings shares must be null (not held)")
chk(_smap.get("IREN", {}).get("shares") == exp_hold.get("IREN", {}).get("shares"), "IREN settings shares mismatch")
_today = dash.get("today") or {}
_exp_line = f"IREN {exp_hold['IREN']['shares']:,} shares" if exp_hold.get("IREN", {}).get("shares") else None
_note = (_smap.get("IREN", {}).get("note") or "").strip()
if _note and _exp_line: _exp_line += " · " + _note
chk(_today.get("positionLine") == _exp_line, f"today.positionLine {_today.get('positionLine')!r} != {_exp_line!r}")
chk(dash.get("ireShares") == exp_hold.get("IRE", {}).get("shares"), "ireShares mismatch")
peer_groups = dash.get("peerGroups") or []
# 17 groups since the 2026-12-15 valuation audit split (EDA, software,
# networking/EMS/electrical, pharma/payer, staples/retail, bank, utility).
chk(len(peer_groups) == 17, f"peerGroups {len(peer_groups)} != 17")
for grp in peer_groups:
    chk(len(grp.get("peers") or []) == len(grp.get("tickers") or []), f"peer group {grp.get('id')} peers incomplete")
    _fwd = sorted(p["evSalesForward"] for p in grp["peers"] if p.get("evSalesForward") is not None)
    if len(_fwd) >= 3:
        chk(grp.get("basis") == "forward", f"peer group {grp.get('id')} basis != forward")
        _med = _fwd[len(_fwd)//2] if len(_fwd) % 2 else (_fwd[len(_fwd)//2-1] + _fwd[len(_fwd)//2]) / 2
        chk(abs((grp.get("medianEvSalesForward") or 0) - _med) < 0.011,
            f"peer group {grp.get('id')} median {grp.get('medianEvSalesForward')} != recomputed {_med}")
buy = dash.get("buyCandidates") or []
chk(len(buy) > 0, "buyCandidates empty")
for c in buy:
    chk(c["grade"] in ("A", "A+"), f"buy candidate {c['ticker']} grade {c['grade']}")
    chk(c["ticker"] not in ("IREN", "QQQ"), f"buy candidate {c['ticker']} is panel row")
    chk(abs(c["distPct"] - round((c["triggerPrice"] - c["price"]) / c["price"] * 1000) / 10) < 0.11,
        f"buy candidate {c['ticker']} distPct arithmetic")
major = dash.get("majorEvents") or []
chk(len(major) > 0, "majorEvents empty")
# Guard events stay listed while armed, event day included
# (2027-01-01 audit); every other row must be future.
chk(all(m["daysAway"] > 0 or m.get("guardEvent") for m in major),
    "majorEvents non-future non-guard entry")
chk(not (dash.get("guard") or {}).get("eventActive")
    or any(m.get("guardEvent") for m in major),
    "guard armed but no guard event in majorEvents")
chk([m["daysAway"] for m in major] == sorted(m["daysAway"] for m in major), "majorEvents not soonest-first")
chk(bool((snap.get("parityNotes") or {}).get("catalysts")) or bool(dash.get("catalysts")),
    "catalysts empty without honest reason")
_guard = dash.get("guard") or {}
# Drawdown brake removed by Ani 2026-12-14: guard is catalyst-only;
# QQQ-vs-200-day must never appear as a guard/downgrade reason.
chk(not any("QQQ below 200-day" in r for r in _guard.get("reasons", [])),
    "guard still flags QQQ below 200-day (brake removed 2026-12-14)")
chk((dash.get("statusPill") or {}).get("kind") != "brake",
    "status pill still shows brake (removed 2026-12-14)")
earn = dash.get("earnings") or []
chk(len(earn) > 0, "earnings strip empty")
chk(all(e["daysAway"] > 0 for e in earn), "earnings strip non-future")
chk([e["daysAway"] for e in earn] == sorted(e["daysAway"] for e in earn), "earnings not soonest-first")
chk(len({(e["ticker"], e["eventDate"]) for e in earn}) == len(earn), "earnings duplicates")
for _sec in ("strategyTrack", "hybrid33Track", "c5v3Track", "desk", "today", "rotation", "statusPill"):
    chk(dash.get(_sec) is not None, f"dashboard.{_sec} missing")
chk(isinstance(dash.get("actionQueue"), list), "actionQueue not a list")
# Detail composition for all 67 via shared builders.
import subprocess as _sp
_detail = _sp.run(["bun", f"{ROOT}/scripts/parity-detail.ts"], capture_output=True, text=True, timeout=120)
chk(_detail.returncode == 0, f"parity-detail failed: {_detail.stdout.strip()[:600]} {_detail.stderr.strip()[:200]}")
_detail_line = _detail.stdout.strip().splitlines()[-1] if _detail.stdout.strip() else ""
# Desk adapter must compose, not hard-code nulls.
_desk_api = open(f"{ROOT}/dashboard/desk/src/desk-api.ts").read()
for _needle in ("buildAnalyst", "buildScenarioSim", "buildActionable", "buildLiveGuard",
                "buildEarningsBlock", "buildNextCatalyst", "peerGroupFor", "resolveMarkerBars",
                "dedupePeriodBars", "buildPeerGroups", "buildBuyCandidates", "buildGuard"):
    chk(_needle in _desk_api, f"desk-api missing {_needle} composition")
for _bad in ("valuationPeerGroup: null,\n      chartLevels: levels", "scenarioSim: null,\n    } satisfies"):
    chk(_bad not in _desk_api, "desk-api still hard-codes detail nulls")
# Marker rendering every timeframe in shared UI + bundle.
_app = open(f"{ROOT}/dashboard/shared/DashboardApp.tsx").read()
for _needle in ("gradeMarkers={detail.gradeMarkers}", "intraMarkers", "intradayMarkerBarKey",
                "resolveMarkerBars(arrowMarkers"):
    chk(_needle in _app, f"DashboardApp missing marker wiring {_needle}")
# Ani Dec 31: markers only where a grade became a new one, the first
# grade included, new grade only, no strip. Marker text arrives in
# snapshot; bundle carries the chip/aria rendering ("changed to <grade>")
# and the shared placement rules ("where this view begins").
for _needle in ("changed to", "where this view begins", "gradeMarkers", "GradeChange"):
    chk(_needle in bundle_js, f"bundle missing marker code {_needle}")
chk("Grade history" not in bundle_js, "grade strip label still in bundle")
chk("gradeTimeline" not in bundle_js, "gradeTimeline strip payload still in bundle")
for _t, _n in (("IREN", 4), ("CRDO", 36), ("NVDA", 18)):
    _hm = (snap.get("detailInputs") or {}).get(_t, {}).get("historyMarkers") or []
    chk(len(_hm) == _n, f"{_t} historyMarkers {len(_hm)} != {_n} (first grade and daily changes)")
    chk(bool(_hm) and _hm[0].get("date") == "2022-10-03" and _hm[0].get("fromGrade") is None, f"{_t} first grade of 2022-10-03 missing")
    chk(all(m.get("source") == "Uniform daily current-formula backfill" for m in _hm),
        f"{_t} historyMarkers not labelled uniform daily backfill")

# --- Phase 2 trader UX (Ani Dec 13): positions first, best buys ranked,
# donut = #72 rotation only, tracker/rotation-vs-QQQ graphs off main UI,
# bottom-left back button. Logic recomputed independently + via shared
# compose functions on the snapshot's own data. ---
_app_src = open(f"{ROOT}/dashboard/shared/DashboardApp.tsx").read()
# DOM section order asserted on the <main> board JSX itself (panel
# definitions live earlier in the file; usage order is what renders),
# at every viewport: main is flex-col and sections carry order-*.
_main = _app_src[_app_src.find("<main "):]
_board = ["<PositionsPanel", "<BestBuysPanel", "<TodayPanel", "<ActionQueue",
          'data-board-section="rotation-catalysts"', "<DeskGradesSection",
          'data-board-section="watchlist"']
_order = [_main.find(x) for x in _board]
chk(all(x >= 0 for x in _order) and _order == sorted(_order),
    f"board DOM order broken: {list(zip(_board, _order))}")
for _sec, _ord in (("positions", "order-1"), ("best-buys", "order-2"),
                   ("today", "order-3"), ("now", "order-4"),
                   ("rotation-catalysts", "order-5"), ("grades", "order-6"),
                   ("watchlist", "order-7")):
    chk(f'data-board-section="{_sec}"' in _app_src and _ord in _app_src,
        f"board section {_sec} missing data attr / {_ord}")
chk('className="flex flex-col gap-3 px-4 py-3 pb-10"' in _app_src,
    "board main is not flex-col (order-* would not apply)")
# Positions heading unconditional: panel must not early-return null.
_pos_fn = _app_src[_app_src.find("function PositionsPanel"):_app_src.find("function BestBuysPanel")]
chk("return null" not in _pos_fn and ">Positions</h2>" in _pos_fn
    and "No positions" in _pos_fn,
    "Positions panel can hide its heading (desktop regression)")
chk('data-board-section":"positions"' in bundle_js
    and 'data-board-section":"best-buys"' in bundle_js,
    "bundle missing board section markers")
# Chart defaults: Daily 3M always (no startAtZero full-history open),
# decision-frame domain + nice ticks + price-label de-collision.
chk("startAtZero" not in _app_src, "startAtZero full-history chart open is back")
chk('"1d": 60' in _app_src, "Daily default window is not 3M (60 bars)")
for _needle in ("chartDomain(", "niceTicks(domain)", "avoidPriceLabels",
                "avoidPrices={[closeInfo?.close, live?.price]}"):
    chk(_needle in _app_src, f"chart fix missing: {_needle}")
# Donut center stacks (line-height) + rotation paired with catalysts.
chk("lineHeight: 1.15" in _app_src, "donut center labels can overlap")
chk("lg:flex-row" in _app_src and 'data-board-section="catalysts"' in _app_src,
    "rotation row not paired with catalysts (desktop void)")
for _bad in ("TrackerChart", "RotationPerfChart", "Rotation vs QQQ", "Paper tracker",
             "Individual account", "Back to dashboard"):
    chk(_bad not in _app_src, f"removed UI still in DashboardApp: {_bad}")
    chk(_bad not in bundle_js, f"removed UI still in bundle: {_bad}")
for _needle in ("Best buys", "Positions", "Back to board"):
    chk(_needle in bundle_js, f"bundle missing phase2 UI: {_needle}")
chk("fixed bottom-4 left-4" in _app_src, "back-to-board not fixed bottom-left")
chk(bool(track.get("series")), "strategyTrack data must keep flowing (background)")
# Donut expected from track stance; candidates/holdings never slices.
_regime = track.get("lastRegime"); _w = track.get("lastW")
# Mirror buildRotationDonut: INDEX/RISK-OFF are risk-off, RISK-ON is
# risk-on, and any other regime label (e.g. VOL, first seen 2026-12-21)
# falls back to the last ledger row's riskOn flag.
_last_row = track["series"][-1] if track.get("series") else {}
_risk_off = (True if _regime in ("INDEX", "RISK-OFF")
             else False if _regime == "RISK-ON"
             else not _last_row.get("riskOn") if _last_row else None)
if _risk_off is None:
    _exp_slices = []
elif _risk_off:
    _exp_slices = [("QQQ", 100)]
else:
    _basket = (_last_row.get("basket") if _last_row.get("basket") not in (None, "QQQ")
               else None) or "Leader"
    _w_eff = 1 if _w is None else min(1, max(0, _w))
    _exp_slices = [x for x in ((_basket, round(_w_eff * 100, 2)),
                               ("QQQ", round((1 - _w_eff) * 100, 2))) if x[1] >= 0.05]
# Same derivation must drive buy gate, Today line, basket label:
# a VOL/risk-on day must not read market-weak anywhere.
_regime_on = None if _risk_off is None else not _risk_off
chk((snap.get("composeInputs") or {}).get("regimeOn") == bool(_regime_on),
    f"composeInputs.regimeOn {(snap.get('composeInputs') or {}).get('regimeOn')} != derived {bool(_regime_on)} (regime={_regime})")
_guard_event = bool((dash.get("guard") or {}).get("eventActive"))
# BEST_BUYS_ENABLED mirror (Dec 29, 2026, Test #143 fail): compose
# source is the switch of record; while off every row waits with the
# "Not proven" blocker (pill "WAIT · Not proven"), even confirmed +
# regime-on + guard-clear. Parity must expect that, or a guard lift
# would force undoing the off switch to pass deploy (Claude Dec 29).
import re as _re
_bb_src = open(f"{ROOT}/dashboard/shared/compose/buy-candidates.ts").read()
_bb_m = _re.search(r"export const BEST_BUYS_ENABLED = (true|false);", _bb_src)
chk(_bb_m is not None, "BEST_BUYS_ENABLED not found in compose buy-candidates.ts")
_best_buys_on = bool(_bb_m) and _bb_m.group(1) == "true"
# MAIN_CELL_TRIM_ENABLED mirror (Dec 29, 2026 lead decision): #136
# clock-fixed rerun pooled +5 -0.159pp, BULL -0.458pp. Alert is
# info-only; dashboard/desk carry no main-cell trim surface, so
# parity pins the switch off and the info wording in source.
_mc_src = open(f"{ROOT}/scripts/main_cell_trim_alerts.py").read()
chk("MAIN_CELL_TRIM_ENABLED = False" in _mc_src,
    "main-cell trim switch not OFF in scripts/main_cell_trim_alerts.py")
chk("Stretch info" in _mc_src and "no trim" in _mc_src,
    "main-cell info-only wording missing")
# VWAP_TAKE_PROFIT_ENABLED mirror (Dec 29 lead decision): legacy
# IREN VWAP fade TAKE PROFIT info-only, same #136 rationale.
_q_src = open(f"{ROOT}/dashboard/shared/compose/queue.ts").read()
chk("export const VWAP_TAKE_PROFIT_ENABLED = false;" in _q_src,
    "VWAP take-profit switch not OFF in compose queue.ts")
chk("info only, no trim" in _q_src, "VWAP info-only wording missing in queue")
_hk = open(f"{ROOT}/ops/hooks/iren-vwap-fade-alerts.json").read()
chk("INFO-ONLY" in _hk and "Profit-take window: trim" not in _hk,
    "VWAP hook definition still carries profit-take instruction")
for _c in buy:
    _weak = "Market weak — rotation paused" in (_c.get("blockers") or [])
    chk(_weak == (not _regime_on),
        f"buy candidate {_c['ticker']} market-weak blocker={_weak} but regime_on={_regime_on}")
    _not_proven = any(str(b).startswith("Not proven") for b in (_c.get("blockers") or []))
    chk(_not_proven == (not _best_buys_on),
        f"buy candidate {_c['ticker']} Not-proven blocker={_not_proven} but BEST_BUYS_ENABLED={_best_buys_on}")
    _exp_state = "buy" if (_best_buys_on and _c.get("confirmed") and _regime_on and not _guard_event) else "waiting"
    chk(_c.get("state") == _exp_state,
        f"buy candidate {_c['ticker']} state {_c.get('state')} != {_exp_state}")
_today_line = (dash.get("today") or {}).get("regimeLine") or ""
if _regime_on is True:
    chk(_today_line.startswith("Market strong — rotation on"),
        f"today regimeLine {_today_line!r} contradicts risk-on track")
elif _regime_on is False:
    chk(_today_line.startswith("Market weak — rotation paused"),
        f"today regimeLine {_today_line!r} contradicts risk-off track")
_basket_label = (dash.get("rotation") or {}).get("basketLabel")
if _regime_on is True and _exp_slices and _exp_slices[0][0] != "Leader":
    chk(_basket_label == f"{_exp_slices[0][0]} (leading group)",
        f"rotation basketLabel {_basket_label!r} != donut basket {_exp_slices[0][0]}")
chk(not ({x[0] for x in _exp_slices} & {c["ticker"] for c in buy}),
    "buy candidate leaked into donut slices")
# Shared compose logic on snapshot data must match independent recompute:
# donut slices + best-buys order (Ani 2026-12-25: newest upgrades
# first — upgrade date into current grade from desk lastChanges,
# upward changes only, undated last; then grade, conviction,
# |dist|, catalyst, ticker).
_conv = {g["ticker"]: g["conviction"] for g in (dash.get("grades") or {}).get("dailyGrades", [])}
_cat = {e["ticker"]: e["daysAway"] for e in earn}
_grade_ord = {"A+": 0, "A": 1, "B": 2, "C": 3}
_last_changes = (dash.get("desk") or {}).get("lastChanges") or {}
def _upgrade_date(c):
    ch = _last_changes.get(c["ticker"]) or {}
    if ch.get("to") != c["grade"]:
        return None
    if _grade_ord.get(ch.get("from"), 99) <= _grade_ord.get(ch.get("to"), 99):
        return None
    return ch.get("date")
_exp_rank = [c["ticker"] for c in sorted(buy, key=lambda c: (
    0 if _upgrade_date(c) else 1,
    -int(_upgrade_date(c).replace("-", "")) if _upgrade_date(c) else 0,
    0 if c["grade"] == "A+" else 1, -_conv.get(c["ticker"], float("-inf")),
    abs(c["rankDistPct"]), _cat.get(c["ticker"], float("inf")), c["ticker"]))]
_js = f"""
import {{ buildRotationDonut }} from "{ROOT}/dashboard/shared/compose/rotation.ts";
import {{ lastUpgradeDates, rankBuyCandidates }} from "{ROOT}/dashboard/shared/compose/buy-candidates.ts";
const snap = JSON.parse(await Bun.file("{ROOT}/site/snapshot.json").text());
const d = snap.dashboard;
const donut = buildRotationDonut({{ track: d.strategyTrack, basketLabel: d.rotation?.basketLabel ?? null }});
const conv = new Map((d.grades?.dailyGrades ?? []).map(g => [g.ticker, g.conviction]));
const cat = new Map(d.earnings.map(e => [e.ticker, e.daysAway]));
const upg = lastUpgradeDates(d.buyCandidates, d.desk?.lastChanges);
console.log(JSON.stringify({{ slices: donut?.slices.map(x => [x.label, x.pct]) ?? [],
  regime: donut?.regime ?? null,
  ranked: rankBuyCandidates(d.buyCandidates, conv, cat, upg).map(c => c.ticker),
  rankedPerturbed: rankBuyCandidates(d.buyCandidates.map(c => ({{...c, distPct: c.distPct + 25, price: c.price * 1.2}})), conv, cat, upg).map(c => c.ticker) }}));
"""
_run = _sp.run(["bun", "-e", _js], capture_output=True, text=True, timeout=60)
try:
    _got = json.loads(_run.stdout.strip().splitlines()[-1])
except Exception:
    _got = {}; fails.append(f"phase2 compose run failed: {_run.stdout[:200]} {_run.stderr[:200]}")
chk([tuple(x) for x in _got.get("slices", [])] == _exp_slices,
    f"donut slices {_got.get('slices')} != expected {_exp_slices}")
chk(_got.get("ranked") == _exp_rank,
    f"best-buys order {_got.get('ranked')} != expected {_exp_rank}")
chk(_got.get("rankedPerturbed") == _exp_rank,
    "best-buys reranked under live-price perturbation (must be close-stable)")
# POSITIONS = actual holdings only (IRE tag, AVAV 1sh excluded).
_exp_pos = sorted(t for t, pp in exp_hold.items()
                  if t != "IRE" and not (pp.get("shares") is not None and pp["shares"] <= 1))
_got_pos = sorted(x["ticker"] for x in dash.get("positions", []))
chk(_got_pos == _exp_pos, f"positions {_got_pos} != holdings {_exp_pos}")
chk(not ({"CRWV", "TSLL", "RKLB", "NXT"} & set(_got_pos)), "stale names in positions")
chk("IRE {" in _app_src and "shares</span>" in _app_src, "IRE tag label missing")
chk("futureCount" in _app_src, "chart future cap missing")
# Bar coverage: 3M daily window continuous for all 67 (no data gap).
_cov = snap.get("barCoverage") or {}
chk(len(_cov) == 67, f"barCoverage tickers {len(_cov)} != 67")
for _t, _c in _cov.items():
    chk(_c.get("bars60", 0) >= 55, f"{_t} 3M bars {_c.get('bars60')} < 55")
    chk(_c.get("maxGapDays", 99) <= 5, f"{_t} 3M max gap {_c.get('maxGapDays')}d > 5")
print(f"barCoverage min60={min((c['bars60'] for c in _cov.values()), default=0)} "
      f"maxGap={max((c['maxGapDays'] for c in _cov.values()), default=0)}d "
      f"SNDK={_cov.get('SNDK')}")
# Polish fixes present in shared UI.
for _needle in ("catalystTimeline.slice(0, 6)", "lg:grid-cols-2",
                "chartDomain({ bars: visible, bands",
                "calc(14rem + env(safe-area-inset-bottom))",
                "lastLabelY + 14"):
    chk(_needle in _app_src, f"polish fix missing: {_needle}")
print(f"phase2 donut={_got.get('regime')} {_got.get('slices')} bestbuys={_got.get('ranked')}")
if fails:
    print(f"PARITY FAIL ({len(fails)}):"); [print(" -", f) for f in fails[:40]]; sys.exit(1)
print(f"PARITY PASS rows={len(rows)} holdings={len(desk_hold)} catalysts={len(exp_cats)} "
      f"decisions={len(exp_dec)} grades_as_of={snap['grades_as_of']} snapshot={snap['generated_at']} "
      f"fields_filled={filled} null_with_reason={null_with_reason} peerGroups={len(peer_groups)} "
      f"buyCandidates={len(buy)} majorEvents={len(major)} earnings={len(earn)}")
print(_detail_line)
