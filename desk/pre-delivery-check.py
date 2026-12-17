#!/usr/bin/env python3
"""Pre-delivery guard for Ani's stock system (B1/B2/B3/B4/B5/S1/S2/S3/S4/S5).

Created 2026-12-09 after a full dashboard audit found nine failure
classes that had all reached Ani or the board uncaught:

  B1  Analyst strip showed jargon vote codes ("Fund +1, Tech -1,
      Val 0x3") with no reasoning.
  B2  EOD note stated SNDK Dec 9 close $93.54 (+4.26%) — internally
      contradictory; the true close is $93.42 (zones file last_close,
      +4.26% math from $89.60, overnight print -2.24% all agree).
  B3  Grade-change tracker re-baseline overwrote SNDK/MU/CRWV
      prior_grade to A, erasing the Dec 9 soft-veto B->A rule changes
      from the Today banner.
  B4  Catalyst displays showed past events (Dec 9 FOMC as upcoming)
      and Yahoo-only/unverified earnings dates (IREN, SNDK, COST, MU
      have no verified date in files/data/earnings_verified.json).
  B5  Peer-bar average construction unlabeled (the Dec 9 audit
      initially mis-computed the memory mean as 3.51x; the four
      shown bars 1.9/2.89/4.84/5.41 actually mean 3.76x — the
      guard verifies the math rather than assuming it. The builders
      average 7.7x still does not reproduce from the three shown
      bars 3.3/3.7/4.1.)
  S1  EV/Forward Sales figures (IREN 3.3x, history 14.9x, fair range
      $44.49-$122.22) have no auditable workspace source — no forward
      sales, shares, or EV anywhere in files/data/fundamentals/
      (trailing-only).
  S2  grade_actions_daily.json 5 days stale (Dec 4) while the board
      may read it.
  S3  SNDK trim zone cent drift ($94.35-$100.05 current file vs
      $94.34-$100.06 in alert text).
  S4  QQQ decision strip flickering (mixed holdings + benchmark
      sources).
  S5  NVDA grade A with negative conviction -0.139 unexplained
      (letter comes from analyst votes, conviction from ranks —
      reads as broken).

Doctrine: nothing quoted to Ani or shown on the board may disagree
with its own source of truth. This checker FAILS LOUDLY (exit 1,
findings printed) on each class. It never fixes data itself and it
never edits its own rules to silence a finding — fix the underlying
data or remove the offending content from the note/board, then re-run.

Usage (from the goal workspace):
  python3 files/pre-delivery-check.py [--as-of YYYY-MM-DD]
      [--note-file PATH] [--catalysts PATH] [--averages PATH]
      [--prior-closes PATH] [--scan-text PATH ...]

  --note-file      Draft EOD note (or any text to be delivered) to
                   scan for quoted closes, % changes and zone ranges.
  --catalysts      JSON list of catalysts as they will be displayed:
                   [{"date": "2026-12-10", "kind": "cpi"|"fomc"|
                   "jobs"|"ppi"|"earnings", "ticker": "ORCL",
                   "label": "...", "source": "..."}]
  --averages       JSON peer averages as displayed:
                   {"groups": {"memory": {"members": {"SNDK": 1.9, ...},
                   "average": 3.76, "construction": "mean"|"median"|
                   "weighted", "weights": {...}, "as_of": "2026-12-09"}}}
  --prior-closes   JSON {ticker: prior-session close} used to
                   recompute quoted % changes. Price CSVs on file are
                   stale; the run must supply the priors it used.

Checks that need no extra input run on the workspace data alone
(zones/grades freshness, overnight implied-close cross-check,
grade_actions freshness, valuation-source registry, analyst reasons,
Today-banner annotation, grade/conviction coherence, strip labels,
rich-flag peer-median self-consistency).

Wired into the delivery path (see files/pre-delivery-guard.md):
EOD cron step 0g (before the note is composed) and the daily
improvement run step 2B (mandatory, next to the level-freshness
guard). The dashboard refresh crons consult the state file this
script writes (hidden_files/pre-delivery-check-state.json).
"""
import argparse
import csv
import json
import math
import os
import re
import statistics
import sys
from datetime import date, datetime

GOAL = os.path.join(os.path.expanduser("~"), "workspace",
                    "goals", "daily-end-of-day-stock-analysis")
FILES = os.path.join(GOAL, "files")
HIDDEN = os.path.join(GOAL, "hidden_files")
ZONES = os.path.join(FILES, "zones_trendlines.json")
GRADES = os.path.join(FILES, "h3-paper-trading", "grades.json")
GRADE_REASONS = os.path.join(FILES, "h3-paper-trading",
                             "grade_reasons.json")
GRADE_ACTIONS = os.path.join(FILES, "h3-paper-trading",
                             "grade_actions_daily.json")
