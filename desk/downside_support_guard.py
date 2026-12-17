#!/usr/bin/env python3
"""Downside-support framing guard (Ani-authorized, Dec 17, 2026).

The failure this prevents: Dec 17, 2026 Buddy told Ani SNDK
"support is far below" citing the first daily support zone
$64.62-$69.82 — 24.1% below the $92.01 close. That zone comes only
from confirmed 5-bar fractal swing lows; in congestion (14 of the
prior 20 sessions traded through $85-$92) repeated lows never become
swing lows, so the builder shows air where price actually traded for
weeks. The nearer references were in the same zones file: daily
pivot $90.48, S1 $88.38, weekly inside-zone low $83.79. Citing only
the daily zone overstated the air pocket. See
~/workspace/proactivity/sndk-support-gap-2026-12-17.md.

Rule: for each ticker mentioned in the draft with downside/support
language (support, floor, downside, air, drop to, falls to, ...),
when the first daily support zone's hi is >10% below last_close AND
nearer references exist in zones_trendlines.json, the draft must
cite at least one nearer reference BEFORE any citation of the far
daily zone, and if the far zone is cited it must be labeled deeper
(deeper / further below / only if ... fails / ...). Blocked:
  - downside framing citing only the far daily zone,
  - the far zone cited as the first/only downside (nearer reference
    cited only after it, or not at all),
  - downside framing citing no nearer reference at all,
  - far zone cited (even after a nearer reference) with no deeper
    label.
Passes: no downside language for the ticker, first daily support
within 10% of the close, no nearer reference in the file, or a
nearer reference cited (alone, or first with the far zone labeled
deeper).

Nearer references (all must sit strictly between the far zone's hi
and last_close — a reference at or below the far zone is not
nearer): pivots_day p / s1 / s2 below the close, zones_weekly
inside-zone lo, and zones_weekly support zones lying entirely
nearer than the far daily zone (lo above its hi). A weekly support
zone overlapping the far daily zone is the same floor, not a nearer
reference — SNDK weekly $57.79-$71.46 vs daily $64.62-$69.82 does
not count; its nearer references are $90.48 / $88.38 / $84.76 /
$83.79. A citation matches a
reference (or the far zone's lo/hi, or any price inside the far
zone) within tolerance max($0.50, 1% of the reference), so rounded
quotes ("$90 pivot", "$88 S1") count. A price matching both a nearer
reference and the far zone counts as whichever it is closer to.

Attribution: text is split into segments (lines / sentences /
semicolons). Downside language and price citations in a segment are
attributed to the tickers named in that segment, or to the most
recently named ticker when the segment names none — so a nearer
citation in another ticker's section does not satisfy this ticker,
and downside language about another name does not trigger this one.

This is framing only: no level, grade, or alert changes. Like the
catalyst guard it cannot judge whether the framing is good analysis,
only that the nearer references are not skipped.

Usage:
  python3 files/downside_support_guard.py --text-file draft.md
      [--zones zones_trendlines.json]
  echo "call text" | python3 files/downside_support_guard.py --stdin

Exit 0 = pass. Exit 1 = blocked framing; findings JSON on stdout.
"""
import argparse
import json
import os
import re
import sys

GOAL = os.path.join(os.path.expanduser("~"), "workspace",
                    "goals", "daily-end-of-day-stock-analysis")
FILES = os.path.join(GOAL, "files")

FAR_GAP_PCT = 10.0  # first daily support hi >10% below close = far

DOWNSIDE_RE = re.compile(
    r"\b(support|supports|floor|downside|air|air pocket|"
    r"drop(s|ped)? to|fall(s|en)? to|slide(s)? to|tumble(s)? to|"
    r"sink(s)? to|room to fall|nothing below|no floor|"
    r"far below|deep below|gap(s|ped)? down to)\b", re.I)
# Label that marks the far zone as the deeper floor, not the first
# downside. Searched in a window around the far-zone citation.
DEEPER_RE = re.compile(
    r"\b(deeper|deep floor|further (below|down)|only if|"
    r"if .{0,40}(fails|breaks|lost|gives way)|last resort|"
    r"ultimate floor|below that|beneath that|under that)\b", re.I)
