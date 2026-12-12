#!/usr/bin/env python3
"""
DeepSeek tone pickup — test #47 (adopted 2026-11-10).

Incremental extension of the #46 tone layer (tone_layer_deepseek/), run
inside every grades-snapshot refresh:

  1. Detect EDGAR earnings releases for the 54-name universe that are not
     yet in the layer, using the repo harvest rules verbatim (vendored
     backend.market.edgar: 8-K item 2.02 events from the submissions feed;
     6-K only for RESULTS_6K_ISSUERS CIKs admitted by classify_6k;
     release text via backend.market.language.fetch_release_text;
     reaction_date = acceptance in New York, +1 day if accepted >= 16:00
     ET) — the same per-event flow as build_tone_layer_harvest.py,
     restricted to events whose accession is not already known.
  2. Score ONLY the new releases via the DeepSeek endpoint, reusing #46's
     scorer machinery (score_tone_layer_deepseek.call_deepseek — repo
     release_tone/3 prompt verbatim as system, temperature 0, guided JSON
     schema — plus its _clip/_opt bounds and retry/fallback structure).
     Scored records are appended to tone_layer_deepseek/checkpoint.jsonl
     and merged into tone_layer_deepseek/<TICKER>.json.
  3. State in tone_layer_deepseek/pickup_state.json: last_success_at is
     the last run that verified the layer complete against EDGAR with the
     endpoint reachable and every new release scored.

STALENESS CONTRACT (hard requirement): run_pickup() never raises into the
caller. It returns a status dict; unless status == "ok" the caller must
mark the snapshot tone_stale=true with tone_updated_at = last_success_at.
No-sentiment grades are never substituted for completed grades.

ISOLATION: this module writes ONLY under tone_layer_deepseek/. It never
writes under tone_layer/ (test #45's Arm B extension symlinks that whole
directory; its registration freezes it). Pickup inputs/metadata live in
tone_layer_deepseek/pickup_inputs/ and tone_layer_deepseek/pickup_releases/.
"""
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request

FILES = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, FILES + "/repo_port")
sys.path.insert(0, FILES)

from backend.market import edgar, language  # noqa: E402  (vendored repo)
import build_tone_layer_harvest as hv  # noqa: E402  (pacer/transport/get_json/cik_map)
import score_tone_layer_deepseek as scorer  # noqa: E402

OUT_DIR = scorer.OUT_DIR  # tone_layer_deepseek/
STATE_PATH = f"{OUT_DIR}/pickup_state.json"
PICKUP_RELEASES = f"{OUT_DIR}/pickup_releases"
PICKUP_INPUTS = f"{OUT_DIR}/pickup_inputs"
BASE = scorer.BASE
MAX_SCORE_PER_RUN = 24
SINCE = hv.SINCE  # 2022-01-01 harvest window, as #41/#46
MAX_CHARS = hv.MAX_CHARS

UNIVERSE = hv.UNIVERSE  # the harvest universe: 54 tradeable names + XLE


def _now_et():
    return datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=-5)))


def _read_state():
    try:
        return json.load(open(STATE_PATH))
    except Exception:
        # First pickup ever: the #46 layer was completed when the #46
        # history file was generated; use that as the last-success time.
        try:
            hist = json.load(open(f"{FILES}/grades_completed_history_deepseek.json"))
            last = hist["generated_at"]
        except Exception:
            last = None
        return {"last_success_at": last, "last_run_at": None,
                "last_status": "initialised-from-#46", "runs": 0}


def _write_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, STATE_PATH)


def _known_accessions():
    """Accessions that must never be re-processed: everything in the #41
    harvest (scored or no-text), everything already scored in the DeepSeek
    layer, and everything the pickup itself has recorded."""
    known = {}
    for t in UNIVERSE:
        accs = set()
        p = f"{FILES}/tone_layer/{t}_releases.json"
        if os.path.exists(p):
            for r in json.load(open(p)).get("releases", []):
                accs.add(r["accession"])
        p = f"{OUT_DIR}/{t}.json"
        if os.path.exists(p):
            for r in json.load(open(p)).get("records", []):
                accs.add(r["accession"])
        p = f"{PICKUP_RELEASES}/{t}.json"
        if os.path.exists(p):
            for r in json.load(open(p)).get("releases", []):
                accs.add(r["accession"])
        known[t] = accs
    return known


def _endpoint_reachable():
    try:
        req = urllib.request.Request(
            f"{BASE}/models", headers={"Authorization": "Bearer <redacted>"})
        with scorer._proxy_opener().open(req, timeout=20) as resp:
            payload = json.loads(resp.read())
        return any(m.get("id") == scorer.MODEL for m in payload.get("data", []))
    except Exception:
        return False