EARNINGS_VERIFIED = os.path.join(FILES, "data", "earnings_verified.json")
CATALYST_CAL = os.path.join(FILES, "h3-paper-trading",
                            "catalyst_calendar.json")
VALUATION_SOURCES = os.path.join(FILES, "data", "valuation-sources.json")
RICH_FLAG_LOG = os.path.join(FILES, "valuation-forward",
                             "rich-flag-log.csv")
TRACKER_SNAPS = os.path.join(HIDDEN, "deepmatter-tracking",
                             "snapshots.jsonl")
HOLDINGS = os.path.join(HIDDEN, "current-holdings.json")
STRIP_LABELS = os.path.join(HIDDEN, "strip-labels.json")
OVERNIGHT = os.path.join(HIDDEN, "overnight-prices.json")
STATE = os.path.join(HIDDEN, "pre-delivery-check-state.json")

MACRO_KINDS = ("fomc", "cpi", "jobs", "ppi")
# Analysts the live grade is built from. Four since 2026-12-10: the
# technical analyst was REMOVED by Ani's adoption of test #101, so the
# strip carries four reasons, not five. This is a definition update
# after an adopted rule change (like adding "sent" when the sentiment
# analyst was adopted) — the missing-reason check below still fires
# for every analyst in this set; nothing is silenced.
ANALYSTS = ("fund", "value", "rot", "sent")
PRICE_RE = re.compile(r"\$(\d{1,4}\.\d{2})")
PCT_RE = re.compile(r"([+\-−]?)\s*(\d{1,3}\.\d{1,2})\s*%")
ZONE_RANGE_RE = re.compile(
    r"\$(\d{1,4}\.\d{2})\s*[–—\-]\s*\$(\d{1,4}\.\d{2})")
TICKER_RE = re.compile(r"\b([A-Z]{2,6})\b")

findings = []


def note(kind, where, detail, fix):
    findings.append({"kind": kind, "where": where, "detail": detail,
                     "fix": fix})


def load_json(path):
    with open(path) as f:
        return json.load(f)


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def zone_pairs(zdata):
    """Every (lo, hi) edge pair in the current zones file, daily+weekly."""
    pairs = set()
    for t in zdata.get("tickers", {}).values():
        for key in ("support_zones", "resistance_zones", "inside_zone"):
            for z in t.get(key) or []:
                pairs.add((round(float(z["lo"]), 2),
                           round(float(z["hi"]), 2)))
        weekly = t.get("zones_weekly") or {}
        for key in ("support", "resistance"):
            for z in weekly.get(key) or []:
                pairs.add((round(float(z["lo"]), 2),
                           round(float(z["hi"]), 2)))
    return pairs


def check_freshness(zdata, gdata, as_of):
    # Zones freshness is a DATA date, not a build timestamp. The zones
    # builder runs the morning after the close, so generated_at is
    # routinely the day after the close it was built from — on Dec 10,
    # 2026 the file was built 07:43 ET from Dec 9 closes (per-ticker
    # as_of 2026-12-09 for 122/123 names; VIX alone reads Dec 10) and
    # the generated_at proxy flagged that fresh file. The proxy could
    # not be cleared by its own prescribed fix (rebuilding zones today
    # still dates the build today), so it tested the build clock, not
    # the data. The data date is the per-ticker as_of (bars[-1] date);
    # the modal as_of must equal the latest close. (Checker fix
    # Dec 10, 2026 — the check still fires when the zones data is
    # genuinely older than the latest close.)
    from collections import Counter
    as_ofs = [t.get("as_of") for t in (zdata.get("tickers") or {}).values()
              if t.get("as_of")]
    if as_ofs:
        mode, n_mode = Counter(as_ofs).most_common(1)[0]
        if mode != as_of.isoformat():
            note("freshness", "zones_trendlines.json",
                 f"zones data is as of {mode} ({n_mode}/"
                 f"{len(as_ofs)} tickers), latest close is {as_of}",
                 "Rebuild zones before quoting any level or close.")
    ggen = (gdata.get("generated_at") or "")[:10]
    if ggen and parse_date(ggen) < as_of:
        note("freshness", "grades.json",
             f"grades snapshot generated {ggen}, before latest close "
             f"{as_of}",
             "Re-run the grades snapshot (16:10 run) before delivery.")


