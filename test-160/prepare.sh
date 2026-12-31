#!/usr/bin/env bash
# Test #160: everything before the verdict. Run where sec.gov and Yahoo are reachable; a stopped run carries on. Stops by itself on a data fault.
#   SEC_CONTACT="a name and an address" bash prepare.sh
# ANSWERS: folder with the Yahoo answers of Test #153, if it is still there. The contact goes into the request only.
set -euo pipefail
: "${SEC_CONTACT:?the SEC asks for a contact with every request}"
A="${ANSWERS:+$(cd "$ANSWERS" && pwd)}"
A="${A:-ANSWERS}"
cd "$(dirname "$0")"
python3 grade_model.py selftest
python3 pull_filings.py --ciks ciks.csv --names ../test-153/names.txt board.txt --out FILINGS
python3 pull_filings.py --pack FILINGS --out filings.csv.gz
python3 ../test-153/pull_prices.py --names ../test-153/names.txt --out "$A"
python3 ../test-153/pull_prices.py --names board.txt --out "$A"
python3 pack_closes.py --answers "$A" --prices ../test-153/later-prices.npz --board board.txt --out closes.npz --returns board-returns.npz
python3 grade_model.py later --prices ../test-153/later-prices.npz --filings filings.csv.gz --closes closes.npz --returns board-returns.npz --ciks FILINGS/ciks-used.csv --out rows-later
python3 grade_model.py picks --plan plan.json | tee picks.txt
echo "Now commit rows-later-1.npz, rows-later-2.npz, board-returns.npz and picks.txt. Then, once: python3 grade_model.py run --plan plan.json --out ."
