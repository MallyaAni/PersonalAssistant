#!/usr/bin/env python3
"""Earnings-triggered off-cycle grade regrade (Ani, 2026-12-09).

When any company in the 56-name grading universe reports earnings, its
grade must reflect the print immediately — not wait for the next 07:39 /
16:10 daily close run. This is the standing mechanism for that directive
(the Dec 1 CRDO fix was a manual rule for HELD names only; this script
covers the whole universe, held or not).

How it works, per poll:
  1. Candidates = universe names with a COMPANY-VERIFIED earnings date
     in files/data/earnings_verified.json dated today or yesterday (ET).
     A Yahoo-sourced date in files/data/earnings_dates.json alone NEVER
     triggers (the 2026-11-30 CRDO failure). The verified file must carry
     the date before the print for the trigger to fire on time.
  2. For each candidate, detect new EDGAR 8-K Item 2.02 earnings
     releases via tone_pickup._detect_new (the same detection the daily
     snapshot runs use). A detection is recorded in the state file.
  3. When a candidate has a newly detected release, or a pending one
     whose last pickup attempt is >= 2h old, run the tone pickup
     (detect + DeepSeek-score the release) and rebuild the grades
     snapshot (build_grades_snapshot.py) — the same builder the daily
     runs use; no grade logic, threshold, veto or level is changed here.
  4. Compare the name's daily grade / conviction against its pre-print
     baseline and deliver exactly once per print:
       - grade moved -> the new grade + conviction + what moved it;
       - grade unmoved and no notice sent yet -> ONE pending notice
         naming the blocker (DeepSeek unreachable / no new close yet);
       - grade unmoved after a full post-print close AND the release is
         now scored -> ONE closure line (grade unchanged after the print).
     Otherwise silent.

Honest limits (do not work around them):
  * Grades are close-based. A tone record's reaction date is the session
    AFTER an after-close acceptance, so a same-evening rebuild cannot
    move the latest-close daily grade even with fresh tone — the grade
    can first move on the next close's row. The pending notice says so.
  * If DeepSeek is unreachable, no tone is scored and no tone data is
    invented. The snapshot rebuilds from the last completed tone layer
    and stays flagged tone_stale, per the standing rule.
  * The fundamental channel reads EDGAR companyfacts (10-Q/10-K XBRL);
    an 8-K's numbers reach it only when the 10-K is filed, weeks later.
    The 8-K reaches the grade through the tone layer, not fundamentals.
  * data/fundamentals/*.json is NOT a live input (only an old test
    script reads it); editing it changes no grade.

Delivery: ONLY delivery blocks go to stdout — the cron worker relays a
block verbatim to Ani and stays silent when stdout is empty. Status and
diagnostics go to stderr. Exit 0 on a clean evaluation; non-zero only
on unreadable inputs. State: hidden_files/offcycle-regrade-state.json.

Usage:
  .venv-grades/bin/python files/offcycle_regrade.py [--today YYYY-MM-DD]
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
FILES = os.path.dirname(os.path.abspath(__file__))
BASE = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis"
sys.path.insert(0, FILES)
sys.path.insert(0, f"{FILES}/repo_port")
sys.path.insert(0, f"{FILES}/h3-paper-trading")

GRADES_JSON = f"{FILES}/h3-paper-trading/grades.json"
VERIFIED = f"{FILES}/data/earnings_verified.json"
STATE_PATH = f"{BASE}/hidden_files/offcycle-regrade-state.json"
TONE_DIR = f"{FILES}/tone_layer_deepseek"
SNAPSHOT_SCRIPT = f"{FILES}/h3-paper-trading/build_grades_snapshot.py"

PICKUP_RETRY_MIN = 120  # re-attempt scoring a pending release at most hourly


def log(msg):
    print(f"offcycle_regrade: {msg}", file=sys.stderr)


def load_json(path):
    with open(path) as f:
        return json.load(f)


def save_json_atomic(path, doc):
    tmp = f"{path}.tmp"
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=1)
    os.replace(tmp, path)


def daily_grades_map():
    g = load_json(GRADES_JSON)
    out = {d["ticker"]: d for d in g.get("daily_grades", [])}
    return g, out


def tone_record_for(ticker, accession):
    try:
        doc = load_json(f"{TONE_DIR}/{ticker}.json")
    except Exception:
        return None
    for r in doc.get("records", []):
        if r.get("accession") == accession:
            return r
    return None


def rebuild_snapshot():
    """Run the daily snapshot builder. Returns (ok, stdout_tail)."""
    p = subprocess.run(
        [sys.executable, SNAPSHOT_SCRIPT],
        cwd=FILES, capture_output=True, text=True, timeout=1500)
    tail = (p.stdout or "").strip().splitlines()[-5:]
    if p.returncode != 0:
        log(f"snapshot rebuild FAILED rc={p.returncode}: "
            f"{(p.stderr or '').strip()[-500:]}")
        return False, tail
    log("snapshot rebuilt: " + " | ".join(tail))
    return True, tail


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--today", help="override today (YYYY-MM-DD, ET)")
    ap.add_argument("--dry-run", action="store_true",
                    help="detect + evaluate, never rebuild or write state")
    args = ap.parse_args(argv)

    try:
        verified = load_json(VERIFIED)
        snap, grades = daily_grades_map()
    except Exception as e:
        log(f"unreadable input: {e}")
        return 2

    import h3_paper_update as h
    import tone_pickup as tp

    today = (datetime.date.fromisoformat(args.today) if args.today
             else datetime.datetime.now(ET).date())
    window = {(today - datetime.timedelta(days=1)).isoformat(),
              today.isoformat()}

    candidates = []
    for t in h.UNIVERSE:
        for v in verified.get(t, []) or []:
            if v.get("date") in window:
                candidates.append((t, v["date"]))
    if not candidates:
        log(f"{today}: no verified print due (today/yesterday)")
        return 0

    try:
        state = load_json(STATE_PATH) if os.path.exists(STATE_PATH) else {}
    except Exception:
        state = {}
    pending = state.setdefault("prints", {})
    now_iso = datetime.datetime.now(ET).isoformat(timespec="seconds")

    # ---- detection (cheap: one EDGAR submissions fetch per candidate) --
    known = tp._known_accessions()
    ciks = tp.hv.cik_map()
    state_before = tp._read_state()
    lsd = None
    if state_before.get("last_success_at"):
        lsd = datetime.datetime.fromisoformat(
            state_before["last_success_at"]).date()
    newly_detected = []
    for ticker, edate in candidates:
        cik = ciks.get(ticker)
        if cik is None:
            log(f"{ticker}: no CIK in harvest map — cannot detect")
            continue
        try:
            evs = tp._detect_new(ticker, cik, known[ticker], lsd)
        except Exception as e:
            log(f"{ticker}: detection failed {type(e).__name__}: {e}")
            continue
        for e in evs:
            key = f"{ticker}|{edate}"
            entry = pending.get(key)
            if entry and entry.get("accession") == e.accession:
                continue
            g = grades.get(ticker, {})
            pending[key] = {
                "ticker": ticker, "earnings_date": edate,
                "accession": e.accession, "form": e.form,
                "reaction_date": e.reaction_date.isoformat(),
                "detected_at": now_iso,
                "baseline_grade": g.get("grade"),
                "baseline_conviction": g.get("conviction"),
                "baseline_close": snap.get("latest_close"),
                "pending_notice_delivered": False,
                "delivered": False,
                "last_pickup_attempt_at": None,
                "pickup_status": None,
            }
            newly_detected.append(key)
            log(f"{ticker}: detected {e.accession} ({e.form}, "
                f"reaction {e.reaction_date})")

    # ---- pickup + rebuild when something is new or retry is due -------
    todo = []
    for key, entry in pending.items():
        if entry.get("delivered"):
            continue
        last_try = entry.get("last_pickup_attempt_at")
        due_retry = (last_try is None or
                     (datetime.datetime.now(ET)
                      - datetime.datetime.fromisoformat(last_try))
                     >= datetime.timedelta(minutes=PICKUP_RETRY_MIN))
        if key in newly_detected or due_retry:
            todo.append(key)
    if todo and not args.dry_run:
        log(f"running tone pickup for {todo}")
        try:
            pickup = tp.run_pickup()
        except Exception as e:
            pickup = {"status": "error", "failures": [f"{type(e).__name__}: {e}"]}
        log(f"pickup status={pickup.get('status')} "
            f"detected={pickup.get('new_detected')} "
            f"scored={pickup.get('new_scored')}")
        for key in todo:
            pending[key]["last_pickup_attempt_at"] = now_iso
            pending[key]["pickup_status"] = pickup.get("status")
        ok, _ = rebuild_snapshot()
        if ok:
            snap, grades = daily_grades_map()
    elif todo:
        log(f"dry-run: would run pickup + rebuild for {todo}")

    # ---- delivery decisions -------------------------------------------
    for key, entry in pending.items():
        if entry.get("delivered"):
            continue
        ticker = entry["ticker"]
        g = grades.get(ticker, {})
        grade, conv = g.get("grade"), g.get("conviction")
        base_g, base_c = entry.get("baseline_grade"), entry.get("baseline_conviction")
        rec = tone_record_for(ticker, entry["accession"])
        latest_close = snap.get("latest_close")
        tone_stale = snap.get("tone_stale")
        changed = (grade != base_g or conv != base_c)
        if changed:
            facts = ""
            if rec:
                eps = rec.get("eps_usd")
                rev = rec.get("revenue_usd_m")
                bits = []
                if eps is not None:
                    bits.append(f"EPS ${eps:.2f}")
                if rev is not None:
                    bits.append(f"revenue ${rev:,.0f}M")
                if bits:
                    facts = " Print: " + ", ".join(bits) + "."
            # Grade-change WHY (Ani approved 2026-12-22): the row's
            # why compares prior completed session vs today, so it
            # only explains this move when its prior grade is the
            # baseline grade; otherwise say unavailable, never guess.
            why = ""
            if grade != base_g:
                row_why = g.get("grade_change_why")
                why = (" — " + row_why) if (
                    row_why and g.get("prior_grade") == base_g) else (
                    " — why unavailable — prior factor data wasn't stored")
            print(f"{ticker} regrade — {base_g} → {grade}{why} "
                  f"(conviction {base_c} → {conv}).{facts}"
                  + (" Tone is stale — fresh sentiment not yet scored."
                     if tone_stale else ""))
            entry["delivered"] = True
            entry["delivered_grade"] = grade
            entry["delivered_conviction"] = conv
            entry["delivered_at"] = now_iso
            log(f"{ticker}: DELIVERED grade change {base_g}->{grade}")
            continue
        if not entry.get("pending_notice_delivered"):
            blocker = []
            if entry.get("pickup_status") in ("unreachable", "partial", "error"):
                blocker.append(
                    "DeepSeek tone is unreachable — the release is detected "
                    "but not yet scored, so no fresh sentiment is in the grade")
            if latest_close and entry.get("reaction_date") \
                    and latest_close < entry["reaction_date"]:
                blocker.append(
                    "the print's reaction date is "
                    f"{entry['reaction_date']} — the grade can first move on "
                    "that session's close")
            why = "; ".join(blocker) if blocker else \
                "the print is detected and the grade is unchanged so far"
            print(f"{ticker} reported {entry['earnings_date']} (after the close) — "
                  f"grade still {grade} (conviction {conv}). {why[0].upper() + why[1:]}. "
                  f"I'll send the new grade as soon as it moves."
                  + (" Tone is stale." if tone_stale else ""))
            entry["pending_notice_delivered"] = True
            log(f"{ticker}: DELIVERED pending notice")
            continue
        # Closure: a full post-print close exists AND the release is scored.
        if (latest_close and entry.get("reaction_date")
                and latest_close >= entry["reaction_date"] and rec):
            print(f"{ticker} regrade — grade unchanged at {grade} "
                  f"(conviction {conv}) after the print.")
            entry["delivered"] = True
            entry["delivered_grade"] = grade
            entry["delivered_conviction"] = conv
            entry["delivered_at"] = now_iso
            log(f"{ticker}: DELIVERED unchanged-after-print closure")

    if not args.dry_run:
        save_json_atomic(STATE_PATH, state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