def check_overnight_implied_close(zdata):
    """Overnight price + % vs close implies a close; it must agree
    with zones last_close. An independent cross-check on the close
    itself (B2: the zones build is not the only witness)."""
    if not os.path.exists(OVERNIGHT):
        return
    try:
        overnight = load_json(OVERNIGHT)
    except Exception as e:
        note("closes", "overnight-prices.json",
             f"unreadable: {e}", "Re-run the overnight price writer.")
        return
    for ticker, rec in (overnight.get("prices") or {}).items():
        # IRE has no separate overnight market: the writer records
        # IREN's price under IRE by design, so its implied close is
        # IREN's, not IRE's $0.70 last_close. Never compare it.
        if ticker == "IRE":
            continue
        price, pct = rec.get("price"), rec.get("pct_vs_prior_close")
        if price is None or pct is None or rec.get("error"):
            continue
        t = zdata.get("tickers", {}).get(ticker)
        if not t or t.get("last_close") is None:
            continue
        implied = price / (1.0 + pct / 100.0)
        if abs(implied - float(t["last_close"])) > 0.05:
            note("closes", f"overnight-prices.json:{ticker}",
                 f"overnight ${price} at {pct:+.2f}% implies close "
                 f"${implied:.2f}, but zones last_close is "
                 f"${float(t['last_close']):.2f}",
                 "One of the two closes is wrong — reconcile before "
                 "quoting either.")


def check_note_closes(note_text, zdata, prior_closes):
    """(B2) Every quoted close must equal zones last_close; every
    quoted % change must recompute from the supplied prior close.
    (S3) Every quoted zone range must exist verbatim in the zones
    file."""
    tickers = set(zdata.get("tickers", {}))
    pairs = zone_pairs(zdata)
    sentences = re.split(r"(?<=[.!?\n])\s+", note_text)
    for sent in sentences:
        # Zone ranges first (S3): any $lo-$hi pair must be a real zone.
        for m in ZONE_RANGE_RE.finditer(sent):
            pair = (round(float(m.group(1)), 2),
                    round(float(m.group(2)), 2))
            if pair not in pairs:
                note("zones", "note",
                     f"zone range ${pair[0]:.2f}-${pair[1]:.2f} "
                     f"quoted, but it is not a zone in the current "
                     f"zones file",
                     "Quote the range from zones_trendlines.json, "
                     "never from memory or an older alert.")
        # Closes and % changes (B2).
        syms = [(m.group(1), m.start())
                for m in TICKER_RE.finditer(sent)
                if m.group(1) in tickers]
        if not syms:
            continue
        for m in PRICE_RE.finditer(sent):
            # Skip prices that are part of a zone range.
            if ZONE_RANGE_RE.search(sent[max(0, m.start() - 12):
                                         m.end() + 12]):
                continue
            price = float(m.group(1))
            ticker = min(syms, key=lambda s: abs(s[1] - m.start()))[0]
            last = zdata["tickers"][ticker].get("last_close")
            if last is None:
                continue
            if abs(price - float(last)) > 0.005:
                note("closes", f"note:{ticker}",
                     f"note quotes {ticker} close ${price:.2f}, but "
                     f"zones last_close is ${float(last):.2f}",
                     "Correct the close to the zones file value "
                     "before sending.")
        for m in PCT_RE.finditer(sent):
            sign = -1.0 if m.group(1) in ("-", "−") else 1.0
            pct = sign * float(m.group(2))
            ticker = min(syms, key=lambda s: abs(s[1] - m.start()))[0]
            last = zdata["tickers"][ticker].get("last_close")
            if last is None:
                continue
            if prior_closes is None or ticker not in prior_closes:
                note("closes", f"note:{ticker}",
                     f"note quotes {ticker} {pct:+.2f}% with no "
                     f"prior close on file to recompute it from",
                     "Pass --prior-closes with the prior close, or "
                     "drop the % from the note.")
                continue
            prior = float(prior_closes[ticker])
            expect = (float(last) / prior - 1.0) * 100.0
            if abs(pct - expect) > 0.05:
                note("closes", f"note:{ticker}",
                     f"note quotes {ticker} {pct:+.2f}%, but "
                     f"${float(last):.2f} vs prior close "
                     f"${prior:.2f} recomputes to {expect:+.2f}%",
                     "Fix the % (or the close) so the note is "
                     "internally consistent.")
            # Pair consistency: the quoted % must also agree with
            # the quoted price in the same sentence. (Dec 9: SNDK
            # quoted $93.54 (+4.26%) is self-contradictory — $93.54
            # implies +4.40% — even though +4.26% is right for the
            # true $93.42 close.)
            quoted = [float(p.group(1)) for p in PRICE_RE.finditer(sent)]
            for qp in quoted:
                expect_q = (qp / prior - 1.0) * 100.0
                if abs(pct - expect_q) > 0.05:
                    note("closes", f"note:{ticker}",
                         f"note quotes {ticker} ${qp:.2f} "
                         f"({pct:+.2f}%), but ${qp:.2f} vs prior "
                         f"close ${prior:.2f} is {expect_q:+.2f}% — "
                         f"the price and the % disagree with each "
                         f"other",
                         "Fix the price or the % so the pair agrees.")


