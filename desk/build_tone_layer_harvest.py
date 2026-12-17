#!/usr/bin/env python3
"""
Test #41 — EDGAR earnings-release harvest for the sentiment (tone) layer.

Mirrors the repo (github.com/MallyaAni/PersonalAssistant) pipeline using the
VENDORED repo modules in repo_port/ (verbatim copies):
  - events: backend.market.edgar.parse_submissions_block over the SEC
    submissions feed (recent + older blocks): 8-K with item 2.02; 6-K only
    for edgar.RESULTS_6K_ISSUERS CIKs, admitted only when the repo's
    classify_6k / results_headline accepts the release text.
  - release text: backend.market.language.fetch_release_text (EX-99.1 via
    the filing index page; 6-K main-document fallback with cover stripped).
  - reaction_date: EarningsEvent.reaction_date (acceptance in New York;
    +1 calendar day when accepted at/after 16:00 ET).

Registered harvest window (experiment-register #41): filings filed on or
after 2022-01-01. Resumable: a ticker whose output JSON exists is skipped
unless --force. SEC pacing via the repo's Pacer (0.15s) shared across all
requests; transport is the repo's sec_transport (curl_cffi).

Outputs per ticker:
  tone_layer/<T>_releases.json  — events + full release text
  tone_layer/inputs/<T>__<accession>.txt — scoring input: the release text
  truncated to the reader's MAX_CHARS (24,000), as release_tone.py does.
"""
import json, os, sys, time, datetime
import urllib.request

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
sys.path.insert(0, FILES + "/repo_port")
from backend.market import edgar, language  # vendored repo modules

OUT = FILES + "/tone_layer"
INP = OUT + "/inputs"
os.makedirs(INP, exist_ok=True)

UNIVERSE = ['IREN', 'QQQ', 'WULF', 'CIFR', 'CORZ', 'APLD', 'NBIS', 'CRWV', 'MSFT',
            'AAPL', 'ANET', 'SNPS', 'CDNS', 'GOOGL', 'META', 'TSM', 'ETN', 'COHR', 'GLW',
            'AMD', 'AVGO', 'NVDA', 'MU', 'STX', 'WDC', 'SNDK', 'LRCX', 'ASML',
            'PLTR', 'ORCL', 'AMAT', 'KLAC', 'CRDO', 'CLS', 'KO', 'PG', 'JNJ',
            'NEE', 'HD', 'WMT', 'GE', 'COST', 'LIN', 'LLY', 'SCHD', 'JPM', 'UNH',
            'SLB', 'COP', 'EOG', 'CVX', 'XOM', 'CAT', 'XLE', 'ARM', 'AMZN', 'NFLX']
SINCE = datetime.date(2022, 1, 1)
MAX_CHARS = 24000  # release_tone.py MAX_CHARS

pacer = edgar.Pacer()  # repo pacing, 0.15s
transport = edgar.sec_transport


def get_json(url):
    return edgar._get_json(url, transport, pacer, time.sleep)


def cik_map():
    path = "/tmp/company_tickers.json"
    if not os.path.exists(path):
        req = urllib.request.Request(
            "https://www.sec.gov/files/company_tickers.json",
            headers={"User-Agent": "AniOS research REDACTED@example.com"})
        with urllib.request.urlopen(req, timeout=60) as r:
            open(path, "wb").write(r.read())
    payload = json.load(open(path))
    return edgar.parse_cik_map(payload)


def harvest(ticker, cik):
    """Return (releases, stats) for one ticker, repo event rules + window."""
    payload = get_json(edgar._SUBMISSIONS_URL.format(name=f"CIK{cik:010d}.json"))
    filings = payload.get("filings") or {}
    events = edgar.parse_submissions_block(filings.get("recent") or {}, cik)
    for older in filings.get("files") or []:
        name = older.get("name")
        if not name:
            continue
        block = get_json(edgar._SUBMISSIONS_URL.format(name=name))
        events.extend(edgar.parse_submissions_block(block, cik))
    # dedupe by accession, window filter (filed >= SINCE)
    by_acc = {}
    for e in events:
        if e.filed >= SINCE:
            by_acc[e.accession] = e
    events = sorted(by_acc.values(), key=lambda e: e.accepted)
    stats = {"events_in_window": len(events), "sixk_candidates": 0,
             "sixk_admitted": 0, "with_text": 0, "no_text": 0}
    releases = []
    for e in events:
        if e.form == "6-K":
            stats["sixk_candidates"] += 1
            ok = edgar.classify_6k(cik, e, transport, pacer, time.sleep)
            if not ok:
                continue
            stats["sixk_admitted"] += 1
        text = language.fetch_release_text(cik, e, transport, pacer, time.sleep)
        if text is None:
            stats["no_text"] += 1
            releases.append({
                "accession": e.accession, "form": e.form,
                "accepted_utc": e.accepted.isoformat(),
                "filed": e.filed.isoformat(),
                "reaction_date": e.reaction_date.isoformat(),
                "items": e.items, "text": None, "text_chars": 0,
                "truncated": False})
            continue
        stats["with_text"] += 1
        trunc = len(text) > MAX_CHARS
        with open(f"{INP}/{ticker}__{e.accession}.txt", "w") as f:
            f.write(text[:MAX_CHARS])
        releases.append({
            "accession": e.accession, "form": e.form,
            "accepted_utc": e.accepted.isoformat(),
            "filed": e.filed.isoformat(),
            "reaction_date": e.reaction_date.isoformat(),
            "items": e.items, "text": text, "text_chars": len(text),
            "truncated": trunc})
    return releases, stats


def main():
    args = sys.argv[1:]
    force = "--force" in args
    only = [a for a in args if not a.startswith("--")]
    tickers = only if only else UNIVERSE
    ciks = cik_map()
    summary = {}
    for t in tickers:
        out_path = f"{OUT}/{t}_releases.json"
        if os.path.exists(out_path) and not force:
            print(f"{t}: cached, skip", flush=True)
            summary[t] = "cached"
            continue
        cik = ciks.get(t)
        if cik is None:
            print(f"{t}: NO CIK", flush=True)
            summary[t] = "no-cik"
            continue
        try:
            releases, stats = harvest(t, cik)
        except Exception as exc:
            print(f"{t}: ERROR {type(exc).__name__}: {exc}", flush=True)
            summary[t] = f"error: {exc}"
            continue
        doc = {"ticker": t, "cik": cik,
               "harvested_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
               "window_filed_since": SINCE.isoformat(),
               "stats": stats, "releases": releases}
        with open(out_path, "w") as f:
            json.dump(doc, f)
        print(f"{t}: CIK {cik} events {stats['events_in_window']} "
              f"with_text {stats['with_text']} no_text {stats['no_text']} "
              f"6k {stats['sixk_admitted']}/{stats['sixk_candidates']}", flush=True)
        summary[t] = stats
    json.dump(summary, open(OUT + "/_harvest_summary.json", "w"), indent=1)
    print("harvest done", flush=True)


if __name__ == "__main__":
    main()
