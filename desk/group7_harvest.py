#!/usr/bin/env python3
"""
Test #42 — Group 7 (positioning) harvest: FINRA short interest + SEC Form 4.

Deliverable A: group7_short_interest.csv
  ticker, settlement_date, publication_date, short_shares
  Source: FINRA Equity Short Interest biweekly files, anonymous CDN:
    https://cdn.finra.org/equity/otcmarket/biweekly/shrt{YYYYMMDD}.csv
  One file per settlement date (mid-month + month-end, walked back over
  weekends / NYSE holidays). The files carry NO publication date, so
  publication_date = settlement_date + 9 calendar days (the FINRA/Nasdaq
  dissemination lag is ~8-12 calendar days; 9 is the conservative rule
  registered for this harvest) — a row may only be used from
  publication_date onward. This is stated in group7_build_notes.md.

Deliverable B: group7_form4_txns.csv
  ticker, filed_date, transaction_date, insider, is_officer, is_director,
  code, shares, price, value
  Source: SEC EDGAR. CIKs from data/edgar/<TICKER>.json ("cik") where
  present. QQQ/SCHD/XLE are absent there AND absent from
  https://www.sec.gov/files/company_tickers.json (verified 2026-11-09 —
  that file lists operating companies only); their trust CIKs were taken
  from SEC's https://www.sec.gov/files/company_tickers_mf.json and
  verified by name against data.sec.gov submissions (QQQ 1067839
  INVESCO QQQ TRUST, SERIES 1; SCHD 1454889 SCHWAB STRATEGIC TRUST;
  XLE 1064641 SELECT SECTOR SPDR TRUST).
  XOM exception (documented in the notes): data/edgar/XOM.json gives CIK
  2115436 "ExxonMobil Holdings Corp", a holding-company registrant whose
  submissions feed starts 2026-07-01 and contains no Form 4 history —
  the 2022-2026 insider filings for XOM sit under predecessor Exxon Mobil
  Corp CIK 34088. Both CIKs are harvested for XOM so the name is not
  silently emptied; every other ticker uses exactly its specified CIK.
  Only form == "4" is taken (4/A amendments excluded to avoid double
  counting the original filing). Only non-derivative transactions with
  transactionCode P or S are extracted. filed_date is the filingDate from
  the submissions feed (when the data became public). value is computed
  as shares * price (Form 4 XML reports shares and price/share, no total).

Caching / resumability: every fetched document is cached under
group7_cache/ (finra/*.csv.gz, submissions/*.json, form4/*.xml, plus the
SEC ticker files); a re-run reuses the cache and only fetches what is
missing. SEC pacing: 0.15s between requests (<=8 req/s fair access),
User-Agent in the style of build_tone_layer_harvest.py.
Stats for the build notes are written to group7_cache/harvest_stats.json.
"""
import csv, datetime, gzip, json, os, sys, time
import urllib.error, urllib.request
import xml.etree.ElementTree as ET

FILES = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(FILES, "group7_cache")
FINRA_CACHE = os.path.join(CACHE, "finra")
SUB_CACHE = os.path.join(CACHE, "submissions")
F4_CACHE = os.path.join(CACHE, "form4")
for d in (FINRA_CACHE, SUB_CACHE, F4_CACHE):
    os.makedirs(d, exist_ok=True)

UA = {"User-Agent": "AniOS research REDACTED@example.com"}
UNIVERSE = ['IREN', 'QQQ', 'WULF', 'CIFR', 'CORZ', 'APLD', 'NBIS', 'CRWV',
            'MSFT', 'AAPL', 'ANET', 'SNPS', 'CDNS', 'GOOGL', 'META', 'TSM',
            'ETN', 'COHR', 'AMD', 'AVGO', 'NVDA', 'MU', 'STX', 'WDC', 'SNDK',
            'LRCX', 'ASML', 'PLTR', 'ORCL', 'AMAT', 'KLAC', 'CRDO', 'CLS',
            'SCHD', 'KO', 'PG', 'JNJ', 'NEE', 'HD', 'WMT', 'GE', 'COST',
            'LIN', 'LLY', 'JPM', 'UNH', 'SLB', 'COP', 'EOG', 'CVX', 'XOM',
            'CAT', 'XLE', 'ARM']
SINCE = datetime.date(2022, 1, 1)
UNTIL = datetime.date(2026, 11, 9)
SI_FIRST = (2021, 12)   # first settlement month for short interest
SI_LAST = (2026, 10)    # last settlement month for short interest
PUB_LAG_DAYS = 9
XOM_EXTRA_CIK = 34088   # predecessor Exxon Mobil Corp; see docstring

