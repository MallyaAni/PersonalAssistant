#!/usr/bin/env bash
# Tests #169 and #170 from public data: rebuilds both lists, runs the self-tests, every system and the separate check, and compares each number with the committed ones. Free, nothing live. About an hour, 6 GB of memory.
#   bash test-169/run.sh
# Work files go to $WORK (default ~/test-165-work, shared with #165 and #166), outside the repository, or the secret scan complains about large files.
set -euo pipefail
cd "$(dirname "$0")"
W="${WORK:-$HOME/test-165-work}"
A="$W/out-169"; B="$W/out-170"
mkdir -p "$A" "$B"
export WORK="$W"
P=python3
$P -c "import lightgbm, scipy, pandas" || { echo "needs: pip install lightgbm scipy pandas"; exit 1; }
[ -d "$W/pystock-data" ] || git clone https://github.com/eliangcs/pystock-data "$W/pystock-data"
git -C "$W/pystock-data" checkout -q 79fd5f4
[ -d "$W/cik-mapping" ] || git clone https://github.com/janlukasschroeder/cik-mapping "$W/cik-mapping"
git -C "$W/cik-mapping" checkout -q e72e075
[ -f "$W/bars.npz" ] || $P ../test-165/free_check.py bars --archive "$W/pystock-data" --out "$W/bars.npz"
rm -f "$W"/space-old.pkl "$W"/space-later.pkl "$W"/space-fair-later.pkl
echo "== #169"
$P space.py selftest
$P space.py run   --bars "$W/bars.npz" --out "$A" > "$A/run.txt"
$P space.py board --bars "$W/bars.npz" --out "$A" > "$A/board.txt"
$P recheck.py --bars "$W/bars.npz" --results "$A/results.json" | tail -7
echo "== #170"
F=../test-170
[ -f "$W/bars-fair.npz" ] || $P $F/fair.py bars --archive "$W/pystock-data" --out "$W/bars-fair.npz"
[ -f "$W/rows-fair-1.npz" ] || $P $F/fair.py rows --archive "$W/pystock-data" --sic "$W/cik-mapping/assets/cik_ticker.csv" --bars "$W/bars-fair.npz" --out "$W/rows-fair"
$P $F/fair.py selftest --bars "$W/bars-fair.npz"
$P $F/fair.py run --bars "$W/bars-fair.npz" --rows "$W/rows-fair" --out "$B" > "$B/run.txt"
$P recheck.py --bars "$W/bars-fair.npz" --fair --results "$B/results.json" | tail -9
$P - "$A" "$B" <<'PY'
import json, sys
def flat(d, p=""):
    if isinstance(d, dict):
        return [x for k, v in d.items() for x in flat(v, f"{p}/{k}")]
    if isinstance(d, list):
        return [x for k, v in enumerate(d) for x in flat(v, f"{p}/{k}")]
    return [(p, d)]
bad = 0
for new, old in ((sys.argv[1], "."), (sys.argv[2], "../test-170")):
    a, b = (dict(flat(json.load(open(f"{x}/results.json")))) for x in (new, old))
    off = [k for k, v in b.items() if not (v == a.get(k) or isinstance(v, float) and isinstance(a.get(k), float) and abs(v - a[k]) < 1e-3 * max(1, abs(v)))]
    bad += len(off)
    print(f"{old}/results.json: {len(b)} figures, {len(off)} differ from the committed ones", off[:4] or "")
sys.exit(bad > 0)
PY