TICKER_RE = re.compile(r"\b([A-Z]{2,6})\b")
# A price citation: $-prefixed (rounded ok) or a bare decimal.
# Bare integers are share counts / dates / percents too often.
PRICE_RE = re.compile(
    r"\$\s*(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"|(?<![\d$.])(\d{1,3}(?:,\d{3})+\.\d+|\d+\.\d+)(?![\d%])")
SEGMENT_SEP_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])|\n+|;\s*")


def load_zones(path=None):
    """Zones data. Default: zones_trendlines.json beside this module
    (true in both homes: goal files/ and stock-system/desk/), else
    the goal files/ copy."""
    if path:
        with open(path) as f:
            return json.load(f)
    beside = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "zones_trendlines.json")
    for cand in (beside, os.path.join(FILES, "zones_trendlines.json")):
        if os.path.exists(cand):
            with open(cand) as f:
                return json.load(f)
    raise FileNotFoundError("zones_trendlines.json not found beside "
                            "downside_support_guard.py or in " + FILES)


def _tol(ref):
    return max(0.50, 0.01 * abs(ref))


def nearer_references(t, far_hi, last_close):
    """[(label, value)] nearer than the far daily zone, nearest
    first. Only references strictly between far_hi and last_close."""
    refs = []
    piv = t.get("pivots_day") or {}
    for key, label in (("p", "daily pivot"), ("s1", "S1"),
                       ("s2", "S2")):
        v = piv.get(key)
        if isinstance(v, (int, float)):
            refs.append((label, float(v)))
    weekly = t.get("zones_weekly") or {}
    for z in weekly.get("inside") or []:
        if isinstance(z.get("lo"), (int, float)):
            refs.append(("weekly inside-zone low", float(z["lo"])))
    for z in weekly.get("support") or []:
        # Only a weekly support zone lying entirely nearer than the
        # far daily zone counts; one overlapping it is the same
        # floor (SNDK weekly $57.79-$71.46 vs daily $64.62-$69.82).
        if not (isinstance(z.get("lo"), (int, float))
                and float(z["lo"]) > far_hi):
            continue
        for edge in ("hi", "lo"):
            if isinstance(z.get(edge), (int, float)):
                refs.append((f"weekly support {edge}",
                             float(z[edge])))
    refs = [(label, v) for label, v in refs
            if far_hi < v < last_close]
    # Dedupe identical values, keep first label; nearest first.
    seen, out = set(), []
    for label, v in sorted(refs, key=lambda r: -r[1]):
        if round(v, 2) in seen:
            continue
        seen.add(round(v, 2))
        out.append((label, v))
    return out


def _segments(text):
    """[(start_offset, segment_text)] split on lines, sentences,
    semicolons. Decimals ($90.48) never split: a sentence break
    needs whitespace + capital after the punctuation."""
    segs, pos = [], 0
    for m in SEGMENT_SEP_RE.finditer(text):
        if m.start() > pos:
            segs.append((pos, text[pos:m.start()]))
        pos = m.end()
    if pos < len(text):
        segs.append((pos, text[pos:]))
    return segs


def _attribute(text, tickers):
    """Per ticker: downside-language positions and price citations
    [(pos, value)], attributed by segment (see module docstring)."""
    per = {t: {"downside": [], "prices": []} for t in tickers}
    current = None
    for start, seg in _segments(text):
        named = [m.group(1) for m in TICKER_RE.finditer(seg)
                 if m.group(1) in tickers]
        targets = named or ([current] if current else [])
        if named:
            current = named[-1]
        if not targets:
            continue
        downside = [start + m.start()
                    for m in DOWNSIDE_RE.finditer(seg)]
        prices = []
        for m in PRICE_RE.finditer(seg):
            raw = m.group(1) or m.group(2)
            prices.append((start + m.start(),
                           float(raw.replace(",", ""))))
        for t in targets:
            per[t]["downside"].extend(downside)
            per[t]["prices"].extend(prices)
    return per


