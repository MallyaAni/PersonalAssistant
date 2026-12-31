#!/usr/bin/env python3
"""Test #160: raw figures from the SEC's free, public-domain Financial Statement Data Sets. Run where sec.gov is reachable.

  SEC_CONTACT="name and address the SEC asks for" python3 pull_filings.py --ciks ciks.csv --names NAMES.txt board.txt --out DIR
  python3 pull_filings.py --pack DIR --out filings.csv.gz

--names: tickers whose current company number is looked up at the SEC and added to ciks.csv's older ones, in DIR/ciks-used.csv.

One zip per quarter (45 to 125 MB), about 45 of them. Each is cut down to our companies and tags and then dropped, so
little disk is needed, and a stopped run carries on. The contact goes into the request header only. It is never written.
"""
import argparse
import csv
import datetime
import glob
import gzip
import io
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

BASE = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{}q{}.zip"
FIRST = 2015                                                                 # growth on the year needs two years before April 2017
TAGS = """Revenues RevenueFromContractWithCustomerExcludingAssessedTax RevenueFromContractWithCustomerIncludingAssessedTax SalesRevenueNet
SalesRevenueGoodsNet SalesRevenueServicesNet RevenuesNetOfInterestExpense OperatingIncomeLoss NetIncomeLoss ProfitLoss
NetIncomeLossAvailableToCommonStockholdersBasic EarningsPerShareBasic EarningsPerShareBasicAndDiluted Assets StockholdersEquity
StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest CashAndCashEquivalentsAtCarryingValue
CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents Cash AssetsCurrent LiabilitiesCurrent
NetCashProvidedByUsedInOperatingActivities NetCashProvidedByUsedInOperatingActivitiesContinuingOperations
NetCashProvidedByUsedInInvestingActivities NetCashProvidedByUsedInInvestingActivitiesContinuingOperations
NetCashProvidedByUsedInFinancingActivities NetCashProvidedByUsedInFinancingActivitiesContinuingOperations GrossProfit CostOfRevenue
ResearchAndDevelopmentExpense PaymentsToAcquirePropertyPlantAndEquipment LongTermDebt LongTermDebtNoncurrent LongTermDebtCurrent
InterestExpense PaymentsForRepurchaseOfCommonStock PaymentsOfDividends PaymentsOfDividendsCommonStock InventoryNet AccountsReceivableNetCurrent
WeightedAverageNumberOfSharesOutstandingBasic WeightedAverageNumberOfShareOutstandingBasicAndDiluted""".split()
FORMS = ("10-Q", "10-K")                                                     # amended filings are left out, as in Test #145
KEEP = ("cik", "sic", "form", "period", "filed", "tag", "qtrs", "value")


def rows(archive, ciks):
    """Lines of one quarterly archive: our companies, our tags, the filing's own period, the whole company, dollars or shares."""
    with zipfile.ZipFile(archive) as z:
        read = lambda name: csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8", errors="replace"), delimiter="\t", quoting=csv.QUOTE_NONE)  # noqa: E731
        filed = {r["adsh"]: r for r in read("sub.txt") if r["cik"].lstrip("0") in ciks and r["form"] in FORMS}
        for r in read("num.txt"):
            f = filed.get(r["adsh"])
            if f is None or r["tag"] not in TAGS or r.get("coreg") or r.get("segments") or r["ddate"] != f["period"] or not r["value"]:
                continue
            if r["uom"] in ("USD", "shares", "USD/shares"):
                yield f["cik"].lstrip("0"), f["sic"], f["form"], f["period"], f["filed"], r["tag"], r["qtrs"], r["value"]


def fetch(url, agent):
    for wait in (5, 30, 120, None):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent}), timeout=300)
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return None
            if wait is None:
                raise SystemExit(f"stopped at {url}: HTTP {err.code}. Run again to carry on.")
        except OSError as err:
            if wait is None:
                raise SystemExit(f"stopped at {url}: {err}. Run again to carry on.")
        time.sleep(wait)


def write(path, lines):
    n = 0
    with gzip.open(path + ".part", "wt", newline="") as f:
        out = csv.writer(f)
        out.writerow(KEEP)
        for line in lines:
            out.writerow(line)
            n += 1
    os.replace(path + ".part", path)
    return n


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--ciks")
    a.add_argument("--names", nargs="*")
    a.add_argument("--pack")
    a.add_argument("--out", required=True)
    x = a.parse_args()
    if x.pack:
        lines = sorted({tuple(r) for f in glob.glob(f"{x.pack}/20*.csv.gz") for r in list(csv.reader(gzip.open(f, "rt", newline="")))[1:]})
        return print(write(x.out, lines), "figures in", x.out)
    agent = os.environ.get("SEC_CONTACT") or raise_("set SEC_CONTACT: the SEC refuses requests without a contact")
    os.makedirs(x.out, exist_ok=True)
    used = f"{x.out}/ciks-used.csv"
    if not os.path.exists(used):
        now_at = {v["ticker"]: str(v["cik_str"]) for v in json.load(fetch("https://www.sec.gov/files/company_tickers.json", agent)).values()}
        pairs = {(r["ticker"], r["cik"]) for r in csv.DictReader(open(x.ciks))}
        names = [t for f in x.names or [] for t in open(f).read().split()]
        pairs |= {(t, now_at[t.replace(".", "-")]) for t in names if t.replace(".", "-") in now_at}
        with open(used, "w", newline="") as f:
            csv.writer(f).writerows([("ticker", "cik"), *sorted(pairs)])
        print("no company number for:", " ".join(sorted(set(names) - {t for t, _ in pairs})) or "none")
    ciks = {r["cik"] for r in csv.DictReader(open(used))}
    now = datetime.date.today()
    for year in range(FIRST, now.year + 1):
        for q in range(1, 5):
            path = f"{x.out}/{year}q{q}.csv.gz"
            if os.path.exists(path) or datetime.date(year, 3 * q - 2, 1) > now:
                continue
            answer = fetch(BASE.format(year, q), agent)
            if answer is None:
                if (now - datetime.date(year, 3 * q, 28)).days > 60:
                    raise SystemExit(f"{year}q{q} is missing at the SEC, so its address has changed. Stop and write to Claude.")
                print(f"{year}q{q}: not published yet")
                continue
            with tempfile.TemporaryFile() as t:
                while chunk := answer.read(1 << 20):
                    t.write(chunk)
                t.seek(0)
                print(f"{year}q{q}: {write(path, rows(t, ciks))} figures", flush=True)
            time.sleep(1)


def raise_(text):
    raise SystemExit(text)


if __name__ == "__main__":
    main()