_last_sec = [0.0]


def fetch(url, cache_path, binary=True, sec=False, retries=3):
    """Fetch url into cache_path (unless cached); return path or None."""
    if os.path.exists(cache_path) and os.path.getsize(cache_path) > 0:
        return cache_path
    for attempt in range(retries):
        try:
            if sec:
                wait = 0.15 - (time.time() - _last_sec[0])
                if wait > 0:
                    time.sleep(wait)
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=90) as r:
                data = r.read()
            if sec:
                _last_sec[0] = time.time()
            tmp = cache_path + ".tmp"
            with open(tmp, "wb") as fh:
                fh.write(data)
            os.replace(tmp, cache_path)
            return cache_path
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                open(cache_path + ".missing", "w").write(f"{url} HTTP {e.code}\n")
                return None
            time.sleep(2 * (attempt + 1))
        except Exception:
            time.sleep(2 * (attempt + 1))
    open(cache_path + ".missing", "w").write(f"{url} FAILED after retries\n")
    return None


# ---------------------------------------------------------------- FINRA SI
def easter(year):
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return datetime.date(year, month, day)


def nth_weekday(year, month, weekday, n):
    d = datetime.date(year, month, 1)
    d += datetime.timedelta(days=(weekday - d.weekday()) % 7 + 7 * (n - 1))
    return d


def last_weekday(year, month, weekday):
    d = nth_weekday(year, month, weekday, 5)
    if d.month != month:
        d -= datetime.timedelta(days=7)
    return d


def observed(d):
    """Shift a fixed-date holiday off a weekend (NYSE observance)."""
    if d.weekday() == 5:
        return d - datetime.timedelta(days=1)
    if d.weekday() == 6:
        return d + datetime.timedelta(days=1)
    return d


def nyse_holidays(year):
    h = {
        observed(datetime.date(year, 1, 1)),          # New Year's Day
        nth_weekday(year, 1, 0, 3),                   # MLK Day
        nth_weekday(year, 2, 0, 3),                   # Washington's Birthday
        easter(year) - datetime.timedelta(days=2),    # Good Friday
        last_weekday(year, 5, 0),                     # Memorial Day
        observed(datetime.date(year, 6, 19)),         # Juneteenth
        observed(datetime.date(year, 7, 4)),          # Independence Day
        nth_weekday(year, 9, 0, 1),                   # Labor Day
        nth_weekday(year, 11, 3, 4),                  # Thanksgiving
        observed(datetime.date(year, 12, 25)),        # Christmas
    }
    return h


_HOLIDAYS = {y: nyse_holidays(y) for y in range(2021, 2027)}


def is_business_day(d):
    return d.weekday() < 5 and d not in _HOLIDAYS[d.year]


def walk_back(d):
    while not is_business_day(d):
        d -= datetime.timedelta(days=1)
    return d


def settlement_dates():
    out = []
    y, m = SI_FIRST
    while (y, m) <= SI_LAST:
        out.append(walk_back(datetime.date(y, m, 15)))
        nxt = datetime.date(y + (m == 12), m % 12 + 1, 1)
        out.append(walk_back(nxt - datetime.timedelta(days=1)))
        y, m = nxt.year, nxt.month
    return sorted(set(out))


def harvest_short_interest(stats):
    rows = []
    missing, fetched = [], 0
    for sd in settlement_dates():
        name = f"shrt{sd:%Y%m%d}.csv"
        gz_path = os.path.join(FINRA_CACHE, name + ".gz")
        raw_path = os.path.join(FINRA_CACHE, name)
        if os.path.exists(gz_path):
            with gzip.open(gz_path, "rb") as fh:
                data = fh.read()
        elif os.path.exists(raw_path + ".missing") and not os.path.exists(gz_path):
            missing.append(sd.isoformat())
            continue
        else:
            url = f"https://cdn.finra.org/equity/otcmarket/biweekly/{name}"
            if fetch(url, raw_path) is None:
                missing.append(sd.isoformat())
                continue
            with open(raw_path, "rb") as fh:
                data = fh.read()
            with gzip.open(gz_path, "wb") as fh:
                fh.write(data)
            os.remove(raw_path)
            fetched += 1
            time.sleep(0.1)
        text = data.decode("utf-8", errors="replace")
        reader = csv.DictReader(text.splitlines(), delimiter="|")
        found = 0
        for rec in reader:
            sym = (rec.get("symbolCode") or "").strip().strip('"')
            if sym in UNIVERSE:
                settle = (rec.get("settlementDate") or "").strip().strip('"')
                shares = (rec.get("currentShortPositionQuantity") or "").strip().strip('"')
                if settle and shares:
                    rows.append({
                        "ticker": sym,
                        "settlement_date": settle,
                        "publication_date": (datetime.date.fromisoformat(settle)
                                             + datetime.timedelta(days=PUB_LAG_DAYS)).isoformat(),
                        "short_shares": int(float(shares)),
                    })
                    found += 1
        stats["si_files_found"] = stats.get("si_files_found", 0) + 1
        stats.setdefault("si_per_ticker", {})
        stats["si_last_file_rows"] = found
    rows.sort(key=lambda r: (r["ticker"], r["settlement_date"]))
    # per-ticker counts
    per = {}
    for r in rows:
        per[r["ticker"]] = per.get(r["ticker"], 0) + 1
    stats["si_per_ticker"] = per
    stats["si_missing_settlements"] = missing
    stats["si_rows"] = len(rows)
    out = os.path.join(FILES, "group7_short_interest.csv")
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["ticker", "settlement_date",
                                           "publication_date", "short_shares"])
        w.writeheader()
        w.writerows(rows)
    print(f"[SI] rows={len(rows)} tickers={len(per)} missing={missing}", flush=True)
    return rows