def check_scan_text(paths, zdata):
    """(S3) Zone ranges in any supplied extra text must match the
    zones file exactly — no cent drift from older copies."""
    pairs = zone_pairs(zdata)
    for path in paths:
        try:
            with open(path) as f:
                text = f.read()
        except Exception as e:
            note("zones", path, f"unreadable: {e}",
                 "Supply a readable file or drop it from --scan-text.")
            continue
        for m in ZONE_RANGE_RE.finditer(text):
            pair = (round(float(m.group(1)), 2),
                    round(float(m.group(2)), 2))
            if pair not in pairs:
                note("zones", path,
                     f"zone range ${pair[0]:.2f}-${pair[1]:.2f} is not "
                     f"a zone in the current zones file",
                     "Replace with the current zones file value.")


def allowed_catalysts(as_of):
    """Future-only catalyst set from verified sources only."""
    allowed = {}  # (date, kind, ticker|None) -> provenance
    cal = load_json(CATALYST_CAL)
    for kind in MACRO_KINDS:
        for d in cal.get(kind) or []:
            if parse_date(d) > as_of:
                allowed[(d, kind, None)] = "published macro calendar"
    verified = load_json(EARNINGS_VERIFIED)
    for ticker, entries in verified.items():
        if ticker.startswith("_"):
            continue
        for e in entries or []:
            d = e.get("date")
            if d and parse_date(d) > as_of:
                allowed[(d, "earnings", ticker)] = (
                    f"company-verified: {e.get('source', '')[:80]}")
    return allowed


def check_catalysts(display, as_of):
    """(B4) Displayed catalysts must be future-only and either
    company-verified (earnings) or on the published macro calendar.
    Yahoo-only dates never count."""
    allowed = allowed_catalysts(as_of)
    if display is None:
        return allowed
    for entry in display:
        d = entry.get("date")
        kind = entry.get("kind")
        ticker = entry.get("ticker")
        label = entry.get("label") or f"{kind} {d}"
        where = f"catalysts:{label}"
        if not d:
            note("catalysts", where, "entry has no date",
                 "Drop it or give it a verified date.")
            continue
        if parse_date(d) <= as_of:
            note("catalysts", where,
                 f"{d} is not in the future (latest close {as_of}) — "
                 f"a past event shown as upcoming",
                 "Remove it from every catalyst display.")
            continue
        if kind == "earnings":
            if (d, "earnings", ticker) not in allowed:
                note("catalysts", where,
                     f"{ticker} earnings {d} is not company-verified "
                     f"(no entry in earnings_verified.json)",
                     "Verify the date against the company's own "
                     "announcement and record it, or drop it — "
                     "Yahoo-only dates never display.")
        elif kind in MACRO_KINDS:
            if (d, kind, None) not in allowed:
                note("catalysts", where,
                     f"{kind} {d} is not on the published macro "
                     f"calendar in catalyst_calendar.json",
                     "Check the date against the published schedule "
                     "(federalreserve.gov / BLS) or drop it.")
        else:
            note("catalysts", where,
                 f"unknown catalyst kind {kind!r}",
                 "Use fomc/cpi/jobs/ppi/earnings.")
        src = (entry.get("source") or "").lower()
        if "yahoo" in src or "earnings_dates.json" in src:
            note("catalysts", where,
                 "source is Yahoo/earnings_dates.json — never a "
                 "display source",
                 "Replace with a company-verified date or drop it.")
    return allowed


def check_grade_actions(gdata, as_of):
    """(S2) grade_actions_daily.json must be as fresh as the latest
    close. Its builder hard-stops on the AMZN/NFLX history gap — a
    stale file must never be read as current."""
    if not os.path.exists(GRADE_ACTIONS):
        note("grade_actions", "grade_actions_daily.json",
             "file is missing", "Restore it or stop citing it.")
        return
    try:
        ga = load_json(GRADE_ACTIONS)
    except Exception as e:
        note("grade_actions", "grade_actions_daily.json",
             f"unreadable: {e}", "Rebuild it.")
        return
    gen = (ga.get("generated_at") or "")[:10]
    if not gen:
        note("grade_actions", "grade_actions_daily.json",
             "no generated_at stamp", "Rebuild it with a stamp.")
        return
    stale = (as_of - parse_date(gen)).days
    if stale > 0:
        note("grade_actions", "grade_actions_daily.json",
             f"generated {gen}, {stale} day(s) stale vs latest close "
             f"{as_of}",
             "Do not cite grade_actions-derived actions; use "
             "grades.json action fields. Fix the builder "
             "(AMZN/NFLX history decision) so it stops going stale.")


