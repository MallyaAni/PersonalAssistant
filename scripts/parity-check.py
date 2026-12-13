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
rows = {r["ticker"]: r for r in snap.get("rows", [])}
chk(len(rows) == len(g["daily_grades"]), f"row count {len(rows)} != {len(g['daily_grades'])}")
for d in g["daily_grades"]:
    r = rows.get(d["ticker"]); t = z["tickers"].get(d["ticker"], {})
    if not r: fails.append(f"{d['ticker']} missing from desk"); continue
    for f in ("grade", "prior_grade", "conviction", "action", "stances", "veto_cap", "reasons"):
        chk(r.get(f) == d.get(f), f"{d['ticker']}.{f} desk={r.get(f)!r} source={d.get(f)!r}")
    chk(r.get("close") == t.get("last_close"), f"{d['ticker']}.close {r.get('close')} != {t.get('last_close')}")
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
    x = desk_hold.get(tick, {}); close = z["tickers"].get(tick, {}).get("last_close")
    chk(x.get("close") == close, f"holding {tick}.close mismatch")
    if p.get("kind") == "shares":
        chk(x.get("shares") == p["shares"], f"holding {tick}.shares mismatch")
        chk(x.get("value") == (round(p["shares"] * close, 2) if close else None), f"holding {tick}.value mismatch")
    else:
        for f in ("kind", "contracts", "strike", "expiry"):
            chk(x.get(f) == p.get(f), f"holding {tick}.{f} mismatch")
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
exp_chg = [{"ticker": d["ticker"], "from": d["prior_grade"], "to": d["grade"]}
           for d in sorted(g["daily_grades"], key=lambda x: -x.get("conviction", 0))
           if d.get("prior_grade") and d["prior_grade"] != d["grade"]]
chk(snap.get("grade_changes") == exp_chg, "grade_changes mismatch")
# DASHBOARD payload parity: desk renders the shared DashboardApp with
# a dashboard payload composed by the same shared code as the artifact.
# Independently verify its key fields against sources.
dash = snap.get("dashboard") or {}
chk(snap.get("schemaVersion") == 2, "snapshot schemaVersion != 2")
snaps = {x["ticker"]: x for x in dash.get("snapshots", [])}
chk(len(snaps) == 56, f"dashboard snapshots {len(snaps)} != 56")
for tick, row in snaps.items():
    entry = z["tickers"].get(tick, {})
    chk(row.get("price") == entry.get("last_close"), f"dashboard {tick}.price mismatch")
desk_doc = dash.get("desk") or {}
for d in g["daily_grades"]:
    chk((desk_doc.get("grades") or {}).get(d["ticker"]) == d["grade"],
        f"desk doc grade {d['ticker']} mismatch")
chk((dash.get("today") or {}).get("positionShares") ==
    (f"IREN {exp_hold['IREN']['shares']:,} sh" if "IREN" in exp_hold else None),
    "today positionShares mismatch")
rot = dash.get("rotation") or {}
rot_tickers = [seg.get("ticker") for seg in rot.get("segments", [])]
chk("IRE" not in rot_tickers and "AVAV" not in rot_tickers,
    f"rotation must exclude IRE/AVAV, got {rot_tickers}")
chk(abs(sum(seg.get("pct", 0) for seg in rot.get("segments", [])) - 100) < 0.1,
    "rotation pct does not sum to 100")
strips = dash.get("decisionStrips") or {}
for tick in exp_hold:
    if tick in z["tickers"]:
        chk(tick in strips, f"decision strip missing for held {tick}")
        if tick in strips:
            chk(strips[tick].get("price") == z["tickers"][tick].get("last_close"),
                f"decision strip {tick}.price mismatch")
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
for rel in ("dashboard/shared/DashboardApp.tsx", "dashboard/shared/api.ts",
             "dashboard/shared/theme.css", "dashboard/desk/src/main.tsx",
             "dashboard/desk/src/desk-api.ts", "dashboard/desk/index.html"):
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
                     ("Desk grades", "desk grades section"), ("Rotation", "rotation section"),
                     ("Catalysts", "catalysts section")):
    chk(needle in bundle_js, f"bundle missing {what} ({needle})")
chk("assets/" in page, "index.html does not reference bundled assets")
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
if fails:
    print(f"PARITY FAIL ({len(fails)}):"); [print(" -", f) for f in fails[:40]]; sys.exit(1)
print(f"PARITY PASS rows={len(rows)} holdings={len(desk_hold)} catalysts={len(exp_cats)} "
      f"decisions={len(exp_dec)} grades_as_of={snap['grades_as_of']} snapshot={snap['generated_at']} "
      f"dashboard=shared-ui-bundle-fresh worker=tickers-only")
