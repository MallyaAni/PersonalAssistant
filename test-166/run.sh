#!/usr/bin/env bash
# Test #166 from public data: rebuilds the value percentiles, finds the flips again, runs the test and compares every number with the committed ones. Free, nothing live.
#   bash test-166/run.sh              about 40 minutes the first time, five minutes after that
# Work files go to $WORK (default ~/test-165-work, shared with #165), outside the repository, or the secret scan complains about large files.
set -euo pipefail
cd "$(dirname "$0")"
W="${WORK:-$HOME/test-165-work}"
O="$W/out-166"
mkdir -p "$O"
export WORK="$W"
P=python3
[ -d "$W/pystock-data" ] || git clone https://github.com/eliangcs/pystock-data "$W/pystock-data"
git -C "$W/pystock-data" checkout -q 79fd5f4
[ -d "$W/cik-mapping" ] || git clone https://github.com/janlukasschroeder/cik-mapping "$W/cik-mapping"
git -C "$W/cik-mapping" checkout -q e72e075
[ -f "$W/bars.npz" ] || $P ../test-165/free_check.py bars --archive "$W/pystock-data" --out "$W/bars.npz"
[ -f "$W/value-old.npz" ] || $P panel.py old --archive "$W/pystock-data" --sic "$W/cik-mapping/assets/cik_ticker.csv" --out "$W/value-old.npz"
[ -f "$W/opens.npz" ] || $P panel.py opens --archive "$W/pystock-data" --bars "$W/bars.npz" --out "$W/opens.npz"
$P flips.py selftest
$P flips.py run --value "$W/value-old.npz" --bars "$W/bars.npz" --opens "$W/opens.npz" --out "$O" > "$O/run.txt"          # stops unless the flips are the ones locked before the run
$P flips.py after --value "$W/value-old.npz" --bars "$W/bars.npz" --out "$O" > "$O/after.txt"
$P recheck.py --value "$W/value-old.npz" --bars "$W/bars.npz"
$P - "$O" <<'PY'
import json, math, sys
def flat(d, p=""):
    if isinstance(d, dict):
        return [x for k, v in d.items() for x in flat(v, f"{p}/{k}")]
    if isinstance(d, list):
        return [x for k, v in enumerate(d) for x in flat(v, f"{p}/{k}")]
    return [(p, d)]
def same(a, b):
    return a == b or (isinstance(a, float) and isinstance(b, float) and (math.isnan(a) and math.isnan(b) or abs(a - b) < 1e-6))
bad = 0
for name in ("results.json", "after-flips.json"):
    new, old = dict(flat(json.load(open(f"{sys.argv[1]}/{name}")))), dict(flat(json.load(open(name))))
    off = [k for k in old if not same(old[k], new.get(k))]
    bad += len(off)
    print(f"{name}: {len(old)} figures, {len(off)} differ from the committed ones", off[:5] or "")
sys.exit(bad > 0)
PY