def check_peer_averages(averages, as_of, extract_reported=False):
    """(B5) Every displayed peer average must state its member set
    and construction, and the math must reproduce. Also checks the
    rich-flag log's recorded peer_median against its own members.
    When no extract was supplied and the caller already reported why
    (e.g. a stale peer-groups-latest.json), the 'no extract' finding
    is not repeated."""
    if averages is None:
        if not extract_reported:
            note("peer_averages", "averages",
                 "no peer-average extract supplied — the displayed "
                 "averages cannot be verified",
                 "Save the dashboard peerGroups extract "
                 "(getdashboard peerGroups[]) to a JSON file and pass "
                 "it with --averages, or regenerate "
                 "hidden_files/peer-groups-latest.json "
                 "(files/write_peer_groups_extract.py).")
    else:
        for group, spec in (averages.get("groups") or {}).items():
            members = spec.get("members") or {}
            value = spec.get("average")
            construction = spec.get("construction")
            where = f"averages:{group}"
            if not members:
                note("peer_averages", where, "no member set stated",
                     "List every name the average covers.")
                continue
            if value is None:
                note("peer_averages", where, "no average value",
                     "Supply the displayed average.")
                continue
            if construction not in ("mean", "median", "weighted"):
                note("peer_averages", where,
                     f"construction {construction!r} is not stated "
                     f"(mean/median/weighted)",
                     "Label how the average is built.")
                continue
            vals = [float(v) for v in members.values()]
            if construction == "mean":
                expect = sum(vals) / len(vals)
            elif construction == "median":
                expect = statistics.median(vals)
            else:
                weights = spec.get("weights") or {}
                if (not weights or
                        abs(sum(weights.values()) - 1.0) > 0.01):
                    note("peer_averages", where,
                         "weighted average without weights summing "
                         "to 1.0",
                         "Supply the weights.")
                    continue
                expect = sum(float(members[k]) * float(weights[k])
                             for k in members)
            if abs(float(value) - expect) > 0.01:
                note("peer_averages", where,
                     f"displayed average {value}x, but the {len(vals)} "
                     f"shown members recompute to {expect:.2f}x "
                     f"({construction})",
                     "Correct the average or the member set so the "
                     "math reproduces.")
    # Rich-flag log self-consistency: recorded peer_median must equal
    # the median of that date+group's member rows.
    if os.path.exists(RICH_FLAG_LOG):
        try:
            with open(RICH_FLAG_LOG, newline="") as f:
                rows = list(csv.DictReader(f))
        except Exception as e:
            note("peer_averages", "rich-flag-log.csv",
                 f"unreadable: {e}", "Rebuild the log.")
            rows = []
        if rows:
            latest = max(r["date"] for r in rows)
            by_group = {}
            for r in rows:
                if r["date"] == latest:
                    by_group.setdefault(r["peer_group"], []).append(r)
            for group, rs in by_group.items():
                vals = [float(r["ev_fwd_sales"]) for r in rs]
                recorded = {float(r["peer_median"]) for r in rs}
                med = statistics.median(vals)
                if len(recorded) != 1 or abs(list(recorded)[0] - med) > 0.01:
                    note("peer_averages", f"rich-flag-log.csv:{group}",
                         f"latest {latest}: recorded peer_median "
                         f"{sorted(recorded)} vs median of the "
                         f"{len(vals)} member rows {med:.2f}",
                         "Fix the log or the median computation — the "
                         "board's average must reproduce from its "
                         "members.")


def check_valuation_sources(as_of):
    """(S1) Every EV/Forward Sales figure must name a dated source.
    No forward sales, shares, or EV exist in the workspace — so until
    a source is recorded, the figures are unverifiable and must fail."""
    if not os.path.exists(VALUATION_SOURCES):
        note("valuation_source", "valuation-sources.json",
             "registry is missing — no EV/Forward Sales source is "
             "recorded anywhere",
             "Record the provider, as-of date and method in "
             "files/data/valuation-sources.json, or label the "
             "figures unverifiable / drop them.")
        return
    try:
        reg = load_json(VALUATION_SOURCES)
    except Exception as e:
        note("valuation_source", "valuation-sources.json",
             f"unreadable: {e}", "Repair the registry.")
        return
    entries = reg.get("entries") or []
    if not entries:
        note("valuation_source", "valuation-sources.json",
             "registry has no source entries — EV/Forward Sales "
             "figures on the board are currently unverifiable",
             "Record the provider, as-of date and method, or drop "
             "the figures.")
        return
    for e in entries:
        missing = [k for k in ("provider", "as_of", "method",
                               "coverage", "metric") if not e.get(k)]
        if missing:
            note("valuation_source", "valuation-sources.json",
                 f"entry {e} is missing {missing}",
                 "Complete the entry or remove it.")
            continue
        if parse_date(e["as_of"]) < as_of:
            # Source may be up to 30 days old; older is stale.
            if (as_of - parse_date(e["as_of"])).days > 30:
                note("valuation_source", "valuation-sources.json",
                     f"entry from {e['provider']} is dated "
                     f"{e['as_of']}, over 30 days old",
                     "Refresh the source or re-date the figures.")


