#!/usr/bin/env bash
# Test #177: download prices and filings of 679 smaller companies. Free sources, no account. Uses the download programs of #153 and #160 unchanged. A stopped run carries on.
#   SEC_CONTACT="a name and an address" bash test-177/pull.sh
# Work files go to $WORK177 (default ~/test-177-work), outside the repository. The contact goes into the request only.
set -euo pipefail
: "${SEC_CONTACT:?the SEC asks for a contact with every request}"
cd "$(dirname "$0")/.."
W="${WORK177:-$HOME/test-177-work}"; mkdir -p "$W"
python3 test-153/pull_prices.py --names test-177/names.txt --out "$W/answers"
python3 test-160/pull_filings.py --ciks test-177/ciks.csv --names test-177/names.txt --out "$W/filings"
python3 test-160/pull_filings.py --pack "$W/filings" --out "$W/filings.csv.gz"
tar -czf "$W/answers.tar.gz" -C "$W" answers
cp "$W/filings/ciks-used.csv" "$W/ciks-used.csv"
echo "prices of $(ls "$W/answers" | wc -l) of $(wc -l < test-177/names.txt) companies; files: $W/answers.tar.gz, $W/filings.csv.gz, $W/ciks-used.csv"