def _score_new(item):
    """score_tone_layer_deepseek.score_one's retry/clipping structure,
    reading the input text from the pickup's own inputs dir (never from
    tone_layer/inputs, which is frozen by test #45's registration)."""
    t, rel = item
    text = open(f"{PICKUP_INPUTS}/{t}__{rel['accession']}.txt").read()
    last_err = None
    for attempt in range(4):
        try:
            p = scorer.call_deepseek(text)
            qe = p.get("quarter_end")
            if qe is not None:
                try:
                    datetime.date.fromisoformat(str(qe))
                except Exception:
                    qe = None
            return {
                "ticker": t, "accession": rel["accession"],
                "reaction_date": rel["reaction_date"],
                "guidance": scorer._clip(p["guidance"], -1, 1),
                "demand": scorer._clip(p["demand"], -1, 1),
                "pricing": scorer._clip(p["pricing"], -1, 1),
                "capex": scorer._clip(p["capex"], -1, 1),
                "supply_constrained": scorer._clip(p["supply_constrained"], 0, 1),
                "summary": str(p["summary"])[:240],
                "quarter_end": qe,
                "revenue_usd_m": scorer._opt(p.get("revenue_usd_m"), 0, 1_000_000),
                "eps_usd": scorer._opt(p.get("eps_usd"), -1000, 100_000),
                "net_income_usd_m": scorer._opt(p.get("net_income_usd_m"), -100_000, 1_000_000),
                "gross_margin_pct": scorer._opt(p.get("gross_margin_pct"), -1000, 100),
                "truncated": bool(rel.get("truncated", False))}, None
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}: {e.read()[:200]!r}"
            if e.code == 400 and scorer._mode["schema_ok"]:
                with scorer._lock:
                    scorer._mode["schema_ok"] = False
                continue
            time.sleep(2 * (attempt + 1))
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            time.sleep(2 * (attempt + 1))
    return None, last_err


def _merge_record(rec):
    """Append a scored record to the checkpoint and to the per-ticker
    layer file (dedup by accession, sorted by reaction_date)."""
    with open(scorer.CKPT, "a") as f:
        f.write(json.dumps(rec) + "\n")
    t = rec["ticker"]
    path = f"{OUT_DIR}/{t}.json"
    try:
        doc = json.load(open(path))
    except FileNotFoundError:
        doc = {"ticker": t, "model": scorer.MODEL,
               "prompt_version": "release_tone/3", "records": []}
    if rec["accession"] not in {r["accession"] for r in doc["records"]}:
        doc["records"].append({k: v for k, v in rec.items() if k != "ticker"})
        doc["records"].sort(key=lambda r: r["reaction_date"])
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(doc, f, indent=1)
        os.replace(tmp, path)


def _record_pickup_release(t, meta):
    os.makedirs(PICKUP_RELEASES, exist_ok=True)
    path = f"{PICKUP_RELEASES}/{t}.json"
    try:
        doc = json.load(open(path))
    except FileNotFoundError:
        doc = {"ticker": t, "releases": []}
    if meta["accession"] not in {r["accession"] for r in doc["releases"]}:
        doc["releases"].append(meta)
        doc["releases"].sort(key=lambda r: r["reaction_date"])
        with open(path, "w") as f:
            json.dump(doc, f, indent=1)


def _detect_new(ticker, cik, known_accs, last_success_date):
    """New earnings-release events for one ticker (repo rules, harvest
    flow restricted to unknown accessions)."""
    payload = hv.get_json(edgar._SUBMISSIONS_URL.format(name=f"CIK{cik:010d}.json"))
    filings = payload.get("filings") or {}
    events = edgar.parse_submissions_block(filings.get("recent") or {}, cik)
    # Older blocks: only those whose filing range could contain filings
    # after the last successful pickup (bounded catch-up; the recent
    # block alone covers the normal twice-daily cadence).
    cutoff = (last_success_date - datetime.timedelta(days=45)
              if last_success_date else SINCE)
    for older in filings.get("files") or []:
        name = older.get("name")
        if not name:
            continue
        try:
            to_d = datetime.date.fromisoformat(older.get("filingTo") or "9999-12-31")
        except Exception:
            to_d = datetime.date.max
        if to_d < cutoff:
            continue
        block = hv.get_json(edgar._SUBMISSIONS_URL.format(name=name))
        events.extend(edgar.parse_submissions_block(block, cik))
    by_acc = {}
    for e in events:
        if e.filed >= SINCE and e.accession not in known_accs:
            by_acc[e.accession] = e
    return sorted(by_acc.values(), key=lambda e: e.accepted)