def check_analyst_reasons(gdata):
    """(B1) The strip must carry one plain-language reason per
    analyst, not vote codes alone. Also flags (S5) grade/conviction
    divergences, which the reasons must explain."""
    companion = {}
    if os.path.exists(GRADE_REASONS):
        try:
            companion = load_json(GRADE_REASONS)
        except Exception as e:
            note("analyst_reasons", "grade_reasons.json",
                 f"unreadable: {e}", "Repair the companion file.")
    rows = gdata.get("daily_grades") or []
    missing = []
    for row in rows:
        ticker = row.get("ticker")
        reasons = row.get("reasons") or companion.get(ticker) or {}
        bad = []
        for a in ANALYSTS:
            text = reasons.get(a)
            if not isinstance(text, str) or len(text.strip()) < 20:
                bad.append(a)
            elif re.fullmatch(r"[+\-−]?[01](\s*[x×]\s*3)?", text.strip()):
                bad.append(a + "(code-only)")
        if bad:
            missing.append((ticker, bad))
        # (S5) grade/conviction divergence needs an explanation.
        # Corrected 2026-12-10: a divergence whose analyst reasons
        # already explain it (joined reason text names both the
        # "vote" and the "rank" basis) is explained, not a finding —
        # the check still fires on any unexplained divergence.
        grade, conv = row.get("grade"), row.get("conviction")
        divergent = (
            (grade in ("A", "A+") and isinstance(conv, (int, float))
             and conv < 0)
            or (grade in ("B", "C", "D") and isinstance(conv, (int, float))
                and conv >= 1.5))
        if divergent:
            joined = " ".join(str(v) for v in reasons.values()).lower()
            explained = "vote" in joined and "rank" in joined
            if not explained:
                note("coherence", f"grades.json:{ticker}",
                     f"{ticker} grade {grade} with conviction {conv} "
                     f"— a trader reads this as broken (letter comes "
                     f"from analyst votes, conviction from ranks), and "
                     f"the analyst reasons do not explain it",
                     "Explain the divergence in the analyst reasons; "
                     "until the reasons exist, do not present grade "
                     "and conviction side by side without the "
                     "explanation.")
    if missing:
        shown = ", ".join(f"{t} ({'/'.join(b)})"
                            for t, b in missing[:10])
        note("analyst_reasons", "grades.json",
             f"{len(missing)} ticker(s) lack a plain-language reason "
             f"for every analyst: {shown}"
             + (" ..." if len(missing) > 10 else ""),
             "Emit one reason sentence per analyst from the grade "
             "builder (business doing / cheap vs peers / leading or "
             "lagging its basket / what the last earnings release "
             "said) into grades.json `reasons` or "
             "grade_reasons.json. No +1/0/-1 codes, no '0x3'.")


def check_today_banner(gdata, as_of):
    """(B3) Grade changes between tracker snapshots must be
    annotated, and a re-baseline that overwrites prior_grade must
    preserve the pre-rule grade in grades.json — otherwise the Today
    banner can no longer show or label the move."""
    if not os.path.exists(TRACKER_SNAPS):
        note("today_banner", "snapshots.jsonl",
             "tracker snapshot file is missing",
             "Restore the grade-change tracker feed.")
        return
    snaps = []
    for line in open(TRACKER_SNAPS):
        line = line.strip()
        if line:
            snaps.append(json.loads(line))
    by_date = {}
    for s in snaps:
        by_date[s.get("desk_as_of")] = s  # last entry per date wins
    dates = sorted(d for d in by_date if d)
    if len(dates) < 2:
        return
    prev, latest = by_date[dates[-2]], by_date[dates[-1]]
    prev_g, latest_g = prev.get("grades") or {}, latest.get("grades") or {}
    annotation = latest.get("source") or ""
    changed = {}
    for t, g in latest_g.items():
        pg = prev_g.get(t)
        if pg is not None and g is not None and g != pg:
            changed[t] = (pg, g)
    for t, (pg, g) in sorted(changed.items()):
        if t not in annotation:
            note("today_banner", "snapshots.jsonl",
                 f"{t} changed {pg} -> {g} between {dates[-2]} and "
                 f"{dates[-1]} but the latest snapshot annotation "
                 f"does not name it",
                 "Name every grade change in the snapshot annotation "
                 "so the banner can show and label it.")
    crossings = gdata.get("rule_change_crossings") or []
    by_ticker = {c.get("ticker"): c for c in crossings
                 if isinstance(c, dict)}
    current = {r["ticker"]: r for r in gdata.get("daily_grades") or []}
    for t, (pg, g) in sorted(changed.items()):
        row = current.get(t)
        if row is None:
            continue
        # prior_grade overwritten to the new grade = re-baseline
        # erased the evidence; the pre-rule grade must be preserved.
        if row.get("prior_grade") == g:
            c = by_ticker.get(t)
            if not c or c.get("from") != pg or c.get("to") != g:
                note("today_banner", "grades.json",
                     f"{t} was restated {pg} -> {g} (rule change) "
                     f"but grades.json prior_grade is already {g} "
                     f"and no rule_change_crossings entry preserves "
                     f"the pre-rule grade",
                     "Add a rule_change_crossings entry {ticker, "
                     "from, to, rule, date} so the Today banner can "
                     "show and label the crossing as a rule change, "
                     "not a market upgrade.")
    # A crossing belongs to the diff whose later date is the
    # crossing's date. Without the date scope, every future market
    # move on a crossing ticker fails the gate: on Dec 10, 2026 the
    # Dec 9 soft-veto entries would flag the moment SNDK/MU/CRWV
    # move by market, and the Dec 10 technical-removal entries the
    # same — on data that correctly records the rule changes. Only
    # the latest entry per ticker is current (same-close stacked
    # rule changes — soft veto Dec 9 + technical removal Dec 10,
    # both on the Dec 9 close — supersede by append; the Dec 9
    # entries stay in the file as history). (Checker fix Dec 10,
    # 2026 — the check still fires when a crossing disagrees with
    # the diff it belongs to.)
    latest_by_ticker = {}
    for c in crossings:
        if isinstance(c, dict) and c.get("ticker"):
            latest_by_ticker[c["ticker"]] = c
    latest_date = dates[-1] if dates else None
    for t, c in sorted(latest_by_ticker.items()):
        if c.get("date") != latest_date:
            continue
        if t in changed and (c.get("from"), c.get("to")) != changed[t]:
            note("today_banner", "grades.json",
                 f"rule_change_crossings for {t} says "
                 f"{c.get('from')} -> {c.get('to')}, but the tracker "
                 f"diff is {changed[t][0]} -> {changed[t][1]}",
                 "Correct the crossing record to the tracker diff.")