def _classify(value, refs, far_lo, far_hi):
    """'nearer', 'far', or None for one cited price. A price
    matching both counts as whichever reference it is closer to
    (low-priced names: $0.50 tolerance spans pivot and zone)."""
    near_dist = min((abs(value - v) for _, v in refs
                     if abs(value - v) <= _tol(v)), default=None)
    if far_lo <= value <= far_hi:
        far_dist = 0.0
    else:
        edge = far_lo if value < far_lo else far_hi
        far_dist = abs(value - edge)
        if far_dist > _tol(edge):
            far_dist = None
    if near_dist is None and far_dist is None:
        return None
    if far_dist is None:
        return "nearer"
    if near_dist is None:
        return "far"
    return "nearer" if near_dist < far_dist else "far"


def check_downside_support_text(text, zdata):
    """Return findings list. Empty = pass."""
    findings = []
    if not text:
        return findings
    tickers = zdata.get("tickers") or {}
    per = _attribute(text, set(tickers))
    for ticker in sorted(per):
        info = per[ticker]
        if not info["downside"]:
            continue
        t = tickers[ticker]
        last_close = t.get("last_close")
        zones = t.get("support_zones") or []
        if not isinstance(last_close, (int, float)) or not zones:
            continue
        far = zones[0]
        far_lo, far_hi = float(far["lo"]), float(far["hi"])
        gap_pct = (last_close - far_hi) / last_close * 100.0
        if gap_pct <= FAR_GAP_PCT:
            continue
        refs = nearer_references(t, far_hi, float(last_close))
        if not refs:
            continue
        nearer_pos = far_pos = None
        for pos, value in sorted(info["prices"]):
            kind = _classify(value, refs, far_lo, far_hi)
            if kind == "nearer" and nearer_pos is None:
                nearer_pos = pos
            elif kind == "far" and far_pos is None:
                far_pos = pos
        problems = []
        if nearer_pos is None:
            problems.append(
                "no nearer reference cited ("
                + ", ".join(f"${v:.2f} {label}" for label, v in refs)
                + ")")
        elif far_pos is not None and far_pos < nearer_pos:
            problems.append(
                "far daily zone cited before any nearer reference "
                "(far zone framed as the first downside)")
        if far_pos is not None:
            window = text[max(0, far_pos - 160):far_pos + 80]
            if not DEEPER_RE.search(window):
                problems.append(
                    "far daily zone cited without a deeper label "
                    "(say 'deeper floor' / 'only if ... fails')")
        if problems:
            findings.append({
                "kind": "downside_support_framing",
                "where": ticker,
                "detail": (
                    f"{ticker} downside/support framing: first daily "
                    f"support ${far_lo:.2f}-${far_hi:.2f} is "
                    f"{gap_pct:.1f}% below the ${last_close:.2f} "
                    f"close, but nearer references exist in the "
                    f"zones file — " + "; ".join(problems) + ". "
                    "Citing only the daily zone overstates the air "
                    "pocket (Dec 17, 2026 SNDK $90 support gap)."),
                "fix": (
                    "Cite a nearer reference first ("
                    + ", ".join(f"${v:.2f} {label}"
                                for label, v in refs)
                    + f"), then label ${far_lo:.2f}-${far_hi:.2f} "
                    "the deeper floor only if the nearer band "
                    "fails."),
            })
    return findings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-file", default=None)
    ap.add_argument("--stdin", action="store_true")
    ap.add_argument("--zones", default=None)
    args = ap.parse_args()
    if args.stdin:
        text = sys.stdin.read()
    elif args.text_file:
        with open(args.text_file) as f:
            text = f.read()
    else:
        ap.error("pass --text-file or --stdin")
    findings = check_downside_support_text(text, load_zones(args.zones))
    print(json.dumps({"ok": not findings, "findings": findings},
                     indent=1))
    if findings:
        print("\nDOWNSIDE-SUPPORT GUARD FAILED: downside framing "
              "skips the nearer references. Cite them first and "
              "label the daily zone deeper; do not deliver as-is.",
              file=sys.stderr)
        return 1
    print("\nDOWNSIDE-SUPPORT GUARD PASSED.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