def run_pickup(verbose=False):
    """Returns a status dict; never raises. status == "ok" only when the
    endpoint was reachable AND every newly detected release was scored
    (or recorded as no-text) this run."""
    state = _read_state()
    result = {"status": "error", "new_scored": 0, "new_no_text": 0,
              "new_detected": 0, "failures": [],
              "tone_updated_at": state.get("last_success_at")}
    try:
        last_success_date = None
        if state.get("last_success_at"):
            last_success_date = datetime.datetime.fromisoformat(
                state["last_success_at"]).date()
        known = _known_accessions()
        ciks = hv.cik_map()
        # ---- detect -------------------------------------------------
        new_events = {}  # ticker -> [events]
        for t in UNIVERSE:
            cik = ciks.get(t)
            if cik is None:
                continue
            try:
                evs = _detect_new(t, cik, known[t], last_success_date)
            except Exception as e:
                result["failures"].append(f"{t}: detect {type(e).__name__}: {e}")
                continue
            if evs:
                new_events[t] = evs
        result["new_detected"] = sum(len(v) for v in new_events.values())
        if result["failures"]:
            result["status"] = "partial"
            _finish(state, result)
            return result
        if not new_events:
            result["status"] = "ok"
            state["last_success_at"] = _now_et().isoformat(timespec="seconds")
            result["tone_updated_at"] = state["last_success_at"]
            _finish(state, result)
            return result
        # ---- endpoint gate ------------------------------------------
        if not _endpoint_reachable():
            result["status"] = "unreachable"
            result["failures"].append(
                "DeepSeek endpoint unreachable via tunnel proxy "
                f"({BASE}); {result['new_detected']} new release(s) pending")
            _finish(state, result)
            return result
        # ---- fetch text + score --------------------------------------
        os.makedirs(PICKUP_INPUTS, exist_ok=True)
        scored = 0
        for t, evs in new_events.items():
            cik = ciks[t]
            for e in evs:
                if scored >= MAX_SCORE_PER_RUN:
                    result["failures"].append(
                        f"score budget {MAX_SCORE_PER_RUN} reached; "
                        f"{t} {e.accession} deferred to next run")
                    continue
                meta = {"accession": e.accession, "form": e.form,
                        "accepted_utc": e.accepted.isoformat(),
                        "filed": e.filed.isoformat(),
                        "reaction_date": e.reaction_date.isoformat(),
                        "items": e.items, "text": None, "text_chars": 0,
                        "truncated": False}
                try:
                    if e.form == "6-K":
                        if not edgar.classify_6k(cik, e, hv.transport,
                                                 hv.pacer, time.sleep):
                            _record_pickup_release(t, meta)
                            continue
                    text = language.fetch_release_text(
                        cik, e, hv.transport, hv.pacer, time.sleep)
                except Exception as ex:
                    result["failures"].append(
                        f"{t} {e.accession}: fetch {type(ex).__name__}: {ex}")
                    continue
                if text is None:
                    _record_pickup_release(t, meta)
                    result["new_no_text"] += 1
                    continue
                meta["text_chars"] = len(text)
                meta["truncated"] = len(text) > MAX_CHARS
                with open(f"{PICKUP_INPUTS}/{t}__{e.accession}.txt", "w") as f:
                    f.write(text[:MAX_CHARS])
                _record_pickup_release(t, meta)
                rel = {"accession": e.accession,
                       "reaction_date": e.reaction_date.isoformat(),
                       "truncated": meta["truncated"]}
                rec, err = _score_new((t, rel))
                if rec is None:
                    result["failures"].append(f"{t} {e.accession}: score {err}")
                    with open(scorer.FAIL, "a") as f:
                        f.write(json.dumps({"ticker": t,
                                            "accession": e.accession,
                                            "error": err,
                                            "via": "tone_pickup"}) + "\n")
                    continue
                _merge_record(rec)
                scored += 1
                if verbose:
                    print(f"pickup: scored {t} {e.accession} "
                          f"(reaction {e.reaction_date})", flush=True)
        result["new_scored"] = scored
        if result["failures"]:
            result["status"] = "partial"
        else:
            result["status"] = "ok"
            state["last_success_at"] = _now_et().isoformat(timespec="seconds")
            result["tone_updated_at"] = state["last_success_at"]
        _finish(state, result)
        return result
    except Exception as e:  # never raise into the snapshot build
        result["status"] = "error"
        result["failures"].append(f"pickup {type(e).__name__}: {e}")
        try:
            _finish(state, result)
        except Exception:
            pass
        return result


def _finish(state, result):
    state["last_run_at"] = _now_et().isoformat(timespec="seconds")
    state["last_status"] = result["status"]
    state["last_new_scored"] = result["new_scored"]
    state["last_new_detected"] = result["new_detected"]
    state["runs"] = int(state.get("runs") or 0) + 1
    _write_state(state)


if __name__ == "__main__":
    out = run_pickup(verbose=True)
    print(json.dumps(out, indent=1))