# ------------------------------------------------------------------ FORM 4
def load_cik_map(stats):
    cik_map = {}
    for t in UNIVERSE:
        p = os.path.join(FILES, "data", "edgar", f"{t}.json")
        if os.path.exists(p):
            with open(p) as fh:
                cik_map[t] = [int(json.load(fh)["cik"])]
    # ETFs: company_tickers.json first (per task), then the MF file.
    for fname, url in (("company_tickers.json",
                        "https://www.sec.gov/files/company_tickers.json"),
                       ("company_tickers_mf.json",
                        "https://www.sec.gov/files/company_tickers_mf.json")):
        path = os.path.join(CACHE, fname)
        if fetch(url, path, sec=True) is None:
            continue
        with open(path) as fh:
            payload = json.load(fh)
        if fname.endswith("_mf.json"):
            fields = payload["fields"]
            ic, isym = fields.index("cik"), fields.index("symbol")
            for row in payload["data"]:
                if row[isym] in UNIVERSE and row[isym] not in cik_map:
                    cik_map[row[isym]] = [int(row[ic])]
        else:
            for v in payload.values():
                if v["ticker"] in UNIVERSE and v["ticker"] not in cik_map:
                    cik_map[v["ticker"]] = [int(v["cik_str"])]
    if "XOM" in cik_map and XOM_EXTRA_CIK not in cik_map["XOM"]:
        cik_map["XOM"].append(XOM_EXTRA_CIK)
    stats["cik_map"] = {t: v for t, v in sorted(cik_map.items())}
    return cik_map


def submissions_entries(cik):
    """All (form, filingDate, accession, primaryDocument) for one CIK."""
    entries = []
    main_path = os.path.join(SUB_CACHE, f"CIK{cik:010d}.json")
    if fetch(f"https://data.sec.gov/submissions/CIK{cik:010d}.json",
             main_path, sec=True) is None:
        return entries, [f"CIK{cik}: submissions main fetch failed"]
    with open(main_path) as fh:
        payload = json.load(fh)
    blocks = [payload.get("filings", {}).get("recent") or {}]
    problems = []
    for blk in payload.get("filings", {}).get("files") or []:
        name = blk.get("name")
        if not name:
            continue
        bp = os.path.join(SUB_CACHE, name)
        if fetch(f"https://data.sec.gov/submissions/{name}", bp, sec=True) is None:
            problems.append(f"CIK{cik}: block {name} fetch failed")
            continue
        with open(bp) as fh:
            blocks.append(json.load(fh))
    seen = set()
    for b in blocks:
        n = len(b.get("form") or [])
        for i in range(n):
            acc = b["accessionNumber"][i]
            if acc in seen:
                continue
            seen.add(acc)
            entries.append({
                "form": b["form"][i],
                "filingDate": b["filingDate"][i],
                "accession": acc,
                "primaryDocument": b.get("primaryDocument", [""] * n)[i],
            })
    return entries, problems


def txt(el):
    v = el.find("value") if el is not None else None
    if v is not None and v.text:
        return v.text.strip()
    return el.text.strip() if el is not None and el.text else ""


def flag(el):
    if el is None or not el.text:
        return 0
    return 1 if el.text.strip().lower() in ("1", "true") else 0