def check_strip_labels(gdata):
    """(S4) A graded ticker with no position must be labeled
    benchmark-only in the strip, never shown as a holding. IRE is a
    tag on IREN, never its own strip."""
    holdings = load_json(HOLDINGS).get("tickers") or {}
    # Only a ticker IN the holdings file with no securities can
    # appear on a holdings-driven strip without being a holding
    # (S4: QQQ). Universe names that are simply not held are not on
    # the strip at all and need no label.
    non_held = set()
    for t, note_text in holdings.items():
        if isinstance(note_text, str) and "NO SECURITIES" in note_text:
            non_held.add(t)
    graded = {r["ticker"] for r in gdata.get("daily_grades") or []}
    labels = {}
    if os.path.exists(STRIP_LABELS):
        try:
            labels = load_json(STRIP_LABELS)
        except Exception as e:
            note("strip_labels", "strip-labels.json",
                 f"unreadable: {e}", "Repair the labels file.")
    else:
        note("strip_labels", "strip-labels.json",
             "labels file is missing — non-held graded tickers "
             "cannot be labeled benchmark-only",
             "Create hidden_files/strip-labels.json mapping each "
             "non-held graded ticker to a benchmark label.")
    for t in sorted(non_held & graded):
        label = labels.get(t, "")
        if "benchmark" not in str(label).lower():
            note("strip_labels", f"strip-labels.json:{t}",
                 f"{t} is graded but holds no securities and has no "
                 f"benchmark label — the strip can flicker it in as "
                 f"a holding",
                 "Label it benchmark/risk-off (never a holding) in "
                 "strip-labels.json, and make the strip read one "
                 "deterministic source.")
    if "IRE" in graded:
        note("strip_labels", "grades.json:IRE",
             "IRE is graded — it must be a tag on IREN, never its "
             "own strip or grade",
             "Remove IRE from the graded universe; keep it as a tag "
             "on IREN.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--note-file", default=None)
    ap.add_argument("--catalysts", default=None)
    ap.add_argument("--averages", default=None)
    ap.add_argument("--prior-closes", default=None)
    ap.add_argument("--scan-text", action="append", default=[])
    args = ap.parse_args()

    try:
        zdata = load_json(ZONES)
        gdata = load_json(GRADES)
    except Exception as e:
        print(json.dumps({"ok": False, "findings": [
            {"kind": "load", "where": "zones/grades",
             "detail": str(e), "fix": "Restore the file."}]}, indent=1))
        return 1
    as_of = parse_date(args.as_of) if args.as_of else parse_date(
        gdata.get("latest_close"))

    # PARITY RULE (Ani, Dec 12 2026): desk snapshot must 100% match sources.
    import subprocess as _sp
    _pc = os.path.expanduser("~/workspace/stock-system/scripts/parity-check.py")
    if os.path.exists(_pc):
        _r = _sp.run([sys.executable, _pc], capture_output=True, text=True)
        if _r.returncode != 0:
            note("desk-parity", "desk.deep-matter.com snapshot",
                 (_r.stdout or _r.stderr).strip()[:500],
                 "Rebuild desk (build-desk-site.py), re-run parity-check.py; "
                 "mismatch blocks delivery/publish until fixed.")
    check_freshness(zdata, gdata, as_of)
    check_overnight_implied_close(zdata)

    note_text = None
    if args.note_file:
        with open(args.note_file) as f:
            note_text = f.read()
        prior = None
        if args.prior_closes:
            prior = load_json(args.prior_closes)
        check_note_closes(note_text, zdata, prior)
    if args.scan_text:
        check_scan_text(args.scan_text, zdata)

    display = None
    if args.catalysts:
        display = load_json(args.catalysts)
    allowed = check_catalysts(display, as_of)

    # Two-sided catalyst framing (Ani, Dec 16, 2026): a verdict on a
    # name with a catalyst inside 7 days must state event+date,
    # upside case, downside case, what outcome changes the call, and
    # sizing — before the verdict. One-sided framing blocks delivery
    # (Dec 15 SNDK/MU failure). See files/catalyst_call_guard.py.
    if note_text:
        sys.path.insert(0, FILES)
        from catalyst_call_guard import (check_call_text,
                                         load_catalysts)
        for f in check_call_text(note_text, load_catalysts(display),
                                 as_of):
            note(f["kind"], f["where"], f["detail"], f["fix"])

    # Downside-support framing (Ani-authorized, Dec 17, 2026): when
    # first daily support sits >10% below the close but nearer
    # references exist in the zones file (daily pivot/S1/S2, weekly
    # inside-zone low, nearer weekly support), downside/support
    # framing must cite a nearer reference first and label the far
    # daily zone deeper. Citing only the daily zone overstates the
    # air pocket (Dec 17 SNDK: $64.62-$69.82 cited, $90.48/$88.38/
    # $83.79 skipped). See files/downside_support_guard.py.
    if note_text:
        sys.path.insert(0, FILES)
        from downside_support_guard import (
            check_downside_support_text)
        for f in check_downside_support_text(note_text, zdata):
            note(f["kind"], f["where"], f["detail"], f["fix"])
    check_grade_actions(gdata, as_of)

    averages = None
    extract_reported = False
    if args.averages:
        averages = load_json(args.averages)
    else:
        # Default: hidden_files/peer-groups-latest.json, regenerated
        # from the rich-flag log by files/write_peer_groups_extract.py
        # (the EOD cron step 0g writes the same shape from the
        # getdashboard payload). It counts only when its as_of is the
        # latest close — a stale extract is reported, not trusted.
        default_path = os.path.join(HIDDEN, "peer-groups-latest.json")
        if os.path.exists(default_path):
            try:
                cand = load_json(default_path)
            except Exception as e:
                cand = None
                note("peer_averages", "peer-groups-latest.json",
                     f"unreadable: {e}",
                     "Regenerate the extract "
                     "(files/write_peer_groups_extract.py).")
                extract_reported = True
            if cand is not None:
                if cand.get("as_of") == as_of.isoformat():
                    averages = cand
                else:
                    note("peer_averages", "peer-groups-latest.json",
                         f"extract is dated {cand.get('as_of')}, not "
                         f"the latest close {as_of}",
                         "Regenerate the extract "
                         "(files/write_peer_groups_extract.py) or pass "
                         "--averages with tonight's extract.")
                    extract_reported = True
    check_peer_averages(averages, as_of, extract_reported)
    check_valuation_sources(as_of)
    check_analyst_reasons(gdata)
    check_today_banner(gdata, as_of)
    check_strip_labels(gdata)

    by_kind = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
    summary = {
        "as_of": as_of.isoformat(),
        "zones_as_of": (zdata.get("generated_at") or "")[:10],
        "grades_latest_close": gdata.get("latest_close"),
        "allowed_upcoming_catalysts": len(allowed),
        "findings": findings,
        "findings_by_kind": by_kind,
        "ok": not findings,
    }
    print(json.dumps(summary, indent=1))
    state = {
        "run_at_et": datetime.now().isoformat(timespec="seconds"),
        "as_of": as_of.isoformat(),
        "ok": not findings,
        "findings_count": len(findings),
        "findings_by_kind": by_kind,
    }
    try:
        with open(STATE, "w") as f:
            json.dump(state, f, indent=1)
    except Exception:
        pass
    if findings:
        print(f"\nPRE-DELIVERY CHECK FAILED: {len(findings)} finding(s) "
              f"across {len(by_kind)} kind(s). Do not deliver the note "
              f"or refresh the board until each is fixed or the "
              f"offending content is removed and the check re-run.",
              file=sys.stderr)
        return 1
    print("\nPRE-DELIVERY CHECK PASSED: closes reconcile, catalysts "
          "are future-only and verified, zones are single-source, "
          "grade actions are fresh, averages reproduce, valuation "
          "has a named source, analyst reasons exist, the Today "
          "banner can show rule changes, and strips are labeled.",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
