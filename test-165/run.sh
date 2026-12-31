#!/usr/bin/env bash
# Test #165, step 2. Everything is free, nothing is live, nothing from the unseen years is read except the two legs of #160, which were used there before.
#   bash run.sh check                 every number of SUMMARY-STEP-2.md, from public data: about an hour and a half, 4 GB of memory
#   bash run.sh variants              the versions of the chance check that are shown only (monthly books, friendlier news, five and ten times the strength): about half an hour
#   bash run.sh sources               optional: the exam of the two free sources, where sec.gov and cdn.finra.org are reachable. About an hour
# Work files go to $WORK (default ~/test-165-work), outside the repository, or the secret scan complains about large files. Keep shorts.npz there: FINRA offers its data for non-commercial use only.
set -euo pipefail
cd "$(dirname "$0")"
W="${WORK:-$HOME/test-165-work}"
mkdir -p "$W/out"
export WORK="$W"
P=python3
$P -c "import lightgbm, scipy, pandas" || { echo "needs: pip install lightgbm scipy pandas"; exit 1; }
[ -d "$W/pystock-data" ] || git clone https://github.com/eliangcs/pystock-data "$W/pystock-data"
git -C "$W/pystock-data" checkout -q 79fd5f4
[ -f "$W/bars.npz" ] || $P free_check.py bars --archive "$W/pystock-data" --out "$W/bars.npz"
git diff --exit-code --stat quarter-ends.csv.gz || echo "note: quarter-ends.csv.gz was written again. Compare its contents, the packing may differ"
if [ "${1:-check}" = check ]; then
  $P -m pip download -q --no-deps --only-binary=:all: -d "$W" stocks-earnings-dates==0.1.9
  S="$(ls "$W"/stocks_earnings_dates-0.1.9-*.whl)"
  $P free_check.py selftest
  $P pull_events.py selftest
  $P pull_shorts.py selftest
  $P free_check.py days --bars "$W/bars.npz" --sec "$S" --out "$W/out"
  $P free_check.py old --bars "$W/bars.npz" --sec "$S" --out "$W/out" | tee "$W/out/old.txt"
  $P free_check.py after --bars "$W/bars.npz" --out "$W/out" | tee "$W/out/after.txt"
  $P free_check.py chance --bars "$W/bars.npz" --out "$W/out" | tee "$W/out/chance.txt"
  $P recompute.py stand-in --bars "$W/bars.npz"
  $P recompute.py chance
elif [ "$1" = variants ]; then
  $P free_check.py chance --bars "$W/bars.npz" --out "$W/out" --hold 20 --times 1,2,3 --draws 150
  $P free_check.py chance --bars "$W/bars.npz" --out "$W/out" --news slow --times 1,2,3 --draws 150
  $P free_check.py chance --bars "$W/bars.npz" --out "$W/out" --news plain --times 1,2,3 --draws 150
  $P free_check.py chance --bars "$W/bars.npz" --out "$W/out" --times 5,10 --draws 60 --label strong
else
  : "${SEC_CONTACT:?the SEC asks for a name and an address with every request}"
  [ -d "$W/cik-mapping" ] || git clone https://github.com/janlukasschroeder/cik-mapping "$W/cik-mapping"
  git -C "$W/cik-mapping" checkout -q e72e075
  $P pull_events.py --ciks "$W/cik-mapping/assets/cik_ticker.csv" --cache "$W/sec" --out "$W/events.csv.gz"
  # FINRA may no longer offer the files before August 2018. Then the program says so, and that is the answer for this source
  $P pull_shorts.py --bars "$W/bars.npz" --cache "$W/finra" --out "$W/shorts.npz" || true
  $P free_check.py sources --bars "$W/bars.npz" --events "$W/events.csv.gz" $([ -f "$W/shorts.npz" ] && echo "--shorts $W/shorts.npz") --out "$W/out" | tee "$W/out/sources.txt"
fi