def parse_form4(path):
    """Return list of P/S non-derivative transactions from an ownership XML."""
    tree = ET.parse(path)
    root = tree.getroot()
    owner = root.find("reportingOwner")
    insider, is_off, is_dir = "", 0, 0
    if owner is not None:
        nm = owner.find("reportingOwnerId/rptOwnerName")
        insider = nm.text.strip() if nm is not None and nm.text else ""
        rel = owner.find("reportingOwnerRelationship")
        if rel is not None:
            is_off = flag(rel.find("isOfficer"))
            is_dir = flag(rel.find("isDirector"))
    txns = []
    table = root.find("nonDerivativeTable")
    if table is None:
        return insider, is_off, is_dir, txns
    for t in table.findall("nonDerivativeTransaction"):
        code_el = t.find("transactionCoding/transactionCode")
        code = code_el.text.strip() if code_el is not None and code_el.text else ""
        if code not in ("P", "S"):
            continue
        date = txt(t.find("transactionDate"))
        shares_s = txt(t.find("transactionAmounts/transactionShares"))
        price_s = txt(t.find("transactionAmounts/transactionPricePerShare"))
        try:
            shares = float(shares_s)
            price = float(price_s) if price_s else 0.0
        except ValueError:
            continue
        txns.append({
            "transaction_date": date,
            "insider": insider,
            "is_officer": is_off,
            "is_director": is_dir,
            "code": code,
            "shares": int(shares) if shares == int(shares) else shares,
            "price": price,
            "value": round(shares * price, 2),
        })
    return insider, is_off, is_dir, txns


def harvest_form4(cik_map, stats):
    rows = []
    per = {}
    for ticker in UNIVERSE:
        st = {"filings": 0, "txns": 0, "parse_failures": 0, "fetch_failures": 0,
              "problems": []}
        for cik in cik_map.get(ticker, []):
            entries, problems = submissions_entries(cik)
            st["problems"].extend(problems)
            for e in entries:
                if e["form"] != "4":
                    continue
                try:
                    fd = datetime.date.fromisoformat(e["filingDate"])
                except ValueError:
                    continue
                if not (SINCE <= fd <= UNTIL):
                    continue
                st["filings"] += 1
                acc_nodash = e["accession"].replace("-", "")
                doc = os.path.basename(e["primaryDocument"] or "")
                if not doc:
                    st["fetch_failures"] += 1
                    st["problems"].append(f"{e['accession']}: empty primaryDocument")
                    continue
                cache_path = os.path.join(F4_CACHE, f"{acc_nodash}_{doc}")
                url = (f"https://www.sec.gov/Archives/edgar/data/{cik}/"
                       f"{acc_nodash}/{doc}")
                if fetch(url, cache_path, sec=True) is None:
                    st["fetch_failures"] += 1
                    st["problems"].append(f"{e['accession']}: XML fetch failed")
                    continue
                try:
                    _, _, _, txns = parse_form4(cache_path)
                except Exception as exc:
                    st["parse_failures"] += 1
                    st["problems"].append(f"{e['accession']}: parse error {exc}")
                    continue
                for tx in txns:
                    rows.append({"ticker": ticker, "filed_date": e["filingDate"],
                                 **tx})
                    st["txns"] += 1
        per[ticker] = st
        print(f"[F4] {ticker}: filings={st['filings']} txns={st['txns']} "
              f"parse_fail={st['parse_failures']} fetch_fail={st['fetch_failures']}",
              flush=True)
    order = ["filed_date", "transaction_date", "ticker"]
    rows.sort(key=lambda r: (r["ticker"], r["filed_date"], r["transaction_date"]))
    stats["form4_per_ticker"] = per
    stats["form4_rows"] = len(rows)
    stats["form4_filings_total"] = sum(v["filings"] for v in per.values())
    out = os.path.join(FILES, "group7_form4_txns.csv")
    cols = ["ticker", "filed_date", "transaction_date", "insider",
            "is_officer", "is_director", "code", "shares", "price", "value"]
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r[c] for c in cols})
    print(f"[F4] total rows={len(rows)} filings={stats['form4_filings_total']}",
          flush=True)
    return rows


def main():
    stats = {}
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "si"):
        harvest_short_interest(stats)
    if which in ("all", "form4"):
        cik_map = load_cik_map(stats)
        harvest_form4(cik_map, stats)
    sp = os.path.join(CACHE, "harvest_stats.json")
    old = {}
    if os.path.exists(sp):
        with open(sp) as fh:
            old = json.load(fh)
    old.update(stats)
    with open(sp, "w") as fh:
        json.dump(old, fh, indent=1)
    print("stats ->", sp)


if __name__ == "__main__":
    main()
